"""Flujo completo de uso, de punta a punta, solo con la API (como lo haría cada persona desde la web):

correo de un cliente nuevo → la plataforma lo da de alta → el productor arma su granja y su equipo →
el veterinario deja sus planes → se abre el lote → 42 días de registros, vacunas, bajas, laboratorio,
tratamiento con carencia, visita, bioseguridad, alimento y gastos → cierre de la campaña → reportes,
SENASA, SUNAT, comparativo y limpieza del galpón.

Si algo se rompe, el error dice en qué paso fue. Para recorrer la campaña en una sola ejecución, el lote se
abre con fecha de hace 42 días y los registros se anotan día por día hasta hoy (los atrasos están permitidos).
Los correos no salen: se guardan en una bandeja de prueba y de ahí se leen el enlace y las claves temporales.
"""
import os
import re
import unittest
from datetime import date, datetime, timedelta
from io import BytesIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.logic import peso_esperado
from app.main import app
from app.models import Usuario
from app.security import hash_password
from tests.evidencia_prueba import PDF
from tests.motor import motor_prueba

DOMINIOS_OK = {"avicolaaltiplano.pe", "avismart.pe", "gmail.com"}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100
DIAS = 42  # la campaña: de la llegada de los pollitos (día 0) a la saca (hoy)
LINEA = "Cobb 500"
POLLITOS = 3000
COSTO_POLLITOS = 6900  # 3000 × S/ 2,30
DIA_BROTE = 25  # día con bajas fuera de lo normal
DIA_TRATAMIENTO = 26  # Enrofloxacina 5 días + 7 de carencia: libre para faena desde el día 37
CLAVE_PLATAFORMA = "Equipo#Avismart2026"


class BandejaDeCorreo:
    """Reemplaza el envío por SMTP: cada correo queda aquí."""

    def __init__(self):
        self.correos = []

    def enviar(self, destino, asunto, texto, html, enlace=None):
        self.correos.append({"para": destino, "asunto": asunto, "texto": texto, "enlace": enlace})
        return True

    def ultimo(self, para, asunto):
        hallados = [c for c in self.correos if c["para"] == para and asunto in c["asunto"]]
        assert hallados, f"No llegó el correo «{asunto}» a {para}. Llegaron: {[(c['para'], c['asunto']) for c in self.correos]}"
        return hallados[-1]

    def clave_temporal(self, para):
        texto = self.ultimo(para, "datos de acceso")["texto"]
        return re.search(r"Clave temporal: (\S+)", texto).group(1)


