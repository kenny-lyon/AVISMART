"""Bodega de alimento: ingresos, existencias, días que alcanza y alerta para pedir a tiempo."""
import unittest
from datetime import date, timedelta

from app.models import Alerta
from tests import test_datos_ia


class InventarioTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20) que las pruebas de datos para la IA; su granja tiene un «Almacén de sacos».
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def bodega(self):
        return self.client.get("/api/bodegas", headers=self.h["prod"]).json()["granjas"][0]["bodegas"][0]

    def entregar(self, quien="prod", dias_atras=3, **datos):
        cuerpo = {"fecha": (date.today() - timedelta(days=dias_atras)).isoformat(), "fase": "Crecimiento", "kg": 1000, **datos}
        return self.client.post(f"/api/bodegas/{self.bodega()['id']}/ingresos", headers=self.h[quien], json=cuerpo)

    def inventario(self):
        return self.client.get(f"/api/lotes/{self.lote}/panel", headers=self.h["prod"]).json()["inventario"]

    def alertas(self):
        db = self.Session()
        try:
            return [a.mensaje for a in db.query(Alerta).filter(Alerta.tipo == "ALIMENTO")]
        finally:
            db.close()

    def test_validaciones(self):
        inv = self.inventario()
        self.assertEqual((inv["con_movimientos"], inv["alcanza_dias"]), (False, None), "sin ingresos la bodega no cuenta")
        self.assertEqual(self.entregar("vet").status_code, 403, "el veterinario no recibe alimento")
        self.assertIn("tipo de alimento", self.entregar(fase="Galletas").json()["detail"])
        self.assertIn("últimos 60 días", self.entregar(dias_atras=-1).json()["detail"])
        self.assertIn("últimos 60 días", self.entregar(dias_atras=90).json()["detail"])

    def test_existencias_y_costo(self):
        self.registrar(5, alimento_kg=90)  # antes del primer ingreso: no se descuenta
        self.assertEqual(self.entregar(costo_total=2100, proveedor="Molino Sur", guia="EG01-0042").status_code, 201)
        self.assertEqual(self.entregar(dias_atras=1, fase="Acabado", kg=500).status_code, 201)
        for atras in (2, 1, 0):
            self.assertEqual(self.registrar(atras, alimento_kg=100, fase_alimento="Crecimiento").status_code, 200)
        inv = self.inventario()
        self.assertEqual((inv["existencias_kg"], inv["sacos"]), (1200, 24))
        self.assertEqual(inv["alcanza_dias"], 12)
        fases = {f["fase"]: f["existencias_kg"] for f in inv["por_fase"]}
        self.assertEqual(fases, {"Crecimiento": 700, "Acabado": 500})
        b = self.bodega()
        self.assertEqual(b["valor"], 2520, "700 kg de Crecimiento a S/ 2,10; los 500 de Acabado sin costo, al promedio (S/ 2,10)")
        self.assertEqual(self.alertas(), [], "alcanza para 12 días")

    def test_avisa_cuando_queda_poco(self):
        self.entregar(kg=400)
        for atras in (2, 1, 0):
            self.registrar(atras, alimento_kg=100)
        self.assertEqual(self.inventario()["existencias_kg"], 100)
        alertas = self.alertas()
        self.assertEqual(len(alertas), 1, "una sola alerta abierta por bodega")
        self.assertTrue(alertas[0].startswith("Almacén de sacos: alimento para"), alertas[0])

    def test_un_ingreso_atiende_la_alerta(self):
        self.entregar(kg=400)
        for atras in (2, 1, 0):
            self.registrar(atras, alimento_kg=100)
        self.entregar(dias_atras=0, kg=2000)
        db = self.Session()
        try:
            estados = [a.estado for a in db.query(Alerta).filter(Alerta.tipo == "ALIMENTO")]
        finally:
            db.close()
        self.assertEqual(estados, ["ATENDIDA"])

    def test_borrar_ingreso(self):
        movimiento = self.entregar().json()["movimientos"][0]["id"]
        self.assertEqual(self.client.delete(f"/api/bodegas/movimientos/{movimiento}", headers=self.h["vet"]).status_code, 403)
        r = self.client.delete(f"/api/bodegas/movimientos/{movimiento}", headers=self.h["prod"])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["movimientos"], r.json()["con_movimientos"]), ([], False))


if __name__ == "__main__":
    unittest.main()
