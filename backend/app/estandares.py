"""Estándares de producción de cada línea genética, para aves mixtas («as hatched»), día a día del 0 al 56.

Copiados con un script de los manuales oficiales y verificados: cada acumulado = el anterior + el diario, y el FCR
= acumulado / peso. Fuentes:
- Ross 308: Aviagen, «Ross 308/308 FF Broiler Performance Objectives» 2022 (métrico).
- Cobb 500: Cobb-Vantress, «Cobb500 Broiler Performance & Nutrition Supplement» 2022 (métrico, as hatched).
- Arbor Acres: Aviagen, «Arbor Acres Plus Broiler Performance Objectives» 2022 (métrico).
- Hubbard: Hubbard, «Efficiency Plus Broiler Performance Objectives» 2023 (mixtos).
Enlaces, páginas y copias verificadas: documentacion general/manuales_lineas/FUENTES.md.

Cada fila es (peso_g, consumo_diario_g, consumo_acumulado_g, fcr) del día que indica su posición. Según los manuales:
- el consumo es por ave viva; el FCR incluye el peso de llegada y no descuenta la mortalidad;
- Cobb no publica consumo antes del día 7 (None); Hubbard publica el FCR con dos decimales: aquí es acumulado / peso;
- ningún manual publica un objetivo de mortalidad.
Son objetivos con buen manejo y a baja altura: en el altiplano es normal quedar por debajo.

Un registro diario de la edad d (días desde el ingreso; el del ingreso es 0) anota el alimento de ese día, que el
manual cuenta como el día d + 1 de vida.
"""
from typing import NamedTuple

FUENTES = {
    "Ross 308": "Aviagen, Ross 308 Performance Objectives 2022",
    "Cobb 500": "Cobb-Vantress, Cobb500 Performance & Nutrition Supplement 2022",
    "Arbor Acres": "Aviagen, Arbor Acres Plus Performance Objectives 2022",
    "Hubbard": "Hubbard, Efficiency Plus Performance Objectives 2023",
}
ULTIMO_DIA = 56

