"""Comprobantes de compras y ventas y reporte mensual en soles para SUNAT (solo el productor).

Las operaciones ya están en AviSmart: la compra de pollitos (al abrir el lote), los ingresos de alimento a la bodega,
los gastos del lote y la venta del cierre. A cada una se le agrega su comprobante (factura, boleta, recibo por
honorarios, liquidación de compra o ticket) y si lleva IGV. El reporte del mes ordena compras y ventas como los
registros de compras y de ventas, con base imponible, IGV y total, para el contador. No emite comprobantes
electrónicos ni presenta declaraciones.

IGV: si la operación está gravada, el monto anotado ya incluye el 18 % (base = total ÷ 1,18). Si una operación está
exonerada o inafecta lo decide el productor con su contador: el sistema no lo supone.
"""
import re
from datetime import date, datetime
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from .costos import CATEGORIAS
from .db import get_db
from .models import Bodega, CierreLote, Comprobante, Galpon, GastoLote, Granja, Lote, MovimientoBodega, Organizacion, Usuario
from .security import organizacion_de, require

router = APIRouter()
productor = require("PRODUCTOR")

TASA_IGV = 0.18
TIPOS = {
    "01": "Factura",
    "03": "Boleta de venta",
    "02": "Recibo por honorarios",
    "04": "Liquidación de compra",
    "12": "Ticket",
}
TIPOS_VENTA = ("01", "03")
IGV = {"GRAVADO": "Gravado (incluye IGV)", "EXONERADO": "Exonerado", "INAFECTO": "Inafecto"}
ORIGENES = {"POLLITOS": "Compra", "ALIMENTO": "Compra", "GASTO": "Compra", "VENTA": "Venta"}
DOCUMENTOS = {"6": "RUC", "1": "DNI"}


def ruc_valido(ruc: str) -> bool:
    """RUC peruano: 11 dígitos, empieza en 10, 15, 16, 17 o 20 y su último dígito es el verificador (módulo 11)."""
    if not re.fullmatch(r"\d{11}", ruc) or ruc[:2] not in ("10", "15", "16", "17", "20"):
        return False
    suma = sum(int(d) * f for d, f in zip(ruc[:10], (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)))
    verificador = (11 - suma % 11) % 10  # 10 → 0 y 11 → 1
    return verificador == int(ruc[10])


class RucIn(BaseModel):
    ruc: str = Field(default="", max_length=11)


class ComprobanteIn(BaseModel):
    origen: str
    origen_id: int
    tipo: str
    # Largos holgados: el formato exacto se revisa abajo, con un mensaje que dice qué corregir.
    serie: str = Field(min_length=1, max_length=12)
    numero: str = Field(min_length=1, max_length=20)
    fecha_emision: date
    doc_numero: str = Field(default="", max_length=20)
    razon_social: str = Field(default="", max_length=160)
    igv: str


def _mes(texto: str) -> tuple[date, date]:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", texto):
        raise HTTPException(status_code=400, detail="El período debe tener la forma AAAA-MM")
    anio, mes = map(int, texto.split("-"))
    inicio = date(anio, mes, 1)
    fin = date(anio + (mes == 12), mes % 12 + 1, 1)
    return inicio, fin


