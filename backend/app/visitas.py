"""Visita técnica del veterinario al galpón, al estilo de las apps de salud avícola (Aviapp, PoultryView):

- Puntuaciones de bienestar en una muestra de aves: cuántas aves recibió cada puntaje.
- Necropsia por sistemas: cuántas aves necropsiadas tenían cada lesión, y su prevalencia.
- Condiciones del galpón (cama, bebederos, ventilación…), hallazgos y recomendaciones.
- Informe en PDF; el productor confirma que lo leyó.

Una visita nace PROGRAMADA (a mano o desde el dictamen «Requiere visita» de la revisión de bajas) y pasa a REALIZADA
cuando el veterinario registra los resultados. También se puede registrar directamente como realizada.
"""
import json
from datetime import date, datetime, timedelta
from html import escape
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import evidencias
from .db import get_db
from .logic import dia_vida
from .models import Alerta, Lote, Usuario, VisitaTecnica
from .notifications import notificar_alertas
from .security import require

router = APIRouter()
cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")
veterinario = require("VETERINARIO")
productor = require("PRODUCTOR")

MOTIVOS = {"RUTINA": "Visita de rutina", "SEGUIMIENTO": "Seguimiento de un problema", "BAJAS": "Por las bajas del día"}

# Puntuaciones por ave. «indice» dice cómo se resume el módulo en el informe.
MODULOS = {
    "pododermatitis": {"nombre": "Pododermatitis (almohadilla plantar)", "puntajes": ["0 · sana", "1 · leve", "2 · severa"],
                       "indice": "SUECO", "ayuda": "Revisa la planta de ambas patas. Índice = (0,5 × leves + 2 × severas) / aves × 100 (0 a 200)."},
    "marcha": {"nombre": "Marcha (cojera)", "puntajes": ["0", "1", "2", "3", "4", "5"], "indice": "DESDE_3",
               "ayuda": "Escala de 0 (camina normal) a 5 (no puede caminar). Se informa el % de aves con 3 o más."},
    "tarso": {"nombre": "Quemaduras de tarso", "puntajes": ["0 · sin lesión", "1 · leve", "2 · severa"], "indice": "DESDE_1",
              "ayuda": "Se informa el % de aves con alguna quemadura en el tarso."},
    "plumaje": {"nombre": "Suciedad del plumaje", "puntajes": ["0 · limpio", "1", "2", "3 · muy sucio"], "indice": "DESDE_2",
                "ayuda": "Pecho y vientre. Se informa el % de aves con 2 o más (indica cama húmeda)."},
}
# Índice sueco de pododermatitis: hasta 40 bueno, hasta 80 aceptable, más es un problema de cama.
PODO_BUENO, PODO_ACEPTABLE = 40, 80

SISTEMAS = {
    "Cardiovascular": ["Síndrome ascítico", "Hidropericardio", "Hipertrofia del ventrículo derecho"],
    "Respiratorio": ["Traqueítis", "Aerosaculitis", "Neumonía", "Exceso de moco"],
    "Digestivo": ["Enteritis", "Lesiones de coccidiosis", "Hígado graso o pálido", "Contenido intestinal anormal", "Erosión de molleja"],
    "Inmunológico": ["Bolsa de Fabricio atrofiada", "Bolsa de Fabricio con hemorragias", "Timo atrofiado"],
    "Locomotor": ["Discondroplasia tibial", "Necrosis de cabeza femoral", "Artritis o tenosinovitis", "Huesos blandos"],
    "Piel": ["Celulitis", "Dermatitis", "Hematomas"],
    "Urogenital": ["Riñones inflamados", "Depósitos de uratos"],
    "Nervioso y ojos": ["Tortícolis o temblores", "Ojos con lesiones"],
}
LESIONES = {lesion for lista in SISTEMAS.values() for lesion in lista}

INSTALACIONES = {"cama": "Cama", "bebederos": "Bebederos", "comederos": "Comederos", "ventilacion": "Ventilación",
                 "amoniaco": "Olor a amoníaco", "temperatura": "Temperatura", "densidad": "Densidad de aves"}
CONDICIONES = {"BIEN": "Bien", "REGULAR": "Regular", "MAL": "Mal"}


