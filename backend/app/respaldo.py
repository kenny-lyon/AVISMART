"""Copias de seguridad automáticas.

Una copia por día, la primera vez que el sistema está encendido ese día (así sirve igual en una PC que se apaga de noche,
en un servidor o en Docker, sin programar nada en el sistema operativo). Cada copia es un .zip con:
  - la base: con SQLite, una copia consistente aunque esté en uso; con PostgreSQL, un volcado de pg_dump;
  - las evidencias (guías, fotos de bajas, consumo y pesaje). Las fotos de la cámara quedan fuera por defecto
    (pueden ser miles y se renuevan solas); se incluyen con AVISMART_RESPALDO_FOTOS_CAMARA=true.
Se guardan las últimas AVISMART_RESPALDOS_DIAS copias diarias (14 por defecto) en AVISMART_RESPALDOS/diarios.
En producción conviene que AVISMART_RESPALDOS apunte a un disco o almacenamiento que no sea el del servidor.
Restaurar: python -m app.restaurar_respaldo <archivo.zip> (con el sistema apagado). PostgreSQL necesita pg_dump y psql
(cliente de PostgreSQL de la misma versión o más nueva que el servidor), en el PATH o en AVISMART_PG_BIN.
"""
import logging
import os
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import zipfile
from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from .baja_cliente import carpeta_respaldos
from .db import get_db
from .evidencias import carpeta as carpeta_adjuntos
from .models import Usuario
from .security import require

log = logging.getLogger("avismart.respaldo")
router = APIRouter()
plataforma = require("PLATAFORMA")
PREFIJO = "avismart_"
REVISAR_CADA_S = 30 * 60


def _si(nombre: str, defecto: str) -> bool:
    return os.getenv(nombre, defecto).strip().lower() in ("1", "true", "si", "sí")


def dias_a_guardar() -> int:
    try:
        return max(1, int(os.getenv("AVISMART_RESPALDOS_DIAS", "14")))
    except ValueError:
        return 14


def carpeta_diarios() -> Path:
    destino = carpeta_respaldos() / "diarios"
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def programa_pg(nombre: str) -> str:
    """Ruta de pg_dump o psql: del PATH o de la carpeta AVISMART_PG_BIN (p. ej. C:/Program Files/PostgreSQL/16/bin)."""
    carpeta = os.getenv("AVISMART_PG_BIN", "").strip()
    ruta = shutil.which(nombre, path=carpeta) if carpeta else shutil.which(nombre)
    if not ruta:
        raise RuntimeError(f"No se encontró {nombre}: instala el cliente de PostgreSQL o indica su carpeta en AVISMART_PG_BIN")
    return ruta


def _conexion_pg(bind: Engine) -> tuple[str, dict]:
    """Dirección para pg_dump/psql sin la clave (la clave va en PGPASSWORD, no en la lista de procesos)."""
    url = bind.url
    entorno = {**os.environ}
    if url.password:
        entorno["PGPASSWORD"] = str(url.password)
    return url.set(drivername="postgresql", password=None).render_as_string(hide_password=False), entorno


def volcar_postgresql(bind: Engine, archivo: Path) -> None:
    url, entorno = _conexion_pg(bind)
    with open(archivo, "wb") as salida:
        subprocess.run([programa_pg("pg_dump"), "--no-owner", "--no-privileges", "--dbname", url],
                       stdout=salida, env=entorno, check=True, timeout=600)


def restaurar_postgresql(bind: Engine, archivo: Path) -> None:
    """Vacía la base y carga el volcado en una sola transacción: si algo falla, la base queda como estaba."""
    url, entorno = _conexion_pg(bind)
    bind.dispose()
    with open(archivo, "rb") as entrada:
        script = b"SET client_min_messages = warning;\nDROP SCHEMA public CASCADE;\nCREATE SCHEMA public;\n" + entrada.read()
    subprocess.run([programa_pg("psql"), "--quiet", "--no-psqlrc", "--single-transaction", "-v", "ON_ERROR_STOP=1", "--dbname", url],
                   input=script, stdout=subprocess.DEVNULL, env=entorno, check=True, timeout=1800)


def _volcar_base(bind: Engine, destino: Path) -> str:
    """Escribe la base en `destino` y devuelve el nombre que lleva dentro del .zip."""
    if bind.dialect.name == "sqlite":
        archivo = destino / "avismart.db"
        crudo = bind.raw_connection()
        try:
            copia = sqlite3.connect(archivo)
            try:
                crudo.driver_connection.backup(copia)  # consistente aunque la base esté en uso
            finally:
                copia.close()
        finally:
            crudo.close()
        return archivo.name
    if bind.dialect.name == "postgresql":
        archivo = destino / "avismart.sql"
        volcar_postgresql(bind, archivo)
        return archivo.name
    raise RuntimeError(f"No sé respaldar una base {bind.dialect.name}")


