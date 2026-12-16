"""Prepara la organización «Demostración» con una campaña completa para presentar AviSmart.

Todas las fechas se calculan desde HOY, así que conviene ejecutarlo el día de la presentación:

    cd backend
    .\\.venv\\Scripts\\python.exe -m app.demo_docente

Deja:
  - Granja avícola con ubigeo y punto en el mapa (Juliaca, San Román, Puno).
  - Galpón 01: lote Cobb 500 ACTIVO en el día 40 (saca prevista a los 42 días), con registros diarios,
    clima, alertas atendidas y una abierta, vacunas con su ciclo completo (una por revisar) y un tratamiento
    con la carencia ya cumplida.
  - Galpón 02: campaña anterior Ross 308 CERRADA, con su resultado económico y reportes.
  - Galpón 03: libre, para abrir un lote en vivo.
  - Tres campañas cerradas más antiguas (Cobb 500, Ross 308 con brote, Hubbard con heladas) para el comparativo.
Solo toca los datos productivos de «Demostración»; las cuentas y los demás clientes no se modifican.
Antes de cambiar nada guarda una copia de la base en backend/respaldos/.
"""
import json
import math
import random
import shutil
import uuid
from datetime import date, datetime, time, timedelta
from pathlib import Path

from .baja_cliente import _consultas
from .evidencias import carpeta as carpeta_adjuntos
from .inventario import crear_inicial as crear_bodega_inicial
from .db import DB_PATH, ES_SQLITE, SessionLocal, engine
from .logic import evaluar_clima, evaluar_registro, fase_del_dia, peso_esperado, plan_alimento, rango_temperatura
from .models import (
    AdjuntoLote,
    Alerta,
    Bodega,
    CambioAlimento,
    CierreLote,
    Comprobante,
    CorreccionRegistro,
    EnvioBajas,
    FaseAlimento,
    Galpon,
    GastoLote,
    Granja,
    LecturaAmbiental,
    Lote,
    MovimientoBodega,
    Organizacion,
    IngresoMedicamento,
    InspeccionBioseguridad,
    SalidaMedicamento,
    LimpiezaGalpon,
    MedicionOxigeno,
    MuestraLaboratorio,
    PlanVacunaCliente,
    ProtocoloTratamiento,
    RegistroDiario,
    RevisionBajas,
    Tratamiento,
    Usuario,
    Vacunacion,
    VisitaTecnica,
)
from .pesaje import estadisticas
from .security import establecer_clave, verify_password

CLAVE_DEMO = "avismart123"
CUENTAS_DEMO = ("productor@avismart.local", "operario@avismart.local", "veterinario@avismart.local")
# Consumo diario de alimento por ave (g): referencia de las guías + 12 % por la altura (sierra).
CONSUMO = [(1, 13), (7, 35), (14, 67), (21, 106), (28, 146), (35, 181), (42, 206), (49, 222)]

rnd = random.Random(2026)
extra = random.Random(7)
muestras = random.Random(11)


def _interpolar(puntos, dia):
    if dia <= puntos[0][0]:
        return puntos[0][1]
    for (d0, v0), (d1, v1) in zip(puntos, puntos[1:]):
        if dia <= d1:
            return v0 + (v1 - v0) * (dia - d0) / (d1 - d0)
    return puntos[-1][1]


def _muestra_semanal(dia: int, peso: float) -> dict:
    """Pesaje semanal: en grupo hasta el día 21 y ave por ave después (50 aves, CV entre 6,5 y 9,5 %).
    La muestra se centra en `peso` para no cambiar el peso del registro que cita el flujo de prueba."""
    if dia <= 21:
        grupos = [{"aves": 10, "kg": round(peso * 10 / 1000, 2)} for _ in range(5)]
        return {"muestra_aves": 50, "muestra_pesos": json.dumps({"grupos": grupos})}
    cv = muestras.uniform(6.5, 9.5) / 100
    crudos = [muestras.gauss(peso, peso * cv) for _ in range(50)]
    ajuste = peso - sum(crudos) / len(crudos)
    pesos = [round(p + ajuste) for p in crudos]
    e = estadisticas(pesos)
    return {"muestra_aves": 50, "muestra_cv": e["cv"], "uniformidad_pct": e["uniformidad"], "muestra_pesos": json.dumps({"mixto": pesos})}


def _medicamentos_demo(db, organizacion_id: int, lotes: list, hoy: date, operario: Usuario):
    """Almacén de medicamentos: los usados en los tratamientos (con trazabilidad), uno por vencer, uno vencido y uno sin usar."""
    db.flush()
    tratamientos = {t.medicamento: t for t in db.query(Tratamiento).filter(Tratamiento.lote_id.in_([l.id for l in lotes]))}
    # Números de registro de ejemplo (ficticios), con el formato que traen las etiquetas.
    for medicamento, lote_fab, ingreso_atras, vence_en, cantidad, unidad, usos, registro in (
        ("Amoxicilina", "AMX-2403", 95, 400, 2, "kg", [("Amoxicilina", 1.4)], "F.15.05.N.0318"),
        ("Enrofloxacina 10 %", "EN2409B", 20, 540, 2, "L", [("Enrofloxacina 10 %", 1.2)], "F.04.02.I.0927"),
        ("Doxiciclina", "DX-1187", 60, 20, 1, "kg", [], "F.15.05.N.0544"),
        ("Vitaminas AD3E + electrolitos", "VT-0921", 150, -5, 3, "L", [("Descarte", 0)], "A.12.07.N.0061"),
        ("Toltrazuril", "TZ-5530", 30, 700, 1, "L", [], "F.16.03.I.0712"),
    ):
        ingreso = IngresoMedicamento(
            organizacion_id=organizacion_id, medicamento=medicamento, lote_fabricante=lote_fab, vencimiento=hoy + timedelta(days=vence_en),
            cantidad=cantidad, unidad=unidad, proveedor="Distribuidora Veterinaria del Sur", registro_senasa=registro,
            documento=f"F001-{2000 + ingreso_atras}", fecha_ingreso=hoy - timedelta(days=ingreso_atras), usuario_id=operario.id,
            creado_en=_momento(hoy - timedelta(days=ingreso_atras), 10))
        db.add(ingreso)
        db.flush()
        for destino, usado in usos:
            t = tratamientos.get(destino)
            if t and usado:
                db.add(SalidaMedicamento(ingreso_id=ingreso.id, fecha=t.fecha_inicio, cantidad=usado, tratamiento_id=t.id, motivo="",
                                         usuario_id=operario.id, creado_en=_momento(t.fecha_inicio, 8)))
    # Las vitaminas vencidas se usaron en parte antes de vencer (estrés por calor), sin tratamiento registrado.
    vitaminas = db.query(IngresoMedicamento).filter(IngresoMedicamento.organizacion_id == organizacion_id,
                                                    IngresoMedicamento.lote_fabricante == "VT-0921").one()
    db.add(SalidaMedicamento(ingreso_id=vitaminas.id, fecha=hoy - timedelta(days=120), cantidad=2, tratamiento_id=None,
                             motivo="Estrés por calor en la campaña anterior", usuario_id=operario.id, creado_en=_momento(hoy - timedelta(days=120), 8)))


