"""Bioseguridad de la granja y vacío sanitario de cada galpón.

- Inspección: lista de control con puntos agrupados (acceso, personal, galpón, agua y alimento, plagas y mortalidad).
  Puntaje = puntos cumplidos / puntos que aplican × 100. Los que no se cumplen quedan como «a corregir».
  Se recomienda una inspección al mes: si pasan más de DIAS_INSPECCION días, figura en la bandeja del veterinario.
- Vacío sanitario: entre un lote y el siguiente, el galpón se limpia y desinfecta. Se registran los pasos con su fecha.
  Un galpón queda «listo» con los pasos obligatorios hechos y al menos DIAS_VACIO días desde la salida del lote anterior.
  Abrir un lote en un galpón que no está listo no se impide (la decisión es del productor), pero se avisa.
"""
import json
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .db import get_db
from .models import Galpon, Granja, InspeccionBioseguridad, LimpiezaGalpon, Lote, Usuario
from .security import organizacion_de, require

router = APIRouter()
cliente = require("ADMIN", "PRODUCTOR", "OPERARIO", "VETERINARIO")
registra = require("ADMIN", "PRODUCTOR", "VETERINARIO")
limpia = require("ADMIN", "PRODUCTOR", "OPERARIO")

DIAS_INSPECCION = 30
DIAS_VACIO = 14

PUNTOS = {
    "Acceso y visitas": [
        "Cerco perimetral completo y en buen estado",
        "Puerta de ingreso cerrada, con control de quién entra",
        "Registro de visitas al día",
        "Arco o rodiluvio de desinfección de vehículos operativo",
    ],
    "Personal": [
        "Cambio de ropa y botas al ingresar a la granja",
        "Pediluvio en la entrada de cada galpón con desinfectante vigente",
        "Lavado o desinfección de manos antes de entrar al galpón",
    ],
    "Galpón": [
        "Mallas antipájaros completas",
        "Cortinas y techo sin roturas",
        "Cama seca, sin zonas apelmazadas",
    ],
    "Agua y alimento": [
        "Agua clorada (3 a 5 ppm al final de la línea)",
        "Tanques de agua tapados y limpios",
        "Alimento almacenado sobre parihuelas y protegido de plagas",
    ],
    "Plagas": [
        "Control de roedores con cebaderos revisados",
        "Sin otras aves ni animales domésticos dentro de la granja",
    ],
    "Mortalidad": [
        "Bajas retiradas del galpón todos los días",
        "Disposición de la mortalidad en compostera o fosa sanitaria",
    ],
}
TODOS = [p for lista in PUNTOS.values() for p in lista]

PASOS = {
    "retiro_cama": "Retiro de cama y guano",
    "lavado": "Lavado con agua a presión y detergente",
    "desinfeccion": "Desinfección de pisos, paredes y equipos",
    "roedores": "Control de roedores e insectos",
    "encalado": "Encalado del piso",
    "cama_nueva": "Cama nueva",
    "desinfeccion_final": "Desinfección final o fumigación",
}
OBLIGATORIOS = ("retiro_cama", "lavado", "desinfeccion", "cama_nueva")


class InspeccionIn(BaseModel):
    granja_id: int
    fecha: date
    respuestas: dict[str, str]
    observaciones: str = Field(default="", max_length=2000)


class LimpiezaIn(BaseModel):
    galpon_id: int
    pasos: dict[str, date]
    desinfectante: str = Field(default="", max_length=120)
    observaciones: str = Field(default="", max_length=1000)


def _granjas(db: Session, usuario: Usuario) -> list[Granja]:
    return db.query(Granja).filter(Granja.organizacion_id == organizacion_de(usuario)).order_by(Granja.nombre).all()


def puntaje(respuestas: dict[str, str]) -> float | None:
    aplican = [r for r in respuestas.values() if r in ("SI", "NO")]
    return round(sum(1 for r in aplican if r == "SI") / len(aplican) * 100, 1) if aplican else None


