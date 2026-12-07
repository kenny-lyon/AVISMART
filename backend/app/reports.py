from datetime import date
from io import BytesIO


def _dinero(valor: float) -> str:
    return f"S/ {valor:,.2f}"


def _estandar(lote, registros) -> tuple[list[list], str]:
    """Tabla «real vs. manual de la línea» y la nota con su fuente."""
    from . import estandares

    e = estandares.comparar(lote, registros)
    if not e["disponible"]:
        return [], e["motivo"]
    filas = [["Indicador", "Real", "Manual", "Diferencia"]]
    for f in e["filas"]:
        dec = 2 if f["clave"] == "fcr" else 1 if f["clave"] == "ganancia" else 0
        unidad = f" {f['unidad']}" if f["unidad"] else ""
        filas.append([f"{f['nombre']} ({f['detalle']})", f"{f['real']:,.{dec}f}{unidad}", f"{f['estandar']:,.{dec}f}{unidad}",
                      f"{'+' if f['diferencia_pct'] > 0 else ''}{f['diferencia_pct']:.1f} %"])
    nota = (f"Manual: {e['fuente']}. La mortalidad no se compara: los manuales no publican un objetivo. "
            "Son objetivos con buen manejo y a baja altura. " + " ".join(e["avisos"]))
    return (filas if len(filas) > 1 else []), nota.strip()


def _mortalidad(lote, registros) -> tuple[list[list], str]:
    """Mortalidad por semana frente a la esperada (historial de la granja o meta del veterinario)."""
    from sqlalchemy.orm import object_session

    from . import mortalidad
    from .logic import organizacion_del_lote

    sesion = object_session(lote)
    m = mortalidad.comparar(sesion, lote, registros, organizacion_del_lote(lote)) if sesion is not None else {"disponible": False}
    if not m["disponible"]:
        return [], "Sin registros para comparar la mortalidad."
    filas = [["Semana (días)", "Real", "Esperada", "Acumulada real", "Acumulada esperada"]]
    for s in m["semanas"]:
        filas.append([f"{s['semana']} ({s['desde']}–{s['hasta']})", f"{s['real_pct']:.2f} %", f"{s['esperada_pct']:.2f} %",
                      f"{s['real_acum_pct']:.2f} %", f"{s['esperada_acum_pct']:.2f} %"])
    signo = "+" if m["diferencia_pp"] > 0 else ""
    nota = (f"Referencia: {m['texto_fuente']}. Al día {m['dia']}: real {m['real_pct']:.2f} %, esperada {m['esperada_pct']:.2f} % "
            f"({signo}{m['diferencia_pp']:.2f} puntos). En % de los pollitos alojados.")
    return (filas if len(filas) > 1 else []), nota


def _por_causa(lote) -> tuple[list[list], str]:
    """Aves muertas por causa (confirmada por el veterinario o, mientras tanto, la probable)."""
    from sqlalchemy.orm import object_session

    from .revision_bajas import bajas_por_causa

    sesion = object_session(lote)
    if sesion is None:
        return [], ""
    b = bajas_por_causa(sesion, lote)
    filas = [["Causa", "Aves", "% de las bajas", "Confirmadas", "Probables"]]
    filas += [[f["causa"], f["aves"], f"{f['pct']:.1f} %", f["confirmadas"], f["probables"]] for f in b["causas"]]
    if b["sin_dictamen"]:
        filas.append(["Sin dictamen del veterinario", b["sin_dictamen"],
                      f"{b['sin_dictamen'] / b['total'] * 100:.1f} %" if b["total"] else "—", "—", "—"])
    nota = (f"{b['total']} bajas en total. Confirmadas: con el resultado del laboratorio, el informe de la visita o, "
            "por las fotos y el reporte del personal, en el mismo dictamen. Probables: esperan esa confirmación.")
    return (filas if len(filas) > 1 else []), (nota if b["total"] else "El lote no tuvo bajas.")