def _bioseguridad_demo(db, granja: Granja, galpones: list, hoy: date, operario: Usuario, veterinario: Usuario):
    """Dos inspecciones (con mejora) y la limpieza completa de los galpones 02 y 03 tras su último lote."""
    from .bioseguridad import TODOS, puntaje
    for atras, fallas, nota in (
        (62, {"Registro de visitas al día", "Arco o rodiluvio de desinfección de vehículos operativo", "Mallas antipájaros completas",
              "Cama seca, sin zonas apelmazadas"}, "Reparar mallas del galpón 02 y habilitar el arco de desinfección antes del próximo lote."),
        (10, {"Arco o rodiluvio de desinfección de vehículos operativo", "Cama seca, sin zonas apelmazadas"},
         "Mejoró el control de visitas y las mallas. Falta el arco de desinfección; la cama junto a bebederos sigue húmeda."),
    ):
        respuestas = {p: ("NO" if p in fallas else "SI") for p in TODOS}
        respuestas["Sin otras aves ni animales domésticos dentro de la granja"] = "SI"
        db.add(InspeccionBioseguridad(granja_id=granja.id, fecha=hoy - timedelta(days=atras), respuestas=json.dumps(respuestas),
                                      puntaje=puntaje(respuestas), observaciones=nota, usuario_id=veterinario.id,
                                      creada_en=_momento(hoy - timedelta(days=atras), 11)))
    db.flush()
    for galpon in galpones[1:]:
        ultimo = db.query(Lote).filter(Lote.galpon_id == galpon.id, Lote.estado == "CERRADO").order_by(Lote.fecha_cierre.desc()).first()
        if ultimo is None:
            continue
        salida = ultimo.fecha_cierre
        pasos = {"retiro_cama": 1, "lavado": 3, "desinfeccion": 4, "roedores": 4, "encalado": 6, "cama_nueva": 12, "desinfeccion_final": 13}
        db.add(LimpiezaGalpon(galpon_id=galpon.id, pasos=json.dumps({p: (salida + timedelta(days=d)).isoformat() for p, d in pasos.items()}),
                              desinfectante="Amonio cuaternario 1:200 y cal viva en pisos", observaciones="",
                              usuario_id=operario.id, creada_en=_momento(salida + timedelta(days=13), 16)))


def _laboratorio_demo(db, lote: Lote, hoy: date, veterinario: Usuario):
    """Serologías al día 1 (anticuerpos maternos) y al día 28 (respuesta a la vacuna), el cultivo del brote, el agua y una muestra pendiente."""
    ingreso = lote.fecha_ingreso
    lab = "Laboratorio de diagnóstico veterinario (Arequipa)"
    def muestra(tipo, prueba, dia, n, motivo, dias_resultado=None, titulos=None, resultado=None, detalle="", interpretacion=""):
        toma = ingreso + timedelta(days=dia)
        db.add(MuestraLaboratorio(
            lote_id=lote.id, tipo=tipo, prueba=prueba, laboratorio=lab, fecha_toma=toma, muestras=n, motivo=motivo,
            estado="RESULTADO" if dias_resultado is not None else "ENVIADA",
            fecha_resultado=toma + timedelta(days=dias_resultado) if dias_resultado is not None else None,
            titulos=json.dumps(titulos) if titulos else None, resultado=resultado, detalle=detalle, interpretacion=interpretacion,
            veterinario_id=veterinario.id, creada_en=_momento(toma, 10)))
    muestra("SEROLOGIA", "ELISA Newcastle", 1, 20, "Anticuerpos maternos al llegar.", 5,
            [4200, 5100, 3900, 6100, 4800, 2900, 5600, 4400, 3700, 5200, 4600, 3300, 6800, 4100, 5000, 3600, 4900, 5400, 2700, 4300],
            interpretacion="Buena inmunidad materna y pareja: confirma la vacunación al día 1 y el refuerzo al día 18.")
    muestra("SEROLOGIA", "ELISA Newcastle", 28, 20, "Respuesta al refuerzo La Sota del día 18.", 5,
            [6400, 7100, 5900, 6800, 7600, 5200, 6900, 6100, 7300, 5800, 6600, 7000, 6200, 5500, 7800, 6300, 6700, 5700, 7200, 6000],
            interpretacion="Seroconversión clara frente al día 1 y CV bajo: la vacuna llegó pareja a todo el lote.")
    muestra("SEROLOGIA", "ELISA Gumboro (IBD)", 1, 20, "Anticuerpos maternos para definir la fecha de vacunación.", 5,
            [5300, 6100, 4700, 5800, 3900, 6400, 5100, 4500, 5600, 4900, 6700, 4200, 5400, 5900, 3600, 5000, 6200, 4800, 5500, 4400],
            interpretacion="Maternos altos: se vacuna al día 14 con cepa intermedia, como indica el plan.")
    muestra("SEROLOGIA", "ELISA Gumboro (IBD)", 28, 20, "Respuesta a las dosis de los días 14 y 21.", 5,
            [3100, 4600, 2200, 5200, 3800, 1900, 4400, 2800, 5600, 3300, 2500, 4900, 3600, 1700, 4200, 3000, 5300, 2600, 3900, 4100],
            interpretacion="Respuesta presente, menos pareja que la de Newcastle: en la próxima campaña revisar el cloro del agua al vacunar y que se consuma en 2 horas.")
    muestra("BACTERIOLOGIA", "Cultivo y antibiograma (E. coli)", 24, 4, "Brote del día 24: hígado y sacos aéreos de 4 aves.", 3,
            resultado="POSITIVO", detalle="E. coli aislada. Sensible a enrofloxacina, florfenicol y amoxicilina; resistente a oxitetraciclina y doxiciclina.",
            interpretacion="Confirma la colibacilosis. La enrofloxacina indicada es adecuada; no usar tetraciclinas en este galpón.")
    muestra("AGUA", "Análisis microbiológico del agua", 30, 2, "Control del agua tras el brote (tanque y final de línea).", 4,
            resultado="NEGATIVO", detalle="Coliformes totales y E. coli no detectados.",
            interpretacion="Agua apta. Mantener la cloración en 3 ppm.")
    muestra("SEROLOGIA", "ELISA Bronquitis infecciosa (IBV)", (hoy - ingreso).days - 2, 20, "Control antes de la saca.")


