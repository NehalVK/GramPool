"""Background work, every few seconds: send messages, run the agents, move sample orders in, push truck
positions to the screens, and keep the outside services' answers fresh (weather, road routes, translations). A database lease makes sure only one process does this at a time.

On a normal server a thread does this. On serverless hosting (Vercel Functions) nothing runs between requests, so
the same round runs inside requests instead (`round_now`): every few seconds while a screen has its live stream open,
and after a page refresh when nothing has run for a while. The lease still allows one round at a time.
"""
from __future__ import annotations

import logging
import threading
import time

from datetime import timedelta

from sqlalchemy import delete, select

from app.config import settings
from app.db import SessionLocal, emit, now
from app.models import Lease, LiveEvent, Run
from app.services import agents, demo, live, notify, runs

log = logging.getLogger("grampool.worker")
ME = live.INSTANCE
# Serverless instances come and go: a shorter lease lets another one carry on soon after the holder goes quiet
LEASE_SECONDS = 12 if settings.serverless else 30


def _lease(db) -> float | None:
    """Take or renew the lease. Returns the seconds since the last round (by any process), or None when another
    process holds the lease."""
    row = db.get(Lease, "worker")
    t = now()
    if row is None:
        db.add(Lease(name="worker", holder=ME, expires_at=t + timedelta(seconds=LEASE_SECONDS)))
        db.commit()
        return settings.worker_seconds
    if row.holder == ME or row.expires_at < t:
        since = (t - (row.expires_at - timedelta(seconds=LEASE_SECONDS))).total_seconds()
        row.holder, row.expires_at = ME, t + timedelta(seconds=LEASE_SECONDS)
        db.commit()
        return max(0.0, since)
    return None


def tick(db, since: float | None = None) -> dict:
    out = {"messages": notify.send_pending(db)}
    out.update(agents.tick(db))
    db.commit()                    # messages and agent steps are saved before any outside service is asked
    try:
        from app.integrations import upkeep
        out.update(upkeep.tick(db))
        db.commit()
    except Exception:  # noqa: BLE001 - outside services must never stop messages, agents or trucks
        log.exception("outside-service upkeep failed")
        db.rollback()
    # one sample house every round; when rounds come irregularly (serverless), catch up at the same pace
    catch_up = 1 if since is None else max(1, min(8, round(since / max(settings.worker_seconds, 1))))
    out["demo_paid"] = demo.pay_next(db, catch_up) if settings.demo_tools else 0
    for run in db.scalars(select(Run).where(Run.state == "on_route")):
        pos = runs.position(db, run)
        if pos:
            emit(db, "truck", {"truck": run.truck_id, "run": run.id, **pos},
                 ["admin", f"hub:{run.hub_id}"] + runs._owner_audience(db, run))
    if settings.serverless:          # passed-on live updates are needed for a minute at most
        db.execute(delete(LiveEvent).where(LiveEvent.created_at < now() - timedelta(minutes=5)))
    db.commit()
    return out


def beat() -> None:
    """Serverless: what an open live stream does every few seconds (in a worker thread): one round of background
    work when it is due, then the live updates other copies of the site saved."""
    round_now(settings.worker_seconds)
    live.relay_now(2.0)


class Worker(threading.Thread):
    def __init__(self) -> None:
        super().__init__(name="grampool-worker", daemon=True)
        self.stop = threading.Event()

    def run(self) -> None:
        while not self.stop.is_set():
            try:
                with SessionLocal() as db:
                    if _lease(db) is not None:
                        tick(db)
            except Exception:  # noqa: BLE001 - one bad tick must not stop the loop
                log.exception("background tick failed")
            self.stop.wait(settings.worker_seconds)


def start() -> Worker | None:
    if not settings.worker or settings.serverless:
        return None
    w = Worker()
    w.start()
    return w


_last_round = 0.0
_round_lock = threading.Lock()


def round_now(min_gap: float) -> bool:
    """Serverless: one round of background work inside a request, at most every `min_gap` seconds in this instance.
    Blocking (call it from a worker thread); returns True when a round ran."""
    global _last_round
    if not settings.worker or time.monotonic() - _last_round < min_gap or not _round_lock.acquire(blocking=False):
        return False
    try:
        _last_round = time.monotonic()
        with SessionLocal() as db:
            since = _lease(db)
            if since is None:
                return False
            tick(db, since)
            return True
    except Exception:  # noqa: BLE001 - a failed round must never fail the request that carried it
        log.exception("background round failed")
        return False
    finally:
        _round_lock.release()


