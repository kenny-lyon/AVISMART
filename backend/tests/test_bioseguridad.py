"""Bioseguridad: inspección con puntaje y vacío sanitario del galpón entre lotes."""
import unittest
from datetime import date, timedelta

from app.bioseguridad import TODOS
from tests import test_datos_ia


class BioseguridadTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20) que las pruebas de datos para la IA.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def datos(self, quien="prod"):
        return self.client.get("/api/bioseguridad", headers=self.h[quien]).json()

    def test_inspeccion(self):
        granja = self.datos()["granjas"][0]["id"]
        self.assertEqual(self.client.get("/api/veterinario/bandeja", headers=self.h["vet"]).json()["lotes"][0]["pendientes"]["bioseguridad"], 1,
                         "sin ninguna inspección")
        inspeccionar = lambda respuestas: self.client.post("/api/bioseguridad/inspecciones", headers=self.h["vet"], json={  # noqa: E731
            "granja_id": granja, "fecha": date.today().isoformat(), "respuestas": respuestas})
        self.assertIn("falta", inspeccionar({TODOS[0]: "SI"}).json()["detail"])
        respuestas = {p: "SI" for p in TODOS}
        respuestas[TODOS[0]] = "NO"
        respuestas[TODOS[1]] = "NO"
        respuestas[TODOS[2]] = "NA"
        r = inspeccionar(respuestas)
        self.assertEqual(r.status_code, 200, r.text)
        ins = r.json()["inspecciones"][0]
        self.assertEqual(ins["puntaje"], round((len(TODOS) - 3) / (len(TODOS) - 1) * 100, 1), "los que no aplican no cuentan")
        self.assertEqual(ins["a_corregir"], TODOS[:2])
        self.assertEqual(self.client.get("/api/veterinario/bandeja", headers=self.h["vet"]).json()["lotes"][0]["pendientes"]["bioseguridad"], 0)

    def test_vacio_sanitario(self):
        limpiar = lambda pasos: self.client.post("/api/bioseguridad/limpiezas", headers=self.h["prod"], json={  # noqa: E731
            "galpon_id": self.galpon, "pasos": pasos, "desinfectante": "Amonio cuaternario"})
        hoy = date.today().isoformat()
        self.assertIn("lote activo", limpiar({"lavado": hoy}).json()["detail"])
        self.assertEqual(self.datos()["granjas"][0]["galpones"][0]["estado"], "OCUPADO")
        salida = date.today() - timedelta(days=15)
        self.assertEqual(self.registrar(16, mortalidad=0, alimento_kg=50, agua_l=100).status_code, 200, "el cierre exige un registro")
        cierre = {"fecha_cierre": salida.isoformat(), "aves_vendidas": 2900, "peso_total_kg": 5800, "precio_venta_kg": 6,
                  "costo_pollitos": 6900, "costo_alimento": 15000, "costo_sanidad": 500, "otros_costos": 100}
        self.assertEqual(self.client.post(f"/api/lotes/{self.lote}/cerrar", headers=self.h["prod"], json=cierre).status_code, 200)
        galpon = lambda: self.datos()["granjas"][0]["galpones"][0]  # noqa: E731
        self.assertEqual((galpon()["estado"], galpon()["dias_vacio"]), ("SIN_LIMPIEZA", 15))
        self.assertIn("desde la salida", limpiar({"lavado": (salida - timedelta(days=1)).isoformat()}).json()["detail"])
        limpiar({"retiro_cama": (salida + timedelta(days=1)).isoformat(), "lavado": (salida + timedelta(days=2)).isoformat()})
        self.assertEqual(galpon()["estado"], "INCOMPLETA")
        r = limpiar({"desinfeccion": (salida + timedelta(days=3)).isoformat(), "cama_nueva": hoy})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(galpon()["estado"], "LISTO", "pasos obligatorios hechos y 15 días de vacío")
        self.assertEqual(len(r.json()["limpiezas"]), 1, "completa la misma limpieza, no crea otra")


if __name__ == "__main__":
    unittest.main()
