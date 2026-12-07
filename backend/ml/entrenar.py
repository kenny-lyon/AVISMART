"""Entrena y evalúa los modelos con un dataset de ml/dataset.py, y valida que el pipeline funcione de punta a punta.

Modelos (a los días de corte 21 y 28):
- peso final y mortalidad final: regresión (Ridge y gradient boosting), comparados con la regla que hoy usa el panel;
- clase del lote (bajo / normal / alto según el EPEF): clasificación, comparada con decir siempre la clase más común.

Validaciones del pipeline (cada una PASA o FALLA):
1. datos completos: objetivos sin vacíos y suficientes lotes para entrenar y probar;
2. sin fuga de datos: con los objetivos barajados, el modelo no debe acertar (R² de prueba cerca de 0);
3. aprende la señal: en datos sintéticos el modelo debe superar a la regla actual en el peso final;
4. reproducible: misma semilla, mismas predicciones;
5. artefacto: el modelo guardado se vuelve a cargar y predice lo mismo.

La división es temporal: el 25 % de lotes más recientes queda para prueba (como pasará con campañas nuevas).
"""
import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .dataset import FEATURES

CLASES = ("bajo", "normal", "alto")
MIN_LOTES = 30


def cargar(ruta: Path) -> dict:
    with open(ruta, encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    numero = lambda v: float(v) if v not in ("", None) else np.nan  # noqa: E731
    return {
        "filas": filas,
        "X": np.array([[numero(f[c]) for c in FEATURES] for f in filas], dtype=float),
        "lote": np.array([int(f["lote_id"]) for f in filas]),
        "fecha": np.array([f["fecha_ingreso"] for f in filas]),
        "corte": np.array([int(f["dia_corte"]) for f in filas]),
        **{c: np.array([numero(f[c]) for f in filas]) for c in ("y_peso_final_g", "y_mort_final_pct", "y_epef", "base_peso_g", "base_mort_pct")},
    }


def division_temporal(d: dict, prueba: float = 0.25) -> tuple[np.ndarray, np.ndarray]:
    """Los lotes más recientes van a prueba. Las filas de un mismo lote nunca quedan a ambos lados."""
    orden = sorted(set(zip(d["fecha"], d["lote"])))
    corte = int(len(orden) * (1 - prueba))
    lotes_prueba = {lote for _, lote in orden[corte:]}
    en_prueba = np.array([lote in lotes_prueba for lote in d["lote"]])
    return ~en_prueba, en_prueba


def modelos(semilla: int) -> dict:
    return {
        "ridge": make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=1.0)),
        "boosting": HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, random_state=semilla),
    }


def metricas(y: np.ndarray, p: np.ndarray) -> dict:
    ok = ~np.isnan(p)
    if not ok.any():
        return {"mae": None, "rmse": None, "r2": None, "n": 0}
    return {
        "mae": round(float(mean_absolute_error(y[ok], p[ok])), 3),
        "rmse": round(float(np.sqrt(mean_squared_error(y[ok], p[ok]))), 3),
        "r2": round(float(r2_score(y[ok], p[ok])), 3),
        "n": int(ok.sum()),
    }


def clases_epef(y: np.ndarray, limites: tuple[float, float]) -> np.ndarray:
    return np.digitize(y, limites)  # 0 bajo, 1 normal, 2 alto


