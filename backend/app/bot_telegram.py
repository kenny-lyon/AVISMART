"""Bot de Telegram de AviSmart: atiende a cada persona con los permisos de su rol, sin inteligencia artificial.

- Registro del día guiado (/registro): pregunta dato por dato y muestra la ficha con Guardar / Corregir.
- Mensaje corto con los datos: «muertas 3 sacos 4.5 agua 380 peso 1450» (en cualquier orden, con abreviaturas).
  Lo que falta se pregunta.
- Consultas: /resumen, /alimento, /peso, /alertas y /costos (solo el productor).

Lo que se guarda pasa por la misma función que el registro de la web (crear_registro): mismas validaciones,
mismas alertas. Escucha con getUpdates (sin dominio ni HTTPS); con el servidor publicado se puede pasar a
webhook llamando a procesar() con cada actualización.
"""
import json
import logging
import os
import re
import secrets
import threading
import unicodedata
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session, joinedload

from . import mortalidad, notifications
from .db import SessionLocal
from .models import Alerta, Galpon, Granja, Lote, Organizacion, RegistroDiario, Usuario

log = logging.getLogger("avismart.bot")

MINUTOS_CODIGO = 30
MINUTOS_FICHA = 120  # una ficha sin terminar se olvida pasado este tiempo
ESPERA_S = 25  # la consulta a Telegram queda abierta hasta que llega un mensaje (o pasa este tiempo)
ROLES = ("PRODUCTOR", "OPERARIO", "VETERINARIO")
REGISTRAN = ("PRODUCTOR", "OPERARIO")
MAX_LOTES = 10
CAMPOS = ("mortalidad", "alimento", "agua", "peso")
TIPOS = notifications.TIPOS

COMANDOS_MENU = [
    ("registro", "Anotar el registro del día"),
    ("resumen", "Estado de los lotes"),
    ("alimento", "Bodega y para cuántos días alcanza"),
    ("peso", "Peso frente a la curva y a la saca"),
    ("alertas", "Alertas abiertas"),
    ("costos", "Costo del lote (productor)"),
    ("cancelar", "Dejar lo que estás anotando"),
    ("ayuda", "Qué puedo hacer aquí"),
]


# ------------------------------------------------------------------ escucha
_parar = threading.Event()
_hilo: threading.Thread | None = None


def escuchando() -> bool:
    return _hilo is not None and _hilo.is_alive()


def iniciar() -> None:
    """Empieza a escuchar los mensajes del bot. Desactivable con AVISMART_BOT_ESCUCHA=false (por ejemplo, si
    corren varias copias del servidor: solo una debe escuchar)."""
    global _hilo
    if escuchando() or not notifications.bot_configurado():
        return
    if os.getenv("AVISMART_BOT_ESCUCHA", "true").strip().lower() in ("0", "false", "no"):
        log.info("El bot de Telegram no escucha mensajes en esta copia del servidor")
        return
    _parar.clear()
    _hilo = threading.Thread(target=_bucle, name="bot-telegram", daemon=True)
    _hilo.start()


def detener() -> None:
    _parar.set()


