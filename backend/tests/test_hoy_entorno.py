"""Pantalla «Hoy»: clima de la granja con su pronóstico y noticias del sector (servicios externos simulados)."""
import io
import json
import unittest
from datetime import date, datetime
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from tests.evidencia_prueba import guia
from app import clima_local, noticias
from app.db import Base, get_db
from app.main import app
from app.models import Galpon, Granja, Organizacion, Usuario
from app.security import hash_password
from tests.motor import motor_prueba

CLAVE = "Clave#Prueba1"
PRONOSTICO = {"temperatura": 15.0, "humedad": 27.0, "viento_kmh": 3.4, "codigo": 0, "de_dia": True, "hora": "2026-12-13T09:00",
              "dias": [{"fecha": "2026-12-13", "codigo": 51, "maxima": 19.8, "minima": 3.2, "lluvia_pct": 98},
                       {"fecha": "2026-12-14", "codigo": 80, "maxima": 21.4, "minima": 4.1, "lluvia_pct": 71}]}
RSS = """<?xml version="1.0" encoding="UTF-8"?><rss><channel>
<item><title>Senasa declara cuarentena por influenza aviar - tvperu.gob.pe</title><link>https://n/1</link>
  <pubDate>Wed, 18 Nov 2026 10:00:00 GMT</pubDate><source url="https://tvperu.gob.pe">tvperu.gob.pe</source></item>
<item><title>Oferta en la avícola del mercado - Facebook</title><link>https://n/2</link>
  <pubDate>Fri, 11 Dec 2026 10:00:00 GMT</pubDate><source url="https://facebook.com">Facebook</source></item>
<item><title>Rabobank prevé para la avicultura un 2027 de menor crecimiento - Agraria.pe</title><link>https://n/3</link>
  <pubDate>Fri, 11 Dec 2026 12:00:00 GMT</pubDate><source url="https://agraria.pe">Agraria.pe</source></item>
<item><title>Rabobank prevé para la avicultura un 2027 de menor crecimiento - Otro medio</title><link>https://n/4</link>
  <pubDate>Fri, 11 Dec 2026 13:00:00 GMT</pubDate><source url="https://otro.pe">Otro medio</source></item>
<item><title>Bolsa de valores cierra en alza - Diario</title><link>https://n/5</link>
  <pubDate>Fri, 11 Dec 2026 14:00:00 GMT</pubDate><source url="https://d.pe">Diario</source></item>
<item><title>España: gallinas en jaula serán prohibidas - Medio español</title><link>https://n/6</link>
  <pubDate>Sat, 12 Dec 2026 14:00:00 GMT</pubDate><source url="https://e.es">Medio español</source></item>
</channel></rss>""".encode()


