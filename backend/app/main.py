import hashlib
import ipaddress
import json
import re
import os
import secrets
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from statistics import mean, pstdev

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from . import antispam, baja_cliente, catalogo, correo
from .db import SessionLocal, engine, get_db, preparar_base
from .logic import (
    HORAS_CORRECCION,
    plazo_correccion,
    carencias_activas,
    clave_umbral,
    cerrar_recordatorios_lote,
    cerrar_recordatorios_vacuna,
    dia_vida,
    evaluar_clima,
    evaluar_registro,
    evaluar_vacunas_vencidas,
    fase_del_dia,
    plan_alimento,
    fechas_tratamiento,
    indicadores,
    CURVAS,
    LINEAS,
    normalizar_linea,
    peso_esperado,
    umbral_aves,
    umbral_pct,
)
from .models import (
    Bodega,
    CorreccionRegistro,
    IntentoLogin,
    IntentoRecuperacion,
    AccesoUsuario,
    Alerta,
    CambioAlimento,
    CierreLote,
    Configuracion,
    FaseAlimento,
    Galpon,
    Granja,
    LecturaAmbiental,
    Lote,
    Organizacion,
    RegistroDiario,
    SolicitudContacto,
    Tratamiento,
    Usuario,
    Vacunacion,
)
from . import agenda, demo_diaria, primeros_pasos, alertas_correo, antimicrobianos, balanza, bandeja, bot_telegram, bioseguridad, clima_local, comparativo, costos, estandares, evidencias, exportar, inventario, iot, laboratorio, medicamentos, mortalidad, notifications, oximetria, pesaje, prediccion, protocolos, respaldo, revision_bajas, senasa, sunat, uso, visitas
from .textos import GuiaRemision, NombreEmpresa, NombreEmpresaOpcional, NombreLugar, NombrePersona
from .notifications import estado_telegram, notificar_alertas, probar_telegram
from .security import (
    create_token,
    establecer_clave,
    get_current_user,
    get_ready_user,
    hash_password,
    problema_con_clave_nueva,
    organizacion_de,
    organizacion_suspendida,
    require,
    UsuarioSoporte,
    verify_password,
)
from .seed import asegurar_tratamiento_demo, seed


def _arranque():
    preparar_base()
    db = SessionLocal()
    try:
        if os.getenv("AVISMART_DEMO", "false").lower() in ("1", "true", "si", "sí"):
            seed(db)
            asegurar_tratamiento_demo(db)
        nuevas = evaluar_vacunas_vencidas(db)
        antispam.depurar_pendientes(db)
        db.commit()
        notificar_alertas(db, nuevas)
    finally:
        db.close()


_arranque()

@asynccontextmanager
async def _vida(_: FastAPI):
    # Solo cuando corre el servidor (no al importar el módulo ni en las pruebas): una copia de seguridad por día.
    respaldo.iniciar_programador(engine)
    # Servidor de demostración (AVISMART_DEMO_DIARIA=true): la demostración se rehace sola cada día.
    demo_diaria.iniciar_programador()
    # El bot de Telegram escucha los mensajes del personal (registro del día y consultas).
    bot_telegram.iniciar()
    yield
    bot_telegram.detener()


app = FastAPI(title="AviSmart", lifespan=_vida)
app.include_router(evidencias.router)
app.include_router(revision_bajas.router)
app.include_router(iot.router)
app.include_router(balanza.router)
app.include_router(inventario.router)
app.include_router(costos.router)
app.include_router(comparativo.router)
app.include_router(bandeja.router)
app.include_router(agenda.router)
app.include_router(primeros_pasos.router)
app.include_router(visitas.router)
app.include_router(antimicrobianos.router)
app.include_router(protocolos.router)
app.include_router(laboratorio.router)
app.include_router(bioseguridad.router)
app.include_router(medicamentos.router)
app.include_router(oximetria.router)
app.include_router(alertas_correo.router)
app.include_router(respaldo.router)
app.include_router(uso.router)
app.include_router(exportar.router)
app.include_router(senasa.router)
app.include_router(sunat.router)

# Nombres legibles de los campos para los mensajes de validación.
CAMPOS = {
    "mortalidad": "aves muertas", "alimento_kg": "alimento (kg)", "agua_l": "agua (L)", "peso_muestra_g": "peso por ave (g)",
    "temperatura": "temperatura (°C)", "humedad": "humedad (%)", "fecha": "fecha", "fecha_inicio": "primer día",
    "fecha_programada": "fecha programada", "fecha_cierre": "fecha de faena", "aves_vendidas": "aves vendidas",
    "peso_total_kg": "peso total vendido (kg)", "precio_venta_kg": "precio por kg", "dias_tratamiento": "días de tratamiento",
    "dias_carencia": "días de carencia", "aves_tratadas": "aves tratadas", "cantidad_recibida": "pollitos recibidos",
    "descarte_llegada": "descartados al llegar", "peso_llegada_g": "peso al llegar (g)", "precio_pollito": "precio por pollito",
    "email": "correo", "password": "clave", "clave_nueva": "clave nueva", "nombre": "nombre", "mensaje": "mensaje", "capacidad": "capacidad", "proveedor": "incubadora o proveedor", "guia": "guía", "empresa": "empresa", "productor_nombre": "nombre del productor",
}


def _explicar(error: dict) -> str:
    campo = CAMPOS.get(str(error.get("loc", [""])[-1]), str(error.get("loc", [""])[-1]))
    tipo = error.get("type", "")
    ctx = error.get("ctx") or {}

    def numero(clave_a: str, clave_b: str) -> str:
        valor = ctx.get(clave_a, ctx.get(clave_b))
        return f"{valor:g}" if isinstance(valor, (int, float)) else str(valor)

    if tipo in ("greater_than_equal", "greater_than"):
        return f"«{campo}» debe ser {'mayor o igual a' if tipo.endswith('equal') else 'mayor que'} {numero('ge', 'gt')}"
    if tipo in ("less_than_equal", "less_than"):
        return f"«{campo}» debe ser {'menor o igual a' if tipo.endswith('equal') else 'menor que'} {numero('le', 'lt')}"
    if tipo == "missing":
        return f"Falta completar «{campo}»"
    if tipo == "value_error":
        return str(error.get("msg", "")).removeprefix("Value error, ")
    if tipo in ("string_too_short", "string_too_long"):
        return f"«{campo}» tiene un largo no permitido"
    return f"Revisa el dato de «{campo}»"


@app.exception_handler(RequestValidationError)
async def _validacion(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": ". ".join(_explicar(e) for e in exc.errors()[:3]) + "."})


@app.exception_handler(IntegrityError)
async def _integridad(_: Request, __: IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "Ese dato ya fue registrado o choca con otro existente. Recarga la página y revisa."})


@app.exception_handler(Exception)
async def _inesperado(_: Request, exc: Exception):
    import logging

    logging.getLogger("avismart").exception("Error inesperado: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Ocurrió un error inesperado en el servidor. Intenta de nuevo; si continúa, avisa al soporte."})
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginIn(BaseModel):
    # Topes para que no se pueda enviar texto gigante (la clave se procesa con PBKDF2, que es costoso).
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=1, max_length=128)


class LoteIn(BaseModel):
    galpon_id: int
    linea: str
    fecha_ingreso: date
    proveedor: NombreLugar
    guia: GuiaRemision = ""
    sexo: str = "MIXTO"
    cantidad_recibida: int = Field(gt=0, le=200_000)
    descarte_llegada: int = Field(default=0, ge=0)
    peso_llegada_g: float = Field(ge=25, le=70)
    precio_pollito: float = Field(ge=0, le=10)  # un pollito BB cuesta entre S/ 1,5 y 4
    peso_objetivo_g: int = Field(default=2800, ge=1000, le=5000)
    edad_saca_dias: int = Field(default=42, ge=21, le=70)
    observaciones: str = Field(default="", max_length=1000)
    # Vacunas con las que llegan los pollitos (ya aplicadas en la incubadora).
    vacunas_incubadora: list[str] = Field(default_factory=list, max_length=10)
    adjuntos: list[int] = Field(default_factory=list, max_length=25)  # evidencias subidas como temporales


class RegistroIn(BaseModel):
    fecha: date
    mortalidad: int = Field(ge=0)
    alimento_kg: float = Field(ge=0, le=50_000)
    # Si se anotó en sacos: el sistema lo pasa a kilos con el peso por saco de la bodega del galpón.
    alimento_sacos: float | None = Field(default=None, ge=0, le=1_000)
    agua_l: float = Field(ge=0, le=100_000)
    # Obligatorio todos los días (salvo el día de llegada) para calcular la conversión diaria.
    peso_muestra_g: float | None = Field(default=None, ge=25, le=6_000)
    # Fase de alimento que se dio; si no se indica, la del plan para ese día.
    fase_alimento: str = Field(default="", max_length=30)
    # Evidencias opcionales (bajas, consumo y pesaje) subidas antes como temporales.
    adjuntos: list[int] = Field(default_factory=list, max_length=15)
    descartadas: int = Field(default=0, ge=0)
    horas_luz: float | None = Field(default=None, ge=0, le=24)
    # Pesos individuales de la muestra (g): con ellos se calcula el promedio y la uniformidad.
    pesos_muestra: list[float] = Field(default_factory=list, max_length=200)
    # O bien separados por sexo…
    pesos_machos: list[float] = Field(default_factory=list, max_length=200)
    pesos_hembras: list[float] = Field(default_factory=list, max_length=200)
    # …o pesaje en grupo (días 0 a 21): varias pesadas de N aves juntas.
    grupos: list["GrupoPesaje"] = Field(default_factory=list, max_length=30)
    # …o las pesadas válidas que registró ese día la balanza automática del galpón.
    usar_balanza: bool = False


class GrupoPesaje(BaseModel):
    aves: int = Field(ge=1, le=500)
    kg: float = Field(gt=0, le=1000)


RegistroIn.model_rebuild()


class ClimaIn(BaseModel):
    temperatura: float = Field(ge=-10, le=50)
    humedad: float = Field(ge=0, le=100)
    # Lectura anotada después (por ejemplo, la de la madrugada en la hoja del galpón). Vacío = ahora.
    fecha_hora: datetime | None = None


class VacunaIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    fecha_programada: date
    # El personal registra una vacuna que ya se aplicó sin estar programada: fecha_programada es la de aplicación
    # y queda pendiente solo la conformidad del veterinario.
    ya_aplicada: bool = False
    nota: str = Field(default="", max_length=300)


class TratamientoIn(BaseModel):
    medicamento: str = Field(min_length=2, max_length=120)
    dosis: str = Field(min_length=1, max_length=80)
    via: str
    fecha_inicio: date
    dias_tratamiento: int = Field(ge=1, le=30)
    dias_carencia: int = Field(ge=0, le=60)
    aves_tratadas: int | None = Field(default=None, ge=1)
    # Motivo del tratamiento: opcional para el personal, obligatorio en la receta del veterinario.
    diagnostico: str = Field(default="", max_length=500)


class ValidarIn(BaseModel):
    decision: str
    observacion: str = ""


class AplicarVacunaIn(BaseModel):
    fecha_aplicacion: date
    nota: str = Field(default="", max_length=500)


class UmbralIn(BaseModel):
    # % de las aves vivas que mueren en un día; 0,4 % = 20 aves en un lote de 5000.
    mortalidad_pct: float = Field(ge=0.05, le=5)


class MetaMortalidadIn(BaseModel):
    # % de los pollitos alojados que se espera perder hasta la saca.
    meta_pct: float = Field(ge=1, le=15)


class CierreIn(BaseModel):
    fecha_cierre: date
    aves_vendidas: int = Field(gt=0)
    peso_total_kg: float = Field(gt=0, le=600_000)
    precio_venta_kg: float = Field(gt=0, le=50)
    costo_pollitos: float = Field(ge=0, le=10_000_000)
    costo_alimento: float = Field(ge=0, le=10_000_000)
    costo_sanidad: float = Field(ge=0, le=10_000_000)
    otros_costos: float = Field(default=0, ge=0, le=10_000_000)
    observaciones: str = Field(default="", max_length=1000)
    peso_canal_kg: float | None = Field(default=None, gt=0, le=600_000)
    decomisos_aves: int | None = Field(default=None, ge=0)
    pododermatitis_pct: float | None = Field(default=None, ge=0, le=100)


class CambioClaveIn(BaseModel):
    clave_actual: str
    clave_nueva: str = Field(min_length=10, max_length=128)


class OlvideClaveIn(BaseModel):
    email: str = Field(min_length=3, max_length=160)


class RestablecerClaveIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    clave_nueva: str = Field(min_length=10, max_length=128)


# Login: intentos fallidos permitidos antes de un bloqueo temporal.
FALLOS_POR_CORREO = 5
FALLOS_POR_IP = 20
MINUTOS_BLOQUEO_LOGIN = 15

# "¿Olvidaste tu clave?": vigencia del enlace y límites de pedidos.
MINUTOS_ENLACE_CLAVE = 30
RECUPERACION_POR_CORREO_HORA = 3
RECUPERACION_POR_IP_15_MIN = 5


class UsuarioCrearIn(BaseModel):
    nombre: NombrePersona
    email: str = Field(min_length=5, max_length=160)
    rol: str
    telefono: str = Field(default="", max_length=20)
    correo_alterno: str = Field(default="", max_length=160)


class ContactoCuentaIn(BaseModel):
    telefono: str = Field(default="", max_length=20)
    correo_alterno: str = Field(default="", max_length=160)


class UsuarioEstadoIn(BaseModel):
    activo: bool


class ContactoIn(BaseModel):
    nombre: NombrePersona
    email: str = Field(min_length=5, max_length=160)
    telefono: str = Field(default="", max_length=20)
    empresa: NombreEmpresaOpcional = ""
    pais: str = Field(min_length=2, max_length=80)
    aves: str = Field(default="", max_length=60)
    motivo: str = Field(min_length=2, max_length=40)
    plan: str = Field(default="POR_DEFINIR", max_length=40)
    mensaje: str = Field(min_length=10, max_length=1500)
    sitio_web: str = Field(default="", max_length=200)  # campo trampa: las personas no lo ven
    turnstile_token: str = Field(default="", max_length=4096)


class ConfirmarIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class SolicitudEstadoIn(BaseModel):
    estado: str


class GranjaIn(BaseModel):
    nombre: NombreLugar
    ubicacion: str = Field(default="", max_length=160)
    departamento: str = Field(default="", max_length=60)
    provincia: str = Field(default="", max_length=80)
    distrito: str = Field(default="", max_length=80)
    latitud: float | None = None
    longitud: float | None = None
    registro_senasa: str = Field(default="", max_length=40)


def _registro_senasa(granja: Granja, body: GranjaIn) -> None:
    """Número de registro o autorización de la granja ante SENASA (opcional)."""
    texto = re.sub(r"\s+", " ", body.registro_senasa).strip().upper()
    if texto and not re.fullmatch(r"[A-Z0-9Ñ][A-Z0-9Ñ .°/\-]{2,39}", texto):
        raise HTTPException(status_code=400, detail="El registro SENASA solo lleva letras, números, puntos, guiones o barras")
    granja.registro_senasa = texto or None