def _bucle() -> None:
    notifications._llamar("setMyCommands", {"commands": [{"command": c, "description": d} for c, d in COMANDOS_MENU]})
    offset = None
    pausa = 2
    while not _parar.is_set():
        datos = {"timeout": ESPERA_S, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            datos["offset"] = offset
        ok, resultado = notifications._llamar("getUpdates", datos, espera=ESPERA_S + 10)
        if not ok:
            log.warning("El bot no pudo leer los mensajes de Telegram: %s", resultado)
            _parar.wait(pausa)
            pausa = min(pausa * 2, 120)
            continue
        pausa = 2
        for actualizacion in resultado or []:
            offset = int(actualizacion.get("update_id", 0)) + 1
            db = SessionLocal()
            try:
                procesar(db, actualizacion)
            except Exception:
                log.exception("El bot no pudo atender un mensaje")
                db.rollback()
            finally:
                db.close()


# ------------------------------------------------------------------ envío
def _boton(texto: str, dato: str) -> dict:
    return {"text": texto, "callback_data": dato}


def _enviar(chat_id: str, texto: str, botones: list[list[dict]] | None = None) -> None:
    datos: dict = {"chat_id": chat_id, "text": texto}
    if botones:
        datos["reply_markup"] = {"inline_keyboard": botones}
    ok, error = notifications._llamar("sendMessage", datos)
    if not ok:
        log.warning("El bot no pudo responder en Telegram: %s", error)


def _n(valor: float | int | None, decimales: int = 0) -> str:
    if valor is None:
        return "—"
    texto = f"{valor:,.{decimales}f}"
    return texto[:-2] if decimales == 1 and texto.endswith(".0") else texto


def _pct(valor: float) -> str:
    return f"{'+' if valor > 0 else ''}{_n(valor, 1)} %"


def _pp(valor: float) -> str:
    """Diferencia de mortalidad en puntos (real − esperada)."""
    if abs(valor) < 0.005:
        return "igual a lo esperado"
    return f"{_n(abs(valor), 2)} puntos {'por encima' if valor > 0 else 'por debajo'}"


def _estandar(lote: Lote) -> dict:
    """Filas «real vs. manual de la línea» del lote, por clave."""
    from . import estandares

    return {f["clave"]: f for f in estandares.comparar(lote, sorted(lote.registros, key=lambda r: r.fecha)).get("filas", [])}


def _linea_peso(lote: Lote, est: dict, esperado_hoy: float) -> str:
    """El peso se compara con el manual en el día en que se pesó, no con lo esperado hoy."""
    if "peso" in est:
        p = est["peso"]
        return f"Peso: {_n(p['real'])} g ({p['detalle']}) · manual {lote.linea}: {_n(p['estandar'])} g ({_pct(p['diferencia_pct'])})"
    return f"Peso: sin pesajes todavía · hoy el manual {lote.linea} espera {_n(esperado_hoy)} g"


# ------------------------------------------------------------------ vinculación de una persona
def estado_usuario(usuario: Usuario) -> dict:
    return {
        "bot_configurado": notifications.bot_configurado(),
        "bot_usuario": notifications.usuario_bot(),
        "vinculado": bool(getattr(usuario, "telegram_chat_id", None)),
        "vinculado_en": usuario.telegram_vinculado_en.isoformat(timespec="minutes") if getattr(usuario, "telegram_vinculado_en", None) else None,
        "puede_registrar": usuario.rol in REGISTRAN,
        "ve_costos": usuario.rol == "PRODUCTOR",
    }


def generar_codigo(usuario: Usuario) -> dict:
    codigo = "AVU" + secrets.token_hex(4).upper()
    usuario.telegram_codigo = codigo
    usuario.telegram_codigo_expira = datetime.now() + timedelta(minutes=MINUTOS_CODIGO)
    bot = notifications.usuario_bot()
    return {"codigo": codigo, "minutos": MINUTOS_CODIGO, "bot_usuario": bot, "enlace": f"https://t.me/{bot}?start={codigo}" if bot else None}


def desvincular(usuario: Usuario) -> None:
    usuario.telegram_chat_id = None
    usuario.telegram_vinculado_en = None
    usuario.telegram_codigo = None
    usuario.telegram_codigo_expira = None
    usuario.telegram_estado = None


def verificar_usuario(db: Session, usuario: Usuario) -> bool:
    """True si la persona ya vinculó su Telegram. Sin escucha, busca su código en los mensajes recientes del bot."""
    if usuario.telegram_chat_id and not usuario.telegram_codigo:
        return True
    if escuchando() or not usuario.telegram_codigo:
        return False
    ok, actualizaciones = notifications._llamar("getUpdates", {"allowed_updates": ["message"], "limit": 100})
    if not ok:
        return False
    for actualizacion in reversed(actualizaciones or []):
        mensaje = actualizacion.get("message") or {}
        if usuario.telegram_codigo in (mensaje.get("text") or "").upper():
            chat = mensaje.get("chat") or {}
            if chat.get("type") == "private":
                _vincular_usuario(db, usuario, str(chat.get("id")))
                return True
    return False


def _vincular_usuario(db: Session, usuario: Usuario, chat_id: str) -> None:
    # Un chat es de una sola persona: si otra cuenta lo tenía, se le quita.
    for otro in db.query(Usuario).filter(Usuario.telegram_chat_id == chat_id, Usuario.id != usuario.id):
        desvincular(otro)
    usuario.telegram_chat_id = chat_id
    usuario.telegram_vinculado_en = datetime.now()
    usuario.telegram_codigo = None
    usuario.telegram_codigo_expira = None
    usuario.telegram_estado = None
    db.commit()
    nombre = (usuario.nombre or "").split(" ")[0]
    empresa = usuario.organizacion.nombre if usuario.organizacion else "AviSmart"
    _enviar(chat_id, f"Listo{', ' + nombre if nombre else ''}. Tu Telegram quedó vinculado a tu cuenta de {empresa}.\n\n{_ayuda(usuario)}")


def _vincular(db: Session, codigo: str, chat: dict) -> None:
    chat_id = str(chat.get("id"))
    ahora = datetime.now()
    if codigo.startswith("AVU"):
        usuario = db.query(Usuario).filter(Usuario.telegram_codigo == codigo).first()
        if usuario is None or not usuario.telegram_codigo_expira or usuario.telegram_codigo_expira < ahora:
            _enviar(chat_id, "Ese código venció o no existe. Genera uno nuevo en AviSmart: Configuración → Notificaciones → Mi Telegram.")
            return
        if chat.get("type") != "private":
            _enviar(chat_id, "Tu cuenta se vincula en un chat privado con el bot, no en un grupo. Abre el bot y envíale el código ahí.")
            return
        if not usuario.activo or usuario.rol not in ROLES or not _empresa_activa(usuario):
            _enviar(chat_id, "Esta cuenta no puede usar el bot. Comunícate con el responsable de tu granja.")
            return
        _vincular_usuario(db, usuario, chat_id)
        return
    organizacion = db.query(Organizacion).filter(Organizacion.telegram_codigo == codigo).first()
    if organizacion is None or not organizacion.telegram_codigo_expira or organizacion.telegram_codigo_expira < ahora:
        _enviar(chat_id, "Ese código venció o no existe. Genera uno nuevo en AviSmart: Configuración → Notificaciones → Alertas por Telegram.")
        return
    notifications.vincular_chat_organizacion(organizacion, chat)
    db.commit()


def _empresa_activa(usuario: Usuario) -> bool:
    return usuario.organizacion is not None and usuario.organizacion.estado == "ACTIVA"


def _usuario_del_chat(db: Session, chat_id: str) -> Usuario | None:
    return db.query(Usuario).filter(Usuario.telegram_chat_id == chat_id, Usuario.activo == 1).first()


# ------------------------------------------------------------------ entrada
SIN_VINCULAR = (
    "Hola, soy el asistente de AviSmart.\n\n"
    "Para usarlo, vincula tu cuenta: entra a AviSmart, ve a Configuración → Notificaciones → Mi Telegram y pulsa "
    "«Vincular mi Telegram»."
)


def procesar(db: Session, actualizacion: dict) -> None:
    """Atiende una actualización de Telegram (un mensaje o un botón pulsado)."""
    if actualizacion.get("callback_query"):
        _boton_pulsado(db, actualizacion["callback_query"])
        return
    mensaje = actualizacion.get("message") or {}
    texto = (mensaje.get("text") or "").strip()
    chat = mensaje.get("chat") or {}
    if not texto or chat.get("id") is None:
        return
    chat_id = str(chat["id"])
    codigo = re.search(r"\bAV[IU][0-9A-F]{8}\b", texto.upper())
    if codigo:
        _vincular(db, codigo.group(0), chat)
        return
    if chat.get("type") != "private":
        return  # en los grupos el bot solo envía las alertas
    usuario = _usuario_del_chat(db, chat_id)
    if usuario is None or usuario.rol not in ROLES:
        _enviar(chat_id, SIN_VINCULAR)
        return
    if not _empresa_activa(usuario):
        _enviar(chat_id, "El acceso de tu empresa a AviSmart está suspendido. Comunícate con AviSmart.")
        return
    _atender(db, usuario, chat_id, texto)


def _atender(db: Session, usuario: Usuario, chat_id: str, texto: str) -> None:
    primera = texto.split()[0].lower()
    if primera.startswith("/"):
        comando = primera[1:].split("@")[0]
        if comando == "cancelar":
            hubo = bool(_estado(usuario))
            _guardar_estado(db, usuario, None)
            _enviar(chat_id, "Listo, dejé de lado lo que estabas anotando." if hubo else "No había nada en curso.")
        elif comando == "registro":
            _empezar_registro(db, usuario, chat_id, {}, guiado=True)
        elif comando in CONSULTAS:
            _consulta(db, usuario, chat_id, comando)
        elif comando == "desvincular":
            desvincular(usuario)
            db.commit()
            _enviar(chat_id, "Tu Telegram quedó desvinculado de tu cuenta de AviSmart. Para volver a usarlo, vincúlalo desde la web.")
        else:
            _enviar(chat_id, _ayuda(usuario))
        return
    estado = _estado(usuario)
    if estado.get("esperando") in CAMPOS:
        _respuesta(db, usuario, chat_id, estado, texto)
        return
    datos = leer_mensaje(texto)
    if datos.keys() & {"mortalidad", "sacos", "kg", "agua", "peso"}:
        _empezar_registro(db, usuario, chat_id, datos, guiado=False)
        return
    _enviar(chat_id, _ayuda(usuario))


def _ayuda(usuario: Usuario) -> str:
    lineas = ["Esto puedes hacer aquí:"]
    if usuario.rol in REGISTRAN:
        lineas += [
            "/registro — anotar el registro del día, dato por dato",
            "O envía todo en un mensaje, por ejemplo:\nmuertas 3 sacos 4.5 agua 380 peso 1450",
        ]
    lineas += [
        "/resumen — estado de los lotes",
        "/alimento — bodega y para cuántos días alcanza",
        "/peso — peso frente a la curva y a la saca",
        "/alertas — alertas abiertas",
    ]
    if usuario.rol == "PRODUCTOR":
        lineas.append("/costos — costo del lote y por kilo vivo")
    if usuario.rol in REGISTRAN:
        lineas.append("/cancelar — dejar lo que estás anotando")
    lineas.append("/desvincular — desconectar este Telegram de tu cuenta")
    return "\n".join(lineas)


# ------------------------------------------------------------------ lectura de un mensaje corto
NUMEROS = {
    "cero": "0", "ninguna": "0", "ninguno": "0", "un": "1", "una": "1", "uno": "1", "dos": "2", "tres": "3", "cuatro": "4",
    "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10",
}
CLAVES = {
    "mortalidad": {"m", "mort", "mortalidad", "muerta", "muertas", "muerto", "muertos", "murio", "murieron", "baja", "bajas"},
    "sacos": {"s", "sc", "saco", "sacos"},
    "kg": {"k", "kg", "kgs", "kilo", "kilos"},
    "agua": {"a", "l", "lt", "lts", "litro", "litros", "agua"},
    "peso": {"p", "g", "gr", "grs", "gramo", "gramos", "peso"},
    # «lote 5» = el lote en campaña del galpón 5 (cada galpón tiene uno solo). Sin esto, el 5 se tomaba por otro dato.
    "galpon": {"galpon", "galp", "gp", "lote", "lot"},
    # Datos que el registro del día no lleva: se leen para que su número no se confunda con otro.
    "ignorar": {"temp", "temperatura", "grados", "c", "hum", "humedad", "dia", "dias", "edad", "hora", "horas"},
}
CLAVE_DE = {palabra: clave for clave, palabras in CLAVES.items() for palabra in palabras}


def _normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    t = re.sub(r"\bsin (muertas|muertos|bajas)\b", r"0 \1", t)
    for palabra, numero in NUMEROS.items():
        t = re.sub(rf"\b{palabra}\b", numero, t)
    t = re.sub(r"\bmedio saco\b", "0.5 saco", t)
    t = re.sub(r"(\d+)\s*(sacos?)\s+y\s+medio\b", r"\1.5 \2", t)
    t = re.sub(r"(\d+)\s+y\s+medio\b", r"\1.5", t)
    return t


def leer_mensaje(texto: str) -> dict:
    """Saca los datos del registro de un mensaje libre: «3 muertas, 4 sacos y medio, agua 380, p1450».

    Cada número va con la palabra que tiene justo antes (muertas 3) o, si no, con la que tiene justo después
    (3 muertas). Devuelve solo lo que entendió; lo que falta lo pregunta el bot."""
    t = _normalizar(texto)
    datos: dict = {}
    if re.search(r"\bayer\b", t):
        datos["fecha"] = "ayer"
    clave_pendiente = None
    numero_pendiente = None
    for token in re.findall(r"\d+(?:\.\d+)?|[a-z]+", t):
        if token[0].isdigit():
            valor = float(token)
            if clave_pendiente:
                datos.setdefault(clave_pendiente, valor)
                clave_pendiente = None
            else:
                numero_pendiente = valor
            continue
        clave = CLAVE_DE.get(token)
        if clave is None:
            continue
        if numero_pendiente is not None and clave not in datos:
            datos[clave] = numero_pendiente
            numero_pendiente = None
            clave_pendiente = None
        else:
            clave_pendiente = clave if clave not in datos else None
            numero_pendiente = None
    datos.pop("ignorar", None)
    return datos


# ------------------------------------------------------------------ conversación del registro
def _estado(usuario: Usuario) -> dict:
    try:
        estado = json.loads(usuario.telegram_estado or "{}")
    except ValueError:
        return {}
    hora = estado.get("hora")
    if not hora or datetime.fromisoformat(hora) < datetime.now() - timedelta(minutes=MINUTOS_FICHA):
        return {}
    return estado


def _guardar_estado(db: Session, usuario: Usuario, estado: dict | None) -> None:
    if estado is not None:
        estado["hora"] = datetime.now().isoformat(timespec="seconds")
    usuario.telegram_estado = json.dumps(estado) if estado else None
    db.commit()


def _lotes(db: Session, usuario: Usuario) -> list[Lote]:
    return (
        db.query(Lote)
        .join(Galpon, Lote.galpon_id == Galpon.id)
        .join(Granja, Galpon.granja_id == Granja.id)
        .options(joinedload(Lote.galpon).joinedload(Galpon.granja))
        .filter(Granja.organizacion_id == usuario.organizacion_id, Lote.estado == "ACTIVO")
        .order_by(Granja.nombre, Galpon.nombre)
        .limit(MAX_LOTES)
        .all()
    )


def _nombre_lote(lote: Lote, con_granja: bool = True) -> str:
    return f"{lote.galpon.granja.nombre} · {lote.galpon.nombre}" if con_granja else lote.galpon.nombre


def _numero_galpon(nombre: str) -> int | None:
    numeros = re.findall(r"\d+", nombre or "")
    return int(numeros[-1]) if numeros else None


def _empezar_registro(db: Session, usuario: Usuario, chat_id: str, leidos: dict, guiado: bool) -> None:
    if usuario.rol not in REGISTRAN:
        _enviar(chat_id, "El registro del día lo anotan el productor y el operario. Tú puedes consultar con /resumen, /peso, /alimento y /alertas.")
        return
    lotes = _lotes(db, usuario)
    if not lotes:
        _enviar(chat_id, "No hay lotes activos en tu granja. Cuando ingrese un lote, podrás registrar desde aquí.")
        return
    fecha = date.today() - timedelta(days=1) if leidos.get("fecha") == "ayer" else date.today()
    estado = {"accion": "registro", "guiado": guiado, "fecha": fecha.isoformat(), "datos": {}, "lote_id": None}
    avisos = []
    for campo, valor in leidos.items():
        if campo in ("fecha", "galpon"):
            continue
        clave = "alimento" if campo in ("sacos", "kg") else campo
        ok, resultado = _validar(clave, valor, en_kilos=campo == "kg")
        if ok:
            estado["datos"].update(resultado)
        else:
            avisos.append(resultado)
    if len(lotes) == 1:
        estado["lote_id"] = lotes[0].id
    elif leidos.get("galpon") is not None:
        iguales = [lote for lote in lotes if _numero_galpon(lote.galpon.nombre) == int(leidos["galpon"])]
        if len(iguales) == 1:
            estado["lote_id"] = iguales[0].id
    if avisos:
        _enviar(chat_id, "\n".join(avisos))
    if estado["lote_id"] is None:
        estado["esperando"] = "lote"
        _guardar_estado(db, usuario, estado)
        varias = len({lote.galpon.granja_id for lote in lotes}) > 1
        botones = [[_boton(_nombre_lote(lote, varias), f"l:{lote.id}")] for lote in lotes]
        _enviar(chat_id, "¿De qué galpón es el registro?", botones)
        return
    _siguiente(db, usuario, chat_id, estado)


def _lote_del_estado(db: Session, usuario: Usuario, estado: dict) -> Lote | None:
    lote = db.get(Lote, estado.get("lote_id") or 0)
    if lote is None or lote.estado != "ACTIVO" or lote.galpon.granja.organizacion_id != usuario.organizacion_id:
        return None
    return lote


def _dias_sin_pesar(lote: Lote, fecha: date) -> int:
    pesados = [r.fecha for r in lote.registros if r.peso_muestra_g and r.fecha <= fecha]
    return (fecha - max(pesados, default=lote.fecha_ingreso)).days


def _pesaje_obligatorio(lote: Lote, fecha: date) -> bool:
    from .main import DIAS_SIN_PESAR

    return _dias_sin_pesar(lote, fecha) >= DIAS_SIN_PESAR


def _falta(campo: str, estado: dict, lote: Lote, fecha: date) -> bool:
    datos = estado["datos"]
    if campo == "alimento":
        return "alimento_kg" not in datos
    if campo == "peso":
        if "peso" in datos or (datos.get("sin_peso") and not _pesaje_obligatorio(lote, fecha)):
            return False
        return estado["guiado"] or _pesaje_obligatorio(lote, fecha)
    return campo not in datos


def _cuando(fecha: date) -> str:
    return "hoy" if fecha == date.today() else "ayer" if fecha == date.today() - timedelta(days=1) else fecha.strftime("%d/%m")


def _siguiente(db: Session, usuario: Usuario, chat_id: str, estado: dict) -> None:
    lote = _lote_del_estado(db, usuario, estado)
    if lote is None:
        _guardar_estado(db, usuario, None)
        _enviar(chat_id, "Ese lote ya no está activo. Escribe /registro para empezar de nuevo.")
        return
    fecha = date.fromisoformat(estado["fecha"])
    if fecha < lote.fecha_ingreso:
        _guardar_estado(db, usuario, None)
        _enviar(chat_id, f"El lote de {lote.galpon.nombre} ingresó el {lote.fecha_ingreso:%d/%m}: no hay registro para {_cuando(fecha)}.")
        return
    if db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id, RegistroDiario.fecha == fecha).first():
        _guardar_estado(db, usuario, None)
        _enviar(chat_id, f"El registro de {_cuando(fecha)} de {lote.galpon.nombre} ya está guardado. Si hay que corregirlo, hazlo en AviSmart.")
        return
    datos = estado["datos"]
    if datos.get("alimento_sacos") is not None:
        from . import inventario

        bodega = inventario.bodega_del_galpon(db, lote.galpon)
        if bodega:
            datos["alimento_kg"] = round(datos["alimento_sacos"] * bodega.kg_por_saco, 1)
        else:
            datos.pop("alimento_sacos")
            datos.pop("alimento_kg", None)
    for campo in CAMPOS:
        if _falta(campo, estado, lote, fecha):
            _preguntar(db, usuario, chat_id, estado, lote, campo)
            return
    estado["esperando"] = None
    estado["corrigiendo"] = False
    _guardar_estado(db, usuario, estado)
    _mostrar_ficha(chat_id, estado, lote)


