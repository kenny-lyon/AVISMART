"""Conexión a la base de datos.

DATABASE_URL elige la base (en el .env o en el entorno):
  - sin definir: SQLite en backend/avismart.db (una PC, demostraciones);
  - postgresql+psycopg://usuario:clave@servidor:5432/avismart en producción.
Las tablas las crea y actualiza Alembic (carpeta migraciones/) al encender el sistema: ver preparar_base().
"""
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DB_PATH = BASE_DIR / "avismart.db"
DATABASE_URL = os.getenv("DATABASE_URL", "").strip() or f"sqlite:///{DB_PATH}"
# Primera migración: el esquema que dejó ensure_schema. Las bases anteriores a Alembic se marcan con ella.
REVISION_INICIAL = "0001"


def crear_motor(url: str) -> Engine:
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    # pool_pre_ping: si el servidor de base reinició, la conexión vieja se descarta sin dar error al usuario.
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)


engine = crear_motor(DATABASE_URL)
ES_SQLITE = engine.dialect.name == "sqlite"
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def configuracion_alembic():
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(BASE_DIR / "migraciones"))
    return cfg


def preparar_base(bind: Engine | None = None) -> None:
    """Deja la base al día al encender el sistema.

    - Base vacía: Alembic crea todas las tablas.
    - Base de antes de Alembic (SQLite con datos): se completa como siempre (ensure_schema), se marca con la
      migración inicial y se aplican las siguientes. No se borra nada.
    - Base ya migrada: se aplican solo las migraciones nuevas.
    Con PostgreSQL un candado evita que dos procesos del servidor migren a la vez.
    """
    from alembic import command

    from . import models  # noqa: F401  (registra las tablas en Base.metadata)

    bind = bind or engine
    cfg = configuracion_alembic()
    with bind.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(text("SELECT pg_advisory_xact_lock(4207)"))
        tablas = set(inspect(conn).get_table_names())
        cfg.attributes["connection"] = conn
        if "alembic_version" not in tablas and "usuarios" in tablas:
            Base.metadata.create_all(conn)
            if conn.dialect.name == "sqlite":
                ensure_schema(conn)
                # Índices que las columnas agregadas a mano nunca tuvieron (solo velocidad; no cambian datos).
                for tabla in Base.metadata.sorted_tables:
                    for indice in tabla.indexes:
                        indice.create(conn, checkfirst=True)
            command.stamp(cfg, REVISION_INICIAL)
        command.upgrade(cfg, "head")


