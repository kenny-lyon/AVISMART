"""Comparativo de campañas: cada lote del cliente lado a lado, con promedios por galpón y por línea genética.

Los indicadores productivos (mortalidad, FCR, EPEF) salen de logic.indicadores, igual que el panel y el reporte de cierre,
para que las cifras coincidan en todas las pantallas. Los económicos salen del cierre del lote; un lote activo entra
como «en curso», sin resultado económico.
"""
from statistics import mean

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from . import antimicrobianos
from .db import get_db
from .logic import indicadores
from .models import Galpon, Granja, Lote, Usuario
from .security import organizacion_de, require

router = APIRouter()
lectura = require("PRODUCTOR", "VETERINARIO")

# Indicadores que se promedian por grupo; True = más alto es mejor.
METRICAS = {
    "mortalidad_pct": False, "fcr_ajustado": False, "fcr": False, "epef": True, "peso_venta_g": True, "uniformidad_pct": True,
    "costo_kg": False, "margen_ave": True, "rendimiento_canal_pct": True, "ti100": False,
}


def _campana(db: Session, lote: Lote) -> dict:
    ind = indicadores(db, lote)
    c = lote.cierre
    registros = sorted(lote.registros, key=lambda r: r.fecha)
    con_muestra = [r for r in registros if r.uniformidad_pct is not None]
    fila = {
        "lote_id": lote.id,
        "granja": lote.galpon.granja.nombre,
        "galpon": lote.galpon.nombre,
        "linea": lote.linea,
        "fecha_ingreso": lote.fecha_ingreso.isoformat(),
        "fecha_cierre": c.fecha_cierre.isoformat() if c else None,
        "en_curso": lote.estado == "ACTIVO",
        "dias": ind["dia_vida"],
        "aves_iniciales": lote.poblacion_inicial,
        "mortalidad_pct": ind["mortalidad_acumulada"],
        "fcr_ajustado": ind["fcr_ajustado"],
        "fcr": ind["fcr"],
        "epef": ind["epef"],
        "peso_venta_g": round(c.peso_total_kg * 1000 / c.aves_vendidas) if c and c.aves_vendidas else round(ind["peso_actual_g"]),
        "uniformidad_pct": con_muestra[-1].uniformidad_pct if con_muestra else None,
        "aves_vendidas": c.aves_vendidas if c else None,
        "ingreso": c.ingreso_total if c else None,
        "costos": c.total_costos if c else None,
        "margen": c.margen if c else None,
        "costo_kg": round(c.total_costos / c.peso_total_kg, 2) if c and c.peso_total_kg else None,
        "margen_ave": round(c.margen / c.aves_vendidas, 2) if c and c.aves_vendidas else None,
        "rendimiento_canal_pct": round(c.peso_canal_kg / c.peso_total_kg * 100, 1) if c and c.peso_canal_kg and c.peso_total_kg else None,
        "ti100": antimicrobianos.uso(db, lote)["ti100"],
    }
    return fila


def _promedios(filas: list[dict], clave: str) -> list[dict]:
    """Promedio de cada indicador por galpón o por línea, solo con campañas cerradas."""
    grupos: dict[str, list[dict]] = {}
    for f in filas:
        if not f["en_curso"]:
            grupos.setdefault(f[clave], []).append(f)
    salida = []
    for nombre, lista in grupos.items():
        fila = {"grupo": nombre, "campanas": len(lista)}
        for m in METRICAS:
            valores = [f[m] for f in lista if f[m] is not None]
            fila[m] = round(mean(valores), 2) if valores else None
        fila["margen_total"] = round(sum(f["margen"] for f in lista if f["margen"] is not None), 2)
        salida.append(fila)
    return sorted(salida, key=lambda g: g["grupo"])


@router.get("/api/comparativo")
def comparativo(db: Session = Depends(get_db), usuario: Usuario = Depends(lectura)):
    lotes = (
        db.query(Lote).join(Galpon, Lote.galpon_id == Galpon.id).join(Granja, Galpon.granja_id == Granja.id)
        .options(joinedload(Lote.galpon).joinedload(Galpon.granja), joinedload(Lote.cierre), joinedload(Lote.registros))
        .filter(Granja.organizacion_id == organizacion_de(usuario))
        .order_by(Lote.fecha_ingreso.desc())
        .all()
    )
    filas = [_campana(db, lote) for lote in lotes]
    por_galpon, por_linea = _promedios(filas, "galpon"), _promedios(filas, "linea")
    # El veterinario compara lo productivo y sanitario; el resultado económico es del productor.
    economia = usuario.rol != "VETERINARIO"
    if not economia:
        for fila in filas + por_galpon + por_linea:
            for clave in ECONOMICAS:
                if clave in fila:
                    fila[clave] = None
    return {
        "campanas": filas,
        "por_galpon": por_galpon,
        "por_linea": por_linea,
        "mejor_es_mayor": METRICAS,
        "economia": economia,
    }


ECONOMICAS = ("ingreso", "costos", "margen", "costo_kg", "margen_ave", "margen_total")
