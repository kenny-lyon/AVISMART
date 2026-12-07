import math
from datetime import date, datetime, time, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from . import catalogo, estandares
from .models import Alerta, Configuracion, CorreccionRegistro, FaseAlimento, Galpon, Granja, LecturaAmbiental, Lote, RegistroDiario, RevisionBajas, Tratamiento, Vacunacion

# Curva de peso de cada línea: la tabla diaria del manual (ver estandares.py). Estos puntos semanales son para el gráfico.
CURVAS = {linea: [(d, t[d][0]) for d in range(0, estandares.ULTIMO_DIA + 1, 7)] for linea, t in estandares.TABLAS.items()}
LINEAS = tuple(CURVAS)
# Nombres antiguos de las líneas (lotes registrados antes).
ALIAS_LINEA = estandares.ALIAS


def normalizar_linea(linea: str) -> str:
    return estandares.normalizar(linea)


def peso_esperado(dia: int, linea: str = "Ross 308") -> float:
    """Peso del manual de la línea a esa edad (las líneas sin tabla usan la de Ross 308)."""
    valor = estandares.peso(linea, dia)
    return valor if valor is not None else estandares.peso("Ross 308", dia)


HORAS_CORRECCION = 24


def plazo_correccion(registro: RegistroDiario) -> datetime:
    """Hasta cuándo se corrige un registro sin trámite: 24 h desde que se guardó (los anteriores a esta regla no
    guardaron la hora: desde el fin de su día)."""
    return (registro.creado_en or datetime.combine(registro.fecha, time(23, 59))) + timedelta(hours=HORAS_CORRECCION)


def dia_vida(lote: Lote, hoy: date | None = None) -> int:
    hoy = hoy or lote.fecha_cierre or date.today()
    return max(0, (hoy - lote.fecha_ingreso).days)


def rango_temperatura(dia: int) -> tuple[float, float]:
    if dia <= 7:
        return (31.0, 34.0)
    if dia <= 14:
        return (28.0, 31.0)
    if dia <= 21:
        return (25.0, 29.0)
    if dia <= 28:
        return (23.0, 27.0)
    return (20.0, 25.0)


UMBRAL_PCT = 0.4  # % de las aves vivas que mueren en un día: 20 aves en un lote de 5000


def clave_umbral(organizacion_id: int | None) -> str:
    # El umbral es un porcentaje (antes eran aves fijas, con la clave «mortalidad_diaria»: ya no se usa).
    return f"mortalidad_pct:{organizacion_id}" if organizacion_id else "mortalidad_pct"


def umbral_pct(db: Session, organizacion_id: int | None = None) -> float:
    """Umbral de mortalidad diaria de la organización, en % de las aves vivas."""
    row = db.get(Configuracion, clave_umbral(organizacion_id)) if organizacion_id else None
    try:
        return float(row.valor) if row else UMBRAL_PCT
    except ValueError:
        return UMBRAL_PCT


def umbral_aves(pct: float, vivas: int) -> int:
    """Aves muertas en un día a partir de las cuales (sin incluirlas) se avisa, para ese número de aves vivas."""
    return max(1, math.ceil(vivas * pct / 100)) if vivas > 0 else 1


def vivas_al_inicio(lote: Lote, fecha: date) -> int:
    """Aves vivas al empezar ese día (antes de las bajas del día)."""
    return lote.poblacion_inicial - sum(r.mortalidad for r in lote.registros if r.fecha < fecha)


def organizacion_del_lote(lote: Lote) -> int | None:
    if lote.galpon is None or lote.galpon.granja is None:
        return None
    return lote.galpon.granja.organizacion_id


def _existe_alerta(db: Session, lote_id: int, tipo: str, hoy: date, motivo: str = "") -> bool:
    """¿Ya hay una alerta de este tipo para ese día? Se compara con el día al que corresponde, no con cuándo se creó:
    un registro atrasado no debe tapar la alerta del día de hoy."""
    consulta = db.query(Alerta).filter(
        Alerta.lote_id == lote_id,
        Alerta.tipo == tipo,
        Alerta.fecha_ref == hoy,
    )
    if motivo:
        consulta = consulta.filter(Alerta.mensaje.startswith(motivo))
    encontrada = consulta.first()
    return encontrada is not None