class VisitaIn(BaseModel):
    fecha: date
    motivo: str = "RUTINA"
    motivo_detalle: str = Field(default="", max_length=500)


class ResultadoIn(BaseModel):
    fecha: date
    estado_lote: str
    aves_muestra: int = Field(ge=1, le=500)
    puntuaciones: dict[str, list[int]] = Field(default_factory=dict)
    aves_necropsia: int | None = Field(default=None, ge=0, le=100)
    necropsia: dict[str, int] = Field(default_factory=dict)
    instalaciones: dict[str, str] = Field(default_factory=dict)
    hallazgos: str = Field(default="", max_length=3000)
    recomendaciones: str = Field(min_length=5, max_length=3000)


class NuevaRealizadaIn(ResultadoIn):
    motivo: str = "RUTINA"
    motivo_detalle: str = Field(default="", max_length=500)


def indice(modulo: str, conteos: list[int]) -> dict | None:
    """Resumen de un módulo de puntuación: aves puntuadas, valor del índice y su lectura."""
    total = sum(conteos)
    if not total:
        return None
    tipo = MODULOS[modulo]["indice"]
    if tipo == "SUECO":
        valor = round((0.5 * conteos[1] + 2 * conteos[2]) / total * 100)
        nivel = "BUENO" if valor <= PODO_BUENO else "ACEPTABLE" if valor <= PODO_ACEPTABLE else "PROBLEMA"
        return {"aves": total, "valor": valor, "unidad": "puntos (índice sueco)", "nivel": nivel}
    desde = {"DESDE_1": 1, "DESDE_2": 2, "DESDE_3": 3}[tipo]
    return {"aves": total, "valor": round(sum(conteos[desde:]) / total * 100, 1), "unidad": f"% con {desde} o más", "nivel": None}


def _validar(body: ResultadoIn, lote: Lote) -> None:
    if body.estado_lote not in ("SANO", "ENFERMO"):
        raise HTTPException(status_code=400, detail="Indica si el lote está sano o enfermo")
    if body.fecha < lote.fecha_ingreso or body.fecha > date.today():
        raise HTTPException(status_code=400, detail="La fecha de la visita queda fuera del lote")
    for modulo, conteos in body.puntuaciones.items():
        if modulo not in MODULOS:
            raise HTTPException(status_code=400, detail="Módulo de puntuación no válido")
        if len(conteos) != len(MODULOS[modulo]["puntajes"]) or any(n < 0 for n in conteos):
            raise HTTPException(status_code=400, detail=f"Revisa los puntajes de {MODULOS[modulo]['nombre'].lower()}")
        if sum(conteos) > body.aves_muestra:
            raise HTTPException(status_code=400, detail=f"En {MODULOS[modulo]['nombre'].lower()} hay más aves que en la muestra ({body.aves_muestra})")
    if body.necropsia:
        if not body.aves_necropsia:
            raise HTTPException(status_code=400, detail="Indica cuántas aves necropsiaste")
        for lesion, aves in body.necropsia.items():
            if lesion not in LESIONES:
                raise HTTPException(status_code=400, detail="Lesión no válida")
            if not 0 < aves <= body.aves_necropsia:
                raise HTTPException(status_code=400, detail=f"«{lesion}»: entre 1 y {body.aves_necropsia} aves")
    for clave, valor in body.instalaciones.items():
        if clave not in INSTALACIONES or valor not in CONDICIONES:
            raise HTTPException(status_code=400, detail="Condición del galpón no válida")


def _aplicar(v: VisitaTecnica, body: ResultadoIn) -> None:
    v.fecha = body.fecha
    v.estado = "REALIZADA"
    v.estado_lote = body.estado_lote
    v.aves_muestra = body.aves_muestra
    v.puntuaciones = json.dumps({m: c for m, c in body.puntuaciones.items() if sum(c)})
    v.aves_necropsia = body.aves_necropsia if body.necropsia else None
    v.necropsia = json.dumps(body.necropsia)
    v.instalaciones = json.dumps(body.instalaciones)
    v.hallazgos = body.hallazgos.strip()
    v.recomendaciones = body.recomendaciones.strip()
    v.realizada_en = datetime.now()


