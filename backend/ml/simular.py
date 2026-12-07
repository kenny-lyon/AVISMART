"""Campañas sintéticas para validar el pipeline de ML de punta a punta. NO son datos reales ni van a producción.

Cada campaña se escribe en una base AviSmart temporal (nunca la del sistema) con las mismas funciones que usa la
web: crear_registro (validaciones, bodega, alertas), oximetría, evaluar_clima y cerrar_lote. Así el dataset sale
con la forma exacta de los datos reales y con la distribución que marcan las reglas del sistema:

- peso: la curva oficial de la línea (CURVAS) por un factor del lote que deriva con la altura, el frío y el manejo;
- temperatura: centrada en rango_temperatura(día), con más lecturas bajo el rango en invierno y con mal manejo;
- bajas: tasa base por edad, más brotes (que cruzan el umbral de 0,4 %) y ascitis tardía en altura;
- consumo: ganancia diaria por la conversión instantánea, anotado en sacos de 50 kg, bajo los topes de 350 g y 800 mL;
- pesaje diario (DIAS_SIN_PESAR), oximetría semanal desde el día 14 y cierre a la edad de saca.

Además guarda verdad.csv con los factores ocultos de cada lote (manejo, frío, ascitis…): sirve solo para revisar
si el modelo recupera lo que puso la simulación; nunca entra como dato de entrenamiento.

Uso (desde backend):  .venv\\Scripts\\python.exe -m ml.simular --lotes 300 --semilla 42
"""
import argparse
import csv
import math
import os
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

BACKEND = Path(__file__).resolve().parents[1]
BASE_REAL = (BACKEND / "avismart.db").resolve()
SALIDAS = Path(__file__).resolve().parent / "salidas"

# Granjas de referencia (nombres ficticios): casi todas en el altiplano, dos más bajas para que la altura varíe.
GRANJAS = (
    ("Granja Sintética Juliaca", "Juliaca, San Román, Puno", 3825, 3),
    ("Granja Sintética Ayaviri", "Ayaviri, Melgar, Puno", 3907, 3),
    ("Granja Sintética Chucuito", "Puno, Puno", 3830, 3),
    ("Granja Sintética Ilave", "Ilave, El Collao, Puno", 3862, 3),
    ("Granja Sintética Sandia", "Sandia, Puno", 2178, 3),
    ("Granja Sintética Majes", "Majes, Caylloma, Arequipa", 1420, 3),
)
LINEAS = ("Ross 308", "Cobb 500")
KG_SACO = 50


def preparar_entorno(ruta_db: Path) -> str:
    """Apunta el sistema a la base sintética y apaga todo lo que sale hacia afuera. Debe ir antes de importar app."""
    ruta_db = ruta_db.resolve()
    if ruta_db == BASE_REAL:
        raise SystemExit("La simulación nunca escribe en la base del sistema. Elige otra carpeta de salida.")
    url = f"sqlite:///{ruta_db.as_posix()}"
    if "app.main" not in sys.modules:
        os.environ["DATABASE_URL"] = url
    os.environ.update({
        "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": "", "SMTP_HOST": "", "AVISMART_DEMO": "false",
        "AVISMART_BOT_ESCUCHA": "false", "AVISMART_RESPALDO_AUTOMATICO": "false",
    })
    return url