def crear_respaldo(bind: Engine, motivo: str = "diario", carpeta: Path | None = None) -> Path:
    """Crea el .zip de la copia y devuelve su ruta. motivo: «diario» (automático) o «manual»."""
    carpeta = carpeta or (carpeta_diarios() if motivo == "diario" else carpeta_respaldos())
    nombre = f"{PREFIJO}{datetime.now():%Y%m%d_%H%M%S}_{motivo}.zip"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        base = _volcar_base(bind, tmp)
        parcial = carpeta / (nombre + ".parcial")
        with zipfile.ZipFile(parcial, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(tmp / base, base)
            adjuntos = carpeta_adjuntos()
            con_camara = _si("AVISMART_RESPALDO_FOTOS_CAMARA", "false")
            for archivo in sorted(adjuntos.rglob("*")):
                if not archivo.is_file():
                    continue
                relativo = archivo.relative_to(adjuntos)
                if not con_camara and "camara" in relativo.parts:
                    continue
                z.write(archivo, Path("adjuntos") / relativo)
            z.writestr("LEEME.txt", f"Copia de seguridad de AviSmart · {datetime.now():%d/%m/%Y %H:%M} · motivo: {motivo}\n"
                                    f"Base: {base}. Evidencias en adjuntos/. Para restaurar: python -m app.restaurar_respaldo <este archivo>\n")
        parcial.replace(carpeta / nombre)  # solo aparece completo
    return carpeta / nombre


def limpiar_diarios(carpeta: Path | None = None) -> int:
    """Deja solo las últimas copias diarias. Las manuales y las de otros procesos no se tocan."""
    carpeta = carpeta or carpeta_diarios()
    diarios = sorted(carpeta.glob(f"{PREFIJO}*_diario.zip"))
    sobran = diarios[:-dias_a_guardar()]
    for viejo in sobran:
        viejo.unlink(missing_ok=True)
    return len(sobran)


def hay_copia_de_hoy(carpeta: Path | None = None) -> bool:
    carpeta = carpeta or carpeta_diarios()
    return any(carpeta.glob(f"{PREFIJO}{date.today():%Y%m%d}_*_diario.zip"))


def copia_del_dia(bind: Engine) -> Path | None:
    """Hace la copia del día si todavía no existe. Un candado evita copias dobles si corren varios procesos."""
    carpeta = carpeta_diarios()
    if hay_copia_de_hoy(carpeta):
        return None
    candado = carpeta / ".en_curso"
    try:
        fd = os.open(candado, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        # Un candado de más de una hora quedó de un proceso que se cortó.
        if time.time() - candado.stat().st_mtime > 3600:
            candado.unlink(missing_ok=True)
        return None
    try:
        os.close(fd)
        if hay_copia_de_hoy(carpeta):
            return None
        ruta = crear_respaldo(bind, "diario", carpeta)
        limpiar_diarios(carpeta)
        log.info("Copia de seguridad del día: %s", ruta.name)
        return ruta
    finally:
        candado.unlink(missing_ok=True)


def iniciar_programador(bind: Engine) -> None:
    """Hilo que revisa cada 30 minutos si falta la copia del día. Desactivable con AVISMART_RESPALDO_AUTOMATICO=false."""
    if not _si("AVISMART_RESPALDO_AUTOMATICO", "true"):
        log.info("Copias automáticas desactivadas")
        return

    def ciclo():
        while True:
            try:
                copia_del_dia(bind)
            except Exception:
                log.exception("No se pudo hacer la copia de seguridad del día")
            time.sleep(REVISAR_CADA_S)

    threading.Thread(target=ciclo, name="respaldo-diario", daemon=True).start()


# ------------------------------------------------------------------ plataforma
def _listar() -> list[dict]:
    salida = []
    for archivo in list(carpeta_diarios().glob(f"{PREFIJO}*.zip")) + list(carpeta_respaldos().glob(f"{PREFIJO}*.zip")):
        partes = archivo.stem.split("_")  # avismart_AAAAMMDD_HHMMSS_motivo
        try:
            cuando = datetime.strptime(partes[1] + partes[2], "%Y%m%d%H%M%S")
        except (IndexError, ValueError):
            continue
        salida.append({"archivo": archivo.name, "fecha": cuando.isoformat(timespec="minutes"), "tipo": partes[3] if len(partes) > 3 else "",
                       "tamano_kb": round(archivo.stat().st_size / 1024)})
    return sorted(salida, key=lambda r: r["fecha"], reverse=True)


@router.get("/api/plataforma/respaldos")
def listar(_: Usuario = Depends(plataforma)):
    copias = _listar()
    return {
        "copias": copias,
        "dias_guardados": dias_a_guardar(),
        "automaticas": _si("AVISMART_RESPALDO_AUTOMATICO", "true"),
        "ultima": copias[0]["fecha"] if copias else None,
        "espacio_libre_gb": round(shutil.disk_usage(carpeta_respaldos()).free / 1024 ** 3, 1),
    }


@router.post("/api/plataforma/respaldos")
def crear_manual(db: Session = Depends(get_db), _: Usuario = Depends(plataforma)):
    try:
        ruta = crear_respaldo(db.get_bind(), "manual")
    except Exception as error:
        log.exception("No se pudo crear la copia manual")
        raise HTTPException(status_code=500, detail="No se pudo crear la copia de seguridad") from error
    return {"archivo": ruta.name, **listar()}


if __name__ == "__main__":
    # Copia manual desde la línea de comandos (p. ej. antes de actualizar): python -m app.respaldo
    from .db import engine

    print(f"Copia creada: {crear_respaldo(engine, 'manual')}")