def _avisar(db: Session, v: VisitaTecnica) -> list[Alerta]:
    """Al registrar los resultados, el productor recibe el aviso con las recomendaciones."""
    texto = v.recomendaciones if len(v.recomendaciones) <= 220 else v.recomendaciones[:217] + "…"
    alerta = Alerta(lote_id=v.lote_id, tipo="VISITA", estado="NUEVA", requiere_veterinario=0, observacion="", creada_en=datetime.now(),
                    mensaje=f"Informe de la visita del {v.fecha:%d/%m/%Y} ({'lote enfermo' if v.estado_lote == 'ENFERMO' else 'lote sano'}). Recomendaciones: {texto}")
    db.add(alerta)
    return [alerta]


def _visita(v: VisitaTecnica, lote: Lote, nombres: dict) -> dict:
    puntuaciones = json.loads(v.puntuaciones or "{}")
    necropsia = json.loads(v.necropsia or "{}")
    instalaciones = json.loads(v.instalaciones or "{}")
    return {
        "id": v.id, "fecha": v.fecha.isoformat(), "dia": (v.fecha - lote.fecha_ingreso).days, "estado": v.estado,
        "motivo": v.motivo, "motivo_nombre": MOTIVOS.get(v.motivo, v.motivo), "motivo_detalle": v.motivo_detalle,
        "estado_lote": v.estado_lote, "aves_muestra": v.aves_muestra, "veterinario": nombres.get(v.veterinario_id, ""),
        "puntuaciones": [
            {"modulo": m, "nombre": MODULOS[m]["nombre"], "puntajes": MODULOS[m]["puntajes"], "conteos": c, **(indice(m, c) or {})}
            for m, c in puntuaciones.items() if m in MODULOS
        ],
        "aves_necropsia": v.aves_necropsia,
        "necropsia": [
            {"sistema": s, "lesion": l, "aves": necropsia[l], "prevalencia": round(necropsia[l] / v.aves_necropsia * 100, 1)}
            for s, lista in SISTEMAS.items() for l in lista if l in necropsia and v.aves_necropsia
        ],
        "instalaciones": [{"clave": k, "nombre": INSTALACIONES[k], "valor": instalaciones[k]} for k in INSTALACIONES if k in instalaciones],
        "hallazgos": v.hallazgos, "recomendaciones": v.recomendaciones,
        "leida_en": v.leida_en.isoformat(timespec="minutes") if v.leida_en else None,
        "realizada_en": v.realizada_en.isoformat(timespec="minutes") if v.realizada_en else None,
    }


def _nombres(db: Session, ids: set[int]) -> dict:
    return {u.id: u.nombre for u in db.query(Usuario).filter(Usuario.id.in_(ids or {0}))}


def programar_desde_bajas(db: Session, lote: Lote, veterinario_id: int, fecha: date, detalle: str) -> VisitaTecnica:
    """El dictamen «Requiere visita» de la revisión de bajas deja la visita programada (con su informe se confirma la causa)."""
    visita = VisitaTecnica(lote_id=lote.id, veterinario_id=veterinario_id, fecha=fecha, estado="PROGRAMADA", motivo="BAJAS",
                           motivo_detalle=detalle, creada_en=datetime.now())
    db.add(visita)
    db.flush()
    return visita


def _cargar(db: Session, visita_id: int, usuario: Usuario) -> tuple[VisitaTecnica, Lote]:
    v = db.get(VisitaTecnica, visita_id)
    if v is None:
        raise HTTPException(status_code=404, detail="Visita no encontrada")
    return v, evidencias._lote_del_usuario(db, v.lote_id, usuario)


@router.get("/api/catalogo/visitas")
def catalogo(_: Usuario = Depends(cliente)):
    return {"motivos": MOTIVOS, "modulos": MODULOS, "sistemas": SISTEMAS, "instalaciones": INSTALACIONES, "condiciones": CONDICIONES,
            "podo_bueno": PODO_BUENO, "podo_aceptable": PODO_ACEPTABLE}


