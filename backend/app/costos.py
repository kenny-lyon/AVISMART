"""Costos del lote durante la campaña (solo el productor): pollitos + alimento consumido + gastos anotados.

- Costo por kilo vivo de hoy = costo acumulado ÷ (aves vivas × peso promedio del último pesaje). En las primeras
  DIA_MINIMO días no se muestra: con pollos que pesan casi nada el número sale enorme y no dice nada.
- Proyección a la saca: peso y aves que estima la predicción; el alimento que falta se calcula con los kilos que
  todavía tienen que ganar por la conversión actual (FCR) al precio que viene pagando el lote. Los gastos que aún no
  se anotan (sueldos de los meses que faltan, gas, etc.) no entran: la pantalla lo dice.
- Al cerrar el lote, estos montos llenan el formulario del cierre.
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import evidencias, inventario, prediccion
from .db import get_db
from .logic import indicadores
from .models import CierreLote, Comprobante, Galpon, GastoLote, Granja, Lote, RegistroDiario, Usuario
from .security import require

router = APIRouter()
gestor = require("PRODUCTOR")

CATEGORIAS = {
    "SANIDAD": "Vacunas y medicamentos",
    "CALEFACCION": "Calefacción (gas, carbón, leña)",
    "CAMA": "Cama (viruta, cascarilla)",
    "SERVICIOS": "Luz y agua",
    "OPERARIO": "Sueldo del operario",
    "VETERINARIO": "Honorarios del veterinario",
    "TRANSPORTE": "Transporte",
    "OTROS": "Otros",
}
DIA_MINIMO = 14
FCR_SIN_DATO = 1.7  # si todavía no hay conversión calculada


class GastoIn(BaseModel):
    fecha: date
    categoria: str = Field(min_length=3, max_length=20)
    monto: float = Field(gt=0, le=1_000_000)
    detalle: str = Field(default="", max_length=200)


def _gasto(g: GastoLote) -> dict:
    return {"id": g.id, "fecha": g.fecha.isoformat(), "categoria": g.categoria, "categoria_nombre": CATEGORIAS.get(g.categoria, g.categoria),
            "monto": g.monto, "detalle": g.detalle}


def precio_referencia(db: Session, organizacion_id: int | None) -> float | None:
    """Precio de venta por kilo del último lote cerrado del cliente."""
    ultimo = (
        db.query(CierreLote).join(Lote, CierreLote.lote_id == Lote.id).join(Galpon, Lote.galpon_id == Galpon.id)
        .join(Granja, Galpon.granja_id == Granja.id).filter(Granja.organizacion_id == organizacion_id)
        .order_by(CierreLote.fecha_cierre.desc(), CierreLote.id.desc()).first()
    )
    return ultimo.precio_venta_kg if ultimo else None


def calcular(db: Session, lote: Lote) -> dict:
    gastos = db.query(GastoLote).filter(GastoLote.lote_id == lote.id).order_by(GastoLote.fecha.desc(), GastoLote.id.desc()).all()
    pollitos = round(lote.precio_pollito * (lote.cantidad_recibida or lote.poblacion_inicial), 2) if lote.precio_pollito is not None else None
    alimento = inventario.costo_alimento(db, lote)
    por_categoria = []
    for codigo, nombre in CATEGORIAS.items():
        monto = sum(g.monto for g in gastos if g.categoria == codigo)
        if monto:
            por_categoria.append({"codigo": codigo, "nombre": nombre, "monto": round(monto, 2)})
    total_gastos = sum(g.monto for g in gastos)
    total = (pollitos or 0) + (alimento["costo"] or 0) + total_gastos

    faltan = []
    if pollitos is None:
        faltan.append("el precio del pollito (en los datos del lote)")
    if alimento["kg"] and alimento["costo"] is None:
        faltan.append("el costo del alimento (en los ingresos a la bodega)")
    elif alimento["kg_sin_precio"]:
        faltan.append(f"el costo de {alimento['kg_sin_precio']:,.0f} kg de alimento sin precio en la bodega")

    ind = indicadores(db, lote)
    dia = ind["dia_vida"]
    kg_vivos = ind["aves_vivas"] * ind["peso_actual_g"] / 1000
    if dia < DIA_MINIMO:
        costo_kg, motivo = None, f"Se calcula desde el día {DIA_MINIMO}: antes los pollitos pesan muy poco y el número no sirve para decidir."
    elif kg_vivos <= 0:
        costo_kg, motivo = None, "Falta un pesaje para saber cuántos kilos vivos hay."
    else:
        costo_kg, motivo = round(total / kg_vivos, 2), None

    proyeccion = None
    registros = db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id).order_by(RegistroDiario.fecha).all()
    pred = prediccion.predecir(lote, registros, dia) if lote.estado == "ACTIVO" else None
    if pred and pred.get("disponible") and alimento["precio_kg"]:
        kg_saca = pred["aves_finales"] * pred["peso_g"] / 1000
        fcr = ind["fcr"] or FCR_SIN_DATO
        alimento_extra_kg = max(kg_saca - kg_vivos, 0) * fcr
        costo_saca = total + alimento_extra_kg * alimento["precio_kg"]
        proyeccion = {
            "edad_saca": pred["edad_saca"],
            "dias_restantes": pred["dias_restantes"],
            "kg_saca": round(kg_saca, 1),
            "alimento_extra_kg": round(alimento_extra_kg),
            "costo_total": round(costo_saca, 2),
            "costo_kg": round(costo_saca / kg_saca, 2) if kg_saca else None,
            "fcr_usado": round(fcr, 2),
        }

    sanidad = sum(g.monto for g in gastos if g.categoria == "SANIDAD")
    return {
        "categorias": [{"codigo": c, "nombre": n} for c, n in CATEGORIAS.items()],
        "gastos": [_gasto(g) for g in gastos],
        "pollitos": pollitos,
        "alimento": alimento,
        "por_categoria": por_categoria,
        "total": round(total, 2),
        "dia_vida": dia,
        "aves_vivas": ind["aves_vivas"],
        "peso_actual_g": ind["peso_actual_g"],
        "kg_vivos": round(kg_vivos, 1),
        "costo_kg_vivo": costo_kg,
        "motivo": motivo,
        "faltan": faltan,
        "proyeccion": proyeccion,
        "precio_referencia": precio_referencia(db, lote.galpon.granja.organizacion_id),
        # Lo que se propone en el formulario de cierre.
        "para_cierre": {
            "pollitos": pollitos,
            "alimento": alimento["costo"],
            "sanidad": round(sanidad, 2),
            "otros": round(total_gastos - sanidad, 2),
        },
    }


@router.get("/api/lotes/{lote_id}/costos")
def ver(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(gestor)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    return calcular(db, lote)


@router.post("/api/lotes/{lote_id}/gastos", status_code=201)
def registrar(lote_id: int, body: GastoIn, db: Session = Depends(get_db), usuario: Usuario = Depends(gestor)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado: sus costos quedaron en el cierre")
    if body.categoria not in CATEGORIAS:
        raise HTTPException(status_code=400, detail="La categoría del gasto no es válida")
    # Un gasto puede ser de la preparación del galpón (cama, gas del precalentado), unos días antes del ingreso.
    if body.fecha > date.today() or body.fecha < lote.fecha_ingreso - timedelta(days=15):
        raise HTTPException(status_code=400, detail="La fecha del gasto queda fuera de la campaña")
    db.add(GastoLote(lote_id=lote.id, fecha=body.fecha, categoria=body.categoria, monto=round(body.monto, 2),
                     detalle=body.detalle.strip(), usuario_id=usuario.id, creada_en=datetime.now()))
    db.commit()
    return calcular(db, lote)


@router.delete("/api/gastos/{gasto_id}")
def borrar(gasto_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(gestor)):
    gasto = db.get(GastoLote, gasto_id)
    if gasto is None:
        raise HTTPException(status_code=404, detail="Gasto no encontrado")
    lote = evidencias._lote_del_usuario(db, gasto.lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado: sus costos quedaron en el cierre")
    db.query(Comprobante).filter(Comprobante.origen == "GASTO", Comprobante.origen_id == gasto.id).delete(synchronize_session=False)
    db.delete(gasto)
    db.commit()
    return calcular(db, lote)