def _inspeccion(i: InspeccionBioseguridad, nombres: dict) -> dict:
    respuestas = json.loads(i.respuestas)
    return {
        "id": i.id, "granja_id": i.granja_id, "fecha": i.fecha.isoformat(), "puntaje": i.puntaje, "observaciones": i.observaciones,
        "usuario": nombres.get(i.usuario_id, ""), "respuestas": respuestas,
        "a_corregir": [p for p in TODOS if respuestas.get(p) == "NO"],
    }


def estado_galpon(db: Session, galpon: Galpon, hoy: date | None = None) -> dict:
    """Situación sanitaria del galpón: ocupado, nuevo, o en vacío con su limpieza."""
    hoy = hoy or date.today()
    if db.query(Lote).filter(Lote.galpon_id == galpon.id, Lote.estado == "ACTIVO").first():
        return {"estado": "OCUPADO", "texto": "Con lote activo."}
    ultimo = db.query(Lote).filter(Lote.galpon_id == galpon.id, Lote.estado == "CERRADO").order_by(Lote.fecha_cierre.desc()).first()
    if ultimo is None or ultimo.fecha_cierre is None:
        return {"estado": "NUEVO", "texto": "Sin lotes anteriores."}
    dias = (hoy - ultimo.fecha_cierre).days
    limpieza = (
        db.query(LimpiezaGalpon).filter(LimpiezaGalpon.galpon_id == galpon.id, LimpiezaGalpon.creada_en >= datetime.combine(ultimo.fecha_cierre, datetime.min.time()))
        .order_by(LimpiezaGalpon.creada_en.desc()).first()
    )
    base = {"dias_vacio": dias, "salida": ultimo.fecha_cierre.isoformat(), "limpieza_id": limpieza.id if limpieza else None}
    if limpieza is None:
        return {**base, "estado": "SIN_LIMPIEZA", "texto": f"{dias} días de vacío sin limpieza registrada."}
    pasos = json.loads(limpieza.pasos)
    faltan = [PASOS[p] for p in OBLIGATORIOS if p not in pasos]
    if faltan:
        return {**base, "estado": "INCOMPLETA", "texto": f"Limpieza incompleta: falta {', '.join(f.lower() for f in faltan)}.", "faltan": faltan}
    if dias < DIAS_VACIO:
        return {**base, "estado": "EN_VACIO", "texto": f"Limpio. Lleva {dias} de {DIAS_VACIO} días de vacío recomendados."}
    return {**base, "estado": "LISTO", "texto": f"Limpio y con {dias} días de vacío: listo para el próximo lote."}


def inspeccion_atrasada(db: Session, granja_id: int) -> bool:
    ultima = db.query(InspeccionBioseguridad.fecha).filter(InspeccionBioseguridad.granja_id == granja_id).order_by(InspeccionBioseguridad.fecha.desc()).first()
    return ultima is None or (date.today() - ultima[0]).days > DIAS_INSPECCION


