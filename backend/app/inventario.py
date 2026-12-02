"""Inventario de alimento del lote: entregas que llegan a la granja menos el consumo del registro diario.

- El inventario empieza con la primera entrega: el consumo anterior a esa fecha no se descuenta, porque no se sabe con
  qué alimento se cubrió.
- Las existencias se llevan en total y por tipo de alimento (fase). El consumo de un día cuenta para la fase que se
  anotó en el registro.
- «Alcanza para» divide las existencias entre el consumo promedio de los últimos 3 registros. Si alcanza para menos de
  DIAS_AVISO días, se genera una alerta ALIMENTO para que el productor haga el pedido a tiempo.
"""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import catalogo, evidencias
from .db import get_db
from .logic import _crear, _existe_alerta
from .models import Alerta, EntregaAlimento, Lote, RegistroDiario, Usuario
from .security import require

router = APIRouter()
cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")
recibe = require("PRODUCTOR", "OPERARIO")
gestor = require("PRODUCTOR")

DIAS_AVISO = 3
DIAS_PROMEDIO = 3


class EntregaIn(BaseModel):
    fecha: date
    fase: str = Field(min_length=2, max_length=30)
    kg: float = Field(gt=0, le=200_000)
    costo_total: float | None = Field(default=None, ge=0, le=10_000_000)
    proveedor: str = Field(default="", max_length=120)
    guia: str = Field(default="", max_length=40)


def _entrega(e: EntregaAlimento, nombres: dict) -> dict:
    return {
        "id": e.id, "fecha": e.fecha.isoformat(), "fase": e.fase, "kg": e.kg, "costo_total": e.costo_total,
        "proveedor": e.proveedor, "guia": e.guia, "usuario": nombres.get(e.usuario_id, ""),
    }


def resumen(db: Session, lote: Lote) -> dict | None:
    """Existencias del lote; None si todavía no se registró ninguna entrega."""
    entregas = db.query(EntregaAlimento).filter(EntregaAlimento.lote_id == lote.id).all()
    if not entregas:
        return None
    inicio = min(e.fecha for e in entregas)
    registros = (
        db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id, RegistroDiario.fecha >= inicio)
        .order_by(RegistroDiario.fecha).all()
    )
    por_fase: dict[str, dict] = {}
    for e in entregas:
        f = por_fase.setdefault(e.fase, {"fase": e.fase, "recibido_kg": 0.0, "consumido_kg": 0.0})
        f["recibido_kg"] += e.kg
    sin_tipo = 0.0
    for r in registros:
        if r.fase_alimento:
            por_fase.setdefault(r.fase_alimento, {"fase": r.fase_alimento, "recibido_kg": 0.0, "consumido_kg": 0.0})["consumido_kg"] += r.alimento_kg
        else:
            sin_tipo += r.alimento_kg
    recibido = sum(e.kg for e in entregas)
    consumido = sum(r.alimento_kg for r in registros)
    existencias = recibido - consumido
    recientes = registros[-DIAS_PROMEDIO:]
    diario = sum(r.alimento_kg for r in recientes) / len(recientes) if recientes else None
    dias = existencias / diario if diario and existencias > 0 else (0 if existencias <= 0 else None)
    orden = {n: i for i, n in enumerate(catalogo.NOMBRES_FASE)}
    fases = sorted(por_fase.values(), key=lambda f: orden.get(f["fase"], 99))
    for f in fases:
        f["existencias_kg"] = round(f["recibido_kg"] - f["consumido_kg"], 1)
        f["recibido_kg"] = round(f["recibido_kg"], 1)
        f["consumido_kg"] = round(f["consumido_kg"], 1)
    costos = [e.costo_total for e in entregas if e.costo_total is not None]
    return {
        "desde": inicio.isoformat(),
        "recibido_kg": round(recibido, 1),
        "consumido_kg": round(consumido, 1),
        "existencias_kg": round(existencias, 1),
        "consumo_diario_kg": round(diario, 1) if diario else None,
        "alcanza_dias": round(dias, 1) if dias is not None else None,
        "dias_aviso": DIAS_AVISO,
        "por_fase": fases,
        "sin_tipo_kg": round(sin_tipo, 1),
        "costo_total": round(sum(costos), 2) if costos else None,
        "entregas_sin_costo": sum(1 for e in entregas if e.costo_total is None),
    }


def evaluar(db: Session, lote: Lote, hoy: date) -> list:
    """Alerta si el alimento alcanza para menos de DIAS_AVISO días."""
    r = resumen(db, lote)
    if not r or r["alcanza_dias"] is None or r["alcanza_dias"] >= DIAS_AVISO or lote.estado != "ACTIVO":
        return []
    if r["existencias_kg"] <= 0:
        mensaje = (f"Alimento agotado según el inventario: el consumo anotado supera las entregas en {abs(r['existencias_kg']):,.0f} kg. "
                   "Registra la entrega que falta o haz el pedido.")
    else:
        mensaje = (f"Alimento para {r['alcanza_dias']:.1f} días: quedan {r['existencias_kg']:,.0f} kg y el lote come "
                   f"{r['consumo_diario_kg']:,.0f} kg al día. Haz el pedido.")
    # Una sola alerta de alimento abierta por lote: si ya hay una, se actualizan sus números en vez de repetirla cada día.
    abierta = db.query(Alerta).filter(Alerta.lote_id == lote.id, Alerta.tipo == "ALIMENTO", Alerta.estado != "ATENDIDA").first()
    if abierta:
        abierta.mensaje = mensaje
        return []
    if _existe_alerta(db, lote.id, "ALIMENTO", hoy, "Alimento"):
        return []
    alerta = _crear(db, lote.id, "ALIMENTO", mensaje, False)
    alerta.fecha_ref = hoy
    return [alerta]


