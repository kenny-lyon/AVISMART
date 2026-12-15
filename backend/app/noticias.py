"""Noticias del sector avícola peruano para la pantalla «Hoy» (Google News por RSS, sin clave).

Busca notas recientes sobre avicultura, pollo de engorde e influenza aviar en el Perú. Se guarda una hora en
memoria. Si el servicio no responde, «Hoy» se muestra igual, sin noticias. La consulta no lleva ningún dato
del cliente.
"""
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import quote
from urllib.request import Request, urlopen

CONSULTA = '(avícola OR avicultura OR "pollo de engorde" OR "influenza aviar") "Perú" when:30d'
URL = f"https://news.google.com/rss/search?q={quote(CONSULTA)}&hl=es-419&gl=PE&ceid=PE:es-419"
# Para leer todas las noticias en Google News (botón «Ver más noticias»).
URL_MAS = f"https://news.google.com/search?q={quote(CONSULTA.replace(' when:30d', ''))}&hl=es-419&gl=PE&ceid=PE:es-419"
CACHE_SEG = 60 * 60
CANTIDAD = 5
# Redes sociales: publicaciones sueltas, no notas de prensa.
FUENTES_EXCLUIDAS = {"facebook", "youtube", "tiktok", "instagram", "x", "twitter"}

# Google News trae notas sueltas: se dejan las que tratan de aves (o del maíz, que es el costo del alimento)…
TEMA = ("avícol", "avicult", "pollo", "gallina", "aves", "aviar", "huevo", "broiler", "maíz")
# …y primero las del Perú.
PERU = ("perú", "peruan", "puno", "senasa", "lima", "juliaca", "arequipa")
FUENTES_PERU = {"agraria.pe", "agencia andina", "el peruano", "gestión", "rpp", "tvperu.gob.pe", "agroperú informa", "la república", "el comercio"}

_cache: tuple[float, list[dict]] | None = None


def leer_rss(xml: bytes) -> list[dict]:
    """Notas del RSS sobre aves: primero las del Perú y de la más reciente a la más antigua, sin redes sociales ni repetidas."""
    notas, vistos = [], set()
    for item in ET.fromstring(xml).iter("item"):
        fuente = (item.findtext("source") or "").strip()
        titulo = (item.findtext("title") or "").strip()
        if not titulo or fuente.lower() in FUENTES_EXCLUIDAS:
            continue
        # Google News agrega « - Fuente» al final del título.
        if fuente and titulo.endswith(f" - {fuente}"):
            titulo = titulo[: -len(fuente) - 3].strip()
        if titulo.lower() in vistos or not any(p in titulo.lower() for p in TEMA):
            continue
        vistos.add(titulo.lower())
        try:
            fecha = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        notas.append({"titulo": titulo, "fuente": fuente, "fecha": fecha.date().isoformat(), "enlace": (item.findtext("link") or "").strip(),
                      "_orden": (any(p in titulo.lower() for p in PERU) or fuente.lower() in FUENTES_PERU, fecha.timestamp())})
    notas.sort(key=lambda n: n["_orden"], reverse=True)
    for n in notas:
        del n["_orden"]
    return notas


def recientes() -> list[dict]:
    """Las últimas noticias del sector (lista vacía si no hay conexión y nada guardado)."""
    global _cache
    if _cache and time.time() - _cache[0] < CACHE_SEG:
        return _cache[1]
    try:
        with urlopen(Request(URL, headers={"User-Agent": "Mozilla/5.0 (AviSmart)"}), timeout=8) as respuesta:
            notas = leer_rss(respuesta.read())[:CANTIDAD]
    except Exception:  # noqa: BLE001 — sin Internet o respuesta inesperada: se usa lo último guardado
        return _cache[1] if _cache else []
    _cache = (time.time(), notas)
    return notas
