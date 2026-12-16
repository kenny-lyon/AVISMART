"""Demostración diaria: en una base vacía crea las cuentas y la campaña del día, una sola vez por día."""
import os
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from sqlalchemy.orm import sessionmaker

from app import demo_diaria
from app.db import Base
from app.models import Lote, RegistroDiario, Usuario
from app.security import verify_password
from tests.motor import motor_prueba


class DemoDiariaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = motor_prueba()
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.parches = [
            patch.dict(os.environ, {"AVISMART_RESPALDOS": self.tmp.name, "AVISMART_ADJUNTOS": os.path.join(self.tmp.name, "adjuntos")}),
            patch("app.demo_diaria.SessionLocal", self.Session),
            patch("app.demo_docente.SessionLocal", self.Session),
        ]
        for p in self.parches:
            p.start()

    def tearDown(self):
        for p in reversed(self.parches):
            p.stop()
        self.engine.dispose()
        self.tmp.cleanup()

    def test_base_vacia_queda_con_la_demo_de_hoy(self):
        self.assertTrue(demo_diaria.preparar_si_falta())
        db = self.Session()
        try:
            for _, email, rol in demo_diaria.CUENTAS:
                u = db.query(Usuario).filter_by(email=email).one()
                self.assertEqual(u.rol, rol)
                self.assertTrue(verify_password("avismart123", u.password_hash))
            hoy = date.today()
            actual = db.query(Lote).filter_by(estado="ACTIVO", linea="Cobb 500").one()
            self.assertEqual(actual.fecha_ingreso, hoy - timedelta(days=40))
            # El registro de hoy queda pendiente para hacerlo en vivo; el de ayer ya está.
            fechas = {r.fecha for r in db.query(RegistroDiario).filter_by(lote_id=actual.id)}
            self.assertNotIn(hoy, fechas)
            self.assertIn(hoy - timedelta(days=1), fechas)
        finally:
            db.close()

    def test_una_sola_vez_por_dia(self):
        self.assertTrue(demo_diaria.preparar_si_falta())
        with patch("app.demo_docente.preparar") as preparar:
            self.assertFalse(demo_diaria.preparar_si_falta())
            preparar.assert_not_called()

    def test_al_dia_siguiente_se_rehace(self):
        self.assertTrue(demo_diaria.preparar_si_falta())
        (demo_diaria.carpeta_respaldos() / ".demo_del_dia").write_text((date.today() - timedelta(days=1)).isoformat())
        with patch("app.demo_docente.preparar") as preparar:
            self.assertTrue(demo_diaria.preparar_si_falta())
            preparar.assert_called_once_with(respaldar=False)

    def test_otro_proceso_la_esta_preparando(self):
        (demo_diaria.carpeta_respaldos() / ".demo_en_curso").write_text("")
        with patch("app.demo_docente.preparar") as preparar:
            self.assertFalse(demo_diaria.preparar_si_falta())
            preparar.assert_not_called()

    def test_apagada_por_defecto(self):
        with patch.dict(os.environ, {"AVISMART_DEMO_DIARIA": ""}), patch("threading.Thread") as hilo:
            demo_diaria.iniciar_programador()
            hilo.assert_not_called()


if __name__ == "__main__":
    unittest.main()
