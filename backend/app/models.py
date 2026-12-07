from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Organizacion(Base):
    """Cliente de AviSmart. Sus usuarios y granjas avícolas solo ven sus propios datos."""

    __tablename__ = "organizaciones"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(160))
    estado: Mapped[str] = mapped_column(String(20), default="ACTIVA")
    creada_en: Mapped[datetime] = mapped_column(DateTime)
    solicitud_id: Mapped[int | None] = mapped_column(ForeignKey("solicitudes_contacto.id"), nullable=True)
    ruc: Mapped[str | None] = mapped_column(String(11), nullable=True)  # para el reporte a SUNAT
    # Chat de Telegram propio del cliente (sus alertas solo van ahí).
    telegram_chat_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    telegram_chat_nombre: Mapped[str | None] = mapped_column(String(120), nullable=True)
    telegram_vinculado_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    telegram_codigo: Mapped[str | None] = mapped_column(String(20), nullable=True)
    telegram_codigo_expira: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    usuarios: Mapped[list["Usuario"]] = relationship(back_populates="organizacion")
    granjas: Mapped[list["Granja"]] = relationship(back_populates="organizacion")


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    rol: Mapped[str] = mapped_column(String(20))
    activo: Mapped[int] = mapped_column(Integer, default=1)
    debe_cambiar_clave: Mapped[int] = mapped_column(Integer, default=0)
    # Sube cada vez que cambia la clave: invalida todas las sesiones abiertas.
    version_sesion: Mapped[int] = mapped_column(Integer, default=0)
    # Recuperación "¿Olvidaste tu clave?": se guarda solo el hash del enlace.
    reset_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    reset_expira: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Vacío solo para las cuentas PLATAFORMA (propietario de AviSmart).
    organizacion_id: Mapped[int | None] = mapped_column(ForeignKey("organizaciones.id"), nullable=True, index=True)
    # Contacto para verificar la identidad si la cuenta se ve comprometida (opcionales).
    telefono: Mapped[str | None] = mapped_column(String(20), nullable=True)
    correo_alterno: Mapped[str | None] = mapped_column(String(160), nullable=True)
    # Alertas por correo: {"activo": bool, "tipos": [...]}. Vacío = lo que corresponde a su rol.
    alertas_correo: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Chat privado de Telegram de la persona: registra y consulta por el bot con los permisos de su rol.
    telegram_chat_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    telegram_vinculado_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    telegram_codigo: Mapped[str | None] = mapped_column(String(20), nullable=True)
    telegram_codigo_expira: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Conversación en curso con el bot (JSON): qué pregunta espera y los datos anotados hasta ahora.
    telegram_estado: Mapped[str | None] = mapped_column(Text, nullable=True)

    organizacion: Mapped[Organizacion | None] = relationship(back_populates="usuarios")
    registros: Mapped[list["RegistroDiario"]] = relationship(back_populates="usuario")


class AccesoUsuario(Base):
    """Historial de ingresos y cambios de clave: cuándo, desde qué conexión y con qué navegador."""

    __tablename__ = "accesos_usuario"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    evento: Mapped[str] = mapped_column(String(20))  # INGRESO · CAMBIO_CLAVE · RESTABLECIMIENTO · SOPORTE
    # Solo en SOPORTE: el cliente al que entró la cuenta de plataforma.
    organizacion_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime, index=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    navegador: Mapped[str] = mapped_column(String(200), default="")


class IntentoLogin(Base):
    """Intentos fallidos de ingreso, para bloquear temporalmente la adivinación de claves."""

    __tablename__ = "intentos_login"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(160), index=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, index=True)


class IntentoRecuperacion(Base):
    """Registro de pedidos de "¿Olvidaste tu clave?" para limitar abusos."""

    __tablename__ = "intentos_recuperacion"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(160), index=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, index=True)


class SolicitudContacto(Base):
    __tablename__ = "solicitudes_contacto"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), index=True)
    telefono: Mapped[str | None] = mapped_column(String(20), nullable=True)
    empresa: Mapped[str] = mapped_column(String(160), default="")
    pais: Mapped[str] = mapped_column(String(80))
    aves: Mapped[str] = mapped_column(String(60), default="")
    motivo: Mapped[str] = mapped_column(String(40))
    plan: Mapped[str] = mapped_column(String(40), default="POR_DEFINIR")
    mensaje: Mapped[str] = mapped_column(Text)
    # PENDIENTE (sin confirmar el correo) · NUEVA (verificada) · CONTACTADA · CLIENTE · DESCARTADA · SOSPECHOSA
    # · BAJA (fue cliente y ese cliente se eliminó)
    estado: Mapped[str] = mapped_column(String(20), default="NUEVA")
    creada_en: Mapped[datetime] = mapped_column(DateTime)
    atendida_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    token_expira: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    confirmacion_enviada: Mapped[int] = mapped_column(Integer, default=0)
    verificada_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    motivo_sospecha: Mapped[str | None] = mapped_column(String(120), nullable=True)


