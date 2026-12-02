"""Bandeja del veterinario: pendientes de todos los lotes activos en una sola consulta."""
import unittest
from datetime import date, timedelta

from tests import test_datos_ia


class BandejaTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20) que las pruebas de datos para la IA.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def bandeja(self, quien="vet"):
        return self.client.get("/api/veterinario/bandeja", headers=self.h[quien])

    def test_pendientes_del_lote(self):
        self.assertEqual(self.bandeja("prod").status_code, 403, "es la bandeja del veterinario")
        self.assertEqual(self.registrar(2, mortalidad=3).status_code, 200)
        self.assertEqual(self.registrar(1, mortalidad=25).status_code, 200)  # supera el umbral de 20
        self.assertEqual(self.registrar(0, mortalidad=0).status_code, 200)
        r = self.client.post(f"/api/lotes/{self.lote}/sanidad", headers=self.h["prod"],
                             json={"nombre": "Newcastle La Sota (refuerzo)", "fecha_programada": (date.today() + timedelta(days=2)).isoformat()})
        self.assertEqual(r.status_code, 200, r.text)

        datos = self.bandeja().json()
        lote = datos["lotes"][0]
        p = lote["pendientes"]
        self.assertEqual((p["bajas"], p["bajas_prioritarias"]), (1, 1), "dos días con bajas: solo el que supera el umbral exige dictamen")
        self.assertEqual(p["vacunas_por_aprobar"], 1, "la fecha que propuso el productor")
        self.assertEqual(p["oximetria"], 1, "día 20 sin ninguna medición")
        self.assertGreaterEqual(p["alertas_salud"], 1, "la mortalidad de 25 aves abrió una alerta de salud")
        self.assertEqual(lote["total"], datos["total"])

        # Al dar el dictamen de un día, la bandeja se actualiza y agenda la visita.
        bajas = self.client.get(f"/api/lotes/{self.lote}/bajas", headers=self.h["vet"]).json()["dias"]
        manana = (date.today() + timedelta(days=1)).isoformat()
        r = self.client.post(f"/api/registros/{bajas[0]['registro_id']}/revision", headers=self.h["vet"],
                             json={"dictamen": "VISITA", "causa": "Síndrome ascítico (mal de altura)", "fecha_visita": manana})
        self.assertEqual(r.status_code, 200, r.text)
        datos = self.bandeja().json()
        self.assertEqual(datos["lotes"][0]["pendientes"]["bajas"], 0)
        self.assertEqual([v["fecha"] for v in datos["visitas"]], [manana])


if __name__ == "__main__":
    unittest.main()