def _ubicar_granja(granja: Granja, body: GranjaIn) -> None:
    """Ubigeo + punto del mapa. La ubicación legible se arma con el distrito si no se escribió otra."""
    departamento, provincia, distrito = body.departamento.strip(), body.provincia.strip(), body.distrito.strip()
    ubigeo = [distrito, provincia, departamento]
    if any(ubigeo) and not all(ubigeo):
        raise HTTPException(status_code=400, detail="Elige departamento, provincia y distrito")
    ubicacion = body.ubicacion.strip()
    if not ubicacion and all(ubigeo):
        # "Juliaca, San Román, Puno" (sin repetir cuando el distrito se llama como su provincia).
        partes = [distrito] + [p for p in (provincia, departamento) if p != distrito]
        ubicacion = ", ".join(dict.fromkeys(partes))
    if len(ubicacion) < 2:
        raise HTTPException(status_code=400, detail="Indica dónde está la granja avícola: elige el distrito o escribe la ubicación")
    if (body.latitud is None) != (body.longitud is None):
        raise HTTPException(status_code=400, detail="El punto del mapa está incompleto")
    if body.latitud is not None and not (-18.6 <= body.latitud <= 0.1 and -81.5 <= body.longitud <= -68.5):
        raise HTTPException(status_code=400, detail="El punto del mapa debe estar dentro del Perú")
    granja.ubicacion = ubicacion
    granja.departamento, granja.provincia, granja.distrito = departamento or None, provincia or None, distrito or None
    granja.latitud = round(body.latitud, 6) if body.latitud is not None else None
    granja.longitud = round(body.longitud, 6) if body.longitud is not None else None


class GalponIn(BaseModel):
    # El nombre lo pone el sistema («Galpón 01»…); se acepta por compatibilidad pero no se usa.
    nombre: str = Field(default="", max_length=120)
    capacidad: int = Field(gt=0, le=100_000)


MAX_GALPONES = 10
DIAS_SIN_PESAR = 1  # el peso es obligatorio cada día (el día de llegada no): sin él no hay conversión diaria
DIAS_CLIMA_ATRASADO = 7  # una lectura manual de clima se puede anotar hasta una semana después


def _numero_galpon(nombre: str) -> int | None:
    coincide = re.fullmatch(r"galp[oó]n\s*0*(\d{1,2})", nombre.strip().lower())
    return int(coincide.group(1)) if coincide else None


def _siguiente_galpon(granja: Granja) -> str:
    """Primer número libre de la granja: Galpón 01, Galpón 02… hasta Galpón 10."""
    if len(granja.galpones) >= MAX_GALPONES:
        raise HTTPException(status_code=400, detail=f"Una granja avícola puede tener hasta {MAX_GALPONES} galpones")
    usados = {_numero_galpon(g.nombre) for g in granja.galpones}
    numero = next(n for n in range(1, MAX_GALPONES + 1) if n not in usados)
    return f"Galpón {numero:02d}"


class OrganizacionIn(BaseModel):
    nombre: NombreEmpresa
    productor_nombre: NombrePersona
    productor_email: str = Field(min_length=5, max_length=160)
    productor_telefono: str = Field(default="", max_length=20)
    productor_correo_alterno: str = Field(default="", max_length=160)
    solicitud_id: int | None = None


class OrganizacionEstadoIn(BaseModel):
    estado: str


ROLES_CLIENTE = ("PRODUCTOR", "OPERARIO", "VETERINARIO")
ROLES_PERSONAL = ("PRODUCTOR", "OPERARIO", "VETERINARIO")
cliente = require(*ROLES_CLIENTE)

# Qué cuentas puede crear y gestionar cada rol. El productor es el administrador del cliente; la plataforma, el de
# AviSmart. (El rol heredado ADMIN se retiró: sus cuentas quedan desactivadas, ver db.ensure_schema.)
CREA = {
    "PLATAFORMA": ("PLATAFORMA",),
    "PRODUCTOR": ("OPERARIO", "VETERINARIO"),
}
GESTIONA = {
    "PLATAFORMA": ("PLATAFORMA",),
    "PRODUCTOR": ("OPERARIO", "VETERINARIO"),
}
# Desde la ficha de un cliente, la plataforma gestiona a todo su personal.
# Un cliente tiene un solo productor (el principal, creado con el cliente): solo se agrega personal.
PLATAFORMA_CREA_EN_CLIENTE = ("OPERARIO", "VETERINARIO")
PLATAFORMA_GESTIONA_EN_CLIENTE = ROLES_CLIENTE
# Roles de los que siempre debe quedar al menos una cuenta activa en su ámbito.
ROLES_RESPONSABLES = ("PLATAFORMA", "PRODUCTOR")


def _usuario(u: Usuario) -> dict:
    return {
        "id": u.id,
        "nombre": u.nombre,
        "email": u.email,
        "rol": u.rol,
        "activo": bool(u.activo),
        "debe_cambiar_clave": bool(u.debe_cambiar_clave),
        "soporte": getattr(u, "soporte", False),
        "telefono": getattr(u, "telefono", None),
        "correo_alterno": getattr(u, "correo_alterno", None),
        "organizacion": (
            {"id": u.organizacion.id, "nombre": u.organizacion.nombre} if u.organizacion else None
        ),
    }


def _galpon(g: Galpon) -> dict:
    return {"id": g.id, "nombre": g.nombre, "capacidad": g.capacidad, "granja_id": g.granja_id, "granja": g.granja.nombre, "sensor": iot.estado(g)}


def _granja(g: Granja) -> dict:
    return {
        "id": g.id,
        "nombre": g.nombre,
        "ubicacion": g.ubicacion,
        "departamento": g.departamento,
        "provincia": g.provincia,
        "distrito": g.distrito,
        "latitud": g.latitud,
        "longitud": g.longitud,
        "altitud_m": g.altitud_m,
        "registro_senasa": g.registro_senasa,
        "galpones": [_galpon(x) for x in sorted(g.galpones, key=lambda x: x.id)],
    }


def _origen(db: Session, o: Organizacion) -> dict | None:
    """Quién escribió la solicitud de la que salió el cliente, si no es uno de sus productores."""
    if not o.solicitud_id:
        return None
    solicitud = db.get(SolicitudContacto, o.solicitud_id)
    if solicitud is None:
        return None
    productores = {u.email for u in o.usuarios if u.rol == "PRODUCTOR"}
    if solicitud.email in productores:
        return None
    return {"nombre": solicitud.nombre, "email": solicitud.email, "fecha": solicitud.creada_en.isoformat(timespec="minutes")}


def _organizacion(db: Session, o: Organizacion) -> dict:
    granja_ids = [g.id for g in o.granjas]
    lotes_activos = (
        db.query(Lote).join(Galpon).filter(Galpon.granja_id.in_(granja_ids), Lote.estado == "ACTIVO").count()
        if granja_ids
        else 0
    )
    return {
        "id": o.id,
        "nombre": o.nombre,
        "estado": o.estado,
        "creada_en": o.creada_en.isoformat(timespec="minutes") if o.creada_en else None,
        "solicitud_id": o.solicitud_id,
        "origen": _origen(db, o),
        "usuarios_activos": sum(1 for u in o.usuarios if u.activo),
        "granjas": len(o.granjas),
        "lotes_activos": lotes_activos,
        "responsables": [
            _usuario(u) for u in sorted(o.usuarios, key=lambda u: (u.rol != "PRODUCTOR", u.id)) if u.rol == "PRODUCTOR"
        ],
        "personal": {rol: sum(1 for u in o.usuarios if u.rol == rol and u.activo) for rol in ROLES_PERSONAL},
        "telegram_vinculado": bool(o.telegram_chat_id),
    }


def _cuenta_existente(db: Session, email: str) -> dict | None:
    """Si el correo ya tiene cuenta en AviSmart, a quién pertenece (para no crear un cliente duplicado)."""
    usuario = db.query(Usuario).filter(Usuario.email == email.strip().lower()).first()
    if usuario is None:
        return None
    org = usuario.organizacion
    return {
        "rol": usuario.rol,
        "activo": bool(usuario.activo),
        "organizacion": {"id": org.id, "nombre": org.nombre, "estado": org.estado} if org else None,
    }


def _texto_cuenta_existente(cuenta: dict) -> str:
    org = cuenta["organizacion"]
    if org is None:
        return "Ya existe una cuenta de la plataforma con ese correo"
    suspendido = " (suspendido)" if org["estado"] == "SUSPENDIDA" else ""
    return f"Ese correo ya tiene una cuenta en el cliente «{org['nombre']}»{suspendido}. Usa esa cuenta en lugar de crear otra"


def _solicitud(s: SolicitudContacto, db: Session | None = None) -> dict:
    return {
        "cuenta_existente": _cuenta_existente(db, s.email) if db is not None else None,
        "id": s.id,
        "nombre": s.nombre,
        "email": s.email,
        "telefono": s.telefono,
        "empresa": s.empresa,
        "pais": s.pais,
        "aves": s.aves,
        "motivo": s.motivo,
        "plan": s.plan,
        "mensaje": s.mensaje,
        "estado": s.estado,
        "creada_en": s.creada_en.isoformat(timespec="minutes"),
        "atendida_en": s.atendida_en.isoformat(timespec="minutes") if s.atendida_en else None,
        "verificada_en": s.verificada_en.isoformat(timespec="minutes") if s.verificada_en else None,
        "motivo_sospecha": s.motivo_sospecha,
    }


def _lote(lote: Lote) -> dict:
    return {
        "id": lote.id,
        "linea": lote.linea,
        "fecha_ingreso": lote.fecha_ingreso.isoformat(),
        "poblacion_inicial": lote.poblacion_inicial,
        "peso_objetivo_g": lote.peso_objetivo_g,
        "proveedor": lote.proveedor,
        "guia": lote.guia,
        "sexo": lote.sexo,
        "cantidad_recibida": lote.cantidad_recibida,
        "descarte_llegada": lote.descarte_llegada,
        "peso_llegada_g": lote.peso_llegada_g,
        "precio_pollito": lote.precio_pollito,
        "costo_pollitos": round(lote.precio_pollito * (lote.cantidad_recibida or lote.poblacion_inicial), 2) if lote.precio_pollito is not None else None,
        "edad_saca_dias": lote.edad_saca_dias,
        "observaciones": lote.observaciones,
        "estado": lote.estado,
        "fecha_cierre": lote.fecha_cierre.isoformat() if lote.fecha_cierre else None,
        "dia_vida": dia_vida(lote),
        "galpon_id": lote.galpon_id,
        "galpon": lote.galpon.nombre,
        "granja_id": lote.galpon.granja_id,
        "granja": lote.galpon.granja.nombre,
        "ubicacion": lote.galpon.granja.ubicacion,
    }


def _alerta(a: Alerta) -> dict:
    return {
        "id": a.id,
        "lote_id": a.lote_id,
        "lote": f"{a.lote.linea} · {a.lote.galpon.nombre}",
        "tipo": a.tipo,
        "mensaje": a.mensaje,
        "estado": a.estado,
        "requiere_veterinario": bool(a.requiere_veterinario),
        "observacion": a.observacion,
        "creada_en": a.creada_en.isoformat(timespec="minutes"),
        "fecha_ref": (a.fecha_ref or a.creada_en.date()).isoformat(),
        "notificacion_estado": a.notificacion_estado or "PENDIENTE",
        "notificacion_error": a.notificacion_error or "",
        "notificada_en": a.notificada_en.isoformat(timespec="minutes") if a.notificada_en else None,
        "correo_estado": a.correo_estado or "PENDIENTE",
    }


def _tratamiento(t: Tratamiento) -> dict:
    ultima, libre = fechas_tratamiento(t.fecha_inicio, t.dias_tratamiento, t.dias_carencia)
    hoy = date.today()
    return {
        "id": t.id,
        "lote_id": t.lote_id,
        "medicamento": t.medicamento,
        "dosis": t.dosis,
        "via": t.via,
        "fecha_inicio": t.fecha_inicio.isoformat(),
        "dias_tratamiento": t.dias_tratamiento,
        "dias_carencia": t.dias_carencia,
        "aves_tratadas": t.aves_tratadas,
        "ultima_dosis": ultima.isoformat(),
        "libre_faena": libre.isoformat(),
        # Los observados también cuentan (el medicamento ya se aplicó); los indicados sin iniciar, no.
        "en_carencia": t.estado != "INDICADO" and hoy < libre,
        "dias_restantes": max((libre - hoy).days, 0) if t.estado != "INDICADO" else 0,
        "estado": t.estado,
        "diagnostico": t.diagnostico,
        "observacion_vet": t.observacion_vet or "",
        "indicado": t.indicado_por is not None,
    }


def _vacuna(v: Vacunacion) -> dict:
    return {
        "id": v.id,
        "lote_id": v.lote_id,
        "nombre": v.nombre,
        "fecha_programada": v.fecha_programada.isoformat(),
        "estado": v.estado,
        "observacion": v.observacion,
        "fecha_aplicacion": v.fecha_aplicacion.isoformat() if v.fecha_aplicacion else None,
        "nota_aplicacion": v.nota_aplicacion or "",
    }


def _cierre(c: CierreLote) -> dict:
    return {
        "id": c.id,
        "lote_id": c.lote_id,
        "fecha_cierre": c.fecha_cierre.isoformat(),
        "aves_vendidas": c.aves_vendidas,
        "peso_total_kg": c.peso_total_kg,
        "precio_venta_kg": c.precio_venta_kg,
        "ingreso_total": c.ingreso_total,
        "costo_pollitos": c.costo_pollitos,
        "costo_alimento": c.costo_alimento,
        "costo_sanidad": c.costo_sanidad,
        "otros_costos": c.otros_costos,
        "peso_canal_kg": c.peso_canal_kg,
        "decomisos_aves": c.decomisos_aves,
        "pododermatitis_pct": c.pododermatitis_pct,
        "total_costos": c.total_costos,
        "margen": c.margen,
        "observaciones": c.observaciones,
        "cerrado_por": c.cerrado_por,
        "created_at": c.created_at.isoformat(timespec="minutes"),
    }


def _cargar_lote(db: Session, lote_id: int, usuario: Usuario) -> Lote:
    """Carga el lote solo si pertenece a la organización del usuario; si no, responde 404."""
    lote = (
        db.query(Lote)
        .join(Galpon, Lote.galpon_id == Galpon.id)
        .join(Granja, Galpon.granja_id == Granja.id)
        .options(joinedload(Lote.galpon).joinedload(Galpon.granja))
        .filter(Lote.id == lote_id, Granja.organizacion_id == organizacion_de(usuario))
        .first()
    )
    if lote is None:
        raise HTTPException(status_code=404, detail="Lote no encontrado")
    return lote


@app.get("/api/salud")
def salud():
    return {"ok": True, "nombre": "AviSmart"}


