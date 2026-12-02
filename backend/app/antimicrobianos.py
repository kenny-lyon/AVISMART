"""Uso de antibióticos del lote e informe sanitario de la campaña.

Incidencia de tratamiento (TI100): porcentaje del tiempo de crianza en que un ave del lote estuvo bajo antibiótico.
    TI100 = Σ (aves tratadas × días de tratamiento) / (población inicial × días de crianza) × 100
Es el indicador que usan los sistemas europeos de vigilancia en avicultura. Cuenta solo los tratamientos que se
aplicaron (no los indicados que aún no se inician); si el tratamiento fue a todo el lote, usa las aves vivas de ese día.
Cada antibiótico lleva su categoría AMEG (Agencia Europea de Medicamentos): B «restringir» son los de importancia
crítica para la salud humana, como la enrofloxacina.
"""
import json
from collections import Counter
from datetime import date
from html import escape
from io import BytesIO

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from . import catalogo, evidencias, medicamentos
from .db import get_db
from .logic import dia_vida, fechas_tratamiento
from .laboratorio import RESULTADOS, serologia
from .models import Lote, MuestraLaboratorio, RegistroDiario, RevisionBajas, Tratamiento, Usuario, Vacunacion, VisitaTecnica
from .security import require

router = APIRouter()
cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")


def _vivas(lote: Lote, registros: list[RegistroDiario], dia: date) -> int:
    return lote.poblacion_inicial - sum(r.mortalidad for r in registros if r.fecha < dia)


def libre_faena(t: Tratamiento) -> date:
    """La misma fecha que usa el cierre del lote para impedir la faena."""
    return fechas_tratamiento(t.fecha_inicio, t.dias_tratamiento, t.dias_carencia)[1]


def uso(db: Session, lote: Lote) -> dict:
    """Resumen del uso de antibióticos del lote."""
    registros = db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id).all()
    tratamientos = (
        db.query(Tratamiento).filter(Tratamiento.lote_id == lote.id, Tratamiento.estado != "INDICADO")
        .order_by(Tratamiento.fecha_inicio).all()
    )
    dias_crianza = max(dia_vida(lote), 1)
    filas, ave_dias = [], 0
    for t in tratamientos:
        info = catalogo.ANTIBIOTICOS.get(t.medicamento)
        if not info:
            continue
        aves = t.aves_tratadas or _vivas(lote, registros, t.fecha_inicio)
        ave_dias += aves * t.dias_tratamiento
        filas.append({
            "id": t.id, "medicamento": t.medicamento, "grupo": info["grupo"], "ameg": info["ameg"], "ameg_nombre": catalogo.AMEG[info["ameg"]],
            "inicio": t.fecha_inicio.isoformat(), "dia": (t.fecha_inicio - lote.fecha_ingreso).days, "dias": t.dias_tratamiento,
            "aves": aves, "todo_el_lote": t.aves_tratadas is None, "diagnostico": t.diagnostico or "Sin motivo anotado", "estado": t.estado,
        })
    categorias = Counter(f["ameg"] for f in filas)
    return {
        "dias_crianza": dias_crianza,
        "tratamientos": filas,
        "cursos": len(filas),
        "dias_tratamiento": sum(f["dias"] for f in filas),
        "ti100": round(ave_dias / (lote.poblacion_inicial * dias_crianza) * 100, 2) if lote.poblacion_inicial else 0,
        "por_categoria": {c: categorias.get(c, 0) for c in catalogo.AMEG},
        "categorias": catalogo.AMEG,
        "grupos": sorted({f["grupo"] for f in filas}),
    }


