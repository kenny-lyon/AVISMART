"""API de AviSmart para las pruebas de pantallas (Playwright).

Cada vez empieza con una base SQLite nueva en la carpeta temporal del sistema (nunca la base real), carga datos fijos
y atiende en 127.0.0.1:8110. La lanza playwright.config.ts; no hace falta correrla a mano.

Datos: cliente «Avícola de Prueba» con productor, operario y veterinario; la plataforma; una granja con su galpón y un
lote Cobb 500 de 3000 aves con 20 días de vida, registrado hasta anteayer (ayer y hoy quedan para las pruebas).
"""
import os
import shutil
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
CARPETA = Path(tempfile.gettempdir()) / "avismart_pruebas_pantallas"
PUERTO = 8110
CLAVE = "Prueba#Pantallas2026"
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"

shutil.rmtree(CARPETA, ignore_errors=True)
CARPETA.mkdir(parents=True)
# Antes de importar la aplicación: lo que ya está en el entorno no lo reemplaza el .env del backend.
os.environ.update({
    "DATABASE_URL": f"sqlite:///{(CARPETA / 'avismart.db').as_posix()}",
    "AVISMART_ADJUNTOS": str(CARPETA / "adjuntos"),
    "AVISMART_RESPALDOS": str(CARPETA / "respaldos"),
    "AVISMART_RESPALDO_AUTOMATICO": "false",
    "AVISMART_JWT_SECRET": "clave-de-sesiones-solo-para-las-pruebas-de-pantallas",
    "AVISMART_DEMO": "false",
    "AVISMART_DEV": "false",
    "AVISMART_VERIFICAR_DNS": "false",
    "SMTP_HOST": "",
    "TELEGRAM_BOT_TOKEN": "",
    "TURNSTILE_SITE_KEY": "",
    "TURNSTILE_SECRET_KEY": "",
})
sys.path.insert(0, str(BACKEND))

import uvicorn  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.inventario import crear_inicial as crear_bodega_inicial  # noqa: E402
from app.logic import peso_esperado  # noqa: E402
from app.main import app  # noqa: E402  (al importarse prepara la base: migraciones)
from app.models import Galpon, Granja, Organizacion, Usuario  # noqa: E402
from app.security import hash_password  # noqa: E402

CUENTAS = [
    ("Equipo AviSmart", "equipo@pruebas.local", "PLATAFORMA"),
    ("Rosa Mamani Quispe", "productor@pruebas.local", "PRODUCTOR"),
    ("Pedro Coaquira Huanca", "operario@pruebas.local", "OPERARIO"),
    ("Luis Condori Apaza", "veterinario@pruebas.local", "VETERINARIO"),
]


def sembrar() -> None:
    db = SessionLocal()
    org = Organizacion(nombre="Avícola de Prueba", estado="ACTIVA", creada_en=datetime.now())
    db.add(org)
    db.flush()
    for i, (nombre, correo, rol) in enumerate(CUENTAS):
        db.add(Usuario(nombre=nombre, email=correo, password_hash=hash_password(CLAVE), rol=rol, activo=1, debe_cambiar_clave=0,
                       organizacion_id=None if rol == "PLATAFORMA" else org.id,
                       telefono=f"98765432{i}", correo_alterno=f"respaldo{i}@pruebas.local"))
    granja = Granja(nombre="Granja Chucuito", ubicacion="Puno", departamento="Puno", provincia="Puno", distrito="Chucuito", organizacion_id=org.id)
    db.add(granja)
    db.flush()
    galpon = Galpon(granja_id=granja.id, nombre="Galpón 01", capacidad=5000)
    db.add(galpon)
    crear_bodega_inicial(db, granja)  # «Almacén de sacos» de 50 kg, como toda granja nueva
    db.commit()
    galpon_id = galpon.id
    db.close()

    # El lote y sus registros entran por la API, como los cargaría el productor.
    c = TestClient(app)
    h = {"Authorization": "Bearer " + c.post("/api/auth/login", json={"email": "productor@pruebas.local", "password": CLAVE}).json()["token"]}
    guia = c.post("/api/adjuntos/temporales", headers=h, data={"seccion": "GUIA"}, files={"archivo": ("guia.pdf", PDF, "application/pdf")})
    assert guia.status_code == 200, guia.text
    lote = c.post("/api/lotes", headers=h, json={
        "galpon_id": galpon_id, "linea": "Cobb 500", "fecha_ingreso": (date.today() - timedelta(days=20)).isoformat(),
        "proveedor": "Incubadora San Fernando", "cantidad_recibida": 3000, "descarte_llegada": 0, "peso_llegada_g": 42,
        "precio_pollito": 2.3, "peso_objetivo_g": 3000, "edad_saca_dias": 42, "adjuntos": [guia.json()["id"]]})
    assert lote.status_code == 200, lote.text
    lote_id = lote.json()["id"]
    for dia in range(1, 19):  # hasta anteayer
        r = c.post(f"/api/lotes/{lote_id}/registros", headers=h, json={
            "fecha": (date.today() - timedelta(days=20 - dia)).isoformat(), "mortalidad": 3, "alimento_kg": round(40 + dia * 9, 1),
            "agua_l": round(80 + dia * 18, 1), "peso_muestra_g": peso_esperado(dia, "Cobb 500")})  # pesaje diario
        assert r.status_code == 200, r.text


if __name__ == "__main__":
    sembrar()
    print(f"API de pruebas lista en http://127.0.0.1:{PUERTO} (base en {CARPETA})", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=PUERTO, log_level="warning")
