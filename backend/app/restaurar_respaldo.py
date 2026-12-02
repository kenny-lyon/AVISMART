"""Restaura una copia de seguridad de AviSmart (SQLite). Uso, con el sistema apagado (detener_avismart.bat):

    .\\.venv\\Scripts\\python.exe -m app.restaurar_respaldo respaldos\\diarios\\avismart_20261201_101500_diario.zip

Antes de reemplazar nada guarda una copia del estado actual («antes_restaurar»), así que se puede deshacer.
Con PostgreSQL la copia trae avismart.sql: se restaura con psql sobre una base vacía.
"""
import argparse
import shutil
import socket
import sys
import zipfile
from pathlib import Path

from .db import DB_PATH, engine
from .evidencias import carpeta as carpeta_adjuntos
from .respaldo import crear_respaldo


def _sistema_encendido(puerto: int = 8000) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", puerto)) == 0


def main() -> int:
    p = argparse.ArgumentParser(description="Restaura una copia de seguridad de AviSmart.")
    p.add_argument("archivo", type=Path)
    p.add_argument("--si", action="store_true", help="No preguntar antes de reemplazar")
    a = p.parse_args()
    if not a.archivo.exists():
        print(f"No existe {a.archivo}")
        return 1
    with zipfile.ZipFile(a.archivo) as z:
        nombres = z.namelist()
        if "avismart.db" not in nombres:
            print("Esta copia no trae una base SQLite (avismart.db). Si es de PostgreSQL, restáurala con psql.")
            return 1
        if _sistema_encendido():
            print("AviSmart está encendido. Apágalo primero con detener_avismart.bat y vuelve a ejecutar esto.")
            return 1
        if not a.si and input(f"Se reemplazará la base y las evidencias por las de {a.archivo.name}. ¿Continuar? (s/n) ").strip().lower() != "s":
            print("Cancelado.")
            return 1
    previa = crear_respaldo(engine, "antes_restaurar")
    engine.dispose()
    print(f"Estado actual guardado en {previa}")
    restaurar(a.archivo, Path(DB_PATH), carpeta_adjuntos())
    print("Copia restaurada. Ya puedes encender AviSmart con iniciar_avismart.bat.")
    return 0


def restaurar(archivo: Path, destino_base: Path, adjuntos: Path) -> int:
    """Copia la base y las evidencias del .zip a su lugar. Devuelve cuántas evidencias restauró."""
    restauradas = 0
    with zipfile.ZipFile(archivo) as z:
        with z.open("avismart.db") as origen, open(destino_base, "wb") as destino:
            shutil.copyfileobj(origen, destino)
        for nombre in z.namelist():
            if nombre.startswith("adjuntos/") and not nombre.endswith("/"):
                ruta = (adjuntos / Path(nombre).relative_to("adjuntos")).resolve()
                if adjuntos.resolve() not in ruta.parents:
                    continue  # nunca escribir fuera de la carpeta de evidencias
                ruta.parent.mkdir(parents=True, exist_ok=True)
                with z.open(nombre) as origen, open(ruta, "wb") as destino:
                    shutil.copyfileobj(origen, destino)
                restauradas += 1
    return restauradas


if __name__ == "__main__":
    sys.exit(main())