def generar_pdf(lote, cierre, panel, registros, vacunas, tratamientos, alertas) -> BytesIO:
    from reportlab.graphics.shapes import Drawing, PolyLine, String
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    salida = BytesIO()
    hoy = date.today()
    doc = SimpleDocTemplate(
        salida,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"{'Cierre' if cierre else 'Avance'} de lote {lote.id} - AviSmart",
    )
    estilos = getSampleStyleSheet()
    elementos = [
        Paragraph("AviSmart · Reporte de cierre de lote" if cierre else "AviSmart · Reporte del lote en curso", estilos["Title"]),
        Paragraph(
            f"{lote.galpon.granja.nombre} · {lote.galpon.nombre} · línea {lote.linea}",
            estilos["Heading2"],
        ),
    ]
    if cierre is None:
        elementos.append(Paragraph(
            f"Datos al {hoy.strftime('%d/%m/%Y')}, día {panel['dia_vida']} de vida. "
            "El lote sigue en el galpón: la venta y el resultado económico van en el reporte de cierre.",
            estilos["BodyText"],
        ))
    elementos.append(Spacer(1, 5 * mm))

    if cierre is not None:
        resumen = [
            ["Ingreso", lote.fecha_ingreso.isoformat(), "Cierre", cierre.fecha_cierre.isoformat()],
            ["Población inicial", lote.poblacion_inicial, "Aves vendidas", cierre.aves_vendidas],
            ["Mortalidad", f'{panel["mortalidad_acumulada"]:.2f}%', "FCR ajustado por mortalidad", panel["fcr_ajustado"] or "—"],
            ["Aves vivas al cierre", panel["aves_vivas"], "FCR común (sin ajustar)", panel["fcr"] or "—"],
            ["Peso promedio de venta", f'{cierre.peso_total_kg * 1000 / cierre.aves_vendidas:,.0f} g', "EPEF", panel["epef"] or "—"],
            ["Último pesaje", f'{panel["peso_actual_g"]:.0f} g', "Peso total vendido", f"{cierre.peso_total_kg:,.1f} kg"],
        ]
        if cierre.peso_canal_kg:
            resumen.append(["Rendimiento de canal", f"{cierre.peso_canal_kg / cierre.peso_total_kg * 100:.1f} %", "Peso de canal", f"{cierre.peso_canal_kg:,.1f} kg"])
        if cierre.decomisos_aves is not None or cierre.pododermatitis_pct is not None:
            resumen.append(["Decomisos", cierre.decomisos_aves if cierre.decomisos_aves is not None else "—", "Pododermatitis",
                            f"{cierre.pododermatitis_pct:.1f} %" if cierre.pododermatitis_pct is not None else "—"])
    else:
        resumen = [
            ["Ingreso", lote.fecha_ingreso.isoformat(), "Edad", f'{panel["dia_vida"]} días'],
            ["Población inicial", lote.poblacion_inicial, "Aves vivas", panel["aves_vivas"]],
            ["Mortalidad", f'{panel["mortalidad_acumulada"]:.2f}%', "FCR ajustado por mortalidad", panel["fcr_ajustado"] or "—"],
            ["Último pesaje", f'{panel["peso_actual_g"]:.0f} g', "FCR común (sin ajustar)", panel["fcr"] or "—"],
            ["Alimento consumido", f'{panel["alimento_kg"]:,.1f} kg', "FCR últimos 7 días", panel.get("fcr_semana") or "—"],
        ]
    tabla = Table(resumen, colWidths=[38 * mm, 48 * mm, 38 * mm, 48 * mm])
    tabla.setStyle(_estilo_tabla())
    elementos.extend([tabla, Spacer(1, 5 * mm), Paragraph(f"Frente al estándar {lote.linea}", estilos["Heading2"])])
    filas_estandar, nota_estandar = _estandar(lote, registros)
    if filas_estandar:
        tabla = Table(filas_estandar, colWidths=[78 * mm, 32 * mm, 32 * mm, 30 * mm])
        tabla.setStyle(_estilo_tabla(encabezado=True))
        elementos.append(tabla)
    elementos.extend([Paragraph(nota_estandar, estilos["BodyText"]), Spacer(1, 5 * mm), Paragraph("Mortalidad por edad frente a la esperada", estilos["Heading2"])])
    filas_mortalidad, nota_mortalidad = _mortalidad(lote, registros)
    if filas_mortalidad:
        tabla = Table(filas_mortalidad, repeatRows=1, colWidths=[40 * mm, 30 * mm, 30 * mm, 36 * mm, 36 * mm])
        tabla.setStyle(_estilo_tabla(encabezado=True))
        elementos.append(tabla)
    elementos.extend([Paragraph(nota_mortalidad, estilos["BodyText"]), Spacer(1, 5 * mm), Paragraph("Bajas por causa", estilos["Heading2"])])
    filas_causa, nota_causa = _por_causa(lote)
    if filas_causa:
        tabla = Table(filas_causa, repeatRows=1, colWidths=[72 * mm, 20 * mm, 28 * mm, 26 * mm, 26 * mm])
        tabla.setStyle(_estilo_tabla(encabezado=True))
        elementos.append(tabla)
    elementos.extend([Paragraph(nota_causa, estilos["BodyText"]), Spacer(1, 5 * mm), Paragraph("Recepción de pollitos", estilos["Heading2"])])
    filas = _recepcion_filas(lote)
    tabla = Table(filas, colWidths=[38 * mm, 48 * mm, 38 * mm, 48 * mm])
    tabla.setStyle(_estilo_tabla())
    tabla.setStyle([("SPAN", (1, len(filas) - 1), (3, len(filas) - 1))])  # la fila de evidencias ocupa todo el ancho
    elementos.extend([tabla])
    if lote.observaciones:
        elementos.append(Paragraph(f"Observaciones de la recepción: {lote.observaciones}", estilos["BodyText"]))
    elementos.extend([Spacer(1, 6 * mm), Paragraph("Evolución de peso", estilos["Heading2"])])

    # Por día de vida y solo los días que se pesó (0 = sin pesaje).
    puntos = [((r.fecha - lote.fecha_ingreso).days, r.peso_muestra_g) for r in registros if r.peso_muestra_g]
    if len(puntos) >= 2:
        ancho, alto = 470, 150
        maximo = max(peso for _, peso in puntos) or 1
        escala_x = ancho / max(puntos[-1][0], 1)
        escala_y = (alto - 25) / maximo
        dibujo = Drawing(ancho, alto)
        dibujo.add(String(0, alto - 12, "Peso de muestra (g)", fontSize=8))
        dibujo.add(
            PolyLine(
                [(i * escala_x, 10 + peso * escala_y) for i, peso in puntos],
                strokeColor=colors.HexColor("#35624c"),
                strokeWidth=2,
            )
        )
        elementos.append(dibujo)
    else:
        elementos.append(Paragraph("No hay suficientes pesajes para trazar el gráfico.", estilos["BodyText"]))

    if cierre is not None:
        elementos.extend([Spacer(1, 5 * mm), Paragraph("Resultado económico", estilos["Heading2"])])
        economia = [
            ["Ingreso por venta", _dinero(cierre.ingreso_total)],
            ["Costo de pollitos", _dinero(cierre.costo_pollitos)],
            ["Costo de alimento", _dinero(cierre.costo_alimento)],
            ["Costo sanitario", _dinero(cierre.costo_sanidad)],
            ["Otros costos", _dinero(cierre.otros_costos)],
            ["Costos totales", _dinero(cierre.total_costos)],
            ["Margen", _dinero(cierre.margen)],
        ]
        tabla = Table(economia, colWidths=[80 * mm, 55 * mm])
        tabla.setStyle(_estilo_tabla())
        elementos.append(tabla)
    elementos.extend([PageBreak(), Paragraph("Registros diarios", estilos["Heading2"])])

    filas = [["Fecha", "Muertes", "Alimento kg", "Agua L", "Peso g"]]
    filas.extend(
        [[r.fecha.isoformat(), r.mortalidad, r.alimento_kg, r.agua_l, r.peso_muestra_g or "—"] for r in registros]
    )
    tabla = Table(filas, repeatRows=1, colWidths=[35 * mm, 28 * mm, 35 * mm, 30 * mm, 30 * mm])
    tabla.setStyle(_estilo_tabla(encabezado=True))
    elementos.extend([tabla, Spacer(1, 6 * mm), Paragraph("Resumen sanitario", estilos["Heading2"])])

    sanitario = [["Tipo", "Nombre", "Fecha", "Estado"]]
    sanitario.extend([["Vacuna", v.nombre, v.fecha_programada.isoformat(), v.estado] for v in vacunas])
    sanitario.extend([["Tratamiento", t.medicamento, t.fecha_inicio.isoformat(), t.estado] for t in tratamientos])
    tabla = Table(sanitario, repeatRows=1, colWidths=[32 * mm, 55 * mm, 35 * mm, 35 * mm])
    tabla.setStyle(_estilo_tabla(encabezado=True))
    elementos.extend(
        [
            tabla,
            Spacer(1, 5 * mm),
            Paragraph(f"Alertas registradas: {len(alertas)}", estilos["BodyText"]),
        ]
    )
    if cierre is not None:
        elementos.append(Paragraph(f"Observaciones de cierre: {cierre.observaciones or 'Sin observaciones.'}", estilos["BodyText"]))
    doc.build(elementos)
    salida.seek(0)
    return salida


