"""Append-only SHA-256 hash chain (README 17.4).

hash_n = SHA-256( canonical_json(seq_n, batch_id, type, payload, ts, prev_hash = hash_{n-1}) )

Payloads never carry names or phone numbers. Households appear only under the batch's fresh ID,
so the whole chain can be published and checked by anyone.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

GENESIS = "0" * 64


class LedgerEvent(BaseModel):
    seq: int
    batch_id: Optional[str] = None
    type: str
    payload: dict
    ts: str
    prev_hash: str
    hash: str


def _default(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, datetime):
        return o.isoformat()
    if isinstance(o, set):
        return sorted(o)
    if isinstance(o, BaseModel):
        return o.model_dump(mode="json")
    raise TypeError(f"not serialisable: {type(o)}")


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=_default)


def normalise(payload: dict) -> dict:
    """Round-trip through canonical JSON so stored payloads hash identically after reload."""
    return json.loads(canonical(payload))


def compute_hash(seq: int, batch_id: Optional[str], type_: str, payload: dict, ts: str, prev_hash: str) -> str:
    body = canonical({"seq": seq, "batch_id": batch_id, "type": type_, "payload": payload, "ts": ts,
                      "prev_hash": prev_hash})
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def make_event(chain: list[LedgerEvent], batch_id: Optional[str], type_: str, payload: dict,
               ts: datetime | str) -> LedgerEvent:
    seq = len(chain) + 1
    prev = chain[-1].hash if chain else GENESIS
    ts_s = ts.isoformat() if isinstance(ts, datetime) else ts
    p = normalise(payload)
    return LedgerEvent(seq=seq, batch_id=batch_id, type=type_, payload=p, ts=ts_s, prev_hash=prev,
                       hash=compute_hash(seq, batch_id, type_, p, ts_s, prev))


def verify(chain: list[LedgerEvent]) -> dict:
    prev = GENESIS
    for i, ev in enumerate(chain):
        if ev.seq != i + 1:
            return {"ok": False, "length": len(chain), "first_bad": ev.seq, "reason": "sequence gap"}
        if ev.prev_hash != prev:
            return {"ok": False, "length": len(chain), "first_bad": ev.seq, "reason": "broken link"}
        h = compute_hash(ev.seq, ev.batch_id, ev.type, ev.payload, ev.ts, ev.prev_hash)
        if h != ev.hash:
            return {"ok": False, "length": len(chain), "first_bad": ev.seq,
                    "reason": "row edited: stored hash no longer matches its contents"}
        prev = ev.hash
    return {"ok": True, "length": len(chain), "head": prev, "first_bad": None, "reason": ""}


def verify_hash(chain: list[LedgerEvent], h: str) -> dict:
    """GET /verify/{hash}: recompute from the first event and confirm this entry is present and unaltered."""
    pos = next((ev for ev in chain if ev.hash == h), None)
    if pos is None:
        return {"found": False, "ok": False, "reason": "no event with this hash"}
    res = verify(chain[: pos.seq])
    return {"found": True, "ok": res["ok"], "seq": pos.seq, "type": pos.type, "batch_id": pos.batch_id,
            "ts": pos.ts, "reason": res["reason"], "first_bad": res["first_bad"]}
