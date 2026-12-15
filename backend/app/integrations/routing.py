"""Road distances and driving times for a truck's stops, from OSRM on OpenStreetMap roads (free, no key).

The public demo server (router.project-osrm.org) is for light use: GramPool asks once per truck load, a few
seconds apart, and keeps the answer. Point OSRM_URL at your own OSRM server for a pilot.
Without an answer the truck keeps its straight-line estimate (distance x 1.3 at the set speed), labelled "estimated".
"""
from __future__ import annotations

import time

from app.config import settings
from app.integrations import core

SERVICE = "osrm"
CHUNK = 40                     # waypoints per request (consecutive chunks share their joining point)
_last = {"t": 0.0}


def _route_chunk(points: list[list[float]]) -> dict | None:
    coords = ";".join(f"{lng:.6f},{lat:.6f}" for lat, lng in points)
    wait = 1.05 - (time.time() - _last["t"])            # the demo server's policy: about one request a second
    if wait > 0:
        time.sleep(wait)
    _last["t"] = time.time()
    r = core.call(SERVICE, "GET", f"{settings.osrm_url}/route/v1/driving/{coords}",
                  params={"overview": "simplified", "geometries": "geojson", "steps": "false"}, timeout=12.0)
    if r is None or not r.ok or not isinstance(r.body, dict) or r.body.get("code") != "Ok" or not r.body.get("routes"):
        return None
    route = r.body["routes"][0]
    legs = route.get("legs") or []
    if len(legs) != len(points) - 1:
        return None
    geom = [[round(c[1], 6), round(c[0], 6)] for c in (route.get("geometry") or {}).get("coordinates") or []]
    return {"legs": [{"m": round(float(lg.get("distance") or 0)), "s": round(float(lg.get("duration") or 0))} for lg in legs],
            "geometry": geom}


def road_route(points: list[list[float]]) -> dict | None:
    """Driving legs between consecutive points ([lat, lng]), in order. None if OSRM could not answer for every leg."""
    pts = [[float(p[0]), float(p[1])] for p in points]
    if len(pts) < 2:
        return None
    legs, geom = [], []
    i = 0
    while i < len(pts) - 1:
        part = _route_chunk(pts[i:i + CHUNK])
        if part is None:
            return None
        legs += part["legs"]
        geom += part["geometry"][1:] if geom else part["geometry"]
        i += CHUNK - 1
    return {"source": "osrm", "legs": legs, "geometry": geom,
            "distance_km": round(sum(lg["m"] for lg in legs) / 1000, 1),
            "drive_min": round(sum(lg["s"] for lg in legs) / 60)}


def self_test() -> dict:
    r = road_route([[12.9716, 77.5946], [12.9352, 77.6245]])       # Bengaluru: MG Road to Koramangala
    return {"ok": bool(r), "detail": f"{r['distance_km']} km, {r['drive_min']} min by road" if r else "no answer"}
