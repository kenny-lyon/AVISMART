"""Bodega de alimento de la granja (sacos, conteo, varios galpones) y costos del lote durante la campaña."""
import unittest
from datetime import date, timedelta

from tests import test_datos_ia
from tests.evidencia_prueba import guia


class BodegaCostosTest(unittest.TestCase):
    # Lote Cobb 500 de 3000 aves en el día 20 (productor, veterinario), granja con su «Almacén de sacos».
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def bodegas(self, quien="prod"):
        return self.client.get("/api/bodegas", headers=self.h[quien]).json()["granjas"][0]["bodegas"]

    def ingreso(self, bodega, **datos):
        cuerpo = {"fecha": date.today().isoformat(), "fase": "Inicio", **datos}
        return self.client.post(f"/api/bodegas/{bodega}/ingresos", headers=self.h["prod"], json=cuerpo)

    def nuevo_lote(self):
        return self.client.post("/api/lotes", headers=self.h["prod"], json={
            "galpon_id": self.galpon, "linea": "Ross 308", "fecha_ingreso": date.today().isoformat(), "proveedor": "San Fernando",
            "cantidad_recibida": 3000, "descarte_llegada": 0, "peso_llegada_g": 42, "precio_pollito": 2.3, "peso_objetivo_g": 3000,
            "edad_saca_dias": 42, "adjuntos": [guia(self.client, self.h["prod"])]}).json()["id"]

    # ------------------------------------------------------------------ bodega
    def test_ingreso_en_sacos_consumo_en_sacos_y_lo_que_sobra_sigue_en_la_bodega(self):
        bodega = self.bodegas()[0]
        self.assertEqual((bodega["nombre"], bodega["kg_por_saco"], bodega["galpones"]), ("Almacén de sacos", 50, [{"id": self.galpon, "nombre": "Galpón 01"}]))
        self.assertIsNone(bodega["alcanza_dias"], "sin ingresos todavía no cuenta")
        r = self.ingreso(bodega["id"], sacos=20, costo_total=2400)
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual((r.json()["existencias_kg"], r.json()["sacos"]), (1000, 20))
        r = self.registrar(dias_atras=0, alimento_sacos=2, alimento_kg=0)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.client.get(f"/api/lotes/{self.lote}/panel", headers=self.h["prod"]).json()["registros"][0]["alimento_kg"], 100,
                         "2 sacos de 50 kg")
        b = self.bodegas()[0]
        self.assertEqual((b["existencias_kg"], b["consumo_diario_kg"], b["alcanza_dias"]), (900, 100, 9))
        cierre = self.client.post(f"/api/lotes/{self.lote}/cerrar", headers=self.h["prod"], json={
            "fecha_cierre": date.today().isoformat(), "aves_vendidas": 2900, "peso_total_kg": 5800, "precio_venta_kg": 6, "costo_pollitos": 6900,
            "costo_alimento": 240, "costo_sanidad": 0, "otros_costos": 0})
        self.assertEqual(cierre.status_code, 200, cierre.text)
        nuevo = self.nuevo_lote()
        inv = self.client.get(f"/api/lotes/{nuevo}/inventario", headers=self.h["prod"]).json()["resumen"]
        self.assertEqual((inv["bodega"]["nombre"], inv["existencias_kg"]), ("Almacén de sacos", 900), "el alimento se quedó en la bodega")

    def test_conteo_fisico_registra_la_merma(self):
        bodega = self.bodegas()[0]["id"]
        self.ingreso(bodega, kg=800)
        r = self.client.post(f"/api/bodegas/{bodega}/conteo", headers=self.h["prod"], json={
            "fecha": date.today().isoformat(), "fases": [{"fase": "Inicio", "sacos": 15}], "detalle": "Un saco roto"})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual((r.json()["ajustes"], r.json()["existencias_kg"], r.json()["merma_kg"]), (1, 750, 50))
        self.assertEqual(r.json()["movimientos"][0]["tipo"], "AJUSTE")

    def test_dos_bodegas_y_un_galpon_reasignado(self):
        granja = self.client.get("/api/bodegas", headers=self.h["prod"]).json()["granjas"][0]["id"]
        r = self.client.post(f"/api/granjas/{granja}/bodegas", headers=self.h["prod"], json={"nombre": "Almacén 2", "kg_por_saco": 40, "galpones": [self.galpon]})
        self.assertEqual(r.status_code, 201, r.text)
        nueva = r.json()["id"]
        self.assertEqual(self.registrar(dias_atras=0, alimento_sacos=2).status_code, 200)
        self.assertEqual(self.client.get(f"/api/lotes/{self.lote}/panel", headers=self.h["prod"]).json()["registros"][0]["alimento_kg"], 80, "sacos de 40 kg")
        self.assertEqual(self.client.get(f"/api/lotes/{self.lote}/inventario", headers=self.h["prod"]).json()["resumen"]["bodega"]["id"], nueva)
        primera = [b for b in self.bodegas() if b["id"] != nueva][0]
        self.assertEqual(primera["galpones"], [], "el galpón ya no saca de la primera")
        r = self.client.post(f"/api/granjas/{granja}/bodegas", headers=self.h["prod"], json={"nombre": "almacén 2"})
        self.assertIn("ya hay una bodega", r.json()["detail"].lower())

    def test_permisos_de_la_bodega(self):
        bodega = self.bodegas()[0]["id"]
        self.ingreso(bodega, kg=500, costo_total=1200)
        self.assertEqual(self.client.post(f"/api/bodegas/{bodega}/ingresos", headers=self.h["vet"], json={
            "fecha": date.today().isoformat(), "fase": "Inicio", "kg": 10}).status_code, 403, "el veterinario no recibe alimento")
        vista_vet = self.bodegas("vet")[0]
        self.assertEqual((vista_vet["existencias_kg"], vista_vet["valor"], vista_vet["movimientos"][0]["costo_total"]), (500, None, None),
                         "ve el alimento, no los costos")
        self.assertIn("sacos o kilos", str(self.client.post(f"/api/bodegas/{bodega}/ingresos", headers=self.h["prod"], json={
            "fecha": date.today().isoformat(), "fase": "Inicio"}).json()))

    # ------------------------------------------------------------------ costos
    def test_costo_por_kilo_vivo_y_proyeccion(self):
        bodega = self.bodegas()[0]["id"]
        self.ingreso(bodega, fecha=(date.today() - timedelta(days=5)).isoformat(), kg=2000, costo_total=5000)  # S/ 2,50 por kg
        for dias in (4, 3, 2, 1, 0):
            self.assertEqual(self.registrar(dias_atras=dias).status_code, 200)
        r = self.client.post(f"/api/lotes/{self.lote}/gastos", headers=self.h["prod"], json={
            "fecha": date.today().isoformat(), "categoria": "OPERARIO", "monto": 1300, "detalle": "Sueldo del mes"})
        self.assertEqual(r.status_code, 201, r.text)
        self.client.post(f"/api/lotes/{self.lote}/gastos", headers=self.h["prod"], json={
            "fecha": date.today().isoformat(), "categoria": "SANIDAD", "monto": 400})
        c = self.client.get(f"/api/lotes/{self.lote}/costos", headers=self.h["prod"]).json()
        self.assertEqual((c["pollitos"], c["alimento"]["costo"], c["total"]), (6900, 1250, 6900 + 1250 + 1300 + 400), "500 kg × S/ 2,50")
        self.assertAlmostEqual(c["costo_kg_vivo"], c["total"] / c["kg_vivos"], places=1)
        self.assertEqual(c["para_cierre"], {"pollitos": 6900, "alimento": 1250, "sanidad": 400, "otros": 1300})
        self.assertIsNotNone(c["proyeccion"])
        self.assertGreater(c["proyeccion"]["costo_total"], c["total"], "falta el alimento hasta la saca")
        self.assertEqual(c["faltan"], [])

    def test_costos_solo_para_el_productor_y_aviso_de_lo_que_falta(self):
        self.assertEqual(self.client.get(f"/api/lotes/{self.lote}/costos", headers=self.h["vet"]).status_code, 403)
        self.registrar(dias_atras=0)
        c = self.client.get(f"/api/lotes/{self.lote}/costos", headers=self.h["prod"]).json()
        self.assertIsNone(c["alimento"]["costo"])
        self.assertIn("el costo del alimento (en los ingresos a la bodega)", c["faltan"])
        self.assertEqual(self.client.post(f"/api/lotes/{self.lote}/gastos", headers=self.h["prod"], json={
            "fecha": date.today().isoformat(), "categoria": "JOYAS", "monto": 10}).status_code, 400)

    def test_en_los_primeros_dias_no_se_muestra_el_costo_por_kilo(self):
        granja = self.client.get("/api/bodegas", headers=self.h["prod"]).json()["granjas"][0]["id"]
        galpon = self.client.post(f"/api/granjas/{granja}/galpones", headers=self.h["prod"], json={"capacidad": 5000}).json()
        nuevo = self.client.post("/api/lotes", headers=self.h["prod"], json={
            "galpon_id": galpon.get("id") or galpon["galpones"][-1]["id"],
            "linea": "Ross 308", "fecha_ingreso": (date.today() - timedelta(days=5)).isoformat(), "proveedor": "San Fernando",
            "cantidad_recibida": 3000, "descarte_llegada": 0, "peso_llegada_g": 42, "precio_pollito": 2.3, "peso_objetivo_g": 3000,
            "edad_saca_dias": 42, "adjuntos": [guia(self.client, self.h["prod"])]}).json()["id"]
        c = self.client.get(f"/api/lotes/{nuevo}/costos", headers=self.h["prod"]).json()
        self.assertIsNone(c["costo_kg_vivo"])
        self.assertIn("día 14", c["motivo"])


if __name__ == "__main__":
    unittest.main()