def _crear(db: Session, lote_id: int, tipo: str, mensaje: str, veterinario: bool, vacuna_id: int | None = None) -> Alerta:
    alerta = Alerta(
        lote_id=lote_id,
        tipo=tipo,
        mensaje=mensaje,
        estado="NUEVA",
        requiere_veterinario=1 if veterinario else 0,
        observacion="",
        creada_en=datetime.now(),
        vacuna_id=vacuna_id,
    )
    db.add(alerta)
    return alerta


def evaluar_registro(db: Session, lote: Lote, registro: RegistroDiario) -> list[Alerta]:
    nuevas: list[Alerta] = []
    hoy = registro.fecha
    pct = umbral_pct(db, organizacion_del_lote(lote))
    vivas = vivas_al_inicio(lote, hoy)
    umbral = umbral_aves(pct, vivas)

    if registro.mortalidad > umbral and not _existe_alerta(db, lote.id, "SALUD", hoy, "Mortalidad"):
        nuevas.append(
            _crear(
                db,
                lote.id,
                "SALUD",
                f"Mortalidad del {hoy:%d/%m/%Y}: {registro.mortalidad} aves ({registro.mortalidad / vivas * 100:.2f} % de las vivas). "
                f"El umbral es {pct:g} % ({umbral} aves).",
                True,
            )
        )

    anteriores = (
        db.query(RegistroDiario)
        .filter(RegistroDiario.lote_id == lote.id, RegistroDiario.fecha < hoy)
        .order_by(RegistroDiario.fecha.desc())
        .limit(3)
        .all()
    )
    if len(anteriores) == 3:
        consumos = (
            ("alimento", registro.alimento_kg, [r.alimento_kg for r in anteriores]),
            ("agua", registro.agua_l, [r.agua_l for r in anteriores]),
        )
        for nombre, actual, historial in consumos:
            promedio = sum(historial) / 3
            motivo = f"El {nombre}"
            if promedio > 0 and actual < promedio * 0.85 and not _existe_alerta(
                db, lote.id, "SALUD", hoy, motivo
            ):
                caida = round((1 - actual / promedio) * 100)
                nuevas.append(
                    _crear(
                        db,
                        lote.id,
                        "SALUD",
                        f"{motivo} cayó {caida}% frente al promedio de los últimos 3 días.",
                        True,
                    )
                )

    dia = (hoy - lote.fecha_ingreso).days
    esperado = peso_esperado(dia, lote.linea)
    if esperado > 0 and registro.peso_muestra_g > 0:
        desvio = abs(registro.peso_muestra_g - esperado) / esperado
        if desvio > 0.10 and not _existe_alerta(db, lote.id, "CRECIMIENTO", hoy, "Peso"):
            sentido = "por debajo" if registro.peso_muestra_g < esperado else "por encima"
            nuevas.append(
                _crear(
                    db,
                    lote.id,
                    "CRECIMIENTO",
                    f"Peso de muestra {registro.peso_muestra_g:.0f} g, {sentido} de la curva ({esperado:.0f} g).",
                    False,
                )
            )
    for alerta in nuevas:
        alerta.fecha_ref = hoy
    return nuevas


LIMITE_CO2_PPM = 3000
LIMITE_NH3_PPM = 25


def evaluar_clima(db: Session, lote: Lote, lectura: LecturaAmbiental) -> list[Alerta]:
    nuevas: list[Alerta] = []
    dia = dia_vida(lote, lectura.fecha_hora.date())
    tmin, tmax = rango_temperatura(dia)
    hoy = lectura.fecha_hora.date()
    if (lectura.temperatura < tmin or lectura.temperatura > tmax) and not _existe_alerta(
        db, lote.id, "AMBIENTE", hoy, "Temperatura"
    ):
        nuevas.append(
            _crear(
                db,
                lote.id,
                "AMBIENTE",
                f"Temperatura {lectura.temperatura:.1f} °C fuera del rango {tmin:.0f}–{tmax:.0f} °C del día {dia}.",
                False,
            )
        )
    if (lectura.humedad < 50 or lectura.humedad > 70) and not _existe_alerta(
        db, lote.id, "AMBIENTE", hoy, "Humedad"
    ):
        nuevas.append(
            _crear(
                db,
                lote.id,
                "AMBIENTE",
                f"Humedad {lectura.humedad:.0f}% fuera del rango 50–70% recomendado.",
                False,
            )
        )
    # Calidad del aire: solo si el sensor del galpón tiene esos módulos.
    if lectura.co2_ppm is not None and lectura.co2_ppm > LIMITE_CO2_PPM and not _existe_alerta(db, lote.id, "AMBIENTE", hoy, "CO₂"):
        nuevas.append(_crear(db, lote.id, "AMBIENTE", f"CO₂ de {lectura.co2_ppm:.0f} ppm: supera {LIMITE_CO2_PPM} ppm. Aumenta la ventilación.", False))
    if lectura.nh3_ppm is not None and lectura.nh3_ppm > LIMITE_NH3_PPM and not _existe_alerta(db, lote.id, "AMBIENTE", hoy, "Amoníaco"):
        nuevas.append(_crear(db, lote.id, "AMBIENTE", f"Amoníaco de {lectura.nh3_ppm:.0f} ppm: supera {LIMITE_NH3_PPM} ppm. Revisa la cama y la ventilación.", False))
    for alerta in nuevas:
        alerta.fecha_ref = hoy
    return nuevas