def _preguntar(db: Session, usuario: Usuario, chat_id: str, estado: dict, lote: Lote, campo: str) -> None:
    from . import inventario

    fecha = date.fromisoformat(estado["fecha"])
    cuando = _cuando(fecha)
    botones = None
    if campo == "mortalidad":
        texto = f"{lote.galpon.nombre} · {cuando}\n¿Cuántas aves murieron {cuando}? Escribe 0 si ninguna."
    elif campo == "alimento":
        bodega = inventario.bodega_del_galpon(db, lote.galpon)
        texto = (
            f"¿Cuántos sacos de alimento se dieron {cuando}? (sacos de {bodega.kg_por_saco:g} kg)\nPuedes poner 4.5, o en kilos: 225 kg."
            if bodega else f"¿Cuántos kilos de alimento se dieron {cuando}?"
        )
    elif campo == "agua":
        texto = f"¿Cuántos litros de agua tomaron {cuando}?"
    else:
        obligatorio = _pesaje_obligatorio(lote, fecha)
        texto = "¿Peso promedio de la muestra, en gramos? Por ejemplo: 1450."
        if obligatorio:
            texto = f"El pesaje es diario: hay que anotar el peso de {cuando}.\n" + texto
        else:
            botones = [[_boton(f"No se pesó {cuando}", "r:sp")]]
    estado["esperando"] = campo
    _guardar_estado(db, usuario, estado)
    _enviar(chat_id, texto, botones)


