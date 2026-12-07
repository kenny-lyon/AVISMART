"""SENASA (registro de la granja, registro sanitario del lote, aviso de Newcastle/influenza) y SUNAT (comprobantes y reporte)."""
import unittest
from datetime import date, datetime, timedelta
from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.main import app
from app.models import (
    Alerta, Bodega, CierreLote, Comprobante, Galpon, GastoLote, Granja, IngresoMedicamento, LecturaAmbiental, Lote, MovimientoBodega,
    Organizacion, RegistroDiario, SalidaMedicamento, Tratamiento, Usuario,
)
from app.security import hash_password
from app.sunat import ruc_valido
from tests.motor import motor_prueba

RUC_EMPRESA = "20131312955"
RUC_PROVEEDOR = "10467793549"


class SenasaSunatTest(unittest.TestCase):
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
        db = self.Session()
        org = Organizacion(nombre="Avícola de prueba", estado="ACTIVA", creada_en=datetime.now())
        otra = Organizacion(nombre="Otro cliente", estado="ACTIVA", creada_en=datetime.now())
        db.add_all([org, otra])
        db.flush()
        self.u = {}
        for rol, correo, o in (("PRODUCTOR", "pro@prueba.local", org), ("VETERINARIO", "vet@prueba.local", org),
                               ("OPERARIO", "ope@prueba.local", org), ("PRODUCTOR", "otro@prueba.local", otra)):
            usuario = Usuario(organizacion_id=o.id, nombre=f"Usuario {rol.lower()}", email=correo, password_hash=hash_password("prueba123"), rol=rol, activo=1)
            db.add(usuario)
            db.flush()
            self.u[correo] = usuario.id
        granja = Granja(nombre="Granja Santa Rosa", ubicacion="Juliaca", departamento="Puno", provincia="San Román", distrito="Juliaca",
                        altitud_m=3825, organizacion_id=org.id)
        ajena = Granja(nombre="Granja ajena", ubicacion="Lima", organizacion_id=otra.id)
        db.add_all([granja, ajena])
        db.flush()
        galpon = Galpon(granja_id=granja.id, nombre="Galpón 01", capacidad=5000)
        galpon_ajeno = Galpon(granja_id=ajena.id, nombre="Galpón 01", capacidad=5000)
        db.add_all([galpon, galpon_ajeno])
        db.flush()
        hoy = date.today()
        anterior = Lote(galpon_id=galpon.id, linea="Ross 308", fecha_ingreso=hoy - timedelta(days=90), poblacion_inicial=4000, estado="CERRADO",
                        fecha_cierre=hoy - timedelta(days=48), precio_pollito=1.8)
        activo = Lote(galpon_id=galpon.id, linea="Cobb 500", fecha_ingreso=hoy - timedelta(days=20), poblacion_inicial=4500, cantidad_recibida=4520,
                      descarte_llegada=20, proveedor="Incubadora San Fernando", guia="T001-4581", sexo="MIXTO", precio_pollito=2.0)
        ajeno = Lote(galpon_id=galpon_ajeno.id, linea="Ross 308", fecha_ingreso=hoy - timedelta(days=10), poblacion_inicial=1000, precio_pollito=2.0)
        db.add_all([anterior, activo, ajeno])
        db.flush()
        pro = self.u["pro@prueba.local"]
        for d in range(1, 20):
            db.add(RegistroDiario(lote_id=activo.id, usuario_id=pro, fecha=activo.fecha_ingreso + timedelta(days=d), mortalidad=3, descartadas=1 if d == 4 else 0,
                                  alimento_kg=100 + d * 10, agua_l=200 + d * 20, peso_muestra_g=42 + d * 40))
        db.add(LecturaAmbiental(galpon_id=galpon.id, fecha_hora=datetime.combine(activo.fecha_ingreso + timedelta(days=1), datetime.min.time()) + timedelta(hours=6),
                                temperatura=29.5, humedad=60))
        db.add(LecturaAmbiental(galpon_id=galpon.id, fecha_hora=datetime.combine(activo.fecha_ingreso + timedelta(days=1), datetime.min.time()) + timedelta(hours=14),
                                temperatura=33.0, humedad=50))
        trat = Tratamiento(lote_id=activo.id, medicamento="Enrofloxacina 10 %", dosis="1 ml/L", via="Agua de bebida", fecha_inicio=hoy - timedelta(days=6),
                           dias_tratamiento=5, dias_carencia=10, estado="VALIDADA", diagnostico="Colibacilosis")
        db.add(trat)
        ingreso = IngresoMedicamento(organizacion_id=org.id, medicamento="Enrofloxacina 10 %", lote_fabricante="L2309", vencimiento=hoy + timedelta(days=300),
                                     cantidad=10, unidad="L", registro_senasa="F.05.20.N.0123", fecha_ingreso=hoy - timedelta(days=8), usuario_id=pro,
                                     creado_en=datetime.now())
        db.add(ingreso)
        db.flush()
        db.add(SalidaMedicamento(ingreso_id=ingreso.id, fecha=hoy - timedelta(days=6), cantidad=2, tratamiento_id=trat.id, motivo="", usuario_id=pro,
                                 creado_en=datetime.now()))
        bodega = Bodega(granja_id=granja.id, nombre="Bodega principal", creada_en=datetime.now())
        db.add(bodega)
        db.flush()
        self.ingreso_alimento = MovimientoBodega(bodega_id=bodega.id, tipo="INGRESO", fecha=hoy, fase="Inicio", kg=2000, costo_total=4130, proveedor="Molino Andino",
                                                 guia="G-77", usuario_id=pro, creada_en=datetime.now())
        db.add(self.ingreso_alimento)
        self.gasto = GastoLote(lote_id=activo.id, fecha=hoy, categoria="CALEFACCION", monto=354, detalle="Gas", usuario_id=pro, creada_en=datetime.now())
        db.add(self.gasto)
        self.cierre = CierreLote(lote_id=anterior.id, fecha_cierre=hoy - timedelta(days=48), aves_vendidas=3900, peso_total_kg=11000, precio_venta_kg=6.2,
                                 ingreso_total=68200, costo_pollitos=7200, costo_alimento=40000, costo_sanidad=900, otros_costos=2000, total_costos=50100,
                                 margen=18100, observaciones="", cerrado_por=pro, created_at=datetime.now())
        db.add(self.cierre)
        db.commit()
        self.activo, self.anterior, self.ajeno, self.granja = activo.id, anterior.id, ajeno.id, granja.id
        self.ids = {"alimento": self.ingreso_alimento.id, "gasto": self.gasto.id, "venta": self.cierre.id}
        db.close()
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def h(self, correo):
        token = self.client.post("/api/auth/login", json={"email": correo, "password": "prueba123"}).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    # ------------------------------------------------------------------ SENASA

    def test_registro_senasa_de_la_granja(self):
        pro = self.h("pro@prueba.local")
        cuerpo = {"nombre": "Granja Santa Rosa", "departamento": "Puno", "provincia": "San Román", "distrito": "Juliaca"}
        r = self.client.put(f"/api/granjas/{self.granja}", json={**cuerpo, "registro_senasa": "  rg-0451 /2024 "}, headers=pro)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["registro_senasa"], "RG-0451 /2024")
        malo = self.client.put(f"/api/granjas/{self.granja}", json={**cuerpo, "registro_senasa": "<script>"}, headers=pro)
        self.assertEqual(malo.status_code, 400)
        vacio = self.client.put(f"/api/granjas/{self.granja}", json=cuerpo, headers=pro)
        self.assertIsNone(vacio.json()["registro_senasa"])

    def test_registro_sanitario_del_lote(self):
        db = self.Session()
        db.get(Granja, self.granja).registro_senasa = "RG-0451"
        db.commit()
        db.close()
        vet = self.h("vet@prueba.local")
        pdf = self.client.get(f"/api/lotes/{self.activo}/senasa.pdf", headers=vet)
        self.assertEqual(pdf.status_code, 200, pdf.text[:300])
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        excel = self.client.get(f"/api/lotes/{self.activo}/senasa.xlsx", headers=vet)
        self.assertEqual(excel.status_code, 200, excel.text[:300])
        libro = load_workbook(BytesIO(excel.content))
        self.assertIn("Avisos a SENASA", libro.sheetnames)
        ficha = {f[0]: f[1] for f in libro["Establecimiento y lote"].iter_rows(min_row=2, values_only=True)}
        self.assertEqual(ficha["Registro SENASA de la granja"], "RG-0451")
        self.assertEqual(ficha["Guía de remisión"], "T001-4581")
        self.assertIn("Vacío sanitario: 28 días", ficha["Vacío sanitario"])
        self.assertNotIn("Margen", str(ficha))
        diarios = list(libro["Registros diarios"].iter_rows(min_row=2, values_only=True))
        self.assertEqual(len(diarios), 19)
        self.assertEqual(diarios[0][6:9], (29.5, 33.0, 55))  # T° mín, T° máx y humedad del día
        trat = list(libro["Tratamientos"].iter_rows(min_row=2, values_only=True))[0]
        self.assertEqual(trat[1:3], ("F.05.20.N.0123", "L2309"))
        self.assertEqual(trat[9], "Vigente")
        # El operario no lo descarga; otra empresa no ve el lote.
        self.assertEqual(self.client.get(f"/api/lotes/{self.activo}/senasa.pdf", headers=self.h("ope@prueba.local")).status_code, 403)
        self.assertEqual(self.client.get(f"/api/lotes/{self.activo}/senasa.pdf", headers=self.h("otro@prueba.local")).status_code, 404)

    def _resultado(self, tipo, prueba, resultado=None, titulos=None):
        vet = self.h("vet@prueba.local")
        hoy = date.today().isoformat()
        lista = self.client.post(f"/api/lotes/{self.activo}/laboratorio", headers=vet,
                                 json={"tipo": tipo, "prueba": prueba, "fecha_toma": hoy, "muestras": 10}).json()
        muestra = lista["muestras"][0]["id"]
        cuerpo = {"fecha_resultado": hoy, "interpretacion": "Resultado del laboratorio oficial."}
        cuerpo.update({"resultado": resultado} if resultado else {"titulos": titulos})
        r = self.client.post(f"/api/laboratorio/{muestra}/resultado", headers=vet, json=cuerpo)
        self.assertEqual(r.status_code, 200, r.text)
        db = self.Session()
        alertas = db.query(Alerta).filter(Alerta.lote_id == self.activo).order_by(Alerta.id).all()
        db.close()
        return alertas

    def test_newcastle_positivo_pide_notificar_a_senasa(self):
        alertas = self._resultado("PCR", "Newcastle", "POSITIVO")
        self.assertEqual(len(alertas), 1)
        self.assertTrue(alertas[0].mensaje.startswith("Notificar a SENASA"))
        self.assertIn("la enfermedad de Newcastle", alertas[0].mensaje)
        self.assertEqual(alertas[0].requiere_veterinario, 1)
        libro = load_workbook(BytesIO(self.client.get(f"/api/lotes/{self.activo}/senasa.xlsx", headers=self.h("pro@prueba.local")).content))
        self.assertEqual(len(list(libro["Avisos a SENASA"].iter_rows(min_row=2))), 1)

    def test_influenza_positiva_pide_notificar(self):
        alertas = self._resultado("PCR", "Influenza aviar", "POSITIVO")
        self.assertIn("la influenza aviar", alertas[0].mensaje)

    def test_otros_positivos_y_la_serologia_no_avisan_a_senasa(self):
        alertas = self._resultado("PCR", "Gumboro (IBDV)", "POSITIVO")
        self.assertTrue(alertas[0].mensaje.startswith("Laboratorio:"))
        alertas = self._resultado("SEROLOGIA", "ELISA Newcastle", titulos=[4000, 5200, 6100])
        self.assertEqual(len(alertas), 1)  # la serología de un lote vacunado no genera aviso
        alertas = self._resultado("PCR", "Newcastle", "NEGATIVO")
        self.assertEqual(len(alertas), 1)

    # ------------------------------------------------------------------ SUNAT

    def test_ruc_valido(self):
        self.assertTrue(ruc_valido(RUC_EMPRESA))
        self.assertTrue(ruc_valido(RUC_PROVEEDOR))
        self.assertFalse(ruc_valido("20131312954"))  # dígito verificador equivocado
        self.assertFalse(ruc_valido("30131312955"))  # prefijo que no existe
        self.assertFalse(ruc_valido("2013131295"))

    def test_ruc_de_la_empresa(self):
        pro = self.h("pro@prueba.local")
        self.assertEqual(self.client.put("/api/organizacion/ruc", json={"ruc": "20131312954"}, headers=pro).status_code, 400)
        self.assertEqual(self.client.put("/api/organizacion/ruc", json={"ruc": RUC_EMPRESA}, headers=pro).json()["ruc"], RUC_EMPRESA)
        self.assertEqual(self.client.get("/api/resumen", headers=pro).json()["organizacion"]["ruc"], RUC_EMPRESA)
        self.assertEqual(self.client.put("/api/organizacion/ruc", json={"ruc": RUC_EMPRESA}, headers=self.h("vet@prueba.local")).status_code, 403)

    def test_operaciones_del_mes(self):
        pro = self.h("pro@prueba.local")
        mes = date.today().strftime("%Y-%m")
        datos = self.client.get(f"/api/sunat?mes={mes}", headers=pro).json()
        origenes = sorted(o["origen"] for o in datos["compras"])
        self.assertIn("ALIMENTO", origenes)
        self.assertIn("GASTO", origenes)
        self.assertNotIn(self.ajeno, [o["origen_id"] for o in datos["compras"] if o["origen"] == "POLLITOS"])
        self.assertTrue(all(o["comprobante"] is None for o in datos["compras"]))
        self.assertEqual(self.client.get("/api/sunat?mes=2026-13", headers=pro).status_code, 400)
        self.assertEqual(self.client.get("/api/sunat", headers=self.h("vet@prueba.local")).status_code, 403)

    def comprobante(self, **cambios):
        cuerpo = {"origen": "ALIMENTO", "origen_id": self.ids["alimento"], "tipo": "01", "serie": "f001", "numero": "000123",
                  "fecha_emision": date.today().isoformat(), "doc_numero": RUC_PROVEEDOR, "razon_social": "Molino Andino S.A.C.", "igv": "GRAVADO"}
        cuerpo.update(cambios)
        return self.client.put("/api/sunat/comprobantes", json=cuerpo, headers=self.h("pro@prueba.local"))

    def test_validaciones_del_comprobante(self):
        self.assertEqual(self.comprobante(doc_numero="").json()["detail"], "Factura: falta el RUC del proveedor")
        self.assertIn("RUC no es válido", self.comprobante(doc_numero="10467793540").json()["detail"])
        self.assertIn("serie", self.comprobante(serie="F1").json()["detail"])
        self.assertIn("8 dígitos", self.comprobante(numero="123456789").json()["detail"])
        self.assertIn("futura", self.comprobante(fecha_emision=(date.today() + timedelta(days=1)).isoformat()).json()["detail"])
        self.assertEqual(self.comprobante(origen="VENTA", origen_id=self.ids["venta"], tipo="02").json()["detail"], "Una venta se sustenta con factura o boleta")
        self.assertEqual(self.comprobante(origen_id=99999).status_code, 404)
        # Boleta con DNI o sin documento: vale.
        self.assertEqual(self.comprobante(origen="GASTO", origen_id=self.ids["gasto"], tipo="03", serie="B001", doc_numero="45871236",
                                          razon_social="Juan Quispe").status_code, 200)
        # Recibo por honorarios: nunca lleva IGV.
        r = self.comprobante(origen="GASTO", origen_id=self.ids["gasto"], tipo="02", serie="E001", igv="GRAVADO")
        self.assertEqual(r.json()["igv"], "INAFECTO")
        # El mismo comprobante del mismo proveedor no se anota en dos compras.
        self.assertEqual(self.comprobante(serie="E001", numero="123", tipo="02").status_code, 400)

    def test_reporte_del_mes_con_igv(self):
        pro = self.h("pro@prueba.local")
        self.client.put("/api/organizacion/ruc", json={"ruc": RUC_EMPRESA}, headers=pro)
        self.assertEqual(self.comprobante().status_code, 200)  # 4130 gravado → base 3500, IGV 630
        self.assertEqual(self.comprobante(origen="GASTO", origen_id=self.ids["gasto"], tipo="03", serie="B002", numero="9", doc_numero="",
                                          razon_social="", igv="EXONERADO").status_code, 200)
        mes = date.today().strftime("%Y-%m")
        datos = self.client.get(f"/api/sunat?mes={mes}", headers=pro).json()
        alimento = next(o for o in datos["compras"] if o["origen"] == "ALIMENTO")
        self.assertEqual((alimento["base"], alimento["igv"]), (3500.0, 630.0))
        self.assertEqual(alimento["comprobante"]["serie"], "F001")
        self.assertEqual(alimento["comprobante"]["numero"], "123")
        t = datos["totales"]["compras"]
        self.assertEqual((t["base"], t["igv"], t["no_gravado"]), (3500.0, 630.0, 354.0))

        excel = self.client.get(f"/api/sunat/reporte.xlsx?mes={mes}", headers=pro)
        self.assertEqual(excel.status_code, 200)
        libro = load_workbook(BytesIO(excel.content))
        self.assertEqual(libro.sheetnames, ["Resumen", "Compras", "Ventas", "Sin comprobante"])
        resumen = {f[0]: f[1] for f in libro["Resumen"].iter_rows(min_row=2, values_only=True)}
        self.assertEqual(resumen["RUC"], RUC_EMPRESA)
        self.assertEqual(resumen["Compras: IGV"], 630.0)
        compras = list(libro["Compras"].iter_rows(min_row=2, values_only=True))
        factura = next(f for f in compras if f[1] == "01")
        self.assertEqual(factura[3:9], ("F001", "123", "RUC", RUC_PROVEEDOR, "Molino Andino S.A.C.", 3500.0))

    def test_venta_del_cierre_y_borrar_gasto(self):
        venta = self.comprobante(origen="VENTA", origen_id=self.ids["venta"], tipo="01", serie="F001", numero="50", igv="EXONERADO",
                                 fecha_emision=(date.today() - timedelta(days=48)).isoformat())
        self.assertEqual(venta.status_code, 200, venta.text)
        mes = (date.today() - timedelta(days=48)).strftime("%Y-%m")
        datos = self.client.get(f"/api/sunat?mes={mes}", headers=self.h("pro@prueba.local")).json()
        self.assertEqual(datos["totales"]["ventas"]["no_gravado"], 68200.0)
        # Quitar el gasto quita su comprobante.
        self.assertEqual(self.comprobante(origen="GASTO", origen_id=self.ids["gasto"]).status_code, 200)
        self.client.delete(f"/api/gastos/{self.ids['gasto']}", headers=self.h("pro@prueba.local"))
        db = self.Session()
        self.assertEqual(db.query(Comprobante).filter(Comprobante.origen == "GASTO").count(), 0)
        db.close()


if __name__ == "__main__":
    unittest.main()
