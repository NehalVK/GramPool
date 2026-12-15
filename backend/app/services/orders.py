"""Households, carts and orders.

A buyer orders for their own home. A helper orders for the people they help (and for themselves), choosing each
person's delivery address. Paying blocks the ceiling price in escrow; when a truck is confirmed the final price is
fixed and the difference goes straight back; the money is paid out only when the household confirms its bag.
"""
from __future__ import annotations

import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog import service as cat
from app.core import rules as R
from app.db import emit, iso, new_id, now
from app.models import Bag, Case, Household, Hub, Order, OrderLine, Run, User
from app.pricing import openbook as ob
from app.integrations import digipin
from app.services import escrow, geo, groups, ledger, notify
from app.services import settings as gs


class OrderError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ------------------------------------------------------------------------------------------------ households
def households_of(db: Session, user: User) -> list[Household]:
    return list(db.scalars(select(Household).where(Household.owner_id == user.id, Household.active.is_(True))
                           .order_by(Household.kind.desc(), Household.created_at)))


def household_for(db: Session, user: User, hid: str) -> Household:
    hh = db.get(Household, hid)
    if hh is None or not hh.active or hh.owner_id != user.id:
        raise OrderError("Not found", 404)
    if user.role == "buyer" and hh.kind != "self":
        raise OrderError("Not found", 404)
    return hh


def own_home(db: Session, user: User) -> Household | None:
    return db.scalar(select(Household).where(Household.owner_id == user.id, Household.kind == "self",
                                            Household.active.is_(True)))


def save_household(db: Session, user: User, d: dict, hh: Household | None = None, *, kind: str = "self") -> Household:
    lat, lng = geo.check_point(d.get("lat"), d.get("lng"))
    name = (d.get("name") or (user.name if kind == "self" else "")).strip()[:80]
    if not name:
        raise OrderError("Give the name of the person this delivery is for")
    phone = user.phone
    if kind == "helped":
        from app.services.auth import AuthError, normalize_phone
        try:
            phone = normalize_phone(d.get("phone") or "")
        except AuthError as ex:
            raise OrderError(str(ex)) from None
    place = (d.get("place_name") or "").strip()[:200]
    if not place:
        found = geo.reverse(db, lat, lng, user.language)
        place = found["place_name"] if found else geo.coords_label(lat, lng)
    notify_pref = d.get("notify") or ("app" if kind == "self" else "sms_call")
    if notify_pref not in ("app", "sms", "sms_call"):
        notify_pref = "sms"
    if hh is not None:
        busy = db.scalar(select(Order.id).where(Order.household_id == hh.id,
                                                Order.state.in_(("frozen", "packed", "out"))))
        if busy and (abs(hh.lat - lat) > 1e-6 or abs(hh.lng - lng) > 1e-6):
            raise OrderError("A truck is already planned for this address. Change it after delivery.")
    else:
        hh = Household(id=new_id("h"), owner_id=user.id, kind=kind, name=name, lat=lat, lng=lng)
        db.add(hh)
    hh.name, hh.phone, hh.lat, hh.lng = name, phone, lat, lng
    hh.accuracy_m = float(d["accuracy"]) if d.get("accuracy") not in (None, "") else None
    hh.place_name = place
    hh.address_line = (d.get("address_line") or "").strip()[:200]
    hh.landmark = (d.get("landmark") or "").strip()[:120]
    hh.pincode = "".join(c for c in str(d.get("pincode") or "") if c.isdigit())[:6]
    hh.language = d.get("language") if d.get("language") in ("en", "kn", "hi") else (hh.language or user.language)
    hh.notify = notify_pref
    hub = geo.nearest_hub(db, lat, lng)
    old_hub, hh.hub_id = hh.hub_id, hub.id if hub else None
    db.flush()
    for o in db.scalars(select(Order).where(Order.household_id == hh.id, Order.state.in_(("cart", "paid")))):
        o.hub_id = hh.hub_id
    db.flush()
    for h in {old_hub, hh.hub_id} - {None}:
        groups.refresh(db, h)
    return hh