def _peso_estimado(puntos: list[tuple[int, float]], dia: int) -> float:
    """Peso de un ave a esa edad, interpolado entre el peso de llegada y los pesajes del lote."""
    for (d0, p0), (d1, p1) in zip(puntos, puntos[1:]):
        if d0 <= dia <= d1:
            return p0 if d1 == d0 else p0 + (p1 - p0) * (dia - d0) / (d1 - d0)
    return puntos[-1][1]


def conversion_del_lote(lote: Lote, registros: list[RegistroDiario], peso_inicial: float) -> dict:
    """Conversión alimenticia al día del último pesaje, con el alimento y las aves de ese mismo día.

    - FCR común: alimento ÷ kg que ganaron las aves vivas. El alimento que comieron las que murieron cuenta como perdido.
    - FCR ajustado por mortalidad: alimento ÷ (kg ganados por las vivas + kg que habían ganado las que murieron). El
      peso de cada baja se estima con los pesajes del lote al día en que murió. Mide cuánto aprovechan el alimento las
      aves, sin mezclarlo con la mortalidad."""
    regs = sorted(registros, key=lambda r: r.fecha)
    pesados = [r for r in regs if r.peso_muestra_g]
    vacio = {"fcr": None, "fcr_ajustado": None, "aves": lote.poblacion_inicial - sum(r.mortalidad for r in regs), "kg_muertas": 0.0}
    if not pesados:
        return vacio
    ultimo = pesados[-1]
    hasta = [r for r in regs if r.fecha <= ultimo.fecha]
    edad = lambda r: (r.fecha - lote.fecha_ingreso).days  # noqa: E731
    aves = max(lote.poblacion_inicial - sum(r.mortalidad for r in hasta), 0)
    alimento = sum(r.alimento_kg for r in hasta)
    kg_vivas = aves * max(ultimo.peso_muestra_g - peso_inicial, 0) / 1000
    puntos = [(0, peso_inicial)] + [(edad(r), r.peso_muestra_g) for r in pesados]
    kg_muertas = sum(r.mortalidad * max(_peso_estimado(puntos, edad(r)) - peso_inicial, 0) for r in hasta) / 1000
    if kg_vivas <= 0:
        return {**vacio, "aves": aves}
    return {"fcr": alimento / kg_vivas, "fcr_ajustado": alimento / (kg_vivas + kg_muertas), "aves": aves, "kg_muertas": kg_muertas}


DIAS_FCR_SEMANA = 7


def conversion_ultima_semana(lote: Lote, registros: list[RegistroDiario], peso_inicial: float) -> float | None:
    """FCR ajustado por mortalidad de los últimos 7 días: alimento de la semana ÷ kg ganados en la semana.

    Se mide entre el último pesaje y el pesaje de 7 días antes (o la llegada). Un FCR de un solo día no sirve: una
    diferencia de pocos gramos en la muestra lo dispara; en una semana ese error se diluye."""
    regs = sorted(registros, key=lambda r: r.fecha)
    pesados = [r for r in regs if r.peso_muestra_g]
    if not pesados:
        return None
    ultimo = pesados[-1]
    limite = ultimo.fecha - timedelta(days=DIAS_FCR_SEMANA)
    previos = [r for r in pesados if r.fecha <= limite]
    desde, peso_desde = (previos[-1].fecha, previos[-1].peso_muestra_g) if previos else (lote.fecha_ingreso, peso_inicial)
    if (ultimo.fecha - desde).days < DIAS_FCR_SEMANA:
        return None  # el lote aún no cumple una semana
    semana = [r for r in regs if desde < r.fecha <= ultimo.fecha]
    edad = lambda r: (r.fecha - lote.fecha_ingreso).days  # noqa: E731
    aves = max(lote.poblacion_inicial - sum(r.mortalidad for r in regs if r.fecha <= ultimo.fecha), 0)
    puntos = [(0, peso_inicial)] + [(edad(r), r.peso_muestra_g) for r in pesados]
    kg = aves * (ultimo.peso_muestra_g - peso_desde) / 1000
    kg += sum(r.mortalidad * max(_peso_estimado(puntos, edad(r)) - peso_desde, 0) for r in semana) / 1000
    if kg <= 0:
        return None
    return sum(r.alimento_kg for r in semana) / kg