# fmt: off
TABLAS = {
    "Ross 308": (
        (44, None, 0, None),  # 0
        (62, 12, 12, 0.196),
        (81, 16, 28, 0.352),
        (102, 20, 48, 0.476),
        (125, 24, 72, 0.577),
        (151, 27, 100, 0.658),
        (181, 31, 131, 0.724),
        (213, 35, 166, 0.78),  # 7
        (249, 39, 206, 0.826),
        (288, 44, 249, 0.865),
        (330, 48, 297, 0.9),
        (376, 52, 349, 0.93),
        (425, 57, 406, 0.957),
        (477, 62, 468, 0.982),
        (533, 67, 535, 1.005),  # 14
        (592, 72, 608, 1.026),
        (655, 77, 685, 1.047),
        (720, 83, 768, 1.066),
        (789, 88, 856, 1.086),
        (860, 94, 950, 1.105),
        (935, 100, 1050, 1.123),
        (1012, 105, 1155, 1.142),  # 21
        (1092, 111, 1266, 1.16),
        (1174, 117, 1383, 1.178),
        (1258, 122, 1505, 1.196),
        (1345, 128, 1633, 1.214),
        (1434, 134, 1767, 1.233),
        (1524, 139, 1907, 1.251),
        (1616, 145, 2051, 1.269),  # 28
        (1710, 150, 2202, 1.288),
        (1805, 156, 2357, 1.306),
        (1901, 161, 2518, 1.325),
        (1999, 166, 2684, 1.343),
        (2097, 171, 2855, 1.362),
        (2196, 176, 3031, 1.381),
        (2296, 180, 3211, 1.399),  # 35
        (2396, 185, 3396, 1.418),
        (2496, 189, 3584, 1.437),
        (2597, 193, 3777, 1.456),
        (2697, 197, 3974, 1.474),
        (2798, 201, 4175, 1.493),
        (2898, 204, 4379, 1.512),
        (2998, 207, 4586, 1.531),  # 42
        (3097, 211, 4797, 1.55),
        (3197, 213, 5010, 1.569),
        (3295, 216, 5226, 1.587),
        (3393, 219, 5445, 1.606),
        (3490, 221, 5666, 1.625),
        (3586, 223, 5890, 1.644),
        (3681, 225, 6115, 1.663),  # 49
        (3776, 227, 6342, 1.681),
        (3869, 229, 6571, 1.7),
        (3961, 230, 6801, 1.719),
        (4052, 231, 7032, 1.738),
        (4142, 233, 7265, 1.756),
        (4230, 233, 7498, 1.775),
        (4318, 234, 7733, 1.793),  # 56
    ),
    "Cobb 500": (
        (42, None, 0, None),  # 0
        (55, None, None, None),
        (71, None, None, None),
        (90, None, None, None),
        (112, None, None, None),
        (138, None, None, None),
        (168, None, None, None),
        (202, None, 180, 0.891),  # 7
        (240, 40, 220, 0.917),
        (283, 44, 264, 0.933),
        (330, 50, 314, 0.952),
        (382, 57, 371, 0.971),
        (440, 64, 435, 0.991),
        (503, 73, 508, 1.012),
        (570, 80, 588, 1.029),  # 14
        (639, 84, 672, 1.05),
        (711, 91, 763, 1.072),
        (786, 98, 861, 1.094),
        (864, 105, 966, 1.116),
        (945, 111, 1077, 1.138),
        (1029, 118, 1195, 1.16),
        (1116, 125, 1320, 1.182),  # 21
        (1205, 131, 1451, 1.203),
        (1296, 137, 1588, 1.224),
        (1390, 143, 1731, 1.245),
        (1486, 149, 1880, 1.265),
        (1583, 154, 2034, 1.284),
        (1682, 160, 2194, 1.303),
        (1783, 165, 2359, 1.322),  # 28
        (1886, 169, 2528, 1.34),
        (1989, 174, 2702, 1.358),
        (2094, 178, 2880, 1.375),
        (2200, 183, 3063, 1.392),
        (2306, 187, 3250, 1.409),
        (2413, 191, 3441, 1.425),
        (2521, 194, 3635, 1.441),  # 35
        (2629, 198, 3833, 1.457),
        (2738, 202, 4035, 1.474),
        (2846, 206, 4241, 1.49),
        (2954, 209, 4450, 1.506),
        (3062, 213, 4663, 1.522),
        (3170, 217, 4880, 1.539),
        (3278, 220, 5100, 1.555),  # 42
        (3384, 224, 5324, 1.573),
        (3490, 228, 5552, 1.59),
        (3595, 232, 5784, 1.608),
        (3699, 236, 6020, 1.627),
        (3801, 239, 6259, 1.646),
        (3902, 243, 6502, 1.666),
        (4001, 247, 6749, 1.686),  # 49
        (4099, 250, 6999, 1.707),
        (4195, 253, 7252, 1.728),
        (4289, 256, 7508, 1.75),
        (4380, 258, 7766, 1.772),
        (4470, 260, 8026, 1.795),
        (4557, 261, 8287, 1.818),
        (4641, 262, 8549, 1.842),  # 56
    ),
    "Arbor Acres": (
        (44, None, 0, None),  # 0
        (61, 13, 13, 0.207),
        (79, 17, 29, 0.37),
        (100, 20, 50, 0.499),
        (123, 24, 74, 0.601),
        (148, 28, 101, 0.682),
        (177, 31, 133, 0.749),
        (209, 35, 168, 0.803),  # 7
        (244, 39, 207, 0.848),
        (283, 44, 251, 0.887),
        (325, 48, 299, 0.92),
        (370, 53, 351, 0.949),
        (419, 57, 408, 0.975),
        (471, 62, 471, 0.999),
        (527, 67, 538, 1.021),  # 14
        (586, 73, 611, 1.042),
        (648, 78, 689, 1.062),
        (714, 83, 772, 1.082),
        (782, 89, 861, 1.101),
        (854, 95, 956, 1.12),
        (928, 101, 1057, 1.138),
        (1006, 106, 1163, 1.157),  # 21
        (1085, 112, 1275, 1.175),
        (1168, 118, 1393, 1.193),
        (1252, 124, 1517, 1.212),
        (1339, 130, 1647, 1.23),
        (1428, 135, 1782, 1.248),
        (1518, 141, 1923, 1.267),
        (1611, 146, 2069, 1.285),  # 28
        (1704, 152, 2221, 1.304),
        (1799, 157, 2378, 1.322),
        (1895, 162, 2540, 1.341),
        (1992, 167, 2707, 1.36),
        (2090, 172, 2879, 1.378),
        (2188, 177, 3056, 1.397),
        (2287, 181, 3237, 1.416),  # 35
        (2386, 185, 3422, 1.435),
        (2486, 189, 3611, 1.454),
        (2585, 193, 3805, 1.473),
        (2684, 197, 4001, 1.491),
        (2784, 200, 4202, 1.51),
        (2882, 203, 4405, 1.529),
        (2981, 206, 4612, 1.548),  # 42
        (3079, 209, 4821, 1.567),
        (3176, 212, 5033, 1.586),
        (3272, 214, 5247, 1.605),
        (3368, 217, 5464, 1.624),
        (3462, 219, 5682, 1.643),
        (3556, 220, 5903, 1.661),
        (3649, 222, 6125, 1.68),  # 49
        (3740, 223, 6348, 1.699),
        (3831, 225, 6573, 1.718),
        (3920, 226, 6798, 1.736),
        (4007, 227, 7025, 1.755),
        (4094, 227, 7252, 1.773),
        (4179, 228, 7480, 1.792),
        (4263, 228, 7708, 1.81),  # 56
    ),
    "Hubbard": (
        (43, None, 0, None),  # 0
        (63, 12, 12, 0.19),
        (82, 16, 28, 0.341),
        (103, 20, 48, 0.466),
        (127, 25, 73, 0.575),
        (153, 28, 101, 0.66),
        (184, 31, 132, 0.717),
        (216, 34, 166, 0.769),  # 7
        (252, 38, 204, 0.81),
        (290, 43, 247, 0.852),
        (333, 48, 295, 0.886),
        (380, 51, 346, 0.911),
        (430, 58, 404, 0.94),
        (483, 63, 467, 0.967),
        (541, 68, 535, 0.989),  # 14
        (603, 73, 609, 1.01),
        (667, 79, 688, 1.031),
        (734, 85, 773, 1.053),
        (805, 92, 864, 1.073),
        (879, 98, 962, 1.094),
        (956, 103, 1065, 1.114),
        (1035, 109, 1174, 1.134),  # 21
        (1117, 115, 1289, 1.154),
        (1200, 120, 1409, 1.174),
        (1285, 126, 1535, 1.195),
        (1373, 132, 1667, 1.214),
        (1464, 138, 1805, 1.233),
        (1554, 143, 1948, 1.254),
        (1647, 148, 2096, 1.273),  # 28
        (1741, 153, 2249, 1.292),
        (1836, 159, 2408, 1.312),
        (1933, 164, 2572, 1.331),
        (2031, 170, 2742, 1.35),
        (2130, 174, 2916, 1.369),
        (2229, 179, 3095, 1.389),
        (2330, 183, 3278, 1.407),  # 35
        (2430, 188, 3465, 1.426),
        (2529, 192, 3657, 1.446),
        (2631, 195, 3852, 1.464),
        (2730, 199, 4051, 1.484),
        (2830, 202, 4252, 1.502),
        (2929, 206, 4458, 1.522),
        (3028, 208, 4666, 1.541),  # 42
        (3126, 211, 4878, 1.56),
        (3225, 214, 5092, 1.579),
        (3323, 216, 5307, 1.597),
        (3419, 219, 5526, 1.616),
        (3515, 220, 5747, 1.635),
        (3609, 223, 5969, 1.654),
        (3704, 224, 6194, 1.672),  # 49
        (3797, 225, 6419, 1.691),
        (3888, 227, 6646, 1.709),
        (3977, 228, 6874, 1.728),
        (4067, 228, 7102, 1.746),
        (4153, 230, 7332, 1.765),
        (4239, 229, 7561, 1.784),
        (4324, 230, 7791, 1.802),  # 56
    ),
}
# fmt: on

