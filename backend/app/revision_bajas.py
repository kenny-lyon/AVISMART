"""Revisión de bajas por el médico veterinario.

1. **Envío:** el operario o el productor envía las bajas de un día al veterinario con lo que observó en las aves (signos,
   una nota y fotos). Los días que superan el umbral de mortalidad le llegan solos, por seguridad.
2. **Dictamen:** el veterinario deja su dictamen (mortalidad normal, requiere visita o posible brote), la **causa
   probable** y cómo la va a confirmar: por las fotos y el reporte del personal (queda confirmada en el acto), con
   pruebas de laboratorio (crea la muestra unida a ese día) o con una visita al galpón (queda en la agenda).
3. **Confirmación:** con el resultado del laboratorio o el informe de la visita, el veterinario confirma la causa.

Con eso, el lote lleva sus **bajas por causa**: cuántas aves murieron por cada causa y cuántas están confirmadas.
"""
import json
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import evidencias, laboratorio, visitas
from .db import get_db
from .logic import umbral_aves, umbral_pct, vivas_al_inicio
from .models import AdjuntoLote, Alerta, EnvioBajas, Lote, MuestraLaboratorio, RegistroDiario, RevisionBajas, Usuario, VisitaTecnica
from .notifications import notificar_alertas
from .security import organizacion_de, require

router = APIRouter()

DICTAMENES = {"NORMAL": "Mortalidad normal", "VISITA": "Requiere visita", "BROTE": "Posible brote"}
METODOS = {"FOTOS": "Por las fotos y el reporte", "LABORATORIO": "Con pruebas de laboratorio", "VISITA": "Con visita al galpón"}
CAUSA_NORMAL = "Mortalidad esperable para la edad"
CAUSAS = [
    CAUSA_NORMAL,
    "Síndrome ascítico (mal de altura)",
    "Colibacilosis u otra infección bacteriana",
    "Muerte súbita",
    "Amontonamiento por frío",
    "Enfermedad respiratoria",
    "Enfermedad entérica o coccidiosis",
    "Onfalitis o mala calidad del pollito",
    "Problemas de patas",
    "Golpe de calor",
    "Otra causa",
]
# Lo que el personal ve en las aves (muertas o enfermas) y ayuda al veterinario a orientar la causa.
SIGNOS = [
    "Abdomen hinchado o con líquido",
    "Muertas de espaldas, sin signos antes",
    "Respiran con ruido, estornudan o boquean",
    "Diarrea o heces con sangre",
    "Decaídas, con plumas erizadas",
    "Amontonadas o con frío",
    "Jadean con las alas abiertas",
    "Ombligo mal cerrado o pollito débil",
    "Cojean o tienen las patas torcidas",
    "Cresta o patas moradas",
]
DIAS_VISITA = 14

cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")
personal = require("PRODUCTOR", "OPERARIO")
veterinario = require("VETERINARIO")


class MuestraBajasIn(BaseModel):
    tipo: str
    prueba: str = Field(min_length=2, max_length=120)
    laboratorio: str = Field(default="", max_length=120)
    muestras: int = Field(ge=1, le=200)


class RevisionIn(BaseModel):
    dictamen: str
    causa: str = Field(min_length=2, max_length=80)
    observaciones: str = Field(default="", max_length=1000)
    fecha_visita: date | None = None
    # Cómo se confirma la causa: FOTOS o LABORATORIO (con «Requiere visita», siempre la visita).
    metodo: str = "FOTOS"
    muestra: MuestraBajasIn | None = None
    adjuntos: list[int] = Field(default_factory=list, max_length=5)


class EnvioIn(BaseModel):
    signos: list[str] = Field(default_factory=list, max_length=len(SIGNOS))
    observacion: str = Field(default="", max_length=1000)
    adjuntos: list[int] = Field(default_factory=list, max_length=5)


class ConfirmacionIn(BaseModel):
    causa: str = Field(min_length=2, max_length=80)
    detalle: str = Field(min_length=5, max_length=1000)