def _o(valor, sufijo: str = "") -> str:
    return "—" if valor in (None, "") else f"{valor}{sufijo}"


SEXOS = {"MIXTO": "Mixto", "MACHOS": "Machos", "HEMBRAS": "Hembras"}


def _recepcion_filas(lote) -> list[list]:
    """Datos del ingreso del lote; los lotes antiguos pueden no tenerlos."""
    costo = None
    if lote.precio_pollito is not None:
        costo = _dinero(lote.precio_pollito * (lote.cantidad_recibida or lote.poblacion_inicial))
    return [
        ["Incubadora / proveedor", _o(lote.proveedor), "Guía de remisión", _o(lote.guia)],
        ["Sexo", SEXOS.get(lote.sexo or "", _o(lote.sexo)), "Fecha de llegada", lote.fecha_ingreso.isoformat()],
        ["Pollitos recibidos", _o(lote.cantidad_recibida), "Descartados al llegar", _o(lote.descarte_llegada)],
        ["Alojados en el galpón", lote.poblacion_inicial, "Peso al llegar", _o(lote.peso_llegada_g, " g")],
        ["Precio por pollito", _dinero(lote.precio_pollito) if lote.precio_pollito is not None else "—", "Costo de pollitos", _o(costo)],
        ["Meta de peso", _o(lote.peso_objetivo_g, " g"), "Edad de saca prevista", _o(lote.edad_saca_dias, " días")],
        ["Evidencias adjuntas", _evidencias(lote), "", ""],
    ]