def _protocolos_demo(db, organizacion_id: int, veterinario: Usuario):
    """Recetas modelo del veterinario y el plan de vacunación del cliente (el mismo que siguió el lote actual)."""
    for diagnostico, medicamento, dosis, dias, carencia, indicaciones in (
        ("Colibacilosis", "Enrofloxacina 10 %", "10 mg/kg", 5, 7, "Solo con necropsia compatible. Retirar la cama húmeda y revisar bebederos."),
        ("Enfermedad respiratoria crónica", "Doxiciclina", "20 mg/kg", 5, 7, "Mejorar la ventilación mínima en la noche."),
        ("Enteritis necrótica", "Amoxicilina", "20 mg/kg", 5, 3, "Revisar la calidad del alimento y la humedad de la cama."),
        ("Coccidiosis clínica", "Toltrazuril", "7 mg/kg", 2, 18, "Ojo con la carencia larga: no usar en la última semana."),
        ("Estrés por calor o por vacunación", "Vitaminas AD3E + electrolitos", "1 ml/L de agua", 3, 0, ""),
    ):
        db.add(ProtocoloTratamiento(organizacion_id=organizacion_id, diagnostico=diagnostico, medicamento=medicamento, dosis=dosis,
                                    via="Agua de bebida", dias=dias, carencia=carencia, indicaciones=indicaciones,
                                    creado_por=veterinario.id, creado_en=datetime.now()))
    for vacuna, dia, nota in (("Gumboro (cepa intermedia)", 14, ""), ("Bronquitis infecciosa (H120 refuerzo)", 14, ""),
                              ("Newcastle La Sota (refuerzo)", 18, ""), ("Gumboro (intermedia plus)", 21, "Zona con antecedentes de Gumboro.")):
        db.add(PlanVacunaCliente(organizacion_id=organizacion_id, vacuna=vacuna, dia=dia, nota=nota))


def _visitas_demo(db, lote: Lote, hoy: date, veterinario: Usuario):
    """Visitas técnicas: una por el brote del día 24 (leída), una de rutina (sin leer) y una programada para mañana."""
    ingreso = lote.fecha_ingreso
    db.add(VisitaTecnica(
        lote_id=lote.id, veterinario_id=veterinario.id, fecha=ingreso + timedelta(days=25), estado="REALIZADA", motivo="BAJAS",
        motivo_detalle="Bajas del día 24: 28 aves.", estado_lote="ENFERMO", aves_muestra=10,
        puntuaciones=json.dumps({"pododermatitis": [7, 2, 1], "marcha": [6, 2, 1, 1, 0, 0]}),
        aves_necropsia=6, necropsia=json.dumps({"Aerosaculitis": 4, "Enteritis": 2, "Hígado graso o pálido": 3}),
        instalaciones=json.dumps({"cama": "REGULAR", "bebederos": "MAL", "ventilacion": "BIEN", "amoniaco": "REGULAR"}),
        hallazgos="Aerosaculitis fibrinosa y perihepatitis compatibles con colibacilosis. Bebederos goteando en la zona norte.",
        recomendaciones="Iniciar enrofloxacina 10 mg/kg en el agua por 5 días (ya indicada). Regular la presión de los bebederos y retirar la cama húmeda.",
        leida_en=_momento(ingreso + timedelta(days=25), 18), creada_en=_momento(ingreso + timedelta(days=24), 19),
        realizada_en=_momento(ingreso + timedelta(days=25), 12)))
    db.add(VisitaTecnica(
        lote_id=lote.id, veterinario_id=veterinario.id, fecha=ingreso + timedelta(days=35), estado="REALIZADA", motivo="RUTINA",
        estado_lote="SANO", aves_muestra=20,
        puntuaciones=json.dumps({"pododermatitis": [12, 6, 2], "marcha": [11, 5, 3, 1, 0, 0], "tarso": [17, 3, 0], "plumaje": [10, 6, 4, 0]}),
        aves_necropsia=3, necropsia=json.dumps({"Síndrome ascítico": 1}),
        instalaciones=json.dumps({"cama": "REGULAR", "bebederos": "BIEN", "comederos": "BIEN", "ventilacion": "REGULAR", "temperatura": "BIEN"}),
        hallazgos="Lote recuperado del cuadro respiratorio. Una baja con ascitis: esperable a 3849 m de altitud.",
        recomendaciones="Mantener la ventilación mínima en las noches frías y voltear la cama en la zona de bebederos dos veces por semana.",
        creada_en=_momento(ingreso + timedelta(days=35), 9), realizada_en=_momento(ingreso + timedelta(days=35), 11)))
    db.add(VisitaTecnica(lote_id=lote.id, veterinario_id=veterinario.id, fecha=hoy + timedelta(days=1), estado="PROGRAMADA", motivo="RUTINA",
                         motivo_detalle="Revisión antes de la saca: cojeras y pododermatitis.", creada_en=_momento(hoy, 8)))


def _historial(db, galpones: list, hoy: date, operario: Usuario, productor: Usuario, veterinario: Usuario):
    """Tres campañas cerradas más antiguas, para que el comparativo tenga con qué comparar."""
    campanas = (
        # galpón, línea, días antes de hoy, recibidos, eventos, precio del alimento, precio de venta, observación
        (0, "Cobb 500", 300, 5800, {}, 2.10, 6.00, "Buena campaña de verano."),
        (2, "Ross 308", 250, 4800, {12: {"muertes": 70}, 13: {"muertes": 55}}, 2.15, 5.80, "Brote respiratorio en la semana 2."),
        (1, "Hubbard", 200, 4900, {30: {"peso": 0.9}}, 2.20, 6.10, "Heladas en julio: retraso de peso en la semana 5."),
    )
    for indice, linea, atras, recibidos, eventos, precio_alimento, precio_venta, nota in campanas:
        ingreso = hoy - timedelta(days=atras)
        lote = Lote(galpon_id=galpones[indice].id, linea=linea, fecha_ingreso=ingreso, poblacion_inicial=recibidos - 30,
                    peso_objetivo_g=2900, proveedor="Redondos", guia=f"T002-{1000 + atras:06d}", sexo="MIXTO", cantidad_recibida=recibidos,
                    descarte_llegada=30, peso_llegada_g=42, precio_pollito=2.10, edad_saca_dias=42, observaciones="", estado="ACTIVO")
        db.add(lote)
        db.flush()
        alimento, peso, vivas = _campana(db, lote, 42, operario, productor, eventos)
        faena = ingreso + timedelta(days=42)
        peso_total = round(vivas * peso / 1000 * 0.98)
        costos = {"costo_pollitos": round(recibidos * 2.10, 2), "costo_alimento": round(alimento * precio_alimento, 2),
                  "costo_sanidad": 900.0, "otros_costos": 4300.0}
        ingreso_venta = round(peso_total * precio_venta, 2)
        total = round(sum(costos.values()), 2)
        db.add(CierreLote(lote_id=lote.id, fecha_cierre=faena, aves_vendidas=vivas, peso_total_kg=peso_total, precio_venta_kg=precio_venta,
                          peso_canal_kg=round(peso_total * 0.73, 1), ingreso_total=ingreso_venta, total_costos=total,
                          margen=round(ingreso_venta - total, 2), observaciones=nota, cerrado_por=productor.id,
                          created_at=_momento(faena, 17), **costos))
        lote.estado = "CERRADO"
        lote.fecha_cierre = faena
        _atender_alertas(db, lote, faena, productor, veterinario)