def household_view(db: Session, hh: Household) -> dict:
    hub = db.get(Hub, hh.hub_id) if hh.hub_id else None
    return {"id": hh.id, "kind": hh.kind, "name": hh.name, "phone": hh.phone, "language": hh.language,
            "lat": hh.lat, "lng": hh.lng, "place_name": hh.place_name, "address_line": hh.address_line,
            "landmark": hh.landmark, "pincode": hh.pincode, "notify": hh.notify, "served": bool(hub),
            "digipin": digipin.safe(hh.lat, hh.lng),
            "hub": {"id": hub.id, "name": hub.name, "place_name": hub.place_name} if hub else None}


# ------------------------------------------------------------------------------------------------ cart
def cart_of(db: Session, hh: Household, user: User, create: bool = True) -> Order | None:
    o = db.scalar(select(Order).where(Order.household_id == hh.id, Order.state == "cart"))
    if o is None and create:
        o = Order(id=new_id("o"), household_id=hh.id, placed_by=user.id, hub_id=hh.hub_id, state="cart")
        db.add(o)
        db.flush()
    return o


def lines_of(db: Session, order: Order) -> list[OrderLine]:
    return list(db.scalars(select(OrderLine).where(OrderLine.order_id == order.id).order_by(OrderLine.id)))


def _hub_tier(db: Session, hub_id: str | None) -> tuple[float, int]:
    if not hub_id:
        return 0.0, 1
    kg = groups.hub_kg(db, hub_id)
    return kg, max(1, ob.price_tier(kg))


def set_qty(db: Session, hh: Household, user: User, sku_id: str, qty: int, add: bool = False) -> Order:
    st = cat.state(db)
    it = st.items.get(sku_id)
    if it is None or it.status != "live":
        raise OrderError("This product is not in the shop", 404)
    o = cart_of(db, hh, user)
    line = db.scalar(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.sku_id == sku_id))
    want = (line.qty if line else 0) + qty if add else qty
    if want < 0 or want > 99:
        raise OrderError("Choose between 1 and 99")
    if want == 0:
        if line:
            db.delete(line)
    else:
        _, tier = _hub_tier(db, hh.hub_id)
        if not st.orderable(sku_id, tier):
            raise OrderError("This product cannot be ordered yet: no seller's price is below the village price", 409)
        if line:
            line.qty = want
        else:
            db.add(OrderLine(order_id=o.id, sku_id=sku_id, qty=want))
    o.placed_by = user.id
    db.flush()
    return o


def clear_cart(db: Session, hh: Household, user: User) -> None:
    o = cart_of(db, hh, user, create=False)
    if o:
        for ln in lines_of(db, o):
            db.delete(ln)
        db.flush()


def _ceilings(db: Session, order: Order) -> tuple[int, float, list[str]]:
    st = cat.state(db)
    _, tier = _hub_tier(db, order.hub_id)
    total, kg, problems = 0, 0.0, []
    for ln in lines_of(db, order):
        it = st.items.get(ln.sku_id)
        if it is None or not st.orderable(ln.sku_id, tier):
            problems.append(ln.sku_id)
            continue
        ln.ceiling_paise = st.ceiling[ln.sku_id] * 100
        total += ln.ceiling_paise * ln.qty
        kg += it.grams * ln.qty / 1000
    return total, round(kg, 3), problems


