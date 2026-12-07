"""Exportación de los datos en cualquier momento.

- **CSV de los registros diarios** de un lote (abierto o cerrado), listo para abrir en Excel.
- **Excel de toda la organización:** todos los lotes con sus registros, bajas por causa, sanidad y laboratorio,
  cada bloque en su hoja.

El reporte PDF/Excel de un lote (en curso o cerrado) está en main.py: `/api/lotes/{id}/reporte.pdf|xlsx`.
"""
import csv
from datetime import date
from io import BytesIO, StringIO

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from .db import get_db
from .logic import indicadores
from .models import (
    CierreLote, EnvioBajas, Galpon, Granja, Lote, MuestraLaboratorio, Organizacion, RegistroDiario, RevisionBajas,
    Tratamiento, Usuario, Vacunacion,
)
from .revision_bajas import DICTAMENES, METODOS
from .security import organizacion_de, require

router = APIRouter()

lectura = require("PRODUCTOR", "VETERINARIO")

ENCABEZADO_REGISTROS = [
    "Fecha", "Día de vida", "Mortalidad", "Sacrificadas", "Alimento kg", "Tipo de alimento", "Agua L",
    "Peso de muestra g", "Aves pesadas", "Uniformidad %", "CV %", "Horas de luz", "Registrado por",
]
ESTADOS_CAUSA = {"PROBABLE": "Probable", "CONFIRMADA": "Confirmada"}
RESULTADOS = {"POSITIVO": "Positivo", "NEGATIVO": "Negativo", "NO_CONCLUYENTE": "No concluyente"}


def _lotes(db: Session, org: int | None, lote_id: int | None = None) -> list[Lote]:
    consulta = (
        db.query(Lote)
        .join(Galpon, Lote.galpon_id == Galpon.id)
        .join(Granja, Galpon.granja_id == Granja.id)
        .options(joinedload(Lote.galpon).joinedload(Galpon.granja))
        .filter(Granja.organizacion_id == org)
    )
    if lote_id is not None:
        consulta = consulta.filter(Lote.id == lote_id)
    return consulta.order_by(Granja.nombre, Galpon.nombre, Lote.fecha_ingreso).all()


def _registros(db: Session, lote_ids: list[int]) -> list[RegistroDiario]:
    if not lote_ids:
        return []
    return (
        db.query(RegistroDiario).options(joinedload(RegistroDiario.usuario))
        .filter(RegistroDiario.lote_id.in_(lote_ids))
        .order_by(RegistroDiario.lote_id, RegistroDiario.fecha).all()
    )


def _fila_registro(lote: Lote, r: RegistroDiario) -> list:
    return [
        r.fecha, (r.fecha - lote.fecha_ingreso).days, r.mortalidad, r.descartadas or 0, r.alimento_kg,
        r.fase_alimento or "", r.agua_l, r.peso_muestra_g or None, r.muestra_aves, r.uniformidad_pct, r.muestra_cv,
        r.horas_luz, r.usuario.nombre if r.usuario else "",
    ]


def _nombre_lote(lote: Lote) -> str:
    return f"{lote.galpon.granja.nombre} · {lote.galpon.nombre} · {lote.fecha_ingreso.isoformat()}"


@router.get("/api/lotes/{lote_id}/registros.csv")
def registros_csv(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(lectura)):
    """Registros diarios de un lote en CSV (separado por comas, UTF-8 con BOM para que Excel lea las tildes)."""
    lotes = _lotes(db, organizacion_de(usuario), lote_id)
    if not lotes:
        raise HTTPException(status_code=404, detail="Lote no encontrado")
    lote = lotes[0]
    texto = StringIO()
    escritor = csv.writer(texto)
    escritor.writerow(ENCABEZADO_REGISTROS)
    for r in _registros(db, [lote.id]):
        escritor.writerow(["" if v is None else v.isoformat() if isinstance(v, date) else v for v in _fila_registro(lote, r)])
    contenido = BytesIO(("﻿" + texto.getvalue()).encode("utf-8"))
    return StreamingResponse(
        contenido,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="avismart-registros-lote-{lote_id}.csv"'},
    )


