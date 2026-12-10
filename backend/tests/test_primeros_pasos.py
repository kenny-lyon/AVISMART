"""Primeros pasos: cada paso se marca solo, según los datos que ya cargó el cliente."""
import unittest

from app.models import Organizacion, PlanVacunaCliente
from tests import test_datos_ia


class PrimerosPasosTest(unittest.TestCase):
    # Cliente con productor y veterinario, una granja con su galpón y un lote abierto (sin registros todavía).
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def ver(self, quien="prod"):
        r = self.client.get("/api/primeros-pasos", headers=self.h[quien])
        self.assertEqual(r.status_code, 200, r.text)
        datos = r.json()
        return datos, {p["id"]: p for p in datos["pasos"]}

    def test_productor(self):
        datos, p = self.ver()
        self.assertTrue(p["granja"]["hecho"])
        self.assertFalse(p["personal"]["hecho"])
        self.assertIn("operario", p["personal"]["detalle"], "ya tiene veterinario; falta el operario")
        self.assertNotIn("veterinario", p["personal"]["detalle"])
        self.assertTrue(p["lote"]["hecho"])
        self.assertFalse(p["alimento"]["hecho"], "la bodega no tiene ingresos ni conteos")
        self.assertFalse(p["registro"]["hecho"])
        self.assertTrue(p["ruc"]["opcional"])
        self.assertFalse(datos["completo"])
        self.assertTrue(all(x["enlace"].startswith("/") for x in datos["pasos"]))

        self.assertEqual(self.registrar(0).status_code, 200)
        db = self.Session()
        db.query(Organizacion).one().ruc = "20600000005"
        db.commit()
        db.close()
        datos2, p = self.ver()
        self.assertTrue(p["registro"]["hecho"])
        self.assertTrue(p["ruc"]["hecho"])
        self.assertEqual(datos2["hechos"], datos["hechos"] + 2)

    def test_veterinario(self):
        datos, p = self.ver("vet")
        self.assertEqual(list(p), ["plan", "recetas", "umbral"])
        self.assertFalse(p["plan"]["hecho"])
        db = self.Session()
        org = db.query(Organizacion).one()
        db.add(PlanVacunaCliente(organizacion_id=org.id, vacuna="Gumboro intermedia", dia=14))
        db.commit()
        db.close()
        _, p = self.ver("vet")
        self.assertTrue(p["plan"]["hecho"])
        # El productor también lo ve hecho: es el mismo plan del cliente.
        _, p = self.ver("prod")
        self.assertTrue(p["plan"]["hecho"])


if __name__ == "__main__":
    unittest.main()