def pay(db: Session, hh: Household, user: User | None, method: str = "upi_test", *, payer_phone: str = "",
        order: Order | None = None) -> Order:
    if method not in R.PAYMENT_METHODS:
        raise OrderError("Choose a payment method")
    o = order or db.scalar(select(Order).where(Order.household_id == hh.id, Order.state == "cart"))
    if o is None or not lines_of(db, o):
        raise OrderError("Your cart is empty")
    if not hh.hub_id:
        raise OrderError("GramPool does not deliver to this address yet. We will tell you when a hub opens nearby.", 409)
    o.hub_id = hh.hub_id
    total, kg, problems = _ceilings(db, o)
    if problems:
        raise OrderError("Some products in the cart cannot be ordered right now. Remove them and try again.", 409)
    if total > R.ORDER_MAX_RS * 100:
        raise OrderError(f"One order can be at most ₹{R.ORDER_MAX_RS:,}. Make a smaller order.")
    rules = gs.get(db)
    o.ceiling_paise, o.kg = total, kg
    o.state, o.paid_at = "paid", now()
    o.deadline_at = o.paid_at + timedelta(days=int(rules["pool_days"]))
    o.wait_choice, o.wait_asked_at = "", None
    o.anon_id = secrets.token_hex(3).upper()
    escrow.hold(db, o, user.id if user else None, total, method, payer_phone=payer_phone or (user.phone if user else ""))
    ledger.append(db, "ORDER_PAID", {"order": o.id, "batch_id": o.anon_id, "hub": o.hub_id, "kg": kg,
                                     "ceiling_paise": total})
    notify.tell_household(db, hh, "paid", {"amount": f"{total / 100:,.0f}", "order": o.anon_id}, ref=o.id)
    emit(db, "orders", {"order": o.id, "state": o.state, "hub_id": o.hub_id}, ["admin", f"hub:{o.hub_id}",
                                                                              f"user:{hh.owner_id}"])
    db.flush()
    groups.refresh(db, o.hub_id)
    return o


def pay_link(db: Session, hh: Household, helper: User) -> dict:
    """A helper asks the person to pay from their own phone: an SMS with a payment link."""
    o = db.scalar(select(Order).where(Order.household_id == hh.id, Order.state == "cart"))
    if o is None or not lines_of(db, o):
        raise OrderError("The cart is empty")
    if not hh.hub_id:
        raise OrderError("GramPool does not deliver to this address yet.", 409)
    total, _, problems = _ceilings(db, o)
    if problems:
        raise OrderError("Some products cannot be ordered right now. Remove them first.", 409)
    o.pay_token = o.pay_token or secrets.token_urlsafe(16)
    o.pay_link_sent_at = now()
    from app.config import settings
    link = f"{settings.public_url}/pay/{o.pay_token}"
    notify.queue(db, hh.phone, "pay_link", hh.language, {"helper": helper.name or "Your helper",
                                                         "amount": f"{total / 100:,.0f}", "link": link},
                 household_id=hh.id, ref=o.id)
    db.flush()
    return {"sent_to": hh.phone, "link": link, "amount_rs": total / 100}


def withdraw(db: Session, o: Order, user: User) -> Order:
    if o.state != "paid":
        raise OrderError("A truck is already confirmed for this order: it can no longer be withdrawn", 409)
    back = escrow.refund(db, o, escrow.remaining(escrow.entry(db, o)), "Withdrawn before the truck was confirmed")
    ledger.append(db, "ORDER_WITHDRAWN", {"order": o.id, "batch_id": o.anon_id, "paise": back})
    o.state, o.paid_at, o.deadline_at, o.anon_id, o.pay_token = "cart", None, None, "", None
    existing = cart_of(db, db.get(Household, o.household_id), user, create=False)
    if existing and existing.id != o.id:          # merge back into the open cart
        for ln in lines_of(db, o):
            other = db.scalar(select(OrderLine).where(OrderLine.order_id == existing.id, OrderLine.sku_id == ln.sku_id))
            if other:
                other.qty = min(99, other.qty + ln.qty)
                db.delete(ln)
            else:
                ln.order_id = existing.id
        db.flush()
        db.delete(o)
        o = existing
    hh = db.get(Household, o.household_id)
    notify.tell_household(db, hh, "refund", {"amount": f"{back / 100:,.0f}", "reason": ""}, ref=o.id)
    db.flush()
    groups.refresh(db, hh.hub_id)
    return o


def choose_wait(db: Session, o: Order, choice: str) -> Order:
    if o.state != "paid":
        raise OrderError("This order is no longer waiting", 409)
    if choice == "wait":
        rules = gs.get(db)
        o.deadline_at = now() + timedelta(days=int(rules["pool_days"]))
        o.wait_choice, o.wait_asked_at = "wait", None
        ledger.append(db, "ORDER_WAITS", {"order": o.id, "batch_id": o.anon_id})
        return o
    if choice == "refund":
        user = db.get(User, o.placed_by)
        return withdraw(db, o, user)
    raise OrderError("Choose wait or refund")