def _validar(campo: str, valor: float, en_kilos: bool = False) -> tuple[bool, dict | str]:
    """Revisa un dato y lo devuelve listo para la ficha, o el motivo para volver a preguntarlo."""
    if campo == "mortalidad":
        if valor != int(valor) or valor < 0:
            return False, "Las aves muertas van en número entero (0, 1, 2…)."
        if valor > 100_000:
            return False, "Ese número de aves muertas no es posible. Revisa el dato."
        return True, {"mortalidad": int(valor)}
    if campo == "alimento":
        if en_kilos:
            if not 0 <= valor <= 50_000:
                return False, "Los kilos de alimento no son posibles. Revisa el dato."
            return True, {"alimento_kg": round(valor, 1), "alimento_sacos": None}
        if not 0 <= valor <= 1_000:
            return False, "Ese número de sacos no es posible. Si lo anotaste en kilos, pon «kg»: 225 kg."
        # Los kilos salen del peso por saco de la bodega del galpón (se calculan al conocer el lote).
        return True, {"alimento_sacos": round(valor, 2)}
    if campo == "agua":
        if not 0 <= valor <= 100_000:
            return False, "Los litros de agua no son posibles. Revisa el dato."
        return True, {"agua": round(valor, 1)}
    gramos = valor * 1000 if 0 < valor < 10 else valor  # 1.45 = kilos
    if not 25 <= gramos <= 6_000:
        return False, "El peso promedio va en gramos, entre 25 y 6000. Por ejemplo: 1450."
    return True, {"peso": round(gramos), "sin_peso": False}


