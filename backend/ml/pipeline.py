"""Pipeline completo con datos sintéticos: simular -> dataset -> entrenar y validar. No es para producción.

Uso (desde backend):  .venv\\Scripts\\python.exe -m ml.pipeline --lotes 300 --semilla 42
Resultados en ml/salidas/sintetico/: la base sintética, verdad.csv, dataset.csv, modelos/ e informe.md.
"""
import argparse
import sys
from pathlib import Path

from .simular import SALIDAS, preparar_entorno


def ejecutar(lotes: int, semilla: int, carpeta: Path, avisar=print) -> dict:
    preparar_entorno(carpeta / "avismart_sintetico.db")
    from . import dataset, entrenar, simular

    avisar(f"1/3 Simulando {lotes} campañas con las reglas de AviSmart…")
    sim = simular.simular(lotes, semilla, carpeta, avisar)
    avisar(f"    {sim['cerrados']} campañas cerradas, {len(sim['rechazos'])} datos rechazados por el sistema. Alertas: {sim['alertas']}")
    avisar("2/3 Armando el dataset (solo lo que se sabía a los días 21 y 28)…")
    filas = dataset.construir(Path(sim["base"]))
    dataset.guardar(filas, carpeta / "dataset.csv", "SINTETICO")
    avisar(f"    {len(filas)} filas")
    avisar("3/3 Entrenando y validando…")
    informe = entrenar.entrenar(carpeta / "dataset.csv", carpeta / "modelos", semilla, avisar)
    informe["simulacion"] = sim
    for v in informe["validaciones"]:
        avisar(f"    [{'PASA' if v['ok'] else 'FALLA'}] {v['nombre']}: {v['detalle']}")
    avisar(("Pipeline OK. " if informe["pipeline_ok"] else "Hay validaciones que fallan. ") + f"Informe: {carpeta / 'modelos' / 'informe.md'}")
    return informe


def main_cli() -> None:
    parser = argparse.ArgumentParser(description="Valida el pipeline de ML de punta a punta con datos sintéticos.")
    parser.add_argument("--lotes", type=int, default=300)
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--salida", type=Path, default=SALIDAS / "sintetico")
    args = parser.parse_args()
    informe = ejecutar(args.lotes, args.semilla, args.salida)
    sys.exit(0 if informe["pipeline_ok"] else 1)


if __name__ == "__main__":
    main_cli()
