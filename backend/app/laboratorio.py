"""Muestras de laboratorio del lote y sus resultados.

- Serología (ELISA o HI): se anotan los títulos ave por ave. AviSmart calcula la media geométrica (GMT), el coeficiente
  de variación (CV) y el % de aves seropositivas. Comparar el GMT de varias tomas muestra si la vacuna «prendió»:
  los anticuerpos maternos caen en la primera semana y los de la vacuna suben después. Un CV alto indica que la
  vacunación no llegó pareja a todo el lote (referencia usual en ELISA: hasta 30 % muy parejo, hasta 50 % aceptable).
- Cultivo, PCR, parasitología, agua e histopatología: resultado positivo, negativo o no concluyente, con su detalle
  (agente aislado, antibiograma, conteo de ooquistes…).
Un resultado positivo avisa al productor con una alerta de salud.
"""
import json
import math
from datetime import date, datetime, timedelta
from statistics import mean, pstdev

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import evidencias
from .db import get_db
from .models import Alerta, MuestraLaboratorio, Usuario
from .notifications import notificar_alertas
from .security import require

router = APIRouter()
cliente = require("PRODUCTOR", "OPERARIO", "VETERINARIO")
veterinario = require("VETERINARIO")

TIPOS = {"SEROLOGIA": "Serología", "BACTERIOLOGIA": "Bacteriología", "PCR": "PCR", "PARASITOLOGIA": "Parasitología",
         "AGUA": "Calidad del agua", "HISTOPATOLOGIA": "Histopatología"}
PRUEBAS = {
    "SEROLOGIA": ["ELISA Newcastle", "ELISA Gumboro (IBD)", "ELISA Bronquitis infecciosa (IBV)", "ELISA Mycoplasma gallisepticum",
                  "HI Newcastle", "ELISA Reovirus"],
    "BACTERIOLOGIA": ["Cultivo y antibiograma (E. coli)", "Salmonella spp.", "Clostridium perfringens", "Cultivo de hisopo de arrastre"],
    "PCR": ["Influenza aviar", "Newcastle", "Bronquitis infecciosa", "Mycoplasma gallisepticum / synoviae", "Gumboro (IBDV)"],
    "PARASITOLOGIA": ["Conteo de ooquistes (OPG) en cama", "Identificación de especies de Eimeria"],
    "AGUA": ["Análisis microbiológico del agua", "Análisis físico-químico del agua"],
    "HISTOPATOLOGIA": ["Bolsa de Fabricio", "Hígado y riñón", "Tráquea y pulmón"],
}
RESULTADOS = {"POSITIVO": "Positivo", "NEGATIVO": "Negativo", "NO_CONCLUYENTE": "No concluyente"}
CV_PAREJO, CV_ACEPTABLE = 30, 50
DIAS_ESPERA = 7  # sin resultado después de esto, figura en la bandeja del veterinario


class MuestraIn(BaseModel):
    tipo: str
    prueba: str = Field(min_length=2, max_length=120)
    laboratorio: str = Field(default="", max_length=120)
    fecha_toma: date
    muestras: int = Field(ge=1, le=200)
    motivo: str = Field(default="", max_length=500)


class ResultadoIn(BaseModel):
    fecha_resultado: date
    titulos: list[float] = Field(default_factory=list, max_length=200)
    resultado: str | None = None
    detalle: str = Field(default="", max_length=2000)
    interpretacion: str = Field(min_length=5, max_length=2000)


def serologia(titulos: list[float]) -> dict | None:
    """GMT de las aves con título, CV y % de aves seropositivas."""
    if not titulos:
        return None
    positivos = [t for t in titulos if t > 0]
    gmt = round(math.exp(mean(math.log(t) for t in positivos))) if positivos else 0
    promedio = mean(titulos)
    cv = round(pstdev(titulos) / promedio * 100, 1) if promedio else None
    return {
        "aves": len(titulos), "gmt": gmt, "cv": cv, "minimo": min(titulos), "maximo": max(titulos),
        "seropositivas_pct": round(len(positivos) / len(titulos) * 100, 1),
        "nivel_cv": None if cv is None else "PAREJO" if cv <= CV_PAREJO else "ACEPTABLE" if cv <= CV_ACEPTABLE else "DISPAREJO",
    }


def _muestra(m: MuestraLaboratorio, ingreso: date) -> dict:
    titulos = json.loads(m.titulos) if m.titulos else []
    return {
        "id": m.id, "tipo": m.tipo, "tipo_nombre": TIPOS.get(m.tipo, m.tipo), "prueba": m.prueba, "laboratorio": m.laboratorio,
        "fecha_toma": m.fecha_toma.isoformat(), "dia": (m.fecha_toma - ingreso).days, "muestras": m.muestras, "motivo": m.motivo,
        "estado": m.estado, "fecha_resultado": m.fecha_resultado.isoformat() if m.fecha_resultado else None,
        "dias_espera": (date.today() - m.fecha_toma).days if m.estado == "ENVIADA" else None,
        "titulos": titulos, "serologia": serologia(titulos), "resultado": m.resultado,
        "resultado_nombre": RESULTADOS.get(m.resultado or "", None), "detalle": m.detalle, "interpretacion": m.interpretacion,
    }


def _cargar(db: Session, muestra_id: int, usuario: Usuario):
    m = db.get(MuestraLaboratorio, muestra_id)
    if m is None:
        raise HTTPException(status_code=404, detail="Muestra no encontrada")
    return m, evidencias._lote_del_usuario(db, m.lote_id, usuario)