def ensure_schema(conn: Connection) -> None:
    """Completa una base SQLite de antes de Alembic hasta la migración inicial. Ya no se agregan cambios aquí:
    cada cambio nuevo del modelo va en una migración (alembic revision --autogenerate)."""
    usuario_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(usuarios)")).fetchall()}
    if "debe_cambiar_clave" not in usuario_cols:
        conn.execute(text("ALTER TABLE usuarios ADD COLUMN debe_cambiar_clave INTEGER DEFAULT 0"))
    for columna, tipo in (("version_sesion", "INTEGER DEFAULT 0"), ("reset_token_hash", "VARCHAR(64)"), ("reset_expira", "DATETIME")):
        if columna not in usuario_cols:
            conn.execute(text(f"ALTER TABLE usuarios ADD COLUMN {columna} {tipo}"))
    # El rol heredado ADMIN (antes SUPERADMIN) se retiró: el productor administra el cliente y la plataforma, AviSmart.
    # Sus cuentas se conservan desactivadas (no pueden entrar), sin borrar su historial.
    conn.execute(text("UPDATE usuarios SET rol = 'ADMIN' WHERE rol = 'SUPERADMIN'"))
    conn.execute(text("UPDATE usuarios SET activo = 0 WHERE rol = 'ADMIN' AND activo = 1"))
    # El rol del personal de galpón pasó a llamarse OPERARIO (antes OPERATIVO).
    conn.execute(text("UPDATE usuarios SET rol = 'OPERARIO' WHERE rol = 'OPERATIVO'"))
    conn.execute(
        text(
            "UPDATE usuarios SET email = 'operario@avismart.local' WHERE email = 'operativo@avismart.local' "
            "AND NOT EXISTS (SELECT 1 FROM usuarios WHERE email = 'operario@avismart.local')"
        )
    )
    cols = {row[1] for row in conn.execute(text("PRAGMA table_info(galpones)")).fetchall()}
    if "camara_nombre" not in cols:
        conn.execute(text("ALTER TABLE galpones ADD COLUMN camara_nombre VARCHAR(120) DEFAULT 'Cámara principal'"))
    if "camara_modo" not in cols:
        conn.execute(text("ALTER TABLE galpones ADD COLUMN camara_modo VARCHAR(20) DEFAULT 'SIMULADA'"))
    if "camara_activa" not in cols:
        conn.execute(text("ALTER TABLE galpones ADD COLUMN camara_activa INTEGER DEFAULT 1"))
    for tabla, columnas in (
        ("granjas", (("altitud_m", "FLOAT"),)),
        ("cierres_lote", (("peso_canal_kg", "FLOAT"), ("decomisos_aves", "INTEGER"), ("pododermatitis_pct", "FLOAT"))),
        ("registros_diarios", (("descartadas", "INTEGER DEFAULT 0"), ("horas_luz", "FLOAT"), ("muestra_aves", "INTEGER"),
                               ("muestra_cv", "FLOAT"), ("uniformidad_pct", "FLOAT"), ("muestra_pesos", "TEXT"))),
        ("lecturas_ambientales", (("co2_ppm", "FLOAT"), ("nh3_ppm", "FLOAT"), ("agua_l", "FLOAT"))),
    ):
        existentes = {row[1] for row in conn.execute(text(f"PRAGMA table_info({tabla})")).fetchall()}
        for columna, tipo in columnas:
            if existentes and columna not in existentes:
                conn.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}"))
    galpon_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(galpones)")).fetchall()}
    for columna, tipo in (("sensor_clave_hash", "VARCHAR(64)"), ("sensor_ultimo_envio", "DATETIME")):
        if galpon_cols and columna not in galpon_cols:
            conn.execute(text(f"ALTER TABLE galpones ADD COLUMN {columna} {tipo}"))
    lectura_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(lecturas_ambientales)")).fetchall()}
    for columna in ("temp_exterior", "humedad_exterior"):
        if lectura_cols and columna not in lectura_cols:
            conn.execute(text(f"ALTER TABLE lecturas_ambientales ADD COLUMN {columna} FLOAT"))
    adjunto_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(adjuntos_lote)")).fetchall()}
    if adjunto_cols and "registro_id" not in adjunto_cols:
        conn.execute(text("ALTER TABLE adjuntos_lote ADD COLUMN registro_id INTEGER"))
    acceso_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(accesos_usuario)")).fetchall()}
    if acceso_cols and "organizacion_id" not in acceso_cols:
        conn.execute(text("ALTER TABLE accesos_usuario ADD COLUMN organizacion_id INTEGER"))
    lote_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(lotes)")).fetchall()}
    if "fecha_cierre" not in lote_cols:
        conn.execute(text("ALTER TABLE lotes ADD COLUMN fecha_cierre DATE"))
    for columna, tipo in (
        ("proveedor", "VARCHAR(120)"),
        ("guia", "VARCHAR(60)"),
        ("sexo", "VARCHAR(10)"),
        ("cantidad_recibida", "INTEGER"),
        ("descarte_llegada", "INTEGER"),
        ("peso_llegada_g", "FLOAT"),
        ("precio_pollito", "FLOAT"),
        ("edad_saca_dias", "INTEGER"),
        ("observaciones", "TEXT"),
    ):
        if columna not in lote_cols:
            conn.execute(text(f"ALTER TABLE lotes ADD COLUMN {columna} {tipo}"))
    alerta_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(alertas)")).fetchall()}
    if "notificacion_estado" not in alerta_cols:
        conn.execute(text("ALTER TABLE alertas ADD COLUMN notificacion_estado VARCHAR(20) DEFAULT 'PENDIENTE'"))
    if "notificacion_error" not in alerta_cols:
        conn.execute(text("ALTER TABLE alertas ADD COLUMN notificacion_error TEXT DEFAULT ''"))
    if "notificada_en" not in alerta_cols:
        conn.execute(text("ALTER TABLE alertas ADD COLUMN notificada_en DATETIME"))
    trat_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(tratamientos)")).fetchall()}
    if trat_cols and "observacion_vet" not in trat_cols:
        conn.execute(text("ALTER TABLE tratamientos ADD COLUMN observacion_vet TEXT DEFAULT ''"))
    if alerta_cols and "fecha_ref" not in alerta_cols:
        conn.execute(text("ALTER TABLE alertas ADD COLUMN fecha_ref DATE"))
    if alerta_cols:
        # Las alertas anteriores se crearon el mismo día del registro: su día es el de creación.
        conn.execute(text("UPDATE alertas SET fecha_ref = substr(creada_en, 1, 10) WHERE fecha_ref IS NULL"))
        # Un lote cerrado no deja alertas abiertas (antes quedaban para siempre en la lista y en la campana).
        conn.execute(text(
            "UPDATE alertas SET estado = 'ATENDIDA', observacion = 'Se cerró con el lote.' "
            "WHERE estado != 'ATENDIDA' AND lote_id IN (SELECT id FROM lotes WHERE estado != 'ACTIVO')"
        ))
    if alerta_cols and "correo_estado" not in alerta_cols:
        conn.execute(text("ALTER TABLE alertas ADD COLUMN correo_estado VARCHAR(20) DEFAULT 'PENDIENTE'"))
    if alerta_cols and "correo_en" not in alerta_cols:
        conn.execute(text("ALTER TABLE alertas ADD COLUMN correo_en DATETIME"))
    usuario_cols2 = {row[1] for row in conn.execute(text("PRAGMA table_info(usuarios)")).fetchall()}
    if usuario_cols2 and "alertas_correo" not in usuario_cols2:
        conn.execute(text("ALTER TABLE usuarios ADD COLUMN alertas_correo TEXT"))
    conn.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_registro_lote_fecha "
            "ON registros_diarios (lote_id, fecha)"
        )
    )
    org_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(organizaciones)")).fetchall()}
    for columna, tipo in (
        ("telegram_chat_id", "VARCHAR(40)"),
        ("telegram_chat_nombre", "VARCHAR(120)"),
        ("telegram_vinculado_en", "DATETIME"),
        ("telegram_codigo", "VARCHAR(20)"),
        ("telegram_codigo_expira", "DATETIME"),
    ):
        if org_cols and columna not in org_cols:
            conn.execute(text(f"ALTER TABLE organizaciones ADD COLUMN {columna} {tipo}"))
    vacuna_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(vacunaciones)")).fetchall()}
    for columna, tipo in (
        ("aprobada_por", "INTEGER"),
        ("fecha_aplicacion", "DATE"),
        ("aplicada_por", "INTEGER"),
        ("nota_aplicacion", "TEXT DEFAULT ''"),
    ):
        if vacuna_cols and columna not in vacuna_cols:
            conn.execute(text(f"ALTER TABLE vacunaciones ADD COLUMN {columna} {tipo}"))
    alerta_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(alertas)")).fetchall()}
    if alerta_cols and "vacuna_id" not in alerta_cols:
        conn.execute(text("ALTER TABLE alertas ADD COLUMN vacuna_id INTEGER REFERENCES vacunaciones(id)"))
        # Vincula los recordatorios antiguos con su vacuna por el texto exacto del mensaje.
        vacunas = conn.execute(text("SELECT id, lote_id, nombre FROM vacunaciones")).fetchall()
        for alerta_id, lote_id, mensaje in conn.execute(
            text("SELECT id, lote_id, mensaje FROM alertas WHERE tipo = 'RECORDATORIO'")
        ).fetchall():
            candidatas = [v for v in vacunas if v[1] == lote_id and mensaje.startswith(f"La vacuna {v[2]} debía")]
            if candidatas:
                elegida = max(candidatas, key=lambda v: len(v[2]))
                conn.execute(text("UPDATE alertas SET vacuna_id = :v WHERE id = :a"), {"v": elegida[0], "a": alerta_id})
    solicitud_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(solicitudes_contacto)")).fetchall()}
    for columna, tipo in (
        ("ip", "VARCHAR(64)"),
        ("token_hash", "VARCHAR(64)"),
        ("token_expira", "DATETIME"),
        ("confirmacion_enviada", "INTEGER DEFAULT 0"),
        ("verificada_en", "DATETIME"),
        ("motivo_sospecha", "VARCHAR(120)"),
        ("telefono", "VARCHAR(20)"),
    ):
        if solicitud_cols and columna not in solicitud_cols:
            conn.execute(text(f"ALTER TABLE solicitudes_contacto ADD COLUMN {columna} {tipo}"))
    # Una solicitud que fue cliente y cuyo cliente ya se eliminó pasa a «dado de baja».
    if solicitud_cols and conn.execute(text("SELECT name FROM sqlite_master WHERE name = 'organizaciones'")).first():
        conn.execute(
            text(
                "UPDATE solicitudes_contacto SET estado = 'BAJA' WHERE estado = 'CLIENTE' AND id NOT IN "
                "(SELECT solicitud_id FROM organizaciones WHERE solicitud_id IS NOT NULL)"
            )
        )
    usuario_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(usuarios)")).fetchall()}
    if "organizacion_id" not in usuario_cols:
        conn.execute(text("ALTER TABLE usuarios ADD COLUMN organizacion_id INTEGER REFERENCES organizaciones(id)"))
    granja_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(granjas)")).fetchall()}
    if "organizacion_id" not in granja_cols:
        conn.execute(text("ALTER TABLE granjas ADD COLUMN organizacion_id INTEGER REFERENCES organizaciones(id)"))
    # Receta veterinaria, aviso de tratamiento y fase de alimento del registro diario.
    for tabla, columna, tipo in (
        ("tratamientos", "indicado_por", "INTEGER REFERENCES usuarios(id)"),
        ("tratamientos", "iniciado_por", "INTEGER REFERENCES usuarios(id)"),
        ("alertas", "tratamiento_id", "INTEGER REFERENCES tratamientos(id)"),
        ("registros_diarios", "fase_alimento", "VARCHAR(30)"),
        ("usuarios", "telefono", "VARCHAR(20)"),
        ("usuarios", "correo_alterno", "VARCHAR(160)"),
    ):
        columnas = {row[1] for row in conn.execute(text(f"PRAGMA table_info({tabla})")).fetchall()}
        if columnas and columna not in columnas:
            conn.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}"))
    # Líneas genéticas con su nombre comercial completo.
    conn.execute(text("UPDATE lotes SET linea = 'Ross 308' WHERE linea = 'Ross'"))
    conn.execute(text("UPDATE lotes SET linea = 'Cobb 500' WHERE linea = 'Cobb'"))
    # Galpones numerados con dos dígitos: «Galpón 1» -> «Galpón 01».
    for galpon_id, nombre in conn.execute(text("SELECT id, nombre FROM galpones")).fetchall():
        coincide = re.fullmatch(r"galp[oó]n\s*0*(\d{1,2})", (nombre or "").strip().lower())
        if coincide and nombre != f"Galpón {int(coincide.group(1)):02d}":
            conn.execute(text("UPDATE galpones SET nombre = :n WHERE id = :i"), {"n": f"Galpón {int(coincide.group(1)):02d}", "i": galpon_id})
    for columna, tipo in (
        ("departamento", "VARCHAR(60)"),
        ("provincia", "VARCHAR(80)"),
        ("distrito", "VARCHAR(80)"),
        ("latitud", "FLOAT"),
        ("longitud", "FLOAT"),
    ):
        if granja_cols and columna not in granja_cols:
            conn.execute(text(f"ALTER TABLE granjas ADD COLUMN {columna} {tipo}"))
    # Los datos creados antes de separar clientes pasan a una organización "Demostración".
    sueltos = conn.execute(
        text(
            "SELECT (SELECT COUNT(*) FROM usuarios WHERE organizacion_id IS NULL AND rol <> 'PLATAFORMA')"
            " + (SELECT COUNT(*) FROM granjas WHERE organizacion_id IS NULL)"
        )
    ).scalar()
    if sueltos:
        org_id = conn.execute(text("SELECT id FROM organizaciones WHERE nombre = 'Demostración'")).scalar()
        if org_id is None:
            org_id = conn.execute(
                text(
                    "INSERT INTO organizaciones (nombre, estado, creada_en) "
                    "VALUES ('Demostración', 'ACTIVA', datetime('now', 'localtime')) RETURNING id"
                )
            ).scalar()
        conn.execute(
            text("UPDATE usuarios SET organizacion_id = :org WHERE organizacion_id IS NULL AND rol <> 'PLATAFORMA'"),
            {"org": org_id},
        )
        conn.execute(text("UPDATE granjas SET organizacion_id = :org WHERE organizacion_id IS NULL"), {"org": org_id})


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
