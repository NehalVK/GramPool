"""Shared plumbing for every outside service.

- One way to call out: a time limit, an honest User-Agent, JSON in and out.
- A short-circuit: after three failures in a row a service is skipped for a while (30 s, doubling up to 5 min), so a
  slow or broken service never makes a page hang.
- Two small caches: one in memory (weather, PIN codes, IFSC, barcodes) and one in the database (road routes for a
  truck, translations of problem reports), which survives restarts.
- The live status the admin's Integrations page shows: calls, failures, last success, last error, last time taken.

Every caller copes with None. An outside service being slow or down never stops an order, a delivery or a payment.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import asdict, dataclass
from datetime import timedelta
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.db import now

log = logging.getLogger("grampool.integrations")
VERSION = "4.0.0"
_lock = threading.Lock()
_transport: httpx.BaseTransport | None = None        # tests install an httpx.MockTransport here


def user_agent() -> str:
    contact = f"; {settings.geo_contact}" if settings.geo_contact else ""
    return f"GramPool/{VERSION} (+{settings.public_url}{contact})"


def set_transport(transport: httpx.BaseTransport | None, *, clear: bool = True) -> None:
    """Tests: answer every outside call from a MockTransport instead of the network."""
    global _transport
    _transport = transport
    if clear:
        reset()


# ------------------------------------------------------------------------------------------------ status
@dataclass
class Status:
    calls: int = 0
    failures: int = 0
    streak: int = 0                    # failures in a row
    last_ok_at: float | None = None
    last_error_at: float | None = None
    last_error: str = ""
    last_ms: int | None = None
    skip_until: float = 0.0            # short-circuit


_status: dict[str, Status] = {}


def reset() -> None:
    with _lock:
        _status.clear()
        _memo.clear()


def record(service: str, ok: bool, ms: int | None = None, error: str = "") -> None:
    with _lock:
        s = _status.setdefault(service, Status())
        s.calls += 1
        if ms is not None:
            s.last_ms = ms
        if ok:
            s.streak, s.skip_until, s.last_ok_at = 0, 0.0, time.time()
        else:
            s.failures += 1
            s.streak += 1
            s.last_error, s.last_error_at = error[:240], time.time()
            if s.streak >= 3:
                s.skip_until = time.time() + min(300.0, 30.0 * 2 ** (s.streak - 3))


def snapshot(service: str) -> dict:
    with _lock:
        s = _status.get(service)
        out = asdict(s if s is not None else Status())
    out["skipping"] = out.pop("skip_until") > time.time()
    return out


def enabled() -> bool:
    return settings.external_apis or _transport is not None


def available(service: str) -> bool:
    if not enabled():
        return False
    with _lock:
        s = _status.get(service)
        return not (s and s.skip_until > time.time())


# ------------------------------------------------------------------------------------------------ calling out
class Reply:
    __slots__ = ("status", "body", "ms")

    def __init__(self, status: int, body: Any, ms: int):
        self.status, self.body, self.ms = status, body, ms

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


def call(service: str, method: str, url: str, *, params: dict | None = None, json: Any = None, data: dict | None = None,
         headers: dict | None = None, auth: tuple[str, str] | None = None, timeout: float = 6.0,
         expected: tuple[int, ...] = (), force: bool = False) -> Reply | None:
    """Call an outside service. None when it could not be reached (or is being skipped after repeated failures).
    Status codes in `expected` (for example 404 for "no such IFSC") count as a working service."""
    if not (force and enabled()) and not available(service):
        return None
    h = {"User-Agent": user_agent(), "Accept": "application/json", **(headers or {})}
    t0 = time.perf_counter()
    try:
        with httpx.Client(transport=_transport, timeout=timeout, follow_redirects=True) as c:
            r = c.request(method, url, params=params, json=json, data=data, headers=h, auth=auth)
    except Exception as ex:  # noqa: BLE001 - no network, DNS, TLS, timeouts: all mean "not now"
        record(service, False, None, f"{type(ex).__name__}: {str(ex)[:160]}")
        log.info("%s unreachable: %s", service, ex)
        return None
    ms = int((time.perf_counter() - t0) * 1000)
    try:
        body: Any = r.json()
    except ValueError:
        body = r.text[:2000]
    if r.status_code < 400 or r.status_code in expected:
        record(service, True, ms)
    else:
        record(service, False, ms, f"HTTP {r.status_code}: {str(body)[:160]}")
        log.info("%s answered %s", service, r.status_code)
    return Reply(r.status_code, body, ms)


# ------------------------------------------------------------------------------------------------ caches
_memo: dict[str, tuple[float, float, Any]] = {}       # key -> (fresh until, keep until, value)
_MEMO_MAX = 4000


def memo_get(key: str, *, stale: bool = False) -> Any:
    with _lock:
        hit = _memo.get(key)
    if not hit:
        return None
    fresh_until, keep_until, value = hit
    t = time.time()
    if t <= fresh_until or (stale and t <= keep_until):
        return value
    return None


def memo_put(key: str, value: Any, ttl_s: float, keep_s: float | None = None) -> None:
    t = time.time()
    with _lock:
        if len(_memo) >= _MEMO_MAX:                    # drop the oldest tenth
            for k in sorted(_memo, key=lambda k: _memo[k][0])[: _MEMO_MAX // 10]:
                _memo.pop(k, None)
        _memo[key] = (t + ttl_s, t + max(ttl_s, keep_s or ttl_s), value)


def db_get(db: Session, key: str) -> Any:
    from app.models import ApiCache
    row = db.get(ApiCache, key[:200])
    return row.value if row is not None and row.expires_at > now() else None


def db_put(db: Session, key: str, value: Any, ttl_s: float) -> None:
    """Only the background worker writes here (one writer), so there is no race on the key."""
    from app.models import ApiCache
    row = db.get(ApiCache, key[:200])
    exp = now() + timedelta(seconds=ttl_s)
    if row is None:
        db.add(ApiCache(key=key[:200], value=value, expires_at=exp))
    else:
        row.value, row.expires_at = value, exp
    db.flush()


def db_sweep(db: Session) -> int:
    from sqlalchemy import delete

    from app.models import ApiCache
    res = db.execute(delete(ApiCache).where(ApiCache.expires_at < now()))
    return int(res.rowcount or 0)