def _respuesta(db: Session, usuario: Usuario, chat_id: str, estado: dict, texto: str) -> None:
    from . import inventario

    lote = _lote_del_estado(db, usuario, estado)
    if lote is None:
        _siguiente(db, usuario, chat_id, estado)
        return
    campo = estado["esperando"]
    t = _normalizar(texto)
    fecha = date.fromisoformat(estado["fecha"])
    if campo == "peso" and re.fullmatch(r"\s*no\b.*", t) and not _pesaje_obligatorio(lote, fecha):
        estado["datos"].update({"sin_peso": True})
        estado["datos"].pop("peso", None)
        _despues_de_responder(db, usuario, chat_id, estado, lote)
        return
    numero = re.search(r"\d+(?:\.\d+)?", t)
    if numero is None:
        _enviar(chat_id, "Necesito un número. Escribe /cancelar si quieres dejarlo.")
        return
    bodega = inventario.bodega_del_galpon(db, lote.galpon) if campo == "alimento" else None
    en_kilos = campo == "alimento" and (bodega is None or re.search(r"\b(kg|kgs|kilos?|k)\b", t) is not None)
    ok, resultado = _validar(campo, float(numero.group(0)), en_kilos)
    if not ok:
        _enviar(chat_id, resultado)
        return
    estado["datos"].update(resultado)
    _despues_de_responder(db, usuario, chat_id, estado, lote)