def indicadores(db: Session, lote: Lote) -> dict:
    registros = (
        db.query(RegistroDiario)
        .filter(RegistroDiario.lote_id == lote.id)
        .order_by(RegistroDiario.fecha.asc())
        .all()
    )
    # Dictamen del veterinario sobre las bajas de cada día (para la tabla «Últimos días»).
    revisiones = {v.registro_id: v.dictamen for v in db.query(RevisionBajas).filter(RevisionBajas.lote_id == lote.id)}
    correcciones = dict(
        db.query(CorreccionRegistro.registro_id, func.count(CorreccionRegistro.id))
        .filter(CorreccionRegistro.lote_id == lote.id).group_by(CorreccionRegistro.registro_id).all()
    )
    muertes = sum(r.mortalidad for r in registros)
    aves = max(lote.poblacion_inicial - muertes, 0)
    mortalidad_pct = (muertes / lote.poblacion_inicial * 100) if lote.poblacion_inicial else 0
    alimento = sum(r.alimento_kg for r in registros)
    # El peso no se anota todos los días (0 = no se pesó): los indicadores van al último día pesado, con el
    # alimento consumido hasta ese día.
    pesados = [r for r in registros if r.peso_muestra_g]
    ultimo = pesados[-1] if pesados else None
    peso_inicial = lote.peso_llegada_g or peso_esperado(0, lote.linea)
    peso_actual = ultimo.peso_muestra_g if ultimo else peso_inicial
    dia = dia_vida(lote)
    dia_peso = (ultimo.fecha - lote.fecha_ingreso).days if ultimo else dia
    esperado = peso_esperado(dia, lote.linea)
    ganancia_g = peso_actual - peso_inicial
    conversion = conversion_del_lote(lote, registros, peso_inicial)
    fcr, fcr_ajustado = conversion["fcr"], conversion["fcr_ajustado"]
    fcr_semana = conversion_ultima_semana(lote, registros, peso_inicial)
    # FCR diario: la conversión acumulada (ajustada) al día de cada registro pesado.
    fcr_por_registro = {}
    for i, r in enumerate(registros[-8:], start=max(len(registros) - 8, 0)):
        if r.peso_muestra_g:
            valor = conversion_del_lote(lote, registros[: i + 1], peso_inicial)["fcr_ajustado"]
            fcr_por_registro[r.id] = round(valor, 2) if valor else None
    ganancia_diaria = (ganancia_g / dia_peso) if dia_peso else 0
    epef = None
    # El EPEF usa el FCR común (la fórmula estándar): la mortalidad ya entra por la viabilidad.
    if fcr and dia_peso and fcr > 0:
        viabilidad = (conversion["aves"] / lote.poblacion_inicial * 100) if lote.poblacion_inicial else 0
        epef = (viabilidad * (peso_actual / 1000)) / (dia_peso * fcr) * 100

    serie = []
    por_dia = {(r.fecha - lote.fecha_ingreso).days: r for r in registros}
    for d in range(0, dia + 1):
        reg = por_dia.get(d)
        serie.append(
            {
                "dia": d,
                "esperado": round(peso_esperado(d, lote.linea), 1),
                "peso": round(reg.peso_muestra_g, 1) if reg and reg.peso_muestra_g else None,
                "mortalidad": reg.mortalidad if reg else None,
            }
        )

    tmin, tmax = rango_temperatura(dia)
    lectura = None
    if lote.galpon is not None:
        lectura = (
            db.query(LecturaAmbiental)
            .filter(LecturaAmbiental.galpon_id == lote.galpon_id)
            .order_by(LecturaAmbiental.fecha_hora.desc())
            .first()
        )

    abiertas = (
        db.query(Alerta)
        .filter(Alerta.lote_id == lote.id, Alerta.estado != "ATENDIDA")
        .count()
    )

    return {
        "dia_vida": dia,
        "aves_vivas": aves,
        "muertes": muertes,
        "mortalidad_acumulada": round(mortalidad_pct, 2),
        "alimento_kg": round(alimento, 1),
        "peso_actual_g": round(peso_actual, 1),
        "peso_esperado_g": round(esperado, 1),
        "ganancia_diaria_g": round(ganancia_diaria, 1),
        "fcr": round(fcr, 2) if fcr else None,
        "fcr_ajustado": round(fcr_ajustado, 2) if fcr_ajustado else None,
        "kg_aves_muertas": round(conversion["kg_muertas"], 1),
        "fcr_semana": round(fcr_semana, 2) if fcr_semana else None,
        "epef": round(epef, 1) if epef else None,
        "temp_min": tmin,
        "temp_max": tmax,
        "alertas_abiertas": abiertas,
        "lectura": (
            {
                "temperatura": lectura.temperatura,
                "humedad": lectura.humedad,
                "origen": lectura.origen,
                "fecha_hora": lectura.fecha_hora.isoformat(timespec="minutes"),
                "temp_exterior": lectura.temp_exterior,
                "humedad_exterior": lectura.humedad_exterior,
                "co2_ppm": lectura.co2_ppm,
                "nh3_ppm": lectura.nh3_ppm,
            }
            if lectura
            else None
        ),
        "serie": serie,
        "registros": [
            {
                "id": r.id,
                "fecha": r.fecha.isoformat(),
                "mortalidad": r.mortalidad,
                "alimento_kg": r.alimento_kg,
                "alimento_sacos": r.alimento_sacos,
                "agua_l": r.agua_l,
                "peso_muestra_g": r.peso_muestra_g or None,
                "descartadas": r.descartadas or 0,
                "con_muestra": bool(r.muestra_pesos),
                "fcr": fcr_por_registro.get(r.id),
                "revision": revisiones.get(r.id),
                # Corrección: hasta cuándo sin trámite (24 h) y cuántas veces se corrigió.
                "plazo_correccion": plazo_correccion(r).isoformat(timespec="minutes"),
                "correcciones": correcciones.get(r.id, 0),
            }
            for r in reversed(registros[-8:])
        ],
    }


