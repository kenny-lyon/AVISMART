"""Bandeja del veterinario: todos los lotes activos del cliente con lo que le toca revisar en cada uno.

Junta en una sola pantalla lo que antes había que buscar lote por lote: bajas sin dictamen, vacunas por aprobar o por
dar conformidad, tratamientos por validar, alertas de salud abiertas, oximetría atrasada y visitas programadas.
"""
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from . import bioseguridad, laboratorio, medicamentos, revision_bajas
from .db import get_db
from .logic import dia_vida, umbral_aves, umbral_pct
from .models import Alerta, EnvioBajas, Galpon, Granja, Lote, MedicionOxigeno, RevisionBajas, Tratamiento, Usuario, Vacunacion, VisitaTecnica
from .security import organizacion_de, require
from .visitas import MOTIVOS

router = APIRouter()
veterinario = require("VETERINARIO")

DIAS_OXIMETRIA = 7  # una medición por semana


def _lote(db: Session, lote: Lote, pct: float, hoy: date) -> dict:
    registros = sorted(lote.registros, key=lambda r: r.fecha)
    revisados = {r.registro_id for r in db.query(RevisionBajas.registro_id).filter(RevisionBajas.lote_id == lote.id)}
    enviados = {e.registro_id for e in db.query(EnvioBajas.registro_id).filter(EnvioBajas.lote_id == lote.id)}
    # Cuentan los días sobre el umbral (en % de las aves vivas de ese día) y los que envió el personal: los demás se
    # dan por normales en conjunto desde Revisión de bajas.
    sobre_umbral, vivas = [], lote.poblacion_inicial
    for r in registros:
        if r.mortalidad > umbral_aves(pct, vivas) or (r.mortalidad > 0 and r.id in enviados):
            sobre_umbral.append(r)
        vivas -= r.mortalidad
    sin_revisar = [r for r in sobre_umbral if r.id not in revisados]
    vacunas = db.query(Vacunacion.estado).filter(Vacunacion.lote_id == lote.id, Vacunacion.estado.in_(("PENDIENTE", "APLICADA"))).all()
    tratamientos = db.query(Tratamiento.estado).filter(Tratamiento.lote_id == lote.id, Tratamiento.estado.in_(("PENDIENTE", "INDICADO"))).all()
    # Solo las que atiende el veterinario (las de salud que van al productor, como un laboratorio positivo, no).
    alertas = db.query(Alerta).filter(Alerta.lote_id == lote.id, Alerta.estado != "ATENDIDA", Alerta.requiere_veterinario == 1).count()
    ultima_oxi = db.query(MedicionOxigeno.fecha).filter(MedicionOxigeno.lote_id == lote.id).order_by(MedicionOxigeno.fecha.desc()).first()
    dia = dia_vida(lote, hoy)
    dias_sin_oxi = (hoy - ultima_oxi[0]).days if ultima_oxi else None
    oximetria_atrasada = dia >= DIAS_OXIMETRIA and (dias_sin_oxi is None or dias_sin_oxi > DIAS_OXIMETRIA)
    muertes = sum(r.mortalidad for r in registros)
    ultimo = registros[-1] if registros else None
    pendientes = {
        "bajas": len(sin_revisar),
        "bajas_prioritarias": len(sin_revisar),
        "vacunas_por_aprobar": sum(1 for (e,) in vacunas if e == "PENDIENTE"),
        "vacunas_por_revisar": sum(1 for (e,) in vacunas if e == "APLICADA"),
        "tratamientos_por_validar": sum(1 for (e,) in tratamientos if e == "PENDIENTE"),
        "alertas_salud": alertas,
        "oximetria": 1 if oximetria_atrasada else 0,
        "laboratorio": laboratorio.sin_resultado(db, lote.id),
        # Causas probables con el resultado del laboratorio o la visita ya hechos: falta confirmarlas.
        "causas_por_confirmar": revision_bajas.por_confirmar_listas(db, lote.id),
        "bioseguridad": 1 if bioseguridad.inspeccion_atrasada(db, lote.galpon.granja_id) else 0,
    }
    return {
        "lote_id": lote.id,
        "granja": lote.galpon.granja.nombre,
        "galpon": lote.galpon.nombre,
        "linea": lote.linea,
        "dia_vida": dia,
        "aves_vivas": lote.poblacion_inicial - muertes,
        "mortalidad_pct": round(muertes / lote.poblacion_inicial * 100, 2) if lote.poblacion_inicial else 0,
        "ultimo_registro": {"fecha": ultimo.fecha.isoformat(), "mortalidad": ultimo.mortalidad} if ultimo else None,
        "tratamientos_sin_iniciar": sum(1 for (e,) in tratamientos if e == "INDICADO"),
        "dias_sin_oximetria": dias_sin_oxi,
        "pendientes": pendientes,
        "total": sum(pendientes.values()) - pendientes["bajas_prioritarias"],
    }


@router.get("/api/veterinario/bandeja")
def bandeja(db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    org = organizacion_de(usuario)
    hoy = date.today()
    lotes = (
        db.query(Lote).join(Galpon, Lote.galpon_id == Galpon.id).join(Granja, Galpon.granja_id == Granja.id)
        .options(joinedload(Lote.galpon).joinedload(Galpon.granja), joinedload(Lote.registros))
        .filter(Granja.organizacion_id == org, Lote.estado == "ACTIVO")
        .all()
    )
    pct = umbral_pct(db, org)
    filas = sorted((_lote(db, l, pct, hoy) for l in lotes), key=lambda f: (-f["pendientes"]["bajas_prioritarias"], -f["total"], f["galpon"]))
    visitas = (
        db.query(VisitaTecnica).filter(VisitaTecnica.lote_id.in_([l.id for l in lotes] or [0]), VisitaTecnica.estado == "PROGRAMADA")
        .order_by(VisitaTecnica.fecha).all()
    )
    por_id = {l.id: l for l in lotes}
    return {
        "umbral_pct": pct,
        "lotes": filas,
        "total": sum(f["total"] for f in filas),
        # Almacén de medicamentos del cliente: lotes vencidos o por vencer que todavía tienen existencias.
        "medicamentos": medicamentos.resumen(db, org),
        # Incluye las vencidas (fecha pasada sin informe): siguen siendo un pendiente.
        "visitas": [
            {"id": v.id, "lote_id": v.lote_id, "galpon": por_id[v.lote_id].galpon.nombre, "fecha": v.fecha.isoformat(),
             "vencida": v.fecha < hoy, "motivo": MOTIVOS.get(v.motivo, v.motivo), "detalle": v.motivo_detalle}
            for v in visitas
        ],
    }
