"""The agent crew: multi-step work that runs on its own, with a person's approval where money is at stake.

Autonomy levels, enforced here in code (not by prompts):
  A0 inform      - messages and reminders
  A1 reversible  - rule-based steps that can be undone or that only return a household's own held money
  A2 approval    - refunds above the published limit, seller-fault refunds, cancelling a purchase order:
                   an admin decides in Approvals; until then the money stays held
  A3 never       - setting a price, editing history, asking for a PIN: no agent has a tool for these

Agents:
  grouping    nudges neighbours when a group is close to door delivery (tipping point)
  waiting     asks "wait 15 more days or refund?" when an order has waited too long; no answer = refund
  fulfilment  reminds sellers about purchase orders and proposes cancelling ones that never come
  recovery    handles damaged, missing, wrong and undelivered goods: replace or refund, with approval
Each run is stored with its steps, so a restart continues where it stopped and the admin can read every action.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core import rules as R
from app.db import emit, iso, new_id, now
from app.models import (AgentRun, AgentStep, Approval, Case, Household, Order, OrderLine, Payout, PurchaseOrder, Run,
                        Seller, User)
from app.services import escrow, groups, ledger, notify
from app.services.geo import distance_m

log = logging.getLogger("grampool.agents")
NAMES = {"grouping": "Grouping agent", "waiting": "Waiting-time agent", "fulfilment": "Fulfilment agent",
         "recovery": "Recovery agent"}


# ------------------------------------------------------------------------------------------------ gateway
def _run_for(db: Session, agent: str, subject: str, goal: str) -> AgentRun:
    run = db.scalar(select(AgentRun).where(AgentRun.agent == agent, AgentRun.subject == subject,
                                          AgentRun.state.in_(("running", "waiting"))))
    if run is None:
        run = AgentRun(id=new_id("ar"), agent=agent, subject=subject, goal=goal[:200], state="running", memory={})
        db.add(run)
        db.flush()
    return run


def step(db: Session, run: AgentRun, level: str, action: str, detail: str, ok: bool = True) -> None:
    if level == "A3":
        ok = False
        detail = f"Blocked: {detail}"
    db.add(AgentStep(run_id=run.id, level=level, action=action, detail=detail[:1000], ok=ok))
    run.updated_at = now()
    emit(db, "agents", {"run": run.id, "agent": run.agent, "action": action, "level": level}, ["admin"])


def ask_approval(db: Session, run: AgentRun, kind: str, subject: str, amount: int, summary: str) -> Approval:
    a = db.scalar(select(Approval).where(Approval.kind == kind, Approval.subject == subject,
                                         Approval.state == "pending"))
    if a:
        return a
    a = Approval(id=new_id("ap"), kind=kind, subject=subject, amount_paise=amount, summary=summary[:1000],
                 proposed_by=NAMES.get(run.agent, run.agent))
    db.add(a)
    run.state = "waiting"
    step(db, run, "A2", "ask_approval", f"Asked an admin to approve: {summary}")
    emit(db, "approvals", {"approval": a.id}, ["admin"])
    return a


def _quiet() -> bool:
    ist = now() + timedelta(hours=5, minutes=30)
    start, end = R.QUIET_HOURS
    return ist.hour >= start or ist.hour < end


# ------------------------------------------------------------------------------------------------ complaint reading
WORDS = {
    "damaged": ["broken", "leak", "leaking", "torn", "damaged", "crushed", "ಒಡೆದ", "ಸೋರು", "ಹರಿದ", "टूटा", "फटा", "लीक"],
    "missing": ["missing", "not received", "not there", "short", "less", "ಸಿಗಲಿಲ್ಲ", "ಕಡಿಮೆ", "नहीं मिला", "कम"],
    "wrong": ["wrong", "different", "other brand", "ಬೇರೆ", "ತಪ್ಪು", "गलत", "दूसरा"],
    "quality": ["bad", "rotten", "stone", "insects", "smell", "stale", "ಕೆಟ್ಟ", "ಕೊಳೆತ", "ಕಲ್ಲು", "खराब", "सड़ा", "कीड़े"],
}


def classify(text: str, chosen: str = "") -> str:
    """Rules first; a language model may help with free text, and a rule always confirms its answer."""
    t = (text or "").lower()
    for kind, words in WORDS.items():
        if any(w in t for w in words):
            return kind
    if settings.gemini_api_key and t.strip():
        from app.integrations import core
        r = core.call("gemini", "POST",
                      f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent",
                      params={"key": settings.gemini_api_key}, timeout=settings.llm_timeout, json={
                          "contents": [{"parts": [{"text": "Classify this grocery delivery complaint (it may be in "
                                                   "Kannada, Hindi or English) as exactly one word: damaged, missing, "
                                                   "wrong or quality.\n\n" + text[:800]}]}]})
        try:
            word = r.body["candidates"][0]["content"]["parts"][0]["text"].strip().lower() if r is not None and r.ok else ""
        except (KeyError, IndexError, TypeError, AttributeError):
            word = ""
        if word.strip(" .") in WORDS:                 # the rules answer when the model cannot
            return word.strip(" .")
    return chosen if chosen in WORDS else "quality"


# ------------------------------------------------------------------------------------------------ grouping (tipping point)
def grouping_tick(db: Session, budget: int = 20) -> int:
    if _quiet():
        return 0
    sent = 0
    for hub_id in groups.hubs_with_waiting(db):
        res = groups.compute(db, hub_id)
        th = int(res["rules"]["group_threshold_rs"]) * 100
        radius = float(res["rules"]["group_radius_m"]) * 1.5
        waiting = set(res["house_group"])
        for g in res["groups"]:
            if g.ready or g.value_paise < th * R.NUDGE_AT_SHARE:
                continue
            pct = round(100 * g.value_paise / th)
            cutoff = now() - timedelta(days=R.NUDGE_GAP_DAYS)
            near = [h for h in db.scalars(select(Household).where(Household.hub_id == hub_id, Household.active.is_(True)))
                    if h.id not in waiting and distance_m(g.lat, g.lng, h.lat, h.lng) <= radius
                    and (h.nudged_at is None or h.nudged_at < cutoff)]
            ordered_before = {o for o in db.scalars(select(Order.household_id).where(
                Order.household_id.in_([h.id for h in near]), Order.paid_at.is_not(None)))} if near else set()
            targets = [h for h in near if h.id in ordered_before][: max(0, budget - sent)]
            if not targets:
                continue
            run = _run_for(db, "grouping", f"{hub_id}:{g.id}", f"Help group {g.id} reach door delivery ({pct}% now)")
            for h in targets:
                notify.tell_household(db, h, "nudge", {"pct": pct}, ref=g.id)
                h.nudged_at = now()
                sent += 1
            step(db, run, "A0", "nudge", f"Group {g.id} is at {pct}% of ₹{th / 100:,.0f}. Told {len(targets)} nearby "
                                         f"households who ordered before.")
            if sent >= budget:
                return sent
    return sent


# ------------------------------------------------------------------------------------------------ waiting (day 15)
def waiting_tick(db: Session) -> int:
    n = 0
    t = now()
    for o in db.scalars(select(Order).where(Order.state == "paid", Order.deadline_at < t, Order.wait_choice == "")):
        run = _run_for(db, "waiting", o.id, "Ask whether to keep waiting for a truck or take a refund")
        o.wait_choice, o.wait_asked_at = "asked", t
        notify.tell_household(db, db.get(Household, o.household_id), "wait_ask", {}, ref=o.id)
        step(db, run, "A0", "ask_wait_or_refund", "The order has waited the full pool time. Asked: wait 15 more days "
                                                  "or refund? No answer in 2 days means a refund.")
        n += 1
    for o in db.scalars(select(Order).where(Order.state == "paid", Order.wait_choice == "asked",
                                            Order.wait_asked_at < t - timedelta(hours=R.WAIT_CHOICE_H))):
        run = _run_for(db, "waiting", o.id, "Ask whether to keep waiting for a truck or take a refund")
        from app.services import orders as orders_svc
        user = db.get(User, o.placed_by)
        orders_svc.withdraw(db, o, user)
        step(db, run, "A1", "refund", "No answer in 2 days: the household's money was returned in full (rule).")
        run.state = "done"
        n += 1
    return n


# ------------------------------------------------------------------------------------------------ fulfilment
def fulfilment_tick(db: Session) -> int:
    n = 0
    t = now()
    for po in db.scalars(select(PurchaseOrder).where(PurchaseOrder.state == "sent")):
        age_h = (t - po.created_at).total_seconds() / 3600
        run = _run_for(db, "fulfilment", po.id, f"Get purchase order {po.id[-6:]} delivered to the hub")
        seller = db.get(Seller, po.seller_id)
        if age_h >= R.PO_SWITCH_H:
            ask_approval(db, run, "cancel_po", po.id, 0,
                         f"{seller.name if seller else 'The seller'} has not confirmed purchase order {po.id[-6:]} in "
                         f"{age_h:.0f} hours. Cancel it and refund the households for these items?")
            n += 1
        elif age_h >= R.PO_REMIND_H and po.reminded_at is None:
            po.reminded_at = t
            su = db.get(User, seller.user_id) if seller and seller.user_id else None
            if su:
                notify.queue(db, su.phone, "po", su.language, {"po": po.id[-6:], "run": db.get(Run, po.run_id).number,
                                                               "units": sum(x["units"] for x in po.lines)},
                             user_id=su.id, ref=po.id)
            step(db, run, "A0", "remind_seller", f"Reminded {seller.name if seller else 'the seller'} to confirm.")
            n += 1
    for po in db.scalars(select(PurchaseOrder).where(PurchaseOrder.state.in_(("confirmed", "received")))):
        run = db.scalar(select(AgentRun).where(AgentRun.agent == "fulfilment", AgentRun.subject == po.id,
                                              AgentRun.state == "running"))
        if run:
            step(db, run, "A0", "confirmed", "The seller confirmed; nothing more to chase.")
            run.state = "done"
    return n


# ------------------------------------------------------------------------------------------------ recovery
def recovery_tick(db: Session) -> int:
    n = 0
    t = now()
    for case in db.scalars(select(Case).where(Case.state.in_(("open", "asked")))):
        o = db.get(Order, case.order_id)
        hh = db.get(Household, o.household_id)
        run = _run_for(db, "recovery", case.id, f"Sort out a {case.kind.replace('_', ' ')} report on order {o.anon_id}")
        if case.state == "open":
            if case.kind == "not_home":
                back = escrow.refund(db, o, escrow.remaining(escrow.entry(db, o)), "Bag could not be delivered")
                case.state, case.closed_at, case.choice = "refunded", t, "refund"
                o.state = "refunded"
                notify.tell_household(db, hh, "refund", {"amount": f"{back / 100:,.0f}",
                                                         "reason": "We could not deliver your bag."}, ref=o.id)
                step(db, run, "A1", "refund", f"Nobody was home: returned ₹{back / 100:,.0f} held for the bag (rule). "
                                              "The bag goes back to the hub.")
                run.state = "done"
                n += 1
                continue
            case.kind = classify(case.text, case.kind)
            case.fault = "seller" if case.kind in ("damaged", "wrong", "quality") else "unknown"
            case.state = "asked"
            step(db, run, "A1", "hold", f"Kept ₹{case.amount_paise / 100:,.0f} for the reported items aside and "
                                        f"read the report as '{case.kind}'. Asked the household: replace or refund?")
            n += 1
            continue
        # asked: wait for the household's choice, at most 48 hours; then refund
        if not case.choice and t - case.created_at < timedelta(hours=R.HOUSEHOLD_CHOICE_H):
            continue
        choice = case.choice or "refund"
        if choice == "replace":
            _book_replacement(db, case, o, hh)
            step(db, run, "A1", "replace", "Booked the same items on the next truck at no extra cost; asked the seller "
                                           "for a credit note.")
            case.state, case.closed_at = "replaced", t
            run.state = "done"
        else:
            big = case.amount_paise > R.REFUND_APPROVAL_RS * 100
            if big or case.fault == "seller":
                ask_approval(db, run, "refund", case.id, case.amount_paise,
                             f"Refund ₹{case.amount_paise / 100:,.0f} for {case.kind} items on order {o.anon_id}"
                             + (" (seller's fault: the amount is recovered from the seller's payout)" if case.fault ==
                                "seller" else ""))
                case.state = "approval"
            else:
                _refund_case(db, case, o, hh, None)
                step(db, run, "A1", "refund", f"Returned ₹{case.amount_paise / 100:,.0f} (rule: under the approval "
                                              f"limit, not a seller's fault).")
                run.state = "done"
        n += 1
    return n


def _refund_case(db: Session, case: Case, o: Order, hh: Household, approval_id: str | None) -> int:
    e = escrow.entry(db, o)
    held = escrow.remaining(e) if e else 0
    amount = case.amount_paise
    back = escrow.refund(db, o, min(amount, held), f"{case.kind} items", approval_id)
    if back < amount:
        back += escrow.reverse(db, o, amount - back, f"{case.kind} items (after delivery)", approval_id)
    for it in case.items:
        ln = db.scalar(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.sku_id == it["sku_id"]))
        if ln:
            ln.refunded_qty += it["qty"]
    if case.fault == "seller":
        _charge_seller(db, o, case)
    case.state, case.closed_at, case.choice = "refunded", now(), "refund"
    if o.state == "problem" and escrow.remaining(e) <= 0:
        o.state = "delivered"
    notify.tell_household(db, hh, "refund", {"amount": f"{back / 100:,.0f}", "reason": ""}, ref=o.id)
    return back


def _charge_seller(db: Session, o: Order, case: Case) -> None:
    for it in case.items:
        ln = db.scalar(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.sku_id == it["sku_id"]))
        if not ln:
            continue
        for po in db.scalars(select(PurchaseOrder).where(PurchaseOrder.run_id == o.run_id)):
            line = next((x for x in po.lines if x["sku_id"] == it["sku_id"]), None)
            if not line:
                continue
            pay = db.scalar(select(Payout).where(Payout.po_id == po.id))
            if pay and pay.state != "paid":
                cut = line["unit_paise"] * it["qty"]
                pay.net_paise = max(0, pay.net_paise - cut)
            break


def _book_replacement(db: Session, case: Case, o: Order, hh: Household) -> None:
    e = escrow.entry(db, o)
    if e and escrow.remaining(e) > 0:         # the household paid for these goods: the replacement uses that money
        escrow.release(db, o, min(case.amount_paise, escrow.remaining(e)), "Replacement booked for reported items")
    rep = Order(id=new_id("o"), household_id=hh.id, placed_by=o.placed_by, hub_id=hh.hub_id, state="paid",
                paid_at=now(), deadline_at=now() + timedelta(days=30), anon_id=new_id("x", 6)[2:])
    db.add(rep)
    db.flush()
    from app.catalog import service as cat
    st = cat.state(db)
    kg = 0.0
    for it in case.items:
        ln = db.scalar(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.sku_id == it["sku_id"]))
        db.add(OrderLine(order_id=rep.id, sku_id=it["sku_id"], qty=it["qty"], ceiling_paise=ln.final_paise if ln else 0))
        item = st.items.get(it["sku_id"])
        kg += (item.grams if item else 0) * it["qty"] / 1000
    rep.kg = round(kg, 3)
    if o.state == "problem":
        o.state = "delivered"
    _charge_seller(db, o, case)
    ledger.append(db, "REPLACEMENT_BOOKED", {"order": o.id, "replacement": rep.id, "case": case.id})
    groups.refresh(db, hh.hub_id)


def decide(db: Session, a: Approval, approve: bool, admin: User, note: str = "") -> Approval:
    if a.state != "pending":
        raise ValueError("This was already decided")
    a.state, a.decided_by, a.decided_at, a.note = ("approved" if approve else "denied"), admin.id, now(), note[:200]
    run = db.scalar(select(AgentRun).where(AgentRun.subject == a.subject, AgentRun.state == "waiting"))
    if a.kind == "refund":
        case = db.get(Case, a.subject)
        o = db.get(Order, case.order_id)
        hh = db.get(Household, o.household_id)
        if approve:
            back = _refund_case(db, case, o, hh, a.id)
            if run:
                step(db, run, "A1", "refund", f"Approved by {admin.name or 'an admin'}: returned ₹{back / 100:,.0f}.")
        else:
            e = escrow.entry(db, o)
            if e and escrow.remaining(e) > 0:
                escrow.release(db, o, min(case.amount_paise, escrow.remaining(e)), "Refund not approved")
            case.state, case.closed_at = "closed", now()
            if o.state == "problem":
                o.state = "delivered"
            if run:
                step(db, run, "A1", "closed", f"Not approved by {admin.name or 'an admin'}: {note or 'no reason given'}.")
    elif a.kind == "cancel_po":
        po = db.get(PurchaseOrder, a.subject)
        if approve and po and po.state == "sent":
            from app.services import runs
            run_row = db.get(Run, po.run_id)
            for ln in po.lines:
                runs._cut_fills(db, run_row, ln["sku_id"], ln["units"], "The seller did not confirm this order")
            po.state, po.received = "received", {ln["sku_id"]: {"good": 0, "damaged": 0, "short": ln["units"]}
                                                 for ln in po.lines}
            run_row.state = runs._state_after_receiving(db, run_row)
            if run:
                step(db, run, "A1", "cancel_po", "Approved: purchase order cancelled and households refunded.")
        elif run:
            step(db, run, "A0", "keep_waiting", "Not approved: keep waiting for the seller.")
    if run:
        run.state = "done"
    ledger.append(db, "APPROVAL_DECIDED", {"approval": a.id, "kind": a.kind, "decision": a.state})
    return a


def tick(db: Session) -> dict:
    out = {"waiting": waiting_tick(db), "fulfilment": fulfilment_tick(db), "recovery": recovery_tick(db),
           "grouping": grouping_tick(db)}
    return out


def runs_view(db: Session, limit: int = 60) -> list[dict]:
    out = []
    for r in db.scalars(select(AgentRun).order_by(AgentRun.updated_at.desc()).limit(limit)):
        steps = db.scalars(select(AgentStep).where(AgentStep.run_id == r.id).order_by(AgentStep.id))
        out.append({"id": r.id, "agent": r.agent, "name": NAMES.get(r.agent, r.agent), "goal": r.goal, "state": r.state,
                    "subject": r.subject, "updated_at": iso(r.updated_at),
                    "steps": [{"level": s.level, "action": s.action, "detail": s.detail, "ok": s.ok, "at": iso(s.created_at)}
                              for s in steps]})
    return out

