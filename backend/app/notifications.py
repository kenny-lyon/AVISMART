"""Avisos por Telegram.

Un solo bot de AviSmart (TELEGRAM_BOT_TOKEN). Cada cliente vincula su propio chat y solo recibe
las alertas de sus lotes. TELEGRAM_CHAT_ID es el canal de la plataforma (avisos de solicitudes),
nunca recibe alertas de los clientes.
"""
import json
import logging
import os
import secrets
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from sqlalchemy.orm import Session

from . import alertas_correo, evidencias
from .models import Alerta, FotoGalpon, Organizacion

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

MINUTOS_CODIGO = 30
MINUTOS_FOTO = 10  # una alerta de ambiente lleva la foto de la cámara si es de estos últimos minutos
TIPOS = {"SALUD": "Salud", "RECORDATORIO": "Vacuna", "AMBIENTE": "Ambiente", "CRECIMIENTO": "Crecimiento", "VISITA": "Visita del veterinario", "ALIMENTO": "Alimento"}


def _token() -> str:
    return os.getenv("TELEGRAM_BOT_TOKEN", "").strip()


def _chat_plataforma() -> str:
    return os.getenv("TELEGRAM_CHAT_ID", "").strip()


def bot_configurado() -> bool:
    return bool(_token())


def _multipart(datos: dict, campo: str, contenido: bytes, tipo: str) -> tuple[bytes, str]:
    limite = "avismart" + secrets.token_hex(12)
    partes = [
        f'--{limite}\r\nContent-Disposition: form-data; name="{clave}"\r\n\r\n{valor}\r\n'.encode("utf-8")
        for clave, valor in datos.items()
    ]
    extension = {"image/png": "png", "image/webp": "webp"}.get(tipo, "jpg")
    partes.append(
        f'--{limite}\r\nContent-Disposition: form-data; name="{campo}"; filename="galpon.{extension}"\r\n'
        f"Content-Type: {tipo}\r\n\r\n".encode("utf-8") + contenido + b"\r\n"
    )
    partes.append(f"--{limite}--\r\n".encode("utf-8"))
    return b"".join(partes), f"multipart/form-data; boundary={limite}"


def _llamar(
    metodo: str, datos: dict | None = None, archivo: tuple[str, bytes, str] | None = None, espera: int | None = None
) -> tuple[bool, dict | str]:
    """Llama a la API de Telegram. Devuelve (ok, resultado) o (False, mensaje de error).
    archivo = (campo, contenido, tipo MIME) para enviar una foto. espera = segundos máximos (la escucha del bot
    deja la conexión abierta hasta que llega un mensaje)."""
    token = _token()
    if not token:
        return False, "El bot de Telegram no está configurado"
    if archivo:
        cuerpo, tipo_contenido = _multipart(datos or {}, *archivo)
    else:
        cuerpo, tipo_contenido = json.dumps(datos or {}).encode("utf-8"), "application/json"
    solicitud = Request(
        f"https://api.telegram.org/bot{token}/{metodo}",
        data=cuerpo,
        headers={"Content-Type": tipo_contenido},
        method="POST",
    )
    try:
        with urlopen(solicitud, timeout=espera or (20 if archivo else 8)) as respuesta:
            contenido = json.loads(respuesta.read().decode("utf-8"))
        if contenido.get("ok"):
            return True, contenido.get("result")
        return False, str(contenido.get("description", "Telegram rechazó el pedido"))[:500]
    except HTTPError as error:
        try:
            detalle = json.loads(error.read().decode("utf-8")).get("description", str(error))
        except Exception:
            detalle = str(error)
        return False, str(detalle)[:500]
    except (URLError, TimeoutError, OSError) as error:
        return False, str(error)[:500]