PRECIO_KG = {"Preinicio": 2.90, "Inicio": 2.70, "Crecimiento": 2.50, "Acabado": 2.40, "Retiro": 2.35}


def _bodega_demo(db, granja: Granja, lote: Lote, operario: Usuario, productor: Usuario):
    """Almacén de sacos de la granja con ingresos de 2 t por tipo de alimento, unos días antes de que se necesiten
    (deja alimento para unos 5 días), un conteo con un saco roto y los gastos de la campaña actual."""
    db.flush()
    bodega = crear_bodega_inicial(db, granja)
    db.flush()
    registros = db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id).order_by(RegistroDiario.fecha).all()
    por_fase: dict[str, list] = {}
    for r in registros:
        r.bodega_id = bodega.id
        por_fase.setdefault(r.fase_alimento or "Inicio", []).append(r)
    ultima = registros[-1].fase_alimento or "Inicio"
    guia = 4300
    for fase, lista in por_fase.items():
        total = sum(r.alimento_kg for r in lista) + (lista[-1].alimento_kg * 5 if fase == ultima else 0)
        partes = max(1, math.ceil(total / 2000))
        for i in range(partes):
            kg = math.ceil(total / partes / 50) * 50  # sacos de 50 kg
            # Cada entrega llega un día antes del tramo de la fase que cubre.
            llegada = max(lista[len(lista) * i // partes].fecha - timedelta(days=1), lote.fecha_ingreso)
            guia += 1
            db.add(MovimientoBodega(bodega_id=bodega.id, tipo="INGRESO", fecha=llegada, fase=fase, kg=kg, sacos=kg / 50,
                                    costo_total=round(kg * PRECIO_KG.get(fase, 2.5), 2), proveedor="Molino del Altiplano",
                                    guia=f"EG01-{guia:06d}", detalle="", usuario_id=operario.id, creada_en=_momento(llegada, 9)))
    conteo = lote.fecha_ingreso + timedelta(days=30)
    db.add(MovimientoBodega(bodega_id=bodega.id, tipo="AJUSTE", fecha=conteo, fase="Crecimiento", kg=-50, sacos=None, costo_total=None,
                            proveedor="", guia="", detalle="Conteo físico: un saco roto por roedores", usuario_id=operario.id,
                            creada_en=_momento(conteo, 17)))
    for dia, categoria, monto, detalle in (
        (-3, "CAMA", 850.0, "Viruta de madera, 170 sacos"),
        (-1, "CALEFACCION", 620.0, "Gas de criadoras: precalentado y primera semana"),
        (0, "SANIDAD", 410.0, "Vacunas Gumboro y Newcastle de refuerzo"),
        (14, "CALEFACCION", 540.0, "Gas de criadoras: semanas 2 y 3"),
        (24, "SANIDAD", 380.0, "Enrofloxacina 10 % para el brote"),
        (30, "OPERARIO", 1300.0, "Sueldo del mes"),
        (30, "VETERINARIO", 600.0, "Honorarios: visitas del mes"),
        (30, "SERVICIOS", 210.0, "Luz del mes"),
    ):
        fecha = lote.fecha_ingreso + timedelta(days=dia)
        db.add(GastoLote(lote_id=lote.id, fecha=fecha, categoria=categoria, monto=monto, detalle=detalle, usuario_id=productor.id,
                         creada_en=_momento(fecha, 18)))


def _ruc(base: str) -> str:
    """RUC de ejemplo (ficticio) con su dígito verificador correcto."""
    from .sunat import ruc_valido

    return next(base + str(d) for d in range(10) if ruc_valido(base + str(d)))


def _bajas_demo(db, lote: Lote, hoy: date, operario: Usuario, veterinario: Usuario):
    """Bajas que envió el operario: las del brote (ya evaluadas, causa confirmada por el cultivo) y las de ayer,
    que esperan el dictamen del veterinario. Va después de _laboratorio_demo (usa el cultivo del brote)."""
    db.flush()
    registros = {(r.fecha - lote.fecha_ingreso).days: r for r in db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id)}
    brote = registros[24]
    db.add(EnvioBajas(registro_id=brote.id, lote_id=lote.id, usuario_id=operario.id,
                      signos=json.dumps(["Respiran con ruido, estornudan o boquean", "Decaídas, con plumas erizadas"], ensure_ascii=False),
                      observacion="Más bajas en la zona norte, junto a los bebederos que gotean.", enviado_en=_momento(brote.fecha, 8, 40)))
    cultivo = db.query(MuestraLaboratorio).filter(MuestraLaboratorio.lote_id == lote.id, MuestraLaboratorio.tipo == "BACTERIOLOGIA").one()
    revision = db.query(RevisionBajas).filter(RevisionBajas.registro_id == brote.id).one()
    revision.causa = "Enfermedad respiratoria"
    revision.metodo = "LABORATORIO"
    revision.muestra_id = cultivo.id
    revision.estado_causa = "CONFIRMADA"
    revision.causa_confirmada = "Colibacilosis u otra infección bacteriana"
    revision.confirmacion = "Cultivo de hígado y sacos aéreos: E. coli aislada, sensible a enrofloxacina."
    revision.confirmada_en = _momento(cultivo.fecha_resultado, 16)
    revision.confirmada_por = veterinario.id

    # Ayer: el operario manda las bajas con lo que vio; quedan en la bandeja del veterinario.
    ayer = registros.get((hoy - lote.fecha_ingreso).days - 1)
    if ayer is not None and ayer.mortalidad > 0:
        signos = ["Abdomen hinchado o con líquido"]
        nota = "Dos aves con el abdomen hinchado, del lado de las cortinas."
        db.add(EnvioBajas(registro_id=ayer.id, lote_id=lote.id, usuario_id=operario.id, signos=json.dumps(signos, ensure_ascii=False),
                          observacion=nota, enviado_en=_momento(ayer.fecha, 18, 10)))
        db.add(Alerta(lote_id=lote.id, tipo="SALUD", estado="NUEVA", requiere_veterinario=1, observacion="", fecha_ref=ayer.fecha,
                      creada_en=_momento(ayer.fecha, 18, 10),
                      mensaje=f"Bajas enviadas al veterinario: {ayer.mortalidad} aves del {ayer.fecha:%d/%m/%Y} ({operario.nombre}). "
                              f"Observado: {'; '.join(signos + [nota])}."))


def _correcciones_demo(db, lote: Lote, operario: Usuario, productor: Usuario):
    """Historial de correcciones: una del operario dentro de las 24 h y una del productor fuera de plazo, con su motivo."""
    db.flush()
    registros = {(r.fecha - lote.fecha_ingreso).days: r for r in db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id)}
    r = registros[38]
    db.add(CorreccionRegistro(registro_id=r.id, lote_id=lote.id, usuario_id=operario.id, creada_en=_momento(r.fecha, 19, 5),
                              cambios=json.dumps({"alimento_kg": [round(r.alimento_kg + 50, 1), r.alimento_kg]}),
                              motivo="Se anotó un saco de más.", fuera_de_plazo=0))
    r = registros[30]
    db.add(CorreccionRegistro(registro_id=r.id, lote_id=lote.id, usuario_id=productor.id, creada_en=_momento(r.fecha + timedelta(days=2), 10, 20),
                              cambios=json.dumps({"mortalidad": [max(r.mortalidad - 2, 0), r.mortalidad]}),
                              motivo="Faltaron las 2 bajas de la tarde: se revisó la hoja del galpón.", fuera_de_plazo=1))


