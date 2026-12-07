"""Alertas en el flujo real: registros atrasados (sin señal o anotados después), cierre del lote y alimento que llega."""
import unittest
from datetime import date, timedelta

from tests import test_datos_ia


class AlertasFlujoTest(unittest.TestCase):
    # Lote Cobb 500 en el día 20, umbral de mortalidad 20.
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def alertas(self, tipo=None):
        lista = self.client.get("/api/alertas", headers=self.h["prod"]).json()
        return [a for a in lista if tipo is None or a["tipo"] == tipo]

    def test_registro_atrasado_no_tapa_la_alerta_de_hoy_y_el_dictamen_la_cierra(self):
        ayer, hoy = date.today() - timedelta(days=1), date.today()
        # El registro de ayer llega hoy (por ejemplo, se guardó sin señal) y después se registra hoy.
        self.assertEqual(self.registrar(dias_atras=1, mortalidad=50).status_code, 200)
        self.assertEqual(self.registrar(dias_atras=0, mortalidad=40).status_code, 200)
        mortalidad = [a for a in self.alertas("SALUD") if a["mensaje"].startswith("Mortalidad")]
        self.assertEqual(sorted(a["fecha_ref"] for a in mortalidad), [ayer.isoformat(), hoy.isoformat()], "una alerta por día")
        self.assertIn(f"{ayer:%d/%m/%Y}", next(a for a in mortalidad if a["fecha_ref"] == ayer.isoformat())["mensaje"])

        # El dictamen de las bajas de ayer cierra la alerta de ayer, no la de hoy.
        dia_ayer = next(d for d in self.client.get(f"/api/lotes/{self.lote}/bajas", headers=self.h["vet"]).json()["dias"] if d["fecha"] == ayer.isoformat())
        r = self.client.post(f"/api/registros/{dia_ayer['registro_id']}/revision", headers=self.h["vet"],
                             json={"dictamen": "NORMAL", "causa": "Amontonamiento por frío"})
        self.assertEqual(r.status_code, 200, r.text)
        estado = {a["fecha_ref"]: a["estado"] for a in self.alertas("SALUD") if a["mensaje"].startswith("Mortalidad")}
        self.assertEqual(estado, {ayer.isoformat(): "ATENDIDA", hoy.isoformat(): "NUEVA"})

    def test_la_entrega_de_alimento_cierra_su_alerta_y_el_cierre_del_lote_cierra_las_demas(self):
        bodega = self.client.get("/api/bodegas", headers=self.h["prod"]).json()["granjas"][0]["bodegas"][0]["id"]
        entrega = lambda kg, dias_atras: self.client.post(f"/api/bodegas/{bodega}/ingresos", headers=self.h["prod"], json={  # noqa: E731
            "fecha": (date.today() - timedelta(days=dias_atras)).isoformat(), "fase": "Inicio", "kg": kg})
        self.assertEqual(entrega(150, 1).status_code, 201)
        self.assertEqual(self.registrar(dias_atras=1, mortalidad=30).status_code, 200)  # 100 kg: quedan 50, medio día
        self.assertEqual([a["estado"] for a in self.alertas("ALIMENTO")], ["NUEVA"])
        self.assertEqual(entrega(1000, 0).status_code, 201)
        alimento = self.alertas("ALIMENTO")[0]
        self.assertEqual(alimento["estado"], "ATENDIDA", "llegó alimento para más de 3 días")
        self.assertIn("1,000 kg de Inicio", alimento["observacion"])

        self.assertTrue(any(a["estado"] != "ATENDIDA" for a in self.alertas()), "queda abierta la de mortalidad")
        r = self.client.post(f"/api/lotes/{self.lote}/cerrar", headers=self.h["prod"], json={
            "fecha_cierre": date.today().isoformat(), "aves_vendidas": 2900, "peso_total_kg": 5800, "precio_venta_kg": 6, "costo_pollitos": 6900,
            "costo_alimento": 15000, "costo_sanidad": 500, "otros_costos": 100})
        self.assertEqual(r.status_code, 200, r.text)
        abiertas = [a for a in self.alertas() if a["estado"] != "ATENDIDA"]
        self.assertEqual(abiertas, [], "un lote cerrado no deja alertas abiertas")
        self.assertTrue(all(a["observacion"] == "Se cerró con el lote." for a in self.alertas("SALUD")))


if __name__ == "__main__":
    unittest.main()