def _enviar(texto: str, chat_id: str, foto: tuple[bytes, str] | None = None) -> tuple[bool, str]:
    """Envía el texto; con foto, va como pie de la imagen. Si la foto no se puede enviar, se manda solo el texto."""
    if not chat_id:
        return False, "No hay un chat de Telegram vinculado"
    if foto:
        ok, _ = _llamar("sendPhoto", {"chat_id": chat_id, "caption": texto[:1024]}, ("photo", *foto))
        if ok:
            return True, ""
    ok, resultado = _llamar("sendMessage", {"chat_id": chat_id, "text": texto})
    return (True, "") if ok else (False, str(resultado))


def _foto_del_momento(db: Session, alerta: Alerta) -> tuple[bytes, str, datetime] | None:
    """Última foto de la cámara del galpón si es de los últimos minutos: la captura del momento de la alerta."""
    if alerta.tipo != "AMBIENTE" or not alerta.lote:
        return None
    foto = (
        db.query(FotoGalpon).filter(FotoGalpon.galpon_id == alerta.lote.galpon_id)
        .order_by(FotoGalpon.fecha_hora.desc()).first()
    )
    if foto is None or datetime.now() - foto.fecha_hora > timedelta(minutes=MINUTOS_FOTO):
        return None
    ruta = evidencias.carpeta() / foto.ruta
    try:
        return ruta.read_bytes(), foto.tipo, foto.fecha_hora
    except OSError:
        return None


@lru_cache(maxsize=1)
def _usuario_bot_cache(token: str) -> str | None:
    ok, resultado = _llamar("getMe")
    return resultado.get("username") if ok and isinstance(resultado, dict) else None


def usuario_bot() -> str | None:
    return _usuario_bot_cache(_token()) if bot_configurado() else None


# ------------------------------------------------------------------ alertas de clientes
def _organizacion_de(alerta: Alerta) -> Organizacion | None:
    granja = alerta.lote.galpon.granja if alerta.lote and alerta.lote.galpon else None
    return granja.organizacion if granja else None


def notificar_alertas(db: Session, alertas: list[Alerta]) -> None:
    for alerta in alertas:
        if alerta.notificacion_estado == "ENVIADA":
            continue
        organizacion = _organizacion_de(alerta)
        chat = organizacion.telegram_chat_id if organizacion else None
        if not bot_configurado() or not chat:
            alerta.notificacion_estado = "NO_CONFIGURADA"
            alerta.notificacion_error = "El bot no está configurado" if not bot_configurado() else "El cliente no vinculó su chat de Telegram"
            continue
        lote = alerta.lote
        texto = (
            f"AviSmart — Alerta de {TIPOS.get(alerta.tipo, alerta.tipo).lower()}\n\n"
            f"{lote.galpon.granja.nombre} · {lote.galpon.nombre} · {lote.linea}\n"
            f"{alerta.mensaje}"
        )
        captura = _foto_del_momento(db, alerta)
        if captura:
            texto += f"\n\nFoto del galpón a las {captura[2]:%H:%M}."
        ok, error = _enviar(texto, chat, captura[:2] if captura else None)
        alerta.notificacion_estado = "ENVIADA" if ok else "FALLIDA"
        alerta.notificacion_error = error
        alerta.notificada_en = datetime.now() if ok else None
    db.commit()
    try:
        alertas_correo.notificar(db, alertas)
    except Exception:  # un fallo del correo no debe deshacer el registro que creó la alerta
        logging.getLogger("avismart.notifications").exception("No se pudieron preparar los correos de alerta")
        db.rollback()


# ------------------------------------------------------------------ vinculación de un cliente
def estado_organizacion(organizacion: Organizacion) -> dict:
    return {
        "bot_configurado": bot_configurado(),
        "bot_usuario": usuario_bot(),
        "vinculado": bool(organizacion.telegram_chat_id),
        "chat_nombre": organizacion.telegram_chat_nombre,
        "vinculado_en": organizacion.telegram_vinculado_en.isoformat(timespec="minutes") if organizacion.telegram_vinculado_en else None,
    }


