"""The public, hash-chained ledger (README 17.4). Payloads never carry names or phone numbers."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import iso, next_number, now
from app.ledger import chain
from app.models import LedgerEvent


def append(db: Session, type_: str, payload: dict, run_id: str | None = None) -> LedgerEvent:
    seq = next_number(db, "ledger")          # row lock: one writer extends the chain at a time
    prev = db.scalar(select(LedgerEvent.hash).where(LedgerEvent.seq == seq - 1)) if seq > 1 else chain.GENESIS
    ts = iso(now())
    p = chain.normalise(payload)
    ev = LedgerEvent(seq=seq, run_id=run_id, type=type_, payload=p, ts=ts, prev_hash=prev or chain.GENESIS,
                     hash=chain.compute_hash(seq, run_id, type_, p, ts, prev or chain.GENESIS))
    db.add(ev)
    db.flush()
    return ev


def _events(db: Session, upto: int | None = None) -> list[chain.LedgerEvent]:
    q = select(LedgerEvent).order_by(LedgerEvent.seq)
    if upto:
        q = q.where(LedgerEvent.seq <= upto)
    return [chain.LedgerEvent(seq=e.seq, batch_id=e.run_id, type=e.type, payload=e.payload, ts=e.ts,
                              prev_hash=e.prev_hash, hash=e.hash) for e in db.scalars(q)]


def verify(db: Session) -> dict:
    return chain.verify(_events(db))


def verify_hash(db: Session, h: str) -> dict:
    row = db.scalar(select(LedgerEvent).where(LedgerEvent.hash == h))
    if row is None:
        return {"found": False, "ok": False, "reason": "no record with this code"}
    res = chain.verify(_events(db, row.seq))
    return {"found": True, "ok": res["ok"], "seq": row.seq, "type": row.type, "run_id": row.run_id, "ts": row.ts,
            "reason": res["reason"]}


def head(db: Session) -> dict:
    row = db.scalar(select(LedgerEvent).order_by(LedgerEvent.seq.desc()).limit(1))
    return {"seq": row.seq if row else 0, "hash": row.hash if row else chain.GENESIS}