def fechas_tratamiento(inicio: date, dias_tratamiento: int, dias_carencia: int) -> tuple[date, date]:
    ultima = inicio + timedelta(days=max(dias_tratamiento, 1) - 1)
    libre = ultima + timedelta(days=max(dias_carencia, 0))
    return ultima, libre


# Etapas de una vacuna que todavía esperan una acción y quién la debe hacer.
ESPERA_VETERINARIO = "PENDIENTE"  # falta aprobar la fecha
ESPERA_APLICACION = "PROGRAMADA"  # falta aplicarla en el galpón


def _cuando(dias: int) -> str:
    return "hoy" if dias == 0 else f"hace {dias} día{'s' if dias != 1 else ''}"


def evaluar_vacunas_vencidas(
    db: Session, lote: Lote | None = None, organizacion_id: int | None = None
) -> list[Alerta]:
    """Crea un recordatorio por vacuna y por etapa cuando la fecha llegó y nadie actuó.

    Solo lotes activos. Si alguien atendió el recordatorio a mano, no se vuelve a crear
    para esa misma etapa; si la vacuna avanza de etapa y sigue atrasada, se crea el siguiente.
    """
    hoy = date.today()
    consulta = (
        db.query(Vacunacion)
        .join(Lote, Vacunacion.lote_id == Lote.id)
        .filter(
            Lote.estado == "ACTIVO",
            Vacunacion.estado.in_((ESPERA_VETERINARIO, ESPERA_APLICACION)),
            Vacunacion.fecha_programada <= hoy,
        )
    )
    if lote is not None:
        consulta = consulta.filter(Vacunacion.lote_id == lote.id)
    if organizacion_id is not None:
        consulta = (
            consulta.join(Galpon, Lote.galpon_id == Galpon.id)
            .join(Granja, Galpon.granja_id == Granja.id)
            .filter(Granja.organizacion_id == organizacion_id)
        )
    nuevas: list[Alerta] = []
    for vacuna in consulta.all():
        veterinario = vacuna.estado == ESPERA_VETERINARIO
        ya_existe = (
            db.query(Alerta)
            .filter(
                Alerta.tipo == "RECORDATORIO",
                Alerta.vacuna_id == vacuna.id,
                Alerta.requiere_veterinario == (1 if veterinario else 0),
            )
            .first()
        )
        if ya_existe:
            continue
        cuando = _cuando((hoy - vacuna.fecha_programada).days)
        fecha = vacuna.fecha_programada.strftime("%d/%m/%Y")
        if veterinario:
            mensaje = f"La vacuna {vacuna.nombre} estaba prevista para {cuando} ({fecha}) y su fecha aún no fue aprobada por el veterinario."
        else:
            mensaje = f"La vacuna {vacuna.nombre} debía aplicarse {cuando} ({fecha}) y no tiene registro de aplicación."
        nuevas.append(_crear(db, vacuna.lote_id, "RECORDATORIO", mensaje, veterinario, vacuna.id))
    return nuevas