def generar_codigo(organizacion: Organizacion) -> dict:
    codigo = "AVI" + secrets.token_hex(4).upper()
    organizacion.telegram_codigo = codigo
    organizacion.telegram_codigo_expira = datetime.now() + timedelta(minutes=MINUTOS_CODIGO)
    bot = usuario_bot()
    return {
        "codigo": codigo,
        "minutos": MINUTOS_CODIGO,
        "bot_usuario": bot,
        "enlace": f"https://t.me/{bot}?start={codigo}" if bot else None,
    }


def nombre_chat(chat: dict) -> str:
    return (chat.get("title") or " ".join(
        x for x in (chat.get("first_name"), chat.get("last_name")) if x
    ) or chat.get("username") or "Chat de Telegram")[:120]


def vincular_chat_organizacion(organizacion: Organizacion, chat: dict) -> None:
    """Guarda el chat que envió el código del cliente: ahí llegan sus alertas."""
    organizacion.telegram_chat_id = str(chat.get("id"))
    organizacion.telegram_chat_nombre = nombre_chat(chat)
    organizacion.telegram_vinculado_en = datetime.now()
    organizacion.telegram_codigo = None
    organizacion.telegram_codigo_expira = None
    _enviar(f"AviSmart: este chat quedó vinculado a {organizacion.nombre}. Aquí llegarán las alertas de tus lotes.", organizacion.telegram_chat_id)


def verificar_codigo(organizacion: Organizacion) -> tuple[bool, str]:
    """Revisa si el chat del cliente ya quedó vinculado con su código.

    Con el bot escuchando, él mismo vincula el chat apenas llega el código. Sin escucha (o en las pruebas), se
    buscan los mensajes recientes del bot."""
    from . import bot_telegram

    codigo = organizacion.telegram_codigo
    if not codigo and organizacion.telegram_chat_id:
        return True, organizacion.telegram_chat_nombre or "Chat de Telegram"
    if not codigo or not organizacion.telegram_codigo_expira or organizacion.telegram_codigo_expira < datetime.now():
        return False, "El código venció o no existe. Genera uno nuevo"
    if bot_telegram.escuchando():
        return False, "Todavía no recibimos el código en Telegram. Envíalo al bot y vuelve a intentar"
    ok, actualizaciones = _llamar("getUpdates", {"allowed_updates": ["message"], "limit": 100})
    if not ok:
        return False, f"No se pudo consultar Telegram: {actualizaciones}"
    for actualizacion in reversed(actualizaciones or []):
        mensaje = actualizacion.get("message") or {}
        if codigo in (mensaje.get("text") or ""):
            vincular_chat_organizacion(organizacion, mensaje.get("chat") or {})
            return True, organizacion.telegram_chat_nombre
    return False, "Todavía no vemos el código en Telegram. Envíalo al bot y vuelve a intentar"


def probar_organizacion(organizacion: Organizacion) -> tuple[bool, str]:
    return _enviar(f"AviSmart — Mensaje de prueba\n\nLas alertas de {organizacion.nombre} llegan a este chat.", organizacion.telegram_chat_id or "")


# ------------------------------------------------------------------ canal de la plataforma
@lru_cache(maxsize=4)
def _nombre_chat_cache(token: str, chat_id: str) -> str | None:
    ok, chat = _llamar("getChat", {"chat_id": chat_id})
    if not ok or not isinstance(chat, dict):
        return None
    return chat.get("title") or " ".join(x for x in (chat.get("first_name"), chat.get("last_name")) if x) or chat.get("username")


def estado_telegram() -> dict:
    configurado = bool(_token() and _chat_plataforma())
    return {
        "canal": "Telegram",
        "configurado": configurado,
        "chat_configurado": bool(_chat_plataforma()),
        "bot_usuario": usuario_bot() if configurado else None,
        "chat_nombre": _nombre_chat_cache(_token(), _chat_plataforma()) if configurado else None,
    }


def probar_telegram() -> tuple[bool, str]:
    return _enviar("AviSmart — Mensaje de prueba\n\nEl canal de la plataforma está conectado.", _chat_plataforma())


def avisar_plataforma(texto: str) -> bool:
    if not (_token() and _chat_plataforma()):
        return False
    ok, _ = _enviar(texto, _chat_plataforma())
    return ok
