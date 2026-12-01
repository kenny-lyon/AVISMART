"""Libro de medicamentos: ingresos con lote y vencimiento, salidas ligadas a tratamientos y avisos de vencimiento."""
import unittest
from datetime import date, timedelta

from tests import test_datos_ia


class MedicamentosTest(unittest.TestCase):
    # Mismo lote de prueba (Cobb 500, día 20) que las pruebas de datos para la IA.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown

    def ingresar(self, **datos):
        cuerpo = {"medicamento": "Enrofloxacina 10 %", "lote_fabricante": "en2405a", "vencimiento": (date.today() + timedelta(days=300)).isoformat(),
                  "cantidad": 4, "unidad": "L", "proveedor": "Distribuidora Veterinaria Sur", "registro_senasa": "f.05.20.n.0123",
                  "fecha_ingreso": date.today().isoformat(), **datos}
        return self.client.post("/api/medicamentos/ingresos", headers=self.h["prod"], json=cuerpo)

    def salida(self, ingreso, **datos):
        return self.client.post(f"/api/medicamentos/ingresos/{ingreso}/salidas", headers=self.h["prod"],
                                json={"fecha": date.today().isoformat(), "cantidad": 1, **datos})

    def tratamiento(self, medicamento="Enrofloxacina 10 %", dosis="10 mg/kg", carencia=7):
        r = self.client.post(f"/api/lotes/{self.lote}/tratamientos", headers=self.h["prod"], json={
            "medicamento": medicamento, "dosis": dosis, "via": "Agua de bebida", "fecha_inicio": date.today().isoformat(),
            "dias_tratamiento": 5, "dias_carencia": carencia})
        return r.json()["id"]

    def test_ingreso_y_trazabilidad(self):
        self.assertIn("catálogo", self.ingresar(medicamento="Jarabe casero").json()["detail"])
        self.assertIn("vencido", self.ingresar(vencimiento=date.today().isoformat()).json()["detail"])
        r = self.ingresar()
        self.assertEqual(r.status_code, 200, r.text)
        ingreso = r.json()["ingresos"][0]
        self.assertEqual((ingreso["lote_fabricante"], ingreso["existencias"], ingreso["estado"]), ("EN2405A", 4, "VIGENTE"))

        enro = self.tratamiento()
        amox = self.tratamiento("Amoxicilina", "15 mg/kg", 3)
        self.assertIn("motivo", self.salida(ingreso["id"]).json()["detail"], "sin tratamiento ni motivo")
        self.assertIn("Amoxicilina", self.salida(ingreso["id"], tratamiento_id=amox).json()["detail"], "otro medicamento")
        self.assertIn("Solo quedan 4", self.salida(ingreso["id"], cantidad=5, tratamiento_id=enro).json()["detail"])
        r = self.salida(ingreso["id"], cantidad=1.5, tratamiento_id=enro)
        self.assertEqual(r.status_code, 200, r.text)
        fila = r.json()["ingresos"][0]
        self.assertEqual(fila["existencias"], 2.5)
        self.assertEqual(fila["salidas"][0]["tratamiento"]["id"], enro)
        self.assertEqual(self.client.delete(f"/api/medicamentos/ingresos/{ingreso['id']}", headers=self.h["prod"]).status_code, 400,
                         "con salidas queda en el libro")
        pdf = self.client.get(f"/api/lotes/{self.lote}/informe-sanitario.pdf", headers=self.h["prod"])
        self.assertTrue(pdf.content.startswith(b"%PDF"), "el informe incluye el lote del fármaco")

    def test_vencimientos(self):
        hace = (date.today() - timedelta(days=100)).isoformat()
        vencido = self.ingresar(lote_fabricante="VIEJO1", fecha_ingreso=hace, vencimiento=(date.today() - timedelta(days=1)).isoformat()).json()
        self.ingresar(lote_fabricante="PRONTO1", vencimiento=(date.today() + timedelta(days=10)).isoformat())
        datos = self.client.get("/api/medicamentos", headers=self.h["vet"]).json()
        estados = {i["lote_fabricante"]: i["estado"] for i in datos["ingresos"]}
        self.assertEqual(estados, {"VIEJO1": "VENCIDO", "PRONTO1": "POR_VENCER"})
        viejo = next(i for i in vencido["ingresos"] if i["lote_fabricante"] == "VIEJO1")
        self.assertIn("venció", self.salida(viejo["id"], motivo="Uso").json()["detail"])
        self.assertEqual(self.salida(viejo["id"], fecha=hace, motivo="Descarte por rotura").status_code, 200, "antes de vencer sí")
        self.assertEqual(self.client.get("/api/veterinario/bandeja", headers=self.h["vet"]).json()["medicamentos"], {"vencidos": 1, "por_vencer": 1})


if __name__ == "__main__":
    unittest.main()
