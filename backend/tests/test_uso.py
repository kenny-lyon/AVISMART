"""Uso del sistema por cliente (plataforma): estados, cobertura del registro, ingresos y que no haya datos productivos."""
import json
import unittest
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.main import app
from app.models import Galpon, Granja, Lote, Organizacion, RegistroDiario, Usuario
from app.security import hash_password
from tests.motor import motor_prueba

CLAVE = "Clave#Prueba1"
HOY = date.today()


class UsoTest(unittest.TestCase):
    def setUp(self):
        self.engine = motor_prueba()
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)

        def db_prueba():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = db_prueba
        db = self.Session()
        db.add(Usuario(nombre="Equipo", email="equipo@a.pe", password_hash=hash_password(CLAVE), rol="PLATAFORMA", activo=1, debe_cambiar_clave=0))
        self.org = {}
        # nombre → (estado del cliente, días desde el ingreso del lote o None, días con registro contados desde el día 1)
        casos = {
            "Al día": ("ACTIVA", 10, range(1, 10)),        # registra todos los días hasta ayer
            "Irregular": ("ACTIVA", 10, range(5, 10, 2)),  # registra días sueltos, el último ayer
            "Sin uso": ("ACTIVA", 10, range(1, 4)),        # dejó de registrar hace una semana
            "Sin lote": ("ACTIVA", None, []),
            "Suspendido": ("SUSPENDIDA", 10, range(1, 10)),
        }
        for nombre, (estado, ingreso, dias) in casos.items():
            org = Organizacion(nombre=nombre, estado=estado, creada_en=datetime.now())
            db.add(org)
            db.flush()
            usuario = Usuario(nombre=f"Productor {nombre}", email=f"{nombre.lower().replace(' ', '')}@c.pe", password_hash=hash_password(CLAVE),
                              rol="PRODUCTOR", activo=1, debe_cambiar_clave=0, organizacion_id=org.id)
            granja = Granja(nombre="Granja", ubicacion="Puno", organizacion_id=org.id)
            db.add_all([usuario, granja])
            db.flush()
            self.org[nombre] = org.id
            if ingreso is None:
                continue
            galpon = Galpon(granja_id=granja.id, nombre="Galpón 01", capacidad=5000)
            db.add(galpon)
            db.flush()
            lote = Lote(galpon_id=galpon.id, linea="Cobb 500", fecha_ingreso=HOY - timedelta(days=ingreso), poblacion_inicial=3000, estado="ACTIVO")
            db.add(lote)
            db.flush()
            for d in dias:
                db.add(RegistroDiario(lote_id=lote.id, usuario_id=usuario.id, fecha=lote.fecha_ingreso + timedelta(days=d),
                                      mortalidad=3, alimento_kg=100, agua_l=200, peso_muestra_g=0))
        db.commit()
        db.close()
        self.client = TestClient(app)
        self.h = self.cabecera("equipo@a.pe")

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def cabecera(self, correo):
        return {"Authorization": "Bearer " + self.client.post("/api/auth/login", json={"email": correo, "password": CLAVE}).json()["token"]}

    def uso(self, dias=30):
        r = self.client.get(f"/api/plataforma/uso?dias={dias}", headers=self.h)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_estado_de_cada_cliente_y_orden(self):
        datos = self.uso()
        por_nombre = {c["nombre"]: c for c in datos["clientes"]}
        self.assertEqual({n: c["estado"] for n, c in por_nombre.items()},
                         {"Al día": "AL_DIA", "Irregular": "IRREGULAR", "Sin uso": "SIN_USO", "Sin lote": "SIN_LOTE", "Suspendido": "SUSPENDIDA"})
        self.assertEqual([c["nombre"] for c in datos["clientes"]][:2], ["Sin uso", "Irregular"], "primero los que necesitan atención")
        self.assertEqual(por_nombre["Al día"]["cobertura_pct"], 100)
        self.assertEqual((por_nombre["Irregular"]["dias_con_registro"], por_nombre["Irregular"]["dias_esperados"]), (3, 9), "días 1 a 9 (hoy no cuenta)")
        self.assertEqual(por_nombre["Sin uso"]["dias_sin_registrar"], 6, "último registro el día 3; ayer fue el día 9")
        self.assertIsNone(por_nombre["Sin lote"]["cobertura_pct"])
        resumen = datos["resumen"]
        self.assertEqual((resumen["en_campana"], resumen["al_dia"], resumen["irregulares"], resumen["sin_uso"]), (3, 1, 1, 1))

    def test_serie_diaria_e_ingresos(self):
        self.cabecera("aldía@c.pe")  # un ingreso del productor de «Al día»
        datos = self.uso(dias=7)
        self.assertEqual(len(datos["serie"]), 7)
        self.assertEqual(datos["serie"][-1]["fecha"], HOY.isoformat())
        self.assertEqual(sum(d["registros"] for d in datos["serie"]), datos["resumen"]["registros"])
        al_dia = next(c for c in datos["clientes"] if c["nombre"] == "Al día")
        self.assertEqual((al_dia["ingresos_periodo"], al_dia["personas_periodo"]), (1, 1))
        self.assertIsNotNone(al_dia["ultimo_ingreso"])
        self.assertEqual(datos["serie"][-1]["ingresos"], 1)

    def test_sin_datos_productivos(self):
        texto = json.dumps(self.uso())
        for prohibido in ("mortalidad", "alimento", "agua", "peso", "aves"):
            self.assertNotIn(prohibido, texto, f"la plataforma no ve {prohibido}")

    def test_solo_la_plataforma_y_periodos_validos(self):
        self.assertEqual(self.client.get("/api/plataforma/uso", headers=self.cabecera("aldía@c.pe")).status_code, 403)
        self.assertEqual(self.client.get("/api/plataforma/uso?dias=15", headers=self.h).status_code, 400)


if __name__ == "__main__":
    unittest.main()
