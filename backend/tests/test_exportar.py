"""Exportar en cualquier momento: reporte del lote en curso, CSV de registros y Excel de toda la organización."""
import csv
import unittest
from datetime import date, datetime, timedelta
from io import BytesIO, StringIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.main import app
from app.models import (
    CierreLote, Galpon, Granja, Lote, MuestraLaboratorio, Organizacion, RegistroDiario, RevisionBajas, Tratamiento,
    Usuario, Vacunacion,
)
from app.security import hash_password
from tests.motor import motor_prueba


class ExportarTest(unittest.TestCase):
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
        usuarios = {}
        for rol, correo, organizacion in (("PRODUCTOR", "pro@prueba.local", org), ("VETERINARIO", "vet@prueba.local", org),
                                          ("OPERARIO", "ope@prueba.local", org), ("PRODUCTOR", "otro@prueba.local", otra)):
            u = Usuario(organizacion_id=organizacion.id, nombre=f"Usuario {rol.lower()}", email=correo,
                        password_hash=hash_password("prueba123"), rol=rol, activo=1)
            db.add(u)
            db.flush()
            usuarios[correo] = u
        granja = Granja(nombre="Granja Ñuñoa", ubicacion="Puno", organizacion_id=org.id)
        ajena = Granja(nombre="Granja ajena", ubicacion="Juliaca", organizacion_id=otra.id)
        db.add_all([granja, ajena])
        db.flush()
        galpon = Galpon(granja_id=granja.id, nombre="Galpón 1", capacidad=1000)
        galpon_ajeno = Galpon(granja_id=ajena.id, nombre="Galpón ajeno", capacidad=1000)
        db.add_all([galpon, galpon_ajeno])
        db.flush()
        hoy = date.today()
        activo = Lote(galpon_id=galpon.id, linea="Cobb 500", fecha_ingreso=hoy - timedelta(days=12), poblacion_inicial=500, estado="ACTIVO")
        cerrado = Lote(galpon_id=galpon.id, linea="Cobb 500", fecha_ingreso=hoy - timedelta(days=80), poblacion_inicial=400,
                       estado="CERRADO", fecha_cierre=hoy - timedelta(days=38))
        lote_ajeno = Lote(galpon_id=galpon_ajeno.id, linea="Ross 308", fecha_ingreso=hoy - timedelta(days=5), poblacion_inicial=300, estado="ACTIVO")
        db.add_all([activo, cerrado, lote_ajeno])
        db.flush()
        pro = usuarios["pro@prueba.local"]
        for d in range(1, 12):
            db.add(RegistroDiario(lote_id=activo.id, usuario_id=pro.id, fecha=activo.fecha_ingreso + timedelta(days=d),
                                  mortalidad=4 if d == 5 else 1, alimento_kg=10 + d, agua_l=20 + d, peso_muestra_g=42 + d * 30,
                                  fase_alimento="Inicio"))
        db.add(RegistroDiario(lote_id=cerrado.id, usuario_id=pro.id, fecha=cerrado.fecha_ingreso + timedelta(days=1),
                              mortalidad=2, alimento_kg=8, agua_l=15, peso_muestra_g=60))
        db.flush()
        registro_5 = db.query(RegistroDiario).filter(RegistroDiario.lote_id == activo.id, RegistroDiario.mortalidad == 4).first()
        vet = usuarios["vet@prueba.local"]
        db.add(RevisionBajas(registro_id=registro_5.id, lote_id=activo.id, veterinario_id=vet.id, dictamen="VISITA",
                             causa="Amontonamiento por frío", creada_en=datetime.now(), metodo="FOTOS", estado_causa="CONFIRMADA"))
        db.add(Vacunacion(lote_id=activo.id, nombre="Newcastle + Bronquitis", fecha_programada=activo.fecha_ingreso + timedelta(days=7)))
        db.add(Tratamiento(lote_id=activo.id, medicamento="Enrofloxacina", dosis="10 mg/kg", via="Agua de bebida",
                           fecha_inicio=hoy - timedelta(days=2), dias_tratamiento=3, dias_carencia=7, estado="VALIDADA", diagnostico="CRD"))
        db.add(MuestraLaboratorio(lote_id=activo.id, tipo="SEROLOGIA", prueba="ELISA Newcastle", fecha_toma=hoy - timedelta(days=1),
                                  muestras=20, veterinario_id=vet.id, creada_en=datetime.now()))
        db.add(CierreLote(lote_id=cerrado.id, fecha_cierre=hoy - timedelta(days=38), aves_vendidas=390, peso_total_kg=1050,
                          precio_venta_kg=8, ingreso_total=8400, costo_pollitos=1000, costo_alimento=4500, costo_sanidad=200,
                          otros_costos=300, total_costos=6000, margen=2400, observaciones="", cerrado_por=pro.id, created_at=datetime.now()))
        db.commit()
        self.activo, self.cerrado, self.ajeno = activo.id, cerrado.id, lote_ajeno.id
        db.close()
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def h(self, correo):
        token = self.client.post("/api/auth/login", json={"email": correo, "password": "prueba123"}).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def test_reporte_del_lote_en_curso_sin_parte_economica(self):
        pro = self.h("pro@prueba.local")
        pdf = self.client.get(f"/api/lotes/{self.activo}/reporte.pdf", headers=pro)
        self.assertEqual(pdf.status_code, 200, pdf.text[:300])
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        excel = self.client.get(f"/api/lotes/{self.activo}/reporte.xlsx", headers=pro)
        self.assertEqual(excel.status_code, 200, excel.text[:300])
        libro = load_workbook(BytesIO(excel.content))
        self.assertEqual(libro.sheetnames[0], "Avance")
        self.assertNotIn("Cierre", libro.sheetnames)
        etiquetas = [fila[0].value for fila in libro["Avance"].iter_rows()]
        self.assertIn("Aves vivas", etiquetas)
        self.assertIn("FCR últimos 7 días", etiquetas)
        self.assertNotIn("Margen", etiquetas)
        self.assertIn("Bajas por causa", libro.sheetnames)
        self.assertEqual(libro["Registros diarios"].max_row, 12)  # encabezado + 11 días

    def test_reporte_de_lote_cerrado_sigue_igual(self):
        excel = self.client.get(f"/api/lotes/{self.cerrado}/reporte.xlsx", headers=self.h("pro@prueba.local"))
        libro = load_workbook(BytesIO(excel.content))
        self.assertEqual(libro.sheetnames[0], "Cierre")
        self.assertIn("Margen", [fila[0].value for fila in libro["Cierre"].iter_rows()])

    def test_csv_de_registros(self):
        respuesta = self.client.get(f"/api/lotes/{self.activo}/registros.csv", headers=self.h("vet@prueba.local"))
        self.assertEqual(respuesta.status_code, 200, respuesta.text[:300])
        self.assertIn("text/csv", respuesta.headers["content-type"])
        self.assertTrue(respuesta.content.startswith("﻿".encode("utf-8")))  # Excel reconoce el UTF-8
        filas = list(csv.reader(StringIO(respuesta.content.decode("utf-8-sig"))))
        self.assertEqual(filas[0][:3], ["Fecha", "Día de vida", "Mortalidad"])
        self.assertEqual(len(filas), 12)
        self.assertEqual(filas[1][1], "1")
        self.assertEqual(filas[1][5], "Inicio")
        # Un lote cerrado también se exporta; uno de otra organización no.
        self.assertEqual(self.client.get(f"/api/lotes/{self.cerrado}/registros.csv", headers=self.h("pro@prueba.local")).status_code, 200)
        self.assertEqual(self.client.get(f"/api/lotes/{self.ajeno}/registros.csv", headers=self.h("pro@prueba.local")).status_code, 404)
        self.assertEqual(self.client.get(f"/api/lotes/{self.activo}/registros.csv", headers=self.h("ope@prueba.local")).status_code, 403)

    def test_excel_de_toda_la_organizacion(self):
        respuesta = self.client.get("/api/organizacion/exportar.xlsx", headers=self.h("pro@prueba.local"))
        self.assertEqual(respuesta.status_code, 200, respuesta.text[:300])
        libro = load_workbook(BytesIO(respuesta.content))
        self.assertEqual(libro.sheetnames, ["Lotes", "Registros diarios", "Bajas por causa", "Revisión de bajas", "Sanidad", "Laboratorio"])
        lotes = list(libro["Lotes"].iter_rows(values_only=True))
        self.assertIn("Margen S/", lotes[0])
        self.assertEqual(sorted(f[0] for f in lotes[1:]), sorted([self.activo, self.cerrado]))  # sin el lote de otra organización
        cerrado = next(f for f in lotes[1:] if f[0] == self.cerrado)
        self.assertEqual(cerrado[4], "Cerrado")
        self.assertEqual(cerrado[lotes[0].index("Margen S/")], 2400)
        self.assertEqual(libro["Registros diarios"].max_row, 13)  # encabezado + 11 + 1
        causas = [f[3] for f in libro["Bajas por causa"].iter_rows(min_row=2, values_only=True)]
        self.assertIn("Amontonamiento por frío", causas)
        revision = list(libro["Revisión de bajas"].iter_rows(min_row=2, values_only=True))
        self.assertEqual(len(revision), 1)
        self.assertEqual(revision[0][6], "Requiere visita")
        sanidad = [f[3] for f in libro["Sanidad"].iter_rows(min_row=2, values_only=True)]
        self.assertEqual(sorted(sanidad), ["Tratamiento", "Vacuna"])
        laboratorio = list(libro["Laboratorio"].iter_rows(min_row=2, values_only=True))
        self.assertEqual(laboratorio[0][4], "ELISA Newcastle")

    def test_el_veterinario_exporta_sin_el_resultado_economico(self):
        respuesta = self.client.get("/api/organizacion/exportar.xlsx", headers=self.h("vet@prueba.local"))
        self.assertEqual(respuesta.status_code, 200)
        encabezado = next(load_workbook(BytesIO(respuesta.content))["Lotes"].iter_rows(values_only=True))
        self.assertNotIn("Margen S/", encabezado)
        self.assertNotIn("Ingreso S/", encabezado)
        self.assertEqual(self.client.get("/api/organizacion/exportar.xlsx", headers=self.h("ope@prueba.local")).status_code, 403)


if __name__ == "__main__":
    unittest.main()
