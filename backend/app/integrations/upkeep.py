"""Background work for the outside services. Runs in the worker, so no screen ever waits for an outside service:

- weather for every hub, refreshed every 20 minutes;
- road distances and driving times for each truck load (one load per tick: the public route server is shared);
- English for problem reports written in Kannada or Hindi;
- old cache rows swept every hour.
"""
from __future__ import annotations

import hashlib
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations import core, routing, translate, weather
from app.models import Case, Hub, Run

_last = {"weather": 0.0, "sweep": 0.0}
_road_failed: dict[str, float] = {}
_tr_failed: dict[str, float] = {}
ROAD_TTL = 14 * 86400


def road_key(run: Run) -> str:
    h = hashlib.sha256(repr(run.path or []).encode()).hexdigest()[:16]
    return f"road:{run.id}:{h}"


def road_of(db: Session, run: Run) -> dict | None:
    """The stored road route for a truck load (legs line up with run.path), or None."""
    if not run.path or len(run.path) < 2:
        return None
    v = core.db_get(db, road_key(run))
    return v if isinstance(v, dict) and len(v.get("legs") or []) == len(run.path) - 1 else None


def translation_key(case: Case) -> str:
    return "case_en:" + case.id + ":" + hashlib.sha256(case.text.encode()).hexdigest()[:12]


def english_of(db: Session, case: Case) -> dict | None:
    if not translate.needs_english(case.text):
        return None
    return core.db_get(db, translation_key(case))


def tick(db: Session) -> dict:
    out: dict = {}
    if not core.enabled():
        return out
    t = time.time()
    refresh = t - _last["weather"] > 1200
    if refresh:
        _last["weather"] = t
    n = 0
    for h in db.scalars(select(Hub).where(Hub.active.is_(True))):
        # every 20 minutes for every hub, and at once for a new hub (the short-circuit in core stops retries
        # against a service that keeps failing)
        if refresh or weather.forecast(h.lat, h.lng, network=False) is None:
            if weather.forecast(h.lat, h.lng, db=db):
                n += 1
    if n:
        out["weather_hubs"] = n

    for run in db.scalars(select(Run).where(Run.state.in_(("confirmed", "packing", "loaded", "on_route")))
                          .order_by(Run.created_at)):
        if road_of(db, run) is not None or t - _road_failed.get(run.id, 0) < 600:
            continue
        road = routing.road_route(run.path)
        if road is None:
            _road_failed[run.id] = t
        else:
            core.db_put(db, road_key(run), road, ROAD_TTL)
            out["road"] = run.id
        break                                   # one truck load per tick

    done = 0
    for case in db.scalars(select(Case).where(Case.text != "").order_by(Case.created_at.desc()).limit(30)):
        if done >= 3:
            break
        if not translate.needs_english(case.text) or english_of(db, case) is not None:
            continue
        if t - _tr_failed.get(case.id, 0) < 900:
            continue
        tr = translate.to_english(case.text)
        if tr:
            core.db_put(db, translation_key(case), tr, 365 * 86400)
            done += 1
        else:
            _tr_failed[case.id] = t
    if done:
        out["translated"] = done

    if t - _last["sweep"] > 3600:
        _last["sweep"] = t
        out["cache_swept"] = core.db_sweep(db)
    return out
