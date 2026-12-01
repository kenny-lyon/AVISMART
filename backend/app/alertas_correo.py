"""Alertas por correo.

Cada persona elige si recibe alertas por correo y de qué tipos (Ajustes → Notificaciones). Sin elección
guardada vale lo de su rol: productor y administrador, todas; veterinario, las sanitarias; operario, ninguna.
Las alertas que nacen juntas (un registro del día puede dar varias) van en un solo correo por persona.
El envío corre en segundo plano para no demorar el registro.
"""
import json
import logging
import threading
from datetime import datetime
from html import escape

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import correo
from .db import get_db
from .models import Alerta, Usuario
from .security import get_current_user

router = APIRouter()
log = logging.getLogger("avismart.alertas_correo")

TIPOS = {
    "SALUD": "Salud y mortalidad",
    "RECORDATORIO": "Vacunas por aplicar",
    "AMBIENTE": "Ambiente del galpón",
    "CRECIMIENTO": "Peso y crecimiento",
    "VISITA": "Visitas del veterinario",
    "ALIMENTO": "Alimento por agotarse",
}
POR_ROL = {
    "ADMIN": list(TIPOS),
    "PRODUCTOR": list(TIPOS),
    "VETERINARIO": ["SALUD", "RECORDATORIO", "VISITA"],
    "OPERARIO": [],
}
# Las pruebas lo ponen en True para enviar sin hilo.
SINCRONO = False


def preferencias(usuario: Usuario) -> dict:
    """{"activo": bool, "tipos": [...]}: lo guardado o, si no eligió nada, lo de su rol."""
    if usuario.alertas_correo:
        try:
            datos = json.loads(usuario.alertas_correo)
            return {"activo": bool(datos.get("activo")), "tipos": [t for t in datos.get("tipos", []) if t in TIPOS]}
        except (ValueError, AttributeError):
            pass
    tipos = POR_ROL.get(usuario.rol, [])
    return {"activo": bool(tipos), "tipos": list(tipos)}


def _destinatarios(db: Session, organizacion_id: int | None, tipo: str) -> list[Usuario]:
    if organizacion_id is None:
        return []
    personas = db.query(Usuario).filter(Usuario.organizacion_id == organizacion_id, Usuario.activo == 1).all()
    salida = []
    for p in personas:
        prefs = preferencias(p)
        # Las cuentas de demostración (@…local) no tienen buzón real.
        if prefs["activo"] and tipo in prefs["tipos"] and p.email and not p.email.lower().endswith(".local"):
            salida.append(p)
    return salida


def _contenido(alertas: list[Alerta]) -> tuple[str, str, str]:
    enlace = f"{correo.url_publica()}/alertas"
    if len(alertas) == 1:
        a = alertas[0]
        asunto = f"AviSmart: alerta de {TIPOS.get(a.tipo, a.tipo).lower()} en {a.lote.galpon.nombre}"
    else:
        asunto = f"AviSmart: {len(alertas)} alertas nuevas"
    lineas, filas = [], []
    for a in alertas:
        lugar = f"{a.lote.galpon.granja.nombre} · {a.lote.galpon.nombre} · {a.lote.linea}"
        lineas.append(f"• {TIPOS.get(a.tipo, a.tipo)} — {lugar}\n  {a.mensaje}")
        filas.append(
            '<tr><td style="padding:8px 0;border-top:1px solid #e3e8e4">'
            f'<b>{escape(TIPOS.get(a.tipo, a.tipo))}</b> <span style="color:#637069">· {escape(lugar)}</span><br>'
            f"{escape(a.mensaje)}</td></tr>"
        )
    texto = "Hay alertas nuevas en tus lotes:\n\n" + "\n\n".join(lineas) + f"\n\nRevísalas en: {enlace}"
    html = correo._html(
        "Alertas nuevas" if len(alertas) > 1 else "Alerta nueva",
        f'<table style="border-collapse:collapse;width:100%">{"".join(filas)}</table>'
        f"{correo._boton(enlace, 'Ver alertas')}"
        '<p style="color:#637069;font-size:12px">Eliges qué alertas te llegan en Ajustes → Notificaciones.</p>',
    )
    return asunto, texto, html


def _enviar_lote(bind, envios: list[tuple[str, str, str, str, list[int]]]) -> None:
    """Envía cada correo y deja en cada alerta si llegó al menos a una persona."""
    llegaron: dict[int, bool] = {}
    for destino, asunto, texto, html, ids in envios:
        ok = correo._enviar(destino, asunto, texto, html)
        for i in ids:
            llegaron[i] = llegaron.get(i, False) or ok
    db = Session(bind=bind)
    try:
        for alerta_id, ok in llegaron.items():
            alerta = db.get(Alerta, alerta_id)
            if alerta:
                alerta.correo_estado = "ENVIADO" if ok else "FALLIDO"
                alerta.correo_en = datetime.now() if ok else None
        db.commit()
    except Exception:  # el aviso nunca debe tumbar el proceso
        log.exception("No se pudo guardar el estado de los correos de alerta")
        db.rollback()
    finally:
        db.close()


def notificar(db: Session, alertas: list[Alerta]) -> None:
    pendientes = [a for a in alertas if a.correo_estado not in ("ENVIADO", "EN_ENVIO")]
    if not pendientes:
        return
    por_persona: dict[int, tuple[Usuario, list[Alerta]]] = {}
    for a in pendientes:
        granja = a.lote.galpon.granja if a.lote and a.lote.galpon else None
        personas = _destinatarios(db, granja.organizacion_id if granja else None, a.tipo)
        if not personas:
            a.correo_estado = "SIN_DESTINATARIO"
            continue
        if not correo.smtp_configurado():
            a.correo_estado = "NO_CONFIGURADO"
            continue
        a.correo_estado = "EN_ENVIO"
        for p in personas:
            por_persona.setdefault(p.id, (p, []))[1].append(a)
    envios = []
    for persona, suyas in por_persona.values():
        asunto, texto, html = _contenido(suyas)
        envios.append((persona.email, asunto, texto, html, [a.id for a in suyas]))
    db.commit()
    if not envios:
        return
    if SINCRONO:
        _enviar_lote(db.get_bind(), envios)
        db.expire_all()
    else:
        threading.Thread(target=_enviar_lote, args=(db.get_bind(), envios), daemon=True).start()


# ------------------------------------------------------------------ preferencias de cada persona
class PreferenciasIn(BaseModel):
    activo: bool
    tipos: list[str] = []


def _respuesta(usuario: Usuario) -> dict:
    return {
        **preferencias(usuario),
        "correo": usuario.email,
        "envio_activo": correo.smtp_configurado(),
        "disponibles": [{"tipo": t, "nombre": n} for t, n in TIPOS.items()],
    }


@router.get("/api/mi-cuenta/alertas-correo")
def ver(usuario: Usuario = Depends(get_current_user)):
    return _respuesta(usuario)


@router.put("/api/mi-cuenta/alertas-correo")
def guardar(body: PreferenciasIn, db: Session = Depends(get_db), usuario: Usuario = Depends(get_current_user)):
    tipos = [t for t in dict.fromkeys(body.tipos) if t in TIPOS]
    usuario.alertas_correo = json.dumps({"activo": body.activo and bool(tipos), "tipos": tipos})
    db.commit()
    return _respuesta(usuario)