def generar_excel_organizacion(db: Session, org: int | None, con_economia: bool) -> BytesIO:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    from .revision_bajas import bajas_por_causa

    lotes = _lotes(db, org)
    por_id = {l.id: l for l in lotes}
    ids = list(por_id)
    cierres = {c.lote_id: c for c in db.query(CierreLote).filter(CierreLote.lote_id.in_(ids))} if ids else {}
    registros = _registros(db, ids)
    organizacion = db.get(Organizacion, org) if org is not None else None

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Lotes"
    encabezado = [
        "Lote", "Granja", "Galpón", "Línea", "Estado", "Ingreso", "Cierre", "Pollitos alojados", "Aves vivas",
        "Edad (días)", "Mortalidad %", "Último pesaje g", "Alimento kg", "FCR ajustado", "FCR común", "EPEF",
    ]
    if con_economia:
        encabezado += ["Aves vendidas", "Peso vendido kg", "Ingreso S/", "Costos S/", "Margen S/"]
    hoja.append(encabezado)
    for lote in lotes:
        panel = indicadores(db, lote)
        cierre = cierres.get(lote.id)
        fila = [
            lote.id, lote.galpon.granja.nombre, lote.galpon.nombre, lote.linea,
            "Cerrado" if lote.estado == "CERRADO" else "En curso", lote.fecha_ingreso,
            cierre.fecha_cierre if cierre else lote.fecha_cierre, lote.poblacion_inicial, panel["aves_vivas"],
            panel["dia_vida"], panel["mortalidad_acumulada"], panel["peso_actual_g"] or None, panel["alimento_kg"],
            panel["fcr_ajustado"], panel["fcr"], panel["epef"],
        ]
        if con_economia:
            fila += [cierre.aves_vendidas, cierre.peso_total_kg, cierre.ingreso_total, cierre.total_costos, cierre.margen] if cierre else [None] * 5
        hoja.append(fila)

    hoja = libro.create_sheet("Registros diarios")
    hoja.append(["Lote", "Granja", "Galpón"] + ENCABEZADO_REGISTROS)
    for r in registros:
        lote = por_id[r.lote_id]
        hoja.append([lote.id, lote.galpon.granja.nombre, lote.galpon.nombre] + _fila_registro(lote, r))

    hoja = libro.create_sheet("Bajas por causa")
    hoja.append(["Lote", "Granja", "Galpón", "Causa", "Aves", "% de las bajas del lote", "Días", "Confirmadas", "Probables"])
    for lote in lotes:
        b = bajas_por_causa(db, lote)
        for f in b["causas"]:
            hoja.append([lote.id, lote.galpon.granja.nombre, lote.galpon.nombre, f["causa"], f["aves"], f["pct"], f["dias"], f["confirmadas"], f["probables"]])
        if b["sin_dictamen"]:
            hoja.append([lote.id, lote.galpon.granja.nombre, lote.galpon.nombre, "Sin dictamen del veterinario", b["sin_dictamen"],
                         round(b["sin_dictamen"] / b["total"] * 100, 1) if b["total"] else None, None, None, None])

    hoja = libro.create_sheet("Revisión de bajas")
    hoja.append(["Lote", "Granja", "Galpón", "Fecha", "Bajas", "Enviada por el personal", "Dictamen", "Causa probable",
                 "Cómo se confirma", "Estado de la causa", "Causa confirmada", "Lo que mostró", "Observaciones"])
    revisiones = {v.registro_id: v for v in db.query(RevisionBajas).filter(RevisionBajas.lote_id.in_(ids))} if ids else {}
    enviados = {e.registro_id for e in db.query(EnvioBajas).filter(EnvioBajas.lote_id.in_(ids))} if ids else set()
    for r in registros:
        v = revisiones.get(r.id)
        if v is None and r.id not in enviados:
            continue
        lote = por_id[r.lote_id]
        hoja.append([
            lote.id, lote.galpon.granja.nombre, lote.galpon.nombre, r.fecha, (r.mortalidad or 0) + (r.descartadas or 0),
            "Sí" if r.id in enviados else "No",
            DICTAMENES.get(v.dictamen, v.dictamen) if v else "Por revisar", v.causa if v else "",
            METODOS.get(v.metodo, v.metodo) if v else "", ESTADOS_CAUSA.get(v.estado_causa, v.estado_causa) if v else "",
            (v.causa_confirmada or "") if v else "", v.confirmacion if v else "", v.observaciones if v else "",
        ])

    hoja = libro.create_sheet("Sanidad")
    hoja.append(["Lote", "Granja", "Galpón", "Tipo", "Nombre", "Fecha programada / inicio", "Aplicada", "Estado",
                 "Dosis", "Vía", "Días", "Días de carencia", "Diagnóstico / detalle"])
    if ids:
        for v in db.query(Vacunacion).filter(Vacunacion.lote_id.in_(ids)).order_by(Vacunacion.lote_id, Vacunacion.fecha_programada):
            lote = por_id[v.lote_id]
            hoja.append([lote.id, lote.galpon.granja.nombre, lote.galpon.nombre, "Vacuna", v.nombre, v.fecha_programada,
                         v.fecha_aplicacion, v.estado, None, None, None, None, v.observacion])
        for t in db.query(Tratamiento).filter(Tratamiento.lote_id.in_(ids)).order_by(Tratamiento.lote_id, Tratamiento.fecha_inicio):
            lote = por_id[t.lote_id]
            hoja.append([lote.id, lote.galpon.granja.nombre, lote.galpon.nombre, "Tratamiento", t.medicamento, t.fecha_inicio,
                         None, t.estado, t.dosis, t.via, t.dias_tratamiento, t.dias_carencia, t.diagnostico])

    hoja = libro.create_sheet("Laboratorio")
    hoja.append(["Lote", "Granja", "Galpón", "Tipo", "Prueba", "Laboratorio", "Toma", "Muestras", "Motivo", "Estado",
                 "Fecha del resultado", "Resultado", "Detalle", "Interpretación"])
    if ids:
        for m in db.query(MuestraLaboratorio).filter(MuestraLaboratorio.lote_id.in_(ids)).order_by(MuestraLaboratorio.lote_id, MuestraLaboratorio.fecha_toma):
            lote = por_id[m.lote_id]
            hoja.append([lote.id, lote.galpon.granja.nombre, lote.galpon.nombre, m.tipo, m.prueba, m.laboratorio, m.fecha_toma,
                         m.muestras, m.motivo, "Con resultado" if m.estado == "RESULTADO" else "Enviada", m.fecha_resultado,
                         RESULTADOS.get(m.resultado or "", m.resultado), m.detalle, m.interpretacion])

    for ws in libro.worksheets:
        ws.freeze_panes = "A2"
        for celda in ws[1]:
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="35624C")
        for columna in ws.columns:
            ancho = min(max(len(str(c.value if c.value is not None else "")) for c in columna) + 2, 50)
            ws.column_dimensions[columna[0].column_letter].width = max(ancho, 8)
    libro.properties.title = f"AviSmart · {organizacion.nombre if organizacion else 'Datos'} · {date.today().isoformat()}"

    salida = BytesIO()
    libro.save(salida)
    salida.seek(0)
    return salida


@router.get("/api/organizacion/exportar.xlsx")
def exportar_organizacion(db: Session = Depends(get_db), usuario: Usuario = Depends(lectura)):
    """Todos los lotes de la organización en un Excel. El resultado económico solo va en la copia del productor."""
    contenido = generar_excel_organizacion(db, organizacion_de(usuario), con_economia=usuario.rol == "PRODUCTOR")
    return StreamingResponse(
        contenido,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="avismart-datos-{date.today().isoformat()}.xlsx"'},
    )