def _sigmoide(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _frio(dia: date) -> float:
    """0 en pleno verano (enero), 1 en pleno invierno andino (mediados de julio)."""
    return (1 + math.cos(2 * math.pi * (dia.timetuple().tm_yday - 196) / 365)) / 2


class Campana:
    """Factores ocultos y dinámica diaria de un lote sintético."""

    def __init__(self, rng: np.random.Generator, granja_manejo: float, altitud: float, ingreso: date):
        from app.logic import peso_esperado

        self.rng = rng
        self.peso_esperado = peso_esperado
        self.linea = LINEAS[int(rng.integers(len(LINEAS)))]
        self.poblacion = int(rng.integers(15, 61)) * 100
        self.edad_saca = int(rng.choice([42, 42, 42, 45, 49]))
        self.ingreso = ingreso
        self.altitud = altitud
        self.alt = max(0.0, (altitud - 1000) / 3000)  # 0 en la costa, ~0,95 en el altiplano
        self.frio = _frio(ingreso + timedelta(days=self.edad_saca // 2))
        self.manejo = float(granja_manejo + rng.normal(0, 0.6))
        self.peso_llegada = round(float(rng.normal(42, 2)), 1)
        self.r0 = float(0.98 + 0.03 * self.manejo - 0.07 * self.alt - 0.02 * self.frio + rng.normal(0, 0.02))
        self.pendiente = float(-0.05 * self.alt - 0.03 * self.frio + 0.02 * self.manejo + rng.normal(0, 0.02))
        # Ascitis: más probable en altura, con frío, con crecimiento rápido y mal manejo.
        riesgo = -3.4 + 2.2 * self.alt + 1.0 * self.frio + 8 * (self.r0 - 0.9) - 0.6 * self.manejo
        self.p_ascitis = _sigmoide(riesgo)
        self.ascitis = bool(rng.random() < self.p_ascitis)
        self.dia_ascitis = int(rng.integers(24, 35)) if self.ascitis else None
        self.tasa_ascitis = float(rng.uniform(0.0025, 0.007))
        # Brote (enfermedad, falla de agua…): bajas sobre el umbral y caída de consumo por unos días.
        self.brote = bool(rng.random() < 0.12)
        self.dia_brote = int(rng.integers(8, min(36, self.edad_saca - 4))) if self.brote else None
        self.dias_brote = int(rng.integers(3, 6))
        self.tasa_brote = float(rng.uniform(0.006, 0.015))
        self.spo2_base = 95.5 - 3.2 * altitud / 1000 + float(rng.normal(0, 0.8))

    def _en_brote(self, d: int) -> bool:
        return self.brote and self.dia_brote <= d < self.dia_brote + self.dias_brote

    def _ascitis_dias(self, d: int) -> int:
        return d - self.dia_ascitis if self.ascitis and d >= self.dia_ascitis else -1

    def razon(self, d: int) -> float:
        r = self.r0 + self.pendiente * d / 42
        if self._ascitis_dias(d) >= 0:
            r -= min(0.08, 0.008 * self._ascitis_dias(d))
        if self.brote and d >= self.dia_brote:
            r -= 0.03
        return max(r, 0.55)

    def peso(self, d: int) -> float:
        if d == 0:
            return self.peso_llegada
        return self.peso_esperado(d, self.linea) * self.razon(d)

    def tasa_bajas(self, d: int) -> float:
        if d <= 7:
            tasa = 0.0017 * (1 + 0.4 * self.frio - 0.15 * self.manejo)  # ~1,2 % en la primera semana
        else:
            tasa = 0.00045 * (1 + 0.8 * self.alt + 0.4 * self.frio - 0.2 * self.manejo)
        if self._en_brote(d):
            tasa += self.tasa_brote
        if self._ascitis_dias(d) >= 0:
            tasa += self.tasa_ascitis * min(1.0, 0.3 + self._ascitis_dias(d) / 6)
        return min(max(tasa, 0.0001), 0.05)

    def alimento_g(self, d: int) -> float:
        ganancia = max(self.peso(d) - self.peso(d - 1), 2.0)
        conversion = (1.05 + 0.024 * d) * (1 + 0.05 * self.frio + 0.03 * self.alt - 0.03 * self.manejo) * float(self.rng.normal(1, 0.03))
        gramos = max(ganancia * conversion, 12.0)
        if self._en_brote(d):
            gramos *= float(self.rng.uniform(0.72, 0.84))
        return min(gramos, 330.0)

    def agua_por_kg(self, d: int) -> float:
        litros = float(self.rng.normal(1.85, 0.08)) * (1 - 0.08 * self.frio)
        return litros * (0.85 if self._en_brote(d) else 1.0)

    def temperatura(self, d: int) -> float:
        from app.logic import rango_temperatura

        tmin, tmax = rango_temperatura(d)
        centro = (tmin + tmax) / 2 - self.frio * (0.9 + 0.8 * max(-self.manejo, 0)) - 0.3 * self.alt
        return round(float(centro + self.rng.normal(0, 0.9)), 1)

    def spo2(self, d: int) -> float:
        valor = self.spo2_base - 0.06 * max(d - 14, 0) + float(self.rng.normal(0, 0.9))
        if self._ascitis_dias(d) >= -3:  # baja unos días antes de que se vea en las bajas
            valor -= min(10.0, 2.5 + 1.2 * (self._ascitis_dias(d) + 3))
        return round(min(max(valor, 60.0), 99.0), 1)

    def cv(self, d: int) -> float:
        valor = 7.5 - 1.5 * self.manejo + (2.0 if self._ascitis_dias(d) >= 0 else 0) + float(self.rng.normal(0, 0.8))
        return min(max(valor, 5.0), 16.0)

    def verdad(self) -> dict:
        return {
            "manejo": round(self.manejo, 3), "frio": round(self.frio, 3), "altitud_factor": round(self.alt, 3),
            "razon_inicial": round(self.r0, 4), "pendiente": round(self.pendiente, 4), "p_ascitis": round(self.p_ascitis, 3),
            "ascitis": int(self.ascitis), "dia_ascitis": self.dia_ascitis or "", "brote": int(self.brote), "dia_brote": self.dia_brote or "",
        }


def _crear_cliente(db):
    from app.inventario import crear_inicial
    from app.models import Galpon, Granja, Organizacion, Usuario
    from app.security import hash_password

    org = Organizacion(nombre="Cliente sintético (laboratorio de ML)", estado="ACTIVA", creada_en=datetime.now())
    db.add(org)
    db.flush()
    clave = hash_password("Sintetico#2026")
    usuarios = {}
    for rol, correo in (("PRODUCTOR", "productor@sintetico.local"), ("VETERINARIO", "veterinario@sintetico.local")):
        u = Usuario(nombre=f"{rol.title()} sintético", email=correo, password_hash=clave, rol=rol, activo=1, debe_cambiar_clave=0, organizacion_id=org.id)
        db.add(u)
        usuarios[rol] = u
    galpones = []
    for nombre, ubicacion, altitud, cantidad in GRANJAS:
        granja = Granja(nombre=nombre, ubicacion=ubicacion, altitud_m=altitud, organizacion_id=org.id)
        db.add(granja)
        db.flush()
        for i in range(1, cantidad + 1):
            galpon = Galpon(granja_id=granja.id, nombre=f"Galpón {i:02d}", capacidad=6000)
            db.add(galpon)
            galpones.append(galpon)
        crear_inicial(db, granja)
    db.commit()
    return usuarios, galpones


def _calendario(rng: np.random.Generator, galpones: list, total: int, hoy: date) -> list[tuple]:
    """Campañas seguidas en cada galpón (saca + vacío sanitario), hacia atrás desde ayer."""
    por_galpon = [total // len(galpones) + (1 if i < total % len(galpones) else 0) for i in range(len(galpones))]
    plan = []
    for galpon, cantidad in zip(galpones, por_galpon):
        fin = hoy - timedelta(days=int(rng.integers(1, 30)))
        for _ in range(cantidad):
            duracion = 49 + int(rng.integers(14, 22))  # campaña larga más vacío
            inicio = fin - timedelta(days=duracion)
            plan.append((inicio, galpon))
            fin = inicio
    return sorted(plan, key=lambda x: x[0])


def simular(lotes: int, semilla: int, carpeta: Path, avisar=print) -> dict:
    """Genera la base sintética y verdad.csv en `carpeta`. Devuelve un resumen."""
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta_db = carpeta / "avismart_sintetico.db"
    if ruta_db.exists():
        ruta_db.unlink()
    url = preparar_entorno(ruta_db)

    from fastapi import HTTPException
    from sqlalchemy.orm import sessionmaker

    from app import main, oximetria
    from app.db import crear_motor, preparar_base
    from app.logic import evaluar_clima
    from app.models import Alerta, LecturaAmbiental, Lote, MovimientoBodega
    from app.inventario import bodega_del_galpon
    from app.oximetria import MedicionIn

    motor = crear_motor(url)
    preparar_base(motor)
    db = sessionmaker(bind=motor, autoflush=False, autocommit=False)()
    rng = np.random.default_rng(semilla)
    usuarios, galpones = _crear_cliente(db)
    productor, veterinario = usuarios["PRODUCTOR"], usuarios["VETERINARIO"]
    manejo_granja = {g.granja_id: float(rng.normal(0, 0.7)) for g in galpones}
    hoy = date.today()
    rechazos: list[str] = []
    verdad = []
    inicio_reloj = time.time()

    for n, (ingreso, galpon) in enumerate(_calendario(rng, galpones, lotes, hoy), start=1):
        c = Campana(rng, manejo_granja[galpon.granja_id], galpon.granja.altitud_m, ingreso)
        lote = Lote(
            galpon_id=galpon.id, linea=c.linea, fecha_ingreso=ingreso, poblacion_inicial=c.poblacion, peso_objetivo_g=2800,
            proveedor="Incubadora sintética", guia=f"SIM-{n:05d}", sexo="MIXTO", cantidad_recibida=c.poblacion, descarte_llegada=0,
            peso_llegada_g=c.peso_llegada, precio_pollito=round(float(rng.uniform(2.1, 2.6)), 2), edad_saca_dias=c.edad_saca,
            observaciones="Lote sintético para validar el pipeline de ML", estado="ACTIVO",
        )
        db.add(lote)
        db.flush()
        # Alimento de toda la campaña en la bodega (así no salen avisos falsos de alimento agotado).
        necesario = sum(c.poblacion * c.alimento_g(d) / 1000 for d in range(1, c.edad_saca + 1)) * 1.12
        precio_kg = float(rng.uniform(2.2, 2.6))
        db.add(MovimientoBodega(
            bodega_id=bodega_del_galpon(db, galpon).id, tipo="INGRESO", fecha=ingreso, fase="Inicio", kg=round(necesario),
            sacos=round(necesario / KG_SACO), costo_total=round(necesario * precio_kg, 2), proveedor="Planta sintética",
            guia=f"SIM-A{n:05d}", detalle="Ingreso sintético", usuario_id=productor.id, creada_en=datetime.now(),
        ))
        db.commit()

        vivas = c.poblacion
        alimento_total = 0.0
        for d in range(1, c.edad_saca + 1):
            fecha = ingreso + timedelta(days=d)
            muertas = int(rng.binomial(vivas, c.tasa_bajas(d)))
            kg = vivas * c.alimento_g(d) / 1000
            sacos = max(round(kg / KG_SACO * 2) / 2, 0.5)
            kg_anotados = sacos * KG_SACO
            agua = min(round(kg_anotados * c.agua_por_kg(d)), int(vivas * 0.78))
            # Pesaje diario obligatorio (DIAS_SIN_PESAR): muestra de 30 aves cada día.
            media, cv = c.peso(d), c.cv(d)
            pesos = [round(float(min(max(x, 26), 5900)), 1) for x in rng.normal(media, media * cv / 100, 30)]
            cuerpo = main.RegistroIn(
                fecha=fecha, mortalidad=muertas, alimento_kg=kg_anotados, alimento_sacos=sacos, agua_l=agua,
                horas_luz=23 if d <= 7 else 20, pesos_muestra=pesos,
            )
            try:
                main.crear_registro(lote.id, cuerpo, db, productor)
            except HTTPException as error:
                db.rollback()
                rechazos.append(f"lote {lote.id} día {d}: {error.detail}")
                continue
            vivas -= muertas
            alimento_total += kg_anotados

            lectura = LecturaAmbiental(
                galpon_id=galpon.id, fecha_hora=datetime.combine(fecha, datetime.min.time()).replace(hour=6),
                temperatura=c.temperatura(d), humedad=round(float(min(max(rng.normal(60 - 4 * c.frio, 6), 30), 95)), 1),
                origen="SIMULADO",
            )
            db.add(lectura)
            db.flush()
            evaluar_clima(db, lote, lectura)
            db.commit()
            if d >= 14 and d % 7 == 0:
                try:
                    oximetria.registrar(lote.id, MedicionIn(fecha=fecha, aves_medidas=10, spo2_promedio=c.spo2(d)), db, veterinario)
                except HTTPException as error:
                    db.rollback()
                    rechazos.append(f"lote {lote.id} oximetría día {d}: {error.detail}")

        peso_final = c.peso(c.edad_saca) * float(rng.normal(1, 0.01))
        peso_total = round(vivas * peso_final / 1000, 1)
        sanidad = c.poblacion * float(rng.uniform(0.25, 0.45)) * (1.6 if c.brote or c.ascitis else 1)
        try:
            main.cerrar_lote(lote.id, main.CierreIn(
                fecha_cierre=ingreso + timedelta(days=c.edad_saca), aves_vendidas=vivas, peso_total_kg=peso_total,
                precio_venta_kg=round(float(rng.uniform(8.2, 9.8)), 2), costo_pollitos=round(c.poblacion * lote.precio_pollito, 2),
                costo_alimento=round(alimento_total * precio_kg, 2), costo_sanidad=round(sanidad, 2),
                otros_costos=round(c.poblacion * float(rng.uniform(0.6, 0.9)), 2),
                peso_canal_kg=round(peso_total * float(rng.uniform(0.73, 0.77)), 1),
                decomisos_aves=int(rng.binomial(vivas, 0.004 + (0.012 if c.ascitis else 0))),
                pododermatitis_pct=round(float(min(max(rng.uniform(2, 12) - 4 * c.manejo, 0), 60)), 1),
            ), db, productor)
        except HTTPException as error:
            db.rollback()
            rechazos.append(f"lote {lote.id} cierre: {error.detail}")
        verdad.append({"lote_id": lote.id, **c.verdad()})
        if n % 25 == 0 or n == lotes:
            avisar(f"  {n}/{lotes} campañas ({time.time() - inicio_reloj:.0f} s)")

    with open(carpeta / "verdad.csv", "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=list(verdad[0]))
        escritor.writeheader()
        escritor.writerows(verdad)
    alertas = {}
    for (tipo,) in db.query(Alerta.tipo):
        alertas[tipo] = alertas.get(tipo, 0) + 1
    resumen = {
        "base": str(ruta_db), "lotes": len(verdad), "cerrados": db.query(Lote).filter(Lote.estado == "CERRADO").count(),
        "rechazos": rechazos, "alertas": alertas, "segundos": round(time.time() - inicio_reloj),
    }
    db.close()
    motor.dispose()
    return resumen


def main_cli() -> None:
    parser = argparse.ArgumentParser(description="Genera campañas sintéticas para validar el pipeline de ML (no es para producción).")
    parser.add_argument("--lotes", type=int, default=300)
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--salida", type=Path, default=SALIDAS / "sintetico")
    args = parser.parse_args()
    preparar_entorno((args.salida / "avismart_sintetico.db"))
    r = simular(args.lotes, args.semilla, args.salida)
    print(f"Listo: {r['cerrados']}/{r['lotes']} campañas cerradas en {r['segundos']} s. Rechazos: {len(r['rechazos'])}. Alertas: {r['alertas']}")


if __name__ == "__main__":
    main_cli()
