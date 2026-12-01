"""Protocolos del veterinario: recetas modelo y plan de vacunación del cliente."""
import unittest

from tests import test_datos_ia


class ProtocolosTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20) que las pruebas de datos para la IA.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown

    RECETA = {"diagnostico": "Colibacilosis", "medicamento": "Enrofloxacina 10 %", "dosis": "10 mg/kg", "via": "Agua de bebida",
              "dias": 5, "carencia": 7, "indicaciones": "Retirar la cama húmeda."}

    def crear(self, quien="vet", **cambios):
        return self.client.post("/api/protocolos/tratamientos", headers=self.h[quien], json={**self.RECETA, **cambios})

    def test_recetas_modelo(self):
        self.assertEqual(self.crear("prod").status_code, 403, "las define el veterinario")
        self.assertIn("al menos 7 días", self.crear(carencia=3).json()["detail"], "no menos que la etiqueta")
        self.assertIn("dosis", self.crear(dosis="99 mg/kg").json()["detail"])
        r = self.crear()
        self.assertEqual(r.status_code, 200, r.text)
        receta = r.json()["tratamientos"][0]
        self.assertEqual(receta["antibiotico"]["ameg"], "B")
        editado = self.client.put(f"/api/protocolos/tratamientos/{receta['id']}", headers=self.h["vet"], json={**self.RECETA, "carencia": 10})
        self.assertEqual(editado.json()["tratamientos"][0]["carencia"], 10)
        self.assertEqual(len(self.client.get("/api/protocolos", headers=self.h["prod"]).json()["tratamientos"]), 1, "el productor los consulta")
        self.assertEqual(self.client.delete(f"/api/protocolos/tratamientos/{receta['id']}", headers=self.h["vet"]).json()["tratamientos"], [])

    def test_plan_de_vacunas(self):
        plan = lambda vacunas: self.client.put("/api/protocolos/vacunas", headers=self.h["vet"], json={"vacunas": vacunas})  # noqa: E731
        aplicar = lambda: self.client.post(f"/api/lotes/{self.lote}/vacunas/aplicar-plan", headers=self.h["vet"])  # noqa: E731
        self.assertIn("Primero define", aplicar().json()["detail"])
        gumboro = {"vacuna": "Gumboro (cepa intermedia)", "dia": 14}
        self.assertIn("dos veces", plan([gumboro, gumboro]).json()["detail"])
        r = plan([gumboro, {"vacuna": "Newcastle La Sota (refuerzo)", "dia": 25, "nota": "Refuerzo en altura"}, {"vacuna": "Gumboro (intermedia plus)", "dia": 30}])
        self.assertEqual(r.status_code, 200, r.text)
        resultado = aplicar().json()
        self.assertEqual(len(resultado["creadas"]), 2, "el lote está en el día 20: la del día 14 ya pasó")
        self.assertIn("ya pasó", resultado["omitidas"][0]["motivo"])
        self.assertEqual(len(aplicar().json()["creadas"]), 0, "no repite las que ya están")
        vacunas = self.client.get(f"/api/lotes/{self.lote}/sanidad", headers=self.h["prod"]).json()["vacunas"]
        self.assertEqual({v["estado"] for v in vacunas}, {"PROGRAMADA"}, "programadas por el veterinario: ya aprobadas")


if __name__ == "__main__":
    unittest.main()
