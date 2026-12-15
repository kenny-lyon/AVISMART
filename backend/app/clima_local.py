"""Clima de la zona de la granja (Open-Meteo, sin clave) para compararlo con el interior del galpón.

Se consulta con la latitud y longitud de la granja. Si el servicio no responde, el sistema sigue igual (RNF-06):
la lectura del galpón se guarda sin el dato exterior.
"""
import json
import time
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import urlopen

URL = "https://api.open-meteo.com/v1/forecast"
CACHE_SEG = 15 * 60
_cache: dict[tuple[float, float], tuple[float, dict]] = {}


def consultar(latitud: float | None, longitud: float | None) -> dict | None:
    """Temperatura y humedad actuales de la zona, y la mínima y máxima de las próximas 24 horas."""
    if latitud is None or longitud is None:
        return None
    clave = (round(latitud, 2), round(longitud, 2))
    guardado = _cache.get(clave)
    if guardado and time.time() - guardado[0] < CACHE_SEG:
        return guardado[1]
    parametros = {
        "latitude": latitud,
        "longitude": longitud,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m",
        "hourly": "temperature_2m",
        "forecast_hours": 24,
        "timezone": "America/Lima",
    }
    try:
        with urlopen(f"{URL}?{urlencode(parametros)}", timeout=6) as respuesta:
            datos = json.load(respuesta)
        horas = datos["hourly"]["time"]
        temps = datos["hourly"]["temperature_2m"]
        i_min = min(range(len(temps)), key=lambda i: temps[i])
        i_max = max(range(len(temps)), key=lambda i: temps[i])
        clima = {
            "altitud_m": datos.get("elevation"),
            "temperatura": float(datos["current"]["temperature_2m"]),
            "humedad": float(datos["current"]["relative_humidity_2m"]),
            # Velocidad en km/h y dirección de donde viene el viento (grados, 0 = norte).
            "viento_kmh": float(datos["current"]["wind_speed_10m"]),
            "viento_direccion": float(datos["current"]["wind_direction_10m"]),
            "minima": float(temps[i_min]),
            "hora_minima": horas[i_min],
            "maxima": float(temps[i_max]),
            "hora_maxima": horas[i_max],
            "consultado": datetime.now().isoformat(timespec="minutes"),
        }
    except Exception:  # noqa: BLE001 — sin Internet o respuesta inesperada: se sigue sin el dato
        return None
    _cache[clave] = (time.time(), clima)
    return clima


# ---------------------------------------------------------------- pronóstico para la pantalla «Hoy»
DIAS_PRONOSTICO = 4  # hoy y los 3 días siguientes
_cache_pronostico: dict[tuple, tuple[float, dict]] = {}


def pronostico(latitud: float | None, longitud: float | None, altitud: float | None = None) -> dict | None:
    """Clima actual de la zona (con su código WMO y si es de día) y la máxima, mínima y lluvia de los próximos días.

    Con la altitud de la granja, el servicio corrige la temperatura a esa altura (en la sierra, pocos cientos de metros
    cambian varios grados) en lugar de usar la altura promedio de su cuadrícula."""
    if latitud is None or longitud is None:
        return None
    clave = (round(latitud, 2), round(longitud, 2), None if altitud is None else round(altitud))
    guardado = _cache_pronostico.get(clave)
    if guardado and time.time() - guardado[0] < CACHE_SEG:
        return guardado[1]
    parametros = {
        "latitude": latitud,
        "longitude": longitud,
        "current": "temperature_2m,relative_humidity_2m,weather_code,is_day,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "hourly": "temperature_2m",
        "forecast_days": DIAS_PRONOSTICO,
        "timezone": "America/Lima",
    }
    if altitud is not None:
        parametros["elevation"] = altitud
    try:
        with urlopen(f"{URL}?{urlencode(parametros)}", timeout=6) as respuesta:
            datos = json.load(respuesta)
        actual, diario = datos["current"], datos["daily"]
        lluvia = diario.get("precipitation_probability_max") or [None] * len(diario["time"])
        # Temperatura hora por hora de hoy (para la curva del día en la tarjeta del clima).
        por_hora = datos.get("hourly") or {}
        horas = [
            {"hora": int(t[11:13]), "temperatura": float(v)}
            for t, v in zip(por_hora.get("time", []), por_hora.get("temperature_2m", []))
            if t.startswith(diario["time"][0]) and v is not None
        ]
        clima = {
            "temperatura": float(actual["temperature_2m"]),
            "humedad": float(actual["relative_humidity_2m"]),
            "viento_kmh": float(actual["wind_speed_10m"]),
            "codigo": int(actual["weather_code"]),
            "de_dia": bool(actual["is_day"]),
            "hora": actual["time"],
            "horas": horas,
            "dias": [
                {"fecha": f, "codigo": int(c), "maxima": float(mx), "minima": float(mn), "lluvia_pct": None if ll is None else int(ll)}
                for f, c, mx, mn, ll in zip(diario["time"], diario["weather_code"], diario["temperature_2m_max"], diario["temperature_2m_min"], lluvia)
            ],
        }
    except Exception:  # noqa: BLE001 — sin Internet o respuesta inesperada: «Hoy» se muestra sin el clima
        return None
    _cache_pronostico[clave] = (time.time(), clima)
    return clima
