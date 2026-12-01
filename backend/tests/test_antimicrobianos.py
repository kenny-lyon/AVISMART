"""Uso de antibióticos (TI100 y categoría AMEG) e informe sanitario de la campaña."""
import unittest
from datetime import date, timedelta

from tests import test_datos_ia


class AntimicrobianosTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20, 3000 aves) que las pruebas de datos para la IA.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown

    def tratar(self, medicamento, dosis, carencia, aves=None, dias_atras=10, dias=5):
        r = self.client.post(f"/api/lotes/{self.lote}/tratamientos", headers=self.h["prod"], json={
            "medicamento": medicamento, "dosis": dosis, "via": "Agua de bebida", "fecha_inicio": (date.today() - timedelta(days=dias_atras)).isoformat(),
            "dias_tratamiento": dias, "dias_carencia": carencia, "aves_tratadas": aves})
        self.assertEqual(r.status_code, 200, r.text)

    def test_incidencia_y_categorias(self):
        vacio = self.client.get(f"/api/lotes/{self.lote}/antimicrobianos", headers=self.h["vet"]).json()
        self.assertEqual((vacio["cursos"], vacio["ti100"]), (0, 0))
        self.tratar("Enrofloxacina 10 %", "10 mg/kg", 7)                 # todo el lote: 3000 aves × 5 días
        self.tratar("Amoxicilina", "15 mg/kg", 3, aves=500, dias_atras=4)  # 500 aves × 5 días
        self.tratar("Vitaminas AD3E + electrolitos", "1 ml/L de agua", 0)  # no es antibiótico
        u = self.client.get(f"/api/lotes/{self.lote}/antimicrobianos", headers=self.h["prod"]).json()
        self.assertEqual(u["cursos"], 2)
        self.assertEqual(u["ti100"], round((3000 * 5 + 500 * 5) / (3000 * 20) * 100, 2))
        self.assertEqual(u["por_categoria"], {"A": 0, "B": 1, "C": 0, "D": 1}, "enrofloxacina es B: restringir")
        self.assertEqual(u["grupos"], ["Aminopenicilinas", "Fluoroquinolonas"])
        comp = self.client.get("/api/comparativo", headers=self.h["prod"]).json()["campanas"][0]
        self.assertEqual(comp["ti100"], u["ti100"], "el comparativo usa la misma cifra")

    def test_informe_sanitario(self):
        self.tratar("Enrofloxacina 10 %", "10 mg/kg", 7, dias_atras=3)  # carencia vigente
        r = self.client.get(f"/api/lotes/{self.lote}/informe-sanitario.pdf", headers=self.h["prod"])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.assertEqual(self.client.get(f"/api/lotes/{self.lote}/informe-sanitario.pdf").status_code, 401)


if __name__ == "__main__":
    unittest.main()
