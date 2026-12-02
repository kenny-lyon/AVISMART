"""Base de datos de cada prueba: SQLite en memoria o, con AVISMART_PRUEBAS_PG, PostgreSQL desde cero."""
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

PG = os.getenv("AVISMART_PRUEBAS_PG", "").strip()
_anterior: Engine | None = None


def motor_prueba() -> Engine:
    global _anterior
    if not PG:
        return create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    if _anterior is not None:
        _anterior.dispose()
    motor = create_engine(PG)
    with motor.begin() as c:
        # Cierra lo que haya dejado abierto la prueba anterior y empieza con la base vacía.
        c.execute(text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid()"))
        c.execute(text("DROP SCHEMA public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    _anterior = motor
    return motor
