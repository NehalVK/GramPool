"""Weather for a delivery day, from Open-Meteo (free, no key; https://open-meteo.com, CC BY 4.0).

Used by the hub (cover the bags, fresh produce in the shade), the admin overview, the buyer's tracking page
("rain on the route, your bag may be a little late") and the truck's arrival times (a rain allowance).
Answers are kept 30 minutes; if Open-Meteo is down, the last answer (up to 6 hours old) is shown, marked old.
Each answer is also saved in the database, so every running copy of the site (several server processes, or serverless
instances) shows the forecast that whichever copy runs the background work fetched.
"""
from __future__ import annotations

import logging
import time
from datetime import date

from app.config import settings
from app.integrations import core

SERVICE = "open_meteo"
FRESH_S, KEEP_S = 30 * 60, 6 * 3600
log = logging.getLogger("grampool.weather")
_checked: dict[str, float] = {}             # place -> when this copy last looked in the database for it

# WMO weather codes (Open-Meteo's table) -> a short key the screens translate
_KIND = [((0,), "clear"), ((1, 2), "partly"), ((3,), "cloudy"), ((45, 48), "fog"), ((51, 53, 55, 56, 57), "drizzle"),
         ((61, 63, 66, 80, 81), "rain"), ((65, 67, 82), "heavy_rain"), ((71, 73, 75, 77, 85, 86), "snow"),
         ((95, 96, 99), "storm")]


def kind_of(code) -> str:
    try:
        c = int(code)
    except (TypeError, ValueError):
        return "unknown"
    for codes, k in _KIND:
        if c in codes:
            return k
    return "unknown"


def alerts_for(day: dict) -> list[dict]:
    """What a hub or a driver should do about one day's forecast. Plain rules, no guessing."""
    out = []
    k, prob, rain = day.get("kind"), day.get("rain_prob") or 0, day.get("rain_mm") or 0
    if k == "storm":
        out.append({"code": "storm", "level": "high"})
    if k == "heavy_rain" or (prob >= 70 and rain >= 10):
        out.append({"code": "heavy_rain", "level": "high"})
    elif k in ("rain", "drizzle") or prob >= 50 or rain >= 2:
        out.append({"code": "rain", "level": "medium"})
    if (day.get("tmax") or 0) >= 38:
        out.append({"code": "heat", "level": "medium"})
    if (day.get("wind_kmh") or 0) >= 45:
        out.append({"code": "wind", "level": "medium"})
    return out


def _parse(j: dict) -> dict | None:
    d = j.get("daily") or {}
    days = []
    for i, day in enumerate(d.get("time") or []):
        def v(name, i=i):
            arr = d.get(name) or []
            return arr[i] if i < len(arr) else None
        row = {"date": day, "code": v("weather_code"), "kind": kind_of(v("weather_code")),
               "tmax": v("temperature_2m_max"), "tmin": v("temperature_2m_min"), "rain_mm": v("precipitation_sum"),
               "rain_prob": v("precipitation_probability_max"), "wind_kmh": v("wind_speed_10m_max")}
        row["alerts"] = alerts_for(row)
        days.append(row)
    if not days:
        return None
    cur = j.get("current") or {}
    return {"source": "open-meteo", "timezone": j.get("timezone"),
            "current": {"time": cur.get("time"), "temp_c": cur.get("temperature_2m"), "code": cur.get("weather_code"),
                        "kind": kind_of(cur.get("weather_code")), "rain_mm": cur.get("precipitation"),
                        "wind_kmh": cur.get("wind_speed_10m")},
            "days": days}


def forecast(lat: float, lng: float, *, fresh: bool = False, network: bool = True, db=None) -> dict | None:
    """Today and the next two days for a place. None if Open-Meteo has never answered for it.
    network=False only reads what the background worker already fetched (for screens that must answer at once).
    db: the background worker's session, used to save the answer for the other copies of the site."""
    key = f"wx:{round(float(lat), 2)},{round(float(lng), 2)}"
    if not fresh:
        hit = core.memo_get(key) or _from_other_copies(key)
        if hit:
            return hit
    if not network:
        old = core.memo_get(key, stale=True)
        return {**old, "stale": True} if old else None
    r = core.call(SERVICE, "GET", f"{settings.open_meteo_url}/v1/forecast", params={
        "latitude": round(float(lat), 4), "longitude": round(float(lng), 4),
        "current": "temperature_2m,weather_code,precipitation,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,"
                 "precipitation_probability_max,wind_speed_10m_max",
        "timezone": "Asia/Kolkata", "forecast_days": 3}, force=fresh)
    out = _parse(r.body) if r is not None and r.ok and isinstance(r.body, dict) else None
    if out:
        out["fetched_at"] = time.time()
        core.memo_put(key, out, FRESH_S, KEEP_S)
        _share(key, out, db)
        return out
    old = core.memo_get(key, stale=True)
    return {**old, "stale": True} if old else None


def _from_other_copies(key: str) -> dict | None:
    """A newer forecast another copy of the site saved, at most one look a minute per place. Returns it while it is
    fresh; an older one is only kept, for the marked-old fallback."""
    t = time.time()
    if t - _checked.get(key, 0.0) < 60:
        return None
    _checked[key] = t
    try:
        from app.db import SessionLocal
        with SessionLocal() as s:
            v = core.db_get(s, key)
    except Exception:  # noqa: BLE001 - the screen then simply shows no weather
        return None
    if not isinstance(v, dict) or not v.get("fetched_at"):
        return None
    mine = core.memo_get(key, stale=True)
    age = t - float(v["fetched_at"])
    if (mine and float(mine.get("fetched_at", 0)) >= float(v["fetched_at"])) or age >= KEEP_S:
        return None
    core.memo_put(key, v, max(0.0, FRESH_S - age), KEEP_S - age)
    return v if age < FRESH_S else None


def _share(key: str, value: dict, db=None) -> None:
    try:
        if db is not None:
            with db.begin_nested():            # a clash with another copy's save must not undo the worker's round
                core.db_put(db, key, value, KEEP_S)
            return
        from app.db import SessionLocal
        with SessionLocal() as s:
            core.db_put(s, key, value, KEEP_S)
            s.commit()
    except Exception:  # noqa: BLE001 - this copy still has it in memory
        log.info("weather not saved for other copies: %s", key)


def today(lat: float, lng: float, on: date | None = None, *, network: bool = False) -> dict | None:
    """The forecast row for one date (default: today in India), with its alerts. By default only what the
    background worker already fetched, so no screen waits for Open-Meteo."""
    f = forecast(lat, lng, network=network)
    if not f:
        return None
    want = (on or _india_today()).isoformat()
    for d in f["days"]:
        if d["date"] == want:
            return {**d, "stale": bool(f.get("stale"))}
    return {**f["days"][0], "stale": bool(f.get("stale"))}


def rain_likely(day: dict | None) -> bool:
    return bool(day) and any(a["code"] in ("rain", "heavy_rain", "storm") for a in day.get("alerts", []))


def _india_today() -> date:
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


def self_test() -> dict:
    f = forecast(12.9716, 77.5946, fresh=True)           # Bengaluru
    return {"ok": bool(f and not f.get("stale")), "detail": (f"{f['current'].get('temp_c')} °C, "
            f"{len(f['days'])} days") if f else "no answer"}
