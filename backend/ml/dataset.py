"""Dataset de entrenamiento a partir de una base AviSmart: una fila por lote cerrado y por día de corte.

Las variables (features) usan SOLO lo que se sabía hasta el día de corte (registros, pesajes, clima, oximetría y
alertas con fecha <= ingreso + corte). Los objetivos salen del cierre. Así el mismo código servirá con la base real:
la abre en modo solo lectura y no escribe nada.

Uso:  .venv\\Scripts\\python.exe -m ml.dataset --base ml\\salidas\\sintetico\\avismart_sintetico.db
"""
import argparse
import csv
import json
import math
from datetime import date, timedelta
from pathlib import Path
from statistics import mean
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, joinedload

from app import pesaje, prediccion
from app.logic import peso_esperado, rango_temperatura
from app.models import Alerta, CierreLote, Galpon, LecturaAmbiental, Lote, MedicionOxigeno, RegistroDiario

CORTES = (21, 28)
MIN_DIAS_A_LA_SACA = 7  # un corte a menos de una semana de la saca ya no es predicción

FEATURES = [
    "es_cobb", "altitud_m", "poblacion_inicial", "edad_saca", "mes_sin", "mes_cos", "peso_llegada_g", "dia_corte",
    "peso_ultimo_g", "dias_desde_pesaje", "razon_curva", "tendencia_razon", "ganancia_pct", "cv_ultimo", "uniformidad_ultimo",
    "mort_acum_pct", "mort_7d_pct", "mort_max_dia_pct", "alimento_ave_g_7d", "agua_por_kg_7d", "fcr_parcial",
    "spo2_ultimo", "spo2_cambio", "temp_desvio_7d", "dias_bajo_rango", "humedad_7d",
    "alertas_salud", "alertas_crecimiento", "alertas_ambiente",
]
OBJETIVOS = ["y_peso_final_g", "y_mort_final_pct", "y_fcr", "y_epef"]
LINEA_BASE = ["base_peso_g", "base_mort_pct"]  # la predicción que hoy muestra el panel (regla de curva + tendencia)
INFO = ["lote_id", "granja", "galpon", "linea", "fecha_ingreso"]
COLUMNAS = INFO + FEATURES + LINEA_BASE + OBJETIVOS


def abrir(ruta: Path) -> Session:
    """Abre la base en modo solo lectura (SQLite): el dataset nunca modifica los datos."""
    motor = create_engine(f"sqlite:///file:{ruta.resolve().as_posix()}?mode=ro&uri=true", connect_args={"uri": True})
    return Session(bind=motor)


def _vacio(valor):
    return "" if valor is None or (isinstance(valor, float) and math.isnan(valor)) else valor