def cerrar_recordatorios_vacuna(db: Session, vacuna: Vacunacion, motivo: str) -> None:
    """Cierra solo los recordatorios de esta vacuna (no los de otra con nombre parecido)."""
    for alerta in (
        db.query(Alerta)
        .filter(Alerta.tipo == "RECORDATORIO", Alerta.vacuna_id == vacuna.id, Alerta.estado != "ATENDIDA")
        .all()
    ):
        alerta.estado = "ATENDIDA"
        alerta.observacion = motivo


def cerrar_recordatorios_lote(db: Session, lote_id: int) -> None:
    """Al cerrar el lote se cierran todas sus alertas abiertas: ya no hay nada que atender en ese galpón."""
    for alerta in (
        db.query(Alerta)
        .filter(Alerta.lote_id == lote_id, Alerta.estado != "ATENDIDA")
        .all()
    ):
        alerta.estado = "ATENDIDA"
        alerta.observacion = "Se cerró con el lote."


def carencias_activas(db: Session, lote_id: int, referencia: date | None = None) -> list[dict]:
    """Tratamientos cuya carencia sigue vigente en la fecha de referencia (por defecto hoy).

    Para cerrar el lote, la referencia es la fecha de faena. Los tratamientos observados por el
    veterinario también cuentan: el medicamento ya se aplicó y deja residuos igual.
    """
    dia = referencia or date.today()
    filas = (
        db.query(Tratamiento)
        # Un tratamiento indicado que todavía no se inicia no deja residuos.
        .filter(Tratamiento.lote_id == lote_id, Tratamiento.estado != "INDICADO")
        .order_by(Tratamiento.fecha_inicio.desc())
        .all()
    )
    activas = []
    for tratamiento in filas:
        ultima, libre = fechas_tratamiento(
            tratamiento.fecha_inicio,
            tratamiento.dias_tratamiento,
            tratamiento.dias_carencia,
        )
        if dia < libre:
            activas.append(
                {
                    "id": tratamiento.id,
                    "medicamento": tratamiento.medicamento,
                    "libre_faena": libre.isoformat(),
                    "dias_restantes": (libre - dia).days,
                    "estado": tratamiento.estado,
                }
            )
    return activas


def plan_alimento(db: Session, lote: Lote) -> list[FaseAlimento]:
    """Fases de alimento del lote; si aún no tiene plan, se crea el plan base del catálogo."""
    fases = db.query(FaseAlimento).filter(FaseAlimento.lote_id == lote.id).order_by(FaseAlimento.dia_desde).all()
    if not fases:
        fases = [
            FaseAlimento(lote_id=lote.id, nombre=f["nombre"], dia_desde=f["dia_desde"], dia_hasta=f["dia_hasta"],
                         presentacion=f["presentacion"], producto="")
            for f in catalogo.FASES_ALIMENTO
        ]
        db.add_all(fases)
        db.flush()
    return fases


def fase_del_dia(fases: list[FaseAlimento], dia: int) -> FaseAlimento | None:
    for fase in fases:
        if fase.dia_desde <= dia <= fase.dia_hasta:
            return fase
    return fases[-1] if fases and dia > fases[-1].dia_hasta else None
