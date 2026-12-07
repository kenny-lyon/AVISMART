"""FCR común y ajustado por mortalidad, al día del último pesaje (con el alimento y las aves de ese día)."""
import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from app.logic import conversion_del_lote, conversion_ultima_semana

INGRESO = date(2026, 1, 1)


def lote_y_registros(bajas: dict[int, int], pesajes: dict[int, float], dias=10, alimento_kg=30.0, poblacion=1000):
    lote = SimpleNamespace(poblacion_inicial=poblacion, fecha_ingreso=INGRESO)
    registros = [SimpleNamespace(fecha=INGRESO + timedelta(days=d), mortalidad=bajas.get(d, 0), alimento_kg=alimento_kg,
                                 peso_muestra_g=pesajes.get(d, 0)) for d in range(1, dias + 1)]
    return lote, registros


class FcrAjustadoTest(unittest.TestCase):
    def test_cuenta_lo_que_habian_ganado_las_aves_muertas(self):
        # 10 bajas el día 5. Peso: 40 g al llegar y 290 g el día 10 → el día 5 se estima en 165 g (ganaron 125 g).
        lote, registros = lote_y_registros({5: 10}, {10: 290})
        c = conversion_del_lote(lote, registros, 40)
        self.assertEqual(c["aves"], 990)
        self.assertAlmostEqual(c["kg_muertas"], 10 * 0.125)
        self.assertAlmostEqual(c["fcr"], 300 / (990 * 0.25))
        self.assertAlmostEqual(c["fcr_ajustado"], 300 / (990 * 0.25 + 1.25))
        self.assertLess(c["fcr_ajustado"], c["fcr"], "ajustado: la mortalidad no empeora la conversión")

    def test_sin_bajas_los_dos_son_iguales(self):
        lote, registros = lote_y_registros({}, {10: 290})
        c = conversion_del_lote(lote, registros, 40)
        self.assertAlmostEqual(c["fcr"], c["fcr_ajustado"])
        self.assertEqual(c["kg_muertas"], 0)

    def test_usa_los_pesajes_intermedios_para_estimar_el_peso_de_cada_baja(self):
        # Pesajes el día 4 (100 g) y el 10 (290 g): una baja el día 4 había ganado 60 g, no lo que diría una recta 0-10.
        lote, registros = lote_y_registros({4: 10}, {4: 100, 10: 290})
        self.assertAlmostEqual(conversion_del_lote(lote, registros, 40)["kg_muertas"], 10 * 0.060)

    def test_todo_se_mide_al_dia_del_ultimo_pesaje(self):
        # Después del pesaje del día 10 mueren 100 aves y se da más alimento: la conversión al pesaje no cambia.
        lote, registros = lote_y_registros({5: 10}, {10: 290}, dias=10)
        antes = conversion_del_lote(lote, registros, 40)
        _, despues = lote_y_registros({5: 10, 12: 100}, {10: 290}, dias=12)
        c = conversion_del_lote(lote, despues, 40)
        self.assertAlmostEqual(c["fcr"], antes["fcr"])
        self.assertAlmostEqual(c["fcr_ajustado"], antes["fcr_ajustado"])
        self.assertEqual(c["aves"], 990, "las aves vivas del día del pesaje")

    def test_fcr_de_la_ultima_semana(self):
        # Pesaje diario: del día 7 (200 g) al 14 (500 g), 30 kg/día y sin bajas → 210 kg ÷ (1000 × 0,3 kg).
        pesajes = {d: 40 + d * 22.857 for d in range(1, 7)} | {7: 200} | {d: 200 + (d - 7) * 42.857 for d in range(8, 14)} | {14: 500}
        lote, registros = lote_y_registros({}, pesajes, dias=14)
        self.assertAlmostEqual(conversion_ultima_semana(lote, registros, 40), 210 / 300)

    def test_fcr_de_la_semana_cuenta_las_bajas_de_la_semana(self):
        pesajes = {7: 200, 14: 500}
        lote, registros = lote_y_registros({10: 10}, pesajes, dias=14)
        # La baja del día 10 pesaba ~328,6 g: ganó ~128,6 g desde el pesaje del día 7.
        esperado = 210 / (990 * 0.3 + 10 * (200 + 300 * 3 / 7 - 200) / 1000)
        self.assertAlmostEqual(conversion_ultima_semana(lote, registros, 40), esperado)

    def test_sin_una_semana_de_pesajes_no_hay_fcr_semanal(self):
        lote, registros = lote_y_registros({}, {d: 40 + d * 20 for d in range(1, 6)}, dias=5)
        self.assertIsNone(conversion_ultima_semana(lote, registros, 40))

    def test_sin_pesajes_no_hay_conversion(self):
        lote, registros = lote_y_registros({5: 10}, {})
        c = conversion_del_lote(lote, registros, 40)
        self.assertIsNone(c["fcr"])
        self.assertIsNone(c["fcr_ajustado"])


if __name__ == "__main__":
    unittest.main()