def entrenar(dataset: Path, carpeta: Path, semilla: int = 42, avisar=print) -> dict:
    carpeta.mkdir(parents=True, exist_ok=True)
    meta_dataset = json.loads(dataset.with_suffix(".json").read_text(encoding="utf-8")) if dataset.with_suffix(".json").exists() else {}
    d = cargar(dataset)
    entreno, prueba = division_temporal(d)
    X, Xe, Xp = d["X"], d["X"][entreno], d["X"][prueba]
    informe = {
        "origen": meta_dataset.get("origen", "DESCONOCIDO"), "fecha": datetime.now().isoformat(timespec="seconds"),
        "sklearn": sklearn.__version__, "semilla": semilla, "filas": len(d["filas"]),
        "lotes": {"entreno": int(len(set(d["lote"][entreno]))), "prueba": int(len(set(d["lote"][prueba])))},
        "regresion": {}, "clasificacion": {}, "importancias_peso": [], "validaciones": [],
    }
    validar = lambda nombre, ok, detalle: informe["validaciones"].append({"nombre": nombre, "ok": bool(ok), "detalle": detalle})  # noqa: E731

    objetivos_vacios = int(sum(np.isnan(d[c]).sum() for c in ("y_peso_final_g", "y_mort_final_pct", "y_epef")))
    validar("Datos completos", objetivos_vacios == 0 and informe["lotes"]["entreno"] >= MIN_LOTES and informe["lotes"]["prueba"] >= 5,
            f"{informe['lotes']['entreno']} lotes de entreno, {informe['lotes']['prueba']} de prueba, {objetivos_vacios} objetivos vacíos")

    mejores = {}
    for objetivo, base in (("y_peso_final_g", "base_peso_g"), ("y_mort_final_pct", "base_mort_pct")):
        y, ye, yp = d[objetivo], d[objetivo][entreno], d[objetivo][prueba]
        resultado = {"regla_actual": metricas(yp, d[base][prueba])}
        ajustados = {}
        for nombre, modelo in modelos(semilla).items():
            modelo.fit(Xe, ye)
            ajustados[nombre] = modelo
            resultado[nombre] = metricas(yp, modelo.predict(Xp))
            resultado[nombre]["por_corte"] = {
                int(c): metricas(yp[d["corte"][prueba] == c], modelo.predict(Xp[d["corte"][prueba] == c])) for c in sorted(set(d["corte"]))
            }
        mejor = max(ajustados, key=lambda n: resultado[n]["r2"])
        resultado["mejor"] = mejor
        mejores[objetivo] = ajustados[mejor]
        informe["regresion"][objetivo] = resultado
        joblib.dump({"modelo": ajustados[mejor], "features": FEATURES, "objetivo": objetivo, "origen": informe["origen"],
                     "sklearn": sklearn.__version__, "fecha": informe["fecha"]}, carpeta / f"modelo_{objetivo[2:]}.joblib")
        avisar(f"  {objetivo}: regla actual R² {resultado['regla_actual']['r2']} · ridge {resultado['ridge']['r2']} · boosting {resultado['boosting']['r2']}")

    # 2. Fuga: con los objetivos barajados no hay nada que aprender.
    rng = np.random.default_rng(semilla)
    barajado = clone(modelos(semilla)["boosting"]).fit(Xe, rng.permutation(d["y_peso_final_g"][entreno]))
    r2_barajado = float(r2_score(d["y_peso_final_g"][prueba], barajado.predict(Xp)))
    validar("Sin fuga de datos", r2_barajado < 0.1, f"R² con objetivos barajados: {r2_barajado:.3f} (debe quedar cerca de 0 o negativo)")

    # 3. Aprende la señal que puso la simulación.
    peso = informe["regresion"]["y_peso_final_g"]
    mejor_r2, regla_r2 = peso[peso["mejor"]]["r2"], peso["regla_actual"]["r2"]
    validar("Aprende la señal", mejor_r2 > 0.5 and (regla_r2 is None or mejor_r2 > regla_r2),
            f"peso final: R² {mejor_r2} del modelo frente a {regla_r2} de la regla actual")

    # 4. Reproducible.
    otra = clone(mejores["y_peso_final_g"]).fit(Xe, d["y_peso_final_g"][entreno])
    validar("Reproducible", np.allclose(otra.predict(Xp), mejores["y_peso_final_g"].predict(Xp)), "dos entrenamientos con la misma semilla")

    # 5. El artefacto guardado predice lo mismo.
    cargado = joblib.load(carpeta / "modelo_peso_final_g.joblib")
    validar("Artefacto", cargado["features"] == FEATURES and np.allclose(cargado["modelo"].predict(Xp), mejores["y_peso_final_g"].predict(Xp)),
            "modelo_peso_final_g.joblib se carga y predice igual")

    # Clase del lote por EPEF: los límites salen solo del entreno (terciles).
    limites = tuple(float(x) for x in np.percentile(d["y_epef"][entreno], [33.3, 66.7]))
    ce, cp = clases_epef(d["y_epef"][entreno], limites), clases_epef(d["y_epef"][prueba], limites)
    clasificador = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, random_state=semilla).fit(Xe, ce)
    pred = clasificador.predict(Xp)
    comun = np.bincount(ce).argmax()
    informe["clasificacion"] = {
        "limites_epef": [round(x, 1) for x in limites], "clases": CLASES,
        "modelo": {"exactitud": round(float(accuracy_score(cp, pred)), 3), "f1_macro": round(float(f1_score(cp, pred, average="macro")), 3)},
        "siempre_la_mas_comun": {"exactitud": round(float(accuracy_score(cp, np.full_like(cp, comun))), 3)},
    }
    joblib.dump({"modelo": clasificador, "features": FEATURES, "limites_epef": limites, "clases": CLASES, "origen": informe["origen"]},
                carpeta / "modelo_clase_lote.joblib")

    imp = permutation_importance(mejores["y_peso_final_g"], Xp, d["y_peso_final_g"][prueba], n_repeats=5, random_state=semilla)
    orden = np.argsort(imp.importances_mean)[::-1][:10]
    informe["importancias_peso"] = [{"feature": FEATURES[i], "importancia": round(float(imp.importances_mean[i]), 4)} for i in orden]

    informe["pipeline_ok"] = all(v["ok"] for v in informe["validaciones"])
    (carpeta / "metricas.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    (carpeta / "informe.md").write_text(_informe_md(informe), encoding="utf-8")
    return informe


def _informe_md(i: dict) -> str:
    aviso = "> Datos SINTÉTICOS: estas cifras validan el pipeline, no el desempeño real.\n\n" if i["origen"] == "SINTETICO" else ""
    lineas = [f"# Validación del pipeline de ML ({i['origen'].lower()})", "", aviso + f"{i['fecha']} · scikit-learn {i['sklearn']} · semilla {i['semilla']} · "
              f"{i['lotes']['entreno']} lotes de entreno y {i['lotes']['prueba']} de prueba (los más recientes).", "",
              "## Validaciones", "", "| Validación | Resultado | Detalle |", "|---|---|---|"]
    lineas += [f"| {v['nombre']} | {'PASA' if v['ok'] else 'FALLA'} | {v['detalle']} |" for v in i["validaciones"]]
    lineas += ["", "## Regresión (lotes de prueba)", "", "| Objetivo | Modelo | MAE | RMSE | R² |", "|---|---|---|---|---|"]
    for objetivo, r in i["regresion"].items():
        for nombre in ("regla_actual", "ridge", "boosting"):
            m = r[nombre]
            marca = " (elegido)" if nombre == r["mejor"] else ""
            lineas.append(f"| {objetivo} | {nombre}{marca} | {m['mae']} | {m['rmse']} | {m['r2']} |")
    c = i["clasificacion"]
    lineas += ["", "## Clase del lote por EPEF", "", f"Límites (terciles del entreno): {c['limites_epef']}.", "",
               f"Modelo: exactitud {c['modelo']['exactitud']}, F1 macro {c['modelo']['f1_macro']}. "
               f"Siempre la clase más común: exactitud {c['siempre_la_mas_comun']['exactitud']}.", "",
               "## Qué pesa más en el peso final (importancia por permutación)", ""]
    lineas += [f"- {x['feature']}: {x['importancia']}" for x in i["importancias_peso"]]
    return "\n".join(lineas) + "\n"


def main_cli() -> None:
    parser = argparse.ArgumentParser(description="Entrena y valida los modelos de ML con un dataset de ml/dataset.py.")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--salida", type=Path)
    parser.add_argument("--semilla", type=int, default=42)
    args = parser.parse_args()
    informe = entrenar(args.dataset, args.salida or args.dataset.parent / "modelos", args.semilla)
    for v in informe["validaciones"]:
        print(f"  [{'PASA' if v['ok'] else 'FALLA'}] {v['nombre']}: {v['detalle']}")
    print("Pipeline OK" if informe["pipeline_ok"] else "El pipeline tiene validaciones que fallan")


if __name__ == "__main__":
    main_cli()
