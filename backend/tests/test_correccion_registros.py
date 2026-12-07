"""Corrección de registros diarios: 24 h para corregir sin trámite, después solo el productor con motivo, y cada cambio
queda en el historial (qué campo, antes y después, quién y cuándo)."""
import unittest
from datetime import date, datetime, timedelta

from app.logic import peso_esperado, plazo_correccion
from app.models import Alerta, CorreccionRegistro, Lote, RegistroDiario, Usuario
from app.security import hash_password
from tests import test_datos_ia
from tests.test_datos_ia import CLAVE


class CorreccionRegistrosTest(unittest.TestCase):
    # Lote Cobb 500 de 3000 aves en el día 20 (productor y veterinario) + un operario.
    tearDown = test_datos_ia.DatosIaTest.tearDown

    def setUp(self):
        test_datos_ia.DatosIaTest.setUp(self)
        db = self.Session()
        productor = db.query(Usuario).filter_by(rol="PRODUCTOR").one()
        db.add(Usuario(nombre="Operario Uno", email="op@c.pe", password_hash=hash_password(CLAVE), rol="OPERARIO", activo=1,
                       debe_cambiar_clave=0, organizacion_id=productor.organizacion_id))
        db.commit()
        db.close()
        self.h["op"] = {"Authorization": "Bearer " + self.client.post("/api/auth/login", json={"email": "op@c.pe", "password": CLAVE}).json()["token"]}

    def registrar(self, quien="op", dias_atras=0, **datos):
        cuerpo = {"fecha": (date.today() - timedelta(days=dias_atras)).isoformat(), "mortalidad": 3, "alimento_kg": 100, "agua_l": 200,
                  "peso_muestra_g": peso_esperado(20 - dias_atras, "Cobb 500"), **datos}
        r = self.client.post(f"/api/lotes/{self.lote}/registros", headers=self.h[quien], json=cuerpo)
        self.assertEqual(r.status_code, 200, r.text)
        return next(x for x in self.panel()["registros"] if x["fecha"] == cuerpo["fecha"])

    def panel(self):
        return self.client.get(f"/api/lotes/{self.lote}/panel", headers=self.h["prod"]).json()

    def corregir(self, registro_id, quien="op", **cambios):
        return self.client.put(f"/api/registros/{registro_id}", headers=self.h[quien], json=cambios)

    def envejecer(self, registro_id, horas=25):
        db = self.Session()
        db.get(RegistroDiario, registro_id).creado_en = datetime.now() - timedelta(hours=horas)
        db.commit()
        db.close()

    def test_dentro_de_24_horas_el_operario_corrige_y_queda_en_el_historial(self):
        r = self.registrar(mortalidad=8)
        self.assertEqual(r["correcciones"], 0)
        respuesta = self.corregir(r["id"], mortalidad=2, agua_l=210)
        self.assertEqual(respuesta.status_code, 200, respuesta.text)

        panel = self.panel()
        self.assertEqual(panel["muertes"], 2, "los indicadores usan el valor corregido")
        self.assertEqual(panel["registros"][0]["correcciones"], 1)
        historial = self.client.get(f"/api/registros/{r['id']}/correcciones", headers=self.h["vet"]).json()["correcciones"]
        self.assertEqual(len(historial), 1)
        c = historial[0]
        self.assertEqual(c["usuario"], "Operario Uno")
        self.assertEqual(c["rol"], "OPERARIO")
        self.assertFalse(c["fuera_de_plazo"])
        self.assertEqual({x["campo"]: (x["antes"], x["despues"]) for x in c["cambios"]}, {"mortalidad": (8, 2), "agua_l": (200, 210)})

    def test_pasadas_24_horas_solo_el_productor_y_con_motivo(self):
        r = self.registrar()
        self.envejecer(r["id"])
        self.assertEqual(self.corregir(r["id"], mortalidad=1).status_code, 403, "el operario ya no corrige")
        sin_motivo = self.corregir(r["id"], "prod", mortalidad=1)
        self.assertEqual(sin_motivo.status_code, 400)
        self.assertIn("motivo", sin_motivo.json()["detail"])
        ok = self.corregir(r["id"], "prod", mortalidad=1, motivo="Se contaron dos veces las bajas del rincón")
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertTrue(ok.json()["correccion"]["fuera_de_plazo"])
        self.assertEqual(ok.json()["correccion"]["motivo"], "Se contaron dos veces las bajas del rincón")

    def test_el_veterinario_no_corrige_pero_ve_el_historial(self):
        r = self.registrar()
        self.assertEqual(self.corregir(r["id"], "vet", mortalidad=1).status_code, 403)
        self.assertEqual(self.client.get(f"/api/registros/{r['id']}/correcciones", headers=self.h["vet"]).status_code, 200)

    def test_se_aplican_las_mismas_reglas_que_al_registrar(self):
        r = self.registrar()
        casos = (
            ({"mortalidad": 5000}, "superan las aves vivas"),
            ({"descartadas": 9}, "sacrificadas"),
            ({"alimento_kg": 5000}, "350 g"),
            ({"agua_l": 9000}, "800 mL"),
            ({"peso_muestra_g": 4000}, "no es posible"),
            ({"mortalidad": 3}, "No hay cambios"),
        )
        for cambios, texto in casos:
            respuesta = self.corregir(r["id"], **cambios)
            self.assertEqual(respuesta.status_code, 400, cambios)
            self.assertIn(texto, respuesta.json()["detail"], cambios)
        db = self.Session()
        self.assertEqual(db.query(CorreccionRegistro).count(), 0, "lo rechazado no deja historial")
        db.close()

    def test_corregir_al_alza_crea_la_alerta_que_corresponde(self):
        r = self.registrar(mortalidad=1)
        respuesta = self.corregir(r["id"], mortalidad=40)
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        self.assertTrue(any("Mortalidad" in a["mensaje"] for a in respuesta.json()["alertas"]))
        # Volver a corregir no repite la alerta.
        self.assertEqual(self.corregir(r["id"], mortalidad=41).json()["alertas"], [])
        db = self.Session()
        self.assertEqual(db.query(Alerta).filter(Alerta.tipo == "SALUD").count(), 1)
        db.close()

    def test_alimento_en_sacos_se_pasa_a_kilos_y_el_peso_de_una_muestra_no_se_toca(self):
        r = self.registrar(alimento_kg=0, alimento_sacos=2)
        self.assertEqual(r["alimento_kg"], 100)
        respuesta = self.corregir(r["id"], alimento_sacos=3)
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        self.assertEqual(self.panel()["registros"][0]["alimento_kg"], 150)

        pesos = [round(peso_esperado(19, "Cobb 500")) + d for d in (-40, -20, 0, 20, 40)]
        con_muestra = self.registrar(dias_atras=1, pesos_muestra=pesos, peso_muestra_g=None)
        self.assertTrue(con_muestra["con_muestra"])
        respuesta = self.corregir(con_muestra["id"], peso_muestra_g=900)
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("muestra", respuesta.json()["detail"])

    def test_lote_cerrado_no_se_corrige(self):
        r = self.registrar()
        db = self.Session()
        db.get(Lote, self.lote).estado = "CERRADO"
        db.commit()
        db.close()
        respuesta = self.corregir(r["id"], "prod", mortalidad=1, motivo="Corrección tardía")
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("cerrado", respuesta.json()["detail"])

    def test_registros_anteriores_sin_hora_cuentan_desde_el_fin_de_su_dia(self):
        r = self.registrar()
        db = self.Session()
        registro = db.get(RegistroDiario, r["id"])
        registro.creado_en = None
        self.assertEqual(plazo_correccion(registro), datetime.combine(registro.fecha, datetime.min.time()).replace(hour=23, minute=59) + timedelta(hours=24))
        db.close()

    def test_otro_cliente_no_ve_el_registro(self):
        r = self.registrar()
        self.assertEqual(self.client.put("/api/registros/999999", headers=self.h["prod"], json={"mortalidad": 1}).status_code, 404)
        self.assertEqual(self.client.get(f"/api/registros/{r['id']}/correcciones").status_code, 401)


if __name__ == "__main__":
    unittest.main()