# ------------------------------------------------------------------------------------------------ delivery
def confirm_bag(db: Session, o: Order, how: str, problem_items: list[dict] | None = None, text: str = "",
                by: str = "") -> Order:
    """The household confirms its own bag (in the app, or by giving its code to the driver)."""
    if o.state != "out":
        raise OrderError("This bag is not out for delivery yet", 409)
    lines = {ln.sku_id: ln for ln in lines_of(db, o)}
    held_back = 0
    items = []
    for p in problem_items or []:
        ln = lines.get(p.get("sku_id"))
        q = int(p.get("qty") or 0)
        if ln and 0 < q <= ln.filled - ln.problem_qty:
            ln.problem_qty += q
            held_back += ln.final_paise * q
            items.append({"sku_id": ln.sku_id, "qty": q})
    good = sum(ln.final_paise * ln.filled for ln in lines.values()) - held_back
    if good > 0:
        escrow.release(db, o, good, "Household confirmed its bag")
    o.state, o.delivered_at = ("problem" if items else "delivered"), now()
    bag = db.scalar(select(Bag).where(Bag.order_id == o.id))
    if bag:
        bag.state, bag.delivered_at, bag.delivered_how = "delivered", now(), how
    ledger.append(db, "BAG_CONFIRMED", {"order": o.id, "batch_id": o.anon_id, "how": how,
                                        "released_paise": good, "held_paise": held_back}, run_id=o.run_id)
    hh = db.get(Household, o.household_id)
    notify.tell_household(db, hh, "delivered", {"amount": f"{good / 100:,.0f}"}, ref=o.id, call="call_done")
    if items:
        case = Case(id=new_id("case"), kind="damaged", order_id=o.id, items=items, text=text[:1000],
                    amount_paise=held_back, opened_by=by or "household")
        db.add(case)
        notify.tell_household(db, hh, "problem", {"order": o.anon_id}, ref=o.id)
    emit(db, "orders", {"order": o.id, "state": o.state, "run_id": o.run_id},
         ["admin", f"hub:{o.hub_id}", f"user:{hh.owner_id}"])
    db.flush()
    from app.services import runs
    runs.maybe_finish(db, o.run_id)
    return o


def report_problem(db: Session, o: Order, user: User, items: list[dict], kind: str, text: str) -> Case:
    """After delivery: within 2 days. The money for those items comes back after the case is decided."""
    if o.state not in ("delivered", "problem"):
        raise OrderError("You can report a problem after your bag is delivered", 409)
    if o.delivered_at and now() - o.delivered_at > timedelta(hours=R.DELIVERY_WINDOW_H):
        raise OrderError("Problems must be reported within 2 days of delivery", 409)
    if kind not in ("damaged", "missing", "wrong", "quality"):
        kind = "quality"
    lines = {ln.sku_id: ln for ln in lines_of(db, o)}
    chosen, amount = [], 0
    for p in items or []:
        ln = lines.get(p.get("sku_id"))
        q = int(p.get("qty") or 0)
        if ln and 0 < q <= ln.filled - ln.problem_qty - ln.refunded_qty:
            ln.problem_qty += q
            amount += ln.final_paise * q
            chosen.append({"sku_id": ln.sku_id, "qty": q})
    if not chosen:
        raise OrderError("Choose the items and how many had a problem")
    case = Case(id=new_id("case"), kind=kind, order_id=o.id, items=chosen, text=(text or "")[:1000],
                amount_paise=amount, opened_by=user.id)
    db.add(case)
    o.state = "problem"
    hh = db.get(Household, o.household_id)
    notify.tell_household(db, hh, "problem", {"order": o.anon_id}, ref=o.id)
    ledger.append(db, "PROBLEM_REPORTED", {"order": o.id, "batch_id": o.anon_id, "kind": kind,
                                           "paise": amount}, run_id=o.run_id)
    emit(db, "cases", {"case": case.id, "order": o.id}, ["admin"])
    db.flush()
    return case


# ------------------------------------------------------------------------------------------------ views
STEPS = ("paid", "frozen", "packed", "out", "delivered")


