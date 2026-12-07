"""FCR proyectado a la saca: alimento dado + el que falta (manual × cuánto come el lote) ÷ kilos que habrán ganado."""
import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from app import estandares
from app.prediccion import conversion_a_la_saca

INGRESO = date(2026, 1, 1)
LINEA = "Ross 308"
T = estandares.TABLAS[LINEA]


def lote_como_el_manual(hasta=20, come=1.0, bajas: dict[int, int] | None = None, edad_saca=42, sin_dias=()):
    """Lote de 1000 aves que pesa lo del manual y come `come` veces lo del manual, registrado hasta la edad `hasta`."""
    bajas = bajas or {}
    lote = SimpleNamespace(poblacion_inicial=1000, fecha_ingreso=INGRESO, linea=LINEA, edad_saca_dias=edad_saca, peso_llegada_g=T[0][0])
    registros, vivas = [], 1000
    for d in range(0, hasta + 1):
        if d in sin_dias:
            continue
        registros.append(SimpleNamespace(id=d + 1, fecha=INGRESO + timedelta(days=d), mortalidad=bajas.get(d, 0), peso_muestra_g=T[d][0],
                                         alimento_kg=vivas * estandares.consumo(LINEA, d, d) * come / 1000))
        vivas -= bajas.get(d, 0)
    return lote, registros


class FcrProyectadoTest(unittest.TestCase):
    def test_un_lote_igual_al_manual_termina_con_el_fcr_del_manual(self):
        lote, registros = lote_como_el_manual()
        c = conversion_a_la_saca(lote, registros, T[42][0], 0)
        self.assertEqual(c["consumo_vs_manual_pct"], 0)
        self.assertAlmostEqual(c["manual"]["fcr_lote"], T[42][3], delta=0.01)
        self.assertLess(abs(c["manual"]["diferencia_pct"]), 1)
        # Alimento ÷ ganancia (sin contar el peso de llegada), sin bajas: el ajustado y el común coinciden.
        self.assertAlmostEqual(c["fcr"], (T[42][2] - T[0][2]) / (T[42][0] - T[0][0]), delta=0.01)
        self.assertEqual(c["fcr"], c["fcr_ajustado"])
        self.assertAlmostEqual(c["alimento_total_kg"], T[42][2] - T[0][2], delta=1, msg="1000 aves × consumo acumulado por ave")

    def test_si_come_mas_que_el_manual_la_conversion_empeora_igual(self):
        lote, registros = lote_como_el_manual(come=1.1)
        c = conversion_a_la_saca(lote, registros, T[42][0], 0)
        self.assertEqual(c["consumo_vs_manual_pct"], 10.0)
        self.assertAlmostEqual(c["manual"]["diferencia_pct"], 10, delta=1)

    def test_con_mortalidad_el_ajustado_queda_bajo_el_comun(self):
        lote, registros = lote_como_el_manual(bajas={5: 20, 12: 15})
        c = conversion_a_la_saca(lote, registros, T[42][0], 0.001)
        self.assertLess(c["fcr_ajustado"], c["fcr"])
        self.assertGreater(c["alimento_restante_kg"], 0)

    def test_sin_todos_los_dias_no_se_compara_con_el_manual(self):
        lote, registros = lote_como_el_manual(sin_dias=(9,))
        c = conversion_a_la_saca(lote, registros, T[42][0], 0)
        self.assertIsNone(c["manual"])
        self.assertIsNotNone(c["fcr_ajustado"])

    def test_sin_tabla_de_la_linea_no_proyecta(self):
        lote, registros = lote_como_el_manual()
        lote.linea = "Línea sin tabla"
        self.assertIsNone(conversion_a_la_saca(lote, registros, T[42][0], 0))


if __name__ == "__main__":
    unittest.main()
