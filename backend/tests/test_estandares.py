"""Estándares de las líneas: tablas fieles a los manuales y comparación del lote en la misma base que el manual."""
import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from app import estandares
from app.estandares import TABLAS, comparar

INGRESO = date(2026, 1, 1)


def lote_que_sigue_el_manual(linea="Ross 308", hasta=35, desde=0, poblacion=5000, muertes_por_dia=0, pesar_cada=7, sin=()):
    """Un lote que come y pesa exactamente lo del manual (el registro de la edad d anota el día d + 1 del manual)."""
    t = TABLAS[linea]
    registros, vivas = [], poblacion
    for d in range(desde, hasta + 1):
        if d in sin:
            continue
        # Cobb no publica el consumo de la primera semana: se reparte su acumulado al día 7.
        diario = t[d + 1][1] if t[d + 1][1] is not None else t[7][2] / 7
        registros.append(SimpleNamespace(
            fecha=INGRESO + timedelta(days=d), alimento_kg=diario * vivas / 1000, mortalidad=muertes_por_dia,
            peso_muestra_g=t[d][0] if d and d % pesar_cada == 0 else None,
        ))
        vivas -= muertes_por_dia
    lote = SimpleNamespace(linea=linea, fecha_ingreso=INGRESO, poblacion_inicial=poblacion, peso_llegada_g=None)
    return lote, registros


class TablasTest(unittest.TestCase):
    def test_cuatro_lineas_completas_del_dia_0_al_56(self):
        self.assertEqual(set(TABLAS), {"Ross 308", "Cobb 500", "Arbor Acres", "Hubbard"})
        for linea, t in TABLAS.items():
            self.assertEqual(len(t), 57, linea)
            self.assertIn(linea, estandares.FUENTES)

    def test_valores_de_los_manuales(self):
        # Día 42 (peso, consumo diario, acumulado, FCR) tal como figura en cada PDF.
        self.assertEqual(TABLAS["Ross 308"][42], (2998, 207, 4586, 1.531))
        self.assertEqual(TABLAS["Cobb 500"][42], (3278, 220, 5100, 1.555))
        self.assertEqual(TABLAS["Arbor Acres"][42], (2981, 206, 4612, 1.548))
        self.assertEqual(TABLAS["Hubbard"][42][:3], (3028, 208, 4666))
        self.assertEqual(TABLAS["Ross 308"][7], (213, 35, 166, 0.78))
        self.assertEqual(TABLAS["Cobb 500"][56], (4641, 262, 8549, 1.842))

    def test_cada_tabla_es_coherente(self):
        for linea, t in TABLAS.items():
            for d in range(1, 57):
                peso, diario, acum, fcr = t[d]
                self.assertGreater(peso, t[d - 1][0], f"{linea} día {d}: el peso crece")
                if diario is not None and acum is not None and t[d - 1][2] is not None:
                    self.assertLessEqual(abs(t[d - 1][2] + diario - acum), 2, f"{linea} día {d}: acumulado = anterior + diario")
                if acum and fcr:
                    self.assertAlmostEqual(acum / peso, fcr, delta=fcr * (0.04 if d < 7 else 0.01), msg=f"{linea} día {d}: FCR = acumulado / peso")

    def test_cobb_no_publica_consumo_la_primera_semana(self):
        self.assertIsNone(TABLAS["Cobb 500"][3][1])
        self.assertIsNone(estandares.consumo("Cobb 500", 1, 10))
        self.assertEqual(estandares.consumo("Cobb 500", 0, 41), 5100)


class CompararTest(unittest.TestCase):
    def filas(self, lote, registros):
        e = comparar(lote, registros)
        self.assertTrue(e["disponible"])
        return {f["clave"]: f for f in e["filas"]}, e

    def test_un_lote_igual_al_manual_queda_en_cero(self):
        filas, e = self.filas(*lote_que_sigue_el_manual("Ross 308", hasta=35))
        self.assertEqual(set(filas), {"peso", "ganancia", "consumo_diario", "consumo_acumulado", "fcr"})
        for f in filas.values():
            self.assertAlmostEqual(f["diferencia_pct"], 0, delta=0.2, msg=f["clave"])
        self.assertEqual(filas["fcr"]["estandar"], TABLAS["Ross 308"][35][3], "la conversión del manual al día del pesaje")
        self.assertEqual(filas["peso"]["detalle"], "pesaje del día 35")
        self.assertEqual(e["avisos"], [])

    def test_la_mortalidad_no_castiga_la_conversion_del_manual(self):
        # El manual cuenta el consumo por ave viva: un lote con bajas que come lo del manual sigue en cero.
        filas, _ = self.filas(*lote_que_sigue_el_manual("Arbor Acres", hasta=28, muertes_por_dia=10))
        self.assertAlmostEqual(filas["fcr"]["diferencia_pct"], 0, delta=0.2)
        self.assertAlmostEqual(filas["consumo_acumulado"]["diferencia_pct"], 0, delta=0.2)

    def test_un_lote_atrasado_se_ve_por_debajo(self):
        lote, registros = lote_que_sigue_el_manual("Hubbard", hasta=28)
        for r in registros:
            if r.peso_muestra_g:
                r.peso_muestra_g *= 0.9
        filas, _ = self.filas(lote, registros)
        self.assertAlmostEqual(filas["peso"]["diferencia_pct"], -10, delta=0.1)
        self.assertGreater(filas["fcr"]["diferencia_pct"], 10, "mismo alimento para menos peso: peor conversión")
        self.assertEqual(filas["fcr"]["mejor"], "bajo")
        self.assertIsNone(filas["consumo_diario"]["mejor"])

    def test_con_dias_sin_registro_no_compara_acumulados(self):
        filas, e = self.filas(*lote_que_sigue_el_manual("Ross 308", hasta=21, sin=(9,)))
        self.assertNotIn("consumo_acumulado", filas)
        self.assertNotIn("fcr", filas)
        self.assertIn("peso", filas)
        self.assertIn("día 9", e["avisos"][0])

    def test_cobb_desde_el_dia_1_compara_desde_el_ingreso(self):
        filas, _ = self.filas(*lote_que_sigue_el_manual("Cobb 500", desde=1, hasta=28))
        self.assertIn("fcr", filas, "sin el día 1 publicado, desde el día 14 se compara con el acumulado desde el ingreso")
        self.assertLess(abs(filas["fcr"]["diferencia_pct"]), 2)
        self.assertEqual(filas["consumo_acumulado"]["detalle"], "del día 1 al 28")

    def test_linea_sin_tabla(self):
        lote, registros = lote_que_sigue_el_manual("Ross 308", hasta=14)
        lote.linea = "Criollo"
        e = comparar(lote, registros)
        self.assertFalse(e["disponible"])
        self.assertIn("Criollo", e["motivo"])

    def test_nombres_antiguos_de_la_linea(self):
        lote, registros = lote_que_sigue_el_manual("Ross 308", hasta=14)
        lote.linea = "Ross"
        self.assertEqual(comparar(lote, registros)["linea"], "Ross 308")

    def test_sin_registros(self):
        lote, _ = lote_que_sigue_el_manual("Ross 308", hasta=0)
        self.assertEqual(comparar(lote, [])["filas"], [])


if __name__ == "__main__":
    unittest.main()
