"""Libro de medicamentos del cliente: qué entra al almacén de la granja y en qué se usa.

- Ingreso: producto del catálogo, lote del fabricante, vencimiento, cantidad y unidad, proveedor, registro SENASA y guía o factura.
- Salida: cantidad usada en una fecha. Si se liga a un tratamiento, queda la trazabilidad: qué lote del fármaco recibió
  qué lote de pollos (aparece en el informe sanitario).
- Existencias = ingreso − Σ salidas. No se puede sacar más de lo que hay ni usar un producto vencido.
- Vencido o por vencer (DIAS_AVISO días): se resalta en la pantalla y en la bandeja del veterinario.
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import catalogo
from .db import get_db
from .models import Galpon, Granja, IngresoMedicamento, Lote, SalidaMedicamento, Tratamiento, Usuario
from .security import organizacion_de, require

router = APIRouter()
cliente = require("ADMIN", "PRODUCTOR", "OPERARIO", "VETERINARIO")
almacen = require("ADMIN", "PRODUCTOR", "OPERARIO", "VETERINARIO")
gestor = require("ADMIN", "PRODUCTOR")

DIAS_AVISO = 30
UNIDADES = ("frascos", "L", "mL", "kg", "g", "sobres", "dosis")


class IngresoIn(BaseModel):
    medicamento: str
    lote_fabricante: str = Field(min_length=2, max_length=60)
    vencimiento: date
    cantidad: float = Field(gt=0, le=100_000)
    unidad: str
    proveedor: str = Field(default="", max_length=120)
    registro_senasa: str = Field(default="", max_length=40)
    documento: str = Field(default="", max_length=40)
    fecha_ingreso: date


class SalidaIn(BaseModel):
    fecha: date
    cantidad: float = Field(gt=0, le=100_000)
    tratamiento_id: int | None = None
    motivo: str = Field(default="", max_length=200)


def _salidas(db: Session, ids: list[int]) -> dict[int, list[SalidaMedicamento]]:
    por = {}
    for s in db.query(SalidaMedicamento).filter(SalidaMedicamento.ingreso_id.in_(ids or [0])).order_by(SalidaMedicamento.fecha):
        por.setdefault(s.ingreso_id, []).append(s)
    return por


def _estado(i: IngresoMedicamento, existencias: float, hoy: date) -> str:
    if existencias <= 0:
        return "AGOTADO"
    if i.vencimiento < hoy:
        return "VENCIDO"
    if i.vencimiento <= hoy + timedelta(days=DIAS_AVISO):
        return "POR_VENCER"
    return "VIGENTE"


def resumen(db: Session, org: int) -> dict:
    """Vencidos y por vencer con existencias (para la bandeja del veterinario)."""
    hoy = date.today()
    ingresos = db.query(IngresoMedicamento).filter(IngresoMedicamento.organizacion_id == org).all()
    salidas = _salidas(db, [i.id for i in ingresos])
    estados = [_estado(i, i.cantidad - sum(s.cantidad for s in salidas.get(i.id, [])), hoy) for i in ingresos]
    return {"vencidos": estados.count("VENCIDO"), "por_vencer": estados.count("POR_VENCER")}


@router.get("/api/medicamentos")
def ver(db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    org = organizacion_de(usuario)
    hoy = date.today()
    ingresos = db.query(IngresoMedicamento).filter(IngresoMedicamento.organizacion_id == org) \
        .order_by(IngresoMedicamento.vencimiento, IngresoMedicamento.id).all()
    salidas = _salidas(db, [i.id for i in ingresos])
    tratamientos = {t.id: t for t in db.query(Tratamiento).filter(Tratamiento.id.in_({s.tratamiento_id for l in salidas.values() for s in l if s.tratamiento_id} or {0}))}
    galpones = {l.id: l.galpon.nombre for l in db.query(Lote).filter(Lote.id.in_({t.lote_id for t in tratamientos.values()} or {0}))}
    filas = []
    for i in ingresos:
        usadas = salidas.get(i.id, [])
        existencias = round(i.cantidad - sum(s.cantidad for s in usadas), 3)
        filas.append({
            "id": i.id, "medicamento": i.medicamento, "lote_fabricante": i.lote_fabricante, "vencimiento": i.vencimiento.isoformat(),
            "dias_para_vencer": (i.vencimiento - hoy).days, "cantidad": i.cantidad, "unidad": i.unidad, "existencias": existencias,
            "proveedor": i.proveedor, "registro_senasa": i.registro_senasa, "documento": i.documento, "fecha_ingreso": i.fecha_ingreso.isoformat(),
            "estado": _estado(i, existencias, hoy), "antibiotico": catalogo.ANTIBIOTICOS.get(i.medicamento),
            "salidas": [
                {"id": s.id, "fecha": s.fecha.isoformat(), "cantidad": s.cantidad, "motivo": s.motivo,
                 "tratamiento": ({"id": s.tratamiento_id, "galpon": galpones.get(tratamientos[s.tratamiento_id].lote_id, ""),
                                  "inicio": tratamientos[s.tratamiento_id].fecha_inicio.isoformat()} if s.tratamiento_id in tratamientos else None)}
                for s in usadas
            ],
        })
    # Tratamientos de los lotes activos, para ligar una salida.
    activos = (
        db.query(Tratamiento).join(Lote, Tratamiento.lote_id == Lote.id).join(Galpon, Lote.galpon_id == Galpon.id).join(Granja, Galpon.granja_id == Granja.id)
        .filter(Granja.organizacion_id == org, Lote.estado == "ACTIVO").order_by(Tratamiento.fecha_inicio.desc()).all()
    )
    return {
        "dias_aviso": DIAS_AVISO, "unidades": UNIDADES, "medicamentos": [m["nombre"] for m in catalogo.MEDICAMENTOS],
        "ingresos": filas, "resumen": resumen(db, org),
        "tratamientos": [{"id": t.id, "medicamento": t.medicamento, "galpon": t.lote.galpon.nombre, "inicio": t.fecha_inicio.isoformat(), "estado": t.estado}
                         for t in activos],
    }


@router.post("/api/medicamentos/ingresos")
def ingresar(body: IngresoIn, db: Session = Depends(get_db), usuario: Usuario = Depends(almacen)):
    if catalogo.medicamento(body.medicamento) is None:
        raise HTTPException(status_code=400, detail="Elige un medicamento del catálogo")
    if body.unidad not in UNIDADES:
        raise HTTPException(status_code=400, detail="Unidad no válida")
    if body.fecha_ingreso > date.today() or body.fecha_ingreso < date.today() - timedelta(days=365):
        raise HTTPException(status_code=400, detail="La fecha de ingreso debe ser del último año y no futura")
    if body.vencimiento <= body.fecha_ingreso:
        raise HTTPException(status_code=400, detail="El producto ya llegó vencido: no lo registres en el almacén")
    db.add(IngresoMedicamento(
        organizacion_id=organizacion_de(usuario), medicamento=body.medicamento, lote_fabricante=body.lote_fabricante.strip().upper(),
        vencimiento=body.vencimiento, cantidad=body.cantidad, unidad=body.unidad, proveedor=body.proveedor.strip(),
        registro_senasa=body.registro_senasa.strip().upper(), documento=body.documento.strip(), fecha_ingreso=body.fecha_ingreso,
        usuario_id=usuario.id, creado_en=datetime.now(),
    ))
    db.commit()
    return ver(db, usuario)


def _ingreso(db: Session, ingreso_id: int, usuario: Usuario) -> IngresoMedicamento:
    i = db.get(IngresoMedicamento, ingreso_id)
    if i is None or i.organizacion_id != organizacion_de(usuario):
        raise HTTPException(status_code=404, detail="Medicamento no encontrado")
    return i


@router.post("/api/medicamentos/ingresos/{ingreso_id}/salidas")
def sacar(ingreso_id: int, body: SalidaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(almacen)):
    i = _ingreso(db, ingreso_id, usuario)
    if not i.fecha_ingreso <= body.fecha <= date.today():
        raise HTTPException(status_code=400, detail="La fecha debe ser desde el ingreso del producto hasta hoy")
    if body.fecha > i.vencimiento:
        raise HTTPException(status_code=400, detail=f"El lote {i.lote_fabricante} venció el {i.vencimiento:%d/%m/%Y}: no se puede usar")
    usado = sum(s.cantidad for s in db.query(SalidaMedicamento).filter(SalidaMedicamento.ingreso_id == i.id))
    if body.cantidad > i.cantidad - usado + 1e-9:
        raise HTTPException(status_code=400, detail=f"Solo quedan {i.cantidad - usado:g} {i.unidad} de este lote")
    if body.tratamiento_id is not None:
        t = db.get(Tratamiento, body.tratamiento_id)
        lote = db.get(Lote, t.lote_id) if t else None
        if t is None or lote is None or lote.galpon.granja.organizacion_id != i.organizacion_id:
            raise HTTPException(status_code=404, detail="Tratamiento no encontrado")
        if t.medicamento != i.medicamento:
            raise HTTPException(status_code=400, detail=f"Ese tratamiento es de {t.medicamento}, no de {i.medicamento}")
    elif len(body.motivo.strip()) < 3:
        raise HTTPException(status_code=400, detail="Liga la salida a un tratamiento o escribe el motivo (descarte, devolución…)")
    db.add(SalidaMedicamento(ingreso_id=i.id, fecha=body.fecha, cantidad=body.cantidad, tratamiento_id=body.tratamiento_id,
                             motivo=body.motivo.strip(), usuario_id=usuario.id, creado_en=datetime.now()))
    db.commit()
    return ver(db, usuario)


@router.delete("/api/medicamentos/ingresos/{ingreso_id}")
def quitar(ingreso_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(gestor)):
    i = _ingreso(db, ingreso_id, usuario)
    if db.query(SalidaMedicamento).filter(SalidaMedicamento.ingreso_id == i.id).first():
        raise HTTPException(status_code=400, detail="Ese lote ya tiene salidas registradas: queda en el libro")
    db.delete(i)
    db.commit()
    return ver(db, usuario)


def lotes_del_farmaco(db: Session, tratamiento_ids: list[int]) -> dict[int, list[str]]:
    """Lotes del fabricante usados en cada tratamiento (para el informe sanitario)."""
    salida = {}
    filas = db.query(SalidaMedicamento, IngresoMedicamento).join(IngresoMedicamento, SalidaMedicamento.ingreso_id == IngresoMedicamento.id) \
        .filter(SalidaMedicamento.tratamiento_id.in_(tratamiento_ids or [0])).all()
    for s, i in filas:
        salida.setdefault(s.tratamiento_id, [])
        if i.lote_fabricante not in salida[s.tratamiento_id]:
            salida[s.tratamiento_id].append(i.lote_fabricante)
    return salida