def _operaciones(db: Session, org: int | None) -> list[dict]:
    """Todas las compras y ventas de la empresa con su comprobante, si lo tienen."""
    lotes = (db.query(Lote).join(Galpon, Lote.galpon_id == Galpon.id).join(Granja, Galpon.granja_id == Granja.id)
             .options(joinedload(Lote.galpon).joinedload(Galpon.granja)).filter(Granja.organizacion_id == org).all())
    por_id = {l.id: l for l in lotes}
    lugar = lambda l: f"{l.galpon.granja.nombre} · {l.galpon.nombre}"  # noqa: E731
    ops = []
    for l in lotes:
        if l.precio_pollito is not None:
            cantidad = l.cantidad_recibida or l.poblacion_inicial
            ops.append({"origen": "POLLITOS", "origen_id": l.id, "fecha": l.fecha_ingreso, "lugar": lugar(l), "contraparte": l.proveedor or "",
                        "concepto": f"Pollitos BB {l.linea} · {cantidad:,} × S/ {l.precio_pollito:.2f}" + (f" · guía {l.guia}" if l.guia else ""),
                        "total": round(l.precio_pollito * cantidad, 2)})
    if por_id:
        for g in db.query(GastoLote).filter(GastoLote.lote_id.in_(list(por_id))):
            ops.append({"origen": "GASTO", "origen_id": g.id, "fecha": g.fecha, "lugar": lugar(por_id[g.lote_id]), "contraparte": "",
                        "concepto": CATEGORIAS.get(g.categoria, g.categoria) + (f" · {g.detalle}" if g.detalle else ""), "total": round(g.monto, 2)})
        for c in db.query(CierreLote).filter(CierreLote.lote_id.in_(list(por_id))):
            ops.append({"origen": "VENTA", "origen_id": c.id, "fecha": c.fecha_cierre, "lugar": lugar(por_id[c.lote_id]), "contraparte": "",
                        "concepto": f"Venta de pollo vivo · {c.aves_vendidas:,} aves · {c.peso_total_kg:,.1f} kg × S/ {c.precio_venta_kg:.2f}",
                        "total": round(c.ingreso_total, 2)})
    for m, b, granja in (db.query(MovimientoBodega, Bodega, Granja).join(Bodega, MovimientoBodega.bodega_id == Bodega.id)
                         .join(Granja, Bodega.granja_id == Granja.id)
                         .filter(Granja.organizacion_id == org, MovimientoBodega.tipo == "INGRESO", MovimientoBodega.costo_total.isnot(None))):
        ops.append({"origen": "ALIMENTO", "origen_id": m.id, "fecha": m.fecha, "lugar": f"{granja.nombre} · {b.nombre}", "contraparte": m.proveedor or "",
                    "concepto": f"Alimento {m.fase} · {m.kg:,.0f} kg" + (f" · guía {m.guia}" if m.guia else ""), "total": round(m.costo_total, 2)})

    comprobantes = {(c.origen, c.origen_id): c for c in db.query(Comprobante).filter(Comprobante.organizacion_id == org)}
    for op in ops:
        c = comprobantes.get((op["origen"], op["origen_id"]))
        op["clase"] = ORIGENES[op["origen"]]
        op["comprobante"] = _comprobante(c) if c else None
        op["fecha_registro"] = c.fecha_emision if c else op["fecha"]
        if c is None:
            op["base"] = op["igv"] = op["no_gravado"] = None
        elif c.igv == "GRAVADO":
            op["base"] = round(op["total"] / (1 + TASA_IGV), 2)
            op["igv"] = round(op["total"] - op["base"], 2)
            op["no_gravado"] = 0.0
        else:
            op["base"], op["igv"], op["no_gravado"] = 0.0, 0.0, op["total"]
    ops.sort(key=lambda o: (o["fecha_registro"], o["origen"], o["origen_id"]))
    return ops


def _comprobante(c: Comprobante) -> dict:
    return {
        "id": c.id, "tipo": c.tipo, "tipo_nombre": TIPOS.get(c.tipo, c.tipo), "serie": c.serie, "numero": c.numero,
        "fecha_emision": c.fecha_emision.isoformat(), "doc_tipo": c.doc_tipo, "doc_numero": c.doc_numero, "razon_social": c.razon_social,
        "igv": c.igv, "igv_nombre": IGV.get(c.igv, c.igv),
    }


def _del_mes(ops: list[dict], inicio: date, fin: date) -> list[dict]:
    return [o for o in ops if inicio <= o["fecha_registro"] < fin]


def _totales(ops: list[dict]) -> dict:
    con = [o for o in ops if o["comprobante"]]
    return {
        "operaciones": len(ops), "con_comprobante": len(con), "total": round(sum(o["total"] for o in ops), 2),
        "base": round(sum(o["base"] for o in con), 2), "igv": round(sum(o["igv"] for o in con), 2),
        "no_gravado": round(sum(o["no_gravado"] for o in con), 2),
        "sin_comprobante": round(sum(o["total"] for o in ops if not o["comprobante"]), 2),
    }


def _salida(o: dict) -> dict:
    return {**{k: v for k, v in o.items() if k not in ("fecha", "fecha_registro")}, "fecha": o["fecha"].isoformat(),
            "fecha_registro": o["fecha_registro"].isoformat()}


@router.get("/api/sunat")
def ver(mes: str = Query(default=""), db: Session = Depends(get_db), usuario: Usuario = Depends(productor)):
    mes = mes or date.today().strftime("%Y-%m")
    inicio, fin = _mes(mes)
    org = organizacion_de(usuario)
    ops = _operaciones(db, org)
    del_mes = _del_mes(ops, inicio, fin)
    compras = [o for o in del_mes if o["clase"] == "Compra"]
    ventas = [o for o in del_mes if o["clase"] == "Venta"]
    organizacion = db.get(Organizacion, org)
    meses = sorted({o["fecha_registro"].strftime("%Y-%m") for o in ops} | {date.today().strftime("%Y-%m")}, reverse=True)
    return {
        "mes": mes, "meses": meses, "empresa": organizacion.nombre if organizacion else "", "ruc": organizacion.ruc if organizacion else None,
        "compras": [_salida(o) for o in compras], "ventas": [_salida(o) for o in ventas],
        "totales": {"compras": _totales(compras), "ventas": _totales(ventas)},
        "tipos": TIPOS, "tipos_venta": list(TIPOS_VENTA), "igv": IGV, "tasa_igv": TASA_IGV,
    }


