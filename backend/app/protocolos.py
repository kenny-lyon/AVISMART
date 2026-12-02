"""Protocolos del veterinario para su cliente.

- Protocolos de tratamiento: recetas modelo por diagnóstico (medicamento, dosis, vía, días y carencia). Al indicar un
  tratamiento se eligen con un clic. La carencia nunca puede ser menor que la del producto en el catálogo.
- Plan de vacunación: qué vacuna y a qué edad. Con «Aplicar plan» se programan en el lote todas las que falten.
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import catalogo, evidencias
from .db import get_db
from .models import Lote, PlanVacunaCliente, ProtocoloTratamiento, Usuario, Vacunacion
from .security import organizacion_de, require

router = APIRouter()
cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")
veterinario = require("VETERINARIO")

DIA_MAXIMO = 60


class ProtocoloIn(BaseModel):
    diagnostico: str = Field(min_length=3, max_length=120)
    medicamento: str
    dosis: str
    via: str
    dias: int = Field(ge=1, le=30)
    carencia: int = Field(ge=0, le=60)
    indicaciones: str = Field(default="", max_length=1000)


class ItemPlanIn(BaseModel):
    vacuna: str
    dia: int = Field(ge=0, le=DIA_MAXIMO)
    nota: str = Field(default="", max_length=200)


class PlanIn(BaseModel):
    vacunas: list[ItemPlanIn] = Field(max_length=30)


def _protocolo(p: ProtocoloTratamiento) -> dict:
    return {"id": p.id, "diagnostico": p.diagnostico, "medicamento": p.medicamento, "dosis": p.dosis, "via": p.via, "dias": p.dias,
            "carencia": p.carencia, "indicaciones": p.indicaciones, "antibiotico": catalogo.ANTIBIOTICOS.get(p.medicamento)}


def _validar(body: ProtocoloIn) -> None:
    producto = catalogo.medicamento(body.medicamento)
    if producto is None:
        raise HTTPException(status_code=400, detail="Elige un medicamento del catálogo")
    if body.dosis not in producto["dosis"]:
        raise HTTPException(status_code=400, detail="La dosis no corresponde a ese medicamento")
    if body.via not in producto["vias"]:
        raise HTTPException(status_code=400, detail="La vía no corresponde a ese medicamento")
    if body.carencia < producto["carencia"]:
        raise HTTPException(status_code=400, detail=f"La carencia de {body.medicamento} es de al menos {producto['carencia']} días según su etiqueta")


def _datos(db: Session, org: int) -> dict:
    protocolos = db.query(ProtocoloTratamiento).filter(ProtocoloTratamiento.organizacion_id == org).order_by(ProtocoloTratamiento.diagnostico).all()
    plan = db.query(PlanVacunaCliente).filter(PlanVacunaCliente.organizacion_id == org).order_by(PlanVacunaCliente.dia, PlanVacunaCliente.vacuna).all()
    return {
        "tratamientos": [_protocolo(p) for p in protocolos],
        "vacunas": [{"vacuna": v.vacuna, "dia": v.dia, "nota": v.nota} for v in plan],
    }


@router.get("/api/protocolos")
def ver(db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    return _datos(db, organizacion_de(usuario))


@router.post("/api/protocolos/tratamientos")
def crear(body: ProtocoloIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    _validar(body)
    org = organizacion_de(usuario)
    db.add(ProtocoloTratamiento(organizacion_id=org, diagnostico=body.diagnostico.strip(), medicamento=body.medicamento, dosis=body.dosis,
                                via=body.via, dias=body.dias, carencia=body.carencia, indicaciones=body.indicaciones.strip(),
                                creado_por=usuario.id, creado_en=datetime.now()))
    db.commit()
    return _datos(db, org)


def _cargar(db: Session, protocolo_id: int, usuario: Usuario) -> ProtocoloTratamiento:
    p = db.get(ProtocoloTratamiento, protocolo_id)
    if p is None or p.organizacion_id != organizacion_de(usuario):
        raise HTTPException(status_code=404, detail="Protocolo no encontrado")
    return p


@router.put("/api/protocolos/tratamientos/{protocolo_id}")
def editar(protocolo_id: int, body: ProtocoloIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    p = _cargar(db, protocolo_id, usuario)
    _validar(body)
    p.diagnostico, p.medicamento, p.dosis, p.via = body.diagnostico.strip(), body.medicamento, body.dosis, body.via
    p.dias, p.carencia, p.indicaciones = body.dias, body.carencia, body.indicaciones.strip()
    db.commit()
    return _datos(db, p.organizacion_id)


@router.delete("/api/protocolos/tratamientos/{protocolo_id}")
def borrar(protocolo_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    p = _cargar(db, protocolo_id, usuario)
    org = p.organizacion_id
    db.delete(p)
    db.commit()
    return _datos(db, org)


@router.put("/api/protocolos/vacunas")
def guardar_plan(body: PlanIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    vistos = set()
    for item in body.vacunas:
        if catalogo.vacuna(item.vacuna) is None:
            raise HTTPException(status_code=400, detail="Elige vacunas del catálogo")
        if item.vacuna in vistos:
            raise HTTPException(status_code=400, detail=f"«{item.vacuna}» está dos veces en el plan")
        vistos.add(item.vacuna)
    org = organizacion_de(usuario)
    db.query(PlanVacunaCliente).filter(PlanVacunaCliente.organizacion_id == org).delete()
    for item in body.vacunas:
        db.add(PlanVacunaCliente(organizacion_id=org, vacuna=item.vacuna, dia=item.dia, nota=item.nota.strip()))
    db.commit()
    return _datos(db, org)


@router.post("/api/lotes/{lote_id}/vacunas/aplicar-plan")
def aplicar_plan(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    """Programa en el lote las vacunas del plan que falten. No repite las que ya están ni programa fechas pasadas."""
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if not db.query(PlanVacunaCliente).filter(PlanVacunaCliente.organizacion_id == organizacion_de(usuario)).count():
        raise HTTPException(status_code=400, detail="Primero define el plan de vacunación en Protocolos")
    creadas, omitidas = programar_plan(db, lote, organizacion_de(usuario), usuario.id)
    db.commit()
    return {"creadas": creadas, "omitidas": omitidas}


def programar_plan(db: Session, lote: Lote, organizacion_id: int, aprobada_por: int | None) -> tuple[list, list]:
    """Programa (aprobadas) las vacunas del plan del cliente que falten en el lote. No hace commit.
    Se usa al abrir el lote (el plan ya lo definió el veterinario) y desde «Aplicar plan de vacunas»."""
    plan = db.query(PlanVacunaCliente).filter(PlanVacunaCliente.organizacion_id == organizacion_id).order_by(PlanVacunaCliente.dia).all()
    existentes = {v.nombre for v in db.query(Vacunacion).filter(Vacunacion.lote_id == lote.id)}
    hoy = date.today()
    creadas, omitidas = [], []
    for item in plan:
        fecha = lote.fecha_ingreso + timedelta(days=item.dia)
        if item.vacuna in existentes:
            omitidas.append({"vacuna": item.vacuna, "motivo": "ya está en el lote"})
        elif fecha < hoy:
            omitidas.append({"vacuna": item.vacuna, "motivo": f"su fecha (día {item.dia}) ya pasó"})
        else:
            db.add(Vacunacion(lote_id=lote.id, nombre=item.vacuna, fecha_programada=fecha, estado="PROGRAMADA",
                              observacion=f"Plan de vacunación del cliente.{' ' + item.nota if item.nota else ''}",
                              aprobada_por=aprobada_por, validado_por=None))
            creadas.append({"vacuna": item.vacuna, "fecha": fecha.isoformat()})
    return creadas, omitidas
