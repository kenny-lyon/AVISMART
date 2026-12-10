"""Calendario y pantalla «Hoy»: las fechas salen solas de los datos del lote."""
import unittest
from datetime import date, datetime, timedelta

from app.models import GastoLote, Usuario, Vacunacion
from tests import test_datos_ia


class AgendaTest(unittest.TestCase):
    # Lote Cobb 500 en el día 20, saca a los 42 días.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def agenda(self, desde: date, hasta: date, quien="prod"):
        return self.client.get(f"/api/agenda?desde={desde.isoformat()}&hasta={hasta.isoformat()}", headers=self.h[quien])

    def hoy(self, quien="prod"):
        r = self.client.get("/api/hoy", headers=self.h[quien])
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_rango_valido(self):
        hoy = date.today()
        self.assertEqual(self.agenda(hoy, hoy - timedelta(days=1)).status_code, 400)
        self.assertEqual(self.agenda(hoy, hoy + timedelta(days=200)).status_code, 400)
        self.assertEqual(self.agenda(hoy, hoy + timedelta(days=40), "vet").status_code, 200)

    def test_eventos_del_lote(self):
        hoy = date.today()
        r = self.client.post(f"/api/lotes/{self.lote}/tratamientos", headers=self.h["prod"], json={
            "medicamento": "Enrofloxacina 10 %", "dosis": "10 mg/kg", "via": "Agua de bebida", "fecha_inicio": hoy.isoformat(),
            "dias_tratamiento": 5, "dias_carencia": 7, "diagnostico": "Heces húmedas"})
        self.assertEqual(r.status_code, 200, r.text)

        datos = self.agenda(hoy - timedelta(days=25), hoy + timedelta(days=60)).json()
        por_titulo = {e["titulo"]: e for e in datos["eventos"]}
        ingreso = hoy - timedelta(days=20)
        self.assertEqual(por_titulo["Ingreso de pollitos · Galpón 01"]["fecha"], ingreso.isoformat())
        saca = por_titulo["Saca prevista · Galpón 01"]
        self.assertEqual((saca["fecha"], saca["categoria"]), ((ingreso + timedelta(days=42)).isoformat(), "PRODUCCION"))
        self.assertEqual(por_titulo["Empieza el alimento Crecimiento · Galpón 01"]["fecha"], (ingreso + timedelta(days=22)).isoformat())
        self.assertEqual(por_titulo["Galpón 01 listo para otro lote"]["fecha"], (ingreso + timedelta(days=56)).isoformat(), "saca + 14 días de vacío")
        # 5 días de tratamiento (hoy es el primero) y 7 de carencia desde el último.
        carencia = por_titulo["Fin de carencia · Enrofloxacina 10 %"]
        self.assertEqual((carencia["fecha"], carencia["categoria"]), ((hoy + timedelta(days=11)).isoformat(), "SANIDAD"))
        self.assertEqual(por_titulo["Toca inspección de bioseguridad"]["fecha"], hoy.isoformat(), "nunca se inspeccionó")
        fechas = [e["fecha"] for e in datos["eventos"]]
        self.assertEqual(fechas, sorted(fechas))

        # Un rango corto solo trae lo que cae dentro.
        corto = self.agenda(hoy + timedelta(days=1), hoy + timedelta(days=3)).json()["eventos"]
        self.assertTrue(all(hoy.isoformat() < e["fecha"] <= (hoy + timedelta(days=3)).isoformat() for e in corto))

    def test_tareas_de_hoy(self):
        hoy = date.today()
        db = self.Session()
        db.add(Vacunacion(lote_id=self.lote, nombre="Gumboro intermedia", fecha_programada=hoy, estado="PROGRAMADA"))
        prod = db.query(Usuario).filter(Usuario.rol == "PRODUCTOR").one()
        db.add(GastoLote(lote_id=self.lote, fecha=hoy, categoria="CAMA", monto=350.0, detalle="Viruta", usuario_id=prod.id, creada_en=datetime.now()))
        db.commit()
        db.close()

        datos = self.hoy()
        self.assertEqual(datos["lotes"][0]["dia_vida"], 20)
        self.assertEqual(datos["lotes"][0]["dias_para_saca"], 22)
        titulos = [t["titulo"] for t in datos["tareas"]]
        self.assertIn("Falta el registro de hoy · Galpón 01", titulos)
        self.assertIn("Aplicar la vacuna Gumboro intermedia · Galpón 01", titulos)
        self.assertTrue(any("sin comprobante" in t for t in titulos), "el gasto de hoy no tiene factura ni boleta")
        prioridades = [t["prioridad"] for t in datos["tareas"]]
        self.assertEqual(prioridades, sorted(prioridades, key=["ALTA", "MEDIA", "BAJA"].index), "lo urgente primero")
        self.assertTrue(all(t["enlace"].startswith("/") for t in datos["tareas"]))

        # Al anotar el registro del día, la tarea desaparece.
        self.assertEqual(self.registrar(0).status_code, 200)
        titulos = [t["titulo"] for t in self.hoy()["tareas"]]
        self.assertNotIn("Falta el registro de hoy · Galpón 01", titulos)

        # El veterinario no anota registros ni lleva las cuentas: no le aparecen esas tareas.
        vet = [t["titulo"] for t in self.hoy("vet")["tareas"]]
        self.assertFalse(any("registro" in t or "comprobante" in t for t in vet))


if __name__ == "__main__":
    unittest.main()