def _nombres(db: Session, ids: set[int]) -> dict[int, str]:
    return {u.id: u.nombre for u in db.query(Usuario).filter(Usuario.id.in_(ids or {0}))}


def causa_efectiva(r: RevisionBajas) -> str:
    return r.causa_confirmada or r.causa


def _evidencia_lista(r: RevisionBajas, muestra: MuestraLaboratorio | None, visita: VisitaTecnica | None) -> bool:
    """¿Ya está lo que hace falta para confirmar la causa (el resultado o el informe de la visita)?"""
    if r.metodo == "LABORATORIO":
        return muestra is not None and muestra.estado == "RESULTADO"
    if r.metodo == "VISITA":
        return visita is not None and visita.estado == "REALIZADA"
    return True


def _revision(r: RevisionBajas, nombres: dict[int, str], adjuntos: list[dict], muestra, visita) -> dict:
    return {
        "dictamen": r.dictamen,
        "dictamen_nombre": DICTAMENES.get(r.dictamen, r.dictamen),
        "causa": r.causa,
        "observaciones": r.observaciones,
        "fecha_visita": r.fecha_visita.isoformat() if r.fecha_visita else None,
        "veterinario": nombres.get(r.veterinario_id),
        "creada_en": r.creada_en.isoformat(timespec="minutes"),
        "evidencias": adjuntos,
        "metodo": r.metodo,
        "metodo_nombre": METODOS.get(r.metodo, r.metodo),
        "estado_causa": r.estado_causa,
        "causa_confirmada": r.causa_confirmada,
        "confirmacion": r.confirmacion,
        "confirmada_en": r.confirmada_en.isoformat(timespec="minutes") if r.confirmada_en else None,
        "confirmada_por": nombres.get(r.confirmada_por) if r.confirmada_por else None,
        "muestra": {
            "id": muestra.id, "prueba": muestra.prueba, "estado": muestra.estado,
            "resultado": laboratorio.RESULTADOS.get(muestra.resultado or "", None),
            "fecha_resultado": muestra.fecha_resultado.isoformat() if muestra.fecha_resultado else None,
            "interpretacion": muestra.interpretacion,
        } if muestra else None,
        "visita": {"id": visita.id, "fecha": visita.fecha.isoformat(), "estado": visita.estado} if visita else None,
        "lista_para_confirmar": r.estado_causa == "PROBABLE" and _evidencia_lista(r, muestra, visita),
    }


def _envio(e: EnvioBajas, nombres: dict[int, str]) -> dict:
    return {
        "usuario": nombres.get(e.usuario_id),
        "enviado_en": e.enviado_en.isoformat(timespec="minutes"),
        "signos": json.loads(e.signos or "[]"),
        "observacion": e.observacion,
    }


def bajas_por_causa(db: Session, lote: Lote) -> dict:
    """Aves muertas del lote por causa: la confirmada si la hay, si no la probable; y las que aún no tienen dictamen."""
    registros = {r.id: r for r in lote.registros if r.mortalidad > 0}
    revisiones = db.query(RevisionBajas).filter(RevisionBajas.lote_id == lote.id).all()
    total = sum(r.mortalidad for r in registros.values())
    causas: dict[str, dict] = {}
    revisadas = 0
    for rev in revisiones:
        reg = registros.get(rev.registro_id)
        if reg is None:
            continue
        fila = causas.setdefault(causa_efectiva(rev), {"causa": causa_efectiva(rev), "aves": 0, "dias": 0, "confirmadas": 0})
        fila["aves"] += reg.mortalidad
        fila["dias"] += 1
        if rev.estado_causa == "CONFIRMADA":
            fila["confirmadas"] += reg.mortalidad
        revisadas += reg.mortalidad
    filas = sorted(causas.values(), key=lambda f: (-f["aves"], f["causa"]))
    for f in filas:
        f["pct"] = round(f["aves"] / total * 100, 1) if total else 0
        f["probables"] = f["aves"] - f["confirmadas"]
    return {"total": total, "sin_dictamen": total - revisadas, "causas": filas}