@router.put("/api/organizacion/ruc")
def guardar_ruc(body: RucIn, db: Session = Depends(get_db), usuario: Usuario = Depends(productor)):
    ruc = body.ruc.strip()
    if ruc and not ruc_valido(ruc):
        raise HTTPException(status_code=400, detail="El RUC no es válido: son 11 dígitos y el último debe coincidir con el dígito verificador")
    organizacion = db.get(Organizacion, organizacion_de(usuario))
    organizacion.ruc = ruc or None
    db.commit()
    return {"ruc": organizacion.ruc}


def _origen_de_la_empresa(db: Session, origen: str, origen_id: int, org: int | None) -> bool:
    if origen == "ALIMENTO":
        fila = (db.query(MovimientoBodega).join(Bodega, MovimientoBodega.bodega_id == Bodega.id).join(Granja, Bodega.granja_id == Granja.id)
                .filter(MovimientoBodega.id == origen_id, MovimientoBodega.tipo == "INGRESO", Granja.organizacion_id == org).first())
        return fila is not None
    modelo, campo = {"POLLITOS": (Lote, Lote.id), "GASTO": (GastoLote, GastoLote.id), "VENTA": (CierreLote, CierreLote.id)}[origen]
    consulta = db.query(modelo)
    if modelo is not Lote:
        consulta = consulta.join(Lote, modelo.lote_id == Lote.id)
    fila = (consulta.join(Galpon, Lote.galpon_id == Galpon.id).join(Granja, Galpon.granja_id == Granja.id)
            .filter(campo == origen_id, Granja.organizacion_id == org).first())
    return fila is not None and (origen != "POLLITOS" or fila.precio_pollito is not None)


@router.put("/api/sunat/comprobantes")
def guardar_comprobante(body: ComprobanteIn, db: Session = Depends(get_db), usuario: Usuario = Depends(productor)):
    org = organizacion_de(usuario)
    if body.origen not in ORIGENES:
        raise HTTPException(status_code=400, detail="Operación no válida")
    if not _origen_de_la_empresa(db, body.origen, body.origen_id, org):
        raise HTTPException(status_code=404, detail="Operación no encontrada")
    venta = body.origen == "VENTA"
    if body.tipo not in TIPOS or (venta and body.tipo not in TIPOS_VENTA):
        raise HTTPException(status_code=400, detail="Una venta se sustenta con factura o boleta" if venta else "Elige el tipo de comprobante")
    serie = body.serie.strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{4}", serie):
        raise HTTPException(status_code=400, detail="La serie tiene 4 letras o números (por ejemplo F001, B001 o 0001)")
    numero = body.numero.strip()
    if not re.fullmatch(r"\d{1,8}", numero) or int(numero) == 0:
        raise HTTPException(status_code=400, detail="El número del comprobante tiene hasta 8 dígitos")
    numero = str(int(numero))
    if body.fecha_emision > date.today() or body.fecha_emision.year < 2000:
        raise HTTPException(status_code=400, detail="La fecha de emisión no puede ser futura")
    documento = re.sub(r"\D", "", body.doc_numero)
    if documento and len(documento) == 11:
        if not ruc_valido(documento):
            raise HTTPException(status_code=400, detail="El RUC no es válido: revisa los 11 dígitos")
        doc_tipo = "6"
    elif documento and len(documento) == 8:
        doc_tipo = "1"
    elif documento:
        raise HTTPException(status_code=400, detail="Anota un RUC (11 dígitos) o un DNI (8 dígitos)")
    else:
        doc_tipo = ""
    if body.tipo in ("01", "02") and doc_tipo != "6":
        quien = "del cliente" if venta else "del proveedor"
        raise HTTPException(status_code=400, detail=f"{TIPOS[body.tipo]}: falta el RUC {quien}")
    razon = re.sub(r"\s+", " ", body.razon_social).strip()
    if documento and len(razon) < 2:
        raise HTTPException(status_code=400, detail="Falta el nombre o la razón social")
    if body.igv not in IGV:
        raise HTTPException(status_code=400, detail="Indica si la operación está gravada, exonerada o inafecta")
    igv = "INAFECTO" if body.tipo == "02" else body.igv  # el recibo por honorarios no lleva IGV

    repetido = (db.query(Comprobante).filter(Comprobante.organizacion_id == org, Comprobante.tipo == body.tipo, Comprobante.serie == serie,
                                             Comprobante.numero == numero, Comprobante.doc_numero == documento,
                                             (Comprobante.origen != body.origen) | (Comprobante.origen_id != body.origen_id)).first())
    if repetido and venta == (repetido.origen == "VENTA"):
        raise HTTPException(status_code=400, detail=f"Ese comprobante ({serie}-{numero}) ya está anotado en otra operación")

    c = db.query(Comprobante).filter(Comprobante.origen == body.origen, Comprobante.origen_id == body.origen_id).first()
    if c is None:
        c = Comprobante(organizacion_id=org, origen=body.origen, origen_id=body.origen_id, usuario_id=usuario.id, creado_en=datetime.now())
        db.add(c)
    c.tipo, c.serie, c.numero, c.fecha_emision = body.tipo, serie, numero, body.fecha_emision
    c.doc_tipo, c.doc_numero, c.razon_social, c.igv = doc_tipo, documento, razon, igv
    c.usuario_id = usuario.id
    db.commit()
    return _comprobante(c)