class Granja(Base):
    __tablename__ = "granjas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(160))
    ubicacion: Mapped[str] = mapped_column(String(160))
    # Ubigeo y punto exacto en el mapa (vacíos en granjas antiguas).
    departamento: Mapped[str | None] = mapped_column(String(60), nullable=True)
    provincia: Mapped[str | None] = mapped_column(String(80), nullable=True)
    distrito: Mapped[str | None] = mapped_column(String(80), nullable=True)
    latitud: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitud: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Metros sobre el nivel del mar, según las coordenadas: principal factor de riesgo de ascitis.
    altitud_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Número de registro o autorización sanitaria de la granja ante SENASA.
    registro_senasa: Mapped[str | None] = mapped_column(String(40), nullable=True)
    organizacion_id: Mapped[int | None] = mapped_column(ForeignKey("organizaciones.id"), nullable=True, index=True)
    organizacion: Mapped[Organizacion | None] = relationship(back_populates="granjas")
    galpones: Mapped[list["Galpon"]] = relationship(back_populates="granja")


class Galpon(Base):
    __tablename__ = "galpones"

    id: Mapped[int] = mapped_column(primary_key=True)
    granja_id: Mapped[int] = mapped_column(ForeignKey("granjas.id"))
    nombre: Mapped[str] = mapped_column(String(120))
    capacidad: Mapped[int] = mapped_column(Integer)
    camara_nombre: Mapped[str] = mapped_column(String(120), default="Cámara principal")
    camara_modo: Mapped[str] = mapped_column(String(20), default="SIMULADA")
    camara_activa: Mapped[int] = mapped_column(Integer, default=1)
    # Sensor IoT del galpón: resumen SHA-256 de su clave (la clave no se guarda) y último envío recibido.
    sensor_clave_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    sensor_ultimo_envio: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Bodega de la que saca alimento; vacío = la primera bodega activa de la granja.
    bodega_id: Mapped[int | None] = mapped_column(ForeignKey("bodegas.id"), nullable=True)
    granja: Mapped[Granja] = relationship(back_populates="galpones")
    lotes: Mapped[list["Lote"]] = relationship(back_populates="galpon")
    lecturas: Mapped[list["LecturaAmbiental"]] = relationship(back_populates="galpon")


class Lote(Base):
    __tablename__ = "lotes"

    id: Mapped[int] = mapped_column(primary_key=True)
    galpon_id: Mapped[int] = mapped_column(ForeignKey("galpones.id"))
    linea: Mapped[str] = mapped_column(String(20))
    fecha_ingreso: Mapped[date] = mapped_column(Date)
    poblacion_inicial: Mapped[int] = mapped_column(Integer)
    peso_objetivo_g: Mapped[int] = mapped_column(Integer, default=2800)
    # Recepción de los pollitos (vacíos en lotes antiguos).
    proveedor: Mapped[str | None] = mapped_column(String(120), nullable=True)
    guia: Mapped[str | None] = mapped_column(String(60), nullable=True)
    sexo: Mapped[str | None] = mapped_column(String(10), nullable=True)
    cantidad_recibida: Mapped[int | None] = mapped_column(Integer, nullable=True)
    descarte_llegada: Mapped[int | None] = mapped_column(Integer, nullable=True)
    peso_llegada_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    precio_pollito: Mapped[float | None] = mapped_column(Float, nullable=True)
    edad_saca_dias: Mapped[int | None] = mapped_column(Integer, nullable=True)
    observaciones: Mapped[str | None] = mapped_column(Text, nullable=True)
    estado: Mapped[str] = mapped_column(String(20), default="ACTIVO")
    fecha_cierre: Mapped[date | None] = mapped_column(Date, nullable=True)
    galpon: Mapped[Galpon] = relationship(back_populates="lotes")
    registros: Mapped[list["RegistroDiario"]] = relationship(back_populates="lote")
    vacunas: Mapped[list["Vacunacion"]] = relationship(back_populates="lote")
    tratamientos: Mapped[list["Tratamiento"]] = relationship(back_populates="lote")
    alertas: Mapped[list["Alerta"]] = relationship(back_populates="lote")
    cierre: Mapped["CierreLote | None"] = relationship(back_populates="lote", uselist=False)