def _detalle_dias(db: Session, lote: Lote, ids: list[int]):
    revisiones = {v.registro_id: v for v in db.query(RevisionBajas).filter(RevisionBajas.registro_id.in_(ids or [0]))}
    envios = {e.registro_id: e for e in db.query(EnvioBajas).filter(EnvioBajas.registro_id.in_(ids or [0]))}
    muestras = {m.id: m for m in db.query(MuestraLaboratorio).filter(
        MuestraLaboratorio.id.in_([v.muestra_id for v in revisiones.values() if v.muestra_id] or [0]))}
    visitas_ = {v.id: v for v in db.query(VisitaTecnica).filter(
        VisitaTecnica.id.in_([v.visita_id for v in revisiones.values() if v.visita_id] or [0]))}
    return revisiones, envios, muestras, visitas_


@router.get("/api/catalogo/causas-bajas")
def catalogo(_: Usuario = Depends(cliente)):
    return {"dictamenes": DICTAMENES, "causas": CAUSAS, "dias_visita": DIAS_VISITA, "signos": SIGNOS,
            "metodos": METODOS, "laboratorio": {"tipos": laboratorio.TIPOS, "pruebas": laboratorio.PRUEBAS}}


@router.get("/api/lotes/{lote_id}/bajas")
def listar(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    """Días con bajas del lote, del más reciente al más antiguo, con lo que envió el personal y la revisión del veterinario."""
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    pct = umbral_pct(db, organizacion_de(usuario))
    registros = sorted(lote.registros, key=lambda r: r.fecha)
    vivas = lote.poblacion_inicial
    filas = []
    for r in registros:
        if r.mortalidad > 0:
            filas.append((r, vivas))
        vivas -= r.mortalidad
    ids = [r.id for r, _ in filas]
    revisiones, envios, muestras, visitas_ = _detalle_dias(db, lote, ids)
    archivos = db.query(AdjuntoLote).filter(AdjuntoLote.registro_id.in_(ids or [0]), AdjuntoLote.seccion.in_(("BAJAS", "REVISION"))).all()
    nombres = _nombres(db, {a.subido_por for a in archivos} | {v.veterinario_id for v in revisiones.values()}
                       | {v.confirmada_por for v in revisiones.values() if v.confirmada_por} | {e.usuario_id for e in envios.values()})
    dias = []
    for r, vivas_ese_dia in reversed(filas):
        propios = [evidencias._a_dict(a, nombres) for a in archivos if a.registro_id == r.id]
        revision = revisiones.get(r.id)
        envio = envios.get(r.id)
        prioridad = r.mortalidad > umbral_aves(pct, vivas_ese_dia)
        dias.append({
            "registro_id": r.id,
            "fecha": r.fecha.isoformat(),
            "dia": (r.fecha - lote.fecha_ingreso).days,
            "mortalidad": r.mortalidad,
            "porcentaje": round(r.mortalidad / vivas_ese_dia * 100, 2) if vivas_ese_dia else 0,
            "umbral_aves": umbral_aves(pct, vivas_ese_dia),
            "prioridad": prioridad,
            # Le toca al veterinario: supera el umbral o el personal la envió.
            "por_revisar": revision is None and (prioridad or envio is not None),
            "fotos": [a for a in propios if a["seccion"] == "BAJAS"],
            "envio": _envio(envio, nombres) if envio else None,
            "revision": _revision(revision, nombres, [a for a in propios if a["seccion"] == "REVISION"],
                                  muestras.get(revision.muestra_id), visitas_.get(revision.visita_id)) if revision else None,
        })
    return {
        "umbral_pct": pct,
        "activo": lote.estado == "ACTIVO",
        "pendientes": sum(1 for d in dias if d["por_revisar"]),
        "normales_sin_revisar": sum(1 for d in dias if d["revision"] is None and not d["por_revisar"]),
        "por_confirmar": sum(1 for d in dias if d["revision"] and d["revision"]["estado_causa"] == "PROBABLE"),
        "dias": dias,
        "por_causa": bajas_por_causa(db, lote),
    }


def _registro_con_bajas(db: Session, registro_id: int, usuario: Usuario) -> tuple[RegistroDiario, Lote]:
    registro = db.get(RegistroDiario, registro_id)
    if registro is None:
        raise HTTPException(status_code=404, detail="Registro no encontrado")
    lote = evidencias._lote_del_usuario(db, registro.lote_id, usuario)
    if registro.mortalidad <= 0:
        raise HTTPException(status_code=400, detail="Ese día no tuvo bajas")
    return registro, lote


@router.post("/api/registros/{registro_id}/envio-bajas")
def enviar(registro_id: int, body: EnvioIn, db: Session = Depends(get_db), usuario: Usuario = Depends(personal)):
    """El operario o el productor envía las bajas del día al veterinario, con lo que observó."""
    registro, lote = _registro_con_bajas(db, registro_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if db.query(RevisionBajas).filter(RevisionBajas.registro_id == registro.id).first():
        raise HTTPException(status_code=400, detail="El veterinario ya evaluó las bajas de ese día")
    if db.query(EnvioBajas).filter(EnvioBajas.registro_id == registro.id).first():
        raise HTTPException(status_code=400, detail="Las bajas de ese día ya se enviaron al veterinario")
    signos = list(dict.fromkeys(body.signos))
    if any(s not in SIGNOS for s in signos):
        raise HTTPException(status_code=400, detail="Elige los signos de la lista")
    observacion = body.observacion.strip()
    if not signos and len(observacion) < 5:
        raise HTTPException(status_code=400, detail="Marca lo que viste en las aves o descríbelo en la nota")
    existentes = db.query(AdjuntoLote).filter(AdjuntoLote.registro_id == registro.id, AdjuntoLote.seccion == "BAJAS").count()
    if existentes + len(body.adjuntos) > evidencias.MAX_POR_SECCION:
        raise HTTPException(status_code=400, detail=f"Como máximo {evidencias.MAX_POR_SECCION} fotos de las bajas por día")
    evidencias.vincular_registro(db, lote, registro.id, body.adjuntos, usuario)
    db.add(EnvioBajas(registro_id=registro.id, lote_id=lote.id, usuario_id=usuario.id, signos=json.dumps(signos, ensure_ascii=False),
                      observacion=observacion, enviado_en=datetime.now()))
    detalle = "; ".join(signos + ([observacion] if observacion else []))
    alerta = Alerta(lote_id=lote.id, tipo="SALUD", estado="NUEVA", requiere_veterinario=1, observacion="", creada_en=datetime.now(),
                    fecha_ref=registro.fecha,
                    mensaje=f"Bajas enviadas al veterinario: {registro.mortalidad} aves del {registro.fecha:%d/%m/%Y} "
                            f"({usuario.nombre}). Observado: {detalle}.")
    db.add(alerta)
    db.commit()
    notificar_alertas(db, [alerta])
    return listar(lote.id, db, usuario)


@router.post("/api/lotes/{lote_id}/bajas/normales")
def dar_por_normales(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    """Dictamen «mortalidad normal» para los días sin revisar que no superan el umbral ni envió el personal."""
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    pct = umbral_pct(db, organizacion_de(usuario))
    revisados = {r.registro_id for r in db.query(RevisionBajas.registro_id).filter(RevisionBajas.lote_id == lote.id)}
    enviados = {e.registro_id for e in db.query(EnvioBajas.registro_id).filter(EnvioBajas.lote_id == lote.id)}
    dias = [r for r in lote.registros
            if 0 < r.mortalidad <= umbral_aves(pct, vivas_al_inicio(lote, r.fecha)) and r.id not in revisados | enviados]
    ahora = datetime.now()
    for r in dias:
        db.add(RevisionBajas(registro_id=r.id, lote_id=lote.id, veterinario_id=usuario.id, dictamen="NORMAL", causa=CAUSA_NORMAL,
                             observaciones="Revisados en conjunto: bajas bajo el umbral.", creada_en=ahora, metodo="FOTOS",
                             estado_causa="CONFIRMADA", causa_confirmada=CAUSA_NORMAL, confirmada_en=ahora, confirmada_por=usuario.id))
    db.commit()
    return {"revisados": len(dias)}


@router.post("/api/registros/{registro_id}/revision")
def revisar(registro_id: int, body: RevisionIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    registro, lote = _registro_con_bajas(db, registro_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if db.query(RevisionBajas).filter(RevisionBajas.registro_id == registro.id).first():
        raise HTTPException(status_code=400, detail="Las bajas de ese día ya fueron evaluadas")
    if body.dictamen not in DICTAMENES:
        raise HTTPException(status_code=400, detail="Elige un dictamen válido")
    if body.causa not in CAUSAS:
        raise HTTPException(status_code=400, detail="Elige la causa probable de la lista")
    observaciones = body.observaciones.strip()
    if body.causa == "Otra causa" and len(observaciones) < 5:
        raise HTTPException(status_code=400, detail="Describe la causa en las observaciones")
    if body.dictamen == "BROTE" and len(observaciones) < 10:
        raise HTTPException(status_code=400, detail="En un posible brote, escribe qué observaste y qué debe hacer el personal")
    metodo = "VISITA" if body.dictamen == "VISITA" else body.metodo
    if metodo not in ("FOTOS", "LABORATORIO", "VISITA") or (metodo == "VISITA" and body.dictamen != "VISITA"):
        raise HTTPException(status_code=400, detail="Elige cómo se confirmará la causa")
    fecha_visita = None
    if body.dictamen == "VISITA":
        if body.fecha_visita is None:
            raise HTTPException(status_code=400, detail="Indica la fecha de la visita")
        if not date.today() <= body.fecha_visita <= date.today() + timedelta(days=DIAS_VISITA):
            raise HTTPException(status_code=400, detail=f"La visita debe ser desde hoy y dentro de los próximos {DIAS_VISITA} días")
        fecha_visita = body.fecha_visita
    if metodo == "LABORATORIO":
        m = body.muestra
        if m is None:
            raise HTTPException(status_code=400, detail="Indica qué muestra se envía al laboratorio")
        if m.tipo not in laboratorio.TIPOS or m.prueba not in laboratorio.PRUEBAS[m.tipo]:
            raise HTTPException(status_code=400, detail="Elige el análisis y la prueba de la lista")

    ahora = datetime.now()
    confirmada = metodo == "FOTOS"
    revision = RevisionBajas(
        registro_id=registro.id, lote_id=lote.id, veterinario_id=usuario.id, dictamen=body.dictamen, causa=body.causa,
        observaciones=observaciones, fecha_visita=fecha_visita, creada_en=ahora, metodo=metodo,
        estado_causa="CONFIRMADA" if confirmada else "PROBABLE",
        causa_confirmada=body.causa if confirmada else None, confirmada_en=ahora if confirmada else None,
        confirmada_por=usuario.id if confirmada else None,
    )
    dia = f"bajas del {registro.fecha:%d/%m/%Y}: {registro.mortalidad} aves"
    if metodo == "LABORATORIO":
        muestra = MuestraLaboratorio(
            lote_id=lote.id, tipo=body.muestra.tipo, prueba=body.muestra.prueba, laboratorio=body.muestra.laboratorio.strip(),
            fecha_toma=date.today(), muestras=body.muestra.muestras, estado="ENVIADA", veterinario_id=usuario.id, creada_en=ahora,
            motivo=f"{dia.capitalize()}. Causa probable: {body.causa}.")
        db.add(muestra)
        db.flush()
        revision.muestra_id = muestra.id
    db.add(revision)
    evidencias.vincular_revision(db, lote, registro.id, body.adjuntos, usuario)

    # Las alertas de ese día (mortalidad sobre el umbral o bajas enviadas por el personal) quedan atendidas con el dictamen.
    for alerta in db.query(Alerta).filter(
        Alerta.lote_id == lote.id, Alerta.tipo == "SALUD", Alerta.estado != "ATENDIDA", Alerta.fecha_ref == registro.fecha,
        Alerta.mensaje.startswith("Mortalidad") | Alerta.mensaje.startswith("Bajas enviadas"),
    ):
        alerta.estado = "ATENDIDA"
        alerta.observacion = f"{DICTAMENES[body.dictamen]}: {body.causa}."
        alerta.atendida_por = usuario.id

    nuevas = []
    if body.dictamen == "VISITA":
        # Queda en la agenda de visitas técnicas, donde el veterinario registrará su informe (con él confirma la causa).
        revision.visita_id = visitas.programar_desde_bajas(
            db, lote, usuario.id, fecha_visita, f"{dia.capitalize()}. Causa probable: {body.causa}." + (f" {observaciones}" if observaciones else "")).id
        nuevas.append(Alerta(
            lote_id=lote.id, tipo="VISITA", estado="NUEVA", requiere_veterinario=0, observacion="", creada_en=ahora,
            mensaje=f"Visita del veterinario el {fecha_visita:%d/%m/%Y} ({dia}). Causa probable: {body.causa}."
                    + (f" {observaciones}" if observaciones else ""),
        ))
    elif body.dictamen == "BROTE":
        nuevas.append(Alerta(
            lote_id=lote.id, tipo="SALUD", estado="NUEVA", requiere_veterinario=0, observacion="", creada_en=ahora,
            mensaje=f"Posible brote ({dia}). Causa probable: {body.causa}. Indicación del veterinario: {observaciones}",
        ))
    db.add_all(nuevas)
    db.commit()
    notificar_alertas(db, nuevas)
    return {"ok": True, "dictamen": body.dictamen, "metodo": metodo}


@router.post("/api/registros/{registro_id}/revision/confirmar")
def confirmar(registro_id: int, body: ConfirmacionIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    """Con el resultado del laboratorio o el informe de la visita, el veterinario confirma la causa (puede ser otra)."""
    registro, lote = _registro_con_bajas(db, registro_id, usuario)
    revision = db.query(RevisionBajas).filter(RevisionBajas.registro_id == registro.id).first()
    if revision is None:
        raise HTTPException(status_code=400, detail="Primero deja el dictamen de esas bajas")
    if revision.estado_causa != "PROBABLE":
        raise HTTPException(status_code=400, detail="La causa de esas bajas ya está confirmada")
    muestra = db.get(MuestraLaboratorio, revision.muestra_id) if revision.muestra_id else None
    visita = db.get(VisitaTecnica, revision.visita_id) if revision.visita_id else None
    if not _evidencia_lista(revision, muestra, visita):
        raise HTTPException(status_code=400, detail="Todavía no está el resultado del laboratorio" if revision.metodo == "LABORATORIO"
                            else "Primero registra el informe de la visita")
    if body.causa not in CAUSAS:
        raise HTTPException(status_code=400, detail="Elige la causa de la lista")
    revision.estado_causa = "CONFIRMADA"
    revision.causa_confirmada = body.causa
    revision.confirmacion = body.detalle.strip()
    revision.confirmada_en = datetime.now()
    revision.confirmada_por = usuario.id
    como = "laboratorio" if revision.metodo == "LABORATORIO" else "visita al galpón"
    alerta = Alerta(lote_id=lote.id, tipo="SALUD", estado="NUEVA", requiere_veterinario=0, observacion="", creada_en=datetime.now(),
                    mensaje=f"Causa confirmada ({como}) de las bajas del {registro.fecha:%d/%m/%Y} ({registro.mortalidad} aves): "
                            f"{body.causa}. {revision.confirmacion}")
    db.add(alerta)
    db.commit()
    notificar_alertas(db, [alerta])
    return listar(lote.id, db, usuario)


def por_confirmar_listas(db: Session, lote_id: int) -> int:
    """Causas probables que ya tienen su resultado de laboratorio o su visita hecha (para la bandeja)."""
    revisiones = db.query(RevisionBajas).filter(RevisionBajas.lote_id == lote_id, RevisionBajas.estado_causa == "PROBABLE").all()
    return sum(1 for r in revisiones if _evidencia_lista(
        r, db.get(MuestraLaboratorio, r.muestra_id) if r.muestra_id else None, db.get(VisitaTecnica, r.visita_id) if r.visita_id else None))