@router.get("/api/bioseguridad")
def ver(db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    granjas = _granjas(db, usuario)
    ids = [g.id for g in granjas]
    inspecciones = db.query(InspeccionBioseguridad).filter(InspeccionBioseguridad.granja_id.in_(ids or [0])) \
        .order_by(InspeccionBioseguridad.fecha.desc(), InspeccionBioseguridad.id.desc()).all()
    limpiezas = db.query(LimpiezaGalpon).join(Galpon, LimpiezaGalpon.galpon_id == Galpon.id).filter(Galpon.granja_id.in_(ids or [0])) \
        .order_by(LimpiezaGalpon.creada_en.desc()).all()
    nombres = {u.id: u.nombre for u in db.query(Usuario).filter(Usuario.id.in_({i.usuario_id for i in inspecciones} | {l.usuario_id for l in limpiezas} or {0}))}
    return {
        "puntos": PUNTOS, "pasos": PASOS, "obligatorios": OBLIGATORIOS, "dias_vacio": DIAS_VACIO, "dias_inspeccion": DIAS_INSPECCION,
        "granjas": [
            {"id": g.id, "nombre": g.nombre, "inspeccion_atrasada": inspeccion_atrasada(db, g.id),
             "galpones": [{"id": gp.id, "nombre": gp.nombre, **estado_galpon(db, gp)} for gp in sorted(g.galpones, key=lambda x: x.nombre)]}
            for g in granjas
        ],
        "inspecciones": [_inspeccion(i, nombres) for i in inspecciones],
        "limpiezas": [
            {"id": l.id, "galpon_id": l.galpon_id, "pasos": json.loads(l.pasos), "desinfectante": l.desinfectante, "observaciones": l.observaciones,
             "usuario": nombres.get(l.usuario_id, ""), "creada_en": l.creada_en.isoformat(timespec="minutes")}
            for l in limpiezas
        ],
    }


@router.post("/api/bioseguridad/inspecciones")
def inspeccionar(body: InspeccionIn, db: Session = Depends(get_db), usuario: Usuario = Depends(registra)):
    if body.granja_id not in {g.id for g in _granjas(db, usuario)}:
        raise HTTPException(status_code=404, detail="Granja no encontrada")
    if not date.today() - timedelta(days=30) <= body.fecha <= date.today():
        raise HTTPException(status_code=400, detail="La fecha de la inspección debe ser de los últimos 30 días")
    if any(p not in TODOS or r not in ("SI", "NO", "NA") for p, r in body.respuestas.items()):
        raise HTTPException(status_code=400, detail="Respuesta no válida")
    faltan = [p for p in TODOS if p not in body.respuestas]
    if faltan:
        raise HTTPException(status_code=400, detail=f"Responde todos los puntos: falta «{faltan[0]}»")
    valor = puntaje(body.respuestas)
    if valor is None:
        raise HTTPException(status_code=400, detail="Al menos un punto debe aplicar")
    db.add(InspeccionBioseguridad(granja_id=body.granja_id, fecha=body.fecha, respuestas=json.dumps(body.respuestas), puntaje=valor,
                                  observaciones=body.observaciones.strip(), usuario_id=usuario.id, creada_en=datetime.now()))
    db.commit()
    return ver(db, usuario)


@router.post("/api/bioseguridad/limpiezas")
def registrar_limpieza(body: LimpiezaIn, db: Session = Depends(get_db), usuario: Usuario = Depends(limpia)):
    galpon = db.get(Galpon, body.galpon_id)
    if galpon is None or galpon.granja_id not in {g.id for g in _granjas(db, usuario)}:
        raise HTTPException(status_code=404, detail="Galpón no encontrado")
    estado = estado_galpon(db, galpon)
    if estado["estado"] == "OCUPADO":
        raise HTTPException(status_code=400, detail="El galpón tiene un lote activo: la limpieza se registra después del cierre")
    if any(p not in PASOS for p in body.pasos):
        raise HTTPException(status_code=400, detail="Paso no válido")
    if not body.pasos:
        raise HTTPException(status_code=400, detail="Marca al menos un paso con su fecha")
    salida = date.fromisoformat(estado["salida"]) if estado.get("salida") else None
    if any(f > date.today() or (salida and f < salida) for f in body.pasos.values()):
        raise HTTPException(status_code=400, detail="Las fechas deben ser desde la salida del lote anterior hasta hoy")
    pasos = {p: f.isoformat() for p, f in body.pasos.items()}
    # Si ya hay una limpieza de este vacío, se completa en lugar de crear otra.
    existente = db.get(LimpiezaGalpon, estado["limpieza_id"]) if estado.get("limpieza_id") else None
    if existente:
        existente.pasos = json.dumps({**json.loads(existente.pasos), **pasos})
        existente.desinfectante = body.desinfectante.strip() or existente.desinfectante
        existente.observaciones = body.observaciones.strip() or existente.observaciones
    else:
        db.add(LimpiezaGalpon(galpon_id=galpon.id, pasos=json.dumps(pasos), desinfectante=body.desinfectante.strip(),
                              observaciones=body.observaciones.strip(), usuario_id=usuario.id, creada_en=datetime.now()))
    db.commit()
    return ver(db, usuario)
