"""Causa de las bajas: el personal las envía al veterinario con lo que observó; el veterinario deja la causa probable y
la confirma por las fotos, con laboratorio o con una visita; el lote lleva sus bajas por causa."""
import unittest
from datetime import date

from app.models import Alerta
from tests import test_revision_bajas

LAB = {"tipo": "BACTERIOLOGIA", "prueba": "Cultivo y antibiograma (E. coli)", "laboratorio": "Laboratorio regional", "muestras": 5}


class CausaBajasTest(unittest.TestCase):
    # Lote de 3000 aves: anteayer 0 bajas, ayer 4 (bajo el umbral) y hoy 25 (sobre el umbral, con foto).
    setUp = test_revision_bajas.RevisionBajasTest.setUp
    tearDown = test_revision_bajas.RevisionBajasTest.tearDown
    bajas = test_revision_bajas.RevisionBajasTest.bajas
    revisar = test_revision_bajas.RevisionBajasTest.revisar

    def dias(self):
        hoy, ayer = self.bajas()["dias"]
        return hoy["registro_id"], ayer["registro_id"]

    def enviar(self, registro_id, quien="ope", **datos):
        return self.client.post(f"/api/registros/{registro_id}/envio-bajas", headers=self.h[quien], json=datos)

    def confirmar(self, registro_id, quien="vet", **datos):
        return self.client.post(f"/api/registros/{registro_id}/revision/confirmar", headers=self.h[quien],
                                json={"causa": "Colibacilosis u otra infección bacteriana", "detalle": "Cultivo positivo a E. coli.", **datos})

    def test_el_personal_envia_las_bajas_con_lo_que_observo(self):
        _, ayer = self.dias()
        self.assertIn("Marca lo que viste", self.enviar(ayer).json()["detail"])
        self.assertIn("de la lista", self.enviar(ayer, signos=["Tos rara"]).json()["detail"])
        self.assertEqual(self.enviar(ayer, "vet", observacion="Muchas con abdomen hinchado").status_code, 403)
        PNG = test_revision_bajas.PNG
        foto = self.client.post("/api/adjuntos/temporales", headers=self.h["ope"], data={"seccion": "BAJAS"},
                                files={"archivo": ("abdomen.png", PNG, "image/png")}).json()["id"]
        r = self.enviar(ayer, signos=["Abdomen hinchado o con líquido", "Cresta o patas moradas"], observacion="Del lado de la puerta", adjuntos=[foto])
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("ya se enviaron", self.enviar(ayer, observacion="otra vez").json()["detail"])

        lista = self.bajas()
        self.assertEqual((lista["pendientes"], lista["normales_sin_revisar"]), (2, 0), "el día enviado ya le toca al veterinario")
        dia = lista["dias"][1]
        self.assertTrue(dia["por_revisar"])
        self.assertEqual(dia["envio"]["signos"], ["Abdomen hinchado o con líquido", "Cresta o patas moradas"])
        self.assertEqual(dia["envio"]["usuario"], "Operario")
        self.assertEqual([f["nombre"] for f in dia["fotos"]], ["abdomen.png"])
        self.assertEqual(self.client.post(f"/api/lotes/{self.lote}/bajas/normales", headers=self.h["vet"]).json()["revisados"], 0,
                         "un día enviado no se da por normal en conjunto")
        bandeja = self.client.get("/api/veterinario/bandeja", headers=self.h["vet"]).json()["lotes"][0]["pendientes"]
        self.assertEqual(bandeja["bajas"], 2)

        db = self.Session()
        alerta = db.query(Alerta).filter(Alerta.mensaje.startswith("Bajas enviadas")).one()
        self.assertEqual(alerta.requiere_veterinario, 1)
        self.assertIn("Abdomen hinchado", alerta.mensaje)
        db.close()
        # Con el dictamen, el aviso del envío queda atendido; por las fotos, la causa queda confirmada en el acto.
        self.assertEqual(self.revisar(ayer, dictamen="NORMAL", causa="Síndrome ascítico (mal de altura)").status_code, 200)
        revision = self.bajas()["dias"][1]["revision"]
        self.assertEqual((revision["metodo"], revision["estado_causa"], revision["causa_confirmada"]),
                         ("FOTOS", "CONFIRMADA", "Síndrome ascítico (mal de altura)"))
        db = self.Session()
        self.assertEqual(db.query(Alerta).filter(Alerta.mensaje.startswith("Bajas enviadas")).one().estado, "ATENDIDA")
        db.close()
        self.assertIn("ya evaluó", self.enviar(ayer, observacion="Se me olvidó algo").json()["detail"])

    def test_causa_confirmada_con_laboratorio(self):
        hoy, _ = self.dias()
        self.assertIn("qué muestra", self.revisar(hoy, dictamen="NORMAL", metodo="LABORATORIO").json()["detail"])
        r = self.revisar(hoy, dictamen="NORMAL", metodo="LABORATORIO", muestra=LAB)
        self.assertEqual(r.status_code, 200, r.text)
        revision = self.bajas()["dias"][0]["revision"]
        self.assertEqual((revision["estado_causa"], revision["causa_confirmada"], revision["muestra"]["estado"]), ("PROBABLE", None, "ENVIADA"))
        self.assertFalse(revision["lista_para_confirmar"])
        muestra = self.client.get(f"/api/lotes/{self.lote}/laboratorio", headers=self.h["vet"]).json()["muestras"][0]
        self.assertIn("Bajas del", muestra["motivo"], "la muestra queda en Laboratorio, unida a ese día")
        self.assertIn("resultado del laboratorio", self.confirmar(hoy).json()["detail"])

        self.client.post(f"/api/laboratorio/{muestra['id']}/resultado", headers=self.h["vet"], json={
            "fecha_resultado": date.today().isoformat(), "resultado": "POSITIVO", "detalle": "E. coli", "interpretacion": "Colibacilosis."})
        self.assertTrue(self.bajas()["dias"][0]["revision"]["lista_para_confirmar"])
        bandeja = self.client.get("/api/veterinario/bandeja", headers=self.h["vet"]).json()["lotes"][0]["pendientes"]
        self.assertEqual(bandeja["causas_por_confirmar"], 1)
        self.assertEqual(self.confirmar(hoy, "prod").status_code, 403)
        self.assertEqual(self.confirmar(hoy).status_code, 200)
        revision = self.bajas()["dias"][0]["revision"]
        self.assertEqual(revision["causa"], "Muerte súbita", "la probable se conserva")
        self.assertEqual((revision["estado_causa"], revision["causa_confirmada"], revision["confirmada_por"]),
                         ("CONFIRMADA", "Colibacilosis u otra infección bacteriana", "Veterinario"))
        self.assertIn("ya está confirmada", self.confirmar(hoy).json()["detail"])
        db = self.Session()
        aviso = db.query(Alerta).filter(Alerta.mensaje.startswith("Causa confirmada (laboratorio)")).one()
        self.assertEqual(aviso.requiere_veterinario, 0, "le llega al productor")
        db.close()

    def test_causa_confirmada_con_la_visita(self):
        hoy, _ = self.dias()
        r = self.revisar(hoy, dictamen="VISITA", fecha_visita=date.today().isoformat())
        self.assertEqual(r.status_code, 200, r.text)
        revision = self.bajas()["dias"][0]["revision"]
        self.assertEqual((revision["metodo"], revision["estado_causa"], revision["visita"]["estado"]), ("VISITA", "PROBABLE", "PROGRAMADA"))
        self.assertIn("informe de la visita", self.confirmar(hoy).json()["detail"])
        r = self.client.post(f"/api/visitas/{revision['visita']['id']}/resultados", headers=self.h["vet"], json={
            "fecha": date.today().isoformat(), "estado_lote": "ENFERMO", "aves_muestra": 10, "recomendaciones": "Mejorar la ventilación."})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.confirmar(hoy, causa="Síndrome ascítico (mal de altura)", detalle="Necropsia: ascitis en 6 de 10 aves.").status_code, 200)
        self.assertEqual(self.bajas()["dias"][0]["revision"]["causa_confirmada"], "Síndrome ascítico (mal de altura)")

    def test_un_metodo_que_no_corresponde(self):
        hoy, _ = self.dias()
        self.assertIn("cómo se confirmará", self.revisar(hoy, dictamen="NORMAL", metodo="VISITA").json()["detail"])

    def test_bajas_por_causa(self):
        hoy, ayer = self.dias()
        self.assertEqual(self.bajas()["por_causa"], {"total": 29, "sin_dictamen": 29, "causas": []})
        self.revisar(ayer, dictamen="NORMAL", causa="Mortalidad esperable para la edad")
        self.revisar(hoy, dictamen="NORMAL", metodo="LABORATORIO", muestra=LAB)
        b = self.client.get(f"/api/lotes/{self.lote}/panel", headers=self.h["prod"]).json()["bajas_por_causa"]
        self.assertEqual(b["sin_dictamen"], 0)
        self.assertEqual([(c["causa"], c["aves"], c["confirmadas"], c["probables"]) for c in b["causas"]],
                         [("Muerte súbita", 25, 0, 25), ("Mortalidad esperable para la edad", 4, 4, 0)])
        self.assertEqual(b["causas"][0]["pct"], 86.2)


if __name__ == "__main__":
    unittest.main()
