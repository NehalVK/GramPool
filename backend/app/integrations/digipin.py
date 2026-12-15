"""DIGIPIN: India Post's digital address code for any spot in India (about a 4 m square), worked out offline.

A port of India Post's open-source encoder (github.com/INDIAPOST-gov/digipin, src/digipin.js, Apache-2.0).
The code is 10 characters with no separators (India Post's current standard), e.g. Dak Bhawan, New Delhi
(28.622788 N, 77.213033 E) is 39J49LL8T4. A village house with no street name still gets an exact address.
"""
from __future__ import annotations

GRID = (("F", "C", "9", "8"),
        ("J", "3", "2", "7"),
        ("K", "4", "5", "6"),
        ("L", "M", "P", "T"))
MIN_LAT, MAX_LAT, MIN_LON, MAX_LON = 2.5, 38.5, 63.5, 99.5
ALPHABET = frozenset("23456789CJKLMPFT")
_WHERE = {GRID[r][c]: (r, c) for r in range(4) for c in range(4)}


class DigipinError(ValueError):
    pass


def encode(lat: float, lon: float) -> str:
    lat, lon = float(lat), float(lon)
    if not (MIN_LAT <= lat <= MAX_LAT):
        raise DigipinError("Latitude out of range")
    if not (MIN_LON <= lon <= MAX_LON):
        raise DigipinError("Longitude out of range")
    min_lat, max_lat, min_lon, max_lon = MIN_LAT, MAX_LAT, MIN_LON, MAX_LON
    out = []
    for _ in range(10):
        lat_div = (max_lat - min_lat) / 4
        lon_div = (max_lon - min_lon) / 4
        row = 3 - int((lat - min_lat) // lat_div)          # rows run north to south, as in India Post's code
        col = int((lon - min_lon) // lon_div)
        row = max(0, min(row, 3))
        col = max(0, min(col, 3))
        out.append(GRID[row][col])
        max_lat = min_lat + lat_div * (4 - row)
        min_lat = min_lat + lat_div * (3 - row)
        min_lon = min_lon + lon_div * col
        max_lon = min_lon + lon_div
    return "".join(out)


def normalize(code: str) -> str:
    """Accepts lower case and the older grouped form (39J-49L-L8T4); returns the 10-character code or raises."""
    pin = "".join(ch for ch in str(code or "").upper() if ch not in " -")
    if len(pin) != 10 or any(ch not in ALPHABET for ch in pin):
        raise DigipinError("A DIGIPIN has 10 characters from 2-9, C, F, J, K, L, M, P, T")
    return pin


def decode(code: str) -> tuple[float, float]:
    """The centre of the DIGIPIN's square, as (lat, lon) rounded like India Post's decoder (6 decimals)."""
    pin = normalize(code)
    min_lat, max_lat, min_lon, max_lon = MIN_LAT, MAX_LAT, MIN_LON, MAX_LON
    for ch in pin:
        r, c = _WHERE[ch]
        lat_div = (max_lat - min_lat) / 4
        lon_div = (max_lon - min_lon) / 4
        lat1, lat2 = max_lat - lat_div * (r + 1), max_lat - lat_div * r
        lon1, lon2 = min_lon + lon_div * c, min_lon + lon_div * (c + 1)
        min_lat, max_lat, min_lon, max_lon = lat1, lat2, lon1, lon2
    return round((min_lat + max_lat) / 2, 6), round((min_lon + max_lon) / 2, 6)


def looks_like(text: str) -> bool:
    try:
        normalize(text)
        return True
    except DigipinError:
        return False


def safe(lat, lon) -> str:
    """The DIGIPIN, or "" for a point outside India Post's box (never raises: used in screens and labels)."""
    try:
        return encode(lat, lon)
    except (DigipinError, TypeError, ValueError):
        return ""
