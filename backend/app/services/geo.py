"""Places: distances, place names for a live location, place search, and which hub serves a house.

Place names come from Google's Geocoding API when GOOGLE_GEOCODING_API_KEY (or GOOGLE_MAPS_API_KEY) is set,
otherwise from OpenStreetMap's Nominatim (no key; one request a second, cached here). When neither answers,
the screens show the coordinates and let the person type the place name.
"""
from __future__ import annotations

import logging
import math
import threading
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import GeoCache, Hub

log = logging.getLogger("grampool.geo")
INDIA = {"lat": (6.0, 37.6), "lng": (68.0, 97.5)}
_last_nominatim = {"t": 0.0}
_nominatim_lock = threading.Lock()


class GeoError(ValueError):
    pass


def check_point(lat, lng) -> tuple[float, float]:
    try:
        la, ln = float(lat), float(lng)
    except (TypeError, ValueError):
        raise GeoError("Location is missing") from None
    if not (math.isfinite(la) and math.isfinite(ln)):
        raise GeoError("Location is missing")
    if not (INDIA["lat"][0] <= la <= INDIA["lat"][1] and INDIA["lng"][0] <= ln <= INDIA["lng"][1]):
        raise GeoError("GramPool delivers in India only. This location is outside India.")
    return la, ln


def distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def nearest_hub(db: Session, lat: float, lng: float) -> Hub | None:
    best, best_d = None, None
    for h in db.scalars(select(Hub).where(Hub.active.is_(True))):
        dist = distance_m(lat, lng, h.lat, h.lng)
        if dist <= h.radius_km * 1000 and (best_d is None or dist < best_d):
            best, best_d = h, dist
    return best


def _cached(db: Session, key: str) -> dict | None:
    row = db.get(GeoCache, key)
    return row.result if row else None


def _store(db: Session, key: str, result: dict) -> None:
    if db.get(GeoCache, key) is None:
        db.add(GeoCache(key=key[:160], result=result))
        db.flush()


def _http_get(url: str, params: dict) -> dict | list | None:
    if not settings.geo_lookups:
        return None
    from app.integrations import core
    service = "google_geocoding" if "googleapis.com" in url else "nominatim"
    r = core.call(service, "GET", url, params=params, timeout=6.0)
    if r is not None and r.ok:
        return r.body
    return None              # no network, timeouts, refusals: the screens fall back to coordinates


def _nominatim(path: str, params: dict):
    with _nominatim_lock:                       # Nominatim's policy: at most one request a second
        wait = 1.05 - (time.time() - _last_nominatim["t"])
        if wait > 0:
            time.sleep(wait)
        _last_nominatim["t"] = time.time()
    return _http_get(f"{settings.nominatim_url}/{path}", params)


def _from_nominatim(j: dict) -> dict:
    a = j.get("address") or {}
    local = (a.get("village") or a.get("hamlet") or a.get("suburb") or a.get("town") or a.get("city_district")
             or a.get("city") or a.get("municipality") or a.get("county") or "")
    district = a.get("state_district") or a.get("county") or a.get("city") or ""
    state = a.get("state") or ""
    parts = [p for p in dict.fromkeys([local, district, state]) if p]
    return {"place_name": ", ".join(parts) or j.get("display_name", "")[:120], "locality": local,
            "district": district, "state": state, "pincode": (a.get("postcode") or "")[:6], "source": "openstreetmap"}


def _from_google(res: dict) -> dict:
    comp = {t: c["long_name"] for c in res.get("address_components", []) for t in c.get("types", [])}
    local = (comp.get("sublocality_level_1") or comp.get("locality") or comp.get("administrative_area_level_3")
             or comp.get("neighborhood") or "")
    district = comp.get("administrative_area_level_2") or comp.get("administrative_area_level_3") or ""
    state = comp.get("administrative_area_level_1") or ""
    parts = [p for p in dict.fromkeys([local, district, state]) if p]
    return {"place_name": ", ".join(parts) or res.get("formatted_address", "")[:120], "locality": local,
            "district": district, "state": state, "pincode": comp.get("postal_code", "")[:6], "source": "google"}


def reverse(db: Session, lat: float, lng: float, lang: str = "en") -> dict | None:
    la, ln = check_point(lat, lng)
    key = f"rev:{la:.3f},{ln:.3f}:{lang}"
    hit = _cached(db, key)
    if hit:
        return hit
    out = None
    if settings.google_geocoding_key:
        j = _http_get("https://maps.googleapis.com/maps/api/geocode/json",
                      {"latlng": f"{la},{ln}", "key": settings.google_geocoding_key, "language": lang})
        if isinstance(j, dict) and j.get("results"):
            out = _from_google(j["results"][0])
    if out is None:
        j = _nominatim("reverse", {"format": "jsonv2", "lat": la, "lon": ln, "zoom": 14, "addressdetails": 1,
                                   "accept-language": lang})
        if isinstance(j, dict) and j.get("address"):
            out = _from_nominatim(j)
    if out:
        _store(db, key, out)
    return out


def search(db: Session, q: str, lang: str = "en") -> list[dict]:
    q = (q or "").strip()[:120]
    if len(q) < 3:
        return []
    key = f"q:{q.lower()}:{lang}"
    hit = _cached(db, key)
    if hit is not None:
        return hit.get("items", [])
    items: list[dict] = []
    if settings.google_geocoding_key:
        j = _http_get("https://maps.googleapis.com/maps/api/geocode/json",
                      {"address": q, "components": "country:IN", "key": settings.google_geocoding_key,
                       "language": lang})
        if isinstance(j, dict):
            for res in (j.get("results") or [])[:6]:
                loc = res.get("geometry", {}).get("location", {})
                if "lat" in loc:
                    items.append({**_from_google(res), "lat": loc["lat"], "lng": loc["lng"]})
    if not items:
        j = _nominatim("search", {"format": "jsonv2", "q": q, "countrycodes": "in", "limit": 6, "addressdetails": 1,
                                  "accept-language": lang})
        if isinstance(j, list):
            for res in j[:6]:
                try:
                    items.append({**_from_nominatim(res), "lat": float(res["lat"]), "lng": float(res["lon"])})
                except (KeyError, ValueError):
                    continue
    if items:
        _store(db, key, {"items": items})
    return items


def coords_label(lat: float, lng: float) -> str:
    return f"{abs(lat):.4f}° {'N' if lat >= 0 else 'S'}, {abs(lng):.4f}° {'E' if lng >= 0 else 'W'}"