def _proxy_confiable(directa: str | None, confiables: set[str]) -> bool:
    """La conexión viene de un proxy conocido: por nombre/IP exacta o dentro de un rango (172.16.0.0/12),
    para servidores donde el proxy no tiene IP fija (Coolify)."""
    if not directa:
        return False
    if directa in confiables:
        return True
    try:
        ip = ipaddress.ip_address(directa)
    except ValueError:
        return False
    for rango in confiables:
        if "/" in rango:
            try:
                if ip in ipaddress.ip_network(rango, strict=False):
                    return True
            except ValueError:
                continue
    return False


def _ip_cliente(request: Request) -> str | None:
    """IP real del visitante. Solo se confía en X-Forwarded-For si viene de un proxy conocido (Vite/Caddy)."""
    directa = request.client.host if request.client else None
    reenviada = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    confiables = {p.strip() for p in os.getenv("AVISMART_PROXIES_CONFIABLES", "127.0.0.1,::1,localhost").split(",") if p.strip()}
    if reenviada and _proxy_confiable(directa, confiables):
        return reenviada[:64]
    return directa


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@app.get("/api/contacto/config")
def contacto_config():
    return {"turnstile_sitekey": antispam.turnstile_sitekey()}


def _telefono_peru(valor: str) -> str | None:
    """Teléfono opcional: celular peruano de 9 dígitos que empieza con 9 (acepta +51, espacios y guiones)."""
    if any(not (c.isdigit() or c in " +-") for c in valor):
        raise HTTPException(status_code=400, detail="El celular solo puede tener números")
    digitos = "".join(c for c in valor if c.isdigit())
    if not digitos:
        return None
    if len(digitos) == 11 and digitos.startswith("51"):
        digitos = digitos[2:]
    if len(digitos) != 9 or not digitos.startswith("9"):
        raise HTTPException(status_code=400, detail="El celular debe tener 9 dígitos y empezar con 9 (por ejemplo, 987 654 321)")
    return digitos


@app.post("/api/contacto", status_code=201)
def registrar_contacto(body: ContactoIn, request: Request, db: Session = Depends(get_db)):
    ip = _ip_cliente(request)
    antispam.depurar_pendientes(db)

    # 1. Antibots: se verifica en el servidor, nunca solo en el navegador.
    if not antispam.turnstile_valido(body.turnstile_token, ip):
        raise HTTPException(status_code=400, detail="No pudimos verificar que eres una persona. Recarga la página e intenta de nuevo")
    # 2. Formato, correos desechables y dominio real.
    email = body.email.strip().lower()
    problema = antispam.problema_con_correo(email)
    if problema:
        raise HTTPException(status_code=400, detail=problema)
    if body.motivo not in ("DEMO", "COMERCIAL", "SOPORTE", "ALIANZA"):
        raise HTTPException(status_code=400, detail="El motivo no es válido")
    telefono = _telefono_peru(body.telefono)
    # 3. Límites por IP, por correo y globales.
    limite = antispam.limite_superado(db, ip, email)
    if limite:
        raise HTTPException(status_code=429, detail=limite)
    # 4 y 5. Campo trampa y contenido sospechoso: se guarda aparte y no se envía confirmación.
    sospecha = antispam.motivo_sospecha(db, body.nombre, body.mensaje, body.sitio_web)

    token = secrets.token_urlsafe(32)
    solicitud = SolicitudContacto(
        nombre=body.nombre.strip(),
        email=email,
        telefono=telefono,
        empresa=body.empresa.strip(),
        pais=body.pais.strip(),
        aves=body.aves.strip(),
        motivo=body.motivo,
        plan=body.plan.strip() or "POR_DEFINIR",
        mensaje=body.mensaje.strip(),
        estado="SOSPECHOSA" if sospecha else "PENDIENTE",
        motivo_sospecha=sospecha,
        creada_en=datetime.now(),
        ip=ip,
        token_hash=None if sospecha else _hash_token(token),
        token_expira=None if sospecha else datetime.now() + timedelta(hours=antispam.HORAS_PARA_CONFIRMAR),
        confirmacion_enviada=0,
    )
    db.add(solicitud)
    db.flush()

    # 6. Confirmación del correo (con su propio límite para no bombardear a terceros).
    enlace = None
    if not sospecha and not antispam.confirmaciones_agotadas(db, email):
        enlace = correo.enlace_confirmacion(token)
        correo.enviar_confirmacion(email, solicitud.nombre, enlace, antispam.HORAS_PARA_CONFIRMAR)
        solicitud.confirmacion_enviada = 1
    db.commit()

    # La respuesta es la misma para todos: un bot no sabe si fue marcado como sospechoso.
    respuesta = {
        "ok": True,
        "mensaje": "Te enviamos un correo para confirmar tu solicitud",
        "horas_para_confirmar": antispam.HORAS_PARA_CONFIRMAR,
    }
    if enlace and correo.modo_desarrollo() and not correo.smtp_configurado():
        respuesta["enlace_desarrollo"] = enlace
    return respuesta


@app.post("/api/contacto/confirmar")
def confirmar_contacto(body: ConfirmarIn, db: Session = Depends(get_db)):
    solicitud = db.query(SolicitudContacto).filter(SolicitudContacto.token_hash == _hash_token(body.token)).first()
    if solicitud is None:
        raise HTTPException(status_code=400, detail="El enlace no es válido o ya fue usado")
    if solicitud.token_expira is None or solicitud.token_expira < datetime.now():
        raise HTTPException(status_code=400, detail="El enlace venció. Envía la solicitud de nuevo desde la página de contacto")
    solicitud.estado = "NUEVA"
    solicitud.verificada_en = datetime.now()
    solicitud.token_hash = None  # un solo uso
    solicitud.token_expira = None
    db.commit()
    _avisar_solicitud(db, solicitud)
    return {"ok": True, "nombre": solicitud.nombre}


def _avisar_solicitud(db: Session, solicitud: SolicitudContacto) -> None:
    """Avisa al equipo de la plataforma; si falla el aviso, la solicitud igual queda en la bandeja."""
    empresa = solicitud.empresa or solicitud.nombre
    notifications.avisar_plataforma(
        f"AviSmart — Nueva solicitud\n\n{empresa} · {solicitud.nombre}\n{solicitud.email}\n\n«{solicitud.mensaje[:300]}»"
    )
    for cuenta in db.query(Usuario).filter(Usuario.rol == "PLATAFORMA", Usuario.activo == 1).all():
        correo.enviar_aviso_solicitud(cuenta.email, empresa, solicitud.nombre, solicitud.mensaje)


