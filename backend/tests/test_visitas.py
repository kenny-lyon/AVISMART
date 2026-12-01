"""Visita técnica: programación, puntuaciones, necropsia, informe PDF y lectura del productor."""
import unittest
from datetime import date, timedelta

from app.models import Alerta
from app.visitas import indice
from tests import test_datos_ia


class VisitasTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20) que las pruebas de datos para la IA.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown

    def resultado(self, **datos):
        return {
            "fecha": date.today().isoformat(), "estado_lote": "ENFERMO", "aves_muestra": 10,
            "puntuaciones": {"pododermatitis": [6, 3, 1], "marcha": [5, 2, 1, 1, 1, 0]},
            "aves_necropsia": 5, "necropsia": {"Síndrome ascítico": 2},
            "instalaciones": {"cama": "MAL", "ventilacion": "REGULAR"},
            "hallazgos": "Cama húmeda junto a los bebederos <zona norte> & olor fuerte.",
            "recomendaciones": "Cambiar la cama húmeda y bajar la presión de los bebederos.", **datos,
        }

    def test_indices(self):
        self.assertEqual(indice("pododermatitis", [6, 3, 1])["valor"], 35, "(0,5 × 3 + 2 × 1) / 10 × 100")
        self.assertEqual(indice("pododermatitis", [6, 3, 1])["nivel"], "BUENO")
        self.assertEqual(indice("pododermatitis", [0, 2, 8])["nivel"], "PROBLEMA")
        self.assertEqual(indice("marcha", [5, 2, 1, 1, 1, 0])["valor"], 20.0, "2 de 10 aves con 3 o más")
        self.assertIsNone(indice("tarso", [0, 0, 0]))

    def test_flujo_completo(self):
        manana = (date.today() + timedelta(days=1)).isoformat()
        programar = lambda quien: self.client.post(f"/api/lotes/{self.lote}/visitas", headers=self.h[quien], json={"fecha": manana, "motivo": "RUTINA"})  # noqa: E731
        self.assertEqual(programar("prod").status_code, 403, "la programa el veterinario")
        visita = programar("vet").json()["visitas"][0]
        self.assertEqual(visita["estado"], "PROGRAMADA")
        self.assertEqual(self.client.get("/api/veterinario/bandeja", headers=self.h["vet"]).json()["visitas"][0]["id"], visita["id"])

        enviar = lambda **d: self.client.post(f"/api/visitas/{visita['id']}/resultados", headers=self.h["vet"], json=self.resultado(**d))  # noqa: E731
        self.assertIn("más aves que en la muestra", enviar(aves_muestra=5).json()["detail"])
        self.assertIn("no válida", enviar(necropsia={"Gripe del pollo": 1}).json()["detail"])
        self.assertIn("entre 1 y 5", enviar(necropsia={"Síndrome ascítico": 9}).json()["detail"])
        r = enviar()
        self.assertEqual(r.status_code, 200, r.text)
        v = r.json()["visitas"][0]
        self.assertEqual(v["estado"], "REALIZADA")
        podo = next(p for p in v["puntuaciones"] if p["modulo"] == "pododermatitis")
        self.assertEqual((podo["valor"], podo["nivel"]), (35, "BUENO"))
        self.assertEqual(v["necropsia"][0]["prevalencia"], 40.0)
        self.assertEqual(enviar().status_code, 400, "no se registra dos veces")

        pdf = self.client.get(f"/api/visitas/{v['id']}/informe.pdf", headers=self.h["prod"])
        self.assertEqual(pdf.status_code, 200)
        self.assertTrue(pdf.content.startswith(b"%PDF"), "el texto con < y & no rompe el PDF")

        db = self.Session()
        self.assertEqual(db.query(Alerta).filter(Alerta.mensaje.startswith("Informe de la visita"), Alerta.estado == "NUEVA").count(), 1)
        db.close()
        self.assertEqual(self.client.post(f"/api/visitas/{v['id']}/leida", headers=self.h["vet"]).status_code, 403)
        leida = self.client.post(f"/api/visitas/{v['id']}/leida", headers=self.h["prod"]).json()["visitas"][0]
        self.assertIsNotNone(leida["leida_en"])
        db = self.Session()
        self.assertEqual(db.query(Alerta).filter(Alerta.mensaje.startswith("Informe de la visita")).one().estado, "ATENDIDA")
        db.close()

    def test_registrar_sin_programar_y_cancelar(self):
        r = self.client.post(f"/api/lotes/{self.lote}/visitas/realizada", headers=self.h["vet"], json={**self.resultado(), "motivo": "SEGUIMIENTO"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["visitas"][0]["motivo"], "SEGUIMIENTO")
        manana = (date.today() + timedelta(days=1)).isoformat()
        prog = self.client.post(f"/api/lotes/{self.lote}/visitas", headers=self.h["vet"], json={"fecha": manana}).json()["visitas"][0]
        self.assertEqual(self.client.delete(f"/api/visitas/{prog['id']}", headers=self.h["vet"]).status_code, 200)
        realizada = r.json()["visitas"][0]["id"]
        self.assertEqual(self.client.delete(f"/api/visitas/{realizada}", headers=self.h["vet"]).status_code, 400, "un informe no se borra")


if __name__ == "__main__":
    unittest.main()
