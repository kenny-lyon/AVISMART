"""Bot de Telegram sin IA: vinculación de cada persona, registro guiado, mensaje corto y consultas por rol."""
import os
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

from app import bot_telegram, notifications
from app.logic import peso_esperado
from app.models import Organizacion, RegistroDiario, Usuario
from tests import test_datos_ia

PRIVADO, OTRO = 777, 888


class BotTelegramTest(unittest.TestCase):
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    # ------------------------------------------------------------ ayudas
    def enviar(self, actualizacion) -> list[dict]:
        """Pasa una actualización al bot y devuelve los mensajes que respondió."""
        enviados = []

        def telegram(metodo, datos=None, archivo=None, espera=None):
            if metodo == "sendMessage":
                enviados.append(datos)
            return True, {}

        with patch("app.notifications._llamar", side_effect=telegram):
            db = self.Session()
            try:
                bot_telegram.procesar(db, actualizacion)
            finally:
                db.close()
        return enviados

    def escribir(self, texto, chat=PRIVADO, tipo="private") -> list[dict]:
        return self.enviar({"update_id": 1, "message": {"text": texto, "chat": {"id": chat, "type": tipo, "first_name": "Ana", "title": "Grupo"}}})

    def pulsar(self, dato, chat=PRIVADO) -> list[dict]:
        return self.enviar({"update_id": 2, "callback_query": {"id": "c1", "data": dato, "message": {"message_id": 5, "chat": {"id": chat, "type": "private"}}}})

    def vincular(self, correo):
        db = self.Session()
        usuario = db.query(Usuario).filter(Usuario.email == correo).one()
        usuario.telegram_chat_id = str(PRIVADO)
        db.commit()
        db.close()

    @staticmethod
    def texto(enviados) -> str:
        return "\n---\n".join(m["text"] for m in enviados)

    def registros(self):
        db = self.Session()
        try:
            return db.query(RegistroDiario).order_by(RegistroDiario.fecha).all()
        finally:
            db.close()

    # ------------------------------------------------------------ vinculación
    @patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "token-prueba"})
    def test_cada_persona_vincula_su_chat_privado(self):
        notifications._usuario_bot_cache.cache_clear()
        with patch("app.notifications._llamar", side_effect=lambda m, d=None, *a, **k: (True, {"username": "AviSmartBot"})):
            codigo = self.client.post("/api/mi-telegram/vincular", headers=self.h["vet"]).json()
        notifications._usuario_bot_cache.cache_clear()
        self.assertTrue(codigo["codigo"].startswith("AVU"))
        self.assertEqual(codigo["enlace"], f"https://t.me/AviSmartBot?start={codigo['codigo']}")

        self.assertIn("vincula tu cuenta", self.texto(self.escribir("/resumen")), "un chat desconocido no ve datos")
        self.assertIn("chat privado", self.texto(self.escribir(f"/start {codigo['codigo']}", chat=-100, tipo="group")))
        enviados = self.escribir(f"/start {codigo['codigo']}")
        self.assertIn("quedó vinculado", self.texto(enviados))
        self.assertNotIn("/registro", self.texto(enviados), "el veterinario no ve el registro en su ayuda")
        with patch("app.notifications._llamar", return_value=(False, "")):
            estado = self.client.get("/api/mi-telegram", headers=self.h["vet"]).json()
        self.assertTrue(estado["vinculado"])
        self.assertFalse(estado["puede_registrar"])
        self.assertIn("venció", self.texto(self.escribir(f"/start {codigo['codigo']}")), "el código sirve una sola vez")

        # Otra cuenta que vincula el mismo chat se lo queda: un chat es de una sola persona.
        db = self.Session()
        prod = db.query(Usuario).filter(Usuario.email == "prod@c.pe").one()
        prod.telegram_codigo, prod.telegram_codigo_expira = "AVU0000ABCD", datetime.now() + timedelta(minutes=5)
        db.commit()
        db.close()
        self.escribir("/start AVU0000ABCD")
        db = self.Session()
        self.assertEqual(db.query(Usuario).filter(Usuario.telegram_chat_id == str(PRIVADO)).one().email, "prod@c.pe")
        db.close()

        self.assertIn("desvinculado", self.texto(self.escribir("/desvincular")))
        self.assertIn("vincula tu cuenta", self.texto(self.escribir("/resumen")))

    def test_el_codigo_del_cliente_vincula_el_grupo_de_alertas(self):
        db = self.Session()
        org = db.query(Organizacion).one()
        org.telegram_codigo, org.telegram_codigo_expira = "AVI12AB34CD", datetime.now() + timedelta(minutes=5)
        db.commit()
        db.close()
        self.escribir("/start@AviSmartBot AVI12AB34CD", chat=-100555, tipo="group")
        db = self.Session()
        org = db.query(Organizacion).one()
        self.assertEqual((org.telegram_chat_id, org.telegram_codigo), ("-100555", None))
        db.close()
        r = self.client.post("/api/organizacion/telegram/verificar", headers=self.h["prod"])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["chat_nombre"], "Grupo")

    # ------------------------------------------------------------ registro
    def test_mensaje_corto_arma_la_ficha_y_guarda_con_las_mismas_validaciones(self):
        self.assertEqual(self.registrar(dias_atras=1).status_code, 200)
        self.vincular("prod@c.pe")
        pregunta = self.escribir("Hoy murieron 3, comieron 4 sacos y medio, agua 380 litros")[-1]
        self.assertIn("El pesaje es diario", pregunta["text"], "sin peso, el bot lo pide aunque ayer se pesó")
        self.assertNotIn("reply_markup", pregunta, "sin botón «No se pesó»")
        peso = round(peso_esperado(20, "Cobb 500"))
        ficha = self.escribir(str(peso))[-1]
        self.assertIn("4.5 sacos (225 kg)", ficha["text"])
        self.assertIn("Aves muertas: 3", ficha["text"])
        self.assertEqual([b["callback_data"] for fila in ficha["reply_markup"]["inline_keyboard"] for b in fila], ["r:g", "r:c", "r:x"])

        self.assertIn("Registro guardado", self.texto(self.pulsar("r:g")))
        hoy = self.registros()[-1]
        self.assertEqual((hoy.fecha, hoy.mortalidad, hoy.alimento_sacos, hoy.alimento_kg, hoy.agua_l, hoy.peso_muestra_g), (date.today(), 3, 4.5, 225, 380, peso))
        self.assertIsNotNone(hoy.bodega_id, "descuenta de la bodega como la web")
        self.assertIn("ya no está activa", self.texto(self.pulsar("r:g")), "el botón no guarda dos veces")
        self.assertIn("ya está guardado", self.texto(self.escribir("muertas 1 sacos 2 agua 100")))

    def test_registro_guiado_exige_el_peso_atrasado_y_permite_corregir(self):
        self.vincular("prod@c.pe")
        self.assertIn("¿Cuántas aves murieron hoy?", self.texto(self.escribir("/registro")))
        self.assertIn("¿Cuántos sacos", self.texto(self.escribir("ninguna")))
        self.assertIn("litros de agua", self.texto(self.escribir("200 kg")))
        pregunta = self.escribir("300")[-1]
        self.assertIn("El pesaje es diario", pregunta["text"])
        self.assertNotIn("reply_markup", pregunta, "sin botón «No se pesó» cuando el peso es obligatorio")
        self.assertIn("Necesito un número", self.texto(self.escribir("no se pesó")))
        peso = round(peso_esperado(20, "Cobb 500"))
        self.assertIn("¿Lo guardo?", self.texto(self.escribir(str(peso))))

        self.pulsar("r:c")
        self.assertIn("¿Cuántas aves murieron", self.texto(self.pulsar("r:f:mortalidad")))
        self.assertIn("Aves muertas: 5", self.texto(self.escribir("5")))
        self.pulsar("r:g")
        r = self.registros()[-1]
        self.assertEqual((r.mortalidad, r.alimento_kg, r.alimento_sacos, r.agua_l, r.peso_muestra_g), (5, 200, None, 300, peso))

    def test_un_error_del_registro_vuelve_al_chat_sin_guardar(self):
        self.vincular("prod@c.pe")
        peso = round(peso_esperado(20, "Cobb 500"))
        self.escribir(f"m4000 s2 a100 p{peso}")
        enviados = self.pulsar("r:g")
        self.assertIn("No se guardó: Las aves muertas (4000) superan las aves vivas", self.texto(enviados))
        self.assertEqual(self.registros(), [])
        self.assertIn("Listo, no guardé nada", self.texto(self.pulsar("r:x")))

    def test_dato_imposible_se_vuelve_a_preguntar(self):
        self.vincular("prod@c.pe")
        self.escribir("/registro")
        self.assertIn("número entero", self.texto(self.escribir("2.5")))
        self.assertIn("¿Cuántos sacos", self.texto(self.escribir("2")))
        self.assertIn("no es posible", self.texto(self.escribir("5000")))
        self.assertIn("No había nada", self.texto(self.escribir("/cancelar")) + self.texto(self.escribir("/cancelar")))

    # ------------------------------------------------------------ consultas por rol
    def test_veterinario_consulta_pero_no_registra_ni_ve_costos(self):
        self.assertEqual(self.registrar(dias_atras=1).status_code, 200)
        self.vincular("vet@c.pe")
        self.assertIn("lo anotan el productor y el operario", self.texto(self.escribir("/registro")))
        self.assertIn("lo anotan el productor y el operario", self.texto(self.escribir("muertas 3 sacos 2")))
        self.assertIn("solo el productor", self.texto(self.escribir("/costos")))
        resumen = self.texto(self.escribir("/resumen"))
        self.assertIn("Galpón 01", resumen)
        self.assertIn("2,997 aves vivas", resumen)
        self.assertIn("Esperada al día 19:", resumen)
        self.assertIn("meta del veterinario, 5 % a la saca", resumen)
        self.assertIn("Registro de hoy: falta", resumen)
        self.assertIn("manual Cobb 500", self.texto(self.escribir("/peso")))
        self.assertIn("Almacén de sacos", self.texto(self.escribir("/alimento")))

    def test_productor_ve_costos_y_alertas(self):
        self.assertEqual(self.registrar(dias_atras=1, mortalidad=200).status_code, 200)
        self.vincular("prod@c.pe")
        costos = self.texto(self.escribir("/costos"))
        self.assertIn("Costo acumulado: S/ 6,900.00", costos, "3000 pollitos a S/ 2.30")
        self.assertIn("Costo por kilo vivo hoy", costos)
        self.assertIn("Salud", self.texto(self.escribir("/alertas")), "200 bajas en un día disparan la alerta de salud")
        self.assertIn("/costos", self.texto(self.escribir("hola")), "un saludo muestra la ayuda del productor")