@router.get("/api/catalogo/laboratorio")
def catalogo(_: Usuario = Depends(cliente)):
    return {"tipos": TIPOS, "pruebas": PRUEBAS, "resultados": RESULTADOS, "cv_parejo": CV_PAREJO, "cv_aceptable": CV_ACEPTABLE}


@router.get("/api/lotes/{lote_id}/laboratorio")
def listar(lote_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(cliente)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    filas = [_muestra(m, lote.fecha_ingreso) for m in
             db.query(MuestraLaboratorio).filter(MuestraLaboratorio.lote_id == lote.id).order_by(MuestraLaboratorio.fecha_toma.desc(), MuestraLaboratorio.id.desc())]
    # Evolución de cada prueba serológica: GMT por edad, de la toma más antigua a la más reciente.
    evolucion: dict[str, list] = {}
    for f in reversed(filas):
        if f["serologia"]:
            evolucion.setdefault(f["prueba"], []).append({"dia": f["dia"], "gmt": f["serologia"]["gmt"], "cv": f["serologia"]["cv"]})
    return {"activo": lote.estado == "ACTIVO", "muestras": filas, "evolucion": evolucion}


@router.post("/api/lotes/{lote_id}/laboratorio")
def enviar(lote_id: int, body: MuestraIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    lote = evidencias._lote_del_usuario(db, lote_id, usuario)
    if lote.estado != "ACTIVO":
        raise HTTPException(status_code=400, detail="El lote ya está cerrado")
    if body.tipo not in TIPOS:
        raise HTTPException(status_code=400, detail="Tipo de análisis no válido")
    if body.prueba not in PRUEBAS[body.tipo]:
        raise HTTPException(status_code=400, detail="Elige una prueba de la lista")
    if body.fecha_toma < lote.fecha_ingreso or body.fecha_toma > date.today():
        raise HTTPException(status_code=400, detail="La fecha de toma queda fuera del lote")
    db.add(MuestraLaboratorio(lote_id=lote.id, tipo=body.tipo, prueba=body.prueba, laboratorio=body.laboratorio.strip(), fecha_toma=body.fecha_toma,
                              muestras=body.muestras, motivo=body.motivo.strip(), estado="ENVIADA", veterinario_id=usuario.id, creada_en=datetime.now()))
    db.commit()
    return listar(lote_id, db, usuario)


@router.post("/api/laboratorio/{muestra_id}/resultado")
def registrar_resultado(muestra_id: int, body: ResultadoIn, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    m, lote = _cargar(db, muestra_id, usuario)
    if m.estado != "ENVIADA":
        raise HTTPException(status_code=400, detail="Esa muestra ya tiene su resultado")
    if not m.fecha_toma <= body.fecha_resultado <= date.today():
        raise HTTPException(status_code=400, detail="La fecha del resultado debe ser desde la toma hasta hoy")
    if m.tipo == "SEROLOGIA":
        if not body.titulos:
            raise HTTPException(status_code=400, detail="Anota los títulos de cada ave")
        if len(body.titulos) > m.muestras:
            raise HTTPException(status_code=400, detail=f"Hay más títulos que aves sangradas ({m.muestras})")
        if any(not 0 <= t <= 100_000 for t in body.titulos):
            raise HTTPException(status_code=400, detail="Cada título debe estar entre 0 y 100 000")
        m.titulos = json.dumps(body.titulos)
        m.resultado = None
    else:
        if body.resultado not in RESULTADOS:
            raise HTTPException(status_code=400, detail="Indica si el resultado fue positivo, negativo o no concluyente")
        m.resultado = body.resultado
    m.estado = "RESULTADO"
    m.fecha_resultado = body.fecha_resultado
    m.detalle = body.detalle.strip()
    m.interpretacion = body.interpretacion.strip()
    nuevas = []
    if m.resultado == "POSITIVO":
        from .senasa import enfermedad_notificable, mensaje_aviso

        # Newcastle o influenza aviar: la alerta pide notificar a SENASA (enfermedad de notificación obligatoria).
        enfermedad = enfermedad_notificable(m)
        mensaje = (mensaje_aviso(m, lote, enfermedad) if enfermedad else
                   f"Laboratorio: {m.prueba} POSITIVO (toma del {m.fecha_toma:%d/%m/%Y})."
                   + (f" {m.detalle}." if m.detalle else "") + f" Indicación del veterinario: {m.interpretacion}")
        alerta = Alerta(lote_id=lote.id, tipo="SALUD", estado="NUEVA", requiere_veterinario=1 if enfermedad else 0, observacion="",
                        creada_en=datetime.now(), mensaje=mensaje)
        db.add(alerta)
        nuevas.append(alerta)
    db.commit()
    notificar_alertas(db, nuevas)
    return listar(lote.id, db, usuario)


@router.delete("/api/laboratorio/{muestra_id}")
def quitar(muestra_id: int, db: Session = Depends(get_db), usuario: Usuario = Depends(veterinario)):
    m, lote = _cargar(db, muestra_id, usuario)
    if m.estado != "ENVIADA":
        raise HTTPException(status_code=400, detail="Un resultado no se borra")
    db.delete(m)
    db.commit()
    return listar(lote.id, db, usuario)


def sin_resultado(db: Session, lote_id: int) -> int:
    """Muestras enviadas hace más de DIAS_ESPERA días que aún no tienen resultado (para la bandeja)."""
    limite = date.today() - timedelta(days=DIAS_ESPERA)
    return db.query(MuestraLaboratorio).filter(MuestraLaboratorio.lote_id == lote_id, MuestraLaboratorio.estado == "ENVIADA",
                                               MuestraLaboratorio.fecha_toma < limite).count()
