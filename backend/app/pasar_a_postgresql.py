"""Copia todos los datos de una base SQLite de AviSmart a una base PostgreSQL vacía (paso a producción).

    .\\.venv\\Scripts\\python.exe -m app.pasar_a_postgresql --origen avismart.db --destino postgresql+psycopg://usuario@servidor:5432/avismart

La clave de PostgreSQL se pide por teclado o se toma de PGPASSWORD (no hace falta escribirla en la orden).
Con el sistema apagado. La base SQLite no se modifica más allá de ponerla al día (migraciones); la de destino
debe estar vacía. Todo se copia en una sola transacción: si algo falla, PostgreSQL queda como estaba.
Las evidencias (carpeta adjuntos/) no están en la base: se copian aparte, tal cual.
"""
import argparse
import getpass
import os
import sys
from pathlib import Path

from sqlalchemy import Integer, func, select, text
from sqlalchemy.engine import Engine, make_url

from . import models  # noqa: F401  (registra las tablas)
from .db import Base, crear_motor, preparar_base

LOTE = 1000


def copiar(origen: Engine, destino: Engine) -> dict[str, int]:
    """Copia tabla por tabla (primero las que no dependen de otras) y devuelve cuántas filas pasó de cada una."""
    preparar_base(origen)
    preparar_base(destino)
    tablas = Base.metadata.sorted_tables
    with destino.connect() as d:
        ocupadas = [t.name for t in tablas if d.execute(select(func.count()).select_from(t)).scalar()]
    if ocupadas:
        raise SystemExit(f"La base de destino no está vacía ({', '.join(ocupadas[:5])}…). Usa una base nueva.")
    copiadas: dict[str, int] = {}
    with origen.connect() as o, destino.begin() as d:
        for tabla in tablas:
            filas = [dict(f._mapping) for f in o.execute(select(tabla))]
            for i in range(0, len(filas), LOTE):
                d.execute(tabla.insert(), filas[i:i + LOTE])
            copiadas[tabla.name] = len(filas)
            # Los id se copiaron tal cual: el contador de PostgreSQL debe seguir desde el mayor.
            pk = list(tabla.primary_key.columns)
            if len(pk) == 1 and isinstance(pk[0].type, Integer) and filas:
                d.execute(text(f"SELECT setval(pg_get_serial_sequence('{tabla.name}', '{pk[0].name}'), "
                               f"(SELECT max({pk[0].name}) FROM {tabla.name}))"))
        for tabla in tablas:  # comprobación final, dentro de la misma transacción
            en_destino = d.execute(select(func.count()).select_from(tabla)).scalar()
            if en_destino != copiadas[tabla.name]:
                raise RuntimeError(f"{tabla.name}: {copiadas[tabla.name]} filas en SQLite y {en_destino} en PostgreSQL")
    return copiadas


def main() -> int:
    p = argparse.ArgumentParser(description="Copia los datos de AviSmart de SQLite a PostgreSQL.")
    p.add_argument("--origen", type=Path, default=Path(__file__).resolve().parent.parent / "avismart.db", help="archivo SQLite")
    p.add_argument("--destino", default=os.getenv("DATABASE_URL", ""),
                   help="postgresql+psycopg://usuario@servidor:5432/base (por defecto, DATABASE_URL: así se usa dentro de Docker)")
    a = p.parse_args()
    if not a.origen.exists():
        print(f"No existe {a.origen}")
        return 1
    if not a.destino:
        print("Indica la base PostgreSQL con --destino postgresql+psycopg://usuario@servidor:5432/base")
        return 1
    url = make_url(a.destino)
    if not url.drivername.startswith("postgresql"):
        print("El destino debe ser una base PostgreSQL (postgresql+psycopg://…).")
        return 1
    if url.password is None:
        url = url.set(password=os.getenv("PGPASSWORD") or getpass.getpass(f"Clave de {url.username} en PostgreSQL: "))
    origen = crear_motor(f"sqlite:///{a.origen.resolve()}")
    destino = crear_motor(url.render_as_string(hide_password=False))
    copiadas = copiar(origen, destino)
    for nombre, n in copiadas.items():
        if n:
            print(f"  {nombre:<28} {n:>7}")
    print(f"Listo: {sum(copiadas.values())} filas en {sum(1 for n in copiadas.values() if n)} tablas. "
          "Si el sistema aún no usa esta base, pon su dirección en DATABASE_URL. Las evidencias (adjuntos/) se copian aparte.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
