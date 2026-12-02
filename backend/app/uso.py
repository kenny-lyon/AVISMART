"""Uso del sistema por cliente, para el equipo AviSmart (rol PLATAFORMA).

Solo actividad: cuántas veces entran, qué días se registró y si el registro diario está al día. Nunca valores
productivos (bajas, pesos, alimento): la plataforma no ve datos de las granjas.

Cobertura del registro: de los días en que el cliente tuvo un lote en campaña (desde el día siguiente al ingreso,
hasta ayer o hasta el cierre), en cuántos hay registro. Hoy no cuenta: el registro del día puede estar por hacerse.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .db import get_db
from .models import AccesoUsuario, Galpon, Granja, Lote, Organizacion, RegistroDiario, Usuario
from .security import require

router = APIRouter()
plataforma = require("PLATAFORMA")
PERIODOS = (7, 30, 90)
AL_DIA_PCT = 80  # cobertura mínima para estar «al día»
DIAS_SIN_USO = 3  # días seguidos sin registrar con un lote en campaña

# Orden de la tabla: primero los que necesitan una llamada del equipo.
ORDEN = {"SIN_USO": 0, "IRREGULAR": 1, "AL_DIA": 2, "SIN_LOTE": 3, "SUSPENDIDA": 4}


def _dias(desde: date, hasta: date):
    d = desde
    while d <= hasta:
        yield d
        d += timedelta(days=1)


def calcular(db: Session, dias: int, hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    ayer = hoy - timedelta(days=1)
    desde = hoy - timedelta(days=dias - 1)
    inicio = datetime.combine(desde, datetime.min.time())

    organizaciones = db.query(Organizacion).order_by(Organizacion.nombre.asc()).all()
    lotes = db.query(Lote, Granja.organizacion_id).join(Galpon, Lote.galpon_id == Galpon.id).join(Granja, Galpon.granja_id == Granja.id).all()
    lote_org = {lote.id: org for lote, org in lotes}
    # Días con registro (solo la fecha, nunca los valores), por lote.
    dias_con_registro: dict[int, set[date]] = defaultdict(set)
    ultimo_registro: dict[int, date] = {}
    for lote_id, fecha in db.query(RegistroDiario.lote_id, RegistroDiario.fecha).all():
        org = lote_org.get(lote_id)
        if org is None:
            continue
        dias_con_registro[lote_id].add(fecha)
        if org not in ultimo_registro or fecha > ultimo_registro[org]:
            ultimo_registro[org] = fecha
    # Ingresos de las personas de cada cliente (las entradas de soporte de la plataforma no cuentan).
    usuarios = db.query(Usuario.id, Usuario.organizacion_id, Usuario.activo).filter(Usuario.organizacion_id.isnot(None)).all()
    usuario_org = {u.id: u.organizacion_id for u in usuarios}
    ingresos = db.query(AccesoUsuario.usuario_id, AccesoUsuario.fecha).filter(AccesoUsuario.evento == "INGRESO").all()
    ultimo_ingreso: dict[int, datetime] = {}
    ingresos_periodo: dict[int, int] = defaultdict(int)
    personas_periodo: dict[int, set[int]] = defaultdict(set)
    serie_ingresos: dict[date, int] = defaultdict(int)
    for usuario_id, cuando in ingresos:
        org = usuario_org.get(usuario_id)
        if org is None:
            continue
        if org not in ultimo_ingreso or cuando > ultimo_ingreso[org]:
            ultimo_ingreso[org] = cuando
        if cuando >= inicio:
            ingresos_periodo[org] += 1
            personas_periodo[org].add(usuario_id)
            serie_ingresos[cuando.date()] += 1

    serie_registros: dict[date, int] = defaultdict(int)
    serie_clientes: dict[date, set[int]] = defaultdict(set)
    clientes = []
    for o in organizaciones:
        propios = [lote for lote, org in lotes if org == o.id]
        activos = [lote for lote in propios if lote.estado == "ACTIVO"]
        esperados = hechos = registros_periodo = 0
        for lote in propios:
            for d in dias_con_registro[lote.id]:
                if desde <= d <= hoy:
                    registros_periodo += 1
                    serie_registros[d] += 1
                    serie_clientes[d].add(o.id)
            fin = min(ayer, lote.fecha_cierre) if lote.estado != "ACTIVO" and lote.fecha_cierre else ayer
            for d in _dias(max(desde, lote.fecha_ingreso + timedelta(days=1)), fin):
                esperados += 1
                hechos += d in dias_con_registro[lote.id]
        cobertura = round(hechos * 100 / esperados) if esperados else None
        # Días sin registrar: desde el último registro o, si no hay, desde el ingreso del lote en campaña.
        referencia = max([ultimo_registro.get(o.id, date.min)] + [lote.fecha_ingreso for lote in activos]) if activos else None
        sin_registrar = (ayer - referencia).days if referencia else None
        if o.estado != "ACTIVA":
            estado = "SUSPENDIDA"
        elif not activos:
            estado = "SIN_LOTE"
        elif sin_registrar is not None and sin_registrar >= DIAS_SIN_USO:
            estado = "SIN_USO"
        elif cobertura is None or cobertura >= AL_DIA_PCT:
            estado = "AL_DIA"
        else:
            estado = "IRREGULAR"
        ult_ingreso = ultimo_ingreso.get(o.id)
        clientes.append({
            "id": o.id,
            "nombre": o.nombre,
            "estado": estado,
            "lotes_activos": len(activos),
            "cobertura_pct": cobertura,
            "dias_con_registro": hechos,
            "dias_esperados": esperados,
            "dias_sin_registrar": max(0, sin_registrar) if sin_registrar is not None else None,
            "registros_periodo": registros_periodo,
            "ultimo_registro": ultimo_registro[o.id].isoformat() if o.id in ultimo_registro else None,
            "ingresos_periodo": ingresos_periodo[o.id],
            "personas_periodo": len(personas_periodo[o.id]),
            "personas_total": sum(1 for u in usuarios if u.organizacion_id == o.id and u.activo),
            "ultimo_ingreso": ult_ingreso.isoformat(timespec="minutes") if ult_ingreso else None,
        })
    clientes.sort(key=lambda c: (ORDEN[c["estado"]], -(c["dias_sin_registrar"] or 0), c["nombre"].lower()))

    en_campana = [c for c in clientes if c["estado"] in ("AL_DIA", "IRREGULAR", "SIN_USO")]
    return {
        "periodo": {"dias": dias, "desde": desde.isoformat(), "hasta": hoy.isoformat()},
        "umbrales": {"al_dia_pct": AL_DIA_PCT, "dias_sin_uso": DIAS_SIN_USO},
        "resumen": {
            "clientes": len(clientes),
            "en_campana": len(en_campana),
            "al_dia": sum(1 for c in en_campana if c["estado"] == "AL_DIA"),
            "irregulares": sum(1 for c in en_campana if c["estado"] == "IRREGULAR"),
            "sin_uso": sum(1 for c in en_campana if c["estado"] == "SIN_USO"),
            "registros": sum(c["registros_periodo"] for c in clientes),
            "ingresos": sum(c["ingresos_periodo"] for c in clientes),
            "personas": sum(c["personas_periodo"] for c in clientes),
            "personas_total": sum(c["personas_total"] for c in clientes),
        },
        "serie": [
            {"fecha": d.isoformat(), "registros": serie_registros[d], "clientes": len(serie_clientes[d]), "ingresos": serie_ingresos[d]}
            for d in _dias(desde, hoy)
        ],
        "clientes": clientes,
    }


@router.get("/api/plataforma/uso")
def uso(dias: int = 30, db: Session = Depends(get_db), _: Usuario = Depends(plataforma)):
    if dias not in PERIODOS:
        raise HTTPException(status_code=400, detail="El periodo debe ser de 7, 30 o 90 días")
    return calcular(db, dias)
