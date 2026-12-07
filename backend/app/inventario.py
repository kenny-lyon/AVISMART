"""Bodega de alimento de la granja: ingresos (compras) y conteos, menos lo que consumen los galpones.

- Cada granja tiene una o más bodegas (hoy almacenes de sacos; el tipo SILO queda para después). Cada galpón saca de
  una bodega: la que se le asignó o, si no tiene, la primera bodega activa de su granja.
- Las salidas no se anotan aparte: son el alimento del registro diario. Cada registro guarda de qué bodega salió.
- El conteo físico compara lo que hay de verdad con lo que dice el sistema; la diferencia queda como ajuste (merma).
- «Alcanza para» divide las existencias entre lo que comen al día los lotes activos que sacan de esa bodega
  (promedio de sus últimos DIAS_PROMEDIO registros). Con menos de DIAS_AVISO días se genera una alerta ALIMENTO.
- El costo del alimento de un lote es lo que consumió por el costo promedio por kilo de cada tipo en su bodega.
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from . import catalogo, evidencias
from .db import get_db
from .logic import _crear, _existe_alerta
from .models import Alerta, Bodega, Galpon, Granja, Lote, MovimientoBodega, RegistroDiario, Usuario
from .security import organizacion_de, require

router = APIRouter()
cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")
recibe = require("PRODUCTOR", "OPERARIO")
gestor = require("PRODUCTOR")

DIAS_AVISO = 3
DIAS_PROMEDIO = 3
DIAS_ATRAS_MAX = 60  # un ingreso o conteo se puede anotar hasta con estos días de atraso
NOMBRE_INICIAL = "Almacén de sacos"


# ------------------------------------------------------------------ consultas
def bodegas_de_granja(db: Session, granja_id: int, solo_activas: bool = True) -> list[Bodega]:
    consulta = db.query(Bodega).filter(Bodega.granja_id == granja_id)
    if solo_activas:
        consulta = consulta.filter(Bodega.activa == 1)
    return consulta.order_by(Bodega.id).all()


def bodega_del_galpon(db: Session, galpon: Galpon) -> Bodega | None:
    if galpon.bodega_id:
        asignada = db.get(Bodega, galpon.bodega_id)
        if asignada and asignada.activa and asignada.granja_id == galpon.granja_id:
            return asignada
    activas = bodegas_de_granja(db, galpon.granja_id)
    return activas[0] if activas else None


def crear_inicial(db: Session, granja: Granja) -> Bodega:
    """Toda granja nueva empieza con un almacén de sacos de 50 kg."""
    bodega = Bodega(granja_id=granja.id, nombre=NOMBRE_INICIAL, tipo="SACOS", kg_por_saco=50, activa=1, creada_en=datetime.now())
    db.add(bodega)
    return bodega


def _lotes_que_sacan(db: Session, bodega: Bodega) -> list[Lote]:
    lotes = (
        db.query(Lote).join(Galpon, Lote.galpon_id == Galpon.id)
        .filter(Galpon.granja_id == bodega.granja_id, Lote.estado == "ACTIVO").all()
    )
    return [l for l in lotes if (b := bodega_del_galpon(db, l.galpon)) is not None and b.id == bodega.id]


def _consumo_diario(db: Session, lotes: list[Lote]) -> float | None:
    total, alguno = 0.0, False
    for lote in lotes:
        recientes = (
            db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id)
            .order_by(RegistroDiario.fecha.desc()).limit(DIAS_PROMEDIO).all()
        )
        if recientes:
            alguno = True
            total += sum(r.alimento_kg for r in recientes) / len(recientes)
    return total if alguno else None


def precios_por_fase(db: Session, bodega_id: int) -> tuple[dict[str, float], float | None]:
    """Costo promedio por kilo de cada tipo de alimento (ingresos con costo) y el promedio general."""
    por_fase: dict[str, list[float]] = {}
    for m in db.query(MovimientoBodega).filter(
        MovimientoBodega.bodega_id == bodega_id, MovimientoBodega.tipo == "INGRESO", MovimientoBodega.costo_total.isnot(None),
        MovimientoBodega.kg > 0,
    ):
        acumulado = por_fase.setdefault(m.fase, [0.0, 0.0])
        acumulado[0] += m.costo_total
        acumulado[1] += m.kg
    precios = {fase: soles / kg for fase, (soles, kg) in por_fase.items() if kg}
    soles = sum(v[0] for v in por_fase.values())
    kilos = sum(v[1] for v in por_fase.values())
    return precios, (soles / kilos if kilos else None)


def existencias(db: Session, bodega: Bodega) -> dict:
    movimientos = db.query(MovimientoBodega).filter(MovimientoBodega.bodega_id == bodega.id).all()
    # La bodega empieza a contar con su primer ingreso o conteo: el consumo de antes no se sabe de dónde salió.
    inicio = min((m.fecha for m in movimientos), default=None)
    consumos = (
        db.query(RegistroDiario).filter(RegistroDiario.bodega_id == bodega.id, RegistroDiario.fecha >= inicio).all()
        if inicio else []
    )
    por_fase: dict[str, dict] = {}

    def fila(fase: str) -> dict:
        return por_fase.setdefault(fase, {"fase": fase, "ingresado_kg": 0.0, "consumido_kg": 0.0, "ajuste_kg": 0.0})

    for m in movimientos:
        fila(m.fase)["ingresado_kg" if m.tipo == "INGRESO" else "ajuste_kg"] += m.kg
    sin_tipo = 0.0
    for r in consumos:
        if r.fase_alimento:
            fila(r.fase_alimento)["consumido_kg"] += r.alimento_kg
        else:
            sin_tipo += r.alimento_kg
    orden = {n: i for i, n in enumerate(catalogo.NOMBRES_FASE)}
    fases = sorted(por_fase.values(), key=lambda f: orden.get(f["fase"], 99))
    for f in fases:
        f["existencias_kg"] = round(f["ingresado_kg"] + f["ajuste_kg"] - f["consumido_kg"], 1)
        f["sacos"] = round(f["existencias_kg"] / bodega.kg_por_saco, 1) if bodega.kg_por_saco else None
        for clave in ("ingresado_kg", "consumido_kg", "ajuste_kg"):
            f[clave] = round(f[clave], 1)
    total = sum(f["existencias_kg"] for f in fases) - sin_tipo
    diario = _consumo_diario(db, _lotes_que_sacan(db, bodega))
    dias = None if inicio is None else (total / diario if diario and total > 0 else (0 if total <= 0 else None))
    precios, promedio = precios_por_fase(db, bodega.id)
    valor = sum(max(f["existencias_kg"], 0) * precios.get(f["fase"], promedio or 0) for f in fases) if promedio else None
    return {
        "existencias_kg": round(total, 1),
        "sacos": round(total / bodega.kg_por_saco, 1) if bodega.kg_por_saco else None,
        "consumo_diario_kg": round(diario, 1) if diario else None,
        "alcanza_dias": round(dias, 1) if dias is not None else None,
        "dias_aviso": DIAS_AVISO,
        "por_fase": fases,
        "sin_tipo_kg": round(sin_tipo, 1),
        "merma_kg": round(sum(-m.kg for m in movimientos if m.tipo == "AJUSTE" and m.kg < 0), 1),
        "valor": round(valor, 2) if valor is not None else None,
        "desde": inicio.isoformat() if inicio else None,
        "con_movimientos": inicio is not None,
    }


def resumen(db: Session, lote: Lote) -> dict | None:
    """Bodega de la que saca el galpón del lote, para el panel y el registro del día."""
    bodega = bodega_del_galpon(db, lote.galpon)
    if bodega is None:
        return None
    e = existencias(db, bodega)
    return {
        "bodega": {"id": bodega.id, "nombre": bodega.nombre, "kg_por_saco": bodega.kg_por_saco},
        **{k: e[k] for k in ("existencias_kg", "sacos", "consumo_diario_kg", "alcanza_dias", "dias_aviso", "por_fase", "desde", "con_movimientos")},
    }


def costo_alimento(db: Session, lote: Lote) -> dict:
    """Lo que costó el alimento que comió el lote, con el costo promedio por kilo de la bodega de cada día."""
    bodega_actual = bodega_del_galpon(db, lote.galpon)
    cache: dict[int, tuple[dict, float | None]] = {}
    costo, kilos, sin_precio = 0.0, 0.0, 0.0
    for r in db.query(RegistroDiario).filter(RegistroDiario.lote_id == lote.id):
        bodega_id = r.bodega_id or (bodega_actual.id if bodega_actual else None)
        kilos += r.alimento_kg
        if bodega_id is None:
            sin_precio += r.alimento_kg
            continue
        if bodega_id not in cache:
            cache[bodega_id] = precios_por_fase(db, bodega_id)
        precios, promedio = cache[bodega_id]
        precio = precios.get(r.fase_alimento or "", promedio)
        if precio is None:
            sin_precio += r.alimento_kg
        else:
            costo += r.alimento_kg * precio
    con_precio = kilos - sin_precio
    return {
        "costo": round(costo, 2) if con_precio > 0 else None,
        "kg": round(kilos, 1),
        "kg_sin_precio": round(sin_precio, 1),
        "precio_kg": round(costo / con_precio, 3) if con_precio > 0 else None,
    }


# ------------------------------------------------------------------ alerta
def evaluar(db: Session, lote: Lote, hoy: date) -> list:
    """Alerta si la bodega del lote alcanza para menos de DIAS_AVISO días. Una sola alerta abierta por bodega."""
    bodega = bodega_del_galpon(db, lote.galpon)
    if bodega is None or lote.estado != "ACTIVO":
        return []
    e = existencias(db, bodega)
    if e["alcanza_dias"] is None or e["alcanza_dias"] >= DIAS_AVISO:
        return []
    if e["existencias_kg"] <= 0:
        mensaje = (f"Alimento agotado en {bodega.nombre} según el sistema: el consumo anotado supera lo ingresado en "
                   f"{abs(e['existencias_kg']):,.0f} kg. Registra el ingreso que falta o haz el pedido.")
    else:
        mensaje = (f"{bodega.nombre}: alimento para {e['alcanza_dias']:.1f} días. Quedan {e['existencias_kg']:,.0f} kg "
                   f"(unos {e['sacos']:,.0f} sacos) y los galpones comen {e['consumo_diario_kg']:,.0f} kg al día. Haz el pedido.")
    lotes = [l.id for l in _lotes_que_sacan(db, bodega)] or [lote.id]
    abierta = db.query(Alerta).filter(Alerta.lote_id.in_(lotes), Alerta.tipo == "ALIMENTO", Alerta.estado != "ATENDIDA").first()
    if abierta:
        abierta.mensaje = mensaje
        return []
    if _existe_alerta(db, lote.id, "ALIMENTO", hoy):
        return []
    alerta = _crear(db, lote.id, "ALIMENTO", mensaje, False)
    alerta.fecha_ref = hoy
    return [alerta]


def _cerrar_alertas(db: Session, bodega: Bodega, usuario: Usuario, motivo: str) -> None:
    e = existencias(db, bodega)
    if e["alcanza_dias"] is None or e["alcanza_dias"] < DIAS_AVISO:
        return
    lotes = [l.id for l in _lotes_que_sacan(db, bodega)]
    for alerta in db.query(Alerta).filter(Alerta.lote_id.in_(lotes or [0]), Alerta.tipo == "ALIMENTO", Alerta.estado != "ATENDIDA"):
        alerta.estado = "ATENDIDA"
        alerta.atendida_por = usuario.id
        alerta.observacion = f"{motivo}: el alimento alcanza para {e['alcanza_dias']:.0f} días."


# ------------------------------------------------------------------ API
class BodegaIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    kg_por_saco: float = Field(default=50, gt=0, le=100)
    capacidad_kg: float | None = Field(default=None, gt=0, le=1_000_000)
    galpones: list[int] = Field(default_factory=list, max_length=50)
    activa: bool = True


class IngresoIn(BaseModel):
    fecha: date
    fase: str = Field(min_length=2, max_length=30)
    sacos: float | None = Field(default=None, gt=0, le=5_000)
    kg: float | None = Field(default=None, gt=0, le=200_000)
    costo_total: float | None = Field(default=None, ge=0, le=10_000_000)
    proveedor: str = Field(default="", max_length=120)
    guia: str = Field(default="", max_length=40)

    @model_validator(mode="after")
    def _cantidad(self):
        if self.sacos is None and self.kg is None:
            raise ValueError("Indica cuántos sacos o kilos llegaron")
        return self


class ConteoFaseIn(BaseModel):
    fase: str = Field(min_length=2, max_length=30)
    sacos: float | None = Field(default=None, ge=0, le=5_000)
    kg: float | None = Field(default=None, ge=0, le=200_000)


class ConteoIn(BaseModel):
    fecha: date
    fases: list[ConteoFaseIn] = Field(min_length=1, max_length=10)
    detalle: str = Field(default="", max_length=300)


def _bodega_del_usuario(db: Session, bodega_id: int, usuario: Usuario) -> Bodega:
    bodega = (
        db.query(Bodega).join(Granja, Bodega.granja_id == Granja.id)
        .filter(Bodega.id == bodega_id, Granja.organizacion_id == organizacion_de(usuario)).first()
    )
    if bodega is None:
        raise HTTPException(status_code=404, detail="Bodega no encontrada")
    return bodega


def _granja_del_usuario(db: Session, granja_id: int, usuario: Usuario) -> Granja:
    granja = db.query(Granja).filter(Granja.id == granja_id, Granja.organizacion_id == organizacion_de(usuario)).first()
    if granja is None:
        raise HTTPException(status_code=404, detail="Granja no encontrada")
    return granja


def _fecha_valida(fecha: date) -> None:
    if fecha > date.today() or fecha < date.today() - timedelta(days=DIAS_ATRAS_MAX):
        raise HTTPException(status_code=400, detail=f"La fecha debe ser de hoy o de los últimos {DIAS_ATRAS_MAX} días")


def _movimiento(m: MovimientoBodega, nombres: dict, con_costos: bool) -> dict:
    return {
        "id": m.id, "tipo": m.tipo, "fecha": m.fecha.isoformat(), "fase": m.fase, "kg": m.kg, "sacos": m.sacos,
        "costo_total": m.costo_total if con_costos else None, "proveedor": m.proveedor, "guia": m.guia,
        "detalle": m.detalle, "usuario": nombres.get(m.usuario_id, ""),
    }


def _bodega(db: Session, bodega: Bodega, usuario: Usuario) -> dict:
    con_costos = usuario.rol == "PRODUCTOR"
    e = existencias(db, bodega)
    if not con_costos:
        e["valor"] = None
    movimientos = (
        db.query(MovimientoBodega).filter(MovimientoBodega.bodega_id == bodega.id)
        .order_by(MovimientoBodega.fecha.desc(), MovimientoBodega.id.desc()).limit(100).all()
    )
    nombres = {u.id: u.nombre for u in db.query(Usuario).filter(Usuario.id.in_({m.usuario_id for m in movimientos} or {0}))}
    galpones = db.query(Galpon).filter(Galpon.granja_id == bodega.granja_id).order_by(Galpon.id).all()
    return {
        "id": bodega.id, "nombre": bodega.nombre, "tipo": bodega.tipo, "kg_por_saco": bodega.kg_por_saco,
        "capacidad_kg": bodega.capacidad_kg, "activa": bool(bodega.activa),
        "galpones": [{"id": g.id, "nombre": g.nombre} for g in galpones if (b := bodega_del_galpon(db, g)) and b.id == bodega.id],
        **e,
        "movimientos": [_movimiento(m, nombres, con_costos) for m in movimientos],
    }


@router.get("/api/bodegas")
def listar(db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    """Bodegas de todas las granjas del cliente."""
    granjas = db.query(Granja).filter(Granja.organizacion_id == organizacion_de(usuario)).order_by(Granja.id).all()
    return {
        "fases": catalogo.NOMBRES_FASE,
        "granjas": [
            {
                "id": g.id, "nombre": g.nombre,
                "galpones": [{"id": gp.id, "nombre": gp.nombre} for gp in sorted(g.galpones, key=lambda x: x.id)],
                "bodegas": [_bodega(db, b, usuario) for b in bodegas_de_granja(db, g.id, solo_activas=usuario.rol != "PRODUCTOR")],
            }
            for g in granjas
        ],
    }


def _asignar_galpones(db: Session, bodega: Bodega, ids: list[int]) -> None:
    for galpon in db.query(Galpon).filter(Galpon.granja_id == bodega.granja_id):
        if galpon.id in ids:
            galpon.bodega_id = bodega.id
        elif galpon.bodega_id == bodega.id:
            galpon.bodega_id = None


@router.post("/api/granjas/{granja_id}/bodegas", status_code=201)
def crear(granja_id: int, body: BodegaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(gestor)):
    granja = _granja_del_usuario(db, granja_id, usuario)
    nombre = body.nombre.strip()
    if any(b.nombre.lower() == nombre.lower() for b in bodegas_de_granja(db, granja.id, solo_activas=False)):
        raise HTTPException(status_code=400, detail="Ya hay una bodega con ese nombre en la granja")
    bodega = Bodega(granja_id=granja.id, nombre=nombre, tipo="SACOS", kg_por_saco=body.kg_por_saco,
                    capacidad_kg=body.capacidad_kg, activa=1, creada_en=datetime.now())
    db.add(bodega)
    db.flush()
    _asignar_galpones(db, bodega, body.galpones)
    db.commit()
    return _bodega(db, bodega, usuario)


@router.put("/api/bodegas/{bodega_id}")
def editar(bodega_id: int, body: BodegaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(gestor)):
    bodega = _bodega_del_usuario(db, bodega_id, usuario)
    nombre = body.nombre.strip()
    if any(b.id != bodega.id and b.nombre.lower() == nombre.lower() for b in bodegas_de_granja(db, bodega.granja_id, solo_activas=False)):
        raise HTTPException(status_code=400, detail="Ya hay una bodega con ese nombre en la granja")
    if not body.activa and bodega.activa:
        otras = [b for b in bodegas_de_granja(db, bodega.granja_id) if b.id != bodega.id]
        if not otras:
            raise HTTPException(status_code=400, detail="La granja necesita al menos una bodega activa")
        if existencias(db, bodega)["existencias_kg"] > 0:
            raise HTTPException(status_code=400, detail="Todavía hay alimento en esta bodega: haz un conteo en cero o úsalo antes de desactivarla")
    bodega.nombre = nombre
    bodega.kg_por_saco = body.kg_por_saco
    bodega.capacidad_kg = body.capacidad_kg
    bodega.activa = 1 if body.activa else 0
    _asignar_galpones(db, bodega, body.galpones if body.activa else [])
    db.commit()
    return _bodega(db, bodega, usuario)


@router.post("/api/bodegas/{bodega_id}/ingresos", status_code=201)
def ingresar(bodega_id: int, body: IngresoIn, db: Session = Depends(get_db), usuario: Usuario = Depends(recibe)):
    bodega = _bodega_del_usuario(db, bodega_id, usuario)
    if not bodega.activa:
        raise HTTPException(status_code=400, detail="La bodega está desactivada")
    _fecha_valida(body.fecha)
    if body.fase not in catalogo.NOMBRES_FASE:
        raise HTTPException(status_code=400, detail="El tipo de alimento no es válido")
    kg = round(body.sacos * bodega.kg_por_saco, 1) if body.sacos is not None else round(body.kg, 1)
    db.add(MovimientoBodega(
        bodega_id=bodega.id, tipo="INGRESO", fecha=body.fecha, fase=body.fase, kg=kg, sacos=body.sacos,
        costo_total=body.costo_total,
        proveedor=body.proveedor.strip(), guia=body.guia.strip(), detalle="", usuario_id=usuario.id, creada_en=datetime.now(),
    ))
    db.flush()
    _cerrar_alertas(db, bodega, usuario, f"Ingresaron {kg:,.0f} kg de {body.fase} a {bodega.nombre}")
    db.commit()
    return _bodega(db, bodega, usuario)


@router.post("/api/bodegas/{bodega_id}/conteo", status_code=201)
def contar(bodega_id: int, body: ConteoIn, db: Session = Depends(get_db), usuario: Usuario = Depends(recibe)):
    """Conteo físico: por cada tipo contado, la diferencia con el sistema queda como ajuste."""
    bodega = _bodega_del_usuario(db, bodega_id, usuario)
    _fecha_valida(body.fecha)
    actuales = {f["fase"]: f["existencias_kg"] for f in existencias(db, bodega)["por_fase"]}
    ajustes = 0
    for f in body.fases:
        if f.fase not in catalogo.NOMBRES_FASE:
            raise HTTPException(status_code=400, detail="El tipo de alimento no es válido")
        if f.sacos is None and f.kg is None:
            continue
        contado = f.sacos * bodega.kg_por_saco if f.sacos is not None else f.kg
        diferencia = round(contado - actuales.get(f.fase, 0.0), 1)
        if abs(diferencia) < 0.1:
            continue
        db.add(MovimientoBodega(
            bodega_id=bodega.id, tipo="AJUSTE", fecha=body.fecha, fase=f.fase, kg=diferencia, sacos=f.sacos,
            costo_total=None, proveedor="", guia="",
            detalle=(body.detalle.strip() or "Conteo físico") + f" · se contaron {contado:,.0f} kg", usuario_id=usuario.id, creada_en=datetime.now(),
        ))
        ajustes += 1
    db.flush()
    if ajustes:
        _cerrar_alertas(db, bodega, usuario, f"Conteo de {bodega.nombre}")
    db.commit()
    return {**_bodega(db, bodega, usuario), "ajustes": ajustes}


@router.delete("/api/bodegas/movimientos/{movimiento_id}")
def borrar(movimiento_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(gestor)):
    movimiento = db.get(MovimientoBodega, movimiento_id)
    if movimiento is None:
        raise HTTPException(status_code=404, detail="Movimiento no encontrado")
    bodega = _bodega_del_usuario(db, movimiento.bodega_id, usuario)
    from .models import Comprobante

    db.query(Comprobante).filter(Comprobante.origen == "ALIMENTO", Comprobante.origen_id == movimiento.id).delete(synchronize_session=False)
    db.delete(movimiento)
    db.commit()
    return _bodega(db, bodega, usuario)


@router.get("/api/lotes/{lote_id}/inventario")
def ver(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    """Resumen de la bodega de la que saca el galpón del lote."""
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    return {"resumen": resumen(db, lote)}
