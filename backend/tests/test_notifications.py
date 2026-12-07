import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import Alerta, FotoGalpon, Galpon, Granja, Lote, Organizacion
from app.notifications import _enviar, notificar_alertas
from tests.motor import motor_prueba


class NotificacionesTest(unittest.TestCase):
    def setUp(self):
        engine = motor_prueba()
        Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()
        self.org = Organizacion(nombre="Cliente", estado="ACTIVA", creada_en=datetime.now(), telegram_chat_id="555")
        self.db.add(self.org)
        self.db.flush()
        granja = Granja(nombre="Granja", ubicacion="Puno", organizacion_id=self.org.id)
        self.db.add(granja)
        self.db.flush()
        galpon = Galpon(granja_id=granja.id, nombre="Galpón 1", capacidad=100)
        self.db.add(galpon)
        self.db.flush()
        lote = Lote(
            galpon_id=galpon.id,
            linea="Ross",
            fecha_ingreso=datetime.now().date(),
            poblacion_inicial=100,
            peso_objetivo_g=2800,
            estado="ACTIVO",
        )
        self.db.add(lote)
        self.db.flush()
        self.alerta = Alerta(
            lote_id=lote.id,
            tipo="SALUD",
            mensaje="Mensaje de prueba",
            estado="NUEVA",
            requiere_veterinario=1,
            observacion="",
            creada_en=datetime.now(),
        )
        self.db.add(self.alerta)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    @patch.dict(os.environ, {}, clear=True)
    def test_sin_configuracion_no_intenta_enviar(self):
        notificar_alertas(self.db, [self.alerta])
        self.assertEqual(self.alerta.notificacion_estado, "NO_CONFIGURADA")

    @patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "token", "TELEGRAM_CHAT_ID": "123"}, clear=True)
    @patch("app.notifications._enviar", return_value=(True, ""))
    def test_registra_envio_exitoso(self, enviar):
        notificar_alertas(self.db, [self.alerta])
        enviar.assert_called_once()
        self.assertEqual(enviar.call_args.args[1], "555", "va al chat del cliente, no al de la plataforma")
        self.assertEqual(self.alerta.notificacion_estado, "ENVIADA")
        self.assertIsNotNone(self.alerta.notificada_en)

    @patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "token", "TELEGRAM_CHAT_ID": "123"}, clear=True)
    @patch("app.notifications._enviar", return_value=(False, "sin conexión"))
    def test_registra_fallo_sin_perder_alerta(self, enviar):
        notificar_alertas(self.db, [self.alerta])
        enviar.assert_called_once()
        self.assertEqual(self.alerta.notificacion_estado, "FALLIDA")
        self.assertEqual(self.alerta.notificacion_error, "sin conexión")
        self.assertIsNotNone(self.db.get(Alerta, self.alerta.id))


    @patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "token", "TELEGRAM_CHAT_ID": "123"}, clear=True)
    @patch("app.notifications._enviar", return_value=(True, ""))
    def test_cliente_sin_chat_no_recibe_ni_filtra_al_canal_de_plataforma(self, enviar):
        self.org.telegram_chat_id = None
        self.db.commit()
        notificar_alertas(self.db, [self.alerta])
        enviar.assert_not_called()
        self.assertEqual(self.alerta.notificacion_estado, "NO_CONFIGURADA")
        self.assertIn("no vinculó", self.alerta.notificacion_error)

    def _foto(self, carpeta: str, minutos_atras: int) -> None:
        ruta = "camara/foto.jpg"
        (Path(carpeta) / "camara").mkdir(parents=True, exist_ok=True)
        (Path(carpeta) / ruta).write_bytes(b"\xff\xd8\xff foto")
        self.db.add(FotoGalpon(galpon_id=self.alerta.lote.galpon_id, lote_id=self.alerta.lote_id,
                               fecha_hora=datetime.now() - timedelta(minutes=minutos_atras), ruta=ruta, tipo="image/jpeg"))
        self.db.commit()

    @patch("app.notifications._enviar", return_value=(True, ""))
    def test_alerta_de_ambiente_lleva_la_foto_del_momento(self, enviar):
        self.alerta.tipo = "AMBIENTE"
        with tempfile.TemporaryDirectory() as carpeta, patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "token", "AVISMART_ADJUNTOS": carpeta}):
            self._foto(carpeta, minutos_atras=2)
            notificar_alertas(self.db, [self.alerta])
        self.assertEqual(enviar.call_args.args[2], (b"\xff\xd8\xff foto", "image/jpeg"))
        self.assertIn("Foto del galpón", enviar.call_args.args[0])

    @patch("app.notifications._enviar", return_value=(True, ""))
    def test_foto_vieja_o_alerta_de_otro_tipo_va_sin_foto(self, enviar):
        with tempfile.TemporaryDirectory() as carpeta, patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "token", "AVISMART_ADJUNTOS": carpeta}):
            self._foto(carpeta, minutos_atras=2)
            notificar_alertas(self.db, [self.alerta])  # SALUD: la foto no tiene relación con la mortalidad del día
            self.assertIsNone(enviar.call_args.args[2])
            self.alerta.tipo, self.alerta.notificacion_estado = "AMBIENTE", "PENDIENTE"
            self.db.query(FotoGalpon).update({FotoGalpon.fecha_hora: datetime.now() - timedelta(hours=1)})
            notificar_alertas(self.db, [self.alerta])
            self.assertIsNone(enviar.call_args.args[2])

    @patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "token"})
    def test_si_la_foto_falla_se_envia_solo_el_texto(self):
        llamadas = []

        def telegram(metodo, datos=None, archivo=None):
            llamadas.append(metodo)
            return (False, "foto rechazada") if metodo == "sendPhoto" else (True, {})

        with patch("app.notifications._llamar", side_effect=telegram):
            self.assertEqual(_enviar("Temperatura alta", "555", (b"foto", "image/jpeg")), (True, ""))
        self.assertEqual(llamadas, ["sendPhoto", "sendMessage"])


if __name__ == "__main__":
    unittest.main()
