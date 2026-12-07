"""Mortalidad esperada frente a la real, por edad del lote.

Los manuales de las líneas (Ross, Cobb, Arbor Acres, Hubbard) no publican un objetivo de mortalidad, así que la
referencia sale de la propia granja:

1. **Historial:** el promedio de la mortalidad acumulada de los lotes cerrados de la misma granja, a la misma edad.
   Es lo más fiel a la altura y al manejo de esa granja.
2. **Meta del veterinario** (mientras la granja no tenga lotes cerrados que lleguen a esa edad): el % de mortalidad
   a la saca que fija el veterinario, repartido por semanas con la forma habitual del engorde: muchas bajas la
   primera semana (pollitos débiles, deshidratación), pocas en el medio y otra subida al final (en altura, ascitis).

Todo en % de los pollitos alojados, como la mortalidad acumulada del panel: así las semanas suman el total.
"""
from sqlalchemy.orm import Session

from .models import Configuracion, Galpon, Lote

META_PCT = 5.0  # % a la saca si el veterinario no fijó otra: lo habitual en engorde es terminar cerca de 4–5 %
META_MIN, META_MAX = 1.0, 15.0
EDAD_REFERENCIA = 42
# Parte de la mortalidad total ya ocurrida al final de cada semana (lote de 42 días).
REPARTO = [(0, 0.0), (7, 0.30), (14, 0.42), (21, 0.54), (28, 0.68), (35, 0.84), (42, 1.0)]


def clave_meta(organizacion_id: int | None) -> str:
    return f"mortalidad_meta:{organizacion_id}" if organizacion_id else "mortalidad_meta"


def meta_pct(db: Session, organizacion_id: int | None) -> float:
    row = db.get(Configuracion, clave_meta(organizacion_id)) if organizacion_id else None
    try:
        return float(row.valor) if row else META_PCT
    except ValueError:
        return META_PCT


def _fraccion(dia: float) -> float:
    """Parte de la mortalidad a la saca que ya debería haber ocurrido a esa edad (forma de un lote de 42 días)."""
    for (d0, f0), (d1, f1) in zip(REPARTO, REPARTO[1:]):
        if dia <= d1:
            return f0 + (f1 - f0) * (dia - d0) / (d1 - d0)
    (d0, f0), (d1, f1) = REPARTO[-2:]
    return f1 + (f1 - f0) * (dia - d1) / (d1 - d0)  # después de la saca, al ritmo de la última semana


def esperada_meta(meta: float, dia: int, edad_saca: int | None) -> float:
    """Mortalidad acumulada (%) que la meta espera a esa edad; la forma se estira a la edad de saca del lote."""
    return meta * _fraccion(dia * EDAD_REFERENCIA / (edad_saca or EDAD_REFERENCIA))


def _acumulada_por_dia(lote: Lote, registros) -> list[float]:
    """Mortalidad acumulada (%) de cada día de vida, desde el 0 hasta el último día registrado."""
    if not registros or not lote.poblacion_inicial:
        return []
    bajas: dict[int, int] = {}
    for r in registros:
        dia = (r.fecha - lote.fecha_ingreso).days
        bajas[dia] = bajas.get(dia, 0) + r.mortalidad
    acumulada, total = [], 0
    for dia in range(0, max(bajas) + 1):
        total += bajas.get(dia, 0)
        acumulada.append(total / lote.poblacion_inicial * 100)
    return acumulada


def _historial(db: Session, lote: Lote) -> list[list[float]]:
    """Mortalidad acumulada por día de los lotes cerrados de la misma granja."""
    if lote.galpon is None:
        return []
    cerrados = (
        db.query(Lote).join(Galpon)
        .filter(Galpon.granja_id == lote.galpon.granja_id, Lote.estado == "CERRADO", Lote.id != lote.id)
        .all()
    )
    return [c for c in (_acumulada_por_dia(x, x.registros) for x in cerrados) if c]


def comparar(db: Session, lote: Lote, registros, organizacion_id: int | None) -> dict:
    meta = meta_pct(db, organizacion_id)
    real = _acumulada_por_dia(lote, registros)
    if not real:
        return {"disponible": False, "meta_pct": meta, "motivo": "Aparece con el primer registro del día."}
    historial = _historial(db, lote)

    def esperada(dia: int) -> tuple[float, int]:
        """(mortalidad acumulada esperada, cuántos lotes cerrados la respaldan; 0 = meta)."""
        llegan = [h[dia] for h in historial if len(h) > dia]
        if llegan:
            return sum(llegan) / len(llegan), len(llegan)
        return esperada_meta(meta, dia, lote.edad_saca_dias), 0

    dia = len(real) - 1
    semanas = []
    for inicio in range(1, dia + 1, 7):
        fin = min(inicio + 6, dia)
        esp_fin, lotes_fin = esperada(fin)
        # La semana 1 incluye las bajas del día de llegada.
        esp_ini = esperada(inicio - 1)[0] if inicio > 1 else 0.0
        real_ini = real[inicio - 1] if inicio > 1 else 0.0
        semanas.append({
            "semana": (inicio + 6) // 7,
            "desde": inicio if inicio > 1 else 0,
            "hasta": fin,
            "real_pct": round(real[fin] - real_ini, 2),
            "esperada_pct": round(max(esp_fin - esp_ini, 0), 2),
            "real_acum_pct": round(real[fin], 2),
            "esperada_acum_pct": round(esp_fin, 2),
            "lotes": lotes_fin,
        })
    esp, lotes = esperada(dia)
    if lotes:
        fuente = f"Promedio de {lotes} lote(s) cerrado(s) de la granja a la misma edad"
    else:
        fuente = (f"Meta del veterinario: {meta:g} % a la saca (día {lote.edad_saca_dias or EDAD_REFERENCIA}), repartida "
                  "con la forma habitual del engorde. Se usa hasta que la granja tenga lotes cerrados de esa edad")
    return {
        "disponible": True,
        "fuente": "HISTORIAL" if lotes else "META",
        "texto_fuente": fuente,
        "lotes": lotes,
        "meta_pct": meta,
        "dia": dia,
        "real_pct": round(real[dia], 2),
        "esperada_pct": round(esp, 2),
        "diferencia_pp": round(real[dia] - esp, 2),
        "semanas": semanas,
    }