DIAS_SOBRANTE = 60  # el alimento del lote anterior del galpón se puede pasar si cerró hace menos de esto


def sobrante_anterior(db: Session, lote: Lote) -> dict | None:
    """Alimento que sobró en el lote anterior del mismo galpón y todavía no se pasó a este lote."""
    if lote.estado != "ACTIVO":
        return None
    previo = (
        db.query(Lote).filter(Lote.galpon_id == lote.galpon_id, Lote.id != lote.id, Lote.estado != "ACTIVO", Lote.fecha_cierre.isnot(None))
        .order_by(Lote.fecha_cierre.desc()).first()
    )
    if previo is None or (lote.fecha_ingreso - previo.fecha_cierre).days > DIAS_SOBRANTE:
        return None
    if db.query(EntregaAlimento).filter(EntregaAlimento.lote_id == lote.id, EntregaAlimento.guia == f"SOBRANTE-{previo.id}").first():
        return None
    r = resumen(db, previo)
    fases = [{"fase": f["fase"], "kg": f["existencias_kg"]} for f in (r["por_fase"] if r else []) if f["existencias_kg"] > 0 and f["fase"] in catalogo.NOMBRES_FASE]
    if not fases:
        return None
    return {"lote_id": previo.id, "lote": f"{previo.linea} · cerrado el {previo.fecha_cierre:%d/%m/%Y}",
            "kg": round(sum(f["kg"] for f in fases), 1), "por_fase": fases}


@router.get("/api/lotes/{lote_id}/inventario")
def ver(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    entregas = db.query(EntregaAlimento).filter(EntregaAlimento.lote_id == lote.id).order_by(EntregaAlimento.fecha.desc(), EntregaAlimento.id.desc()).all()
    nombres = {u.id: u.nombre for u in db.query(Usuario).filter(Usuario.id.in_({e.usuario_id for e in entregas} or {0}))}
    return {"activo": lote.estado == "ACTIVO", "fases": catalogo.NOMBRES_FASE, "resumen": resumen(db, lote),
            "entregas": [_entrega(e, nombres) for e in entregas], "sobrante": sobrante_anterior(db, lote)}


@router.post("/api/lotes/{lote_id}/inventario/sobrante")
def pasar_sobrante(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(recibe)):
    """Pasa al lote el alimento que sobró en el lote anterior del galpón, como entregas sin costo (ya se pagó antes)."""
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    s = sobrante_anterior(db, lote)
    if s is None:
        raise HTTPException(status_code=400, detail="No hay alimento del lote anterior para pasar a este lote")
    for f in s["por_fase"]:
        db.add(EntregaAlimento(
            lote_id=lote.id, fecha=lote.fecha_ingreso, fase=f["fase"], kg=f["kg"], costo_total=0,
            proveedor=f"Sobrante del lote anterior ({s['lote']})", guia=f"SOBRANTE-{s['lote_id']}", usuario_id=usuario.id, creada_en=datetime.now(),
        ))
    db.commit()
    return ver(lote_id, db, usuario)


@router.post("/api/lotes/{lote_id}/inventario/entregas")
def registrar(lote_id: int, body: EntregaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(recibe)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if body.fecha < lote.fecha_ingreso or body.fecha > date.today():
        raise HTTPException(status_code=400, detail="La fecha de la entrega queda fuera del lote")
    if body.fase not in catalogo.NOMBRES_FASE:
        raise HTTPException(status_code=400, detail="El tipo de alimento no es válido")
    db.add(EntregaAlimento(
        lote_id=lote.id, fecha=body.fecha, fase=body.fase, kg=round(body.kg, 1), costo_total=body.costo_total,
        proveedor=body.proveedor.strip(), guia=body.guia.strip(), usuario_id=usuario.id, creada_en=datetime.now(),
    ))
    db.flush()
    # Si con esta entrega el alimento ya alcanza, la alerta de alimento queda atendida sola.
    r = resumen(db, lote)
    if r and r["alcanza_dias"] is not None and r["alcanza_dias"] >= DIAS_AVISO:
        for alerta in db.query(Alerta).filter(Alerta.lote_id == lote.id, Alerta.tipo == "ALIMENTO", Alerta.estado != "ATENDIDA"):
            alerta.estado = "ATENDIDA"
            alerta.atendida_por = usuario.id
            alerta.observacion = f"Llegaron {body.kg:,.0f} kg de {body.fase}: el alimento alcanza para {r['alcanza_dias']:.0f} días."
    db.commit()
    return ver(lote_id, db, usuario)


@router.delete("/api/inventario/entregas/{entrega_id}")
def borrar(entrega_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(gestor)):
    entrega = db.get(EntregaAlimento, entrega_id)
    lote = evidencias._lote_del_usuario(db, entrega.lote_id, usuario) if entrega else None
    if entrega is None:
        raise HTTPException(status_code=404, detail="Entrega no encontrada")
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado: sus entregas quedan fijas")
    db.delete(entrega)
    db.commit()
    return ver(lote.id, db, usuario)
