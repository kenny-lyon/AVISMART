"""Laboratorio de ML: la simulación pasa por las reglas del sistema, el dataset no mira el futuro y el entrenamiento
valida su propio pipeline. Se salta si scikit-learn no está instalado (requirements-ml.txt)."""
import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path

TIENE_ML = importlib.util.find_spec("sklearn") is not None


@unittest.skipUnless(TIENE_ML, "instala requirements-ml.txt para probar el laboratorio de ML")
class SimulacionYDatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ml import simular

        cls.carpeta = Path(tempfile.mkdtemp(prefix="avismart_ml_"))
        cls.resumen = simular.simular(4, 3, cls.carpeta, avisar=lambda *_: None)

    def test_la_simulacion_respeta_las_validaciones_del_sistema(self):
        self.assertEqual(self.resumen["rechazos"], [], "ningún dato simulado debe ser imposible para el sistema")
        self.assertEqual(self.resumen["cerrados"], 4)
        self.assertTrue((self.carpeta / "verdad.csv").exists())

    def test_nunca_usa_la_base_del_sistema(self):
        from ml import simular

        with self.assertRaises(SystemExit):
            simular.preparar_entorno(simular.BASE_REAL)

    def test_el_dataset_no_mira_despues_del_corte(self):
        from ml import dataset
        from app.models import Alerta, LecturaAmbiental, Lote, MedicionOxigeno, RegistroDiario

        db = dataset.abrir(Path(self.resumen["base"]))
        try:
            lote = db.query(Lote).first()
            registros = db.query(RegistroDiario).filter_by(lote_id=lote.id).all()
            lecturas = db.query(LecturaAmbiental).filter_by(galpon_id=lote.galpon_id).all()
            oxis = db.query(MedicionOxigeno).filter_by(lote_id=lote.id).all()
            alertas = db.query(Alerta).filter_by(lote_id=lote.id).all()
            antes = dataset.features_al_corte(lote, registros, lecturas, oxis, alertas, 21)
            # Lo que pasa después del corte cambia por completo: las variables del día 21 no deben moverse.
            despues_del_corte = lambda f: (f - lote.fecha_ingreso).days > 21  # noqa: E731
            cambiados = 0
            for r in registros:
                if despues_del_corte(r.fecha):
                    r.mortalidad, r.alimento_kg, r.peso_muestra_g = r.mortalidad * 50 + 99, 1, 5000
                    cambiados += 1
            for o in oxis:
                if despues_del_corte(o.fecha):
                    o.spo2_promedio = 50
                    cambiados += 1
            for x in lecturas:
                if despues_del_corte(x.fecha_hora.date()):
                    x.temperatura = -10
            self.assertGreater(cambiados, 0)
            despues = dataset.features_al_corte(lote, registros, lecturas, oxis, alertas, 21)
            self.assertEqual(despues, antes)
            db.rollback()
        finally:
            db.close()

        filas = dataset.construir(Path(self.resumen["base"]))
        self.assertTrue(filas)
        self.assertEqual(set(filas[0]), set(dataset.COLUMNAS))
        self.assertTrue(all(f["y_peso_final_g"] > 500 for f in filas))


@unittest.skipUnless(TIENE_ML, "instala requirements-ml.txt para probar el laboratorio de ML")
class EntrenamientoTest(unittest.TestCase):
    def test_valida_el_pipeline_y_guarda_los_modelos(self):
        import numpy as np

        from ml import dataset, entrenar

        rng = np.random.default_rng(0)
        carpeta = Path(tempfile.mkdtemp(prefix="avismart_ml_"))
        filas = []
        for lote in range(80):
            x = {f: float(rng.normal()) for f in dataset.FEATURES}
            for corte in (21, 28):
                fila = {"lote_id": lote, "granja": "G", "galpon": "Galpón 01", "linea": "Cobb 500",
                        "fecha_ingreso": f"2025-{1 + lote // 8:02d}-{1 + lote % 8:02d}", **x, "dia_corte": corte}
                fila["y_peso_final_g"] = 2600 + 300 * x["razon_curva"] - 120 * x["altitud_m"] + rng.normal(0, 30)
                fila["y_mort_final_pct"] = 8 + 2 * x["spo2_cambio"] + rng.normal(0, 0.5)
                fila["y_epef"] = 300 + 40 * x["razon_curva"] + rng.normal(0, 5)
                fila["base_peso_g"] = 2600 + 200 * x["razon_curva"]
                fila["base_mort_pct"] = 8
                fila["y_fcr"] = 1.8
                filas.append(fila)
        dataset.guardar(filas, carpeta / "dataset.csv", "PRUEBA")
        informe = entrenar.entrenar(carpeta / "dataset.csv", carpeta / "modelos", avisar=lambda *_: None)
        self.assertTrue(informe["pipeline_ok"], informe["validaciones"])
        self.assertGreater(informe["regresion"]["y_mort_final_pct"]["ridge"]["r2"], 0.8)
        self.assertEqual({x["feature"] for x in informe["importancias_peso"][:2]}, {"razon_curva", "altitud_m"})
        for nombre in ("modelo_peso_final_g.joblib", "modelo_mort_final_pct.joblib", "modelo_clase_lote.joblib", "informe.md", "metricas.json"):
            self.assertTrue((carpeta / "modelos" / nombre).exists(), nombre)
        with open(carpeta / "dataset.csv", encoding="utf-8") as archivo:
            self.assertEqual(len(list(csv.DictReader(archivo))), 160)

    def test_detecta_un_dataset_sin_senal(self):
        import numpy as np

        from ml import dataset, entrenar

        rng = np.random.default_rng(1)
        carpeta = Path(tempfile.mkdtemp(prefix="avismart_ml_"))
        filas = [{"lote_id": n, "fecha_ingreso": f"2025-01-{1 + n % 28:02d}", "dia_corte": 21,
                  **{f: float(rng.normal()) for f in dataset.FEATURES if f != "dia_corte"},
                  "y_peso_final_g": float(rng.normal(2500, 200)), "y_mort_final_pct": float(rng.normal(8, 2)), "y_epef": float(rng.normal(300, 30)),
                  "base_peso_g": 2500, "base_mort_pct": 8} for n in range(60)]
        dataset.guardar(filas, carpeta / "dataset.csv", "PRUEBA")
        informe = entrenar.entrenar(carpeta / "dataset.csv", carpeta / "modelos", avisar=lambda *_: None)
        self.assertFalse(next(v for v in informe["validaciones"] if v["nombre"] == "Aprende la señal")["ok"],
                         "sin relación entre datos y objetivo, la validación debe fallar")
        self.assertFalse(informe["pipeline_ok"])


if __name__ == "__main__":
    unittest.main()
