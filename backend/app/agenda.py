"""Calendario y pantalla «Hoy»: las fechas que ya están en los datos de cada lote, juntas en un solo lugar.

Nadie carga eventos a mano. Salen de:
- Producción: ingreso de pollitos, saca prevista (día de saca del lote) y cierre.
- Sanidad: vacunas (fecha propuesta, programada o aplicada), tratamientos (inicio y fin de carencia), visitas del
  veterinario, muestras de laboratorio (envío, resultado esperado y resultado) y vencimiento de medicamentos.
- Alimento: el día en que empieza cada fase del plan de alimento.
- Bioseguridad: inspecciones (hechas y la próxima recomendada) y vacío sanitario (galpón listo tras DIAS_VACIO días).

«Hoy» toma esas fechas y las convierte en tareas con un botón que lleva a la pantalla donde se resuelven.
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from . import bioseguridad, catalogo, clima_local, inventario, laboratorio, noticias, sunat
from .db import get_db
from .logic import dia_vida, fechas_tratamiento
from .models import (
    Alerta, FaseAlimento, Galpon, Granja, IngresoMedicamento, InspeccionBioseguridad, Lote, MuestraLaboratorio,
    RegistroDiario, SalidaMedicamento, Tratamiento, Usuario, Vacunacion, VisitaTecnica,
)
from .security import organizacion_de, require
from .visitas import MOTIVOS

router = APIRouter()
cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")

EDAD_SACA = 42  # lotes antiguos sin edad de saca anotada
DIAS_RANGO_MAX = 100  # un mes con sus bordes cabe de sobra
DIAS_PROXIMOS = 7
DIAS_AVISO_SACA = 3
CATEGORIAS = ("PRODUCCION", "SANIDAD", "ALIMENTO", "BIOSEGURIDAD")


def edad_saca(lote: Lote) -> int:
    return lote.edad_saca_dias or EDAD_SACA


def fecha_saca(lote: Lote) -> date:
    return lote.fecha_ingreso + timedelta(days=edad_saca(lote))


def _lotes(db: Session, org: int) -> list[Lote]:
    return (
        db.query(Lote).join(Galpon, Lote.galpon_id == Galpon.id).join(Granja, Galpon.granja_id == Granja.id)
        .options(joinedload(Lote.galpon).joinedload(Galpon.granja))
        .filter(Granja.organizacion_id == org).all()
    )


def _evento(clave: str, fecha: date, categoria: str, titulo: str, detalle: str = "", lote: Lote | None = None,
            enlace: str = "", granja: Granja | None = None) -> dict:
    return {
        "id": clave, "fecha": fecha.isoformat(), "categoria": categoria, "titulo": titulo, "detalle": detalle,
        "lote_id": lote.id if lote else None,
        "galpon": lote.galpon.nombre if lote else None,
        "granja": lote.galpon.granja.nombre if lote else (granja.nombre if granja else None),
        "enlace": enlace,
    }


def _fases(db: Session, lote: Lote) -> list[tuple[str, int]]:
    """Fases del plan del lote (sin crearlo si aún no tiene: es una consulta)."""
    fases = db.query(FaseAlimento).filter(FaseAlimento.lote_id == lote.id).order_by(FaseAlimento.dia_desde).all()
    if fases:
        return [(f.nombre, f.dia_desde) for f in fases]
    return [(f["nombre"], f["dia_desde"]) for f in catalogo.FASES_ALIMENTO]


def eventos(db: Session, org: int, desde: date, hasta: date, hoy: date | None = None) -> list[dict]:
    """Eventos de la organización entre dos fechas (ambas incluidas), ordenados por fecha."""
    hoy = hoy or date.today()
    lotes = _lotes(db, org)
    por_id = {l.id: l for l in lotes}
    ids = list(por_id) or [0]
    salida: list[dict] = []

    def agregar(e: dict) -> None:
        if desde.isoformat() <= e["fecha"] <= hasta.isoformat():
            salida.append(e)

    # Galpones con un lote más nuevo que el cerrado: su vacío ya terminó.
    ultimo_por_galpon: dict[int, Lote] = {}
    for l in sorted(lotes, key=lambda l: l.fecha_ingreso):
        ultimo_por_galpon[l.galpon_id] = l

    for l in lotes:
        g = l.galpon.nombre
        agregar(_evento(f"ingreso-{l.id}", l.fecha_ingreso, "PRODUCCION", f"Ingreso de pollitos · {g}",
                        f"{l.poblacion_inicial:,} pollitos {l.linea}.".replace(",", " "), l, "/lotes"))
        if l.estado == "ACTIVO":
            saca = fecha_saca(l)
            agregar(_evento(f"saca-{l.id}", saca, "PRODUCCION", f"Saca prevista · {g}",
                            f"Día {edad_saca(l)}, según la edad de saca anotada al abrir el lote.", l, "/lotes"))
            listo = saca + timedelta(days=bioseguridad.DIAS_VACIO)
            agregar(_evento(f"listo-{l.id}", listo, "BIOSEGURIDAD", f"{g} listo para otro lote",
                            f"Si se saca el {saca.strftime('%d/%m')} y se registra la limpieza: {bioseguridad.DIAS_VACIO} días de vacío.",
                            l, "/bioseguridad"))
            for nombre, dia in _fases(db, l):
                if dia <= 0:
                    continue
                agregar(_evento(f"fase-{l.id}-{nombre}", l.fecha_ingreso + timedelta(days=dia), "ALIMENTO",
                                f"Empieza el alimento {nombre} · {g}", f"Día {dia} del plan de alimento.", l, "/alimentacion"))
        elif l.fecha_cierre:
            agregar(_evento(f"cierre-{l.id}", l.fecha_cierre, "PRODUCCION", f"Saca y cierre · {g}", "Lote cerrado.", l, "/lotes"))
            if ultimo_por_galpon.get(l.galpon_id) is l:
                agregar(_evento(f"vacio-{l.id}", l.fecha_cierre + timedelta(days=1), "BIOSEGURIDAD", f"Empieza el vacío · {g}",
                                "Limpieza y desinfección del galpón.", l, "/bioseguridad"))
                agregar(_evento(f"listo-{l.id}", l.fecha_cierre + timedelta(days=bioseguridad.DIAS_VACIO), "BIOSEGURIDAD",
                                f"{g} listo para otro lote", f"Cumple {bioseguridad.DIAS_VACIO} días de vacío si la limpieza está registrada.",
                                l, "/bioseguridad"))

    for v in db.query(Vacunacion).filter(Vacunacion.lote_id.in_(ids)):
        l = por_id[v.lote_id]
        if v.estado in ("APLICADA", "VALIDADA") and v.fecha_aplicacion:
            agregar(_evento(f"vacuna-{v.id}", v.fecha_aplicacion, "SANIDAD", f"Vacuna {v.nombre} aplicada",
                            "Con conformidad del veterinario." if v.estado == "VALIDADA" else "Falta la conformidad del veterinario.", l, "/sanidad"))
        elif v.estado in ("PENDIENTE", "PROGRAMADA") and l.estado == "ACTIVO":
            detalle = "Fecha propuesta: falta que el veterinario la apruebe." if v.estado == "PENDIENTE" else "Fecha aprobada por el veterinario."
            agregar(_evento(f"vacuna-{v.id}", v.fecha_programada, "SANIDAD", f"Vacuna {v.nombre}", detalle, l, "/sanidad"))

    for t in db.query(Tratamiento).filter(Tratamiento.lote_id.in_(ids)):
        l = por_id[t.lote_id]
        if t.estado == "INDICADO":
            if l.estado == "ACTIVO":
                agregar(_evento(f"trat-{t.id}", t.fecha_inicio, "SANIDAD", f"Iniciar tratamiento: {t.medicamento}",
                                f"Indicado por el veterinario · {t.dosis}, {t.dias_tratamiento} días.", l, "/sanidad"))
            continue
        ultima, libre = fechas_tratamiento(t.fecha_inicio, t.dias_tratamiento, t.dias_carencia)
        agregar(_evento(f"trat-{t.id}", t.fecha_inicio, "SANIDAD", f"Tratamiento: {t.medicamento}",
                        f"{t.dias_tratamiento} días, hasta el {ultima.strftime('%d/%m')}.", l, "/sanidad"))
        if t.dias_carencia > 0:
            agregar(_evento(f"carencia-{t.id}", libre, "SANIDAD", f"Fin de carencia · {t.medicamento}",
                            "Desde este día las aves se pueden sacar al camal.", l, "/sanidad"))

    for v in db.query(VisitaTecnica).filter(VisitaTecnica.lote_id.in_(ids)):
        l = por_id[v.lote_id]
        if v.estado == "PROGRAMADA" and l.estado != "ACTIVO":
            continue
        titulo = "Visita del veterinario" if v.estado == "PROGRAMADA" else "Visita realizada"
        agregar(_evento(f"visita-{v.id}", v.fecha, "SANIDAD", f"{titulo} · {l.galpon.nombre}",
                        v.motivo_detalle or MOTIVOS.get(v.motivo, v.motivo), l, "/visitas"))

    for m in db.query(MuestraLaboratorio).filter(MuestraLaboratorio.lote_id.in_(ids)):
        l = por_id[m.lote_id]
        agregar(_evento(f"muestra-{m.id}", m.fecha_toma, "SANIDAD", f"Muestra enviada: {m.prueba}",
                        m.laboratorio or laboratorio.TIPOS.get(m.tipo, m.tipo), l, "/laboratorio"))
        if m.estado == "RESULTADO" and m.fecha_resultado:
            agregar(_evento(f"resultado-{m.id}", m.fecha_resultado, "SANIDAD", f"Resultado: {m.prueba}",
                            laboratorio.RESULTADOS.get(m.resultado or "", "Resultado registrado."), l, "/laboratorio"))
        elif m.estado == "ENVIADA":
            esperado = max(m.fecha_toma + timedelta(days=laboratorio.DIAS_ESPERA), hoy)
            agregar(_evento(f"resultado-{m.id}", esperado, "SANIDAD", f"Resultado esperado: {m.prueba}",
                            "Anótalo en Laboratorio cuando llegue.", l, "/laboratorio"))

    granjas = db.query(Granja).filter(Granja.organizacion_id == org).all()
    for granja in granjas:
        inspecciones = db.query(InspeccionBioseguridad).filter(InspeccionBioseguridad.granja_id == granja.id).all()
        for i in inspecciones:
            agregar(_evento(f"inspeccion-{i.id}", i.fecha, "BIOSEGURIDAD", "Inspección de bioseguridad",
                            f"Puntaje {i.puntaje:g} %.", None, "/bioseguridad", granja))
        if granja.galpones:
            ultima = max((i.fecha for i in inspecciones), default=None)
            proxima = max(ultima + timedelta(days=bioseguridad.DIAS_INSPECCION), hoy) if ultima else hoy
            agregar(_evento(f"inspeccion-proxima-{granja.id}", proxima, "BIOSEGURIDAD", "Toca inspección de bioseguridad",
                            f"Se recomienda una cada {bioseguridad.DIAS_INSPECCION} días.", None, "/bioseguridad", granja))

    ingresos = db.query(IngresoMedicamento).filter(IngresoMedicamento.organizacion_id == org).all()
    usado: dict[int, float] = {}
    for s in db.query(SalidaMedicamento).filter(SalidaMedicamento.ingreso_id.in_([i.id for i in ingresos] or [0])):
        usado[s.ingreso_id] = usado.get(s.ingreso_id, 0) + s.cantidad
    for i in ingresos:
        if i.cantidad - usado.get(i.id, 0) > 0:
            agregar(_evento(f"vence-{i.id}", i.vencimiento, "SANIDAD", f"Vence {i.medicamento}",
                            f"Lote del fabricante {i.lote_fabricante}. Quedan existencias.", None, "/medicamentos"))

    orden = {c: n for n, c in enumerate(CATEGORIAS)}
    salida.sort(key=lambda e: (e["fecha"], orden[e["categoria"]], e["titulo"]))
    return salida


@router.get("/api/agenda")
def agenda(desde: date = Query(...), hasta: date = Query(...), db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    if hasta < desde:
        raise HTTPException(status_code=400, detail="La fecha final no puede ser anterior a la inicial")
    if (hasta - desde).days > DIAS_RANGO_MAX:
        raise HTTPException(status_code=400, detail=f"Elige un rango de hasta {DIAS_RANGO_MAX} días")
    return {"desde": desde.isoformat(), "hasta": hasta.isoformat(), "hoy": date.today().isoformat(),
            "eventos": eventos(db, organizacion_de(usuario), desde, hasta)}


def _tarea(clave: str, prioridad: str, titulo: str, detalle: str, accion: str, enlace: str, lote: Lote | None = None) -> dict:
    return {"id": clave, "prioridad": prioridad, "titulo": titulo, "detalle": detalle, "accion": accion, "enlace": enlace,
            "lote_id": lote.id if lote else None, "galpon": lote.galpon.nombre if lote else None}


def _n(valor: float) -> str:
    """Número con coma decimal, como se escribe en Perú."""
    return f"{valor:g}".replace(".", ",")


def _dias(n: int) -> str:
    return f"{n} día{'s' if n != 1 else ''}"


def _cuando(fecha: date, hoy: date) -> str:
    n = (fecha - hoy).days
    return "hoy" if n == 0 else "mañana" if n == 1 else f"en {_dias(n)}"


def tareas(db: Session, usuario: Usuario, hoy: date) -> list[dict]:
    """Lo que hay que hacer hoy, de lo más urgente a lo informativo. Cada tarea lleva a su pantalla."""
    org = organizacion_de(usuario)
    rol = usuario.rol
    productor = rol == "PRODUCTOR"
    activos = sorted((l for l in _lotes(db, org) if l.estado == "ACTIVO"), key=lambda l: (l.galpon.granja.nombre, l.galpon.nombre))
    ids = [l.id for l in activos] or [0]
    lista: list[dict] = []

    con_registro = {r[0] for r in db.query(RegistroDiario.lote_id).filter(RegistroDiario.lote_id.in_(ids), RegistroDiario.fecha == hoy)}
    for l in activos:
        # El registro diario lo anota el personal; el veterinario no lo hace.
        if rol != "VETERINARIO" and l.fecha_ingreso <= hoy and l.id not in con_registro:
            quien = "Lo anota el operario: b" if productor else "B"
            lista.append(_tarea(f"registro-{l.id}", "ALTA", f"Falta el registro de hoy · {l.galpon.nombre}",
                                f"{quien}ajas, alimento, agua y peso del día {dia_vida(l, hoy)}.",
                                "Ver registro" if productor else "Registrar ahora", "/registro", l))

    # Alertas que atiende el personal (las del veterinario están en su bandeja).
    alertas = (db.query(Alerta).filter(Alerta.lote_id.in_(ids), Alerta.estado != "ATENDIDA", Alerta.requiere_veterinario == 0)
               .order_by(Alerta.creada_en.desc()).all())
    por_id = {l.id: l for l in activos}
    for a in alertas[:4]:
        lista.append(_tarea(f"alerta-{a.id}", "ALTA", a.mensaje, f"Alerta abierta · {por_id[a.lote_id].galpon.nombre}.",
                            "Atender", "/alertas", por_id[a.lote_id]))
    if len(alertas) > 4:
        lista.append(_tarea("alertas-mas", "ALTA", f"{len(alertas) - 4} alertas abiertas más", "Revísalas en Alertas.", "Ver alertas", "/alertas"))

    for v in (db.query(Vacunacion).filter(Vacunacion.lote_id.in_(ids), Vacunacion.estado == "PROGRAMADA", Vacunacion.fecha_programada <= hoy)
              .order_by(Vacunacion.fecha_programada)):
        l = por_id[v.lote_id]
        atraso = (hoy - v.fecha_programada).days
        lista.append(_tarea(f"vacuna-{v.id}", "ALTA", f"Aplicar la vacuna {v.nombre} · {l.galpon.nombre}",
                            "Tocaba hoy." if atraso == 0 else f"Atrasada {_dias(atraso)}.", "Registrar aplicación", "/sanidad", l))
    for t in db.query(Tratamiento).filter(Tratamiento.lote_id.in_(ids), Tratamiento.estado == "INDICADO", Tratamiento.fecha_inicio <= hoy):
        l = por_id[t.lote_id]
        lista.append(_tarea(f"trat-{t.id}", "ALTA", f"Iniciar el tratamiento con {t.medicamento} · {l.galpon.nombre}",
                            f"Indicado por el veterinario: {t.dosis}, {_dias(t.dias_tratamiento)}.", "Iniciar", "/sanidad", l))

    for l in activos:
        saca = fecha_saca(l)
        faltan = (saca - hoy).days
        carencias = [fechas_tratamiento(t.fecha_inicio, t.dias_tratamiento, t.dias_carencia)[1]
                     for t in db.query(Tratamiento).filter(Tratamiento.lote_id == l.id, Tratamiento.estado != "INDICADO")]
        libre = max(carencias, default=None)
        if faltan < 0 and productor:
            lista.append(_tarea(f"saca-{l.id}", "ALTA", f"La saca del {l.galpon.nombre} estaba prevista el {saca.strftime('%d/%m')}",
                                f"El lote va en el día {dia_vida(l, hoy)}. Cuando salgan las aves, cierra el lote.", "Cerrar el lote", "/lotes", l))
        elif 0 <= faltan <= DIAS_AVISO_SACA:
            if libre and libre > saca:
                detalle, prioridad = f"Ojo: la carencia termina el {libre.strftime('%d/%m')}, después de la saca.", "ALTA"
            elif libre:
                detalle, prioridad = f"La carencia terminó el {libre.strftime('%d/%m')}: se puede sacar ese día.", "MEDIA"
            else:
                detalle, prioridad = "Sin carencias pendientes.", "MEDIA"
            lista.append(_tarea(f"saca-{l.id}", prioridad, f"Saca {_cuando(saca, hoy)} · {l.galpon.nombre} (día {edad_saca(l)})", detalle,
                                "Preparar cierre" if productor else "Ver lote", "/lotes" if productor else "/panel", l))

        dia_manana = dia_vida(l, hoy) + 1
        for nombre, desde in _fases(db, l):
            if desde in (dia_manana - 1, dia_manana) and desde > 0:
                cuando = "Hoy empieza" if desde == dia_manana - 1 else "Mañana empieza"
                lista.append(_tarea(f"fase-{l.id}-{nombre}", "MEDIA", f"{cuando} el alimento {nombre} · {l.galpon.nombre}",
                                    "Revisa que haya sacos de esa fase en la bodega.", "Ver bodega", "/bodega", l))

        inv = inventario.resumen(db, l)
        if inv and inv["con_movimientos"] and inv["alcanza_dias"] is not None:
            sacos = f"{_n(inv['sacos'])} sacos" if inv["sacos"] is not None else f"{_n(inv['existencias_kg'])} kg"
            if inv["alcanza_dias"] <= inv["dias_aviso"]:
                lista.append(_tarea(f"bodega-{l.id}", "ALTA", f"Queda alimento para {_n(inv['alcanza_dias'])} días · {l.galpon.nombre}",
                                    f"En la bodega hay {sacos}. Pide el siguiente pedido.", "Ver bodega", "/bodega", l))
            else:
                lista.append(_tarea(f"bodega-{l.id}", "BAJA", f"Bodega: {sacos}", f"Alcanzan unos {round(inv['alcanza_dias'])} días al consumo actual.",
                                    "Ver bodega", "/bodega", l))

    for v in (db.query(VisitaTecnica).filter(VisitaTecnica.lote_id.in_(ids), VisitaTecnica.estado == "PROGRAMADA",
                                               VisitaTecnica.fecha >= hoy, VisitaTecnica.fecha <= hoy + timedelta(days=1))):
        l = por_id[v.lote_id]
        lista.append(_tarea(f"visita-{v.id}", "MEDIA", f"{_cuando(v.fecha, hoy).capitalize()} viene el veterinario · {l.galpon.nombre}",
                            v.motivo_detalle or MOTIVOS.get(v.motivo, v.motivo), "Ver visitas", "/visitas", l))

    if productor:
        sin_leer = (db.query(VisitaTecnica).filter(VisitaTecnica.lote_id.in_(ids), VisitaTecnica.estado == "REALIZADA",
                                                   VisitaTecnica.leida_en.is_(None)).count())
        if sin_leer:
            lista.append(_tarea("visitas-leer", "MEDIA", f"{sin_leer} informe{'s' if sin_leer != 1 else ''} de visita sin leer",
                                "El veterinario dejó hallazgos y recomendaciones.", "Leer", "/visitas"))
        inicio = hoy.replace(day=1)
        sin_comprobante = [o for o in sunat._operaciones(db, org) if not o["comprobante"] and inicio <= o["fecha"] <= hoy]
        if sin_comprobante:
            n = len(sin_comprobante)
            lista.append(_tarea("sunat", "MEDIA", f"{n} compra{'s' if n != 1 else ''} o venta{'s' if n != 1 else ''} del mes sin comprobante",
                                "Anota la factura o boleta para el reporte del mes a SUNAT.", "Anotar", "/sunat"))

    if rol in ("PRODUCTOR", "OPERARIO"):
        for granja in db.query(Granja).filter(Granja.organizacion_id == org):
            for galpon in granja.galpones:
                estado = bioseguridad.estado_galpon(db, galpon, hoy)
                if estado["estado"] in ("SIN_LIMPIEZA", "INCOMPLETA") and ultimo_vacio_reciente(estado):
                    lista.append(_tarea(f"limpieza-{galpon.id}", "MEDIA", f"Registra la limpieza del {galpon.nombre}", estado["texto"],
                                        "Registrar limpieza", "/bioseguridad"))
            if productor and granja.galpones and bioseguridad.inspeccion_atrasada(db, granja.id):
                lista.append(_tarea(f"inspeccion-{granja.id}", "BAJA", f"Toca la inspección de bioseguridad · {granja.nombre}",
                                    f"Se recomienda una cada {bioseguridad.DIAS_INSPECCION} días.", "Inspeccionar", "/bioseguridad"))

    orden = {"ALTA": 0, "MEDIA": 1, "BAJA": 2}
    lista.sort(key=lambda t: orden[t["prioridad"]])
    return lista


def ultimo_vacio_reciente(estado: dict) -> bool:
    """Solo se pide la limpieza de galpones que se vaciaron hace poco (no de los que llevan meses parados)."""
    return estado.get("dias_vacio", 999) <= 60


def _lote_resumen(db: Session, l: Lote, hoy: date) -> dict:
    muertes = sum(r[0] for r in db.query(RegistroDiario.mortalidad).filter(RegistroDiario.lote_id == l.id))
    saca = fecha_saca(l)
    return {
        "id": l.id, "granja": l.galpon.granja.nombre, "galpon": l.galpon.nombre, "linea": l.linea, "dia_vida": dia_vida(l, hoy),
        "fecha_saca": saca.isoformat(), "dias_para_saca": (saca - hoy).days, "edad_saca": edad_saca(l),
        "aves_vivas": l.poblacion_inicial - muertes, "poblacion_inicial": l.poblacion_inicial,
    }


@router.get("/api/hoy")
def hoy(db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    dia = date.today()
    org = organizacion_de(usuario)
    activos = sorted((l for l in _lotes(db, org) if l.estado == "ACTIVO"), key=lambda l: (l.galpon.granja.nombre, l.galpon.nombre))
    proximos = [e for e in eventos(db, org, dia, dia + timedelta(days=DIAS_PROXIMOS), dia) if not e["id"].startswith("inspeccion-proxima")]
    return {
        "fecha": dia.isoformat(),
        "lotes": [_lote_resumen(db, l, dia) for l in activos],
        "tareas": tareas(db, usuario, dia),
        "proximos": proximos,
    }


@router.get("/api/hoy/clima")
def hoy_clima(lote_id: int | None = None, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    """Clima de la granja del lote elegido (o de la primera granja con ubicación) y su pronóstico de los próximos días."""
    org = organizacion_de(usuario)
    granja = None
    if lote_id is not None:
        lote = next((l for l in _lotes(db, org) if l.id == lote_id), None)
        if lote is None:
            raise HTTPException(status_code=404, detail="Lote no encontrado")
        granja = lote.galpon.granja
    if granja is None or granja.latitud is None:
        granja = next((g for g in db.query(Granja).filter(Granja.organizacion_id == org).order_by(Granja.id) if g.latitud is not None), granja)
    if granja is None or granja.latitud is None or granja.longitud is None:
        return {"disponible": False, "motivo": "Marca la ubicación de la granja en el mapa para ver el clima de la zona."}
    clima = clima_local.pronostico(granja.latitud, granja.longitud, granja.altitud_m)
    if clima is None:
        return {"disponible": False, "motivo": "No se pudo consultar el clima de la zona en este momento."}
    return {"disponible": True, "granja": granja.nombre, "ubicacion": granja.ubicacion, **clima}


@router.get("/api/hoy/noticias")
def hoy_noticias(usuario: Usuario = Depends(cliente)):
    """Noticias recientes del sector avícola peruano (vacío si no hay conexión)."""
    return {"noticias": noticias.recientes(), "mas": noticias.URL_MAS}
