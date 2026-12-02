"""Crea una migración nueva después de cambiar app/models.py.

    .\.venv\Scripts\python.exe -m app.nueva_migracion "agrega columna x a lotes"

Compara el modelo con una base vacía llevada a la última migración (no con la base de trabajo: una base
antigua de SQLite tiene diferencias heredadas que no deben pasar a la migración). Revisa el archivo creado
en migraciones/versions/ antes de usarlo.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        entorno = {**os.environ, "DATABASE_URL": f"sqlite:///{Path(tmp) / 'vacia.db'}", "PYTHONPATH": str(BACKEND)}
        alembic = [sys.executable, "-m", "alembic"]
        subprocess.run([*alembic, "upgrade", "head"], cwd=BACKEND, env=entorno, check=True)
        versiones = sorted(p.name for p in (BACKEND / "migraciones" / "versions").glob("[0-9]*.py"))
        siguiente = f"{int(versiones[-1][:4]) + 1:04d}" if versiones else "0001"
        subprocess.run([*alembic, "revision", "--autogenerate", "--rev-id", siguiente, "-m", sys.argv[1]], cwd=BACKEND, env=entorno, check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