def _sunat_demo(db, organizacion: Organizacion, lotes: list, productor: Usuario):
    """RUC de la empresa y comprobantes de ejemplo (ficticios). Quedan sin comprobante el sueldo, la última entrega
    de alimento y las campañas antiguas, para mostrar la columna «Falta comprobante»."""
    db.flush()
    organizacion.ruc = _ruc("2060487215")
    proveedores = {
        "pollitos": (_ruc("2060318842"), "Distribuidora de pollitos BB del Sur S.A.C."),
        "alimento": (_ruc("2060711250"), "Molino del Altiplano S.A.C."),
        "gas": (_ruc("2060245519"), "Distribuidora de gas Altiplano S.A.C."),
        "sanidad": (_ruc("2060139927"), "Distribuidora Veterinaria del Sur S.A.C."),
        "luz": (_ruc("2010450067"), "Empresa regional de electricidad S.A.A."),
        "veterinario": (_ruc("1042315678"), "Servicio veterinario (honorarios)"),
        "cama": ("42318765", "Aserradero Quispe"),
        "cliente": (_ruc("2060556341"), "Comercializadora de aves Juliaca S.A.C."),
    }
    numero = iter(range(1840, 9999))

    def anotar(origen, origen_id, fecha, tipo, serie, quien):
        documento, razon = proveedores[quien]
        db.add(Comprobante(organizacion_id=organizacion.id, origen=origen, origen_id=origen_id, tipo=tipo, serie=serie,
                           numero=str(next(numero)), fecha_emision=fecha, doc_tipo="6" if len(documento) == 11 else "1",
                           doc_numero=documento, razon_social=razon, igv="INAFECTO" if tipo == "02" else "GRAVADO",
                           usuario_id=productor.id, creado_en=_momento(fecha, 19)))

    for lote in lotes:
        anotar("POLLITOS", lote.id, lote.fecha_ingreso, "01", "F001", "pollitos")
        if lote.cierre is not None:
            anotar("VENTA", lote.cierre.id, lote.cierre.fecha_cierre, "01", "F001", "cliente")
        gastos = {"CAMA": ("03", "B001", "cama"), "CALEFACCION": ("01", "F002", "gas"), "SANIDAD": ("01", "F003", "sanidad"),
                  "SERVICIOS": ("01", "S001", "luz"), "VETERINARIO": ("02", "E001", "veterinario")}
        for g in db.query(GastoLote).filter(GastoLote.lote_id == lote.id):
            if g.categoria in gastos:
                tipo, serie, quien = gastos[g.categoria]
                anotar("GASTO", g.id, g.fecha, tipo, serie, quien)
    entregas = (db.query(MovimientoBodega).join(Bodega, MovimientoBodega.bodega_id == Bodega.id).join(Granja, Bodega.granja_id == Granja.id)
                .filter(Granja.organizacion_id == organizacion.id, MovimientoBodega.tipo == "INGRESO", MovimientoBodega.costo_total.isnot(None))
                .order_by(MovimientoBodega.fecha).all())
    for m in entregas[:-1]:
        anotar("ALIMENTO", m.id, m.fecha, "01", "F004", "alimento")


def _momento(dia: date, hora: int, minuto: int = 0) -> datetime:
    return datetime.combine(dia, time(hora, minuto))


def _respaldar() -> Path:
    if not ES_SQLITE:  # PostgreSQL: la copia de seguridad completa (volcado + evidencias)
        from .respaldo import crear_respaldo

        return crear_respaldo(engine, "antes_demo_docente")
    destino = Path(DB_PATH).parent / "respaldos" / f"avismart_antes_demo_docente_{datetime.now():%Y%m%d_%H%M%S}.db"
    destino.parent.mkdir(exist_ok=True)
    shutil.copy2(DB_PATH, destino)
    return destino


