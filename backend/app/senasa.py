"""SENASA: registro sanitario del lote y aviso de enfermedades de notificación obligatoria.

- **Registro sanitario del lote (PDF y Excel):** junta en un documento lo que SENASA puede pedir a una granja de
  engorde: datos del establecimiento (con su registro SENASA), origen de los pollitos, vacío sanitario previo,
  mortalidad y descarte por día, consumo de alimento y agua, temperatura y humedad, vacunas, tratamientos (con el
  registro SENASA del producto y el lote del fármaco), carencias, laboratorio, visitas técnicas, bioseguridad y los
  avisos hechos a SENASA. No lleva costos ni ventas.
- **Aviso:** si el laboratorio da POSITIVO a Newcastle o influenza aviar, la alerta pide notificar a SENASA. La
  serología no lo dispara: los títulos de Newcastle salen altos en un lote vacunado.
"""
import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from html import escape
from io import BytesIO

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from . import evidencias
from .bioseguridad import PASOS, TODOS
from .db import get_db
from .laboratorio import RESULTADOS, TIPOS, serologia
from .logic import dia_vida, fechas_tratamiento
from .models import (
    Alerta, IngresoMedicamento, InspeccionBioseguridad, LecturaAmbiental, LimpiezaGalpon, Lote, MuestraLaboratorio,
    RegistroDiario, SalidaMedicamento, Tratamiento, Usuario, Vacunacion, VisitaTecnica,
)
from .security import require

router = APIRouter()
sanitario = require("PRODUCTOR", "VETERINARIO")

NOTIFICABLES = {"newcastle": "la enfermedad de Newcastle", "influenza": "la influenza aviar"}
PREFIJO_AVISO = "Notificar a SENASA"
SEXOS = {"MIXTO": "Mixto", "MACHOS": "Machos", "HEMBRAS": "Hembras"}
ESTADOS_VACUNA = {"PENDIENTE": "Propuesta", "PROGRAMADA": "Programada", "APLICADA": "Aplicada", "VALIDADA": "Aplicada y conforme",
                  "OBSERVADA": "Observada"}


def enfermedad_notificable(m: MuestraLaboratorio) -> str | None:
    """Nombre de la enfermedad de notificación obligatoria si el resultado es positivo; si no, None."""
    if m.resultado != "POSITIVO":
        return None
    texto = f"{m.prueba} {m.detalle} {m.interpretacion}".lower()
    return next((nombre for clave, nombre in NOTIFICABLES.items() if clave in texto), None)


def mensaje_aviso(m: MuestraLaboratorio, lote: Lote, enfermedad: str) -> str:
    return (f"{PREFIJO_AVISO}: {m.prueba} POSITIVO en {lote.galpon.granja.nombre} · {lote.galpon.nombre} (toma del {m.fecha_toma:%d/%m/%Y}). "
            f"Por tratarse de {enfermedad}, es de notificación obligatoria: comunícalo a la oficina de SENASA de tu zona y, "
            "al atender esta alerta, anota la fecha y el medio del aviso." + (f" Indicación del veterinario: {m.interpretacion}" if m.interpretacion else ""))