@router.get("/api/lotes/{lote_id}/visitas")
def listar(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    visitas = db.query(VisitaTecnica).filter(VisitaTecnica.lote_id == lote.id).order_by(VisitaTecnica.fecha.desc(), VisitaTecnica.id.desc()).all()
    nombres = _nombres(db, {v.veterinario_id for v in visitas})
    return {"activo": lote.estado == "ACTIVO", "dia_vida": dia_vida(lote), "visitas": [_visita(v, lote, nombres) for v in visitas]}


@router.post("/api/lotes/{lote_id}/visitas")
def programar(lote_id: int, body: VisitaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if body.motivo not in MOTIVOS:
        raise HTTPException(status_code=400, detail="Motivo no válido")
    if not date.today() <= body.fecha <= date.today() + timedelta(days=30):
        raise HTTPException(status_code=400, detail="Programa la visita desde hoy y dentro de los próximos 30 días")
    db.add(VisitaTecnica(lote_id=lote.id, veterinario_id=usuario.id, fecha=body.fecha, estado="PROGRAMADA", motivo=body.motivo,
                         motivo_detalle=body.motivo_detalle.strip(), creada_en=datetime.now()))
    db.commit()
    return listar(lote_id, db, usuario)


@router.post("/api/lotes/{lote_id}/visitas/realizada")
def registrar_realizada(lote_id: int, body: NuevaRealizadaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    """Visita no programada: se registra directamente con sus resultados."""
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if body.motivo not in MOTIVOS:
        raise HTTPException(status_code=400, detail="Motivo no válido")
    _validar(body, lote)
    v = VisitaTecnica(lote_id=lote.id, veterinario_id=usuario.id, fecha=body.fecha, motivo=body.motivo,
                      motivo_detalle=body.motivo_detalle.strip(), creada_en=datetime.now())
    _aplicar(v, body)
    db.add(v)
    nuevas = _avisar(db, v)
    db.commit()
    notificar_alertas(db, nuevas)
    return listar(lote_id, db, usuario)


@router.post("/api/visitas/{visita_id}/resultados")
def registrar_resultados(visita_id: int, body: ResultadoIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    v, lote = _cargar(db, visita_id, usuario)
    if v.estado != "PROGRAMADA":
        raise HTTPException(status_code=400, detail="Esa visita ya tiene su informe")
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    _validar(body, lote)
    v.veterinario_id = usuario.id
    _aplicar(v, body)
    nuevas = _avisar(db, v)
    db.commit()
    notificar_alertas(db, nuevas)
    return listar(lote.id, db, usuario)


@router.delete("/api/visitas/{visita_id}")
def cancelar(visita_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    v, lote = _cargar(db, visita_id, usuario)
    if v.estado != "PROGRAMADA":
        raise HTTPException(status_code=400, detail="Solo se puede cancelar una visita programada")
    db.delete(v)
    db.commit()
    return listar(lote.id, db, usuario)


@router.post("/api/visitas/{visita_id}/leida")
def marcar_leida(visita_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(productor)):
    v, lote = _cargar(db, visita_id, usuario)
    if v.estado != "REALIZADA":
        raise HTTPException(status_code=400, detail="La visita todavía no tiene informe")
    if v.leida_en is None:
        v.leida_en = datetime.now()
        for alerta in db.query(Alerta).filter(Alerta.lote_id == lote.id, Alerta.tipo == "VISITA", Alerta.estado != "ATENDIDA",
                                               Alerta.mensaje.startswith(f"Informe de la visita del {v.fecha:%d/%m/%Y}")):
            alerta.estado = "ATENDIDA"
            alerta.observacion = "Informe leído por el productor."
            alerta.atendida_por = usuario.id
        db.commit()
    return listar(lote.id, db, usuario)


@router.get("/api/visitas/{visita_id}/informe.pdf")
def informe(visita_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    v, lote = _cargar(db, visita_id, usuario)
    if v.estado != "REALIZADA":
        raise HTTPException(status_code=400, detail="La visita todavía no tiene informe")
    datos = _visita(v, lote, _nombres(db, {v.veterinario_id}))
    return StreamingResponse(_pdf(lote, datos), media_type="application/pdf",
                             # Solo caracteres ASCII: una tilde («Galpón») rompe la cabecera de la descarga.
                             headers={"Content-Disposition": f'attachment; filename="visita_lote{lote.id}_{v.fecha:%Y%m%d}.pdf"'})


def _pdf(lote: Lote, d: dict) -> BytesIO:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    salida = BytesIO()
    doc = SimpleDocTemplate(salida, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
                            title=f"Visita técnica {d['fecha']} - AviSmart")
    e = getSampleStyleSheet()
    estilo = TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d3cc")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef4ef")),
                         ("FONTSIZE", (0, 0), (-1, -1), 9), ("VALIGN", (0, 0), (-1, -1), "TOP")])
    fecha_txt = date.fromisoformat(d["fecha"]).strftime("%d/%m/%Y")
    el = [
        Paragraph("AviSmart · Informe de visita técnica", e["Title"]),
        Paragraph(f"{lote.galpon.granja.nombre} · {lote.galpon.nombre} · {lote.linea}", e["Heading2"]),
        Table([["Fecha", fecha_txt, "Día de vida", d["dia"]],
               ["Veterinario", d["veterinario"], "Motivo", d["motivo_nombre"]],
               ["Estado del lote", "Enfermo" if d["estado_lote"] == "ENFERMO" else "Sano", "Aves en la muestra", d["aves_muestra"]]],
              colWidths=[34 * mm, 54 * mm, 34 * mm, 54 * mm], style=TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d3cc")), ("FONTSIZE", (0, 0), (-1, -1), 9)])),
    ]
    texto = lambda s: escape(s).replace("\n", "<br/>")  # noqa: E731 — lo escrito por el usuario no debe romper el PDF
    if d["motivo_detalle"]:
        el.append(Paragraph(f"Motivo: {texto(d['motivo_detalle'])}", e["BodyText"]))
    if d["puntuaciones"]:
        filas = [["Módulo", "Aves por puntaje", "Resultado"]]
        for p in d["puntuaciones"]:
            reparto = " · ".join(f"{etq.split(' ')[0]}: {n}" for etq, n in zip(p["puntajes"], p["conteos"]))
            nivel = {"BUENO": " (bueno)", "ACEPTABLE": " (aceptable)", "PROBLEMA": " (problema)"}.get(p.get("nivel") or "", "")
            filas.append([p["nombre"], reparto, f"{p['valor']} {p['unidad']}{nivel}"])
        el += [Spacer(1, 4 * mm), Paragraph("Puntuaciones de bienestar", e["Heading3"]), Table(filas, colWidths=[56 * mm, 70 * mm, 50 * mm], style=estilo)]
    if d["necropsia"]:
        filas = [["Sistema", "Lesión", "Aves", "Prevalencia"]] + [[n["sistema"], n["lesion"], n["aves"], f"{n['prevalencia']} %"] for n in d["necropsia"]]
        el += [Spacer(1, 4 * mm), Paragraph(f"Necropsia ({d['aves_necropsia']} aves)", e["Heading3"]),
               Table(filas, colWidths=[40 * mm, 76 * mm, 24 * mm, 36 * mm], style=estilo)]
    if d["instalaciones"]:
        filas = [["Galpón", "Condición"]] + [[i["nombre"], CONDICIONES[i["valor"]]] for i in d["instalaciones"]]
        el += [Spacer(1, 4 * mm), Paragraph("Condiciones del galpón", e["Heading3"]), Table(filas, colWidths=[80 * mm, 40 * mm], style=estilo)]
    if d["hallazgos"]:
        el += [Spacer(1, 4 * mm), Paragraph("Hallazgos", e["Heading3"]), Paragraph(texto(d["hallazgos"]), e["BodyText"])]
    el += [Spacer(1, 4 * mm), Paragraph("Recomendaciones", e["Heading3"]), Paragraph(texto(d["recomendaciones"]), e["BodyText"])]
    if d["leida_en"]:
        el.append(Paragraph(f"Leído por el productor el {datetime.fromisoformat(d['leida_en']):%d/%m/%Y %H:%M}.", e["Italic"]))
    doc.build(el)
    salida.seek(0)
    return salida