def _campana(db, lote: Lote, dias: int, operario: Usuario, productor: Usuario, eventos: dict) -> tuple[float, float, int]:
    """Registros diarios y clima del día 1 al `dias`. Devuelve (alimento total kg, peso final g, aves vivas)."""
    vivas = lote.poblacion_inicial
    fases = plan_alimento(db, lote)
    alimento_total = 0.0
    peso = lote.peso_llegada_g or 42
    for dia in range(1, dias + 1):
        fecha = lote.fecha_ingreso + timedelta(days=dia)
        evento = eventos.get(dia, {})
        tasa = 0.0024 if dia <= 3 else 0.0012 if dia <= 7 else 0.0006
        muertes = evento.get("muertes", max(0, round(vivas * tasa * rnd.uniform(0.6, 1.4))))
        vivas -= muertes
        alimento = round(vivas * _interpolar(CONSUMO, dia) * 1.12 * rnd.uniform(0.97, 1.03) / 1000, 1)
        agua = round(alimento * rnd.uniform(1.75, 1.9) * evento.get("agua", 1), 1)
        peso = round(peso_esperado(dia, lote.linea) * evento.get("peso", rnd.uniform(0.965, 1.0)))
        alimento_total += alimento
        registro = RegistroDiario(
            lote_id=lote.id,
            usuario_id=(productor if dia % 7 == 0 else operario).id,
            fecha=fecha,
            mortalidad=muertes,
            alimento_kg=alimento,
            agua_l=agua,
            peso_muestra_g=peso,
            fase_alimento=(fase_del_dia(fases, dia).nombre if fase_del_dia(fases, dia) else None),
            # Con otro generador, para no cambiar las cifras de la campaña que cita el flujo de prueba.
            descartadas=min(muertes, extra.randint(0, 1)),
            horas_luz=23 if dia <= 7 else 18,
            **(_muestra_semanal(dia, peso) if dia % 7 == 0 else {}),
        )
        db.add(registro)
        db.flush()
        for alerta in evaluar_registro(db, lote, registro):
            alerta.creada_en = _momento(fecha, 18, 30)
        db.flush()

        # Clima: una lectura en la mañana y otra en la tarde, dentro del rango salvo los días con evento.
        tmin, tmax = rango_temperatura(dia)
        for hora, ajuste in ((7, -0.6), (15, 0.6)):
            temperatura = evento.get("temperatura") if hora == 15 and "temperatura" in evento else round((tmin + tmax) / 2 + ajuste + rnd.uniform(-0.4, 0.4), 1)
            lectura = LecturaAmbiental(
                galpon_id=lote.galpon_id,
                fecha_hora=_momento(fecha, hora, rnd.randint(0, 50)),
                temperatura=temperatura,
                humedad=round(rnd.uniform(56, 66), 1),
                origen="SIMULADO",
            )
            db.add(lectura)
            db.flush()
            for alerta in evaluar_clima(db, lote, lectura):
                alerta.creada_en = lectura.fecha_hora
            db.flush()
    return alimento_total, peso, vivas


def _vacuna(db, lote, nombre, dia, estado, operario, veterinario, incubadora=False, nota=""):
    fecha = lote.fecha_ingreso + timedelta(days=dia)
    db.add(
        Vacunacion(
            lote_id=lote.id,
            nombre=nombre,
            fecha_programada=fecha,
            estado=estado,
            observacion="Aplicación conforme." if estado == "VALIDADA" else "",
            aprobada_por=None if incubadora else veterinario.id,
            fecha_aplicacion=fecha,
            aplicada_por=operario.id,
            nota_aplicacion=nota or (f"Aplicada en la incubadora ({lote.proveedor})." if incubadora else "Aplicada en el galpón."),
            validado_por=veterinario.id if estado == "VALIDADA" else None,
        )
    )


def _atender_alertas(db, lote: Lote, hasta: date, productor: Usuario, veterinario: Usuario):
    notas = {
        "SALUD": "Necropsia de 5 aves: lesiones compatibles con colibacilosis. Se indicó Enrofloxacina por 5 días.",
        "CRECIMIENTO": "Se revisó la muestra y el comedero; se ajustó la altura de comederos y la ventilación.",
        "AMBIENTE": "Se regularon las cortinas y la criadora; la temperatura volvió al rango.",
    }
    for alerta in db.query(Alerta).filter(Alerta.lote_id == lote.id):
        if alerta.creada_en.date() <= hasta:
            alerta.estado = "ATENDIDA"
            alerta.observacion = notas.get(alerta.tipo, "Revisado.")
            alerta.atendida_por = (veterinario if alerta.requiere_veterinario else productor).id


def _oximetria(db, lote: Lote, dias: int, veterinario: Usuario):
    """Una medición semanal del veterinario; la saturación baja poco a poco con la edad, sin caídas bruscas."""
    for semana, dia in enumerate(range(7, dias + 1, 7)):
        promedio = round(88 - semana * 0.9 + extra.uniform(-0.5, 0.5), 1)
        db.add(MedicionOxigeno(lote_id=lote.id, fecha=lote.fecha_ingreso + timedelta(days=dia), aves_medidas=10, spo2_promedio=promedio,
                               spo2_minimo=round(promedio - extra.uniform(3, 6), 1), nota="", veterinario_id=veterinario.id))


def _revisar_bajas(db, lote: Lote, hasta: date, veterinario: Usuario):
    """Dictamen del veterinario en los días con bajas hasta `hasta`; los más recientes quedan por revisar."""
    for registro in db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id, RegistroDiario.fecha <= hasta, RegistroDiario.mortalidad > 0):
        dia = (registro.fecha - lote.fecha_ingreso).days
        brote = registro.mortalidad > 20
        causa = ("Enfermedad respiratoria" if brote else "Onfalitis o mala calidad del pollito" if dia <= 7
                 else "Muerte súbita" if dia <= 21 else "Síndrome ascítico (mal de altura)")
        db.add(RevisionBajas(
            registro_id=registro.id, lote_id=lote.id, veterinario_id=veterinario.id,
            dictamen="BROTE" if brote else "NORMAL", causa=causa,
            observaciones="Necropsia de 5 aves: lesiones compatibles con colibacilosis. Se indica Enrofloxacina por 5 días." if brote else "",
            creada_en=_momento(registro.fecha, 17, 30),
        ))


def _pdf_demo(titulo: str, lineas: list[str]) -> bytes:
    """PDF sencillo de una página, para las evidencias de ejemplo."""
    from io import BytesIO

    from reportlab.lib.pagesizes import A5
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    hoja = canvas.Canvas(buffer, pagesize=A5)
    hoja.setFont("Helvetica-Bold", 14)
    hoja.drawString(40, 540, titulo)
    hoja.setFont("Helvetica", 10)
    for i, linea in enumerate(lineas):
        hoja.drawString(40, 510 - i * 18, linea)
    hoja.setFont("Helvetica-Oblique", 8)
    hoja.drawString(40, 40, "Documento de ejemplo para la demostración de AviSmart.")
    hoja.save()
    return buffer.getvalue()