class CierreLote(Base):
    __tablename__ = "cierres_lote"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), unique=True)
    fecha_cierre: Mapped[date] = mapped_column(Date)
    aves_vendidas: Mapped[int] = mapped_column(Integer)
    peso_total_kg: Mapped[float] = mapped_column(Float)
    precio_venta_kg: Mapped[float] = mapped_column(Float)
    ingreso_total: Mapped[float] = mapped_column(Float)
    costo_pollitos: Mapped[float] = mapped_column(Float)
    costo_alimento: Mapped[float] = mapped_column(Float)
    costo_sanidad: Mapped[float] = mapped_column(Float)
    otros_costos: Mapped[float] = mapped_column(Float)
    # Datos del camal (opcionales): la verdad final de la campaña.
    peso_canal_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    decomisos_aves: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pododermatitis_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_costos: Mapped[float] = mapped_column(Float)
    margen: Mapped[float] = mapped_column(Float)
    observaciones: Mapped[str] = mapped_column(Text, default="")
    cerrado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime)

    lote: Mapped[Lote] = relationship(back_populates="cierre")


class RegistroDiario(Base):
    __tablename__ = "registros_diarios"
    __table_args__ = (UniqueConstraint("lote_id", "fecha", name="uq_registro_lote_fecha"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    fecha: Mapped[date] = mapped_column(Date)
    mortalidad: Mapped[int] = mapped_column(Integer)
    alimento_kg: Mapped[float] = mapped_column(Float)
    agua_l: Mapped[float] = mapped_column(Float)
    peso_muestra_g: Mapped[float] = mapped_column(Float)
    # Fase de alimento que se dio ese día (Preinicio, Inicio, Crecimiento, Acabado o Retiro).
    fase_alimento: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # Bodega de la que salió ese alimento (fija al guardar) y, si se anotó así, cuántos sacos fueron.
    bodega_id: Mapped[int | None] = mapped_column(ForeignKey("bodegas.id"), nullable=True, index=True)
    alimento_sacos: Mapped[float | None] = mapped_column(Float, nullable=True)
    # De las bajas del día, cuántas se sacrificaron por débiles o cojas (el resto murió solo).
    descartadas: Mapped[int] = mapped_column(Integer, default=0)
    horas_luz: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Calculados de los pesos individuales de la muestra, si se anotaron.
    muestra_aves: Mapped[int | None] = mapped_column(Integer, nullable=True)
    muestra_cv: Mapped[float | None] = mapped_column(Float, nullable=True)
    uniformidad_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Pesos de la muestra en JSON: {"mixto": [...]}, {"machos": [...], "hembras": [...]} o {"grupos": [{"aves", "kg"}]}.
    muestra_pesos: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Cuándo se guardó: marca el plazo de 24 h para corregirlo sin trámite. Vacío en los registros anteriores.
    creado_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    lote: Mapped[Lote] = relationship(back_populates="registros")
    usuario: Mapped[Usuario] = relationship(back_populates="registros")


class Vacunacion(Base):
    __tablename__ = "vacunaciones"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"))
    nombre: Mapped[str] = mapped_column(String(120))
    fecha_programada: Mapped[date] = mapped_column(Date)
    # PENDIENTE (fecha propuesta) -> PROGRAMADA (fecha aprobada por el veterinario)
    # -> APLICADA (registrada por el personal) -> VALIDADA (conformidad del veterinario).
    # OBSERVADA: el veterinario no dio conformidad en alguna de las dos revisiones.
    estado: Mapped[str] = mapped_column(String(20), default="PENDIENTE")
    observacion: Mapped[str] = mapped_column(Text, default="")
    aprobada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    fecha_aplicacion: Mapped[date | None] = mapped_column(Date, nullable=True)
    aplicada_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    nota_aplicacion: Mapped[str] = mapped_column(Text, default="")
    validado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    lote: Mapped[Lote] = relationship(back_populates="vacunas")


class Tratamiento(Base):
    __tablename__ = "tratamientos"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"))
    medicamento: Mapped[str] = mapped_column(String(120))
    dosis: Mapped[str] = mapped_column(String(80))
    via: Mapped[str] = mapped_column(String(40))
    fecha_inicio: Mapped[date] = mapped_column(Date)
    dias_tratamiento: Mapped[int] = mapped_column(Integer)
    dias_carencia: Mapped[int] = mapped_column(Integer)
    aves_tratadas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estado: Mapped[str] = mapped_column(String(20), default="PENDIENTE")
    diagnostico: Mapped[str] = mapped_column(Text, default="")
    # Lo que escribe el veterinario al validar u observar (antes se guardaba encima del diagnóstico).
    observacion_vet: Mapped[str] = mapped_column(Text, default="")
    validado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    # Tratamiento indicado por el veterinario (estado INDICADO hasta que el personal lo inicia).
    indicado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    iniciado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    lote: Mapped[Lote] = relationship(back_populates="tratamientos")


class LecturaAmbiental(Base):
    __tablename__ = "lecturas_ambientales"

    id: Mapped[int] = mapped_column(primary_key=True)
    galpon_id: Mapped[int] = mapped_column(ForeignKey("galpones.id"))
    fecha_hora: Mapped[datetime] = mapped_column(DateTime)
    temperatura: Mapped[float] = mapped_column(Float)
    humedad: Mapped[float] = mapped_column(Float)
    origen: Mapped[str] = mapped_column(String(20), default="SIMULADO")
    # Clima de la zona en ese momento (Open-Meteo), para comparar interior y exterior.
    temp_exterior: Mapped[float | None] = mapped_column(Float, nullable=True)
    humedad_exterior: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Solo del sensor del galpón, si tiene esos módulos.
    co2_ppm: Mapped[float | None] = mapped_column(Float, nullable=True)
    nh3_ppm: Mapped[float | None] = mapped_column(Float, nullable=True)
    agua_l: Mapped[float | None] = mapped_column(Float, nullable=True)  # litros desde el envío anterior
    galpon: Mapped[Galpon] = relationship(back_populates="lecturas")


class Alerta(Base):
    __tablename__ = "alertas"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"))
    tipo: Mapped[str] = mapped_column(String(30))
    mensaje: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(20), default="NUEVA")
    requiere_veterinario: Mapped[int] = mapped_column(Integer, default=0)
    observacion: Mapped[str] = mapped_column(Text, default="")
    creada_en: Mapped[datetime] = mapped_column(DateTime)
    # Recordatorios de vacuna: a qué vacuna pertenecen (antes se buscaban por el nombre).
    vacuna_id: Mapped[int | None] = mapped_column(ForeignKey("vacunaciones.id"), nullable=True, index=True)
    # Aviso al personal de un tratamiento indicado por el veterinario.
    tratamiento_id: Mapped[int | None] = mapped_column(ForeignKey("tratamientos.id"), nullable=True, index=True)
    atendida_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    notificacion_estado: Mapped[str] = mapped_column(String(20), default="PENDIENTE")
    notificacion_error: Mapped[str] = mapped_column(Text, default="")
    notificada_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Correo: PENDIENTE · EN_ENVIO · ENVIADO · FALLIDO · NO_CONFIGURADO · SIN_DESTINATARIO
    correo_estado: Mapped[str] = mapped_column(String(20), default="PENDIENTE")
    # Día al que corresponde la alerta (el del registro o la lectura). Puede ser anterior a creada_en si el registro
    # llegó tarde (sin señal o anotado después). Las alertas "del día" se buscan por esta fecha.
    fecha_ref: Mapped[date | None] = mapped_column(Date, nullable=True, index=True, default=date.today)
    correo_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    lote: Mapped[Lote] = relationship(back_populates="alertas")


class Configuracion(Base):
    __tablename__ = "configuracion"

    clave: Mapped[str] = mapped_column(String(80), primary_key=True)
    valor: Mapped[str] = mapped_column(String(80))


class FaseAlimento(Base):
    """Plan de alimentación del lote: qué alimento corresponde a cada rango de días."""

    __tablename__ = "fases_alimento"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(30))
    dia_desde: Mapped[int] = mapped_column(Integer)
    dia_hasta: Mapped[int] = mapped_column(Integer)
    presentacion: Mapped[str] = mapped_column(String(40), default="")
    producto: Mapped[str] = mapped_column(String(120), default="")


