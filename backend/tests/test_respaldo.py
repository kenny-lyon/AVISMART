"""Copias de seguridad: contenido del .zip, una sola copia diaria, limpieza de las viejas, ruta de la plataforma y restauración."""
import os
import sqlite3
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from tests import evidencia_prueba  # noqa: F401  (carpeta de adjuntos temporal)
from tests.motor import PG, motor_prueba
from app import respaldo
from app.db import Base, get_db, preparar_base
from app.main import app
from app.models import Usuario
from app.security import hash_password

CLAVE = "Clave#Prueba1"


class RespaldoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="respaldos_"))
        self.adj = Path(tempfile.mkdtemp(prefix="adjuntos_"))
        self.env = patch.dict(os.environ, {"AVISMART_RESPALDOS": str(self.tmp / "respaldos"), "AVISMART_ADJUNTOS": str(self.adj),
                                           "AVISMART_RESPALDOS_DIAS": "3"})
        self.env.start()
        # Base en un archivo (como la real) con una cuenta de plataforma.
        self.engine = create_engine(f"sqlite:///{self.tmp / 'base.db'}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        db = self.Session()
        db.add(Usuario(nombre="Equipo", email="equipo@a.pe", password_hash=hash_password(CLAVE), rol="PLATAFORMA", activo=1))
        db.commit()
        db.close()
        (self.adj / "org_1" / "lote_1").mkdir(parents=True)
        (self.adj / "org_1" / "lote_1" / "guia.pdf").write_bytes(b"%PDF-1.4 guia")
        (self.adj / "org_1" / "camara" / "3").mkdir(parents=True)
        (self.adj / "org_1" / "camara" / "3" / "foto.jpg").write_bytes(b"\xff\xd8 foto")

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.env.stop()

    def test_la_copia_trae_la_base_y_las_evidencias_sin_las_fotos_de_camara(self):
        ruta = respaldo.crear_respaldo(self.engine, "manual")
        with zipfile.ZipFile(ruta) as z:
            nombres = z.namelist()
            self.assertIn("avismart.db", nombres)
            self.assertIn("adjuntos/org_1/lote_1/guia.pdf", nombres)
            self.assertFalse(any("camara" in n for n in nombres), "las fotos de la cámara quedan fuera por defecto")
            copia = self.tmp / "restaurada.db"
            copia.write_bytes(z.read("avismart.db"))
        with sqlite3.connect(copia) as c:
            self.assertEqual(c.execute("SELECT email FROM usuarios").fetchone()[0], "equipo@a.pe", "la base copiada se puede abrir")
        with patch.dict(os.environ, {"AVISMART_RESPALDO_FOTOS_CAMARA": "true"}):
            with zipfile.ZipFile(respaldo.crear_respaldo(self.engine, "manual")) as z:
                self.assertIn("adjuntos/org_1/camara/3/foto.jpg", z.namelist())

    def test_una_copia_por_dia_y_se_guardan_solo_las_ultimas(self):
        self.assertIsNotNone(respaldo.copia_del_dia(self.engine))
        self.assertIsNone(respaldo.copia_del_dia(self.engine), "la segunda vez en el día no copia")
        carpeta = respaldo.carpeta_diarios()
        for dia in range(1, 6):  # copias viejas de otros días
            (carpeta / f"avismart_2026010{dia}_020000_diario.zip").write_bytes(b"x")
        manual = respaldo.carpeta_respaldos() / "avismart_20260101_020000_manual.zip"
        manual.write_bytes(b"x")
        respaldo.limpiar_diarios()
        diarios = sorted(p.name for p in carpeta.glob("*_diario.zip"))
        self.assertEqual(len(diarios), 3, "AVISMART_RESPALDOS_DIAS=3")
        self.assertTrue(diarios[-1].startswith(f"avismart_{datetime.now():%Y%m%d}"), "la de hoy se conserva")
        self.assertTrue(manual.exists(), "las manuales no se borran")

    def test_restaurar_devuelve_la_base_y_las_evidencias(self):
        from app.restaurar_respaldo import restaurar
        ruta = respaldo.crear_respaldo(self.engine, "manual")
        destino, adjuntos = self.tmp / "nueva.db", self.tmp / "adjuntos_nuevos"
        self.assertEqual(restaurar(ruta, destino, adjuntos), 1, "la guía; la foto de cámara no venía en la copia")
        self.assertEqual((adjuntos / "org_1" / "lote_1" / "guia.pdf").read_bytes(), b"%PDF-1.4 guia")
        with sqlite3.connect(destino) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM usuarios").fetchone()[0], 1)

    def test_la_plataforma_ve_y_crea_copias(self):
        def db_prueba():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()
        app.dependency_overrides[get_db] = db_prueba
        c = TestClient(app)
        h = {"Authorization": "Bearer " + c.post("/api/auth/login", json={"email": "equipo@a.pe", "password": CLAVE}).json()["token"]}
        r = c.post("/api/plataforma/respaldos", headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["copias"][0]["tipo"], "manual")
        self.assertEqual(r.json()["dias_guardados"], 3)
        self.assertEqual(c.get("/api/plataforma/respaldos").status_code, 401)


@unittest.skipUnless(PG, "solo con AVISMART_PRUEBAS_PG (y pg_dump/psql en el PATH o en AVISMART_PG_BIN)")
class RespaldoPostgresTest(unittest.TestCase):
    """Con PostgreSQL la copia lleva un volcado de pg_dump y se restaura con psql."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="respaldos_pg_"))
        self.adj = Path(tempfile.mkdtemp(prefix="adjuntos_pg_"))
        self.env = patch.dict(os.environ, {"AVISMART_RESPALDOS": str(self.tmp / "respaldos"), "AVISMART_ADJUNTOS": str(self.adj)})
        self.env.start()
        self.engine = motor_prueba()
        preparar_base(self.engine)
        with self.engine.begin() as c:
            c.execute(text("INSERT INTO organizaciones (nombre, estado, creada_en) VALUES ('Avícola Andina', 'ACTIVA', now())"))
        (self.adj / "org_1").mkdir()
        (self.adj / "org_1" / "guia.pdf").write_bytes(b"%PDF guia")

    def tearDown(self):
        self.engine.dispose()
        self.env.stop()

    def contar(self) -> int:
        with self.engine.connect() as c:
            return c.execute(text("SELECT count(*) FROM organizaciones")).scalar()

    def test_copia_y_restauracion_completas(self):
        from app.restaurar_respaldo import restaurar
        ruta = respaldo.crear_respaldo(self.engine, "manual")
        with zipfile.ZipFile(ruta) as z:
            self.assertIn("avismart.sql", z.namelist())
            self.assertIn("Avícola Andina", z.read("avismart.sql").decode("utf-8"))
        # Después de la copia se agrega un cliente y se pierde una evidencia: restaurar vuelve al estado de la copia.
        with self.engine.begin() as c:
            c.execute(text("INSERT INTO organizaciones (nombre, estado, creada_en) VALUES ('Posterior', 'ACTIVA', now())"))
        (self.adj / "org_1" / "guia.pdf").unlink()
        self.assertEqual(self.contar(), 2)
        self.assertEqual(restaurar(ruta, self.engine, self.adj), 1)
        self.assertEqual(self.contar(), 1)
        self.assertTrue((self.adj / "org_1" / "guia.pdf").exists())
        with self.engine.connect() as c:
            self.assertIsNotNone(c.execute(text("SELECT version_num FROM alembic_version")).scalar(), "las migraciones vuelven con la copia")


if __name__ == "__main__":
    unittest.main()
