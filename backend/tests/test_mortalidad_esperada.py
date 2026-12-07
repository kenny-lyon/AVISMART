"""Mortalidad esperada vs. real por edad: promedio de los lotes cerrados de la granja o, sin ellos, la meta del veterinario."""
import unittest
from datetime import date, timedelta

from app.models import Galpon, Granja, Lote, RegistroDiario, Usuario
from app.mortalidad import esperada_meta
from tests import test_datos_ia


class MortalidadEsperadaTest(unittest.TestCase):
    # Lote Cobb 500 de 3000 aves en el día 20, saca al día 42 (productor y veterinario).
    setUp = test_datos_ia.DatosIaTest.setUp
    tearDown = test_datos_ia.DatosIaTest.tearDown
    registrar = test_datos_ia.DatosIaTest.registrar

    def comparacion(self):
        return self.client.get(f"/api/lotes/{self.lote}/panel", headers=self.h["prod"]).json()["mortalidad"]

    def lote_cerrado(self, bajas: dict[int, int], dias=10, otra_granja=False, poblacion=1000):
        """Lote ya cerrado con esas bajas por día de vida."""
        db = self.Session()
        galpon = db.get(Galpon, self.galpon)
        granja_id = galpon.granja_id
        if otra_granja:
            otra = Granja(nombre="Otra granja", ubicacion="Puno", organizacion_id=galpon.granja.organizacion_id)
            db.add(otra)
            db.flush()
            granja_id = otra.id
        nuevo = Galpon(granja_id=granja_id, nombre=f"Galpón cerrado {len(bajas)}{otra_granja}", capacidad=5000)
        db.add(nuevo)
        db.flush()
        ingreso = date.today() - timedelta(days=100)
        lote = Lote(galpon_id=nuevo.id, linea="Cobb 500", fecha_ingreso=ingreso, poblacion_inicial=poblacion,
                    estado="CERRADO", fecha_cierre=ingreso + timedelta(days=dias))
        db.add(lote)
        db.flush()
        usuario = db.query(Usuario).filter(Usuario.email == "prod@c.pe").one()
        for d in range(1, dias + 1):
            db.add(RegistroDiario(lote_id=lote.id, usuario_id=usuario.id, fecha=ingreso + timedelta(days=d),
                                  mortalidad=bajas.get(d, 0), alimento_kg=10, agua_l=20, peso_muestra_g=100))
        db.commit()
        db.close()

    def test_sin_lotes_cerrados_usa_la_meta_del_veterinario(self):
        self.registrar(dias_atras=13, mortalidad=3)  # día 7
        m = self.comparacion()
        self.assertEqual((m["fuente"], m["dia"], m["meta_pct"]), ("META", 7, 5.0))
        self.assertEqual(m["esperada_pct"], 1.5, "la primera semana se lleva el 30 % de la meta")
        self.assertEqual(m["real_pct"], 0.1)
        self.assertEqual(m["diferencia_pp"], -1.4)

        self.assertEqual(self.client.put("/api/meta-mortalidad", headers=self.h["prod"], json={"meta_pct": 8}).status_code, 403)
        self.assertEqual(self.client.put("/api/meta-mortalidad", headers=self.h["vet"], json={"meta_pct": 20}).status_code, 422)
        self.assertEqual(self.client.put("/api/meta-mortalidad", headers=self.h["vet"], json={"meta_pct": 8}).status_code, 200)
        self.assertEqual(self.comparacion()["esperada_pct"], 2.4)
        self.assertEqual(self.client.get("/api/resumen", headers=self.h["vet"]).json()["meta_mortalidad_pct"], 8)

    def test_con_lotes_cerrados_usa_el_promedio_de_la_granja_a_la_misma_edad(self):
        self.lote_cerrado({3: 20})  # 2 % al día 7
        self.lote_cerrado({5: 40, 6: 0})  # 4 % al día 7
        self.lote_cerrado({2: 500}, otra_granja=True)  # otra granja: no cuenta
        self.registrar(dias_atras=13, mortalidad=3)
        m = self.comparacion()
        self.assertEqual((m["fuente"], m["lotes"], m["esperada_pct"]), ("HISTORIAL", 2, 3.0))
        self.assertIn("2 lote(s) cerrado(s)", m["texto_fuente"])

        # Día 14: los lotes cerrados solo llegaron al día 10 → vuelve a la meta.
        self.registrar(dias_atras=6, mortalidad=3)
        m = self.comparacion()
        self.assertEqual((m["fuente"], m["dia"], m["lotes"]), ("META", 14, 0))
        self.assertAlmostEqual(m["esperada_pct"], esperada_meta(5, 14, 42), places=2)

    def test_las_semanas_suman_la_mortalidad_acumulada(self):
        for atras, bajas in ((18, 9), (11, 4), (4, 6)):  # días 2, 9 y 16
            self.assertEqual(self.registrar(dias_atras=atras, mortalidad=bajas).status_code, 200)
        m = self.comparacion()
        self.assertEqual([s["semana"] for s in m["semanas"]], [1, 2, 3])
        self.assertEqual([s["real_pct"] for s in m["semanas"]], [0.3, 0.13, 0.2])
        self.assertAlmostEqual(sum(s["real_pct"] for s in m["semanas"]), m["real_pct"], places=1)
        self.assertEqual(m["semanas"][-1]["hasta"], 16, "la semana en curso llega al último día registrado")
        self.assertAlmostEqual(sum(s["esperada_pct"] for s in m["semanas"]), m["esperada_pct"], places=1)

    def test_la_meta_se_estira_a_la_edad_de_saca(self):
        self.assertAlmostEqual(esperada_meta(5, 42, 42), 5)
        self.assertAlmostEqual(esperada_meta(5, 49, 49), 5)
        self.assertAlmostEqual(esperada_meta(5, 21, 42), esperada_meta(5, 24.5, 49))
        self.assertGreater(esperada_meta(5, 45, 42), 5, "después de la saca sigue al ritmo de la última semana")


if __name__ == "__main__":
    unittest.main()