class CambioAlimento(Base):
    """Historial de variaciones del plan de alimentación (quién, cuándo y por qué)."""

    __tablename__ = "cambios_alimento"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    fecha: Mapped[datetime] = mapped_column(DateTime)
    motivo: Mapped[str] = mapped_column(Text)
    detalle: Mapped[str] = mapped_column(Text, default="")


class MedicionOxigeno(Base):
    """Saturación de oxígeno (SpO2) de una muestra de aves, medida por el veterinario."""

    __tablename__ = "mediciones_oxigeno"
    __table_args__ = (UniqueConstraint("lote_id", "fecha", name="uq_oxigeno_lote_fecha"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    aves_medidas: Mapped[int] = mapped_column(Integer)
    spo2_promedio: Mapped[float] = mapped_column(Float)
    spo2_minimo: Mapped[float | None] = mapped_column(Float, nullable=True)
    nota: Mapped[str] = mapped_column(Text, default="")
    veterinario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))


class IngresoMedicamento(Base):
    """Medicamento que entra al almacén de la granja, con su lote de fabricación y vencimiento (libro de medicamentos)."""

    __tablename__ = "ingresos_medicamento"

    id: Mapped[int] = mapped_column(primary_key=True)
    organizacion_id: Mapped[int] = mapped_column(ForeignKey("organizaciones.id"), index=True)
    medicamento: Mapped[str] = mapped_column(String(120))
    lote_fabricante: Mapped[str] = mapped_column(String(60))
    vencimiento: Mapped[date] = mapped_column(Date)
    cantidad: Mapped[float] = mapped_column(Float)
    unidad: Mapped[str] = mapped_column(String(20))
    proveedor: Mapped[str] = mapped_column(String(120), default="")
    registro_senasa: Mapped[str] = mapped_column(String(40), default="")
    documento: Mapped[str] = mapped_column(String(40), default="")  # guía o factura
    fecha_ingreso: Mapped[date] = mapped_column(Date)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime)


