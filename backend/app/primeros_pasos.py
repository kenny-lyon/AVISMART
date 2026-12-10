"""Primeros pasos: lo que hay que dejar listo para empezar a usar AviSmart, en orden, con lo ya hecho marcado.

Cada paso se da por hecho mirando los datos (no se marca a mano): si hay galpones, si existe la cuenta del
veterinario, si hay un plan de vacunas, etc. Así la guía sirve igual para un cliente nuevo que para uno a medias.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .db import get_db
from .logic import clave_umbral
from .models import (
    Bodega, Configuracion, Galpon, Granja, Lote, MovimientoBodega, Organizacion, PlanVacunaCliente, ProtocoloTratamiento,
    RegistroDiario, Usuario,
)
from .security import organizacion_de, require

router = APIRouter()
cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")


def _paso(clave: str, titulo: str, detalle: str, hecho: bool, enlace: str, accion: str, quien: str = "", opcional: bool = False) -> dict:
    return {"id": clave, "titulo": titulo, "detalle": detalle, "hecho": bool(hecho), "enlace": enlace, "accion": accion,
            "quien": quien, "opcional": opcional}


def pasos(db: Session, usuario: Usuario) -> list[dict]:
    org = organizacion_de(usuario)
    galpones = db.query(Galpon).join(Granja, Galpon.granja_id == Granja.id).filter(Granja.organizacion_id == org).count()
    lotes = db.query(Lote).join(Galpon, Lote.galpon_id == Galpon.id).join(Granja, Galpon.granja_id == Granja.id) \
        .filter(Granja.organizacion_id == org)
    roles = {r for (r,) in db.query(Usuario.rol).filter(Usuario.organizacion_id == org, Usuario.activo == 1)}
    plan = db.query(PlanVacunaCliente).filter(PlanVacunaCliente.organizacion_id == org).count()
    recetas = db.query(ProtocoloTratamiento).filter(ProtocoloTratamiento.organizacion_id == org).count()

    if usuario.rol == "VETERINARIO":
        return [
            _paso("plan", "Deja el plan de vacunas del cliente", "Qué vacuna y a qué día de vida. Se programa solo en cada lote nuevo.",
                  plan, "/protocolos", "Armar el plan"),
            _paso("recetas", "Crea tus recetas modelo", "Medicamento, dosis, días y carencia por diagnóstico. Después indicas un tratamiento con un clic.",
                  recetas, "/protocolos", "Crear receta"),
            _paso("umbral", "Revisa el umbral de mortalidad diaria", "Desde qué % de bajas en un día te avisa el sistema. Si no lo cambias, es 0,4 %.",
                  db.get(Configuracion, clave_umbral(org)) is not None, "/config?pestana=parametros", "Revisar", opcional=True),
        ]
    if usuario.rol != "PRODUCTOR":
        return []

    bodegas = db.query(Bodega.id).join(Granja, Bodega.granja_id == Granja.id).filter(Granja.organizacion_id == org)
    alimento = db.query(MovimientoBodega).filter(MovimientoBodega.bodega_id.in_(bodegas)).count()
    ids_lotes = [l.id for l in lotes]
    registros = db.query(RegistroDiario).filter(RegistroDiario.lote_id.in_(ids_lotes or [0])).count()
    organizacion = db.get(Organizacion, org)
    faltan = [n for r, n in (("VETERINARIO", "veterinario"), ("OPERARIO", "operario")) if r not in roles]
    return [
        _paso("granja", "Registra tu granja y sus galpones", "Nombre, ubicación en el mapa y capacidad de cada galpón. Cada granja empieza con su almacén de sacos.",
              galpones, "/instalaciones", "Registrar granja"),
        _paso("personal", "Crea las cuentas de tu equipo",
              f"Falta la cuenta del {' y del '.join(faltan)}." if faltan else "El veterinario revisa la sanidad; el operario anota el día a día.",
              not faltan, "/config?pestana=cuentas", "Crear cuentas"),
        _paso("plan", "Plan de vacunas y recetas del veterinario", "Lo deja el veterinario desde su cuenta. Con eso, cada lote nuevo trae sus vacunas programadas.",
              plan, "/protocolos", "Ver protocolos", quien="Veterinario"),
        _paso("alimento", "Anota el alimento que tienes en la bodega", "Cada llegada con su guía, o un conteo de los sacos que hay hoy. Así sabes para cuántos días alcanza.",
              alimento, "/bodega", "Ir a la bodega"),
        _paso("lote", "Abre el primer lote", "Galpón, línea genética, pollitos recibidos y la guía de remisión de la incubadora.",
              ids_lotes, "/lotes", "Abrir lote"),
        _paso("registro", "Anota el primer registro del día", "Bajas, alimento, agua y peso de la muestra. Lo suele hacer el operario desde el celular.",
              registros, "/registro", "Registrar", quien="Operario"),
        _paso("ruc", "Guarda el RUC de la empresa", "Para el reporte de compras y ventas del mes a SUNAT.",
              organizacion is not None and organizacion.ruc, "/sunat", "Guardar RUC", opcional=True),
    ]


@router.get("/api/primeros-pasos")
def ver(db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    lista = pasos(db, usuario)
    obligatorios = [p for p in lista if not p["opcional"]]
    return {
        "pasos": lista,
        "hechos": sum(p["hecho"] for p in lista),
        "total": len(lista),
        "completo": all(p["hecho"] for p in obligatorios),
    }