def _f(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"


def datos(db: Session, lote: Lote) -> dict:
    """Todo el contenido del registro sanitario, en filas listas para el PDF y el Excel."""
    granja, galpon = lote.galpon.granja, lote.galpon
    organizacion = granja.organizacion
    cierre = lote.cierre
    hasta = cierre.fecha_cierre if cierre else date.today()
    nombres = {u.id: u.nombre for u in db.query(Usuario).filter(Usuario.organizacion_id == granja.organizacion_id)}

    establecimiento = [
        ["Empresa", organizacion.nombre if organizacion else "—"],
        ["RUC", (organizacion.ruc if organizacion else None) or "Sin registrar"],
        ["Granja", granja.nombre],
        ["Registro SENASA de la granja", granja.registro_senasa or "Sin registrar"],
        ["Ubicación", ", ".join(p for p in (granja.distrito, granja.provincia, granja.departamento) if p) or granja.ubicacion],
        ["Coordenadas", f"{granja.latitud:.5f}, {granja.longitud:.5f}" if granja.latitud is not None else "—"],
        ["Altitud", f"{granja.altitud_m:,.0f} m s. n. m." if granja.altitud_m else "—"],
        ["Galpón", f"{galpon.nombre} · capacidad {galpon.capacidad:,} aves"],
    ]
    lote_filas = [
        ["Línea genética", lote.linea],
        ["Sexo", SEXOS.get(lote.sexo or "", lote.sexo or "—")],
        ["Fecha de ingreso", _f(lote.fecha_ingreso)],
        ["Incubadora / proveedor", lote.proveedor or "—"],
        ["Guía de remisión", lote.guia or "—"],
        ["Pollitos recibidos", f"{lote.cantidad_recibida:,}" if lote.cantidad_recibida else "—"],
        ["Descartados al llegar", lote.descarte_llegada if lote.descarte_llegada is not None else "—"],
        ["Alojados en el galpón", f"{lote.poblacion_inicial:,}"],
        ["Peso al llegar", f"{lote.peso_llegada_g:g} g" if lote.peso_llegada_g else "—"],
        ["Situación", f"Saca el {_f(cierre.fecha_cierre)}: {cierre.aves_vendidas:,} aves a faena" if cierre else f"En crianza (día {dia_vida(lote)})"],
    ]

    # Vacío sanitario previo: la limpieza del galpón registrada después de la salida del lote anterior.
    anterior = (db.query(Lote).filter(Lote.galpon_id == galpon.id, Lote.id != lote.id, Lote.fecha_ingreso < lote.fecha_ingreso)
                .order_by(Lote.fecha_ingreso.desc()).first())
    limpieza = None
    if anterior is not None and anterior.fecha_cierre:
        limpieza = (db.query(LimpiezaGalpon).filter(
            LimpiezaGalpon.galpon_id == galpon.id,
            LimpiezaGalpon.creada_en >= datetime.combine(anterior.fecha_cierre, datetime.min.time()),
            LimpiezaGalpon.creada_en < datetime.combine(lote.fecha_ingreso + timedelta(days=1), datetime.min.time()),
        ).order_by(LimpiezaGalpon.creada_en.desc()).first())
    if anterior is None or anterior.fecha_cierre is None:
        vacio_nota = "Primer lote registrado en este galpón."
        vacio = []
    else:
        dias = (lote.fecha_ingreso - anterior.fecha_cierre).days
        vacio_nota = f"Salida del lote anterior: {_f(anterior.fecha_cierre)}. Vacío sanitario: {dias} días."
        pasos = json.loads(limpieza.pasos) if limpieza else {}
        vacio = [[nombre, _f(date.fromisoformat(pasos[clave])) if clave in pasos else "No registrado"] for clave, nombre in PASOS.items()]
        if limpieza and limpieza.desinfectante:
            vacio.append(["Desinfectante usado", limpieza.desinfectante])
        if limpieza is None:
            vacio_nota += " No se registró la limpieza y desinfección."

    # Registros diarios con el clima del galpón de ese día.
    registros = db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id).order_by(RegistroDiario.fecha).all()
    clima = defaultdict(list)
    for l in db.query(LecturaAmbiental).filter(
        LecturaAmbiental.galpon_id == galpon.id,
        LecturaAmbiental.fecha_hora >= datetime.combine(lote.fecha_ingreso, datetime.min.time()),
        LecturaAmbiental.fecha_hora < datetime.combine(hasta + timedelta(days=1), datetime.min.time()),
    ):
        clima[l.fecha_hora.date()].append(l)
    diarios = []
    for r in registros:
        lecturas = clima.get(r.fecha, [])
        temps = [l.temperatura for l in lecturas]
        hums = [l.humedad for l in lecturas]
        diarios.append([
            _f(r.fecha), (r.fecha - lote.fecha_ingreso).days, r.mortalidad, r.descartadas or 0, round(r.alimento_kg, 1), round(r.agua_l, 1),
            round(min(temps), 1) if temps else "—", round(max(temps), 1) if temps else "—", round(sum(hums) / len(hums)) if hums else "—",
            nombres.get(r.usuario_id, ""),
        ])
    muertes = sum(r.mortalidad for r in registros)
    descartes = sum(r.descartadas or 0 for r in registros)

    vacunas = [[v.nombre, _f(v.fecha_programada), _f(v.fecha_aplicacion), ESTADOS_VACUNA.get(v.estado, v.estado.capitalize()),
                nombres.get(v.aplicada_por, "") if v.aplicada_por else ""]
               for v in db.query(Vacunacion).filter(Vacunacion.lote_id == lote.id).order_by(Vacunacion.fecha_programada)]

    tratamientos_db = (db.query(Tratamiento).filter(Tratamiento.lote_id == lote.id, Tratamiento.estado != "INDICADO")
                       .order_by(Tratamiento.fecha_inicio).all())
    productos = defaultdict(list)  # tratamiento → [(lote del fabricante, registro SENASA)]
    for s, i in (db.query(SalidaMedicamento, IngresoMedicamento).join(IngresoMedicamento, SalidaMedicamento.ingreso_id == IngresoMedicamento.id)
                 .filter(SalidaMedicamento.tratamiento_id.in_([t.id for t in tratamientos_db] or [0]))):
        par = (i.lote_fabricante, i.registro_senasa)
        if par not in productos[s.tratamiento_id]:
            productos[s.tratamiento_id].append(par)
    tratamientos = []
    for t in tratamientos_db:
        libre = fechas_tratamiento(t.fecha_inicio, t.dias_tratamiento, t.dias_carencia)[1]
        usados = productos.get(t.id, [])
        tratamientos.append([
            t.medicamento, ", ".join(r for _, r in usados if r) or "—", ", ".join(l for l, _ in usados) or "—", t.dosis, t.via,
            _f(t.fecha_inicio), t.dias_tratamiento, t.dias_carencia, _f(libre), "Cumplida" if libre <= hasta else "Vigente",
            f"{t.aves_tratadas:,}" if t.aves_tratadas else "Todo el lote", t.diagnostico or "—",
        ])

    laboratorio = []
    for m in db.query(MuestraLaboratorio).filter(MuestraLaboratorio.lote_id == lote.id).order_by(MuestraLaboratorio.fecha_toma):
        if m.estado != "RESULTADO":
            resultado = "Pendiente"
        elif m.titulos:
            s = serologia(json.loads(m.titulos))
            resultado = f"GMT {s['gmt']:,} · CV {s['cv']} %" if s else "—"
        else:
            resultado = RESULTADOS.get(m.resultado or "", "—") + (f": {m.detalle}" if m.detalle else "")
        laboratorio.append([_f(m.fecha_toma), TIPOS.get(m.tipo, m.tipo), m.prueba, m.laboratorio or "—", m.muestras, resultado,
                            _f(m.fecha_resultado), m.interpretacion or ""])

    visitas = [[_f(v.fecha), nombres.get(v.veterinario_id, ""), {"SANO": "Sano", "ENFERMO": "Enfermo"}.get(v.estado_lote or "", "—"),
                v.hallazgos or "—", v.recomendaciones or "—"]
               for v in db.query(VisitaTecnica).filter(VisitaTecnica.lote_id == lote.id, VisitaTecnica.estado == "REALIZADA").order_by(VisitaTecnica.fecha)]

    inspecciones = []
    for i in (db.query(InspeccionBioseguridad).filter(InspeccionBioseguridad.granja_id == granja.id,
                                                      InspeccionBioseguridad.fecha >= lote.fecha_ingreso, InspeccionBioseguridad.fecha <= hasta)
              .order_by(InspeccionBioseguridad.fecha)):
        respuestas = json.loads(i.respuestas)
        corregir = [p for p in TODOS if respuestas.get(p) == "NO"]
        inspecciones.append([_f(i.fecha), f"{i.puntaje:.0f} %", "; ".join(corregir) or "Nada", nombres.get(i.usuario_id, "")])

    avisos = [[a.creada_en.strftime("%d/%m/%Y %H:%M"), a.mensaje, "Atendido" if a.estado == "ATENDIDA" else "Pendiente", a.observacion or "—"]
              for a in db.query(Alerta).filter(Alerta.lote_id == lote.id, Alerta.mensaje.like(f"{PREFIJO_AVISO}%")).order_by(Alerta.creada_en)]

    from .revision_bajas import bajas_por_causa

    b = bajas_por_causa(db, lote)
    causas = [[f["causa"], f["aves"], f"{f['pct']:.1f} %", f["confirmadas"], f["probables"]] for f in b["causas"]]
    if b["sin_dictamen"]:
        causas.append(["Sin dictamen del veterinario", b["sin_dictamen"], f"{b['sin_dictamen'] / b['total'] * 100:.1f} %" if b["total"] else "—", "—", "—"])

    veterinarios = sorted({f[1] for f in visitas if f[1]})
    return {
        "titulo": f"{granja.nombre} · {galpon.nombre} · {lote.linea} · ingreso {_f(lote.fecha_ingreso)}",
        "al": _f(hasta) if cierre else _f(date.today()),
        "establecimiento": establecimiento, "lote": lote_filas, "vacio_nota": vacio_nota, "vacio": vacio,
        "diarios": diarios,
        "mortalidad": (f"{muertes:,} aves muertas ({muertes / lote.poblacion_inicial * 100:.2f} % de las alojadas) y {descartes:,} sacrificadas."
                       if lote.poblacion_inicial else ""),
        "causas": causas, "vacunas": vacunas, "tratamientos": tratamientos, "laboratorio": laboratorio, "visitas": visitas,
        "inspecciones": inspecciones, "avisos": avisos, "veterinarios": veterinarios,
        "sin_registro": not granja.registro_senasa,
    }


