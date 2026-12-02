"""Migraciones (Alembic): base nueva, base anterior a Alembic y modelo sincronizado con las migraciones.

Corren con la base de cada prueba: SQLite en memoria o PostgreSQL (AVISMART_PRUEBAS_PG).
"""
import unittest
from datetime import datetime

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from app import models  # noqa: F401
from app.db import REVISION_INICIAL, Base, configuracion_alembic, preparar_base
from tests.motor import motor_prueba

ULTIMA = ScriptDirectory.from_config(configuracion_alembic()).get_current_head()


def version(motor) -> str:
    with motor.connect() as c:
        return c.execute(text("SELECT version_num FROM alembic_version")).scalar()


class MigracionesTest(unittest.TestCase):
    def setUp(self):
        self.motor = motor_prueba()

    def tearDown(self):
        self.motor.dispose()

    def test_base_vacia_queda_igual_al_modelo(self):
        preparar_base(self.motor)
        self.assertEqual(version(self.motor), ULTIMA)
        with self.motor.connect() as c:
            diferencias = compare_metadata(MigrationContext.configure(c, opts={"compare_type": True}), Base.metadata)
        self.assertEqual(diferencias, [], "app/models.py cambió sin migración: python -m app.nueva_migracion \"qué cambia\"")

    def test_volver_a_preparar_no_cambia_nada(self):
        preparar_base(self.motor)
        preparar_base(self.motor)
        self.assertEqual(version(self.motor), ULTIMA)

    def test_base_anterior_a_alembic_conserva_sus_datos(self):
        # Así quedaban las bases antes: tablas creadas con create_all, sin alembic_version.
        Base.metadata.create_all(self.motor)
        with self.motor.begin() as c:
            c.execute(text("INSERT INTO organizaciones (nombre, estado, creada_en) VALUES ('Avícola Andina', 'ACTIVA', :f)"), {"f": datetime.now()})
        self.assertNotIn("alembic_version", inspect(self.motor).get_table_names())
        preparar_base(self.motor)
        self.assertEqual(version(self.motor), ULTIMA)
        with self.motor.connect() as c:
            self.assertEqual(c.execute(text("SELECT nombre FROM organizaciones")).scalar(), "Avícola Andina")

    def test_la_primera_migracion_es_la_inicial(self):
        primera = list(ScriptDirectory.from_config(configuracion_alembic()).walk_revisions())[-1]
        self.assertEqual(primera.revision, REVISION_INICIAL)


if __name__ == "__main__":
    unittest.main()
