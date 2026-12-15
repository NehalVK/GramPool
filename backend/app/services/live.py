"""Server-Sent Events: each browser gets only the events meant for it.

Audiences: "admin", "hub:<hub id>", "user:<user id>", "seller:<seller id>". Events are published after the database
commit (see db.py). With several server processes each process only reaches its own browsers, so every screen also
refreshes on a timer; the stream only makes it instant.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import socket
import threading
import time
from dataclasses import dataclass, field
from datetime import timedelta

log = logging.getLogger("grampool.live")
# This running copy of the site. The random part keeps copies apart where every copy has the same host name and process
# number (serverless instances can); at most 37 characters, to fit the lease and live-event columns.
INSTANCE = f"{socket.gethostname()[:20]}:{os.getpid()}:{secrets.token_hex(4)}"


@dataclass
class _Client:
    audiences: set[str]
    queue: asyncio.Queue
    loop: asyncio.AbstractEventLoop


@dataclass
class Broker:
    clients: list[_Client] = field(default_factory=list)
    tickets: dict[str, tuple[float, set[str]]] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def ticket(self, audiences: set[str]) -> str:
        from app.config import settings
        if settings.serverless:      # the stream may open on another instance: a signed, short-lived ticket
            return _signed(audiences)
        t = secrets.token_urlsafe(24)
        with self.lock:
            cutoff = time.time()
            self.tickets = {k: v for k, v in self.tickets.items() if v[0] > cutoff}
            self.tickets[t] = (time.time() + 60, audiences)
        return t

    def redeem(self, t: str) -> set[str] | None:
        from app.config import settings
        if settings.serverless:
            return _check(t)
        with self.lock:
            v = self.tickets.pop(t, None)
        if not v or v[0] < time.time():
            return None
        return v[1]

    def subscribe(self, audiences: set[str]) -> _Client:
        c = _Client(audiences, asyncio.Queue(maxsize=200), asyncio.get_running_loop())
        with self.lock:
            self.clients.append(c)
        return c

    def unsubscribe(self, c: _Client) -> None:
        with self.lock:
            if c in self.clients:
                self.clients.remove(c)

    def publish(self, topic: str, data: dict, audience: list[str]) -> None:
        self.deliver(json.dumps({"topic": topic, "data": data, "ts": time.time()}, default=str), set(audience))

    def deliver(self, msg: str, aud: set[str]) -> None:
        with self.lock:
            targets = [c for c in self.clients if c.audiences & aud]
        for c in targets:
            try:
                c.loop.call_soon_threadsafe(_put, c.queue, msg)
            except RuntimeError:        # the browser's loop is gone
                self.unsubscribe(c)


def _mac(payload: bytes) -> str:
    from app.config import settings
    key = hashlib.sha256(("live-ticket:" + settings.secret_key).encode()).digest()
    return base64.urlsafe_b64encode(hmac.new(key, payload, hashlib.sha256).digest()).decode().rstrip("=")


def _signed(audiences: set[str], seconds: int = 60) -> str:
    payload = json.dumps({"a": sorted(audiences), "e": int(time.time()) + seconds}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=") + "." + _mac(payload)


def _check(t: str) -> set[str] | None:
    try:
        body, mac = t.split(".", 1)
        payload = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        if not hmac.compare_digest(mac, _mac(payload)):
            return None
        data = json.loads(payload)
        if int(data["e"]) < time.time():
            return None
        return set(data["a"])
    except Exception:  # noqa: BLE001 - any malformed ticket is simply refused
        return None


def outbox_row(topic: str, data: dict, audience: list[str]):
    from app.models import LiveEvent
    return LiveEvent(origin=INSTANCE, audience=json.dumps(sorted(set(audience))),
                     message=json.dumps({"topic": topic, "data": data, "ts": time.time()}, default=str))


_relay_lock = threading.Lock()
_relay: dict = {"after": None, "last": 0.0, "seen": {}}


def relay_now(min_gap: float = 2.0) -> int:
    """Serverless: pass on to this copy's screens the live updates that other copies saved. At most every `min_gap`
    seconds; returns how many were passed on. Blocking (call it from a worker thread)."""
    from app.config import settings
    if not settings.serverless or time.monotonic() - _relay["last"] < min_gap or not _relay_lock.acquire(blocking=False):
        return 0
    try:
        from sqlalchemy import select

        from app.db import SessionLocal, now
        from app.models import LiveEvent
        _relay["last"] = time.monotonic()
        t = now()
        after = _relay["after"]
        _relay["after"] = t
        if after is None or (t - after).total_seconds() > 30:
            return 0                       # a copy that was quiet starts from now: no stale positions or old news
        with SessionLocal() as db:         # 15 s of overlap: a slow commit can land after a later one
            rows = db.execute(select(LiveEvent.id, LiveEvent.audience, LiveEvent.message)
                              .where(LiveEvent.created_at >= after - timedelta(seconds=15),
                                     LiveEvent.origin != INSTANCE)
                              .order_by(LiveEvent.id).limit(500)).all()
        seen, sent = _relay["seen"], 0
        for rid, aud, msg in rows:
            if rid not in seen:
                seen[rid] = t
                broker.deliver(msg, set(json.loads(aud)))
                sent += 1
        cutoff = t - timedelta(seconds=60)
        _relay["seen"] = {k: v for k, v in seen.items() if v > cutoff}
        return sent
    except Exception:  # noqa: BLE001 - screens still refresh on their own timers
        log.exception("live relay failed")
        return 0
    finally:
        _relay_lock.release()


def _put(q: asyncio.Queue, msg: str) -> None:
    if q.full():
        try:
            q.get_nowait()
        except asyncio.QueueEmpty:
            pass
    q.put_nowait(msg)


broker = Broker()