ENCABEZADOS = {
    "diarios": ["Fecha", "Día", "Muertas", "Sacrificadas", "Alimento kg", "Agua L", "T° mín", "T° máx", "HR %", "Registró"],
    "causas": ["Causa", "Aves", "% de las bajas", "Confirmadas", "Probables"],
    "vacunas": ["Vacuna", "Programada", "Aplicada", "Estado", "Aplicó"],
    "tratamientos": ["Medicamento", "Registro SENASA del producto", "Lote del fármaco", "Dosis", "Vía", "Inicio", "Días", "Días de carencia",
                     "Libre para faena", "Carencia", "Aves", "Motivo"],
    "laboratorio": ["Toma", "Tipo", "Prueba", "Laboratorio", "Muestras", "Resultado", "Fecha del resultado", "Interpretación"],
    "visitas": ["Fecha", "Veterinario", "Estado del lote", "Hallazgos", "Recomendaciones"],
    "inspecciones": ["Fecha", "Cumplimiento", "Puntos a corregir", "Inspeccionó"],
    "avisos": ["Fecha", "Aviso", "Estado", "Fecha y medio del aviso a SENASA"],
}


def generar_pdf(d: dict) -> BytesIO:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    salida = BytesIO()
    doc = SimpleDocTemplate(salida, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title="Registro sanitario del lote - AviSmart")
    e = getSampleStyleSheet()
    chico = e["BodyText"].clone("chico", fontSize=7.5, leading=9)
    rejilla = TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d3cc")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef4ef")),
                          ("FONTSIZE", (0, 0), (-1, -1), 7.5), ("VALIGN", (0, 0), (-1, -1), "TOP")])
    ficha = TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d3cc")), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef4ef")),
                        ("FONTSIZE", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP")])
    celda = lambda s: Paragraph(escape(str(s)), chico)  # noqa: E731 — texto escrito por usuarios

    def tabla(clave: str, anchos: list[float], vacio: str):
        filas = d[clave]
        if not filas:
            return Paragraph(vacio, e["BodyText"])
        return Table([ENCABEZADOS[clave]] + [[celda(c) for c in f] for f in filas], repeatRows=1, colWidths=[a * mm for a in anchos], style=rejilla)

    el = [
        Paragraph("Registro sanitario del lote", e["Title"]),
        Paragraph(escape(d["titulo"]), e["Heading3"]),
        Paragraph(f"Datos al {d['al']}. Documento de trazabilidad sanitaria para presentar a SENASA cuando lo solicite.", e["BodyText"]),
    ]
    if d["sin_registro"]:
        el.append(Paragraph("<b>Falta el registro SENASA de la granja:</b> anótalo en Granjas y galpones.", e["BodyText"]))
    lado = Table([[Table([[celda(a), celda(b)] for a, b in d["establecimiento"]], colWidths=[42 * mm, 88 * mm], style=ficha),
                   Table([[celda(a), celda(b)] for a, b in d["lote"]], colWidths=[42 * mm, 88 * mm], style=ficha)]],
                 colWidths=[134 * mm, 134 * mm], style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    el += [Spacer(1, 3 * mm), Paragraph("Establecimiento y lote", e["Heading3"]), lado]

    el += [Spacer(1, 3 * mm), Paragraph("Vacío sanitario y limpieza previa del galpón", e["Heading3"]), Paragraph(d["vacio_nota"], e["BodyText"])]
    if d["vacio"]:
        el.append(Table([[celda(a), celda(b)] for a, b in d["vacio"]], colWidths=[80 * mm, 60 * mm], style=ficha))

    el += [Spacer(1, 3 * mm), Paragraph("Mortalidad, descarte, alimento, agua y ambiente por día", e["Heading3"]), Paragraph(d["mortalidad"], e["BodyText"]),
           tabla("diarios", [24, 12, 18, 22, 24, 20, 18, 18, 16, 60], "Sin registros diarios."),
           Spacer(1, 3 * mm), Paragraph("Mortalidad por causa (dictamen del veterinario)", e["Heading3"]),
           tabla("causas", [100, 24, 30, 30, 30], "El lote no tuvo bajas."),
           Spacer(1, 3 * mm), Paragraph("Vacunas", e["Heading3"]), tabla("vacunas", [90, 30, 30, 50, 60], "Sin vacunas registradas."),
           Spacer(1, 3 * mm), Paragraph("Tratamientos y carencias", e["Heading3"]),
           tabla("tratamientos", [34, 28, 24, 20, 20, 18, 10, 14, 20, 16, 18, 51], "Sin tratamientos aplicados."),
           Spacer(1, 3 * mm), Paragraph("Laboratorio", e["Heading3"]), tabla("laboratorio", [18, 24, 40, 36, 16, 50, 22, 67], "Sin muestras de laboratorio."),
           Spacer(1, 3 * mm), Paragraph("Visitas técnicas del médico veterinario", e["Heading3"]), tabla("visitas", [20, 40, 22, 90, 101], "Sin visitas registradas."),
           Spacer(1, 3 * mm), Paragraph("Inspecciones de bioseguridad durante el lote", e["Heading3"]),
           tabla("inspecciones", [22, 24, 170, 57], "Sin inspecciones durante el lote."),
           Spacer(1, 3 * mm), Paragraph("Avisos a SENASA (enfermedades de notificación obligatoria)", e["Heading3"]),
           tabla("avisos", [28, 150, 22, 73], "Ningún resultado de laboratorio requirió aviso a SENASA."),
           Spacer(1, 12 * mm),
           Table([["_______________________________", "_______________________________"],
                  ["Médico veterinario responsable" + (f" ({', '.join(d['veterinarios'])})" if d["veterinarios"] else ""), "Productor responsable de la granja"]],
                 colWidths=[134 * mm, 134 * mm], style=TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("FONTSIZE", (0, 0), (-1, -1), 8)]))]
    doc.build(el)
    salida.seek(0)
    return salida