@patch.dict(os.environ, {"AVISMART_DEV": "true", "SMTP_HOST": "", "TURNSTILE_SECRET_KEY": "", "AVISMART_PROXIES_CONFIABLES": "testclient"})
@patch("app.antispam.dominio_recibe_correo", side_effect=lambda d: d in DOMINIOS_OK)
class FlujoCompletoTest(unittest.TestCase):
    def setUp(self):
        self.engine = motor_prueba()
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)

        def db_prueba():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = db_prueba
        # La única cuenta que existe antes: el equipo de AviSmart (plataforma).
        db = self.Session()
        db.add(Usuario(nombre="Equipo AviSmart", email="equipo@avismart.pe", password_hash=hash_password(CLAVE_PLATAFORMA),
                       rol="PLATAFORMA", activo=1, debe_cambiar_clave=0))
        db.commit()
        db.close()
        self.client = TestClient(app)
        self.bandeja = BandejaDeCorreo()
        envio = patch("app.correo._enviar", side_effect=self.bandeja.enviar)
        envio.start()
        self.addCleanup(envio.stop)
        self.h = {}
        self.ingreso = date.today() - timedelta(days=DIAS)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    # ------------------------------------------------------------------ ayudas
    def ok(self, respuesta, codigo=200):
        self.assertEqual(respuesta.status_code, codigo, respuesta.text[:600])
        return respuesta.json() if "json" in respuesta.headers.get("content-type", "") else respuesta

    def falla(self, respuesta, texto, codigo=400):
        self.assertEqual(respuesta.status_code, codigo, respuesta.text[:600])
        self.assertIn(texto, respuesta.json()["detail"])

    def get(self, quien, ruta):
        return self.ok(self.client.get(ruta, headers=self.h[quien]))

    def post(self, quien, ruta, cuerpo=None, codigo=200):
        return self.ok(self.client.post(ruta, headers=self.h[quien], json=cuerpo), codigo)

    def entrar(self, email, clave):
        r = self.ok(self.client.post("/api/auth/login", json={"email": email, "password": clave}))
        return r, {"Authorization": f"Bearer {r['token']}"}

    def primer_ingreso(self, quien, email, clave_nueva):
        """Entra con la clave temporal del correo, el sistema le exige cambiarla y recién puede trabajar."""
        datos, temporal = self.entrar(email, self.bandeja.clave_temporal(email))
        self.assertTrue(datos["usuario"]["debe_cambiar_clave"])
        self.falla(self.client.get("/api/resumen", headers=temporal), "Cambia tu clave temporal", 403)
        nuevo = self.ok(self.client.post("/api/auth/cambiar-clave", headers=temporal,
                                         json={"clave_actual": self.bandeja.clave_temporal(email), "clave_nueva": clave_nueva}))
        self.h[quien] = {"Authorization": f"Bearer {nuevo['token']}"}
        # Y con su propia clave entra normalmente.
        datos, self.h[quien] = self.entrar(email, clave_nueva)
        self.assertFalse(datos["usuario"]["debe_cambiar_clave"])
        return datos["usuario"]

    def subir(self, quien, seccion, nombre, contenido, tipo):
        return self.ok(self.client.post("/api/adjuntos/temporales", headers=self.h[quien], data={"seccion": seccion},
                                        files={"archivo": (nombre, contenido, tipo)}))["id"]

    def fecha(self, dia):
        return (self.ingreso + timedelta(days=dia)).isoformat()

    def descarga(self, quien, ruta, inicio):
        r = self.client.get(ruta, headers=self.h[quien])
        self.assertEqual(r.status_code, 200, f"{ruta}: {r.text[:300]}")
        self.assertTrue(r.content.startswith(inicio), f"{ruta} no es un archivo válido")
        return r.content

    # ------------------------------------------------------------------ la prueba
    def test_de_la_solicitud_del_cliente_al_cierre_de_la_campana(self, _dns):
        pasos = [
            ("1. El cliente escribe desde la página de contacto", self.paso_contacto),
            ("2. El cliente confirma su correo y la solicitud llega a la plataforma", self.paso_confirmar),
            ("3. La plataforma da de alta al cliente y le llega la clave al productor", self.paso_alta_cliente),
            ("4. Primer ingreso del productor: cambia la clave temporal", self.paso_primer_ingreso),
            ("5. El productor registra su granja (con registro SENASA) y su galpón", self.paso_granja),
            ("6. El productor crea las cuentas del veterinario y del operario", self.paso_equipo),
            ("7. El veterinario deja la receta modelo y el plan de vacunas", self.paso_protocolos),
            ("8. El productor recibe el alimento y abre el lote con la guía de remisión", self.paso_abrir_lote),
            ("9. La campaña: 42 días de registros con vacunas, bajas, laboratorio, tratamiento y visita", self.paso_campana),
            ("10. El veterinario revisa todo antes de la saca", self.paso_revision_final),
            ("11. Cierre de la campaña (respetando la carencia)", self.paso_cierre),
            ("12. Reportes, exportación y registro sanitario para SENASA", self.paso_reportes),
            ("13. Comprobantes y reporte para SUNAT", self.paso_sunat),
            ("14. Comparativo de campañas y limpieza del galpón", self.paso_despues_del_cierre),
        ]
        # Cada paso depende del anterior: la prueba se detiene en el primero que falla y lo nombra.
        for nombre, paso in pasos:
            try:
                paso()
            except Exception as error:
                raise AssertionError(f"Falló el paso «{nombre}»: {error}") from error

    # ------------------------------------------------------------------ 1 a 4: del correo a la cuenta
    def paso_contacto(self):
        r = self.ok(self.client.post("/api/contacto", headers={"X-Forwarded-For": "190.42.10.7"}, json={
            "nombre": "Rosa Mamani Quispe", "email": "rosa.mamani@avicolaaltiplano.pe", "empresa": "Avícola Altiplano",
            "pais": "Perú", "aves": "5 000 a 20 000", "motivo": "COMERCIAL", "plan": "BASICO",
            "mensaje": "Tenemos dos galpones de engorde en Juli y queremos llevar los registros y la sanidad en el sistema.",
        }), 201)
        self.assertIn("Te enviamos un correo", r["mensaje"])
        # Mientras no confirme, la plataforma no la ve.
        _, self.h["plataforma"] = self.entrar("equipo@avismart.pe", CLAVE_PLATAFORMA)
        self.assertEqual(self.get("plataforma", "/api/plataforma/solicitudes"), [])

    def paso_confirmar(self):
        correo = self.bandeja.ultimo("rosa.mamani@avicolaaltiplano.pe", "Confirma tu solicitud")
        self.assertIn(correo["enlace"], correo["texto"])
        token = parse_qs(urlparse(correo["enlace"]).query)["token"][0]
        self.assertEqual(self.ok(self.client.post("/api/contacto/confirmar", json={"token": token}))["nombre"], "Rosa Mamani Quispe")
        self.falla(self.client.post("/api/contacto/confirmar", json={"token": token}), "ya fue usado")
        self.bandeja.ultimo("equipo@avismart.pe", "Nueva solicitud en AviSmart: Avícola Altiplano")
        solicitudes = self.get("plataforma", "/api/plataforma/solicitudes")
        self.assertEqual([(s["empresa"], s["estado"]) for s in solicitudes], [("Avícola Altiplano", "NUEVA")])
        self.solicitud = solicitudes[0]["id"]
        r = self.client.patch(f"/api/plataforma/solicitudes/{self.solicitud}", headers=self.h["plataforma"], json={"estado": "CONTACTADA"})
        self.assertEqual(self.ok(r)["estado"], "CONTACTADA")

    def paso_alta_cliente(self):
        r = self.post("plataforma", "/api/plataforma/organizaciones", {
            "nombre": "Avícola Altiplano", "productor_nombre": "Rosa Mamani Quispe",
            "productor_email": "rosa.mamani@avicolaaltiplano.pe", "solicitud_id": self.solicitud}, 201)
        self.assertTrue(r["correo_enviado"])
        self.assertEqual(r["usuario"]["rol"], "PRODUCTOR")
        self.assertEqual(self.bandeja.clave_temporal("rosa.mamani@avicolaaltiplano.pe"), r["clave_temporal"])
        estado = next(s["estado"] for s in self.get("plataforma", "/api/plataforma/solicitudes") if s["id"] == self.solicitud)
        self.assertEqual(estado, "CLIENTE")
        self.falla(self.client.post("/api/plataforma/organizaciones", headers=self.h["plataforma"], json={
            "nombre": "Otra", "productor_nombre": "Otra Persona", "productor_email": "otra@gmail.com", "solicitud_id": self.solicitud}),
            "ya se convirtió en cliente")

    def paso_primer_ingreso(self):
        avisos = len(self.bandeja.correos)
        usuario = self.primer_ingreso("prod", "rosa.mamani@avicolaaltiplano.pe", "Juli#Rosa2026")
        self.assertEqual(usuario["rol"], "PRODUCTOR")
        self.assertFalse(any("cambi" in c["asunto"].lower() for c in self.bandeja.correos[avisos:]),
                         "el cambio de la clave temporal no manda aviso de cambio")
        self.assertEqual(self.get("prod", "/api/resumen")["lotes"], [])

    # ------------------------------------------------------------------ 5 a 8: preparación
    def paso_granja(self):
        self.falla(self.client.post("/api/granjas", headers=self.h["prod"], json={
            "nombre": "Granja Juli", "ubicacion": "Juli, Chucuito, Puno", "registro_senasa": "¿?"}), "registro SENASA")
        granja = self.post("prod", "/api/granjas", {"nombre": "Granja Juli", "ubicacion": "Juli, Chucuito, Puno",
                                                    "registro_senasa": "0451-2026-senasa"}, 201)
        self.assertEqual(granja["registro_senasa"], "0451-2026-SENASA")
        self.granja = granja["id"]
        galpon = self.post("prod", f"/api/granjas/{self.granja}/galpones", {"capacidad": 3500}, 201)
        self.assertEqual(galpon["nombre"], "Galpón 01")
        self.galpon = galpon["id"]
        bodegas = self.get("prod", "/api/bodegas")["granjas"][0]["bodegas"]
        self.assertEqual(len(bodegas), 1, "toda granja nueva trae su almacén de sacos")
        self.bodega = bodegas[0]["id"]

    def paso_equipo(self):
        for quien, nombre, email, rol, clave in (
            ("vet", "Dr. Luis Condori", "luis.condori@gmail.com", "VETERINARIO", "Vet#Condori26"),
            ("ope", "Juan Ticona", "juan.ticona@avicolaaltiplano.pe", "OPERARIO", "Galpon01#Juan"),
        ):
            r = self.post("prod", "/api/usuarios", {"nombre": nombre, "email": email, "rol": rol})
            self.assertEqual(self.bandeja.clave_temporal(email), r["clave_temporal"])
            self.assertIn("Avícola Altiplano", self.bandeja.ultimo(email, "datos de acceso")["texto"])
            self.assertEqual(self.primer_ingreso(quien, email, clave)["rol"], rol)
        self.assertIn(self.client.post("/api/usuarios", headers=self.h["prod"], json={"nombre": "Otro Admin", "email": "x@gmail.com", "rol": "ADMIN"}).status_code,
                      (400, 403), "el productor no crea cuentas de administración")
        self.assertEqual(self.client.post("/api/granjas", headers=self.h["ope"], json={"nombre": "Granja X", "ubicacion": "Juli"}).status_code, 403)

    def paso_protocolos(self):
        self.post("vet", "/api/protocolos/tratamientos", {
            "diagnostico": "Colibacilosis", "medicamento": "Enrofloxacina 10 %", "dosis": "10 mg/kg", "via": "Agua de bebida",
            "dias": 5, "carencia": 7, "indicaciones": "Retirar la cama húmeda."})
        plan = self.client.put("/api/protocolos/vacunas", headers=self.h["vet"], json={"vacunas": [
            {"vacuna": "Gumboro (cepa intermedia)", "dia": 14}, {"vacuna": "Newcastle La Sota (refuerzo)", "dia": 18}]})
        self.ok(plan)
        self.client.put("/api/umbral", headers=self.h["vet"], json={"mortalidad_pct": 0.4})
        protocolos = self.get("prod", "/api/protocolos")
        self.assertEqual(len(protocolos["tratamientos"]), 1, "el productor consulta las recetas del veterinario")

    def paso_abrir_lote(self):
        # El alimento de inicio llega antes que los pollitos (con su costo, para la bodega y SUNAT).
        self.post("prod", f"/api/bodegas/{self.bodega}/ingresos", {
            "fecha": self.fecha(0), "fase": "Preinicio", "sacos": 30, "costo_total": 3540, "proveedor": "Molino del Sur", "guia": "T001-120"}, 201)
        base = {"galpon_id": self.galpon, "linea": LINEA, "fecha_ingreso": self.fecha(0), "proveedor": "Incubadora San Fernando",
                "guia": "EG07-15233", "cantidad_recibida": POLLITOS, "descarte_llegada": 0, "peso_llegada_g": 42, "precio_pollito": 2.3,
                "peso_objetivo_g": 2800, "edad_saca_dias": DIAS, "vacunas_incubadora": ["Marek (HVT)", "Newcastle vectorial (HVT-ND)"]}
        self.falla(self.client.post("/api/lotes", headers=self.h["prod"], json={**base, "cantidad_recibida": 4000}), "superan la capacidad")
        self.assertEqual(self.client.post("/api/lotes", headers=self.h["ope"], json=base).status_code, 403, "el lote lo abre el productor")
        guia = self.subir("prod", "GUIA", "guia-remision.pdf", PDF, "application/pdf")
        lote = self.post("prod", "/api/lotes", {**base, "adjuntos": [guia]})
        self.lote = lote["id"]
        self.assertEqual(lote["estado"], "ACTIVO")
        self.falla(self.client.post("/api/lotes", headers=self.h["prod"], json={**base, "adjuntos": [guia]}), "ya tiene un lote activo")
        vacunas = self.get("vet", f"/api/lotes/{self.lote}/sanidad")["vacunas"]
        self.assertEqual({v["nombre"] for v in vacunas if v["estado"] == "APLICADA"}, {"Marek (HVT)", "Newcastle vectorial (HVT-ND)"})
        # Gastos de la preparación del galpón.
        self.post("prod", f"/api/lotes/{self.lote}/gastos", {"fecha": self.fecha(-2), "categoria": "CAMA", "monto": 450, "detalle": "Viruta"}, 201)
        self.post("prod", f"/api/lotes/{self.lote}/gastos", {"fecha": self.fecha(0), "categoria": "CALEFACCION", "monto": 380, "detalle": "Gas"}, 201)

    # ------------------------------------------------------------------ 9: la campaña
    def registrar(self, dia, bajas, adjuntos=(), pesos=False):
        vivas = POLLITOS - self.muertas
        peso = round(peso_esperado(dia, LINEA) * 0.97, 1)
        cuerpo = {"fecha": self.fecha(dia), "mortalidad": bajas, "alimento_kg": round(vivas * min(15 + 5 * dia, 220) / 1000, 1),
                  "agua_l": round(vivas * min(15 + 5 * dia, 220) * 1.8 / 1000, 1), "horas_luz": 23 if dia < 7 else 20,
                  "adjuntos": list(adjuntos)}
        if pesos:  # muestra individual de 30 aves para la uniformidad
            cuerpo["pesos_muestra"] = [round(peso * (0.9 + 0.2 * i / 29), 1) for i in range(30)]
        else:
            cuerpo["peso_muestra_g"] = peso
        r = self.post("ope", f"/api/lotes/{self.lote}/registros", cuerpo)
        self.muertas += bajas
        return r["alertas"]

    def paso_campana(self):
        self.muertas = 0
        self.costo_alimento = 3540
        for dia in range(1, DIAS + 1):
            if dia == 10:
                self.post("prod", f"/api/bodegas/{self.bodega}/ingresos", {"fecha": self.fecha(dia), "fase": "Inicio", "sacos": 70, "costo_total": 8050}, 201)
                self.costo_alimento += 8050
            if dia == 20:
                self.post("prod", f"/api/bodegas/{self.bodega}/ingresos", {"fecha": self.fecha(dia), "fase": "Crecimiento", "sacos": 140, "costo_total": 15400}, 201)
                self.costo_alimento += 15400
            if dia == 34:
                self.post("prod", f"/api/bodegas/{self.bodega}/ingresos", {"fecha": self.fecha(dia), "fase": "Acabado", "sacos": 110, "costo_total": 11825}, 201)
                self.costo_alimento += 11825

            if dia == DIA_BROTE:
                self.dia_brote(dia)
            else:
                bajas = 4 if dia <= 7 else 2
                self.registrar(dia, bajas, pesos=dia % 7 == 0)

            if dia == 14:
                self.vacunar(dia, "Gumboro (cepa intermedia)")
                self.post("prod", f"/api/lotes/{self.lote}/gastos", {"fecha": self.fecha(dia), "categoria": "SANIDAD", "monto": 320, "detalle": "Vacunas"}, 201)
            if dia == 18:
                self.vacunar(dia, "Newcastle La Sota (refuerzo)")
            if dia == 21:
                self.visita(dia)
            if dia == DIA_TRATAMIENTO:
                self.tratamiento(dia)
            if dia == 28:
                self.descarte_newcastle()
            if dia == 30:
                self.post("prod", f"/api/lotes/{self.lote}/gastos", {"fecha": self.fecha(dia), "categoria": "OPERARIO", "monto": 1300, "detalle": "Sueldo"}, 201)
            if dia == 35:
                self.saca_dentro_de_la_carencia(dia)
            if dia >= DIAS - 6:  # lecturas de la hoja del galpón de la última semana
                hora = datetime.combine(date.fromisoformat(self.fecha(dia)), datetime.min.time()).replace(hour=6)
                if hora < datetime.now():
                    self.post("ope", f"/api/lotes/{self.lote}/clima", {"temperatura": 19.5, "humedad": 62, "fecha_hora": hora.isoformat()})
            if dia % 7 == 0:  # el veterinario da por normales las bajas de la semana
                self.post("vet", f"/api/lotes/{self.lote}/bajas/normales")

        panel = self.get("prod", f"/api/lotes/{self.lote}/panel")
        self.assertEqual(panel["aves_vivas"], POLLITOS - self.muertas)
        self.assertEqual(len(panel["registros"]), 8, "el panel muestra los últimos 8 días")
        self.assertEqual(panel["registros"][0]["fecha"], date.today().isoformat())
        self.assertIsNotNone(panel["uniformidad"], "con las muestras individuales hay uniformidad")
        self.assertGreater(panel["fcr_ajustado"], 1, panel.get("fcr_ajustado"))
        self.assertEqual(self.get("ope", f"/api/lotes/{self.lote}/panel")["aves_vivas"], panel["aves_vivas"], "el operario ve el mismo lote")

    def vacunar(self, dia, nombre):
        # El lote se abrió tarde (con fecha pasada): el veterinario programa la vacuna, el operario la aplica y él la valida.
        vacuna = self.post("vet", f"/api/lotes/{self.lote}/sanidad", {"nombre": nombre, "fecha_programada": self.fecha(dia)})
        self.assertEqual(vacuna["estado"], "PROGRAMADA")
        self.assertEqual(self.post("ope", f"/api/vacunas/{vacuna['id']}/aplicar", {"fecha_aplicacion": self.fecha(dia), "nota": "Agua sin cloro"})["estado"], "APLICADA")
        self.assertEqual(self.post("vet", f"/api/vacunas/{vacuna['id']}/validar", {"decision": "VALIDADA", "observacion": "Conforme"})["estado"], "VALIDADA")

    def dia_brote(self, dia):
        foto = self.subir("ope", "BAJAS", "bajas-dia-25.png", PNG, "image/png")
        alertas = self.registrar(dia, 35, adjuntos=[foto])
        self.assertTrue(any(a["mensaje"].startswith("Mortalidad") for a in alertas), f"35 bajas superan el umbral: {alertas}")
        bajas = self.get("ope", f"/api/lotes/{self.lote}/bajas")
        hoy = next(d for d in bajas["dias"] if d["dia"] == dia)
        self.assertTrue(hoy["prioridad"])
        self.post("ope", f"/api/registros/{hoy['registro_id']}/envio-bajas", {
            "signos": ["Respiran con ruido, estornudan o boquean"], "observacion": "Varias con el abdomen hinchado cerca de los bebederos"})
        pendientes = self.get("vet", "/api/veterinario/bandeja")["lotes"][0]["pendientes"]
        self.assertGreaterEqual(pendientes["bajas"], 1, "al veterinario le llegan las bajas")
        # Dictamen: posible brote, la causa se confirma con laboratorio.
        self.post("vet", f"/api/registros/{hoy['registro_id']}/revision", {
            "dictamen": "BROTE", "causa": "Colibacilosis u otra infección bacteriana", "metodo": "LABORATORIO",
            "observaciones": "Aislar las aves decaídas, retirar la cama húmeda e iniciar el tratamiento indicado.",
            "muestra": {"tipo": "BACTERIOLOGIA", "prueba": "Cultivo y antibiograma (E. coli)", "laboratorio": "Laboratorio regional", "muestras": 5}})
        alertas = self.get("prod", "/api/alertas")
        self.assertTrue(any(a["mensaje"].startswith("Posible brote") for a in alertas), "el productor recibe el aviso de brote")
        self.assertTrue(all(a["estado"] == "ATENDIDA" for a in alertas if a["mensaje"].startswith("Mortalidad")), "el dictamen atiende la alerta")
        muestra = next(m for m in self.get("vet", f"/api/lotes/{self.lote}/laboratorio")["muestras"] if m["estado"] == "ENVIADA")
        self.post("vet", f"/api/laboratorio/{muestra['id']}/resultado", {
            "fecha_resultado": date.today().isoformat(), "resultado": "POSITIVO", "detalle": "E. coli sensible a enrofloxacina",
            "interpretacion": "Colibacilosis confirmada."})
        self.post("vet", f"/api/registros/{hoy['registro_id']}/revision/confirmar", {
            "causa": "Colibacilosis u otra infección bacteriana", "detalle": "Cultivo positivo a E. coli."})
        revision = next(d for d in self.get("prod", f"/api/lotes/{self.lote}/bajas")["dias"] if d["dia"] == dia)["revision"]
        self.assertEqual((revision["estado_causa"], revision["causa_confirmada"]), ("CONFIRMADA", "Colibacilosis u otra infección bacteriana"))
        self.assertFalse(any(a["mensaje"].startswith("Notificar a SENASA") for a in self.get("prod", "/api/alertas")),
                         "E. coli no es de notificación a SENASA")

    def tratamiento(self, dia):
        t = self.post("ope", f"/api/lotes/{self.lote}/tratamientos", {
            "medicamento": "Enrofloxacina 10 %", "dosis": "10 mg/kg", "via": "Agua de bebida", "fecha_inicio": self.fecha(dia),
            "dias_tratamiento": 5, "dias_carencia": 7, "diagnostico": "Colibacilosis (cultivo positivo)"})
        self.assertEqual(t["estado"], "PENDIENTE")
        self.assertEqual(self.post("vet", f"/api/tratamientos/{t['id']}/validar", {"decision": "VALIDADA", "observacion": "Según receta"})["estado"], "VALIDADA")
        self.post("prod", f"/api/lotes/{self.lote}/gastos", {"fecha": self.fecha(dia), "categoria": "SANIDAD", "monto": 280, "detalle": "Enrofloxacina"}, 201)

    def visita(self, dia):
        self.post("vet", f"/api/lotes/{self.lote}/visitas/realizada", {
            "fecha": self.fecha(dia), "motivo": "RUTINA", "estado_lote": "SANO", "aves_muestra": 10,
            "hallazgos": "Cama seca, buena distribución.", "recomendaciones": "Mantener la ventilación mínima en la madrugada."})
        visitas = self.get("prod", f"/api/lotes/{self.lote}/visitas")
        self.assertEqual(len(visitas["visitas"]), 1)
        # Inspección de bioseguridad de la granja.
        from app.bioseguridad import TODOS

        self.post("vet", "/api/bioseguridad/inspecciones", {"granja_id": self.granja, "fecha": self.fecha(dia),
                                                            "respuestas": {p: "SI" for p in TODOS}})

    def descarte_newcastle(self):
        # Ante los signos respiratorios, el veterinario descarta Newcastle por PCR: negativo, no hay aviso a SENASA.
        self.post("vet", f"/api/lotes/{self.lote}/laboratorio", {"tipo": "PCR", "prueba": "Newcastle", "laboratorio": "SENASA Puno",
                                                                 "fecha_toma": self.fecha(28), "muestras": 5, "motivo": "Descartar Newcastle"})
        muestra = next(m for m in self.get("vet", f"/api/lotes/{self.lote}/laboratorio")["muestras"] if m["prueba"] == "Newcastle")
        self.post("vet", f"/api/laboratorio/{muestra['id']}/resultado", {
            "fecha_resultado": date.today().isoformat(), "resultado": "NEGATIVO", "interpretacion": "Sin evidencia de Newcastle."})
        self.assertFalse(any(a["mensaje"].startswith("Notificar a SENASA") for a in self.get("prod", "/api/alertas")))

    def saca_dentro_de_la_carencia(self, dia):
        # El productor quiere sacar el día 35, pero la enrofloxacina deja residuos hasta el día 37.
        r = self.client.post(f"/api/lotes/{self.lote}/cerrar", headers=self.h["prod"], json={
            "fecha_cierre": self.fecha(dia), "aves_vendidas": 2800, "peso_total_kg": 6000, "precio_venta_kg": 7,
            "costo_pollitos": 6900, "costo_alimento": 20000, "costo_sanidad": 600})
        self.falla(r, "cae dentro de la carencia de Enrofloxacina 10 %")
        self.assertIn(date.fromisoformat(self.fecha(DIA_TRATAMIENTO + 4 + 7)).strftime("%d/%m/%Y"), r.json()["detail"])

    # ------------------------------------------------------------------ 10 a 14: cierre y después
    def paso_revision_final(self):
        bajas = self.get("vet", f"/api/lotes/{self.lote}/bajas")
        self.assertEqual((bajas["pendientes"], bajas["normales_sin_revisar"], bajas["por_confirmar"]), (0, 0, 0), "todas las bajas revisadas")
        self.assertEqual(bajas["por_causa"]["sin_dictamen"], 0)
        sanidad = self.get("vet", f"/api/lotes/{self.lote}/sanidad")
        for v in sanidad["vacunas"]:
            if v["estado"] == "APLICADA":  # las de la incubadora
                self.post("vet", f"/api/vacunas/{v['id']}/validar", {"decision": "VALIDADA"})
        sanidad = self.get("vet", f"/api/lotes/{self.lote}/sanidad")
        self.assertEqual({v["estado"] for v in sanidad["vacunas"]}, {"VALIDADA"})
        self.assertEqual({t["estado"] for t in sanidad["tratamientos"]}, {"VALIDADA"})
        panel = self.get("prod", f"/api/lotes/{self.lote}/panel")
        self.assertEqual(panel["carencias"], [], "la carencia ya terminó")
        self.assertEqual(panel["vacunas_vencidas"], [])
        pendientes = self.get("vet", "/api/veterinario/bandeja")["lotes"][0]["pendientes"]
        self.assertEqual((pendientes["bajas"], pendientes["causas_por_confirmar"]), (0, 0), pendientes)

    def paso_cierre(self):
        costos = self.get("prod", f"/api/lotes/{self.lote}/costos")
        self.assertEqual(costos["pollitos"], COSTO_POLLITOS)
        vivas = self.get("prod", f"/api/lotes/{self.lote}/panel")["aves_vivas"]
        cierre = {"fecha_cierre": date.today().isoformat(), "aves_vendidas": vivas - 12, "peso_total_kg": round((vivas - 12) * 2.65, 1),
                  "precio_venta_kg": 7.2, "costo_pollitos": COSTO_POLLITOS, "costo_alimento": self.costo_alimento,
                  "costo_sanidad": 600, "otros_costos": 2130, "peso_canal_kg": round((vivas - 12) * 2.65 * 0.75, 1),
                  "decomisos_aves": 12, "observaciones": "Saca en el camal de Juliaca."}
        self.falla(self.client.post(f"/api/lotes/{self.lote}/cerrar", headers=self.h["prod"], json={**cierre, "aves_vendidas": vivas + 1,
                                                                                                    "peso_total_kg": (vivas + 1) * 2.6}),
                   "superan las aves vivas")
        self.assertEqual(self.client.post(f"/api/lotes/{self.lote}/cerrar", headers=self.h["vet"], json=cierre).status_code, 403)
        r = self.post("prod", f"/api/lotes/{self.lote}/cerrar", cierre)
        self.cierre = r
        ingreso = round(cierre["peso_total_kg"] * 7.2, 2)
        self.assertEqual(r["ingreso_total"], ingreso)
        self.assertAlmostEqual(r["margen"], ingreso - (COSTO_POLLITOS + self.costo_alimento + 600 + 2130), places=2)
        self.falla(self.client.post(f"/api/lotes/{self.lote}/cerrar", headers=self.h["prod"], json=cierre), "ya está cerrado")
        self.falla(self.client.post(f"/api/lotes/{self.lote}/registros", headers=self.h["ope"], json={
            "fecha": date.today().isoformat(), "mortalidad": 0, "alimento_kg": 1, "agua_l": 1}), "ya está cerrado")
        lote = next(l for l in self.get("prod", "/api/resumen")["lotes"] if l["id"] == self.lote)
        self.assertEqual((lote["estado"], lote["dia_vida"]), ("CERRADO", DIAS))

    def paso_reportes(self):
        self.descarga("prod", f"/api/lotes/{self.lote}/reporte.pdf", b"%PDF")
        libro = load_workbook(BytesIO(self.descarga("prod", f"/api/lotes/{self.lote}/reporte.xlsx", b"PK")))
        self.assertIn("Cierre", libro.sheetnames)
        csv = self.descarga("prod", f"/api/lotes/{self.lote}/registros.csv", b"\xef\xbb\xbf").decode("utf-8-sig")
        self.assertEqual(len(csv.strip().splitlines()), DIAS + 1, "un renglón por día más el encabezado")
        self.descarga("prod", "/api/organizacion/exportar.xlsx", b"PK")
        # Registro sanitario para SENASA: lo baja el productor o el veterinario, sin datos económicos.
        self.descarga("vet", f"/api/lotes/{self.lote}/senasa.pdf", b"%PDF")
        senasa = load_workbook(BytesIO(self.descarga("vet", f"/api/lotes/{self.lote}/senasa.xlsx", b"PK")))
        texto = " ".join(str(c.value) for hoja in senasa for fila in hoja.iter_rows() for c in fila if c.value is not None)
        for esperado in ("0451-2026-SENASA", "Enrofloxacina 10 %", "Gumboro (cepa intermedia)", "Colibacilosis", "Newcastle", "Dr. Luis Condori"):
            self.assertIn(esperado, texto)
        self.assertNotIn("Margen", texto)
        self.assertEqual(self.client.get(f"/api/lotes/{self.lote}/senasa.pdf", headers=self.h["ope"]).status_code, 403)

    def paso_sunat(self):
        self.assertEqual(self.client.get("/api/sunat", headers=self.h["vet"]).status_code, 403, "solo el productor")
        self.falla(self.client.put("/api/organizacion/ruc", headers=self.h["prod"], json={"ruc": "20600000014"}), "no es válido")
        self.ok(self.client.put("/api/organizacion/ruc", headers=self.h["prod"], json={"ruc": "20600000005"}))
        # Venta de la saca (este mes) y compra de los pollitos (el mes de la llegada).
        mes_venta, mes_compra = date.today().strftime("%Y-%m"), self.ingreso.strftime("%Y-%m")
        ventas = self.get("prod", f"/api/sunat?mes={mes_venta}")
        venta = next(o for o in ventas["ventas"] if o["origen"] == "VENTA")
        self.assertIsNone(venta["comprobante"])
        self.ok(self.client.put("/api/sunat/comprobantes", headers=self.h["prod"], json={
            "origen": "VENTA", "origen_id": venta["origen_id"], "tipo": "01", "serie": "F001", "numero": "215",
            "fecha_emision": date.today().isoformat(), "doc_numero": "20600000013", "razon_social": "Distribuidora Juliaca S.A.C.", "igv": "EXONERADO"}))
        compras = self.get("prod", f"/api/sunat?mes={mes_compra}")["compras"]
        pollitos = next(o for o in compras if o["origen"] == "POLLITOS")
        self.ok(self.client.put("/api/sunat/comprobantes", headers=self.h["prod"], json={
            "origen": "POLLITOS", "origen_id": pollitos["origen_id"], "tipo": "01", "serie": "F002", "numero": "8841",
            "fecha_emision": self.ingreso.isoformat(), "doc_numero": "20600000013", "razon_social": "Incubadora San Fernando S.A.", "igv": "GRAVADO"}))
        venta = next(o for o in self.get("prod", f"/api/sunat?mes={mes_venta}")["ventas"] if o["origen"] == "VENTA")
        self.assertEqual(venta["comprobante"]["serie"], "F001")
        self.assertEqual(venta["total"], self.cierre["ingreso_total"])
        libro = load_workbook(BytesIO(self.descarga("prod", f"/api/sunat/reporte.xlsx?mes={mes_venta}", b"PK")))
        self.assertEqual(libro.sheetnames, ["Resumen", "Compras", "Ventas", "Sin comprobante"])

    def paso_despues_del_cierre(self):
        comparativo = self.get("prod", "/api/comparativo")
        self.assertIn(self.lote, [c["lote_id"] for c in comparativo["campanas"]], "la campaña cerrada entra al comparativo")
        # Limpieza y desinfección del galpón vacío.
        hoy = date.today().isoformat()
        r = self.post("ope", "/api/bioseguridad/limpiezas", {"galpon_id": self.galpon, "desinfectante": "Amonio cuaternario",
                                                             "pasos": {p: hoy for p in ("retiro_cama", "lavado", "desinfeccion", "cama_nueva")}})
        self.assertEqual(len(r["limpiezas"]), 1)
        galpon = self.get("prod", "/api/bioseguridad")["granjas"][0]["galpones"][0]
        self.assertNotEqual(galpon["estado"], "OCUPADO")
        self.assertEqual([o["nombre"] for o in self.get("plataforma", "/api/plataforma/organizaciones")], ["Avícola Altiplano"])


if __name__ == "__main__":
    unittest.main()