def _despues_de_responder(db: Session, usuario: Usuario, chat_id: str, estado: dict, lote: Lote) -> None:
    estado["corrigiendo"] = False
    _siguiente(db, usuario, chat_id, estado)


def _ficha(estado: dict, lote: Lote) -> str:
    d = estado["datos"]
    fecha = date.fromisoformat(estado["fecha"])
    dia = (fecha - lote.fecha_ingreso).days
    if d.get("alimento_sacos") is not None:
        alimento = f"{_n(d['alimento_sacos'], 1)} sacos ({_n(d['alimento_kg'], 1)} kg)"
    else:
        alimento = f"{_n(d.get('alimento_kg'), 1)} kg"
    peso = f"{_n(d['peso'])} g" if d.get("peso") else "no se pesó"
    return (
        f"Registro de {_cuando(fecha)} ({fecha:%d/%m}) · {_nombre_lote(lote)} · día {dia}\n\n"
        f"Aves muertas: {_n(d.get('mortalidad'))}\n"
        f"Alimento: {alimento}\n"
        f"Agua: {_n(d.get('agua'), 1)} L\n"
        f"Peso promedio: {peso}"
    )


def _mostrar_ficha(chat_id: str, estado: dict, lote: Lote) -> None:
    _enviar(chat_id, _ficha(estado, lote) + "\n\n¿Lo guardo?", [
        [_boton("Guardar", "r:g"), _boton("Corregir", "r:c")],
        [_boton("Cancelar", "r:x")],
    ])


def _guardar_registro(db: Session, usuario: Usuario, chat_id: str, estado: dict) -> None:
    from . import main

    lote = _lote_del_estado(db, usuario, estado)
    if lote is None:
        _siguiente(db, usuario, chat_id, estado)
        return
    d = estado["datos"]
    try:
        cuerpo = main.RegistroIn(
            fecha=date.fromisoformat(estado["fecha"]),
            mortalidad=d["mortalidad"],
            alimento_kg=d["alimento_kg"],
            alimento_sacos=d.get("alimento_sacos"),
            agua_l=d["agua"],
            peso_muestra_g=d.get("peso"),
        )
        resultado = main.crear_registro(lote.id, cuerpo, db, usuario)
    except HTTPException as error:
        db.rollback()
        _enviar(chat_id, f"No se guardó: {error.detail}.", [[_boton("Corregir", "r:c"), _boton("Cancelar", "r:x")]])
        return
    except (ValidationError, KeyError):
        db.rollback()
        _enviar(chat_id, "Falta un dato o hay uno que no es válido.", [[_boton("Corregir", "r:c"), _boton("Cancelar", "r:x")]])
        return
    db.refresh(usuario)
    _guardar_estado(db, usuario, None)
    texto = f"Registro guardado. {_nombre_lote(lote)}, {_cuando(date.fromisoformat(estado['fecha']))}."
    alertas = resultado.get("alertas") or []
    if alertas:
        texto += "\n\nSe generaron estas alertas:\n" + "\n".join(f"• {TIPOS.get(a['tipo'], a['tipo'])}: {a['mensaje']}" for a in alertas)
    _enviar(chat_id, texto)


