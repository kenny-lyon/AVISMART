"""Predicción del lote a la edad de saca, sin entrenar un modelo: curva de la línea más la tendencia reciente.

Peso: la curva oficial a la edad de saca, ajustada por cuánto se ha alejado el lote de ella en los últimos pesajes.
Mortalidad: la tasa diaria de los últimos días, proyectada sobre los días que faltan.
Conversión (FCR) a la saca: el alimento ya dado más el que falta, ÷ los kilos que habrán ganado las aves. El alimento
que falta es el consumo diario del manual para cada edad, ajustado por cuánto come el lote frente al manual en los
últimos días, multiplicado por las aves que irán quedando.
Cuando haya campañas reales suficientes, este cálculo se reemplaza por un modelo entrenado con el mismo resultado.
"""
from statistics import mean, pstdev

from . import estandares
from .logic import conversion_del_lote, peso_esperado
from .models import Lote, RegistroDiario

DIAS_TENDENCIA = 7
MIN_REGISTROS = 3


def _edad(lote: Lote, r: RegistroDiario) -> int:
    return (r.fecha - lote.fecha_ingreso).days


def conversion_a_la_saca(lote: Lote, registros: list[RegistroDiario], peso_saca: float, tasa: float) -> dict | None:
    """FCR proyectado al día de saca (ajustado por mortalidad y común), y en la base del manual frente a su valor.

    None si la línea no tiene tabla oficial o el lote aún no tiene consumo ni pesajes para proyectar."""
    edad_saca = lote.edad_saca_dias or 42
    if estandares.tabla(lote.linea) is None or not registros:
        return None
    peso_inicial = lote.peso_llegada_g or peso_esperado(0, lote.linea)
    pesados = [r for r in registros if r.peso_muestra_g]
    if not pesados or peso_saca <= peso_inicial:
        return None

    # Cuánto come el lote frente al manual en los últimos días (por ave viva al empezar cada día).
    vivas, inicio = lote.poblacion_inicial, {}
    for r in registros:
        inicio[r.id] = vivas
        vivas -= r.mortalidad
    real = manual = 0.0
    for r in registros[-DIAS_TENDENCIA:]:
        esperado = estandares.consumo(lote.linea, _edad(lote, r), _edad(lote, r))
        if esperado and inicio[r.id] > 0 and r.alimento_kg > 0:
            real += r.alimento_kg * 1000 / inicio[r.id]
            manual += esperado
    if not manual:
        return None
    razon = real / manual

    # Días que faltan: el registro de la edad d come lo del día d + 1 del manual; el último es la víspera de la saca.
    ultimo = _edad(lote, registros[-1])
    peso_hoy, dia_peso = pesados[-1].peso_muestra_g, _edad(lote, pesados[-1])
    vivas = max(vivas, 0)
    alimento_futuro = kg_muertas_futuras = 0.0
    por_ave_futuro = 0.0
    for d in range(ultimo + 1, edad_saca):
        diario = estandares.consumo(lote.linea, d, d)
        if diario is None:
            return None
        alimento_futuro += vivas * diario * razon / 1000
        por_ave_futuro += diario * razon
        bajas = vivas * tasa
        # Una baja futura pesa lo que el lote a esa edad: entre el último pesaje y el peso proyectado a la saca.
        peso_d = peso_hoy + (peso_saca - peso_hoy) * (d - dia_peso) / max(edad_saca - dia_peso, 1)
        kg_muertas_futuras += bajas * max(peso_d - peso_inicial, 0) / 1000
        vivas -= bajas

    alimento_total = sum(r.alimento_kg for r in registros) + alimento_futuro
    kg_vivas = vivas * (peso_saca - peso_inicial) / 1000
    if kg_vivas <= 0:
        return None
    kg_muertas = conversion_del_lote(lote, registros, peso_inicial)["kg_muertas"] + kg_muertas_futuras
    resultado = {
        "fcr_ajustado": round(alimento_total / (kg_vivas + kg_muertas), 2),
        "fcr": round(alimento_total / kg_vivas, 2),
        "alimento_total_kg": round(alimento_total),
        "alimento_restante_kg": round(alimento_futuro),
        "consumo_vs_manual_pct": round((razon - 1) * 100, 1),
        "manual": None,
    }
    # En la base del manual (consumo acumulado por ave viva ÷ peso vivo), solo si no faltan días de registro.
    tabla = estandares.del_dia(lote.linea, min(edad_saca, estandares.ULTIMO_DIA))
    edades = {_edad(lote, r) for r in registros}
    if tabla and tabla.fcr and set(range(1, ultimo + 1)) <= edades:
        por_ave = sum(r.alimento_kg * 1000 / inicio[r.id] for r in registros if inicio[r.id] > 0) + por_ave_futuro
        if 0 not in edades:  # sin registro del día de llegada: lo de ese día según el manual
            por_ave += (estandares.consumo(lote.linea, 0, 0) or 0) * razon
        base_manual = por_ave / peso_saca
        resultado["manual"] = {
            "fcr_lote": round(base_manual, 2),
            "fcr_manual": tabla.fcr,
            "diferencia_pct": round((base_manual / tabla.fcr - 1) * 100, 1),
        }
    return resultado


def predecir(lote: Lote, registros: list[RegistroDiario], dia_actual: int) -> dict | None:
    """Registros en orden de fecha. None si todavía no hay datos suficientes."""
    edad_saca = lote.edad_saca_dias or 42
    if len(registros) < MIN_REGISTROS:
        return None
    if lote.estado != "ACTIVO" or dia_actual >= edad_saca:
        return {"disponible": False, "motivo": f"El lote ya alcanzó la edad de saca (día {edad_saca})."}

    pesados = [r for r in registros if r.peso_muestra_g]  # 0 = ese día no se pesó
    if not pesados:
        return None
    recientes = pesados[-DIAS_TENDENCIA:]
    razones = [r.peso_muestra_g / peso_esperado((r.fecha - lote.fecha_ingreso).days, lote.linea) for r in recientes]
    razon, variacion = mean(razones), pstdev(razones)
    curva = peso_esperado(edad_saca, lote.linea)
    peso = curva * razon

    muertes = sum(r.mortalidad for r in registros)
    vivas = max(lote.poblacion_inicial - muertes, 0)
    bajas_recientes = sum(r.mortalidad for r in recientes)
    tasa = bajas_recientes / (vivas + bajas_recientes) / len(recientes) if vivas + bajas_recientes else 0
    restantes = edad_saca - dia_actual
    bajas_futuras = vivas * (1 - (1 - tasa) ** restantes)
    objetivo = lote.peso_objetivo_g
    return {
        "disponible": True,
        "edad_saca": edad_saca,
        "dias_restantes": restantes,
        "peso_g": round(peso),
        "peso_min_g": round(curva * (razon - variacion)),
        "peso_max_g": round(curva * (razon + variacion)),
        "peso_objetivo_g": objetivo,
        "diferencia_objetivo_g": round(peso - objetivo) if objetivo else None,
        "mortalidad_final_pct": round((muertes + bajas_futuras) / lote.poblacion_inicial * 100, 2) if lote.poblacion_inicial else None,
        "aves_finales": round(vivas - bajas_futuras),
        "dias_usados": len(recientes),
        "confianza": "media" if len(registros) >= 14 else "baja",
        "conversion": conversion_a_la_saca(lote, registros, peso, tasa),
    }
