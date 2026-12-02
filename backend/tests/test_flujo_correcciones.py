"""Correcciones del análisis del flujo real: peso no diario, umbral en %, observación del veterinario aparte,
vacuna aplicada sin programar y plan de vacunas al abrir el lote."""
import unittest
from datetime import date, timedelta

from app.logic import peso_esperado
from tests import test_datos_ia
from tests.evidencia_prueba import guia


class FlujoCorreccionesTest(unittest.TestCase):
    # Lote Cobb 500 de 3000 aves en el día 20 (productor, veterinario).
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def panel(self):
        return self.client.get(f"/api/lotes/{self.lote}/panel", headers=self.h["prod"]).json()

    def test_el_peso_se_pide_solo_si_el_lote_lleva_una_semana_sin_pesarse(self):
        sin_peso = {"peso_muestra_g": None}
        r = self.registrar(dias_atras=2, **sin_peso)
        self.assertEqual(r.status_code, 400, "18 días desde el ingreso sin ningún pesaje")
        self.assertIn("días sin pesarse", r.json()["detail"])
        self.assertEqual(self.registrar(dias_atras=2).status_code, 200)
        self.assertEqual(self.registrar(dias_atras=1, **sin_peso).status_code, 200)
        self.assertEqual(self.registrar(dias_atras=0, **sin_peso).status_code, 200)
        p = self.panel()
        self.assertEqual(p["peso_actual_g"], round(peso_esperado(18, "Cobb 500"), 1), "el último día pesado")
        self.assertEqual([r["peso_muestra_g"] for r in p["registros"]], [None, None, round(peso_esperado(18, "Cobb 500"), 1)])
        self.assertIsNotNone(p["fcr"])

    def test_umbral_en_porcentaje_de_las_aves_vivas(self):
        p = self.panel()
        self.assertEqual((p["umbral_mortalidad_pct"], p["umbral_mortalidad"]), (0.4, 12), "0,4 % de 3000 aves")
        self.assertEqual(self.registrar(dias_atras=2, mortalidad=12).json()["alertas"], [], "12 no supera 12")
        alertas = self.registrar(dias_atras=1, mortalidad=13).json()["alertas"]
        self.assertEqual(len(alertas), 1)
        self.assertIn("El umbral es 0.4 % (12 aves)", alertas[0]["mensaje"])
        # El veterinario lo sube a 1 %: con ~2975 aves son 30.
        self.assertEqual(self.client.put("/api/umbral", headers=self.h["vet"], json={"mortalidad_pct": 1}).status_code, 200)
        self.assertEqual(self.registrar(dias_atras=0, mortalidad=25).json()["alertas"], [])

    def test_la_observacion_del_veterinario_no_reemplaza_el_motivo(self):
        r = self.client.post(f"/api/lotes/{self.lote}/tratamientos", headers=self.h["prod"], json={
            "medicamento": "Enrofloxacina 10 %", "dosis": "10 mg/kg", "via": "Agua de bebida", "fecha_inicio": date.today().isoformat(),
            "dias_tratamiento": 5, "dias_carencia": 7, "diagnostico": "Heces húmedas y aves decaídas"})
        self.assertEqual(r.status_code, 200, r.text)
        r = self.client.post(f"/api/tratamientos/{r.json()['id']}/validar", headers=self.h["vet"], json={"decision": "VALIDADA", "observacion": "Conforme"})
        self.assertEqual((r.json()["diagnostico"], r.json()["observacion_vet"]), ("Heces húmedas y aves decaídas", "Conforme"))
        uso = self.client.get(f"/api/lotes/{self.lote}/antimicrobianos", headers=self.h["prod"]).json()
        self.assertEqual(uso["tratamientos"][0]["diagnostico"], "Heces húmedas y aves decaídas")

    def test_vacuna_aplicada_sin_programar(self):
        vacuna = lambda quien, **d: self.client.post(f"/api/lotes/{self.lote}/sanidad", headers=self.h[quien], json={  # noqa: E731
            "nombre": "Newcastle La Sota (refuerzo)", "fecha_programada": date.today().isoformat(), "ya_aplicada": True, "nota": "Frasco 77", **d})
        self.assertEqual(vacuna("vet").status_code, 400, "el veterinario no registra aplicaciones")
        self.assertIn("futura", vacuna("prod", fecha_programada=(date.today() + timedelta(days=1)).isoformat()).json()["detail"])
        r = vacuna("prod")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["estado"], r.json()["nota_aplicacion"]), ("APLICADA", "Frasco 77"))
        r = self.client.post(f"/api/vacunas/{r.json()['id']}/validar", headers=self.h["vet"], json={"decision": "VALIDADA", "observacion": "ok"})
        self.assertEqual(r.json()["estado"], "VALIDADA", "solo faltaba la conformidad")

    def test_el_plan_de_vacunas_se_programa_al_abrir_el_lote(self):
        r = self.client.put("/api/protocolos/vacunas", headers=self.h["vet"], json={"vacunas": [
            {"vacuna": "Gumboro (cepa intermedia)", "dia": 14}, {"vacuna": "Newcastle La Sota (refuerzo)", "dia": 18}]})
        self.assertEqual(r.status_code, 200, r.text)
        granja = self.client.get("/api/resumen", headers=self.h["prod"]).json()["granjas"][0]["id"]
        galpon = self.client.post(f"/api/granjas/{granja}/galpones", headers=self.h["prod"], json={"capacidad": 5000}).json()
        galpon_id = galpon.get("id") or galpon["galpones"][-1]["id"]
        r = self.client.post("/api/lotes", headers=self.h["prod"], json={
            "galpon_id": galpon_id, "linea": "Ross 308", "fecha_ingreso": date.today().isoformat(), "proveedor": "San Fernando",
            "cantidad_recibida": 3000, "descarte_llegada": 0, "peso_llegada_g": 42, "precio_pollito": 2.3, "peso_objetivo_g": 3000,
            "edad_saca_dias": 42, "adjuntos": [guia(self.client, self.h["prod"])]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["vacunas_del_plan"], 2)
        vacunas = self.client.get(f"/api/lotes/{r.json()['id']}/sanidad", headers=self.h["prod"]).json()["vacunas"]
        self.assertEqual(sorted((v["nombre"], v["estado"]) for v in vacunas),
                         [("Gumboro (cepa intermedia)", "PROGRAMADA"), ("Newcastle La Sota (refuerzo)", "PROGRAMADA")])

    # ------------------------------------------------------------------ prioridad baja
    def test_lectura_de_clima_con_su_hora(self):
        from datetime import datetime
        clima = lambda cuando: self.client.post(f"/api/lotes/{self.lote}/clima", headers=self.h["prod"], json={  # noqa: E731
            "temperatura": 15, "humedad": 60, "fecha_hora": cuando.strftime("%Y-%m-%dT%H:%M") if cuando else None})
        ayer = datetime.now() - timedelta(days=1)
        r = clima(ayer)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["alertas"][0]["fecha_ref"], ayer.date().isoformat(), "la alerta de frío es del día de la lectura")
        self.assertIsNone(r.json()["lectura"]["temp_exterior"], "el clima de la zona de ahora no es el de ayer")
        self.assertIn("futura", clima(datetime.now() + timedelta(hours=2)).json()["detail"])
        self.assertIn("últimos 7 días", clima(datetime.now() - timedelta(days=9)).json()["detail"])
        self.assertEqual(clima(None).status_code, 200, "sin hora = ahora")

    def test_una_sola_alerta_de_alimento_con_los_numeros_al_dia(self):
        self.client.post(f"/api/lotes/{self.lote}/inventario/entregas", headers=self.h["prod"], json={
            "fecha": (date.today() - timedelta(days=2)).isoformat(), "fase": "Inicio", "kg": 150})
        self.assertEqual(self.registrar(dias_atras=2).json()["alertas"][-1]["tipo"], "ALIMENTO")
        self.assertEqual([a["tipo"] for a in self.registrar(dias_atras=1).json()["alertas"]], [], "no se repite")
        alimento = [a for a in self.client.get("/api/alertas", headers=self.h["prod"]).json() if a["tipo"] == "ALIMENTO"]
        self.assertEqual(len(alimento), 1)
        self.assertIn("agotado", alimento[0]["mensaje"], "se actualizó: ya se anotó más consumo que lo recibido")

    def test_el_sobrante_de_alimento_pasa_al_lote_siguiente_del_galpon(self):
        self.client.post(f"/api/lotes/{self.lote}/inventario/entregas", headers=self.h["prod"], json={
            "fecha": date.today().isoformat(), "fase": "Inicio", "kg": 1000, "costo_total": 2400})
        self.assertEqual(self.registrar(dias_atras=0).status_code, 200)  # consume 100 kg
        r = self.client.post(f"/api/lotes/{self.lote}/cerrar", headers=self.h["prod"], json={
            "fecha_cierre": date.today().isoformat(), "aves_vendidas": 2900, "peso_total_kg": 5800, "precio_venta_kg": 6, "costo_pollitos": 6900,
            "costo_alimento": 2400, "costo_sanidad": 500, "otros_costos": 100})
        self.assertEqual(r.status_code, 200, r.text)
        nuevo = self.client.post("/api/lotes", headers=self.h["prod"], json={
            "galpon_id": self.galpon, "linea": "Ross 308", "fecha_ingreso": date.today().isoformat(), "proveedor": "San Fernando",
            "cantidad_recibida": 3000, "descarte_llegada": 0, "peso_llegada_g": 42, "precio_pollito": 2.3, "peso_objetivo_g": 3000,
            "edad_saca_dias": 42, "adjuntos": [guia(self.client, self.h["prod"])]}).json()["id"]
        inv = self.client.get(f"/api/lotes/{nuevo}/inventario", headers=self.h["prod"]).json()
        self.assertEqual((inv["sobrante"]["kg"], inv["sobrante"]["por_fase"]), (900, [{"fase": "Inicio", "kg": 900}]))
        inv = self.client.post(f"/api/lotes/{nuevo}/inventario/sobrante", headers=self.h["prod"]).json()
        self.assertEqual((inv["resumen"]["recibido_kg"], inv["resumen"]["costo_total"], inv["sobrante"]), (900, 0, None), "sin costo y una sola vez")
        self.assertEqual(self.client.post(f"/api/lotes/{nuevo}/inventario/sobrante", headers=self.h["prod"]).status_code, 400)

    def test_nombres_con_abreviatura(self):
        r = self.client.post("/api/usuarios", headers=self.h["prod"], json={"nombre": "Dra. Ana Pérez", "email": "ana.perez@c.pe", "rol": "VETERINARIO"})
        self.assertEqual(r.status_code, 200, r.text)

    def test_el_veterinario_ve_el_comparativo_sin_datos_economicos(self):
        vet = self.client.get("/api/comparativo", headers=self.h["vet"]).json()
        prod = self.client.get("/api/comparativo", headers=self.h["prod"]).json()
        self.assertEqual((vet["economia"], prod["economia"]), (False, True))
        self.assertTrue(all(c["margen"] is None and c["costo_kg"] is None for c in vet["campanas"]))
        self.assertEqual(vet["campanas"][0]["mortalidad_pct"], prod["campanas"][0]["mortalidad_pct"])


if __name__ == "__main__":
    unittest.main()