@router.get("/api/lotes/{lote_id}/antimicrobianos")
def ver(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    return uso(db, evidencias._lote_del_usuario(db, lote_id, usuario))


@router.get("/api/lotes/{lote_id}/informe-sanitario.pdf")
def informe(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    """Informe sanitario de la campaña: vacunas, tratamientos con su carencia, antibióticos, causas de muerte y visitas."""
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    return StreamingResponse(_pdf(db, lote), media_type="application/pdf",
                             headers={"Content-Disposition": f'attachment; filename="informe_sanitario_lote{lote.id}.pdf"'})


def _pdf(db: Session, lote: Lote) -> BytesIO:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    f = lambda d: d.strftime("%d/%m/%Y")  # noqa: E731
    u = uso(db, lote)
    registros = db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id).all()
    vacunas = db.query(Vacunacion).filter(Vacunacion.lote_id == lote.id).order_by(Vacunacion.fecha_programada).all()
    tratamientos = db.query(Tratamiento).filter(Tratamiento.lote_id == lote.id, Tratamiento.estado != "INDICADO").order_by(Tratamiento.fecha_inicio).all()
    revisiones = db.query(RevisionBajas).filter(RevisionBajas.lote_id == lote.id).all()
    visitas = db.query(VisitaTecnica).filter(VisitaTecnica.lote_id == lote.id, VisitaTecnica.estado == "REALIZADA").order_by(VisitaTecnica.fecha).all()
    muestras = db.query(MuestraLaboratorio).filter(MuestraLaboratorio.lote_id == lote.id, MuestraLaboratorio.estado == "RESULTADO").order_by(MuestraLaboratorio.fecha_toma).all()
    cierre = lote.cierre
    referencia = cierre.fecha_cierre if cierre else date.today()

    salida = BytesIO()
    doc = SimpleDocTemplate(salida, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title=f"Informe sanitario lote {lote.id} - AviSmart")
    e = getSampleStyleSheet()
    rejilla = TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d3cc")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef4ef")),
                          ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("VALIGN", (0, 0), (-1, -1), "TOP")])
    celda = lambda s: Paragraph(escape(str(s)), e["BodyText"])  # noqa: E731 — texto escrito por usuarios
    muertes = sum(r.mortalidad for r in registros)
    el = [
        Paragraph("AviSmart · Informe sanitario de la campaña", e["Title"]),
        Paragraph(f"{escape(lote.galpon.granja.nombre)} · {escape(lote.galpon.nombre)} · {escape(lote.linea)}", e["Heading2"]),
        Table([["Ingreso", f(lote.fecha_ingreso), "Faena" if cierre else "Situación", f(cierre.fecha_cierre) if cierre else f"En curso (día {dia_vida(lote)})"],
               ["Población inicial", f"{lote.poblacion_inicial:,}", "Mortalidad", f"{muertes:,} aves ({muertes / lote.poblacion_inicial * 100:.2f} %)" if lote.poblacion_inicial else "—"],
               ["Antibióticos", f"{u['cursos']} tratamiento(s) · {u['dias_tratamiento']} días", "Incidencia (TI100)", f"{u['ti100']:.2f} % del tiempo de crianza"]],
              colWidths=[32 * mm, 56 * mm, 32 * mm, 56 * mm], style=TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d3cc")), ("FONTSIZE", (0, 0), (-1, -1), 8.5)])),
    ]
    # Lo primero que busca el camal: si el lote está libre de residuos.
    vigentes = [t for t in tratamientos if libre_faena(t) > referencia]
    conclusion = (f"Al {f(referencia)} hay {len(vigentes)} carencia(s) vigente(s): no faenar antes del {f(max(libre_faena(t) for t in vigentes))}."
                  if vigentes else f"Al {f(referencia)} todas las carencias están cumplidas.")
    el += [Spacer(1, 3 * mm), Paragraph(conclusion, e["Heading4"])]

    filas = [["Vacuna", "Programada", "Aplicada", "Estado"]] + [
        [celda(v.nombre), f(v.fecha_programada), f(v.fecha_aplicacion) if v.fecha_aplicacion else "—", {"VALIDADA": "Conforme"}.get(v.estado, v.estado.capitalize())]
        for v in vacunas
    ]
    el += [Spacer(1, 2 * mm), Paragraph("Vacunas", e["Heading3"]),
           Table(filas, repeatRows=1, colWidths=[76 * mm, 30 * mm, 30 * mm, 40 * mm], style=rejilla) if vacunas else Paragraph("Sin vacunas registradas.", e["BodyText"])]

    # Trazabilidad: lote del fabricante sacado del libro de medicamentos para cada tratamiento.
    lotes_farmaco = medicamentos.lotes_del_farmaco(db, [t.id for t in tratamientos])
    filas = [["Medicamento", "Lote del fármaco", "Inicio", "Días", "Aves", "Libre para faena", "Carencia"]]
    for t in tratamientos:
        libre = libre_faena(t)
        filas.append([celda(t.medicamento), ", ".join(lotes_farmaco.get(t.id, [])) or "—", f(t.fecha_inicio), t.dias_tratamiento,
                      f"{t.aves_tratadas:,}" if t.aves_tratadas else "Todo el lote", f(libre), "Cumplida" if libre <= referencia else "Vigente"])
    el += [Spacer(1, 2 * mm), Paragraph("Tratamientos y carencias", e["Heading3"]),
           Table(filas, repeatRows=1, colWidths=[40 * mm, 26 * mm, 20 * mm, 11 * mm, 22 * mm, 30 * mm, 27 * mm], style=rejilla) if tratamientos else Paragraph("Sin tratamientos aplicados.", e["BodyText"])]

    if u["tratamientos"]:
        filas = [["Antibiótico", "Grupo", "Categoría AMEG", "Aves × días"]] + [
            [t["medicamento"], t["grupo"], f"{t['ameg']} · {t['ameg_nombre']}", f"{t['aves'] * t['dias']:,}"] for t in u["tratamientos"]
        ]
        el += [Spacer(1, 2 * mm), Paragraph("Uso de antibióticos", e["Heading3"]),
               Paragraph(f"TI100 = Σ (aves tratadas × días) / ({lote.poblacion_inicial:,} aves × {u['dias_crianza']} días) × 100 = {u['ti100']:.2f} %. "
                         "Categoría AMEG de la Agencia Europea de Medicamentos: B = restringir (importancia crítica para la salud humana).", e["BodyText"]),
               Table(filas, repeatRows=1, colWidths=[50 * mm, 52 * mm, 38 * mm, 36 * mm], style=rejilla)]

    causas = Counter()
    por_registro = {r.id: r.mortalidad for r in registros}
    for r in revisiones:
        causas[r.causa] += por_registro.get(r.registro_id, 0)
    if causas:
        revisadas = sum(causas.values())
        filas = [["Causa probable (dictamen del veterinario)", "Aves", "% de las bajas revisadas"]] + [
            [c, f"{n:,}", f"{n / revisadas * 100:.1f} %"] for c, n in causas.most_common()
        ]
        el += [Spacer(1, 2 * mm), Paragraph(f"Causas de muerte · {revisadas:,} de {muertes:,} bajas revisadas", e["Heading3"]),
               Table(filas, repeatRows=1, colWidths=[100 * mm, 30 * mm, 46 * mm], style=rejilla)]

    if muestras:
        filas = [["Toma", "Prueba", "Resultado"]]
        for m in muestras:
            s = serologia(json.loads(m.titulos)) if m.titulos else None
            texto = (f"GMT {s['gmt']:,} · CV {s['cv']} % · {m.interpretacion}" if s else
                     f"{RESULTADOS.get(m.resultado or '', '')}{'. ' + m.detalle if m.detalle else ''}")
            filas.append([f(m.fecha_toma), celda(m.prueba), celda(texto)])
        el += [Spacer(1, 2 * mm), Paragraph("Laboratorio", e["Heading3"]), Table(filas, repeatRows=1, colWidths=[24 * mm, 52 * mm, 100 * mm], style=rejilla)]

    if visitas:
        filas = [["Fecha", "Estado del lote", "Recomendaciones"]] + [
            [f(v.fecha), "Enfermo" if v.estado_lote == "ENFERMO" else "Sano", celda(v.recomendaciones)] for v in visitas
        ]
        el += [Spacer(1, 2 * mm), Paragraph("Visitas técnicas", e["Heading3"]), Table(filas, repeatRows=1, colWidths=[24 * mm, 28 * mm, 124 * mm], style=rejilla)]

    doc.build(el)
    salida.seek(0)
    return salida
