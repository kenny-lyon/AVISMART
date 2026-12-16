"""Demostración siempre al día (servidor de demostración), sin abrir una terminal.

Con AVISMART_DEMO_DIARIA=true, al encender la API y luego cada 30 minutos se revisa si la demostración ya se
preparó HOY. Si no: crea la organización «Demostración» y sus tres cuentas si faltan (base nueva) y corre
demo_docente, que deja el lote del Galpón 01 en el día 40 con el registro de hoy pendiente.
Así se rehace una vez por día (pasada la medianoche, hora de ZONA_HORARIA) y en cada despliegue nuevo si aún no se hizo.

Solo toca la organización «Demostración»; las demás cuentas y clientes no se modifican.
Sin copia previa: la copia automática del día ya guarda la base.
"""
import logging
import os
import threading
import time
from datetime import date, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from . import demo_docente
from .baja_cliente import carpeta_respaldos
from .db import SessionLocal
from .models import Organizacion, Usuario
from .security import hash_password

REVISAR_CADA_S = 30 * 60
CUENTAS = (
    ("Responsable de la granja", "productor@avismart.local", "PRODUCTOR"),
    ("Personal de galpón", "operario@avismart.local", "OPERARIO"),
    ("Servicio veterinario", "veterinario@avismart.local", "VETERINARIO"),
)
log = logging.getLogger("avismart.demo")


def activa() -> bool:
    return os.getenv("AVISMART_DEMO_DIARIA", "false").strip().lower() in ("1", "true", "si", "sí")


def _marca() -> Path:
    return carpeta_respaldos() / ".demo_del_dia"


def preparada_hoy(db: Session) -> bool:
    try:
        marcada = _marca().read_text(encoding="utf-8").strip() == date.today().isoformat()
    except OSError:
        return False
    # Si la base se vació (volumen nuevo) la marca sola no basta.
    return marcada and db.query(Usuario).filter_by(email=CUENTAS[0][1]).first() is not None


def asegurar_cuentas(db: Session) -> None:
    """Organización «Demostración» y sus tres cuentas, para una base recién creada."""
    existentes = {u.email: u for u in db.query(Usuario).filter(Usuario.email.in_([c[1] for c in CUENTAS]))}
    if len(existentes) == len(CUENTAS):
        return
    organizacion = next((db.get(Organizacion, u.organizacion_id) for u in existentes.values() if u.organizacion_id), None) \
        or db.query(Organizacion).filter_by(nombre="Demostración").first()
    if organizacion is None:
        organizacion = Organizacion(nombre="Demostración", estado="ACTIVA", creada_en=datetime.now())
        db.add(organizacion)
        db.flush()
    for nombre, email, rol in CUENTAS:
        if email not in existentes:
            db.add(Usuario(nombre=nombre, email=email, password_hash=hash_password(demo_docente.CLAVE_DEMO), rol=rol,
                           activo=1, debe_cambiar_clave=0, organizacion_id=organizacion.id))
    db.commit()


def preparar_si_falta() -> bool:
    """Rehace la demostración si hoy todavía no se hizo. Un candado evita que dos procesos la rehagan a la vez."""
    db = SessionLocal()
    try:
        if preparada_hoy(db):
            return False
    finally:
        db.close()
    carpeta = carpeta_respaldos()
    carpeta.mkdir(parents=True, exist_ok=True)
    candado = carpeta / ".demo_en_curso"
    try:
        fd = os.open(candado, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            # Un candado de más de una hora quedó de un proceso que se cortó.
            if time.time() - candado.stat().st_mtime > 3600:
                candado.unlink(missing_ok=True)
        except OSError:
            pass
        return False
    try:
        os.close(fd)
        db = SessionLocal()
        try:
            if preparada_hoy(db):
                return False
            asegurar_cuentas(db)
        finally:
            db.close()
        demo_docente.preparar(respaldar=False)
        _marca().write_text(date.today().isoformat(), encoding="utf-8")
        log.info("Demostración preparada para hoy")
        return True
    finally:
        candado.unlink(missing_ok=True)


def iniciar_programador() -> None:
    if not activa():
        return

    def ciclo():
        while True:
            try:
                preparar_si_falta()
            except Exception:
                log.exception("No se pudo preparar la demostración del día")
            time.sleep(REVISAR_CADA_S)

    threading.Thread(target=ciclo, name="demo-diaria", daemon=True).start()
