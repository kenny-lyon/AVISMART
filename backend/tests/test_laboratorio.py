"""Laboratorio: serología con GMT y CV, resultados positivos que avisan y muestras atrasadas en la bandeja."""
import math
import unittest
from datetime import date, timedelta

from app.laboratorio import serologia
from app.models import Alerta
from tests import test_datos_ia


class LaboratorioTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20) que las pruebas de datos para la IA.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown

    def enviar(self, quien="vet", dias_atras=2, **datos):
        cuerpo = {"tipo": "SEROLOGIA", "prueba": "ELISA Newcastle", "laboratorio": "Laboratorio regional", "muestras": 5,
                  "fecha_toma": (date.today() - timedelta(days=dias_atras)).isoformat(), **datos}
        return self.client.post(f"/api/lotes/{self.lote}/laboratorio", headers=self.h[quien], json=cuerpo)

    def resultado(self, muestra, **datos):
        cuerpo = {"fecha_resultado": date.today().isoformat(), "interpretacion": "Respuesta vacunal adecuada.", **datos}
        return self.client.post(f"/api/laboratorio/{muestra}/resultado", headers=self.h["vet"], json=cuerpo)

    def test_calculos_de_serologia(self):
        s = serologia([1000, 4000, 2000, 0])
        self.assertEqual(s["gmt"], round(math.exp((math.log(1000) + math.log(4000) + math.log(2000)) / 3)), "GMT de las aves con título")
        self.assertEqual(s["seropositivas_pct"], 75.0)
        self.assertEqual(s["nivel_cv"], "DISPAREJO")
        self.assertEqual(serologia([3000, 3200, 2900, 3100])["nivel_cv"], "PAREJO")

    def test_serologia(self):
        self.assertEqual(self.enviar("prod").status_code, 403, "la registra el veterinario")
        self.assertIn("lista", self.enviar(prueba="ELISA de algo").json()["detail"])
        muestra = self.enviar().json()["muestras"][0]
        self.assertEqual(muestra["estado"], "ENVIADA")
        self.assertIn("títulos", self.resultado(muestra["id"]).json()["detail"])
        self.assertIn("más títulos", self.resultado(muestra["id"], titulos=[1] * 6).json()["detail"])
        r = self.resultado(muestra["id"], titulos=[3000, 3200, 2900, 3100, 2800])
        self.assertEqual(r.status_code, 200, r.text)
        datos = r.json()
        self.assertEqual(datos["muestras"][0]["serologia"]["nivel_cv"], "PAREJO")
        self.assertEqual(len(datos["evolucion"]["ELISA Newcastle"]), 1)
        self.assertEqual(self.resultado(muestra["id"], titulos=[1]).status_code, 400, "no se registra dos veces")
        self.assertEqual(self.client.delete(f"/api/laboratorio/{muestra['id']}", headers=self.h["vet"]).status_code, 400, "un resultado no se borra")

    def test_positivo_avisa_y_bandeja(self):
        muestra = self.enviar(tipo="BACTERIOLOGIA", prueba="Salmonella spp.", dias_atras=10).json()["muestras"][0]
        self.assertEqual(self.client.get("/api/veterinario/bandeja", headers=self.h["vet"]).json()["lotes"][0]["pendientes"]["laboratorio"], 1,
                         "10 días sin resultado")
        self.assertIn("positivo, negativo", self.resultado(muestra["id"]).json()["detail"])
        r = self.resultado(muestra["id"], resultado="POSITIVO", detalle="Salmonella Enteritidis", interpretacion="Reforzar bioseguridad y avisar a SENASA.")
        self.assertEqual(r.status_code, 200, r.text)
        db = self.Session()
        alerta = db.query(Alerta).filter(Alerta.mensaje.startswith("Laboratorio")).one()
        self.assertEqual(alerta.tipo, "SALUD")
        self.assertIn("Enteritidis", alerta.mensaje)
        db.close()
        self.assertEqual(self.client.get("/api/veterinario/bandeja", headers=self.h["vet"]).json()["lotes"][0]["pendientes"]["laboratorio"], 0)


if __name__ == "__main__":
    unittest.main()
