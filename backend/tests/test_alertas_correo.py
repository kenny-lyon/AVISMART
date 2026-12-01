"""Alertas por correo: preferencias por persona, un correo por persona con sus alertas y estado del envío."""
import os
import unittest
from datetime import datetime
from unittest.mock import patch

from tests import test_datos_ia
from app import alertas_correo
from app.models import Alerta, Usuario
from app.notifications import notificar_alertas

SMTP = {"SMTP_HOST": "smtp.prueba", "SMTP_USER": "avisos", "SMTP_PASSWORD": "x"}


class AlertasCorreoTest(unittest.TestCase):
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def alertas(self, db, *tipos):
        salida = [Alerta(lote_id=self.lote, tipo=t, mensaje=f"Mensaje {t}", estado="NUEVA", requiere_veterinario=0,
                         observacion="", creada_en=datetime.now()) for t in tipos]
        db.add_all(salida)
        db.commit()
        return salida

    def test_preferencias_por_rol_y_guardado(self):
        r = self.client.get("/api/mi-cuenta/alertas-correo", headers=self.h["vet"]).json()
        self.assertEqual((r["activo"], r["tipos"]), (True, ["SALUD", "RECORDATORIO", "VISITA"]))
        self.assertEqual(len(r["disponibles"]), 6)
        r = self.client.put("/api/mi-cuenta/alertas-correo", headers=self.h["vet"],
                            json={"activo": True, "tipos": ["SALUD", "INVENTADO", "SALUD"]}).json()
        self.assertEqual(r["tipos"], ["SALUD"], "descarta tipos desconocidos y repetidos")
        r = self.client.put("/api/mi-cuenta/alertas-correo", headers=self.h["prod"], json={"activo": True, "tipos": []}).json()
        self.assertFalse(r["activo"], "sin tipos no queda activo")

    @patch.dict(os.environ, SMTP)
    @patch.object(alertas_correo, "SINCRONO", True)
    @patch("app.correo._enviar", return_value=True)
    def test_un_correo_por_persona_con_sus_alertas(self, enviar):
        db = self.Session()
        salud, ambiente = self.alertas(db, "SALUD", "AMBIENTE")
        notificar_alertas(db, [salud, ambiente])
        destinos = {c.args[0]: c.args[1] for c in enviar.call_args_list}
        self.assertEqual(set(destinos), {"prod@c.pe", "vet@c.pe"})
        self.assertIn("2 alertas", destinos["prod@c.pe"], "el productor recibe las dos en un correo")
        self.assertIn("salud", destinos["vet@c.pe"], "el veterinario solo la sanitaria")
        db.refresh(salud), db.refresh(ambiente)
        self.assertEqual((salud.correo_estado, ambiente.correo_estado), ("ENVIADO", "ENVIADO"))

        enviar.reset_mock()
        notificar_alertas(db, [salud])
        enviar.assert_not_called()  # una alerta ya enviada no se repite
        db.close()

    @patch.dict(os.environ, SMTP)
    @patch.object(alertas_correo, "SINCRONO", True)
    @patch("app.correo._enviar", return_value=False)
    def test_estados_sin_destinatario_y_fallo(self, enviar):
        db = self.Session()
        for u in db.query(Usuario).all():
            u.alertas_correo = '{"activo": true, "tipos": ["SALUD"]}'
        db.commit()
        salud, alimento = self.alertas(db, "SALUD", "ALIMENTO")
        notificar_alertas(db, [salud, alimento])
        db.refresh(salud), db.refresh(alimento)
        self.assertEqual(alimento.correo_estado, "SIN_DESTINATARIO")
        self.assertEqual(salud.correo_estado, "FALLIDO")
        db.close()

    def test_sin_correo_configurado(self):
        db = self.Session()
        (salud,) = self.alertas(db, "SALUD")
        notificar_alertas(db, [salud])
        self.assertEqual(salud.correo_estado, "NO_CONFIGURADO")
        db.close()

    @patch.dict(os.environ, SMTP)
    @patch.object(alertas_correo, "SINCRONO", True)
    @patch("app.correo._enviar", return_value=True)
    def test_el_registro_del_dia_avisa_por_correo(self, enviar):
        r = self.registrar(mortalidad=400)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(enviar.called, "la alerta de mortalidad salió por correo")
        self.assertIn("mortalidad", enviar.call_args.args[2].lower())


if __name__ == "__main__":
    unittest.main()