ALIAS = {"Ross": "Ross 308", "Cobb": "Cobb 500"}  # nombres antiguos de las líneas


class Estandar(NamedTuple):
    peso_g: int
    consumo_diario_g: int | None
    consumo_acumulado_g: int | None
    fcr: float | None


def normalizar(linea: str) -> str:
    return ALIAS.get(linea.strip(), linea.strip())


def tabla(linea: str) -> tuple | None:
    return TABLAS.get(normalizar(linea))


def del_dia(linea: str, dia: int) -> Estandar | None:
    t = tabla(linea)
    return Estandar(*t[dia]) if t and 0 <= dia <= ULTIMO_DIA else None


def peso(linea: str, dia: float) -> float | None:
    """Peso del manual a esa edad (interpola si la edad tiene decimales; después del día 56 queda fijo)."""
    t = tabla(linea)
    if t is None:
        return None
    dia = min(max(0.0, dia), ULTIMO_DIA)
    d0 = int(dia)
    if d0 == dia or d0 == ULTIMO_DIA:
        return float(t[d0][0])
    return t[d0][0] + (t[d0 + 1][0] - t[d0][0]) * (dia - d0)


def consumo(linea: str, desde: int, hasta: int) -> float | None:
    """Gramos por ave que el manual espera en los registros de las edades desde..hasta (el registro de la edad d es
    el día d + 1 del manual). None si la tabla no llega o no publica esos días."""
    t = tabla(linea)
    if t is None or desde < 0 or hasta + 1 > ULTIMO_DIA:
        return None
    fin, ini = t[hasta + 1][2], t[desde][2]
    return None if fin is None or ini is None else float(fin - ini)