def _evidencias_demo(db, lote: Lote, productor: Usuario) -> None:
    """Guía de remisión y certificado de vacunación de la incubadora, como si los hubiera subido el productor."""
    org = productor.organizacion_id
    documentos = [
        ("GUIA", f"guia_{lote.guia}.pdf", "GUÍA DE REMISIÓN " + (lote.guia or ""), [
            f"Remitente: Incubadora {lote.proveedor}",
            f"Fecha de traslado: {lote.fecha_ingreso:%d/%m/%Y}",
            f"Bienes: {lote.cantidad_recibida} pollitos BB {lote.linea}, sexo {lote.sexo.lower()}",
            "Destino: Granja avícola Santa Rosa, Juliaca (Puno)",
        ]),
        ("VACUNAS", "certificado_vacunacion.pdf", "CERTIFICADO DE VACUNACIÓN EN INCUBADORA", [
            f"Lote: {lote.cantidad_recibida} pollitos {lote.linea} · {lote.fecha_ingreso:%d/%m/%Y}",
            "Marek (HVT) · subcutánea",
            "Newcastle + Bronquitis (B1 + H120) · spray",
            "Firma: Médico veterinario de la incubadora",
        ]),
    ]
    for seccion, nombre, titulo, lineas in documentos:
        contenido = _pdf_demo(titulo, lineas)
        ruta = f"org_{org}/{uuid.uuid4().hex}.pdf"
        destino = carpeta_adjuntos() / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(contenido)
        db.add(AdjuntoLote(organizacion_id=org, lote_id=lote.id, seccion=seccion, nombre=nombre, tipo="application/pdf",
                           tamano=len(contenido), ruta=ruta, subido_por=productor.id,
                           subido_en=datetime.combine(lote.fecha_ingreso, time(9, 30))))


