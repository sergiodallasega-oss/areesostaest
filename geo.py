"""Lettura delle coordinate dallo Sheet e calcolo delle distanze."""
import math
import re

from config import BBOX


def _pulito(valore) -> str:
    if valore is None:
        return ""
    # Gestisce eventuali float NaN provenienti da pandas
    try:
        if isinstance(valore, float) and math.isnan(valore):
            return ""
    except TypeError:
        pass
    testo = str(valore).strip()
    if testo.lower() in ("", "nan", "none", "null", "<na>"):
        return ""
    return testo


def _numero(testo: str):
    pulito = _pulito(testo)
    if not pulito:
        return None
    try:
        val = float(pulito.replace(",", "."))
        return val if math.isfinite(val) else None
    except ValueError:
        return None


def valuta_coordinate(lat_raw, lon_raw):
    """Restituisce (lat, lon, stato).

    stato: 'ok', 'mancante', 'non valida' o 'fuori zona'.
    Accetta due celle separate (anche con la virgola decimale) oppure la coppia
    "46.162434, 11.821108" incollata da Google Maps nella sola cella Latitudine.
    """
    lat_str = _pulito(lat_raw)
    lon_str = _pulito(lon_raw)

    if not lat_str and not lon_str:
        return None, None, "mancante"

    # Coppia "lat, lon" in un'unica cella
    if lat_str and not lon_str and ("." in lat_str or ";" in lat_str or ", " in lat_str):
        parti = re.split(r"\s*[;,]+\s*", lat_str)
        if len(parti) == 2:
            lat_str, lon_str = parti

    lat, lon = _numero(lat_str), _numero(lon_str)
    if lat is None or lon is None:
        return None, None, "non valida"

    lat_min, lat_max, lon_min, lon_max = BBOX
    if not (lat_min <= lat <= lat_max and lon_min <= lon <= lon_max):
        return None, None, "fuori zona"
    return lat, lon, "ok"


def distanza_km(a, b) -> float:
    """Distanza in linea d'aria (formula di Haversine) tra due punti (lat, lon)."""
    raggio = 6371.0088
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * raggio * math.asin(math.sqrt(h))


def km_percorso(punti) -> float:
    """Somma delle distanze tra punti consecutivi."""
    return sum(distanza_km(p, q) for p, q in zip(punti, punti[1:]))