class SalidaMedicamento(Base):
    """Uso de un medicamento del almacén; si se liga a un tratamiento, queda la trazabilidad del lote del fármaco."""

    __tablename__ = "salidas_medicamento"

    id: Mapped[int] = mapped_column(primary_key=True)
    ingreso_id: Mapped[int] = mapped_column(ForeignKey("ingresos_medicamento.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    cantidad: Mapped[float] = mapped_column(Float)
    tratamiento_id: Mapped[int | None] = mapped_column(ForeignKey("tratamientos.id"), nullable=True, index=True)
    motivo: Mapped[str] = mapped_column(String(200), default="")  # si no es un tratamiento: descarte, devolución…
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime)


class InspeccionBioseguridad(Base):
    """Lista de control de bioseguridad de una granja: cada punto se cumple, no se cumple o no aplica."""

    __tablename__ = "inspecciones_bioseguridad"

    id: Mapped[int] = mapped_column(primary_key=True)
    granja_id: Mapped[int] = mapped_column(ForeignKey("granjas.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    respuestas: Mapped[str] = mapped_column(Text)  # JSON {punto: "SI" | "NO" | "NA"}
    puntaje: Mapped[float] = mapped_column(Float)  # % de puntos cumplidos entre los que aplican
    observaciones: Mapped[str] = mapped_column(Text, default="")
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creada_en: Mapped[datetime] = mapped_column(DateTime)


class LimpiezaGalpon(Base):
    """Limpieza y desinfección del galpón durante el vacío sanitario, entre un lote y el siguiente."""

    __tablename__ = "limpiezas_galpon"

    id: Mapped[int] = mapped_column(primary_key=True)
    galpon_id: Mapped[int] = mapped_column(ForeignKey("galpones.id"), index=True)
    pasos: Mapped[str] = mapped_column(Text)  # JSON {paso: "AAAA-MM-DD"}
    desinfectante: Mapped[str] = mapped_column(String(120), default="")
    observaciones: Mapped[str] = mapped_column(Text, default="")
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creada_en: Mapped[datetime] = mapped_column(DateTime)


class MuestraLaboratorio(Base):
    """Muestra enviada al laboratorio y su resultado (serología con títulos, cultivo, PCR, parasitología o agua)."""

    __tablename__ = "muestras_laboratorio"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))  # SEROLOGIA · BACTERIOLOGIA · PCR · PARASITOLOGIA · AGUA · HISTOPATOLOGIA
    prueba: Mapped[str] = mapped_column(String(120))
    laboratorio: Mapped[str] = mapped_column(String(120), default="")
    fecha_toma: Mapped[date] = mapped_column(Date)
    muestras: Mapped[int] = mapped_column(Integer)  # aves sangradas, hisopos, órganos o frascos
    motivo: Mapped[str] = mapped_column(Text, default="")
    estado: Mapped[str] = mapped_column(String(20), default="ENVIADA")  # ENVIADA · RESULTADO
    fecha_resultado: Mapped[date | None] = mapped_column(Date, nullable=True)
    titulos: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON con los títulos de serología, ave por ave
    resultado: Mapped[str | None] = mapped_column(String(20), nullable=True)  # POSITIVO · NEGATIVO · NO_CONCLUYENTE
    detalle: Mapped[str] = mapped_column(Text, default="")  # agente aislado, antibiograma, conteo…
    interpretacion: Mapped[str] = mapped_column(Text, default="")
    veterinario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creada_en: Mapped[datetime] = mapped_column(DateTime)


class ProtocoloTratamiento(Base):
    """Receta modelo del veterinario para un diagnóstico: se usa para indicar tratamientos con un clic."""

    __tablename__ = "protocolos_tratamiento"

    id: Mapped[int] = mapped_column(primary_key=True)
    organizacion_id: Mapped[int] = mapped_column(ForeignKey("organizaciones.id"), index=True)
    diagnostico: Mapped[str] = mapped_column(String(120))
    medicamento: Mapped[str] = mapped_column(String(120))
    dosis: Mapped[str] = mapped_column(String(80))
    via: Mapped[str] = mapped_column(String(40))
    dias: Mapped[int] = mapped_column(Integer)
    carencia: Mapped[int] = mapped_column(Integer)
    indicaciones: Mapped[str] = mapped_column(Text, default="")
    creado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime)