def _boton_pulsado(db: Session, consulta: dict) -> None:
    notifications._llamar("answerCallbackQuery", {"callback_query_id": consulta.get("id")})
    mensaje = consulta.get("message") or {}
    chat = mensaje.get("chat") or {}
    if chat.get("id") is None or chat.get("type") != "private":
        return
    chat_id = str(chat["id"])
    usuario = _usuario_del_chat(db, chat_id)
    if usuario is None or usuario.rol not in REGISTRAN or not _empresa_activa(usuario):
        return
    # Los botones de un mensaje sirven una sola vez.
    notifications._llamar("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": mensaje.get("message_id"), "reply_markup": {"inline_keyboard": []}})
    dato = consulta.get("data") or ""
    estado = _estado(usuario)
    if estado.get("accion") != "registro":
        _enviar(chat_id, "Esa ficha ya no está activa. Escribe /registro para empezar otra.")
        return
    if dato.startswith("l:"):
        if estado.get("esperando") != "lote":
            return
        elegido = int(dato[2:]) if dato[2:].isdigit() else 0
        if elegido not in {lote.id for lote in _lotes(db, usuario)}:
            _enviar(chat_id, "Ese lote ya no está activo. Escribe /registro para empezar de nuevo.")
            return
        estado["lote_id"] = elegido
        estado["esperando"] = None
        _siguiente(db, usuario, chat_id, estado)
    elif dato == "r:g":
        _guardar_registro(db, usuario, chat_id, estado)
    elif dato == "r:x":
        _guardar_estado(db, usuario, None)
        _enviar(chat_id, "Listo, no guardé nada.")
    elif dato == "r:c":
        _enviar(chat_id, "¿Qué dato corrijo?", [
            [_boton("Aves muertas", "r:f:mortalidad"), _boton("Alimento", "r:f:alimento")],
            [_boton("Agua", "r:f:agua"), _boton("Peso", "r:f:peso")],
        ])
    elif dato.startswith("r:f:") and dato[4:] in CAMPOS:
        lote = _lote_del_estado(db, usuario, estado)
        if lote is None:
            _siguiente(db, usuario, chat_id, estado)
            return
        estado["corrigiendo"] = True
        _preguntar(db, usuario, chat_id, estado, lote, dato[4:])
    elif dato == "r:sp" and estado.get("esperando") == "peso":
        lote = _lote_del_estado(db, usuario, estado)
        if lote is None:
            _siguiente(db, usuario, chat_id, estado)
            return
        if _pesaje_obligatorio(lote, date.fromisoformat(estado["fecha"])):
            _enviar(chat_id, "Hoy hay que anotar el peso: escribe el promedio en gramos.")
            return
        estado["datos"]["sin_peso"] = True
        estado["datos"].pop("peso", None)
        _despues_de_responder(db, usuario, chat_id, estado, lote)


# ------------------------------------------------------------------ consultas
def _consulta(db: Session, usuario: Usuario, chat_id: str, comando: str) -> None:
    if comando == "costos" and usuario.rol != "PRODUCTOR":
        _enviar(chat_id, "Los costos del lote los ve solo el productor.")
        return
    if comando == "alertas":
        _enviar(chat_id, _texto_alertas(db, usuario))
        return
    lotes = _lotes(db, usuario)
    if not lotes:
        _enviar(chat_id, "No hay lotes activos en tu granja.")
        return
    if comando == "alimento":
        _enviar(chat_id, _texto_alimento(db, lotes))
        return
    armar = {"resumen": _texto_resumen, "peso": _texto_peso, "costos": _texto_costos}[comando]
    _enviar(chat_id, "\n\n".join(armar(db, lote) for lote in lotes))


CONSULTAS = ("resumen", "alimento", "peso", "alertas", "costos")


def _texto_resumen(db: Session, lote: Lote) -> str:
    from .logic import indicadores, organizacion_del_lote

    i = indicadores(db, lote)
    ultimo = i["registros"][0]["fecha"] if i["registros"] else None
    if ultimo == date.today().isoformat():
        registro = "Registro de hoy: anotado"
    elif ultimo:
        registro = f"Registro de hoy: falta (el último es del {date.fromisoformat(ultimo):%d/%m})"
    else:
        registro = "Todavía no tiene registros"
    lineas = [
        f"{_nombre_lote(lote)} · {lote.linea}",
        f"Día {i['dia_vida']} · {_n(i['aves_vivas'])} aves vivas",
        f"Mortalidad acumulada: {_n(i['mortalidad_acumulada'], 2)} % ({_n(i['muertes'])} aves)",
    ]
    m = mortalidad.comparar(db, lote, sorted(lote.registros, key=lambda r: r.fecha), organizacion_del_lote(lote))
    if m["disponible"]:
        origen = f"promedio de {m['lotes']} lote(s) cerrado(s) de la granja" if m["lotes"] else f"meta del veterinario, {_n(m['meta_pct'], 1)} % a la saca"
        lineas.append(f"Esperada al día {m['dia']}: {_n(m['esperada_pct'], 2)} % ({origen}) · {_pp(m['diferencia_pp'])}")
    lineas += [
        _linea_peso(lote, _estandar(lote), i["peso_esperado_g"]),
    ]
    if i["fcr_ajustado"]:
        lineas.append(f"Conversión ajustada por mortalidad: {_n(i['fcr_ajustado'], 2)} (común: {_n(i['fcr'], 2)})")
    lineas += [registro, f"Alertas abiertas: {i['alertas_abiertas']}"]
    return "\n".join(lineas)