def generar_excel(d: dict) -> BytesIO:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Establecimiento y lote"
    hoja.append(["Dato", "Valor"])
    for fila in d["establecimiento"] + d["lote"]:
        hoja.append(fila)
    hoja.append(["Vacío sanitario", d["vacio_nota"]])
    for fila in d["vacio"]:
        hoja.append(fila)
    hoja.append(["Mortalidad del lote", d["mortalidad"]])
    hoja.append(["Datos al", d["al"]])
    for clave, nombre in (("diarios", "Registros diarios"), ("causas", "Mortalidad por causa"), ("vacunas", "Vacunas"),
                          ("tratamientos", "Tratamientos"), ("laboratorio", "Laboratorio"), ("visitas", "Visitas técnicas"),
                          ("inspecciones", "Bioseguridad"), ("avisos", "Avisos a SENASA")):
        hoja = libro.create_sheet(nombre)
        hoja.append(ENCABEZADOS[clave])
        for fila in d[clave]:
            hoja.append(fila)
    for ws in libro.worksheets:
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="35624C")
        for columna in ws.columns:
            ancho = min(max(len(str(c.value if c.value is not None else "")) for c in columna) + 2, 60)
            ws.column_dimensions[columna[0].column_letter].width = max(ancho, 8)
    salida = BytesIO()
    libro.save(salida)
    salida.seek(0)
    return salida


def _nombre(lote: Lote, extension: str) -> str:
    return f"registro-sanitario-senasa-lote-{lote.id}.{extension}"


@router.get("/api/lotes/{lote_id}/senasa.pdf")
def reporte_pdf(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(sanitario)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    return StreamingResponse(generar_pdf(datos(db, lote)), media_type="application/pdf",
                             headers={"Content-Disposition": f'attachment; filename="{_nombre(lote, "pdf")}"'})


@router.get("/api/lotes/{lote_id}/senasa.xlsx")
def reporte_excel(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(sanitario)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    return StreamingResponse(generar_excel(datos(db, lote)), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="{_nombre(lote, "xlsx")}"'})
