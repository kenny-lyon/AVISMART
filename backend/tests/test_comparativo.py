"""Comparativo de campañas: lotes cerrados y en curso lado a lado, con promedios por galpón y línea."""
import unittest
from datetime import date, timedelta

from app.logic import peso_esperado
from tests import test_datos_ia
from tests.evidencia_prueba import guia


class ComparativoTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20) que las pruebas de datos para la IA.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def comparar(self, quien="prod"):
        return self.client.get("/api/comparativo", headers=self.h[quien])

    def test_campanas_y_promedios(self):
        for atras in (2, 1, 0):
            self.assertEqual(self.registrar(atras, mortalidad=10, alimento_kg=300, peso_muestra_g=peso_esperado(20 - atras, "Cobb 500")).status_code, 200)
        cierre = {"fecha_cierre": date.today().isoformat(), "aves_vendidas": 2900, "peso_total_kg": 5800, "precio_venta_kg": 6,
                  "costo_pollitos": 6900, "costo_alimento": 15000, "costo_sanidad": 500, "otros_costos": 100, "peso_canal_kg": 4350}
        r = self.client.post(f"/api/lotes/{self.lote}/cerrar", headers=self.h["prod"], json=cierre)
        self.assertEqual(r.status_code, 200, r.text)
        # Una campaña nueva en el mismo galpón, todavía en curso.
        nuevo = self.client.post("/api/lotes", headers=self.h["prod"], json={
            "galpon_id": self.galpon, "linea": "Ross 308", "fecha_ingreso": date.today().isoformat(), "proveedor": "San Fernando",
            "cantidad_recibida": 3000, "descarte_llegada": 0, "peso_llegada_g": 42, "precio_pollito": 2.3, "peso_objetivo_g": 3000,
            "edad_saca_dias": 42, "adjuntos": [guia(self.client, self.h["prod"])]})
        self.assertEqual(nuevo.status_code, 200, nuevo.text)

        datos = self.comparar().json()
        self.assertEqual(len(datos["campanas"]), 2)
        en_curso, cerrada = datos["campanas"]
        self.assertTrue(en_curso["en_curso"])
        self.assertIsNone(en_curso["margen"], "sin cierre no hay resultado económico")
        self.assertEqual(cerrada["peso_venta_g"], 2000)
        self.assertEqual(cerrada["margen"], 5800 * 6 - 22500)
        self.assertEqual(cerrada["margen_ave"], round((5800 * 6 - 22500) / 2900, 2))
        self.assertEqual(cerrada["costo_kg"], round(22500 / 5800, 2))
        self.assertEqual(cerrada["rendimiento_canal_pct"], 75.0)
        self.assertEqual(cerrada["mortalidad_pct"], 1.0)
        panel = self.client.get(f"/api/lotes/{self.lote}/panel", headers=self.h["prod"]).json()
        self.assertEqual((cerrada["fcr"], cerrada["epef"]), (panel["fcr"], panel["epef"]), "mismas cifras que el panel y el reporte")

        self.assertEqual([g["grupo"] for g in datos["por_linea"]], ["Cobb 500"], "solo promedia campañas cerradas")
        self.assertEqual(datos["por_galpon"][0]["campanas"], 1)
        self.assertEqual(self.comparar("vet").status_code, 200, "el veterinario también compara")


if __name__ == "__main__":
    unittest.main()