@app.post("/api/auth/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    ip = _ip_cliente(request)
    ahora = datetime.now()
    ventana = ahora - timedelta(minutes=MINUTOS_BLOQUEO_LOGIN)
    db.query(IntentoLogin).filter(IntentoLogin.creado_en < ahora - timedelta(days=1)).delete(synchronize_session=False)
    fallidos = db.query(IntentoLogin).filter(IntentoLogin.creado_en >= ventana)
    por_correo = fallidos.filter(IntentoLogin.email == email).order_by(IntentoLogin.creado_en.asc()).all()
    por_ip = fallidos.filter(IntentoLogin.ip == ip).count() if ip else 0
    if len(por_correo) >= FALLOS_POR_CORREO or por_ip >= FALLOS_POR_IP:
        # Mismo trato exista o no la cuenta: no revela qué correos están registrados.
        desde = por_correo[-FALLOS_POR_CORREO].creado_en if len(por_correo) >= FALLOS_POR_CORREO else ahora
        minutos = max(1, MINUTOS_BLOQUEO_LOGIN - int((ahora - desde).total_seconds() // 60))
        db.commit()
        raise HTTPException(
            status_code=429,
            detail=f"Demasiados intentos fallidos. Espera {minutos} minuto{'s' if minutos != 1 else ''} o usa «¿Olvidaste tu clave?».",
        )
    usuario = db.query(Usuario).filter(Usuario.email == email).first()
    if usuario is None or not usuario.activo or not verify_password(body.password, usuario.password_hash):
        db.add(IntentoLogin(email=email, ip=ip, creado_en=ahora))
        db.commit()
        restantes = FALLOS_POR_CORREO - len(por_correo) - 1
        aviso = f" Te queda{'n' if restantes != 1 else ''} {restantes} intento{'s' if restantes != 1 else ''} antes de un bloqueo temporal." if 0 < restantes <= 2 else ""
        raise HTTPException(status_code=401, detail="Correo o clave incorrectos." + aviso)
    db.query(IntentoLogin).filter(IntentoLogin.email == email).delete(synchronize_session=False)
    if not organizacion_suspendida(usuario):
        _registrar_acceso(db, usuario, "INGRESO", request)
    db.commit()
    if organizacion_suspendida(usuario):
        raise HTTPException(status_code=401, detail="El acceso de tu empresa está suspendido. Comunícate con AviSmart")
    return {"token": create_token(usuario), "usuario": _usuario(usuario)}


@app.get("/api/me")
def me(usuario: Usuario = Depends(get_current_user)):
    return _usuario(usuario)


@app.put("/api/me/contacto")
def editar_mi_contacto(body: ContactoCuentaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(get_ready_user)):
    """Cada persona completa su celular (WhatsApp) y su correo de respaldo."""
    if getattr(usuario, "soporte", False):
        raise HTTPException(status_code=403, detail="En modo soporte no se pueden cambiar los datos de contacto")
    usuario.telefono, usuario.correo_alterno = _contacto_cuenta(body.telefono, body.correo_alterno, usuario.email)
    db.commit()
    return _usuario(usuario)


@app.get("/api/me/accesos")
def mis_accesos(db: Session = Depends(get_db), usuario: Usuario = Depends(get_ready_user)):
    filas = db.query(AccesoUsuario).filter(AccesoUsuario.usuario_id == usuario.id).order_by(AccesoUsuario.fecha.desc()).limit(10).all()
    return [_acceso(a) for a in filas]


EVENTOS_ACCESO = {"INGRESO": "Inicio de sesión", "CAMBIO_CLAVE": "Cambio de clave", "RESTABLECIMIENTO": "Clave restablecida por correo",
                  "SOPORTE": "Entrada en modo soporte"}


def _navegador(agente: str) -> str:
    """Nombre corto del navegador y sistema, a partir del User-Agent."""
    a = agente or ""
    nav = next((n for clave, n in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Brave", "Brave"), ("Chrome/", "Chrome"), ("Firefox/", "Firefox"), ("Safari/", "Safari")) if clave in a), "Otro navegador")
    so = next((n for clave, n in (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows"), ("Mac OS", "macOS"), ("Linux", "Linux")) if clave in a), "")
    return f"{nav} · {so}" if so else nav


def _registrar_acceso(db: Session, usuario: Usuario, evento: str, request: Request, organizacion_id: int | None = None) -> AccesoUsuario:
    ahora = datetime.now()
    db.query(AccesoUsuario).filter(AccesoUsuario.fecha < ahora - timedelta(days=180)).delete(synchronize_session=False)
    acceso = AccesoUsuario(usuario_id=usuario.id, evento=evento, fecha=ahora, ip=_ip_cliente(request), organizacion_id=organizacion_id,
                           navegador=_navegador(request.headers.get("user-agent", ""))[:200])
    db.add(acceso)
    return acceso


def _acceso(a: AccesoUsuario, nombre: str | None = None) -> dict:
    datos = {"fecha": a.fecha.isoformat(timespec="minutes"), "evento": EVENTOS_ACCESO.get(a.evento, a.evento), "ip": a.ip, "navegador": a.navegador}
    if nombre is not None:
        datos["usuario"] = nombre
    return datos


def _contacto_cuenta(telefono: str, correo_alterno: str, email: str) -> tuple[str | None, str | None]:
    numero = _telefono_peru(telefono)
    alterno = correo_alterno.strip().lower()
    if alterno:
        alterno = _validar_email(alterno)
        if alterno == email.lower():
            raise HTTPException(status_code=400, detail="El correo de respaldo debe ser distinto al correo con el que entras")
    return numero, alterno or None


@app.post("/api/auth/cambiar-clave")
def cambiar_clave(
    body: CambioClaveIn,
    request: Request,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_current_user),
):
    if getattr(usuario, "soporte", False):
        raise HTTPException(status_code=403, detail="En modo soporte no se puede cambiar la clave. Sal del modo soporte primero")
    if not verify_password(body.clave_actual, usuario.password_hash):
        raise HTTPException(status_code=400, detail="La clave actual no es correcta")
    if body.clave_actual == body.clave_nueva:
        raise HTTPException(status_code=400, detail="La nueva clave debe ser diferente")
    problema = problema_con_clave_nueva(body.clave_nueva)
    if problema:
        raise HTTPException(status_code=400, detail=problema)
    primera = bool(usuario.debe_cambiar_clave)
    establecer_clave(usuario, body.clave_nueva, temporal=False)
    acceso = _registrar_acceso(db, usuario, "CAMBIO_CLAVE", request)
    db.commit()
    if not primera:  # el cambio de la clave temporal lo hace la propia persona al entrar por primera vez
        correo.enviar_aviso_cambio(usuario.email, usuario.nombre, acceso.fecha.strftime("%d/%m/%Y %H:%M"), acceso.ip)
    # Las demás sesiones se cierran; esta continúa con un token nuevo.
    return {**_usuario(usuario), "token": create_token(usuario)}


@app.post("/api/auth/olvide-clave")
def olvide_clave(body: OlvideClaveIn, request: Request, db: Session = Depends(get_db)):
    """Siempre responde lo mismo, exista o no la cuenta, para no revelar qué correos están registrados."""
    email = body.email.strip().lower()
    ip = _ip_cliente(request)
    ahora = datetime.now()
    intentos = db.query(IntentoRecuperacion)
    if ip and intentos.filter(IntentoRecuperacion.ip == ip, IntentoRecuperacion.creado_en >= ahora - timedelta(minutes=15)).count() >= RECUPERACION_POR_IP_15_MIN:
        raise HTTPException(status_code=429, detail="Hiciste varios pedidos seguidos. Intenta de nuevo en unos minutos")
    por_correo = intentos.filter(IntentoRecuperacion.email == email, IntentoRecuperacion.creado_en >= ahora - timedelta(hours=1)).count()
    db.add(IntentoRecuperacion(email=email, ip=ip, creado_en=ahora))

    respuesta = {
        "ok": True,
        "mensaje": "Si el correo está registrado, te enviamos un enlace para crear una clave nueva",
        "minutos": MINUTOS_ENLACE_CLAVE,
    }
    usuario = db.query(Usuario).filter(Usuario.email == email).first()
    if usuario is None or not usuario.activo or organizacion_suspendida(usuario) or por_correo >= RECUPERACION_POR_CORREO_HORA:
        db.commit()
        return respuesta

    token = secrets.token_urlsafe(32)
    usuario.reset_token_hash = _hash_token(token)  # un enlace nuevo invalida el anterior
    usuario.reset_expira = ahora + timedelta(minutes=MINUTOS_ENLACE_CLAVE)
    db.commit()
    enlace = f"{correo.url_publica()}/restablecer-clave?token={token}"
    correo.enviar_recuperacion(usuario.email, usuario.nombre, enlace, MINUTOS_ENLACE_CLAVE)
    if correo.modo_desarrollo() and not correo.smtp_configurado():
        respuesta["enlace_desarrollo"] = enlace
    return respuesta


@app.post("/api/auth/restablecer-clave")
def restablecer_clave_con_enlace(body: RestablecerClaveIn, request: Request, db: Session = Depends(get_db)):
    usuario = db.query(Usuario).filter(Usuario.reset_token_hash == _hash_token(body.token)).first()
    if usuario is None:
        raise HTTPException(status_code=400, detail="El enlace no es válido o ya fue usado. Pide uno nuevo")
    if usuario.reset_expira is None or usuario.reset_expira < datetime.now():
        raise HTTPException(status_code=400, detail="El enlace venció. Pide uno nuevo")
    if not usuario.activo or organizacion_suspendida(usuario):
        raise HTTPException(status_code=400, detail="Esta cuenta no está habilitada. Comunícate con el productor de tu granja o con AviSmart")
    problema = problema_con_clave_nueva(body.clave_nueva)
    if problema:
        raise HTTPException(status_code=400, detail=problema)
    establecer_clave(usuario, body.clave_nueva, temporal=False)
    acceso = _registrar_acceso(db, usuario, "RESTABLECIMIENTO", request)
    db.commit()
    correo.enviar_aviso_cambio(usuario.email, usuario.nombre, acceso.fecha.strftime("%d/%m/%Y %H:%M"), acceso.ip)
    return {"ok": True, "email": usuario.email}


def _granjas_de(db: Session, org: int) -> list[Granja]:
    return (
        db.query(Granja)
        .options(joinedload(Granja.galpones))
        .filter(Granja.organizacion_id == org)
        .order_by(Granja.id.asc())
        .all()
    )


@app.get("/api/resumen")
def resumen(db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    org = organizacion_de(usuario)
    granjas = _granjas_de(db, org)
    lotes = (
        db.query(Lote)
        .join(Galpon, Lote.galpon_id == Galpon.id)
        .join(Granja, Galpon.granja_id == Granja.id)
        .options(joinedload(Lote.galpon).joinedload(Galpon.granja))
        .filter(Granja.organizacion_id == org)
        .order_by(Lote.id.asc())
        .all()
    )
    granja = granjas[0] if granjas else None
    return {
        "organizacion": {"id": org, "nombre": usuario.organizacion.nombre, "ruc": usuario.organizacion.ruc},
        "granja": {"id": granja.id, "nombre": granja.nombre, "ubicacion": granja.ubicacion} if granja else None,
        "granjas": [_granja(g) for g in granjas],
        "galpones": [_galpon(x) for g in granjas for x in sorted(g.galpones, key=lambda x: x.id)],
        "lotes": [_lote(l) for l in lotes],
        "umbral_mortalidad_pct": umbral_pct(db, org),
        "meta_mortalidad_pct": mortalidad.meta_pct(db, org),
    }


def _cargar_granja(db: Session, granja_id: int, usuario: Usuario) -> Granja:
    granja = db.get(Granja, granja_id)
    if granja is None or granja.organizacion_id != organizacion_de(usuario):
        raise HTTPException(status_code=404, detail="Granja avícola no encontrada")
    return granja


def _cargar_galpon(db: Session, galpon_id: int, usuario: Usuario) -> Galpon:
    galpon = db.get(Galpon, galpon_id)
    if galpon is None or galpon.granja.organizacion_id != organizacion_de(usuario):
        raise HTTPException(status_code=404, detail="Galpón no encontrado")
    return galpon


@app.get("/api/granjas")
def listar_granjas(db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    return [_granja(g) for g in _granjas_de(db, organizacion_de(usuario))]


@app.post("/api/granjas", status_code=201)
def crear_granja(body: GranjaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(require("PRODUCTOR"))):
    granja = Granja(nombre=body.nombre.strip(), organizacion_id=organizacion_de(usuario))
    _ubicar_granja(granja, body)
    _registro_senasa(granja, body)
    db.add(granja)
    db.flush()
    inventario.crear_inicial(db, granja)
    db.commit()
    db.refresh(granja)
    return _granja(granja)


@app.put("/api/granjas/{granja_id}")
def editar_granja(
    granja_id: int,
    body: GranjaIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR")),
):
    granja = _cargar_granja(db, granja_id, usuario)
    granja.nombre = body.nombre.strip()
    _ubicar_granja(granja, body)
    _registro_senasa(granja, body)
    db.commit()
    return _granja(granja)


@app.post("/api/granjas/{granja_id}/galpones", status_code=201)
def crear_galpon(
    granja_id: int,
    body: GalponIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR")),
):
    granja = _cargar_granja(db, granja_id, usuario)
    nombre = _siguiente_galpon(granja)
    galpon = Galpon(
        granja_id=granja.id,
        nombre=nombre,
        capacidad=body.capacidad,
        camara_nombre="Cámara principal",
        camara_modo="SIMULADA",
        camara_activa=1,
    )
    db.add(galpon)
    db.commit()
    db.refresh(galpon)
    return _galpon(galpon)


@app.put("/api/galpones/{galpon_id}")
def editar_galpon(
    galpon_id: int,
    body: GalponIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR")),
):
    galpon = _cargar_galpon(db, galpon_id, usuario)
    # El número del galpón no cambia: solo se edita la capacidad.
    mayor = max((l.poblacion_inicial for l in galpon.lotes if l.estado == "ACTIVO"), default=0)
    if body.capacidad < mayor:
        raise HTTPException(status_code=400, detail=f"Hay un lote activo de {mayor} aves; la capacidad no puede ser menor")
    galpon.capacidad = body.capacidad
    db.commit()
    return _galpon(galpon)


@app.post("/api/lotes")
def crear_lote(
    body: LoteIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR")),
):
    linea = normalizar_linea(body.linea)
    if linea not in LINEAS:
        raise HTTPException(status_code=400, detail="La línea genética tiene que ser " + ", ".join(LINEAS[:-1]) + " o " + LINEAS[-1])
    if body.sexo not in ("MIXTO", "MACHOS", "HEMBRAS"):
        raise HTTPException(status_code=400, detail="El sexo tiene que ser mixto, machos o hembras")
    if body.fecha_ingreso > date.today():
        raise HTTPException(status_code=400, detail="La fecha de ingreso no puede ser futura")
    de_incubadora = {v["nombre"] for v in catalogo.VACUNAS_INCUBADORA}
    if any(v not in de_incubadora for v in body.vacunas_incubadora):
        raise HTTPException(status_code=400, detail="Marca solo vacunas de la lista de la incubadora")
    if body.fecha_ingreso < date.today() - timedelta(days=70):
        raise HTTPException(status_code=400, detail="La fecha de llegada es de hace más de 70 días: un lote de engorde ya habría salido a faena")
    if body.descarte_llegada >= body.cantidad_recibida:
        raise HTTPException(status_code=400, detail="Los descartados deben ser menos que los pollitos recibidos")
    galpon = _cargar_galpon(db, body.galpon_id, usuario)
    ocupado = db.query(Lote).filter(Lote.galpon_id == galpon.id, Lote.estado == "ACTIVO").first()
    if ocupado:
        raise HTTPException(
            status_code=400,
            detail=f"{galpon.nombre} ya tiene un lote activo ({ocupado.linea}, ingreso {ocupado.fecha_ingreso.strftime('%d/%m/%Y')}). Ciérralo antes de abrir otro.",
        )
    poblacion = body.cantidad_recibida - body.descarte_llegada
    if body.cantidad_recibida > galpon.capacidad:
        raise HTTPException(status_code=400, detail=f"Los pollitos recibidos superan la capacidad de {galpon.nombre} ({galpon.capacidad:,} aves)".replace(",", " "))
    lote = Lote(
        galpon_id=body.galpon_id,
        linea=linea,
        fecha_ingreso=body.fecha_ingreso,
        poblacion_inicial=poblacion,
        peso_objetivo_g=body.peso_objetivo_g,
        proveedor=body.proveedor.strip(),
        guia=body.guia.strip(),
        sexo=body.sexo,
        cantidad_recibida=body.cantidad_recibida,
        descarte_llegada=body.descarte_llegada,
        peso_llegada_g=body.peso_llegada_g,
        precio_pollito=body.precio_pollito,
        edad_saca_dias=body.edad_saca_dias,
        observaciones=body.observaciones.strip(),
        estado="ACTIVO",
    )
    db.add(lote)
    db.flush()
    evidencias.vincular(db, lote, body.adjuntos, usuario)
    plan_alimento(db, lote)
    # Ya vienen aplicadas: quedan «aplicadas · por revisar» para la conformidad del veterinario.
    for nombre in dict.fromkeys(body.vacunas_incubadora):
        db.add(
            Vacunacion(
                lote_id=lote.id,
                nombre=nombre,
                fecha_programada=body.fecha_ingreso,
                estado="APLICADA",
                observacion="",
                fecha_aplicacion=body.fecha_ingreso,
                aplicada_por=usuario.id,
                nota_aplicacion=f"Aplicada en la incubadora ({lote.proveedor}).",
            )
        )
    # El plan de vacunación del cliente (lo define el veterinario en Protocolos) queda programado desde el primer día.
    db.flush()
    creadas, _ = protocolos.programar_plan(db, lote, galpon.granja.organizacion_id, None)
    db.commit()
    db.refresh(lote)
    lote = _cargar_lote(db, lote.id, usuario)
    return {**_lote(lote), "vacunas_del_plan": len(creadas)}


def _camara(db: Session, galpon: Galpon, lote: Lote | None = None) -> dict:
    lectura = (
        db.query(LecturaAmbiental)
        .filter(LecturaAmbiental.galpon_id == galpon.id)
        .order_by(LecturaAmbiental.fecha_hora.desc())
        .first()
    )
    return {
        "galpon_id": galpon.id,
        "galpon": galpon.nombre,
        "nombre": galpon.camara_nombre or "Cámara principal",
        "modo": galpon.camara_modo or "SIMULADA",
        "activa": bool(galpon.camara_activa if galpon.camara_activa is not None else 1),
        "sensor": iot.estado(galpon),
        "foto": iot.ultima_foto(db, galpon.id),
        "lote_id": lote.id if lote else None,
        "lote": f"{lote.linea} · día {dia_vida(lote)}" if lote else None,
        "granja": galpon.granja.nombre if galpon.granja else None,
        "ubicacion": galpon.granja.ubicacion if galpon.granja else None,
        "lectura": (
            {
                "temperatura": lectura.temperatura,
                "humedad": lectura.humedad,
                "origen": lectura.origen,
                "fecha_hora": lectura.fecha_hora.isoformat(timespec="minutes"),
            }
            if lectura
            else None
        ),
    }


@app.get("/api/lotes/{lote_id}/panel")
def panel(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    lote = _cargar_lote(db, lote_id, usuario)
    nuevas = evaluar_vacunas_vencidas(db, lote)
    if nuevas:
        db.commit()
        notificar_alertas(db, nuevas)
    data = indicadores(db, lote)
    data["lote"] = _lote(lote)
    data["sensor"] = iot.estado(lote.galpon)
    data["altitud_m"] = lote.galpon.granja.altitud_m
    registros = sorted(lote.registros, key=lambda r: r.fecha)
    data["prediccion"] = prediccion.predecir(lote, registros, dia_vida(lote))
    data["estandar"] = estandares.comparar(lote, registros)
    data["mortalidad"] = mortalidad.comparar(db, lote, registros, organizacion_de(usuario))
    data["bajas_por_causa"] = revision_bajas.bajas_por_causa(db, lote)
    con_muestra = [r for r in registros if r.uniformidad_pct is not None]
    data["uniformidad"] = (
        {"pct": con_muestra[-1].uniformidad_pct, "cv": con_muestra[-1].muestra_cv, "aves": con_muestra[-1].muestra_aves, "fecha": con_muestra[-1].fecha.isoformat()}
        if con_muestra else None
    )
    data["pesaje"] = pesaje.resumen(lote, registros)
    data["balanza"] = balanza.resumen(db, lote) if lote.estado == "ACTIVO" else None
    data["inventario"] = inventario.resumen(db, lote)
    data["agua_medidor_hoy_l"] = iot.agua_de_hoy(db, lote.galpon_id)
    # Umbral en % y su equivalente en aves para las aves vivas de hoy (lo que se muestra en el registro y el panel).
    data["umbral_mortalidad_pct"] = umbral_pct(db, organizacion_de(usuario))
    data["umbral_mortalidad"] = umbral_aves(data["umbral_mortalidad_pct"], data["aves_vivas"])
    data["carencias"] = carencias_activas(db, lote.id)
    fase = fase_del_dia(plan_alimento(db, lote), dia_vida(lote))
    data["alimento_hoy"] = _fase(fase) if fase else None
    data["tratamientos_indicados"] = (
        db.query(Tratamiento).filter(Tratamiento.lote_id == lote.id, Tratamiento.estado == "INDICADO").count()
    )
    db.commit()
    data["vacunas_vencidas"] = [
        {
            "id": v.id,
            "nombre": v.nombre,
            "fecha_programada": v.fecha_programada.isoformat(),
            "dias_atraso": (date.today() - v.fecha_programada).days,
            "estado": v.estado,
        }
        for v in db.query(Vacunacion)
        .filter(
            Vacunacion.lote_id == lote.id,
            Vacunacion.estado.in_(("PENDIENTE", "PROGRAMADA")),
            Vacunacion.fecha_programada <= date.today(),
        )
        .all()
    ]
    return data


@app.get("/api/lotes/{lote_id}/clima-exterior")
def clima_exterior(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    """Clima actual de la zona de la granja y la mínima y máxima de las próximas 24 horas."""
    granja = _cargar_lote(db, lote_id, usuario).galpon.granja
    if granja.latitud is None or granja.longitud is None:
        return {"disponible": False, "motivo": "Marca la ubicación de la granja en el mapa para ver el clima de la zona."}
    clima = clima_local.consultar(granja.latitud, granja.longitud)
    if clima is None:
        return {"disponible": False, "motivo": "No se pudo consultar el clima de la zona en este momento."}
    if clima.get("altitud_m") is not None and granja.altitud_m != clima["altitud_m"]:
        granja.altitud_m = clima["altitud_m"]
        db.commit()
    return {"disponible": True, "ubicacion": granja.ubicacion, "latitud": granja.latitud, "longitud": granja.longitud, **clima}


@app.get("/api/lotes/{lote_id}/camara")
def camara_lote(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    lote = _cargar_lote(db, lote_id, usuario)
    return _camara(db, lote.galpon, lote)


def _revisar_cantidades(mortalidad: int, descartadas: int, alimento_kg: float, agua_l: float, vivas: int) -> None:
    """Reglas de un registro diario (al guardarlo y al corregirlo)."""
    if mortalidad > vivas:
        raise HTTPException(status_code=400, detail=f"Las aves muertas ({mortalidad}) superan las aves vivas del lote ({vivas})")
    # Topes de sentido común: un pollo de engorde no come más de ~350 g ni bebe más de ~800 mL al día.
    if alimento_kg > vivas * 0.35 + 1:
        raise HTTPException(status_code=400, detail=f"{alimento_kg:g} kg de alimento para {vivas} aves son más de 350 g por ave al día. Revisa el dato")
    if agua_l > vivas * 0.8 + 1:
        raise HTTPException(status_code=400, detail=f"{agua_l:g} L de agua para {vivas} aves son más de 800 mL por ave al día. Revisa el dato")
    if descartadas > mortalidad:
        raise HTTPException(status_code=400, detail="Las aves sacrificadas no pueden ser más que las bajas del día")


def _revisar_peso(lote: Lote, fecha: date, peso: float) -> None:
    edad = (fecha - lote.fecha_ingreso).days
    esperado = peso_esperado(edad, lote.linea)
    if not esperado * 0.4 <= peso <= esperado * 2:
        raise HTTPException(
            status_code=400,
            detail=f"Un peso promedio de {peso:g} g no es posible para un pollo de {edad} días (la curva {lote.linea} espera cerca de {esperado:.0f} g). Revisa el dato",
        )


@app.post("/api/lotes/{lote_id}/registros")
def crear_registro(
    lote_id: int,
    body: RegistroIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR", "OPERARIO")),
):
    lote = _cargar_lote(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if body.fecha < lote.fecha_ingreso or body.fecha > date.today():
        raise HTTPException(status_code=400, detail="La fecha queda fuera del lote")
    existe = (
        db.query(RegistroDiario)
        .filter(RegistroDiario.lote_id == lote.id, RegistroDiario.fecha == body.fecha)
        .first()
    )
    if existe:
        raise HTTPException(status_code=400, detail="Ya hay un registro para esa fecha")
    muertes = sum(r.mortalidad for r in lote.registros)
    vivas = lote.poblacion_inicial - muertes
    bodega = inventario.bodega_del_galpon(db, lote.galpon)
    if body.alimento_sacos is not None:
        if bodega is None:
            raise HTTPException(status_code=400, detail="La granja no tiene una bodega con el peso por saco: anota el alimento en kilos")
        body.alimento_kg = round(body.alimento_sacos * bodega.kg_por_saco, 1)
    _revisar_cantidades(body.mortalidad, body.descartadas, body.alimento_kg, body.agua_l, vivas)
    edad = (body.fecha - lote.fecha_ingreso).days
    if body.usar_balanza:
        if body.pesos_muestra or body.pesos_machos or body.pesos_hembras or body.grupos:
            raise HTTPException(status_code=400, detail="Usa los pesos de la balanza o los anotados a mano, no los dos")
        validas, _, _ = balanza.pesos_del_dia(db, lote, body.fecha)
        if len(validas) < balanza.MIN_VALIDAS:
            raise HTTPException(status_code=400, detail="La balanza todavía no tiene 5 pesadas válidas de ese día")
        muestra = pesaje.armar_muestra(balanza.muestra(validas), [], [], [])
        muestra["guardar"]["origen"] = "BALANZA"
    else:
        muestra = pesaje.armar_muestra(body.pesos_muestra, body.pesos_machos, body.pesos_hembras, [(g.aves, g.kg) for g in body.grupos])
    peso_revisar = muestra["promedio"] if muestra else body.peso_muestra_g
    if peso_revisar is None:
        # Sin peso solo el día de llegada: la conversión diaria necesita el pesaje de cada día.
        pesados = [r.fecha for r in lote.registros if r.peso_muestra_g and r.fecha <= body.fecha]
        desde = (body.fecha - max(pesados, default=lote.fecha_ingreso)).days
        if desde >= DIAS_SIN_PESAR:
            raise HTTPException(
                status_code=400,
                detail="Falta el peso promedio de la muestra: el pesaje es diario y con él se calcula la conversión del día",
            )
    else:
        _revisar_peso(lote, body.fecha, peso_revisar)

    # 0 = ese día no se pesó (la columna no admite vacío en las bases ya creadas).
    peso_muestra = (muestra["promedio"] if muestra else body.peso_muestra_g) or 0
    fase = body.fase_alimento.strip()
    if fase and fase not in catalogo.NOMBRES_FASE:
        raise HTTPException(status_code=400, detail="El tipo de alimento no es válido")
    if not fase:
        # Solo lectura: sin plan guardado se usa el plan base del catálogo.
        guardadas = db.query(FaseAlimento).filter(FaseAlimento.lote_id == lote.id).order_by(FaseAlimento.dia_desde).all()
        if guardadas:
            planificada = fase_del_dia(guardadas, edad)
            fase = planificada.nombre if planificada else None
        else:
            fase = next((f["nombre"] for f in catalogo.FASES_ALIMENTO if f["dia_desde"] <= edad <= f["dia_hasta"]), None)

    registro = RegistroDiario(
        lote_id=lote.id,
        usuario_id=usuario.id,
        fecha=body.fecha,
        mortalidad=body.mortalidad,
        alimento_kg=body.alimento_kg,
        alimento_sacos=body.alimento_sacos,
        bodega_id=bodega.id if bodega else None,
        agua_l=body.agua_l,
        peso_muestra_g=peso_muestra,
        fase_alimento=fase,
        descartadas=body.descartadas,
        horas_luz=body.horas_luz,
        muestra_aves=muestra["aves"] if muestra else None,
        muestra_cv=muestra["cv"] if muestra else None,
        uniformidad_pct=muestra["uniformidad"] if muestra else None,
        muestra_pesos=json.dumps(muestra["guardar"]) if muestra else None,
        creado_en=datetime.now(),
    )
    db.add(registro)
    try:
        db.flush()
    except IntegrityError:
        # Dos envíos casi simultáneos del mismo día: el índice único detiene el segundo.
        db.rollback()
        raise HTTPException(status_code=400, detail="Ya hay un registro para esa fecha")
    evidencias.vincular_registro(db, lote, registro.id, body.adjuntos, usuario)
    nuevas = evaluar_registro(db, lote, registro)
    previos = sorted([r for r in lote.registros if r.id != registro.id] + [registro], key=lambda r: r.fecha)
    nuevas += pesaje.evaluar(db, lote, registro, [r for r in previos if r.fecha <= registro.fecha])
    db.flush()
    nuevas += inventario.evaluar(db, lote, date.today())
    db.commit()
    notificar_alertas(db, nuevas)
    return {"ok": True, "alertas": [_alerta(a) for a in nuevas]}


# Campos que se pueden corregir, con su nombre para el historial.
CAMPOS_CORREGIBLES = {
    "mortalidad": "Bajas", "descartadas": "Sacrificadas", "alimento_kg": "Alimento (kg)", "alimento_sacos": "Alimento (sacos)",
    "agua_l": "Agua (L)", "peso_muestra_g": "Peso (g)",
}


class CorreccionIn(BaseModel):
    mortalidad: int | None = Field(default=None, ge=0)
    descartadas: int | None = Field(default=None, ge=0)
    alimento_kg: float | None = Field(default=None, ge=0, le=50_000)
    alimento_sacos: float | None = Field(default=None, ge=0, le=1_000)
    agua_l: float | None = Field(default=None, ge=0, le=100_000)
    peso_muestra_g: float | None = Field(default=None, ge=25, le=6_000)
    motivo: str = Field(default="", max_length=300)


def _correccion(c: CorreccionRegistro, usuarios: dict) -> dict:
    autor = usuarios.get(c.usuario_id)
    return {
        "id": c.id,
        "creada_en": c.creada_en.isoformat(timespec="minutes"),
        "usuario": autor.nombre if autor else "—",
        "rol": autor.rol if autor else None,
        "motivo": c.motivo,
        "fuera_de_plazo": bool(c.fuera_de_plazo),
        "cambios": [{"campo": campo, "nombre": CAMPOS_CORREGIBLES.get(campo, campo), "antes": v[0], "despues": v[1]}
                    for campo, v in json.loads(c.cambios).items()],
    }


@app.put("/api/registros/{registro_id}")
def corregir_registro(
    registro_id: int,
    body: CorreccionIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR", "OPERARIO")),
):
    """Corrige un registro ya guardado. Dentro de las 24 h lo corrige quien registra; después, solo el productor y con
    motivo. Cada corrección queda en el historial (qué cambió, antes y después, quién y cuándo)."""
    registro = db.get(RegistroDiario, registro_id)
    if registro is None:
        raise HTTPException(status_code=404, detail="Registro no encontrado")
    lote = _cargar_lote(db, registro.lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote está cerrado: sus registros ya forman parte del cierre")
    motivo = body.motivo.strip()
    fuera_de_plazo = datetime.now() > plazo_correccion(registro)
    if fuera_de_plazo:
        if usuario.rol != "PRODUCTOR":
            raise HTTPException(status_code=403, detail=f"Pasaron {HORAS_CORRECCION} horas desde que se guardó: la corrección la hace el productor, con su motivo")
        if len(motivo) < 5:
            raise HTTPException(status_code=400, detail=f"Pasadas las {HORAS_CORRECCION} horas, escribe el motivo de la corrección")

    nuevos = {campo: getattr(registro, campo) for campo in CAMPOS_CORREGIBLES}
    for campo in ("mortalidad", "descartadas", "agua_l"):
        if getattr(body, campo) is not None:
            nuevos[campo] = getattr(body, campo)
    if body.alimento_sacos is not None:
        bodega = db.get(Bodega, registro.bodega_id) if registro.bodega_id else inventario.bodega_del_galpon(db, lote.galpon)
        if bodega is None:
            raise HTTPException(status_code=400, detail="La granja no tiene una bodega con el peso por saco: anota el alimento en kilos")
        nuevos["alimento_sacos"] = body.alimento_sacos
        nuevos["alimento_kg"] = round(body.alimento_sacos * bodega.kg_por_saco, 1)
    elif body.alimento_kg is not None and body.alimento_kg != registro.alimento_kg:
        nuevos["alimento_kg"] = body.alimento_kg
        nuevos["alimento_sacos"] = None  # se anotó en kilos
    if body.peso_muestra_g is not None and body.peso_muestra_g != (registro.peso_muestra_g or None):
        if registro.muestra_pesos:
            raise HTTPException(status_code=400, detail=f"El peso de ese día sale de la muestra de {registro.muestra_aves} aves: no se cambia a mano")
        _revisar_peso(lote, registro.fecha, body.peso_muestra_g)
        nuevos["peso_muestra_g"] = body.peso_muestra_g

    # (el peso 0 es «no se pesó»: en el historial va vacío)
    cambios = {campo: [getattr(registro, campo) or (None if campo == "peso_muestra_g" else getattr(registro, campo)), valor]
               for campo, valor in nuevos.items() if getattr(registro, campo) != valor}
    if not cambios:
        raise HTTPException(status_code=400, detail="No hay cambios que guardar")
    vivas = lote.poblacion_inicial - sum(r.mortalidad for r in lote.registros if r.id != registro.id)
    _revisar_cantidades(nuevos["mortalidad"], nuevos["descartadas"], nuevos["alimento_kg"], nuevos["agua_l"], vivas)

    for campo, (_, valor) in cambios.items():
        setattr(registro, campo, valor)
    correccion = CorreccionRegistro(
        registro_id=registro.id, lote_id=lote.id, usuario_id=usuario.id, creada_en=datetime.now(),
        cambios=json.dumps(cambios), motivo=motivo, fuera_de_plazo=int(fuera_de_plazo),
    )
    db.add(correccion)
    db.flush()
    # Con los valores nuevos pueden corresponder alertas que antes no (las que ya existen no se repiten).
    nuevas = evaluar_registro(db, lote, registro)
    if "peso_muestra_g" in cambios:
        previos = sorted(lote.registros, key=lambda r: r.fecha)
        nuevas += pesaje.evaluar(db, lote, registro, [r for r in previos if r.fecha <= registro.fecha])
    nuevas += inventario.evaluar(db, lote, date.today())
    db.commit()
    notificar_alertas(db, nuevas)
    return {"ok": True, "correccion": _correccion(correccion, {usuario.id: usuario}), "alertas": [_alerta(a) for a in nuevas]}


@app.get("/api/registros/{registro_id}/correcciones")
def correcciones_registro(
    registro_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR", "OPERARIO", "VETERINARIO")),
):
    registro = db.get(RegistroDiario, registro_id)
    if registro is None:
        raise HTTPException(status_code=404, detail="Registro no encontrado")
    _cargar_lote(db, registro.lote_id, usuario)
    filas = db.query(CorreccionRegistro).filter(CorreccionRegistro.registro_id == registro.id).order_by(CorreccionRegistro.id.desc()).all()
    usuarios = {u.id: u for u in db.query(Usuario).filter(Usuario.id.in_({c.usuario_id for c in filas} or {0}))}
    return {
        "registro_id": registro.id,
        "fecha": registro.fecha.isoformat(),
        "plazo_hasta": plazo_correccion(registro).isoformat(timespec="minutes"),
        "correcciones": [_correccion(c, usuarios) for c in filas],
    }


@app.post("/api/lotes/{lote_id}/clima")
def crear_clima(
    lote_id: int,
    body: ClimaIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR", "OPERARIO")),
):
    lote = _cargar_lote(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    granja = lote.galpon.granja
    ahora = datetime.now().replace(second=0, microsecond=0)
    cuando = body.fecha_hora.replace(second=0, microsecond=0, tzinfo=None) if body.fecha_hora else ahora
    if cuando > ahora + timedelta(minutes=5):
        raise HTTPException(status_code=400, detail="La hora de la lectura no puede ser futura")
    if cuando.date() < lote.fecha_ingreso or cuando < ahora - timedelta(days=DIAS_CLIMA_ATRASADO):
        raise HTTPException(status_code=400, detail=f"La lectura debe ser de los últimos {DIAS_CLIMA_ATRASADO} días y desde el ingreso del lote")
    # El clima de la zona solo se compara si la lectura es de ahora (el de hace horas ya no es el actual).
    exterior = clima_local.consultar(granja.latitud, granja.longitud) if ahora - cuando <= timedelta(hours=1) else None
    lectura = LecturaAmbiental(
        galpon_id=lote.galpon_id,
        fecha_hora=cuando,
        temperatura=body.temperatura,
        humedad=body.humedad,
        origen="MANUAL",
        temp_exterior=exterior["temperatura"] if exterior else None,
        humedad_exterior=exterior["humedad"] if exterior else None,
    )
    db.add(lectura)
    db.flush()
    nuevas = evaluar_clima(db, lote, lectura)
    db.commit()
    notificar_alertas(db, nuevas)
    return {
        "ok": True,
        "lectura": {"temperatura": lectura.temperatura, "humedad": lectura.humedad,
                    "temp_exterior": lectura.temp_exterior, "humedad_exterior": lectura.humedad_exterior},
        "alertas": [_alerta(a) for a in nuevas],
    }


@app.get("/api/lotes/{lote_id}/sanidad")
def sanidad(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    _cargar_lote(db, lote_id, usuario)
    vacunas = (
        db.query(Vacunacion)
        .filter(Vacunacion.lote_id == lote_id)
        .order_by(Vacunacion.fecha_programada.asc())
        .all()
    )
    tratamientos = (
        db.query(Tratamiento)
        .filter(Tratamiento.lote_id == lote_id)
        .order_by(Tratamiento.fecha_inicio.desc())
        .all()
    )
    return {"vacunas": [_vacuna(v) for v in vacunas], "tratamientos": [_tratamiento(t) for t in tratamientos]}


@app.get("/api/catalogo/lotes")
def catalogo_lotes(_: Usuario = Depends(cliente)):
    """Líneas genéticas con su curva de peso y las incubadoras sugeridas, para abrir un lote."""
    return {
        "lineas": [{"nombre": nombre, "curva": [list(p) for p in puntos]} for nombre, puntos in CURVAS.items()],
        "incubadoras": catalogo.INCUBADORAS,
        "vacunas_incubadora": catalogo.VACUNAS_INCUBADORA,
    }


@app.get("/api/catalogo/sanidad")
def catalogo_sanidad(_: Usuario = Depends(cliente)):
    return {"vacunas": catalogo.VACUNAS, "medicamentos": catalogo.MEDICAMENTOS}


@app.post("/api/lotes/{lote_id}/sanidad")
def crear_vacuna(
    lote_id: int,
    body: VacunaIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR", "OPERARIO", "VETERINARIO")),
):
    """El personal propone la fecha (la aprueba el veterinario); si la programa el veterinario, ya queda aprobada."""
    lote = _cargar_lote(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if catalogo.vacuna(body.nombre.strip()) is None:
        raise HTTPException(status_code=400, detail="Elige una vacuna del catálogo")
    if not lote.fecha_ingreso <= body.fecha_programada <= lote.fecha_ingreso + timedelta(days=70):
        raise HTTPException(status_code=400, detail="La fecha programada debe caer dentro de la campaña: desde el ingreso del lote hasta 70 días después")
    if body.ya_aplicada:
        if usuario.rol == "VETERINARIO":
            raise HTTPException(status_code=400, detail="La aplicación la registra el productor o el operario")
        if body.fecha_programada > date.today():
            raise HTTPException(status_code=400, detail="La fecha de aplicación no puede ser futura")
        vacuna = Vacunacion(
            lote_id=lote.id, nombre=body.nombre.strip(), fecha_programada=body.fecha_programada, estado="APLICADA",
            observacion="Aplicada sin programación previa.", aprobada_por=None, validado_por=None,
            fecha_aplicacion=body.fecha_programada, aplicada_por=usuario.id, nota_aplicacion=body.nota.strip(),
        )
        db.add(vacuna)
        db.commit()
        db.refresh(vacuna)
        return _vacuna(vacuna)
    vacuna = Vacunacion(
        lote_id=lote.id,
        nombre=body.nombre.strip(),
        fecha_programada=body.fecha_programada,
        estado="PROGRAMADA" if usuario.rol == "VETERINARIO" else "PENDIENTE",
        observacion="Programada por el veterinario." if usuario.rol == "VETERINARIO" else "",
        aprobada_por=usuario.id if usuario.rol == "VETERINARIO" else None,
        validado_por=None,
    )
    db.add(vacuna)
    db.commit()
    db.refresh(vacuna)
    return _vacuna(vacuna)


VIAS = ("Agua de bebida", "Alimento", "Inyección")


@app.post("/api/lotes/{lote_id}/tratamientos")
def crear_tratamiento(
    lote_id: int,
    body: TratamientoIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR", "OPERARIO")),
):
    lote = _cargar_lote(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    _validar_medicamento(body, lote)
    if body.fecha_inicio > date.today():
        raise HTTPException(status_code=400, detail="Registra el tratamiento cuando empiece a aplicarse: la fecha de inicio no puede ser futura")
    vivas = indicadores(db, lote)["aves_vivas"]
    if body.aves_tratadas and body.aves_tratadas > vivas:
        raise HTTPException(status_code=400, detail=f"Las aves tratadas ({body.aves_tratadas}) superan las aves vivas del lote ({vivas})")
    tratamiento = Tratamiento(
        lote_id=lote.id,
        medicamento=body.medicamento.strip(),
        dosis=body.dosis.strip(),
        via=body.via,
        fecha_inicio=body.fecha_inicio,
        dias_tratamiento=body.dias_tratamiento,
        dias_carencia=body.dias_carencia,
        aves_tratadas=body.aves_tratadas,
        estado="PENDIENTE",
        # Motivo que anota el personal (opcional); el veterinario escribe su observación aparte al validarlo.
        diagnostico=body.diagnostico.strip(),
        validado_por=None,
    )
    db.add(tratamiento)
    db.commit()
    db.refresh(tratamiento)
    return _tratamiento(tratamiento)


class IndicarTratamientoIn(TratamientoIn):
    diagnostico: str = Field(min_length=5, max_length=500)


class IniciarTratamientoIn(BaseModel):
    fecha_inicio: date


def _validar_medicamento(body: TratamientoIn, lote: Lote) -> dict:
    producto = catalogo.medicamento(body.medicamento.strip())
    if producto is None:
        raise HTTPException(status_code=400, detail="Elige un medicamento del catálogo")
    if body.dosis.strip() not in producto["dosis"]:
        raise HTTPException(status_code=400, detail="La dosis no corresponde a ese medicamento")
    if body.via not in producto["vias"]:
        raise HTTPException(status_code=400, detail="La vía no corresponde a ese medicamento")
    if body.fecha_inicio < lote.fecha_ingreso:
        raise HTTPException(status_code=400, detail="El tratamiento no puede empezar antes del ingreso del lote")
    return producto


@app.post("/api/lotes/{lote_id}/tratamientos/indicar")
def indicar_tratamiento(
    lote_id: int,
    body: IndicarTratamientoIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("VETERINARIO")),
):
    """Receta del veterinario: el productor o el operario la inician y la suministran."""
    lote = _cargar_lote(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    _validar_medicamento(body, lote)
    if not date.today() <= body.fecha_inicio <= date.today() + timedelta(days=7):
        raise HTTPException(status_code=400, detail="La fecha prevista de inicio debe ser de hoy a 7 días")
    vivas = indicadores(db, lote)["aves_vivas"]
    if body.aves_tratadas and body.aves_tratadas > vivas:
        raise HTTPException(status_code=400, detail=f"Las aves tratadas ({body.aves_tratadas}) superan las aves vivas del lote ({vivas})")
    tratamiento = Tratamiento(
        lote_id=lote.id,
        medicamento=body.medicamento.strip(),
        dosis=body.dosis.strip(),
        via=body.via,
        fecha_inicio=body.fecha_inicio,
        dias_tratamiento=body.dias_tratamiento,
        dias_carencia=body.dias_carencia,
        aves_tratadas=body.aves_tratadas,
        estado="INDICADO",
        diagnostico=body.diagnostico.strip(),
        validado_por=usuario.id,
        indicado_por=usuario.id,
    )
    db.add(tratamiento)
    db.flush()
    aves = f"{body.aves_tratadas} aves" if body.aves_tratadas else "todo el lote"
    aviso = Alerta(
        lote_id=lote.id,
        tipo="RECORDATORIO",
        mensaje=(
            f"El veterinario indicó {tratamiento.medicamento} ({tratamiento.dosis}, {tratamiento.via.lower()}) por "
            f"{tratamiento.dias_tratamiento} días para {aves}, desde el {body.fecha_inicio.strftime('%d/%m/%Y')}. "
            "Inícialo en Vacunas y tratamientos."
        ),
        estado="NUEVA",
        requiere_veterinario=0,
        observacion="",
        creada_en=datetime.now(),
        tratamiento_id=tratamiento.id,
    )
    db.add(aviso)
    db.commit()
    notificar_alertas(db, [aviso])
    return _tratamiento(tratamiento)


@app.post("/api/tratamientos/{tratamiento_id}/iniciar")
def iniciar_tratamiento(
    tratamiento_id: int,
    body: IniciarTratamientoIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR", "OPERARIO")),
):
    """El personal registra que empezó a dar el tratamiento indicado: desde ahí corre la carencia."""
    tratamiento = db.get(Tratamiento, tratamiento_id)
    if tratamiento is None:
        raise HTTPException(status_code=404, detail="Tratamiento no encontrado")
    lote = _cargar_lote(db, tratamiento.lote_id, usuario)
    if tratamiento.estado != "INDICADO":
        raise HTTPException(status_code=400, detail="Este tratamiento ya se inició")
    if body.fecha_inicio > date.today() or body.fecha_inicio < lote.fecha_ingreso:
        raise HTTPException(status_code=400, detail="La fecha de inicio debe ser de hoy o anterior, dentro del lote")
    tratamiento.fecha_inicio = body.fecha_inicio
    tratamiento.estado = "VALIDADA"  # ya cuenta con la indicación del veterinario
    tratamiento.iniciado_por = usuario.id
    for aviso in db.query(Alerta).filter(Alerta.tratamiento_id == tratamiento.id, Alerta.estado != "ATENDIDA"):
        aviso.estado = "ATENDIDA"
        aviso.observacion = f"Tratamiento iniciado el {body.fecha_inicio.strftime('%d/%m/%Y')}."
        aviso.atendida_por = usuario.id
    db.commit()
    return _tratamiento(tratamiento)


def _fase(f: FaseAlimento) -> dict:
    return {"nombre": f.nombre, "dia_desde": f.dia_desde, "dia_hasta": f.dia_hasta, "presentacion": f.presentacion, "producto": f.producto}


def _alimentacion(db: Session, lote: Lote) -> dict:
    fases = plan_alimento(db, lote)
    actual = fase_del_dia(fases, dia_vida(lote))
    cambios = db.query(CambioAlimento).filter(CambioAlimento.lote_id == lote.id).order_by(CambioAlimento.fecha.desc()).all()
    ids = {c.usuario_id for c in cambios if c.usuario_id} or {0}
    nombres = {u.id: u.nombre for u in db.query(Usuario).filter(Usuario.id.in_(ids))}
    return {
        "dia_vida": dia_vida(lote),
        "fases": [_fase(f) for f in fases],
        "fase_actual": actual.nombre if actual else None,
        "cambios": [
            {"fecha": c.fecha.isoformat(timespec="minutes"), "usuario": nombres.get(c.usuario_id, "—"), "motivo": c.motivo, "detalle": c.detalle}
            for c in cambios
        ],
        "catalogo": {"fases": catalogo.FASES_ALIMENTO, "nombres": catalogo.NOMBRES_FASE, "presentaciones": catalogo.PRESENTACIONES},
    }


@app.get("/api/lotes/{lote_id}/alimentacion")
def ver_alimentacion(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    lote = _cargar_lote(db, lote_id, usuario)
    datos = _alimentacion(db, lote)
    db.commit()  # guarda el plan base si el lote aún no lo tenía
    return datos


class FaseIn(BaseModel):
    nombre: str
    dia_desde: int = Field(ge=0, le=70)
    dia_hasta: int = Field(ge=0, le=70)
    presentacion: str = Field(default="", max_length=40)
    producto: str = Field(default="", max_length=120)


class PlanAlimentoIn(BaseModel):
    fases: list[FaseIn] = Field(min_length=1, max_length=6)
    motivo: str = Field(min_length=5, max_length=500)


@app.put("/api/lotes/{lote_id}/alimentacion")
def variar_alimentacion(
    lote_id: int,
    body: PlanAlimentoIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("VETERINARIO")),
):
    """El veterinario varía el plan: fases, días o producto. Queda en el historial con su motivo."""
    lote = _cargar_lote(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    fases = sorted(body.fases, key=lambda f: f.dia_desde)
    esperado = 0
    for fase in fases:
        if fase.nombre not in catalogo.NOMBRES_FASE:
            raise HTTPException(status_code=400, detail=f"«{fase.nombre}» no es una fase de alimento válida")
        if fase.dia_desde != esperado or fase.dia_hasta < fase.dia_desde:
            raise HTTPException(status_code=400, detail="Las fases deben ir seguidas, sin huecos ni cruces, empezando en el día 0")
        esperado = fase.dia_hasta + 1
    if fases[-1].dia_hasta < 42:
        raise HTTPException(status_code=400, detail="El plan debe cubrir al menos hasta el día 42")
    antes = plan_alimento(db, lote)
    detalle_antes = "; ".join(f"{f.nombre} {f.dia_desde}-{f.dia_hasta}" for f in antes)
    for fase in antes:
        db.delete(fase)
    db.flush()
    db.add_all(
        FaseAlimento(lote_id=lote.id, nombre=f.nombre, dia_desde=f.dia_desde, dia_hasta=f.dia_hasta,
                     presentacion=f.presentacion.strip(), producto=f.producto.strip())
        for f in fases
    )
    detalle = "; ".join(f"{f.nombre} {f.dia_desde}-{f.dia_hasta}" + (f" ({f.producto.strip()})" if f.producto.strip() else "") for f in fases)
    db.add(CambioAlimento(lote_id=lote.id, usuario_id=usuario.id, fecha=datetime.now(), motivo=body.motivo.strip(),
                          detalle=f"Antes: {detalle_antes}. Ahora: {detalle}."))
    db.commit()
    return _alimentacion(db, lote)


@app.post("/api/tratamientos/{tratamiento_id}/validar")
def validar_tratamiento(
    tratamiento_id: int,
    body: ValidarIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("VETERINARIO")),
):
    if body.decision not in ("VALIDADA", "OBSERVADA"):
        raise HTTPException(status_code=400, detail="La decisión no es válida")
    tratamiento = db.get(Tratamiento, tratamiento_id)
    if tratamiento is None:
        raise HTTPException(status_code=404, detail="Tratamiento no encontrado")
    _cargar_lote(db, tratamiento.lote_id, usuario)
    if tratamiento.estado != "PENDIENTE":
        raise HTTPException(status_code=400, detail="Este tratamiento ya fue revisado")
    tratamiento.estado = body.decision
    tratamiento.observacion_vet = body.observacion.strip()
    tratamiento.validado_por = usuario.id
    db.commit()
    return _tratamiento(tratamiento)


@app.post("/api/vacunas/{vacuna_id}/validar")
def validar_vacuna(
    vacuna_id: int,
    body: ValidarIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("VETERINARIO")),
):
    if body.decision not in ("VALIDADA", "OBSERVADA"):
        raise HTTPException(status_code=400, detail="La decisión no es válida")
    vacuna = db.get(Vacunacion, vacuna_id)
    if vacuna is None:
        raise HTTPException(status_code=404, detail="Vacuna no encontrada")
    _cargar_lote(db, vacuna.lote_id, usuario)
    nota = body.observacion.strip()
    if vacuna.estado == "PENDIENTE":
        # Primera revisión: el calendario (la fecha propuesta).
        vacuna.estado = "PROGRAMADA" if body.decision == "VALIDADA" else "OBSERVADA"
        vacuna.aprobada_por = usuario.id
        motivo = "Fecha aprobada por el veterinario." if body.decision == "VALIDADA" else "Vacuna observada por el veterinario."
    elif vacuna.estado == "APLICADA":
        # Segunda revisión: la aplicación registrada en el galpón.
        vacuna.estado = body.decision
        vacuna.validado_por = usuario.id
        motivo = "Aplicación revisada por el veterinario."
    else:
        raise HTTPException(status_code=400, detail="Esta vacuna no tiene una revisión pendiente")
    if nota:
        vacuna.observacion = nota
    cerrar_recordatorios_vacuna(db, vacuna, motivo)
    db.commit()
    return _vacuna(vacuna)


@app.post("/api/vacunas/{vacuna_id}/aplicar")
def aplicar_vacuna(
    vacuna_id: int,
    body: AplicarVacunaIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR", "OPERARIO")),
):
    vacuna = db.get(Vacunacion, vacuna_id)
    if vacuna is None:
        raise HTTPException(status_code=404, detail="Vacuna no encontrada")
    lote = _cargar_lote(db, vacuna.lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if vacuna.estado == "PENDIENTE":
        raise HTTPException(status_code=400, detail="La fecha de esta vacuna aún no fue aprobada por el veterinario")
    if vacuna.estado != "PROGRAMADA":
        raise HTTPException(status_code=400, detail="Esta vacuna ya tiene la aplicación registrada o fue observada")
    if body.fecha_aplicacion < lote.fecha_ingreso or body.fecha_aplicacion > date.today():
        raise HTTPException(status_code=400, detail="La fecha de aplicación debe estar entre el ingreso del lote y hoy")
    vacuna.estado = "APLICADA"
    vacuna.fecha_aplicacion = body.fecha_aplicacion
    vacuna.aplicada_por = usuario.id
    vacuna.nota_aplicacion = body.nota.strip()
    cerrar_recordatorios_vacuna(db, vacuna, "Aplicación registrada en el galpón.")
    db.commit()
    return _vacuna(vacuna)


@app.get("/api/alertas")
def listar_alertas(db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    org = organizacion_de(usuario)
    nuevas = evaluar_vacunas_vencidas(db, organizacion_id=org)
    if nuevas:
        db.commit()
        notificar_alertas(db, nuevas)
    alertas = (
        db.query(Alerta)
        .join(Lote, Alerta.lote_id == Lote.id)
        .join(Galpon, Lote.galpon_id == Galpon.id)
        .join(Granja, Galpon.granja_id == Granja.id)
        .options(joinedload(Alerta.lote).joinedload(Lote.galpon))
        .filter(Granja.organizacion_id == org)
        .order_by(Alerta.creada_en.desc())
        .all()
    )
    return [_alerta(a) for a in alertas]


@app.post("/api/alertas/{alerta_id}/atender")
def atender_alerta(
    alerta_id: int,
    body: ValidarIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(cliente),
):
    alerta = (
        db.query(Alerta)
        .options(joinedload(Alerta.lote).joinedload(Lote.galpon))
        .filter(Alerta.id == alerta_id)
        .first()
    )
    if alerta is None:
        raise HTTPException(status_code=404, detail="Alerta no encontrada")
    _cargar_lote(db, alerta.lote_id, usuario)
    if alerta.requiere_veterinario and usuario.rol != "VETERINARIO":
        raise HTTPException(status_code=403, detail="Esta alerta la revisa el médico veterinario")
    if not alerta.requiere_veterinario and usuario.rol != "PRODUCTOR":
        raise HTTPException(status_code=403, detail="Esta alerta la atiende el productor")
    if body.decision not in ("ATENDIDA", "VISTA"):
        raise HTTPException(status_code=400, detail="La decisión no es válida")
    alerta.estado = body.decision
    alerta.observacion = body.observacion.strip()
    alerta.atendida_por = usuario.id
    db.commit()
    return _alerta(alerta)


def _usuarios_del_ambito(db: Session, actual: Usuario):
    """PLATAFORMA ve solo las cuentas de plataforma; el PRODUCTOR, las de su organización (productores, operarios y
    veterinarios)."""
    consulta = db.query(Usuario)
    if actual.rol == "PLATAFORMA":
        return consulta.filter(Usuario.organizacion_id.is_(None), Usuario.rol == "PLATAFORMA")
    consulta = consulta.filter(Usuario.organizacion_id == organizacion_de(actual))
    if actual.rol == "PRODUCTOR":
        consulta = consulta.filter(Usuario.rol.in_(ROLES_PERSONAL))
    return consulta


def _usuario_del_ambito(db: Session, actual: Usuario, usuario_id: int) -> Usuario:
    usuario = _usuarios_del_ambito(db, actual).filter(Usuario.id == usuario_id).first()
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return usuario


def _validar_email(email: str) -> str:
    email = email.strip().lower()
    # Sin tildes ni ñ: los proveedores de correo no las aceptan en la dirección.
    if not re.fullmatch(r"[a-z0-9._%+\-]+@[a-z0-9\-]+(\.[a-z0-9\-]+)*\.[a-z]{2,}", email):
        raise HTTPException(status_code=400, detail="El correo no es válido. Revisa que no tenga espacios, tildes ni ñ")
    return email


def _nueva_cuenta(db: Session, nombre: str, email: str, rol: str, organizacion_id: int | None, revelar: bool = True) -> tuple[Usuario, str]:
    """`revelar`: solo la plataforma puede saber a qué cliente pertenece un correo ya usado."""
    email = _validar_email(email)
    existente = _cuenta_existente(db, email)
    if existente:
        org = existente["organizacion"]
        if revelar:
            detalle = _texto_cuenta_existente(existente)
        elif org and org["id"] == organizacion_id:
            detalle = "Ese correo ya tiene una cuenta en tu equipo"
        else:
            detalle = "Ese correo ya está registrado en AviSmart. Usa otro correo"
        raise HTTPException(status_code=400, detail=detalle)
    clave_temporal = secrets.token_urlsafe(10)
    usuario = Usuario(
        nombre=nombre.strip(),
        email=email,
        password_hash=hash_password(clave_temporal),
        rol=rol,
        activo=1,
        debe_cambiar_clave=1,
        organizacion_id=organizacion_id,
    )
    db.add(usuario)
    return usuario, clave_temporal


def _alta(db: Session, body: UsuarioCrearIn, organizacion_id: int | None, permitidos: tuple[str, ...], revelar: bool = True) -> dict:
    if body.rol not in permitidos:
        raise HTTPException(status_code=400, detail="No puede crear cuentas con ese rol")
    usuario, clave_temporal = _nueva_cuenta(db, body.nombre, body.email, body.rol, organizacion_id, revelar)
    usuario.telefono, usuario.correo_alterno = _contacto_cuenta(body.telefono, body.correo_alterno, usuario.email)
    db.commit()
    db.refresh(usuario)
    enviado = correo.enviar_acceso(usuario.email, usuario.nombre, clave_temporal, usuario.organizacion.nombre if usuario.organizacion else None)
    return {"usuario": _usuario(usuario), "clave_temporal": clave_temporal, "correo_enviado": enviado}


def _verificar_gestion(usuario: Usuario, permitidos: tuple[str, ...]) -> None:
    if usuario.rol not in permitidos:
        raise HTTPException(status_code=403, detail="No puede gestionar esa cuenta")


def _restablecer(db: Session, usuario: Usuario, permitidos: tuple[str, ...]) -> dict:
    _verificar_gestion(usuario, permitidos)
    clave_temporal = secrets.token_urlsafe(10)
    establecer_clave(usuario, clave_temporal, temporal=True)
    db.commit()
    enviado = correo.enviar_acceso(usuario.email, usuario.nombre, clave_temporal, restablecida=True)
    return {"usuario": _usuario(usuario), "clave_temporal": clave_temporal, "correo_enviado": enviado}


def _cambiar_estado(db: Session, usuario: Usuario, activo: bool, actual: Usuario, ambito, permitidos: tuple[str, ...]) -> dict:
    _verificar_gestion(usuario, permitidos)
    if usuario.id == actual.id and not activo:
        raise HTTPException(status_code=400, detail="No puede desactivar su propia cuenta")
    if usuario.rol in ROLES_RESPONSABLES and usuario.activo and not activo:
        activos = ambito.filter(Usuario.rol == usuario.rol, Usuario.activo == 1).count()
        if activos <= 1:
            nombre = {"PLATAFORMA": "Propietario de la plataforma", "PRODUCTOR": "Productor"}[usuario.rol]
            raise HTTPException(status_code=400, detail=f"Debe quedar al menos un {nombre} activo")
    usuario.activo = 1 if activo else 0
    db.commit()
    return _usuario(usuario)


gestor = require("PRODUCTOR", "PLATAFORMA")


@app.get("/api/usuarios")
def usuarios(db: Session = Depends(get_db), actual: Usuario = Depends(gestor)):
    return [_usuario(u) for u in _usuarios_del_ambito(db, actual).order_by(Usuario.id).all()]


@app.post("/api/usuarios")
def crear_usuario(body: UsuarioCrearIn, db: Session = Depends(get_db), actual: Usuario = Depends(gestor)):
    organizacion_id = None if actual.rol == "PLATAFORMA" else organizacion_de(actual)
    return _alta(db, body, organizacion_id, CREA[actual.rol], revelar=actual.rol == "PLATAFORMA")


@app.post("/api/usuarios/{usuario_id}/restablecer-clave")
def restablecer_clave(usuario_id: int, db: Session = Depends(get_db), actual: Usuario = Depends(gestor)):
    return _restablecer(db, _usuario_del_ambito(db, actual, usuario_id), GESTIONA[actual.rol])


@app.patch("/api/usuarios/{usuario_id}/estado")
def cambiar_estado_usuario(
    usuario_id: int,
    body: UsuarioEstadoIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(gestor),
):
    usuario = _usuario_del_ambito(db, actual, usuario_id)
    return _cambiar_estado(db, usuario, body.activo, actual, _usuarios_del_ambito(db, actual), GESTIONA[actual.rol])


@app.put("/api/umbral")
def guardar_umbral(
    body: UmbralIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(require("VETERINARIO")),
):
    clave = clave_umbral(organizacion_de(actual))
    valor = str(round(body.mortalidad_pct, 2))
    row = db.get(Configuracion, clave)
    if row is None:
        row = Configuracion(clave=clave, valor=valor)
        db.add(row)
    else:
        row.valor = valor
    db.commit()
    return {"mortalidad_pct": float(valor)}


@app.put("/api/meta-mortalidad")
def guardar_meta_mortalidad(
    body: MetaMortalidadIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(require("VETERINARIO")),
):
    """Mortalidad a la saca que se espera mientras la granja no tenga lotes cerrados para comparar."""
    clave = mortalidad.clave_meta(organizacion_de(actual))
    valor = str(round(body.meta_pct, 1))
    row = db.get(Configuracion, clave)
    if row is None:
        db.add(Configuracion(clave=clave, valor=valor))
    else:
        row.valor = valor
    db.commit()
    return {"meta_pct": float(valor)}


@app.get("/api/notificaciones/estado")
def estado_notificaciones(_: Usuario = Depends(require("PLATAFORMA"))):
    return estado_telegram()


@app.post("/api/notificaciones/probar")
def probar_notificaciones(_: Usuario = Depends(require("PLATAFORMA"))):
    if not estado_telegram()["configurado"]:
        raise HTTPException(status_code=400, detail="El canal de Telegram de la plataforma no está conectado")
    ok, error = probar_telegram()
    if not ok:
        raise HTTPException(status_code=502, detail=f"Telegram no pudo enviar el mensaje: {error}")
    return {"ok": True, "mensaje": "Mensaje de prueba enviado"}


# ---------------------------------------------------------------------------
# Telegram del cliente: cada organización vincula su propio chat.
# ---------------------------------------------------------------------------

gestor_cliente = require("PRODUCTOR")


def _mi_organizacion(db: Session, usuario: Usuario) -> Organizacion:
    return db.get(Organizacion, organizacion_de(usuario))


@app.get("/api/organizacion/telegram")
def telegram_estado(db: Session = Depends(get_db), usuario: Usuario = Depends(gestor_cliente)):
    return notifications.estado_organizacion(_mi_organizacion(db, usuario))


@app.post("/api/organizacion/telegram/vincular")
def telegram_vincular(db: Session = Depends(get_db), usuario: Usuario = Depends(gestor_cliente)):
    if not notifications.bot_configurado():
        raise HTTPException(status_code=400, detail="Las alertas por Telegram aún no están activas para tu cuenta. Escríbenos desde Soporte y las activamos")
    datos = notifications.generar_codigo(_mi_organizacion(db, usuario))
    db.commit()
    return datos


@app.post("/api/organizacion/telegram/verificar")
def telegram_verificar(db: Session = Depends(get_db), usuario: Usuario = Depends(gestor_cliente)):
    organizacion = _mi_organizacion(db, usuario)
    ok, mensaje = notifications.verificar_codigo(organizacion)
    db.commit()
    if not ok:
        raise HTTPException(status_code=400, detail=mensaje)
    return notifications.estado_organizacion(organizacion)


@app.post("/api/organizacion/telegram/probar")
def telegram_probar(db: Session = Depends(get_db), usuario: Usuario = Depends(gestor_cliente)):
    organizacion = _mi_organizacion(db, usuario)
    if not organizacion.telegram_chat_id:
        raise HTTPException(status_code=400, detail="Primero vincula un chat de Telegram")
    ok, error = notifications.probar_organizacion(organizacion)
    if not ok:
        raise HTTPException(status_code=502, detail=f"Telegram no pudo enviar el mensaje: {error}")
    return {"ok": True}


@app.delete("/api/organizacion/telegram")
def telegram_desvincular(db: Session = Depends(get_db), usuario: Usuario = Depends(gestor_cliente)):
    organizacion = _mi_organizacion(db, usuario)
    organizacion.telegram_chat_id = None
    organizacion.telegram_chat_nombre = None
    organizacion.telegram_vinculado_en = None
    db.commit()
    return notifications.estado_organizacion(organizacion)


# ---------------------------------------------------------------------------
# Mi Telegram: cada persona vincula su chat privado para registrar y consultar por el bot.
# ---------------------------------------------------------------------------

persona_cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")


def _cuenta_propia(usuario: Usuario) -> Usuario:
    if getattr(usuario, "soporte", False):
        raise HTTPException(status_code=400, detail="En modo soporte no se vincula Telegram: cada persona lo hace desde su cuenta")
    return usuario


@app.get("/api/mi-telegram")
def mi_telegram(usuario: Usuario = Depends(persona_cliente)):
    return bot_telegram.estado_usuario(usuario)


@app.post("/api/mi-telegram/vincular")
def mi_telegram_vincular(db: Session = Depends(get_db), usuario: Usuario = Depends(persona_cliente)):
    _cuenta_propia(usuario)
    if not notifications.bot_configurado():
        raise HTTPException(status_code=400, detail="El asistente por Telegram aún no está activo para tu cuenta. Escríbenos desde Soporte y lo activamos")
    datos = bot_telegram.generar_codigo(usuario)
    db.commit()
    return datos


@app.post("/api/mi-telegram/verificar")
def mi_telegram_verificar(db: Session = Depends(get_db), usuario: Usuario = Depends(persona_cliente)):
    _cuenta_propia(usuario)
    db.refresh(usuario)
    if not bot_telegram.verificar_usuario(db, usuario):
        raise HTTPException(status_code=400, detail="Todavía no recibimos el código en Telegram. Ábrelo con el enlace y pulsa Iniciar")
    return bot_telegram.estado_usuario(usuario)


@app.delete("/api/mi-telegram")
def mi_telegram_desvincular(db: Session = Depends(get_db), usuario: Usuario = Depends(persona_cliente)):
    _cuenta_propia(usuario)
    bot_telegram.desvincular(usuario)
    db.commit()
    return bot_telegram.estado_usuario(usuario)


# ---------------------------------------------------------------------------
# Plataforma: solo el propietario de AviSmart (rol PLATAFORMA).
# ---------------------------------------------------------------------------

plataforma = require("PLATAFORMA")


@app.get("/api/plataforma/solicitudes")
def solicitudes_plataforma(db: Session = Depends(get_db), _: Usuario = Depends(plataforma)):
    antispam.depurar_pendientes(db)
    db.commit()
    # Las que no confirmaron su correo no llegan a la bandeja.
    solicitudes = (
        db.query(SolicitudContacto)
        .filter(SolicitudContacto.estado != "PENDIENTE")
        .order_by(SolicitudContacto.creada_en.desc())
        .all()
    )
    return [_solicitud(s, db) for s in solicitudes]


@app.patch("/api/plataforma/solicitudes/{solicitud_id}")
def actualizar_solicitud(
    solicitud_id: int,
    body: SolicitudEstadoIn,
    db: Session = Depends(get_db),
    _: Usuario = Depends(plataforma),
):
    if body.estado not in ("NUEVA", "CONTACTADA", "DESCARTADA"):
        raise HTTPException(status_code=400, detail="El estado no es válido")
    solicitud = db.get(SolicitudContacto, solicitud_id)
    if solicitud is None or solicitud.estado == "PENDIENTE":
        raise HTTPException(status_code=404, detail="Solicitud no encontrada")
    solicitud.estado = body.estado
    solicitud.atendida_en = datetime.now() if body.estado != "NUEVA" else None
    db.commit()
    return _solicitud(solicitud, db)


def _cargar_organizacion(db: Session, organizacion_id: int) -> Organizacion:
    organizacion = db.get(Organizacion, organizacion_id)
    if organizacion is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return organizacion


@app.get("/api/plataforma/organizaciones")
def listar_organizaciones(db: Session = Depends(get_db), _: Usuario = Depends(plataforma)):
    return [_organizacion(db, o) for o in db.query(Organizacion).order_by(Organizacion.id.asc()).all()]


@app.post("/api/plataforma/organizaciones", status_code=201)
def crear_organizacion(body: OrganizacionIn, db: Session = Depends(get_db), _: Usuario = Depends(plataforma)):
    solicitud = None
    if body.solicitud_id is not None:
        solicitud = db.get(SolicitudContacto, body.solicitud_id)
        if solicitud is None:
            raise HTTPException(status_code=404, detail="Solicitud no encontrada")
        if solicitud.estado == "CLIENTE":
            raise HTTPException(status_code=400, detail="Esa solicitud ya se convirtió en cliente")
    organizacion = Organizacion(
        nombre=body.nombre.strip(),
        estado="ACTIVA",
        creada_en=datetime.now(),
        solicitud_id=solicitud.id if solicitud else None,
    )
    db.add(organizacion)
    db.flush()
    usuario, clave_temporal = _nueva_cuenta(db, body.productor_nombre, body.productor_email, "PRODUCTOR", organizacion.id)
    usuario.telefono, usuario.correo_alterno = _contacto_cuenta(
        body.productor_telefono or (solicitud.telefono if solicitud and solicitud.telefono else ""), body.productor_correo_alterno, usuario.email
    )
    if solicitud is not None:
        solicitud.estado = "CLIENTE"
        solicitud.atendida_en = datetime.now()
    db.commit()
    db.refresh(organizacion)
    # Los datos de acceso le llegan al productor por correo; la plataforma también ve la clave una vez.
    enviado = correo.enviar_acceso(usuario.email, usuario.nombre, clave_temporal, organizacion.nombre)
    return {"organizacion": _organizacion(db, organizacion), "usuario": _usuario(usuario), "clave_temporal": clave_temporal, "correo_enviado": enviado}


@app.get("/api/plataforma/organizaciones/{organizacion_id}/accesos")
def accesos_cliente(organizacion_id: int, db: Session = Depends(get_db), _: Usuario = Depends(plataforma)):
    """Últimos ingresos y cambios de clave del personal del cliente, y las entradas en modo soporte."""
    organizacion = _cargar_organizacion(db, organizacion_id)
    nombres = {u.id: u.nombre for u in organizacion.usuarios}
    nombres.update({u.id: f"{u.nombre} (AviSmart)" for u in db.query(Usuario).filter(Usuario.rol == "PLATAFORMA")})
    filas = (
        db.query(AccesoUsuario)
        .filter(or_(
            AccesoUsuario.usuario_id.in_([u.id for u in organizacion.usuarios] or [0]),
            and_(AccesoUsuario.evento == "SOPORTE", AccesoUsuario.organizacion_id == organizacion.id),
        ))
        .order_by(AccesoUsuario.fecha.desc())
        .limit(30)
        .all()
    )
    return [_acceso(a, nombres.get(a.usuario_id, "—")) for a in filas]


@app.patch("/api/plataforma/organizaciones/{organizacion_id}")
def cambiar_estado_organizacion(
    organizacion_id: int,
    body: OrganizacionEstadoIn,
    db: Session = Depends(get_db),
    _: Usuario = Depends(plataforma),
):
    if body.estado not in ("ACTIVA", "SUSPENDIDA"):
        raise HTTPException(status_code=400, detail="El estado no es válido")
    organizacion = _cargar_organizacion(db, organizacion_id)
    organizacion.estado = body.estado
    db.commit()
    return _organizacion(db, organizacion)


@app.post("/api/plataforma/organizaciones/{organizacion_id}/soporte")
def entrar_soporte(organizacion_id: int, request: Request, db: Session = Depends(get_db), actual: Usuario = Depends(plataforma)):
    """Abre el sistema del cliente con los permisos de su productor, para configurarlo o ayudarlo."""
    organizacion = _cargar_organizacion(db, organizacion_id)
    # RN-21: cada entrada queda en el historial de accesos del cliente.
    _registrar_acceso(db, actual, "SOPORTE", request, organizacion.id)
    db.commit()
    return {"token": create_token(actual, soporte_org=organizacion.id), "usuario": _usuario(UsuarioSoporte(actual, organizacion))}


class EliminarClienteIn(BaseModel):
    confirmacion: str = Field(max_length=160)


@app.post("/api/plataforma/organizaciones/{organizacion_id}/eliminar")
def eliminar_organizacion(
    organizacion_id: int,
    body: EliminarClienteIn,
    db: Session = Depends(get_db),
    _: Usuario = Depends(plataforma),
):
    """Borra el cliente para siempre, después de respaldar la base y exportar sus datos."""
    organizacion = _cargar_organizacion(db, organizacion_id)
    if organizacion.estado != "SUSPENDIDA":
        raise HTTPException(status_code=400, detail="Primero suspende al cliente; solo un cliente suspendido se puede eliminar")
    if body.confirmacion.strip().casefold() != organizacion.nombre.strip().casefold():
        raise HTTPException(status_code=400, detail=f"Para confirmar, escribe exactamente el nombre del cliente: {organizacion.nombre}")
    return baja_cliente.eliminar(db, organizacion)


def _personal_de(db: Session, organizacion_id: int):
    return db.query(Usuario).filter(Usuario.organizacion_id == organizacion_id)


def _persona_del_cliente(db: Session, organizacion_id: int, usuario_id: int) -> Usuario:
    usuario = _personal_de(db, organizacion_id).filter(Usuario.id == usuario_id).first()
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return usuario


@app.get("/api/plataforma/organizaciones/{organizacion_id}")
def ver_organizacion(organizacion_id: int, db: Session = Depends(get_db), _: Usuario = Depends(plataforma)):
    return _organizacion(db, _cargar_organizacion(db, organizacion_id))


@app.get("/api/plataforma/organizaciones/{organizacion_id}/usuarios")
def personal_cliente(organizacion_id: int, db: Session = Depends(get_db), _: Usuario = Depends(plataforma)):
    _cargar_organizacion(db, organizacion_id)
    return [_usuario(u) for u in _personal_de(db, organizacion_id).order_by(Usuario.id).all()]


@app.post("/api/plataforma/organizaciones/{organizacion_id}/usuarios")
def alta_personal_cliente(
    organizacion_id: int,
    body: UsuarioCrearIn,
    db: Session = Depends(get_db),
    _: Usuario = Depends(plataforma),
):
    _cargar_organizacion(db, organizacion_id)
    return _alta(db, body, organizacion_id, PLATAFORMA_CREA_EN_CLIENTE)


@app.post("/api/plataforma/organizaciones/{organizacion_id}/usuarios/{usuario_id}/restablecer-clave")
def restablecer_personal_cliente(
    organizacion_id: int,
    usuario_id: int,
    db: Session = Depends(get_db),
    _: Usuario = Depends(plataforma),
):
    return _restablecer(db, _persona_del_cliente(db, organizacion_id, usuario_id), PLATAFORMA_GESTIONA_EN_CLIENTE)


@app.patch("/api/plataforma/organizaciones/{organizacion_id}/usuarios/{usuario_id}/estado")
def estado_personal_cliente(
    organizacion_id: int,
    usuario_id: int,
    body: UsuarioEstadoIn,
    db: Session = Depends(get_db),
    actual: Usuario = Depends(plataforma),
):
    usuario = _persona_del_cliente(db, organizacion_id, usuario_id)
    return _cambiar_estado(db, usuario, body.activo, actual, _personal_de(db, organizacion_id), PLATAFORMA_GESTIONA_EN_CLIENTE)


@app.post("/api/lotes/{lote_id}/cerrar")
def cerrar_lote(
    lote_id: int,
    body: CierreIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR")),
):
    lote = _cargar_lote(db, lote_id, usuario)
    if lote.estado != "ACTIVO" or lote.cierre is not None:
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if body.fecha_cierre < lote.fecha_ingreso or body.fecha_cierre > date.today():
        raise HTTPException(status_code=400, detail="La fecha de cierre queda fuera del lote")

    registros = db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id).order_by(RegistroDiario.fecha.desc()).all()
    if not registros:
        raise HTTPException(status_code=400, detail="El lote no tiene registros diarios: registra al menos un día de bajas, consumo y pesaje antes de cerrarlo")
    if body.fecha_cierre < registros[0].fecha:
        raise HTTPException(
            status_code=400,
            detail=f"Hay registros diarios hasta el {registros[0].fecha.strftime('%d/%m/%Y')}: la fecha de faena no puede ser anterior",
        )
    promedio = body.peso_total_kg * 1000 / body.aves_vendidas
    if not 500 <= promedio <= 6000:
        raise HTTPException(
            status_code=400,
            detail=f"Con {body.peso_total_kg:g} kg y {body.aves_vendidas} aves, el peso promedio sería {promedio:,.0f} g por ave. Revisa el peso total o las aves vendidas",
        )

    # La carencia se compara con la fecha de faena, no con la de hoy.
    carencias = carencias_activas(db, lote.id, body.fecha_cierre)
    if carencias:
        fecha_libre = date.fromisoformat(max(item["libre_faena"] for item in carencias))
        medicamentos = ", ".join(sorted({item["medicamento"] for item in carencias}))
        raise HTTPException(
            status_code=400,
            detail=(
                f"La fecha de faena ({body.fecha_cierre.strftime('%d/%m/%Y')}) cae dentro de la carencia de {medicamentos}. "
                f"El lote queda libre para faena desde el {fecha_libre.strftime('%d/%m/%Y')}."
            ),
        )

    datos = indicadores(db, lote)
    if body.aves_vendidas > datos["aves_vivas"]:
        raise HTTPException(status_code=400, detail="Las aves vendidas superan las aves vivas")

    if body.peso_canal_kg is not None and body.peso_canal_kg > body.peso_total_kg:
        raise HTTPException(status_code=400, detail="El peso de la canal no puede ser mayor que el peso vivo vendido")
    if body.decomisos_aves is not None and body.decomisos_aves > body.aves_vendidas:
        raise HTTPException(status_code=400, detail="Los decomisos no pueden ser más que las aves vendidas")
    ingreso = round(body.peso_total_kg * body.precio_venta_kg, 2)
    costos = round(
        body.costo_pollitos + body.costo_alimento + body.costo_sanidad + body.otros_costos,
        2,
    )
    cierre = CierreLote(
        lote_id=lote.id,
        fecha_cierre=body.fecha_cierre,
        aves_vendidas=body.aves_vendidas,
        peso_total_kg=body.peso_total_kg,
        precio_venta_kg=body.precio_venta_kg,
        ingreso_total=ingreso,
        costo_pollitos=body.costo_pollitos,
        costo_alimento=body.costo_alimento,
        costo_sanidad=body.costo_sanidad,
        otros_costos=body.otros_costos,
        peso_canal_kg=body.peso_canal_kg,
        decomisos_aves=body.decomisos_aves,
        pododermatitis_pct=body.pododermatitis_pct,
        total_costos=costos,
        margen=round(ingreso - costos, 2),
        observaciones=body.observaciones.strip(),
        cerrado_por=usuario.id,
        created_at=datetime.now(),
    )
    lote.estado = "CERRADO"
    lote.fecha_cierre = body.fecha_cierre
    cerrar_recordatorios_lote(db, lote.id)
    db.add(cierre)
    db.commit()
    db.refresh(cierre)
    return _cierre(cierre)


@app.get("/api/lotes/{lote_id}/cierre")
def consultar_cierre(
    lote_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR")),
):
    _cargar_lote(db, lote_id, usuario)
    cierre = db.query(CierreLote).filter(CierreLote.lote_id == lote_id).first()
    if cierre is None:
        raise HTTPException(status_code=404, detail="El lote todavía no tiene cierre")
    return _cierre(cierre)


def _datos_reporte(db: Session, lote_id: int, usuario: Usuario):
    """Datos del reporte del lote. Sin cierre, es el reporte del lote en curso (al día, sin la parte de venta)."""
    lote = _cargar_lote(db, lote_id, usuario)
    cierre = db.query(CierreLote).filter(CierreLote.lote_id == lote_id).first()
    registros = (
        db.query(RegistroDiario)
        .filter(RegistroDiario.lote_id == lote_id)
        .order_by(RegistroDiario.fecha.asc())
        .all()
    )
    vacunas = db.query(Vacunacion).filter(Vacunacion.lote_id == lote_id).all()
    tratamientos = db.query(Tratamiento).filter(Tratamiento.lote_id == lote_id).all()
    alertas = db.query(Alerta).filter(Alerta.lote_id == lote_id).all()
    return lote, cierre, indicadores(db, lote), registros, vacunas, tratamientos, alertas


@app.get("/api/lotes/{lote_id}/reporte.pdf")
def reporte_pdf(
    lote_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR")),
):
    from .reports import generar_pdf

    contenido = generar_pdf(*_datos_reporte(db, lote_id, usuario))
    return StreamingResponse(
        contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="avismart-lote-{lote_id}.pdf"'},
    )


@app.get("/api/lotes/{lote_id}/reporte.xlsx")
def reporte_excel(
    lote_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(require("PRODUCTOR")),
):
    from .reports import generar_excel

    contenido = generar_excel(*_datos_reporte(db, lote_id, usuario))
    return StreamingResponse(
        contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="avismart-lote-{lote_id}.xlsx"'},
    )