def _evidencias(lote) -> str:
    """Resumen de las evidencias de la apertura (guía, certificados, fotos)."""
    from sqlalchemy.orm import object_session

    from .evidencias import resumen

    sesion = object_session(lote)
    filas = resumen(sesion, lote.id) if sesion is not None else []
    return "; ".join(f"{nombre} ({cantidad})" for nombre, cantidad in filas) or "—"


def _estilo_tabla(encabezado: bool = False):
    from reportlab.lib import colors
    from reportlab.platypus import TableStyle

    reglas = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5ce")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#f4f7f5")]),
    ]
    if encabezado:
        reglas.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#35624c")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]
        )
    return TableStyle(reglas)


def generar_excel(lote, cierre, panel, registros, vacunas, tratamientos, alertas) -> BytesIO:
    from openpyxl import Workbook
    from openpyxl.chart import LineChart, Reference
    from openpyxl.styles import Font, PatternFill

    libro = Workbook()
    resumen = libro.active
    resumen.title = "Cierre" if cierre else "Avance"
    resumen.append(["AviSmart", "Reporte de cierre de lote" if cierre else "Reporte del lote en curso"])
    resumen.append(["Granja", lote.galpon.granja.nombre])
    resumen.append(["Galpón", lote.galpon.nombre])
    resumen.append(["Línea", lote.linea])
    resumen.append(["Fecha de ingreso", lote.fecha_ingreso])
    if cierre is not None:
        resumen.append(["Fecha de cierre", cierre.fecha_cierre])
        resumen.append(["Población inicial", lote.poblacion_inicial])
        resumen.append(["Aves vendidas", cierre.aves_vendidas])
        resumen.append(["Peso total vendido (kg)", cierre.peso_total_kg])
        resumen.append(["Peso promedio de venta (g)", round(cierre.peso_total_kg * 1000 / cierre.aves_vendidas)])
    else:
        resumen.append(["Datos al", date.today()])
        resumen.append(["Edad (días)", panel["dia_vida"]])
        resumen.append(["Población inicial", lote.poblacion_inicial])
        resumen.append(["Aves vivas", panel["aves_vivas"]])
        resumen.append(["Último pesaje (g)", panel["peso_actual_g"]])
        resumen.append(["Alimento consumido (kg)", panel["alimento_kg"]])
    resumen.append(["Mortalidad acumulada (%)", panel["mortalidad_acumulada"]])
    resumen.append(["FCR ajustado por mortalidad", panel["fcr_ajustado"]])
    resumen.append(["FCR común (sin ajustar)", panel["fcr"]])
    if cierre is None:
        resumen.append(["FCR últimos 7 días", panel.get("fcr_semana")])
    resumen.append(["EPEF", panel["epef"]])
    if cierre is not None:
        resumen.append(["Ingreso total", cierre.ingreso_total])
        resumen.append(["Costos totales", cierre.total_costos])
        resumen.append(["Margen", cierre.margen])
        resumen.append(["Observaciones", cierre.observaciones])
    else:
        resumen.append(["Nota", "El lote sigue en el galpón: la venta y el resultado económico van en el reporte de cierre."])

    hoja = libro.create_sheet("Estándar de la línea", 1)
    filas_estandar, nota_estandar = _estandar(lote, registros)
    for fila in filas_estandar:
        hoja.append(fila)
    hoja.append([])
    hoja.append([nota_estandar])
    hoja.column_dimensions["A"].width = 48
    for col in "BCD":
        hoja.column_dimensions[col].width = 16

    hoja = libro.create_sheet("Mortalidad por edad", 2)
    filas_mortalidad, nota_mortalidad = _mortalidad(lote, registros)
    for fila in filas_mortalidad:
        hoja.append(fila)
    hoja.append([])
    hoja.append([nota_mortalidad])

    hoja = libro.create_sheet("Bajas por causa", 3)
    filas_causa, nota_causa = _por_causa(lote)
    for fila in filas_causa:
        hoja.append(fila)
    hoja.append([])
    hoja.append([nota_causa])

    recepcion = libro.create_sheet("Recepción", 4)
    recepcion.append(["Dato", "Valor"])
    for fila in [
        ["Incubadora / proveedor", lote.proveedor],
        ["Guía de remisión", lote.guia],
        ["Sexo", SEXOS.get(lote.sexo or "", lote.sexo)],
        ["Fecha de llegada", lote.fecha_ingreso],
        ["Pollitos recibidos", lote.cantidad_recibida],
        ["Descartados al llegar", lote.descarte_llegada],
        ["Alojados en el galpón", lote.poblacion_inicial],
        ["Peso al llegar (g)", lote.peso_llegada_g],
        ["Precio por pollito (S/)", lote.precio_pollito],
        ["Costo de pollitos (S/)", round(lote.precio_pollito * (lote.cantidad_recibida or lote.poblacion_inicial), 2) if lote.precio_pollito is not None else None],
        ["Meta de peso (g)", lote.peso_objetivo_g],
        ["Edad de saca prevista (días)", lote.edad_saca_dias],
        ["Observaciones de la recepción", lote.observaciones],
    ]:
        recepcion.append(fila)

    hoja = libro.create_sheet("Registros diarios")
    hoja.append(["Fecha", "Mortalidad", "Sacrificadas", "Alimento kg", "Agua L", "Peso muestra g", "Uniformidad %", "Horas de luz", "Tipo de alimento"])
    for r in registros:
        hoja.append([r.fecha, r.mortalidad, r.descartadas or 0, r.alimento_kg, r.agua_l, r.peso_muestra_g or None, r.uniformidad_pct, r.horas_luz, r.fase_alimento or ""])
    if registros:
        grafico = LineChart()
        grafico.title = "Evolución del peso de muestra"
        grafico.y_axis.title = "Peso (g)"
        grafico.x_axis.title = "Fecha"
        datos = Reference(hoja, min_col=6, min_row=1, max_row=1 + len(registros))
        categorias = Reference(hoja, min_col=1, min_row=2, max_row=1 + len(registros))
        grafico.add_data(datos, titles_from_data=True)
        grafico.set_categories(categorias)
        hoja.add_chart(grafico, "K2")

    sanidad = libro.create_sheet("Sanidad")
    sanidad.append(["Tipo", "Nombre", "Fecha programada / inicio", "Aplicada", "Estado", "Detalle"])
    for v in vacunas:
        sanidad.append(["Vacuna", v.nombre, v.fecha_programada, v.fecha_aplicacion, v.estado, v.observacion])
    for t in tratamientos:
        sanidad.append(["Tratamiento", t.medicamento, t.fecha_inicio, None, t.estado, t.diagnostico])

    hoja_alertas = libro.create_sheet("Alertas")
    hoja_alertas.append(["Fecha", "Tipo", "Mensaje", "Estado", "Observación"])
    for a in alertas:
        hoja_alertas.append([a.creada_en, a.tipo, a.mensaje, a.estado, a.observacion])

    for ws in libro.worksheets:
        ws.freeze_panes = "A2"
        for celda in ws[1]:
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="35624C")
        for columna in ws.columns:
            letra = columna[0].column_letter
            ancho = min(max(len(str(c.value or "")) for c in columna) + 2, 55)
            ws.column_dimensions[letra].width = ancho

    salida = BytesIO()
    libro.save(salida)
    salida.seek(0)
    return salida