def comparar(lote, registros) -> dict:
    """Indicadores del lote frente al estándar de su línea, en la misma base que el manual."""
    from . import pesaje  # aquí para no cruzar importaciones con logic

    t = tabla(lote.linea)
    if t is None:
        return {"disponible": False, "linea": lote.linea, "motivo": f"La línea {lote.linea} no tiene tabla oficial cargada."}
    regs = sorted(registros, key=lambda r: r.fecha)
    edad = lambda r: (r.fecha - lote.fecha_ingreso).days  # noqa: E731
    # Alimento por ave viva de cada día (las vivas al empezar el día), como lo cuenta el manual.
    por_ave: dict[int, float] = {}
    muertas = 0
    for r in regs:
        vivas = lote.poblacion_inicial - muertas
        if vivas > 0:
            por_ave[edad(r)] = r.alimento_kg * 1000 / vivas
        muertas += r.mortalidad

    filas: list[dict] = []
    avisos: list[str] = []

    def agregar(clave, nombre, detalle, real, estandar, unidad, mejor, decimales=0):
        if real is None or not estandar:
            return
        filas.append({
            "clave": clave, "nombre": nombre, "detalle": detalle, "unidad": unidad, "mejor": mejor,
            "real": round(real, decimales), "estandar": round(estandar, decimales),
            "diferencia_pct": round((real / estandar - 1) * 100, 1),
        })

    pesados = [r for r in regs if r.peso_muestra_g]
    ultimo = pesados[-1] if pesados else None
    dia_peso = edad(ultimo) if ultimo else None
    if ultimo and dia_peso <= ULTIMO_DIA:
        agregar("peso", "Peso por ave", f"pesaje del día {dia_peso}", ultimo.peso_muestra_g, t[dia_peso][0], "g", "alto")

    g = pesaje.ganancia(lote, regs)
    if g:
        agregar("ganancia", "Ganancia diaria", f"días {g['desde_dia']}–{g['hasta_dia']}", g["real_g"], g["meta_g"], "g/día", "alto", 1)

    if por_ave:
        ultimo_dia = max(por_ave)
        semana = [d for d in range(ultimo_dia - 6, ultimo_dia + 1)
                  if d in por_ave and d + 1 <= ULTIMO_DIA and t[d + 1][1] is not None]
        if len(semana) >= 3:
            real = sum(por_ave[d] for d in semana) / len(semana)
            meta = sum(t[d + 1][1] for d in semana) / len(semana)
            agregar("consumo_diario", "Consumo por ave al día", f"promedio de {len(semana)} días hasta el día {ultimo_dia}",
                    real, meta, "g/día", None)

        # Tramo seguido de registros desde el ingreso: sin huecos, el acumulado y la conversión son comparables.
        inicio = min(por_ave)
        faltan = [d for d in range(inicio, ultimo_dia + 1) if d not in por_ave]
        if inicio > 1:
            avisos.append(f"Los registros empiezan el día {inicio}: el consumo acumulado y la conversión no se comparan.")
        elif faltan:
            avisos.append(f"Faltan {len(faltan)} día(s) de registro (el primero, día {faltan[0]}): el consumo acumulado y la conversión no se comparan.")
        else:
            def meta_desde_inicio(hasta: int) -> float | None:
                valor = consumo(lote.linea, inicio, hasta)
                # Cobb no publica el consumo antes del día 7: si los registros empiezan el día 1, desde el día 14 se
                # compara con el acumulado desde el ingreso (el primer día pesa menos del 2 %).
                if valor is None and inicio == 1 and hasta + 1 >= 14:
                    valor = consumo(lote.linea, 0, hasta)
                return valor

            meta = meta_desde_inicio(ultimo_dia)
            desde = inicio if meta is not None else next(
                (d for d in range(inicio, ultimo_dia + 1) if consumo(lote.linea, d, ultimo_dia) is not None), None)
            if desde is not None:
                agregar("consumo_acumulado", "Consumo acumulado por ave", f"del día {desde} al {ultimo_dia}",
                        sum(por_ave[d] for d in range(desde, ultimo_dia + 1)),
                        meta if desde == inicio else consumo(lote.linea, desde, ultimo_dia), "g", None)
            # Conversión como el manual: alimento por ave viva hasta el pesaje / peso vivo (con el de llegada).
            if ultimo and 1 <= dia_peso <= ULTIMO_DIA and inicio < dia_peso:
                meta = meta_desde_inicio(dia_peso - 1)
                if meta:
                    real = sum(por_ave[d] for d in range(inicio, dia_peso)) / ultimo.peso_muestra_g
                    agregar("fcr", "Conversión (como el manual)", f"al pesaje del día {dia_peso}", real, meta / t[dia_peso][0], "", "bajo", 3)
    if dia_peso is not None and dia_peso > ULTIMO_DIA:
        avisos.append(f"Los manuales llegan al día {ULTIMO_DIA}.")
    return {
        "disponible": True,
        "linea": normalizar(lote.linea),
        "fuente": FUENTES[normalizar(lote.linea)],
        "filas": filas,
        "avisos": avisos,
    }