def features_al_corte(lote: Lote, registros: list[RegistroDiario], lecturas: list[LecturaAmbiental],
                      oximetrias: list[MedicionOxigeno], alertas: list[Alerta], corte: int) -> dict:
    """Variables del lote al día `corte`. Filtra por fecha todo lo que recibe: lo posterior al corte no cuenta."""
    hasta = lote.fecha_ingreso + timedelta(days=corte)
    regs = sorted([r for r in registros if r.fecha <= hasta], key=lambda r: r.fecha)
    lecs = [x for x in lecturas if x.fecha_hora.date() <= hasta]
    oxis = sorted([o for o in oximetrias if o.fecha <= hasta], key=lambda o: o.fecha)
    alts = [a for a in alertas if (a.fecha_ref or a.creada_en.date()) <= hasta]
    pob = lote.poblacion_inicial
    dia = lambda f: (f - lote.fecha_ingreso).days  # noqa: E731

    pesados = [r for r in regs if r.peso_muestra_g]
    ultimo = pesados[-1] if pesados else None
    razon = ultimo.peso_muestra_g / peso_esperado(dia(ultimo.fecha), lote.linea) if ultimo else None
    previo = next((r for r in reversed(pesados[:-1]) if dia(ultimo.fecha) - dia(r.fecha) >= 5), None) if ultimo else None
    tendencia = razon - previo.peso_muestra_g / peso_esperado(dia(previo.fecha), lote.linea) if previo else None
    g = pesaje.ganancia(lote, regs)
    con_muestra = [r for r in regs if r.muestra_cv is not None]

    muertes = sum(r.mortalidad for r in regs)
    vivas = pob - muertes
    ultimos7 = [r for r in regs if dia(r.fecha) > corte - 7]
    vivas_inicio_7 = pob - sum(r.mortalidad for r in regs if dia(r.fecha) <= corte - 7)
    max_dia = 0.0
    acumuladas = 0
    for r in regs:
        max_dia = max(max_dia, r.mortalidad / max(pob - acumuladas, 1) * 100)
        acumuladas += r.mortalidad
    alimento_7 = sum(r.alimento_kg for r in ultimos7)
    peso_inicial = lote.peso_llegada_g or peso_esperado(0, lote.linea)
    biomasa = vivas * max((ultimo.peso_muestra_g if ultimo else peso_inicial) - peso_inicial, 0) / 1000
    alimento_al_pesar = sum(r.alimento_kg for r in regs if ultimo is None or r.fecha <= ultimo.fecha)

    lec7 = [x for x in lecs if dia(x.fecha_hora.date()) > corte - 7]
    desvios = [x.temperatura - sum(rango_temperatura(dia(x.fecha_hora.date()))) / 2 for x in lec7]
    bajo_rango = sum(1 for x in lecs if x.temperatura < rango_temperatura(dia(x.fecha_hora.date()))[0])
    mes = lote.fecha_ingreso.month

    return {
        "es_cobb": int(lote.linea.startswith("Cobb")),
        "altitud_m": lote.galpon.granja.altitud_m,
        "poblacion_inicial": pob,
        "edad_saca": lote.edad_saca_dias or 42,
        "mes_sin": round(math.sin(2 * math.pi * mes / 12), 4),
        "mes_cos": round(math.cos(2 * math.pi * mes / 12), 4),
        "peso_llegada_g": lote.peso_llegada_g,
        "dia_corte": corte,
        "peso_ultimo_g": ultimo.peso_muestra_g if ultimo else None,
        "dias_desde_pesaje": corte - dia(ultimo.fecha) if ultimo else None,
        "razon_curva": round(razon, 4) if razon else None,
        "tendencia_razon": round(tendencia, 4) if tendencia is not None else None,
        "ganancia_pct": g["pct"] if g else None,
        "cv_ultimo": con_muestra[-1].muestra_cv if con_muestra else None,
        "uniformidad_ultimo": con_muestra[-1].uniformidad_pct if con_muestra else None,
        "mort_acum_pct": round(muertes / pob * 100, 3),
        "mort_7d_pct": round(sum(r.mortalidad for r in ultimos7) / max(vivas_inicio_7, 1) * 100, 3),
        "mort_max_dia_pct": round(max_dia, 3),
        "alimento_ave_g_7d": round(alimento_7 * 1000 / max(vivas, 1) / max(len(ultimos7), 1), 1),
        "agua_por_kg_7d": round(sum(r.agua_l for r in ultimos7) / alimento_7, 3) if alimento_7 else None,
        "fcr_parcial": round(alimento_al_pesar / biomasa, 3) if biomasa > 0 else None,
        "spo2_ultimo": oxis[-1].spo2_promedio if oxis else None,
        "spo2_cambio": round(oxis[-1].spo2_promedio - oxis[0].spo2_promedio, 2) if len(oxis) >= 2 else None,
        "temp_desvio_7d": round(mean(desvios), 2) if desvios else None,
        "dias_bajo_rango": bajo_rango,
        "humedad_7d": round(mean(x.humedad for x in lec7), 1) if lec7 else None,
        "alertas_salud": sum(1 for a in alts if a.tipo == "SALUD"),
        "alertas_crecimiento": sum(1 for a in alts if a.tipo == "CRECIMIENTO"),
        "alertas_ambiente": sum(1 for a in alts if a.tipo == "AMBIENTE"),
    }