class LeerMensajeTest(unittest.TestCase):
    def test_entiende_formas_comunes_de_escribir(self):
        casos = {
            "muertas 3 sacos 4.5 agua 380 peso 1450": {"mortalidad": 3, "sacos": 4.5, "agua": 380, "peso": 1450},
            "3 muertos, 4 sacos y medio, 380 litros": {"mortalidad": 3, "sacos": 4.5, "agua": 380},
            "m3 s4,5 a380 p1450": {"mortalidad": 3, "sacos": 4.5, "agua": 380, "peso": 1450},
            "murió una, 220 kg de alimento": {"mortalidad": 1, "kg": 220},
            # «lote 5» elige el galpón: el 5 no se toma como bajas (era el ejemplo que fallaba).
            "registro lote 5 mortalidad 12 consumo 145kg": {"galpon": 5, "mortalidad": 12, "kg": 145},
            "5 muertas lote 2": {"mortalidad": 5, "galpon": 2},
            "sin muertas hoy, temp 28, sacos 5": {"mortalidad": 0, "sacos": 5},
            "dia 23 galpon 2 bajas 4": {"galpon": 2, "mortalidad": 4},
            "ayer 2 muertas": {"fecha": "ayer", "mortalidad": 2},
            "3 pollitos muertos": {"mortalidad": 3},
            "hola, cómo estás": {},
        }
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(bot_telegram.leer_mensaje(texto), esperado)


if __name__ == "__main__":
    unittest.main()