class PlanVacunaCliente(Base):
    """Plan de vacunación propio del cliente: qué vacuna y a qué edad. Se aplica a cada lote nuevo."""

    __tablename__ = "plan_vacunas_cliente"

    id: Mapped[int] = mapped_column(primary_key=True)
    organizacion_id: Mapped[int] = mapped_column(ForeignKey("organizaciones.id"), index=True)
    vacuna: Mapped[str] = mapped_column(String(120))
    dia: Mapped[int] = mapped_column(Integer)
    nota: Mapped[str] = mapped_column(String(200), default="")


class VisitaTecnica(Base):
    """Visita del veterinario al galpón: puntuaciones de una muestra de aves, necropsia, hallazgos y recomendaciones."""

    __tablename__ = "visitas_tecnicas"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    veterinario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    fecha: Mapped[date] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(20), default="PROGRAMADA")  # PROGRAMADA · REALIZADA
    motivo: Mapped[str] = mapped_column(String(20), default="RUTINA")  # RUTINA · SEGUIMIENTO · BAJAS
    motivo_detalle: Mapped[str] = mapped_column(Text, default="")
    estado_lote: Mapped[str | None] = mapped_column(String(10), nullable=True)  # SANO · ENFERMO
    aves_muestra: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # JSON: {"pododermatitis": [n0, n1, n2], ...} — cuántas aves recibieron cada puntaje.
    puntuaciones: Mapped[str] = mapped_column(Text, default="{}")
    # JSON: {"Síndrome ascítico": 3, ...} — aves necropsiadas con cada lesión.
    necropsia: Mapped[str] = mapped_column(Text, default="{}")
    aves_necropsia: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # JSON: {"cama": "BIEN", ...} — condiciones del galpón.
    instalaciones: Mapped[str] = mapped_column(Text, default="{}")
    hallazgos: Mapped[str] = mapped_column(Text, default="")
    recomendaciones: Mapped[str] = mapped_column(Text, default="")
    leida_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # cuando el productor confirmó la lectura
    creada_en: Mapped[datetime] = mapped_column(DateTime)
    realizada_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Bodega(Base):
    """Lugar de la granja donde se guarda el alimento. Hoy solo almacenes de sacos; el tipo SILO queda para después.
    Cada galpón saca de una bodega; el consumo es el que anota el registro diario."""

    __tablename__ = "bodegas"

    id: Mapped[int] = mapped_column(primary_key=True)
    granja_id: Mapped[int] = mapped_column(ForeignKey("granjas.id"), index=True)
    nombre: Mapped[str] = mapped_column(String(80))
    tipo: Mapped[str] = mapped_column(String(10), default="SACOS")
    kg_por_saco: Mapped[float] = mapped_column(Float, default=50)
    capacidad_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    activa: Mapped[int] = mapped_column(Integer, default=1)
    creada_en: Mapped[datetime] = mapped_column(DateTime)