def linea_base(lote: Lote, registros: list[RegistroDiario], corte: int) -> dict:
    """Lo que el panel predecía ese día con la regla actual. predecir() solo trabaja con lotes activos: se le pasa
    una copia del lote «como estaba» al día del corte."""
    hasta = lote.fecha_ingreso + timedelta(days=corte)
    como_estaba = SimpleNamespace(
        estado="ACTIVO", edad_saca_dias=lote.edad_saca_dias, fecha_ingreso=lote.fecha_ingreso, linea=lote.linea,
        poblacion_inicial=lote.poblacion_inicial, peso_objetivo_g=lote.peso_objetivo_g, peso_llegada_g=lote.peso_llegada_g,
    )
    p = prediccion.predecir(como_estaba, sorted([r for r in registros if r.fecha <= hasta], key=lambda r: r.fecha), corte)
    disponible = bool(p and p.get("disponible"))
    return {"base_peso_g": p["peso_g"] if disponible else None, "base_mort_pct": p["mortalidad_final_pct"] if disponible else None}


def objetivos(lote: Lote, cierre: CierreLote, registros: list[RegistroDiario]) -> dict:
    peso = cierre.peso_total_kg * 1000 / cierre.aves_vendidas
    mortalidad = (lote.poblacion_inicial - cierre.aves_vendidas) / lote.poblacion_inicial * 100
    fcr = sum(r.alimento_kg for r in registros) / cierre.peso_total_kg
    edad = (cierre.fecha_cierre - lote.fecha_ingreso).days
    epef = (100 - mortalidad) * (peso / 1000) / (edad * fcr) * 100
    return {"y_peso_final_g": round(peso, 1), "y_mort_final_pct": round(mortalidad, 3), "y_fcr": round(fcr, 3), "y_epef": round(epef, 1)}


def construir(ruta: Path, cortes=CORTES) -> list[dict]:
    db = abrir(ruta)
    try:
        lotes = (
            db.query(Lote).join(CierreLote, CierreLote.lote_id == Lote.id)
            .options(joinedload(Lote.galpon).joinedload(Galpon.granja), joinedload(Lote.cierre))
            .order_by(Lote.fecha_ingreso, Lote.id).all()
        )
        filas = []
        for lote in lotes:
            registros = db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id).all()
            if not registros:
                continue
            fin = lote.cierre.fecha_cierre
            lecturas = db.query(LecturaAmbiental).filter(
                LecturaAmbiental.galpon_id == lote.galpon_id,
                LecturaAmbiental.fecha_hora >= lote.fecha_ingreso, LecturaAmbiental.fecha_hora <= fin + timedelta(days=1),
            ).all()
            oximetrias = db.query(MedicionOxigeno).filter(MedicionOxigeno.lote_id == lote.id).all()
            alertas = db.query(Alerta).filter(Alerta.lote_id == lote.id).all()
            y = objetivos(lote, lote.cierre, registros)
            for corte in cortes:
                if (fin - lote.fecha_ingreso).days - corte < MIN_DIAS_A_LA_SACA:
                    continue
                filas.append({
                    "lote_id": lote.id, "granja": lote.galpon.granja.nombre, "galpon": lote.galpon.nombre, "linea": lote.linea,
                    "fecha_ingreso": lote.fecha_ingreso.isoformat(),
                    **features_al_corte(lote, registros, lecturas, oximetrias, alertas, corte),
                    **linea_base(lote, registros, corte),
                    **y,
                })
        return filas
    finally:
        db.close()
        db.get_bind().dispose()


def guardar(filas: list[dict], destino: Path, origen: str) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS)
        escritor.writeheader()
        for fila in filas:
            escritor.writerow({k: _vacio(fila.get(k)) for k in COLUMNAS})
    destino.with_suffix(".json").write_text(json.dumps({
        "origen": origen, "filas": len(filas), "lotes": len({f["lote_id"] for f in filas}), "cortes": list(CORTES),
        "features": FEATURES, "objetivos": OBJETIVOS, "linea_base": LINEA_BASE, "creado": date.today().isoformat(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def main_cli() -> None:
    parser = argparse.ArgumentParser(description="Arma el dataset de ML desde una base AviSmart (solo lectura).")
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--salida", type=Path)
    parser.add_argument("--origen", default="SINTETICO", help="SINTETICO o REAL: queda escrito junto al dataset")
    args = parser.parse_args()
    destino = args.salida or args.base.parent / "dataset.csv"
    filas = construir(args.base)
    guardar(filas, destino, args.origen)
    print(f"Dataset: {len(filas)} filas de {len({f['lote_id'] for f in filas})} lotes -> {destino}")


if __name__ == "__main__":
    main_cli()
