"""Inventario de alimento: entregas, existencias, días que alcanza y alerta para pedir a tiempo."""
import unittest
from datetime import date, timedelta

from app.models import Alerta
from tests import test_datos_ia


class InventarioTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20) que las pruebas de datos para la IA.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def entregar(self, quien="prod", dias_atras=3, **datos):
        cuerpo = {"fecha": (date.today() - timedelta(days=dias_atras)).isoformat(), "fase": "Crecimiento", "kg": 1000, **datos}
        return self.client.post(f"/api/lotes/{self.lote}/inventario/entregas", headers=self.h[quien], json=cuerpo)

    def inventario(self):
        return self.client.get(f"/api/lotes/{self.lote}/panel", headers=self.h["prod"]).json()["inventario"]

    def alertas(self):
        db = self.Session()
        try:
            return [a.mensaje for a in db.query(Alerta).filter(Alerta.tipo == "ALIMENTO")]
        finally:
            db.close()

    def test_validaciones(self):
        self.assertIsNone(self.inventario(), "sin entregas no hay inventario")
        self.assertEqual(self.entregar("vet").status_code, 403, "el veterinario no recibe alimento")
        self.assertIn("tipo de alimento", self.entregar(fase="Galletas").json()["detail"])
        self.assertIn("fuera del lote", self.entregar(dias_atras=-1).json()["detail"])
        self.assertIn("fuera del lote", self.entregar(dias_atras=30).json()["detail"])

    def test_existencias_y_costo(self):
        self.registrar(5, alimento_kg=90)  # antes de la primera entrega: no se descuenta
        self.assertEqual(self.entregar(costo_total=2100, proveedor="Molino Sur", guia="EG01-0042").status_code, 200)
        self.assertEqual(self.entregar(dias_atras=1, fase="Acabado", kg=500).status_code, 200)
        for atras in (2, 1, 0):
            self.assertEqual(self.registrar(atras, alimento_kg=100, fase_alimento="Crecimiento").status_code, 200)
        inv = self.inventario()
        self.assertEqual((inv["recibido_kg"], inv["consumido_kg"], inv["existencias_kg"]), (1500, 300, 1200))
        self.assertEqual(inv["alcanza_dias"], 12)
        self.assertEqual(inv["costo_total"], 2100)
        self.assertEqual(inv["entregas_sin_costo"], 1)
        fases = {f["fase"]: f["existencias_kg"] for f in inv["por_fase"]}
        self.assertEqual(fases, {"Crecimiento": 700, "Acabado": 500})
        self.assertEqual(self.alertas(), [], "alcanza para 12 días")

    def test_avisa_cuando_queda_poco(self):
        self.entregar(kg=400)
        for atras in (2, 1, 0):
            self.registrar(atras, alimento_kg=100)
        self.assertEqual(self.inventario()["existencias_kg"], 100)
        alertas = self.alertas()
        self.assertEqual(len(alertas), 1, "una sola alerta por día")
        self.assertTrue(alertas[0].startswith("Alimento para"), alertas[0])

    def test_borrar_entrega(self):
        entrega = self.entregar().json()["entregas"][0]["id"]
        self.assertEqual(self.client.delete(f"/api/inventario/entregas/{entrega}", headers=self.h["vet"]).status_code, 403)
        r = self.client.delete(f"/api/inventario/entregas/{entrega}", headers=self.h["prod"])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIsNone(r.json()["resumen"])


if __name__ == "__main__":
    unittest.main()
