"""Alembic para AviSmart: usa la misma conexión que el sistema (app.db)."""
from alembic import context

from app import models  # noqa: F401  (registra las tablas)
from app.db import Base, engine

objetivo = Base.metadata


def _configurar(conexion) -> None:
    context.configure(
        connection=conexion,
        target_metadata=objetivo,
        compare_type=True,
        # SQLite no sabe cambiar columnas: Alembic recrea la tabla («batch») cuando hace falta.
        render_as_batch=conexion.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    # alembic upgrade head --sql: escribe el SQL sin conectarse.
    context.configure(url=engine.url, target_metadata=objetivo, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()
else:
    # preparar_base() entrega su conexión (dentro de su transacción y su candado); la línea de comandos abre una.
    conexion = context.config.attributes.get("connection")
    if conexion is not None:
        _configurar(conexion)
    else:
        with engine.begin() as nueva:
            _configurar(nueva)
