"""Escrow: one entry per order, in paise. Every movement is also a ledger event.

Invariant (checked by audit()): for every entry, held = released + refunded + still held, and the moves add up to
the entry's totals. Money is released to GramPool only for goods the household confirmed.
Payments are in test mode until a payment partner is connected: no real money moves.
"""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import new_id
from app.models import EscrowEntry, EscrowMove, Order
from app.services import ledger


class EscrowError(ValueError):
    pass


def entry(db: Session, order: Order) -> EscrowEntry | None:
    return db.scalar(select(EscrowEntry).where(EscrowEntry.order_id == order.id))


def remaining(e: EscrowEntry) -> int:
    return e.held_paise - e.released_paise - e.refunded_paise


def _move(db: Session, e: EscrowEntry, order: Order, kind: str, paise: int, reason: str,
          approval_id: str | None = None) -> None:
    ev = ledger.append(db, f"ESCROW_{kind.upper()}", {"order": order.id, "batch_id": order.anon_id or None,
                                                       "paise": paise, "reason": reason, "approval": approval_id},
                       run_id=order.run_id)
    db.add(EscrowMove(escrow_id=e.id, kind=kind, paise=paise, reason=reason[:200], approval_id=approval_id,
                      ledger_seq=ev.seq))
    left = remaining(e)
    e.state = "held" if left > 0 else ("released" if e.released_paise and not e.refunded_paise else
                                       "refunded" if e.refunded_paise and not e.released_paise else "closed")


def hold(db: Session, order: Order, payer_id: str | None, paise: int, method: str = "upi_test",
         payer_phone: str = "") -> EscrowEntry:
    if paise <= 0:
        raise EscrowError("Nothing to pay")
    e = entry(db, order)
    if e is None:
        e = EscrowEntry(id=new_id("esc"), order_id=order.id, payer_id=payer_id, method=method)
        db.add(e)
        db.flush()
    elif remaining(e) > 0:
        raise EscrowError("This order is already paid")
    e.payer_id, e.method, e.payer_phone = payer_id, method, payer_phone
    e.held_paise += paise
    _move(db, e, order, "hold", paise, "Paid into escrow at the ceiling price")
    return e


def refund(db: Session, order: Order, paise: int, reason: str, approval_id: str | None = None) -> int:
    e = entry(db, order)
    if e is None or paise <= 0:
        return 0
    paise = min(paise, remaining(e))
    if paise <= 0:
        return 0
    e.refunded_paise += paise
    _move(db, e, order, "refund", paise, reason, approval_id)
    return paise


def release(db: Session, order: Order, paise: int, reason: str) -> int:
    e = entry(db, order)
    if e is None or paise <= 0:
        return 0
    if paise > remaining(e):
        raise EscrowError("Cannot release more than is held")
    e.released_paise += paise
    _move(db, e, order, "release", paise, reason)
    return paise


def reverse(db: Session, order: Order, paise: int, reason: str, approval_id: str | None = None) -> int:
    """A refund after delivery: money already released goes back to the payer (and is recovered from the seller)."""
    e = entry(db, order)
    if e is None or paise <= 0:
        return 0
    paise = min(paise, e.released_paise)
    e.released_paise -= paise
    e.refunded_paise += paise
    _move(db, e, order, "reverse", paise, reason, approval_id)
    return paise


def audit(db: Session) -> dict:
    """Recompute every entry from its moves. Returns the problems found (none expected)."""
    sums: dict[str, dict[str, int]] = {}
    for eid, kind, total in db.execute(select(EscrowMove.escrow_id, EscrowMove.kind, func.sum(EscrowMove.paise))
                                       .group_by(EscrowMove.escrow_id, EscrowMove.kind)):
        sums.setdefault(eid, {})[kind] = int(total or 0)
    problems = []
    held = released = refunded = 0
    for e in db.scalars(select(EscrowEntry)):
        s = sums.get(e.id, {})
        rel = s.get("release", 0) - s.get("reverse", 0)
        ref = s.get("refund", 0) + s.get("reverse", 0)
        if s.get("hold", 0) != e.held_paise or rel != e.released_paise or ref != e.refunded_paise:
            problems.append(f"{e.order_id}: moves do not add up to the entry")
        if remaining(e) < 0:
            problems.append(f"{e.order_id}: more paid out than was held")
        held += e.held_paise
        released += e.released_paise
        refunded += e.refunded_paise
    return {"ok": not problems, "problems": problems[:20], "held_paise": held, "released_paise": released,
            "refunded_paise": refunded, "still_held_paise": held - released - refunded}