class MovimientoBodega(Base):
    """Ingreso de alimento a una bodega (compra) o ajuste por conteo físico (merma, sacos rotos).
    Las salidas no se guardan aquí: son el consumo de los registros diarios que sacan de esta bodega."""

    __tablename__ = "movimientos_bodega"

    id: Mapped[int] = mapped_column(primary_key=True)
    bodega_id: Mapped[int] = mapped_column(ForeignKey("bodegas.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(10))  # INGRESO o AJUSTE
    fecha: Mapped[date] = mapped_column(Date)
    fase: Mapped[str] = mapped_column(String(30))  # Preinicio, Inicio, Crecimiento, Acabado o Retiro
    kg: Mapped[float] = mapped_column(Float)  # en un ajuste, negativo si faltaba alimento
    sacos: Mapped[float | None] = mapped_column(Float, nullable=True)
    costo_total: Mapped[float | None] = mapped_column(Float, nullable=True)  # S/, solo en ingresos
    proveedor: Mapped[str] = mapped_column(String(120), default="")
    guia: Mapped[str] = mapped_column(String(40), default="")
    detalle: Mapped[str] = mapped_column(String(300), default="")
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creada_en: Mapped[datetime] = mapped_column(DateTime)


class GastoLote(Base):
    """Gasto de la campaña que no es pollito ni alimento: sanidad, calefacción, cama, sueldos, etc. Solo lo ve el productor."""

    __tablename__ = "gastos_lote"

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    fecha: Mapped[date] = mapped_column(Date)
    categoria: Mapped[str] = mapped_column(String(20))
    monto: Mapped[float] = mapped_column(Float)
    detalle: Mapped[str] = mapped_column(String(200), default="")
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creada_en: Mapped[datetime] = mapped_column(DateTime)


class PesadaBalanza(Base):
    """Peso de un ave que se subió a la balanza automática del galpón. Las descartadas se guardan con su motivo."""

    __tablename__ = "pesadas_balanza"

    id: Mapped[int] = mapped_column(primary_key=True)
    galpon_id: Mapped[int] = mapped_column(ForeignKey("galpones.id"), index=True)
    lote_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    fecha_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    peso_g: Mapped[float] = mapped_column(Float)
    # None = válida; LIVIANA = el ave subía o bajaba; DOBLE = dos aves a la vez.
    descarte: Mapped[str | None] = mapped_column(String(10), nullable=True)


class FotoGalpon(Base):
    """Foto periódica de la cámara del galpón. La etiqueta queda libre para entrenar modelos de imagen."""

    __tablename__ = "fotos_galpon"

    id: Mapped[int] = mapped_column(primary_key=True)
    galpon_id: Mapped[int] = mapped_column(ForeignKey("galpones.id"), index=True)
    lote_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    fecha_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    ruta: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(40))
    etiqueta: Mapped[str | None] = mapped_column(String(40), nullable=True)


class RevisionBajas(Base):
    """Dictamen del veterinario sobre las bajas de un día: normal, requiere visita o posible brote.

    La causa se determina en dos pasos: primero la probable y cómo se confirmará (por las fotos y el reporte del
    personal, con pruebas de laboratorio o con una visita al galpón); al llegar el resultado o hacer la visita, el
    veterinario confirma la causa. Por las fotos queda confirmada en el acto."""

    __tablename__ = "revisiones_bajas"

    id: Mapped[int] = mapped_column(primary_key=True)
    registro_id: Mapped[int] = mapped_column(ForeignKey("registros_diarios.id"), unique=True, index=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    veterinario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    dictamen: Mapped[str] = mapped_column(String(20))  # NORMAL · VISITA · BROTE
    causa: Mapped[str] = mapped_column(String(80))  # causa probable
    observaciones: Mapped[str] = mapped_column(Text, default="")
    fecha_visita: Mapped[date | None] = mapped_column(Date, nullable=True)
    creada_en: Mapped[datetime] = mapped_column(DateTime)
    metodo: Mapped[str] = mapped_column(String(20), default="FOTOS")  # FOTOS · LABORATORIO · VISITA
    estado_causa: Mapped[str] = mapped_column(String(12), default="CONFIRMADA")  # PROBABLE · CONFIRMADA
    causa_confirmada: Mapped[str | None] = mapped_column(String(80), nullable=True)
    confirmacion: Mapped[str] = mapped_column(Text, default="")  # qué mostró el laboratorio o la visita
    confirmada_en: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    confirmada_por: Mapped[int | None] = mapped_column(Integer, nullable=True)
    muestra_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # muestra de laboratorio de estas bajas
    visita_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # visita programada por estas bajas


class EnvioBajas(Base):
    """Bajas de un día que el operario o el productor envía al veterinario, con lo que observó en las aves."""

    __tablename__ = "envios_bajas"

    id: Mapped[int] = mapped_column(primary_key=True)
    registro_id: Mapped[int] = mapped_column(ForeignKey("registros_diarios.id"), unique=True, index=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    signos: Mapped[str] = mapped_column(Text, default="[]")  # JSON: lista de signos observados
    observacion: Mapped[str] = mapped_column(Text, default="")
    enviado_en: Mapped[datetime] = mapped_column(DateTime)


class Comprobante(Base):
    """Comprobante de pago de una compra o una venta (factura, boleta…), para el reporte a SUNAT.

    No guarda montos: el monto es el de la operación de origen (pollitos del lote, ingreso de alimento a la bodega,
    gasto del lote o venta del cierre). Aquí van el documento y si la operación lleva IGV."""

    __tablename__ = "comprobantes"
    __table_args__ = (UniqueConstraint("origen", "origen_id", name="uq_comprobantes_origen"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    organizacion_id: Mapped[int] = mapped_column(ForeignKey("organizaciones.id"), index=True)
    origen: Mapped[str] = mapped_column(String(12))  # POLLITOS · ALIMENTO · GASTO · VENTA
    origen_id: Mapped[int] = mapped_column(Integer)
    tipo: Mapped[str] = mapped_column(String(2))  # código SUNAT: 01 factura, 03 boleta, 02 recibo por honorarios, 04 liquidación de compra, 12 ticket
    serie: Mapped[str] = mapped_column(String(4))
    numero: Mapped[str] = mapped_column(String(8))
    fecha_emision: Mapped[date] = mapped_column(Date)
    doc_tipo: Mapped[str] = mapped_column(String(1), default="")  # 6 RUC · 1 DNI · vacío
    doc_numero: Mapped[str] = mapped_column(String(11), default="")
    razon_social: Mapped[str] = mapped_column(String(160), default="")
    igv: Mapped[str] = mapped_column(String(10))  # GRAVADO (el total incluye 18 %) · EXONERADO · INAFECTO
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creado_en: Mapped[datetime] = mapped_column(DateTime)


class AdjuntoLote(Base):
    """Evidencia de la apertura del lote: guía de remisión, certificados y fotos.

    Se sube primero como temporal (sin lote) mientras se llena el formulario y se vincula al abrir el lote.
    """

    __tablename__ = "adjuntos_lote"

    id: Mapped[int] = mapped_column(primary_key=True)
    organizacion_id: Mapped[int] = mapped_column(ForeignKey("organizaciones.id"), index=True)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("lotes.id"), nullable=True, index=True)
    seccion: Mapped[str] = mapped_column(String(20))  # GALPON · GUIA · ORIGEN · VACUNAS · RECEPCION · BAJAS · CONSUMO · PESAJE
    # Solo en BAJAS, CONSUMO y PESAJE: el registro del día al que pertenece.
    registro_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    nombre: Mapped[str] = mapped_column(String(160))
    tipo: Mapped[str] = mapped_column(String(40))
    tamano: Mapped[int] = mapped_column(Integer)
    ruta: Mapped[str] = mapped_column(String(200))
    subido_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    subido_en: Mapped[datetime] = mapped_column(DateTime)



class CorreccionRegistro(Base):
    """Cada cambio a un registro diario ya guardado: qué campos (antes y después), quién, cuándo y por qué.
    El registro queda con los valores nuevos; esta tabla es su historial y no se modifica."""

    __tablename__ = "correcciones_registro"

    id: Mapped[int] = mapped_column(primary_key=True)
    registro_id: Mapped[int] = mapped_column(ForeignKey("registros_diarios.id"), index=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    creada_en: Mapped[datetime] = mapped_column(DateTime)
    # JSON {campo: [antes, después]}.
    cambios: Mapped[str] = mapped_column(Text)
    motivo: Mapped[str] = mapped_column(Text, default="")
    # 1 = pasadas las 24 h: la hizo el productor con motivo obligatorio.
    fuera_de_plazo: Mapped[int] = mapped_column(Integer, default=0)