def preparar(respaldar: bool = True) -> None:
    """`respaldar=False` lo usa la demostración diaria (demo_diaria): ahí ya existe la copia automática del día."""
    hoy = date.today()
    respaldo = _respaldar() if respaldar else None
    db = SessionLocal()
    try:
        productor = db.query(Usuario).filter_by(email="productor@avismart.local").one()
        organizacion = db.get(Organizacion, productor.organizacion_id)
        operario = db.query(Usuario).filter_by(email="operario@avismart.local").one()
        veterinario = db.query(Usuario).filter_by(email="veterinario@avismart.local").one()

        # Cuentas de demostración activas y con la clave conocida.
        for usuario in db.query(Usuario).filter(Usuario.email.in_(CUENTAS_DEMO)):
            usuario.activo = 1
            if not verify_password(CLAVE_DEMO, usuario.password_hash) or usuario.debe_cambiar_clave:
                establecer_clave(usuario, CLAVE_DEMO, temporal=False)
        organizacion.estado = "ACTIVA"

        # Borra solo lo productivo de la organización (granjas, galpones, lotes y todo lo que cuelga de ellos).
        for nombre, consulta in _consultas(db, organizacion).items():
            if nombre not in ("usuarios", "configuracion", "intentos_login", "intentos_recuperacion", "accesos_usuario"):
                consulta.delete(synchronize_session=False)
        db.flush()
        shutil.rmtree(carpeta_adjuntos() / f"org_{organizacion.id}", ignore_errors=True)

        granja = Granja(
            nombre="Granja avícola Santa Rosa",
            ubicacion="Juliaca, San Román, Puno",
            departamento="Puno",
            provincia="San Román",
            distrito="Juliaca",
            latitud=-15.5136,
            longitud=-70.1592,
            altitud_m=3849,
            registro_senasa="0457-2025-SENASA-PUNO",  # ficticio
            organizacion_id=organizacion.id,
        )
        db.add(granja)
        db.flush()
        galpones = []
        for numero, capacidad in ((1, 6000), (2, 5000), (3, 5000)):
            galpon = Galpon(granja_id=granja.id, nombre=f"Galpón {numero:02d}", capacidad=capacidad,
                            camara_nombre="Cámara principal", camara_modo="SIMULADA", camara_activa=1)
            db.add(galpon)
            galpones.append(galpon)
        db.flush()

        # ---------------------------------------------------------------- campaña anterior (cerrada)
        ingreso_anterior = hoy - timedelta(days=100)
        anterior = Lote(
            galpon_id=galpones[1].id, linea="Ross 308", fecha_ingreso=ingreso_anterior, poblacion_inicial=4475,
            peso_objetivo_g=2900, proveedor="Redondos", guia="T002-001874", sexo="MIXTO", cantidad_recibida=4500,
            descarte_llegada=25, peso_llegada_g=41.5, precio_pollito=2.20, edad_saca_dias=42,
            observaciones="Pollitos activos y uniformes. Transporte a 30 °C.", estado="ACTIVO",
        )
        db.add(anterior)
        db.flush()
        alimento_ant, peso_ant, vivas_ant = _campana(db, anterior, 42, operario, productor, {20: {"peso": 0.88}})
        for nombre, dia, incubadora in (("Marek (HVT)", 0, True), ("Newcastle + Bronquitis (B1 + H120)", 0, True),
                                        ("Gumboro (cepa intermedia)", 14, False), ("Newcastle La Sota (refuerzo)", 18, False)):
            _vacuna(db, anterior, nombre, dia, "VALIDADA", operario, veterinario, incubadora)
        db.add(Tratamiento(lote_id=anterior.id, medicamento="Amoxicilina", dosis="15 mg/kg", via="Agua de bebida",
                           fecha_inicio=ingreso_anterior + timedelta(days=21), dias_tratamiento=5, dias_carencia=3,
                           estado="VALIDADA", diagnostico="Enteritis leve; heces húmedas en un sector del galpón.",
                           validado_por=veterinario.id))
        fecha_faena = ingreso_anterior + timedelta(days=42)
        peso_total = round(vivas_ant * peso_ant / 1000 * 0.98)
        costos = {
            "costo_pollitos": round(anterior.cantidad_recibida * anterior.precio_pollito, 2),
            "costo_alimento": round(alimento_ant * 2.15, 2),
            "costo_sanidad": 980.0,
            "otros_costos": 4500.0,
        }
        ingreso_venta = round(peso_total * 6.20, 2)
        total = round(sum(costos.values()), 2)
        db.add(CierreLote(lote_id=anterior.id, fecha_cierre=fecha_faena, aves_vendidas=vivas_ant, peso_total_kg=peso_total,
                          precio_venta_kg=6.20, peso_canal_kg=round(peso_total * 0.74, 1), decomisos_aves=11, pododermatitis_pct=7.5,
                          ingreso_total=ingreso_venta, total_costos=total, margen=round(ingreso_venta - total, 2),
                          observaciones="Venta a camal de Juliaca. Otros costos: gas de criadoras, cama de viruta, luz y mano de obra.", cerrado_por=productor.id,
                          created_at=_momento(fecha_faena, 17), **costos))
        anterior.estado = "CERRADO"
        anterior.fecha_cierre = fecha_faena
        _atender_alertas(db, anterior, fecha_faena, productor, veterinario)
        _revisar_bajas(db, anterior, fecha_faena, veterinario)
        _oximetria(db, anterior, (fecha_faena - anterior.fecha_ingreso).days, veterinario)
        _evidencias_demo(db, anterior, productor)

        # ---------------------------------------------------------------- campaña actual (día 40)
        ingreso = hoy - timedelta(days=40)
        actual = Lote(
            galpon_id=galpones[0].id, linea="Cobb 500", fecha_ingreso=ingreso, poblacion_inicial=4960,
            peso_objetivo_g=3200, proveedor="San Fernando", guia="T001-004512", sexo="MIXTO", cantidad_recibida=5000,
            descarte_llegada=40, peso_llegada_g=42, precio_pollito=2.30, edad_saca_dias=42,
            observaciones="Llegaron activos; 40 descartados por ombligo mal cicatrizado.", estado="ACTIVO",
        )
        db.add(actual)
        db.flush()
        # Plan de alimentación con dos variaciones del veterinario (Inicio más largo y alimento de retiro).
        for nombre, desde, hasta, presentacion, producto in (
            ("Preinicio", 0, 10, "Migaja", "Preinicio pollo BB"),
            ("Inicio", 11, 23, "Migaja o pellet pequeño", "Inicio pollo de carne"),
            ("Crecimiento", 24, 35, "Pellet", "Crecimiento pollo de carne"),
            ("Acabado", 36, 40, "Pellet", "Acabado pollo de carne"),
            ("Retiro", 41, 70, "Pellet", "Acabado sin medicamentos"),
        ):
            db.add(FaseAlimento(lote_id=actual.id, nombre=nombre, dia_desde=desde, dia_hasta=hasta, presentacion=presentacion, producto=producto))
        for dia, motivo, detalle in (
            (17, "Peso bajo el día 16: se prolonga el alimento de Inicio hasta el día 23.",
             "Antes: Preinicio 0-10; Inicio 11-21; Crecimiento 22-35; Acabado 36-70. Ahora: Preinicio 0-10; Inicio 11-23; Crecimiento 24-35; Acabado 36-70."),
            (33, "Tratamiento con Enrofloxacina: alimento de retiro sin medicamentos desde el día 41 hasta la faena.",
             "Antes: Acabado 36-70. Ahora: Acabado 36-40; Retiro 41-70 (Acabado sin medicamentos)."),
        ):
            db.add(CambioAlimento(lote_id=actual.id, usuario_id=veterinario.id, fecha=_momento(ingreso + timedelta(days=dia), 10, 15),
                                  motivo=motivo, detalle=detalle))
        db.flush()
        eventos = {
            9: {"temperatura": 25.8},          # noche fría: alerta de ambiente (atendida)
            16: {"peso": 0.87},                # pesaje bajo: alerta de crecimiento (atendida)
            24: {"muertes": 28, "agua": 0.7},  # brote: alerta de salud (atendida) y tratamiento
            39: {"temperatura": 26.4},         # ayer, tarde calurosa: alerta de ambiente ABIERTA
        }
        _campana(db, actual, 39, operario, productor, eventos)
        for nombre, dia, estado, incubadora in (
            ("Marek (HVT)", 0, "VALIDADA", True),
            ("Newcastle + Bronquitis (B1 + H120)", 0, "VALIDADA", True),
            ("Gumboro (cepa intermedia)", 14, "VALIDADA", False),
            ("Bronquitis infecciosa (H120 refuerzo)", 14, "VALIDADA", False),
            ("Newcastle La Sota (refuerzo)", 18, "VALIDADA", False),
            ("Gumboro (intermedia plus)", 21, "APLICADA", False),  # espera la conformidad del veterinario
        ):
            _vacuna(db, actual, nombre, dia, estado, operario, veterinario, incubadora)
        db.add(Tratamiento(lote_id=actual.id, medicamento="Enrofloxacina 10 %", dosis="10 mg/kg", via="Agua de bebida",
                           fecha_inicio=ingreso + timedelta(days=24), dias_tratamiento=5, dias_carencia=7, aves_tratadas=None,
                           estado="VALIDADA", diagnostico="Colibacilosis: mortalidad alta el día 24 y lesiones en la necropsia.",
                           validado_por=veterinario.id))
        _atender_alertas(db, actual, hoy - timedelta(days=2), productor, veterinario)
        _revisar_bajas(db, actual, hoy - timedelta(days=2), veterinario)
        _oximetria(db, actual, 40, veterinario)
        _bodega_demo(db, granja, actual, operario, productor)
        _evidencias_demo(db, actual, productor)
        # Al final: usa el mismo generador aleatorio y así no cambia ninguna cifra de las campañas de arriba.
        _historial(db, galpones, hoy, operario, productor, veterinario)
        _visitas_demo(db, actual, hoy, veterinario)
        _protocolos_demo(db, organizacion.id, veterinario)
        _laboratorio_demo(db, actual, hoy, veterinario)
        _bioseguridad_demo(db, granja, galpones, hoy, operario, veterinario)
        _medicamentos_demo(db, organizacion.id, [anterior, actual], hoy, operario)
        # SENASA, SUNAT, bajas enviadas y correcciones: sin generadores aleatorios, no cambian ninguna cifra de arriba.
        _bajas_demo(db, actual, hoy, operario, veterinario)
        _correcciones_demo(db, actual, operario, productor)
        db.flush()
        db.refresh(anterior)
        _sunat_demo(db, organizacion, [anterior, actual], productor)

        db.commit()
        if respaldo:
            print(f"Respaldo previo: {respaldo}")
        print(f"Granja: {granja.nombre} · {granja.ubicacion}")
        print(f"Galpón 01: lote Cobb 500 activo, ingreso {ingreso:%d/%m/%Y} (día 40, saca prevista el {(ingreso + timedelta(days=42)):%d/%m/%Y})")
        print(f"Galpón 02: lote Ross 308 cerrado el {fecha_faena:%d/%m/%Y} · margen S/ {ingreso_venta - total:,.2f}")
        print("Galpón 03: libre")
        abiertas = db.query(Alerta).filter(Alerta.lote_id == actual.id, Alerta.estado != "ATENDIDA").count()
        print(f"Alertas abiertas del lote actual: {abiertas}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    preparar()