@router.delete("/api/sunat/comprobantes/{comprobante_id}")
def quitar_comprobante(comprobante_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(productor)):
    c = db.get(Comprobante, comprobante_id)
    if c is None or c.organizacion_id != organizacion_de(usuario):
        raise HTTPException(status_code=404, detail="Comprobante no encontrado")
    db.delete(c)
    db.commit()
    return {"ok": True}


def generar_excel(datos: dict) -> BytesIO:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    libro = Workbook()
    resumen = libro.active
    resumen.title = "Resumen"
    resumen.append(["Dato", "Valor"])
    resumen.append(["Empresa", datos["empresa"]])
    resumen.append(["RUC", datos["ruc"] or "Sin registrar"])
    resumen.append(["Período", datos["mes"]])
    resumen.append(["Moneda", "Soles (S/)"])
    for clase, t in (("Compras", datos["totales"]["compras"]), ("Ventas", datos["totales"]["ventas"])):
        resumen.append([f"{clase}: base imponible", t["base"]])
        resumen.append([f"{clase}: IGV", t["igv"]])
        resumen.append([f"{clase}: exonerado o inafecto", t["no_gravado"]])
        resumen.append([f"{clase}: total con comprobante", round(t["base"] + t["igv"] + t["no_gravado"], 2)])
        resumen.append([f"{clase}: sin comprobante (no van al registro)", t["sin_comprobante"]])
    resumen.append(["Nota", "Documento de apoyo para el contador, armado con lo anotado en AviSmart. No reemplaza los registros de compras "
                            "y ventas electrónicos ni la declaración ante SUNAT. Las operaciones gravadas se anotaron con el IGV incluido."])

    encabezado = ["Fecha de emisión", "Tipo", "Comprobante", "Serie", "Número", "Tipo de documento", "N.° de documento",
                  "Nombre o razón social", "Base imponible", "IGV", "Exonerado o inafecto", "Total", "Detalle", "Granja"]
    for titulo, filas in (("Compras", datos["compras"]), ("Ventas", datos["ventas"])):
        hoja = libro.create_sheet(titulo)
        hoja.append(encabezado)
        for o in filas:
            c = o["comprobante"]
            if not c:
                continue
            hoja.append([date.fromisoformat(c["fecha_emision"]), c["tipo"], c["tipo_nombre"], c["serie"], c["numero"],
                         DOCUMENTOS.get(c["doc_tipo"], ""), c["doc_numero"], c["razon_social"], o["base"], o["igv"], o["no_gravado"], o["total"],
                         o["concepto"], o["lugar"]])
    hoja = libro.create_sheet("Sin comprobante")
    hoja.append(["Fecha", "Compra o venta", "Detalle", "Proveedor anotado", "Total", "Granja"])
    for o in datos["compras"] + datos["ventas"]:
        if not o["comprobante"]:
            hoja.append([date.fromisoformat(o["fecha"]), o["clase"], o["concepto"], o["contraparte"], o["total"], o["lugar"]])

    for ws in libro.worksheets:
        ws.freeze_panes = "A2"
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="35624C")
        for columna in ws.columns:
            ancho = min(max(len(str(c.value if c.value is not None else "")) for c in columna) + 2, 60)
            ws.column_dimensions[columna[0].column_letter].width = max(ancho, 8)
        for fila in ws.iter_rows(min_row=2):
            for c in fila:
                if isinstance(c.value, float):
                    c.number_format = "#,##0.00"
    salida = BytesIO()
    libro.save(salida)
    salida.seek(0)
    return salida


@router.get("/api/sunat/reporte.xlsx")
def reporte(mes: str = Query(default=""), db: Session = Depends(get_db), usuario: Usuario = Depends(productor)):
    datos = ver(mes, db, usuario)
    return StreamingResponse(generar_excel(datos), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="avismart-sunat-{datos["mes"]}.xlsx"'})