def order_view(db: Session, o: Order, lang: str, *, for_owner: bool = True) -> dict:
    st = cat.state(db)
    hub_kg, tier = _hub_tier(db, o.hub_id)
    lines = []
    now_total = 0
    for ln in lines_of(db, o):
        it = st.items.get(ln.sku_id)
        now_rs = cat.now_price(st, ln.sku_id, hub_kg) if it else None
        if now_rs:
            now_total += now_rs * ln.qty
        lines.append({
            "sku_id": ln.sku_id, "qty": ln.qty, "name": (it.name.get(lang) or it.name["en"]) if it else ln.sku_id,
            "pack": (it.pack.get(lang) or it.pack.get("en", "")) if it else "", "icon": it.icon if it else "Package",
            "color": it.color if it else "#475569", "fresh": bool(it and it.fresh), **cat.look(it),
            "ceiling_rs": (ln.ceiling_paise or (st.ceiling.get(ln.sku_id, 0) * 100)) / 100,
            "final_rs": ln.final_paise / 100 if ln.final_paise else None, "now_rs": now_rs,
            "filled": ln.filled, "refunded_qty": ln.refunded_qty, "problem_qty": ln.problem_qty,
            "orderable": bool(it and st.orderable(ln.sku_id, tier)), "local_rs": it.local_rs if it else None,
        })
    e = escrow.entry(db, o)
    hh = db.get(Household, o.household_id)
    run = db.get(Run, o.run_id) if o.run_id else None
    done = {"paid": bool(o.paid_at), "frozen": bool(o.frozen_at), "packed": o.state in ("packed", "out", "delivered",
                                                                                    "problem"),
            "out": o.state in ("out", "delivered", "problem"), "delivered": o.state in ("delivered", "problem")}
    out = {
        "id": o.id, "state": o.state, "anon_id": o.anon_id, "household": household_view(db, hh) if hh else None,
        "lines": lines, "created_at": iso(o.created_at), "paid_at": iso(o.paid_at), "frozen_at": iso(o.frozen_at),
        "delivered_at": iso(o.delivered_at), "deadline_at": iso(o.deadline_at), "wait_choice": o.wait_choice,
        "totals": {"ceiling_rs": o.ceiling_paise / 100 if o.ceiling_paise else sum(ln["ceiling_rs"] * ln["qty"] for ln in lines),
                   "final_rs": o.final_paise / 100 if o.final_paise else None, "now_rs": now_total,
                   "local_rs": sum((ln["local_rs"] or 0) * ln["qty"] for ln in lines), "kg": o.kg},
        "money": {"held_rs": e.held_paise / 100, "released_rs": e.released_paise / 100,
                  "refunded_rs": e.refunded_paise / 100, "still_held_rs": escrow.remaining(e) / 100,
                  "method": e.method} if e else None,
        "steps": [{"key": k, "done": done[k]} for k in STEPS],
        "run": {"id": run.id, "number": run.number, "state": run.state} if run else None,
        "can": {"withdraw": o.state == "paid", "confirm": o.state == "out",
                "problem": o.state in ("delivered", "problem") and bool(o.delivered_at) and
                now() - o.delivered_at <= timedelta(hours=R.DELIVERY_WINDOW_H),
                "wait_choice": o.state == "paid" and o.wait_choice == "asked"},
    }
    if for_owner and o.state in ("frozen", "packed", "out"):
        out["delivery_code"] = o.delivery_code
    return out


def cart_view(db: Session, hh: Household, user: User, lang: str) -> dict:
    o = cart_of(db, hh, user, create=False)
    hub_kg, tier = _hub_tier(db, hh.hub_id)
    if o is None:
        return {"order_id": None, "lines": [], "totals": {"ceiling_rs": 0, "now_rs": 0, "local_rs": 0, "kg": 0},
                "served": bool(hh.hub_id), "hub_kg": hub_kg}
    v = order_view(db, o, lang)
    kg = 0.0
    st = cat.state(db)
    for ln in v["lines"]:
        it = st.items.get(ln["sku_id"])
        kg += (it.grams if it else 0) * ln["qty"] / 1000
    v["totals"]["kg"] = round(kg, 2)
    return {"order_id": o.id, "lines": v["lines"], "totals": v["totals"], "served": bool(hh.hub_id),
            "hub_kg": hub_kg, "pay_link_sent_at": iso(o.pay_link_sent_at)}