class HoyEntornoTest(unittest.TestCase):
    def setUp(self):
        self.engine = motor_prueba()
        self.Session = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        Base.metadata.create_all(self.engine)

        def db_prueba():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = db_prueba
        db = self.Session()
        org = Organizacion(nombre="Cliente", estado="ACTIVA", creada_en=datetime.now())
        otra = Organizacion(nombre="Otro cliente", estado="ACTIVA", creada_en=datetime.now())
        db.add_all([org, otra])
        db.flush()
        db.add(Usuario(nombre="Productor", email="prod@c.pe", password_hash=hash_password(CLAVE), rol="PRODUCTOR", activo=1, debe_cambiar_clave=0, organizacion_id=org.id))
        db.add(Usuario(nombre="Ajeno", email="ajeno@c.pe", password_hash=hash_password(CLAVE), rol="PRODUCTOR", activo=1, debe_cambiar_clave=0, organizacion_id=otra.id))
        granja = Granja(nombre="Granja Santa Rosa", ubicacion="Juliaca", organizacion_id=org.id)
        db.add(granja)
        db.flush()
        galpon = Galpon(granja_id=granja.id, nombre="Galpón 01", capacidad=5000)
        db.add(galpon)
        db.commit()
        self.granja_id, galpon_id = granja.id, galpon.id
        db.close()
        self.client = TestClient(app)
        entrar = lambda email: {"Authorization": "Bearer " + self.client.post("/api/auth/login", json={"email": email, "password": CLAVE}).json()["token"]}  # noqa: E731
        self.h, self.ajeno = entrar("prod@c.pe"), entrar("ajeno@c.pe")
        self.lote = self.client.post("/api/lotes", headers=self.h, json={
            "galpon_id": galpon_id, "linea": "Cobb 500", "fecha_ingreso": date.today().isoformat(), "proveedor": "San Fernando",
            "cantidad_recibida": 3000, "descarte_llegada": 0, "peso_llegada_g": 42, "precio_pollito": 2.3, "adjuntos": [guia(self.client, self.h)]}).json()["id"]

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        noticias._cache = None

    def test_clima_pide_la_ubicacion_de_la_granja(self):
        with patch("app.agenda.clima_local.pronostico") as pronostico:
            r = self.client.get(f"/api/hoy/clima?lote_id={self.lote}", headers=self.h).json()
        self.assertFalse(r["disponible"])
        self.assertIn("mapa", r["motivo"])
        pronostico.assert_not_called()

    def test_clima_y_pronostico_de_la_granja_del_lote(self):
        db = self.Session()
        g = db.get(Granja, self.granja_id)
        g.latitud, g.longitud, g.altitud_m = -15.51, -70.16, 3849
        db.commit()
        db.close()
        with patch("app.agenda.clima_local.pronostico", return_value=PRONOSTICO) as pronostico:
            r = self.client.get(f"/api/hoy/clima?lote_id={self.lote}", headers=self.h).json()
            sin_lote = self.client.get("/api/hoy/clima", headers=self.h).json()
        self.assertTrue(r["disponible"])
        self.assertEqual(r["granja"], "Granja Santa Rosa")
        self.assertEqual(len(r["dias"]), 2)
        self.assertEqual(r["dias"][1]["lluvia_pct"], 71)
        self.assertTrue(sin_lote["disponible"], "sin lote elegido usa la granja con ubicación")
        pronostico.assert_called_with(-15.51, -70.16, 3849)
        with patch("app.agenda.clima_local.pronostico", return_value=None):
            caido = self.client.get(f"/api/hoy/clima?lote_id={self.lote}", headers=self.h).json()
        self.assertFalse(caido["disponible"], "si el servicio no responde, «Hoy» sigue sin el clima")

    def test_pronostico_trae_la_curva_de_hoy(self):
        respuesta = {
            "current": {"temperature_2m": 17.0, "relative_humidity_2m": 38, "weather_code": 51, "is_day": 1, "wind_speed_10m": 3, "time": "2026-12-13T16:00"},
            "daily": {"time": ["2026-12-13", "2026-12-14"], "weather_code": [51, 80], "temperature_2m_max": [21, 21],
                      "temperature_2m_min": [3, 4], "precipitation_probability_max": [90, 84]},
            "hourly": {"time": ["2026-12-13T00:00", "2026-12-13T14:00", "2026-12-14T00:00"], "temperature_2m": [4.1, 20.6, 5.0]},
        }

        class Respuesta(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        clima_local._cache_pronostico.clear()
        with patch("app.clima_local.urlopen", return_value=Respuesta(json.dumps(respuesta).encode())) as pedido:
            r = clima_local.pronostico(-15.0, -70.0, 3849)
        clima_local._cache_pronostico.clear()
        self.assertIn("elevation=3849", pedido.call_args[0][0], "la temperatura se corrige a la altitud de la granja")
        self.assertEqual(r["horas"], [{"hora": 0, "temperatura": 4.1}, {"hora": 14, "temperatura": 20.6}], "solo las horas de hoy")
        self.assertEqual(len(r["dias"]), 2)

    def test_clima_de_un_lote_ajeno_no_se_ve(self):
        self.assertEqual(self.client.get(f"/api/hoy/clima?lote_id={self.lote}", headers=self.ajeno).status_code, 404)

    def test_noticias_sin_redes_sociales_ni_repetidas(self):
        notas = noticias.leer_rss(RSS)
        # Sin Facebook, sin la repetida (queda la primera), sin la que no trata de aves, y primero las del Perú.
        self.assertEqual([n["fuente"] for n in notas], ["Agraria.pe", "tvperu.gob.pe", "Medio español"])
        self.assertEqual(notas[0]["titulo"], "Rabobank prevé para la avicultura un 2027 de menor crecimiento", "sin « - Fuente» al final")
        self.assertEqual(notas[1]["fecha"], "2026-11-18")

    def test_noticias_sin_conexion_no_rompen_hoy(self):
        with patch("app.noticias.urlopen", side_effect=OSError("sin red")):
            r = self.client.get("/api/hoy/noticias", headers=self.h)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["noticias"], [])
        self.assertIn("news.google.com", r.json()["mas"])


if __name__ == "__main__":
    unittest.main()