def _texto_peso(db: Session, lote: Lote) -> str:
    from . import prediccion
    from .logic import dia_vida, indicadores

    i = indicadores(db, lote)
    registros = sorted(lote.registros, key=lambda r: r.fecha)
    est = _estandar(lote)
    lineas = [_nombre_lote(lote), _linea_peso(lote, est, i["peso_esperado_g"])]
    for clave in ("consumo_diario", "fcr"):
        if clave in est:
            f = est[clave]
            decimales = 2 if clave == "fcr" else 0
            lineas.append(f"{f['nombre']}: {_n(f['real'], decimales)}{' ' + f['unidad'] if f['unidad'] else ''} · manual {_n(f['estandar'], decimales)} ({_pct(f['diferencia_pct'])})")
    if "ganancia" in est:
        f = est["ganancia"]
        lineas.append(f"Ganancia diaria ({f['detalle']}): {_n(f['real'], 1)} g · manual {_n(f['estandar'], 1)} g ({_pct(f['diferencia_pct'])})")
    elif i["ganancia_diaria_g"]:
        lineas.append(f"Ganancia diaria: {_n(i['ganancia_diaria_g'], 1)} g")
    p = prediccion.predecir(lote, registros, dia_vida(lote))
    if p and p.get("disponible"):
        lineas.append(f"A la saca (día {p['edad_saca']}, faltan {p['dias_restantes']}): unos {_n(p['peso_g'])} g y {_n(p['aves_finales'])} aves")
        c = p.get("conversion")
        if c:
            manual = f" · manual {_n(c['manual']['fcr_manual'], 2)} ({_pct(c['manual']['diferencia_pct'])})" if c["manual"] else ""
            lineas.append(f"Conversión a la saca: {_n(c['fcr_ajustado'], 2)} ajustada (común: {_n(c['fcr'], 2)}){manual}")
    elif p:
        lineas.append(p["motivo"])
    else:
        lineas.append("La proyección a la saca aparece con al menos 3 registros y un pesaje.")
    return "\n".join(lineas)


def _texto_costos(db: Session, lote: Lote) -> str:
    from . import costos

    c = costos.calcular(db, lote)
    lineas = [_nombre_lote(lote), f"Costo acumulado: S/ {_n(c['total'], 2)}"]
    if c["costo_kg_vivo"] is not None:
        lineas.append(f"Costo por kilo vivo hoy: S/ {_n(c['costo_kg_vivo'], 2)} ({_n(c['kg_vivos'])} kg vivos)")
    else:
        lineas.append(f"Costo por kilo vivo: {c['motivo']}")
    p = c["proyeccion"]
    if p and p["costo_kg"] is not None:
        lineas.append(f"A la saca (día {p['edad_saca']}): S/ {_n(p['costo_kg'], 2)} por kg, S/ {_n(p['costo_total'], 2)} en total")
    if c["faltan"]:
        lineas.append("Para que el costo sea completo falta: " + "; ".join(c["faltan"]) + ".")
    return "\n".join(lineas)


def _texto_alimento(db: Session, lotes: list[Lote]) -> str:
    from . import inventario

    bloques: dict[int, dict] = {}
    sin_bodega = []
    for lote in lotes:
        r = inventario.resumen(db, lote)
        if r is None:
            sin_bodega.append(lote.galpon.nombre)
            continue
        bloque = bloques.setdefault(r["bodega"]["id"], {"r": r, "granja": lote.galpon.granja.nombre, "galpones": []})
        bloque["galpones"].append(lote.galpon.nombre)
    partes = []
    for b in bloques.values():
        r = b["r"]
        lineas = [f"{b['granja']} · {r['bodega']['nombre']} (para {', '.join(b['galpones'])})"]
        if not r["con_movimientos"]:
            lineas.append("Sin ingresos registrados todavía.")
        else:
            lineas.append(f"Quedan {_n(r['sacos'], 1)} sacos ({_n(r['existencias_kg'])} kg)")
            if r["consumo_diario_kg"]:
                lineas.append(f"Consumo: {_n(r['consumo_diario_kg'])} kg al día")
            if r["alcanza_dias"] is not None:
                aviso = " — pide alimento" if r["alcanza_dias"] < r["dias_aviso"] else ""
                lineas.append(f"Alcanza para {_n(r['alcanza_dias'], 1)} días{aviso}")
        partes.append("\n".join(lineas))
    if sin_bodega:
        partes.append(f"Sin bodega asignada: {', '.join(sin_bodega)}.")
    return "\n\n".join(partes)


def _texto_alertas(db: Session, usuario: Usuario) -> str:
    alertas = (
        db.query(Alerta)
        .join(Lote, Alerta.lote_id == Lote.id)
        .join(Galpon, Lote.galpon_id == Galpon.id)
        .join(Granja, Galpon.granja_id == Granja.id)
        .options(joinedload(Alerta.lote).joinedload(Lote.galpon))
        .filter(Granja.organizacion_id == usuario.organizacion_id, Alerta.estado != "ATENDIDA")
        .order_by(Alerta.creada_en.desc())
        .all()
    )
    if not alertas:
        return "No hay alertas abiertas."
    lineas = [f"Alertas abiertas: {len(alertas)}"]
    for a in alertas[:10]:
        lineas.append(f"• {a.lote.galpon.nombre} · {TIPOS.get(a.tipo, a.tipo)}: {a.mensaje}")
    if len(alertas) > 10:
        lineas.append(f"…y {len(alertas) - 10} más en AviSmart.")
    return "\n".join(lineas)
