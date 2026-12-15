"""Shop, households, carts and orders, for buyers (their own home) and helpers (the people they help).

Every route checks that the household belongs to the signed-in account: nobody can see or change anyone else's.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import lang_of, role
from app.catalog import service as cat
from app.catalog.parser import Parser, readback
from app.db import get_db, iso
from app.models import Case, Household, Order, OrderLine, User
from app.pricing import openbook as ob
from app.services import groups, orders, runs

router = APIRouter(prefix="/api")
people = role("buyer", "helper")


def _hh(db: Session, user: User, hid: str | None) -> Household | None:
    if not hid:
        return orders.own_home(db, user) if user.role == "buyer" else None
    return orders.household_for(db, user, hid)


def _order(db: Session, user: User, oid: str) -> tuple[Order, Household]:
    o = db.get(Order, oid)
    if o is None:
        raise HTTPException(404, "Not found")
    orders.household_for(db, user, o.household_id)
    return o, db.get(Household, o.household_id)


# ------------------------------------------------------------------------------------------------ shop
@router.get("/shop/aisles")
def aisles(request: Request, user: User = Depends(people)):
    return {"aisles": cat.aisles(lang_of(request, user))}


def _hub_numbers(db: Session, hh: Household | None) -> tuple[float, int]:
    if hh is None or not hh.hub_id:
        return 0.0, 1
    kg = groups.hub_kg(db, hh.hub_id)
    return kg, max(1, ob.price_tier(kg))


@router.get("/shop/items")
def items(request: Request, aisle: str = "", q: str = "", household: str = "", user: User = Depends(people),
          db: Session = Depends(get_db)):
    lang = lang_of(request, user)
    hh = _hh(db, user, household)
    kg, tier = _hub_numbers(db, hh)
    st = cat.state(db)
    found = None
    if q.strip():
        res = st.index().search(q.strip()[:80], lang)
        found = res.as_dict()
        pool = [st.items[i] for i in res.skus if i in st.items]
        if not pool and res.types:
            pool = [i for i in st.items.values() if i.type_id in res.types]
    else:
        pool = [i for i in st.items.values() if (not aisle or i.aisle == aisle)]
    cards = [cat.item_card(st, i, lang, kg, tier) for i in pool if i.status == "live"]
    if not q:
        cards = [c for c in cards if not c["excluded"]]
        cards.sort(key=lambda c: (not c["orderable"], c["type_id"], c["brand"], c["grams"]))
    return {"items": cards[:120], "found": found, "hub_kg": kg, "tier": tier}


@router.get("/shop/items/{sku_id}")
def item(sku_id: str, request: Request, household: str = "", user: User = Depends(people), db: Session = Depends(get_db)):
    lang = lang_of(request, user)
    st = cat.state(db)
    it = st.items.get(sku_id)
    if it is None or it.status != "live":
        raise HTTPException(404, "This product is not in the shop")
    kg, tier = _hub_numbers(db, _hh(db, user, household))
    return cat.item_detail(st, it, lang, kg, tier)


# ------------------------------------------------------------------------------------------------ households
class PlaceIn(BaseModel):
    name: str = Field("", max_length=80)
    phone: str = Field("", max_length=20)
    language: str = Field("en", pattern="^(en|kn|hi)$")
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy: float | None = Field(None, ge=0, le=100000)
    place_name: str = Field("", max_length=200)
    address_line: str = Field("", max_length=200)
    landmark: str = Field("", max_length=120)
    pincode: str = Field("", max_length=6)
    notify: str = Field("sms_call", pattern="^(app|sms|sms_call)$")


@router.get("/households")
def list_households(user: User = Depends(people), db: Session = Depends(get_db)):
    out = []
    for hh in orders.households_of(db, user):
        v = orders.household_view(db, hh)
        o = db.scalar(select(Order).where(Order.household_id == hh.id, Order.state.in_(
            ("paid", "frozen", "packed", "out", "problem"))).order_by(Order.created_at.desc()))
        v["active_order"] = {"id": o.id, "state": o.state} if o else None
        cart = orders.cart_of(db, hh, user, create=False)
        v["cart_count"] = int(db.scalar(select(func.coalesce(func.sum(OrderLine.qty), 0)).where(
            OrderLine.order_id == cart.id)) or 0) if cart else 0
        out.append(v)
    return {"households": out}


@router.post("/households")
def add_person(body: PlaceIn, user: User = Depends(role("helper")), db: Session = Depends(get_db)):
    if len(orders.households_of(db, user)) >= 30:
        raise HTTPException(409, "You can help up to 30 people")
    hh = orders.save_household(db, user, body.model_dump(), kind="helped")
    db.commit()
    return orders.household_view(db, hh)


@router.patch("/households/{hid}")
def edit_household(hid: str, body: PlaceIn, user: User = Depends(people), db: Session = Depends(get_db)):
    hh = orders.household_for(db, user, hid)
    data = body.model_dump()
    if hh.kind == "self":
        data["name"] = data.get("name") or user.name
    orders.save_household(db, user, data, hh, kind=hh.kind)
    db.commit()
    return orders.household_view(db, hh)


@router.delete("/households/{hid}")
def remove_person(hid: str, user: User = Depends(role("helper")), db: Session = Depends(get_db)):
    hh = orders.household_for(db, user, hid)
    if hh.kind != "helped":
        raise HTTPException(409, "This is your own home")
    if db.scalar(select(Order.id).where(Order.household_id == hh.id, Order.state.in_(
            ("paid", "frozen", "packed", "out", "problem")))):
        raise HTTPException(409, "This person has an order on its way. Remove them after it is delivered.")
    hh.active = False
    db.commit()
    return {"ok": True}


@router.get("/households/{hid}/home")
def home(hid: str, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    lang = lang_of(request, user)
    hh = orders.household_for(db, user, hid)
    active = list(db.scalars(select(Order).where(Order.household_id == hh.id, Order.state.in_(
        ("paid", "frozen", "packed", "out", "problem"))).order_by(Order.created_at.desc())))
    out_orders = []
    for o in active:
        v = orders.order_view(db, o, lang)
        v["tracking"] = runs.tracking(db, o)
        out_orders.append(v)
    asks = [{"id": c.id, "order": o.id, "kind": c.kind} for o in active
            for c in db.scalars(select(Case).where(Case.order_id == o.id, Case.state == "asked", Case.choice == ""))]
    usual = _usual(db, hh)
    st = cat.state(db)
    kg, tier = _hub_numbers(db, hh)
    return {"household": orders.household_view(db, hh), "group": groups.for_household(db, hh), "orders": out_orders,
            "asks": asks, "usual": [cat.item_card(st, st.items[s], lang, kg, tier) for s in usual if s in st.items][:8]}


def _usual(db: Session, hh: Household) -> list[str]:
    q = (select(OrderLine.sku_id, func.count()).join(Order, Order.id == OrderLine.order_id)
         .where(Order.household_id == hh.id, Order.paid_at.is_not(None)).group_by(OrderLine.sku_id)
         .order_by(func.count().desc()).limit(12))
    return [s for s, _ in db.execute(q)]


# ------------------------------------------------------------------------------------------------ cart
class LineIn(BaseModel):
    sku_id: str = Field(min_length=1, max_length=40)
    qty: int = Field(ge=0, le=99)


@router.get("/households/{hid}/cart")
def get_cart(hid: str, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    hh = orders.household_for(db, user, hid)
    return orders.cart_view(db, hh, user, lang_of(request, user))


@router.put("/households/{hid}/cart")
def set_line(hid: str, body: LineIn, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    hh = orders.household_for(db, user, hid)
    orders.set_qty(db, hh, user, body.sku_id, body.qty)
    db.commit()
    return orders.cart_view(db, hh, user, lang_of(request, user))


@router.post("/households/{hid}/cart/add")
def add_line(hid: str, body: LineIn, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    hh = orders.household_for(db, user, hid)
    orders.set_qty(db, hh, user, body.sku_id, max(1, body.qty), add=True)
    db.commit()
    return orders.cart_view(db, hh, user, lang_of(request, user))


@router.delete("/households/{hid}/cart")
def clear_cart(hid: str, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    hh = orders.household_for(db, user, hid)
    orders.clear_cart(db, hh, user)
    db.commit()
    return orders.cart_view(db, hh, user, lang_of(request, user))


class VoiceIn(BaseModel):
    text: str = Field(min_length=1, max_length=400)
    apply: bool = True


@router.post("/households/{hid}/cart/voice")
def voice(hid: str, body: VoiceIn, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    """Turn what was said ("enne ondu tin, atta ondu chila") into cart changes; ask when more than one pack fits."""
    lang = lang_of(request, user)
    hh = orders.household_for(db, user, hid)
    st = cat.state(db)
    kg, tier = _hub_numbers(db, hh)
    live = [i for i in st.items.values() if i.status == "live"]
    cart = orders.cart_of(db, hh, user, create=False)
    row = {ln.sku_id: ln.qty for ln in orders.lines_of(db, cart)} if cart else {}
    usual = {s: 1 for s in _usual(db, hh)}
    res = Parser(live, usual=usual, row=row, lang=lang, index=st.index()).parse(body.text)
    applied, blocked = [], []
    for e in res.edits:
        if e.op == "split":
            continue
        if not st.orderable(e.item_id, tier) and not (e.op == "set" and e.qty == 0):
            blocked.append(e.item_id)
            continue
        if body.apply:
            if e.op == "set":
                orders.set_qty(db, hh, user, e.item_id, int(e.qty))
            else:
                orders.set_qty(db, hh, user, e.item_id, max(1, int(round(e.qty))), add=True)
        applied.append({"sku_id": e.item_id, "op": e.op, "qty": e.qty, "why": e.why})
    if body.apply:
        db.commit()
    return {"applied": applied, "questions": res.questions, "unknown": res.unknown, "blocked": blocked,
            "readback": readback([e for e in res.edits if e.item_id not in blocked and e.op != "split"], st.items, lang, {}),
            "cart": orders.cart_view(db, hh, user, lang)}


class PayIn(BaseModel):
    method: str = Field("upi_test", pattern="^upi_test$")


@router.post("/households/{hid}/pay")
def pay(hid: str, body: PayIn, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    hh = orders.household_for(db, user, hid)
    o = orders.pay(db, hh, user, body.method)
    db.commit()
    return orders.order_view(db, o, lang_of(request, user))


@router.post("/households/{hid}/pay-link")
def pay_link(hid: str, user: User = Depends(role("helper")), db: Session = Depends(get_db)):
    hh = orders.household_for(db, user, hid)
    if hh.kind != "helped":
        raise HTTPException(409, "Pay for your own home in the app")
    out = orders.pay_link(db, hh, user)
    db.commit()
    return out


# ------------------------------------------------------------------------------------------------ orders
@router.get("/households/{hid}/orders")
def list_orders(hid: str, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    lang = lang_of(request, user)
    hh = orders.household_for(db, user, hid)
    rows = db.scalars(select(Order).where(Order.household_id == hh.id, Order.state != "cart")
                      .order_by(Order.created_at.desc()).limit(50))
    return {"orders": [orders.order_view(db, o, lang) for o in rows]}


@router.get("/orders/{oid}")
def get_order(oid: str, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    o, _ = _order(db, user, oid)
    v = orders.order_view(db, o, lang_of(request, user))
    v["tracking"] = runs.tracking(db, o)
    v["cases"] = [{"id": c.id, "kind": c.kind, "state": c.state, "choice": c.choice, "amount_rs": c.amount_paise / 100,
                   "created_at": iso(c.created_at)} for c in db.scalars(select(Case).where(Case.order_id == o.id))]
    return v


@router.post("/orders/{oid}/withdraw")
def withdraw(oid: str, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    o, _ = _order(db, user, oid)
    orders.withdraw(db, o, user)
    db.commit()
    return {"ok": True}


class ProblemItem(BaseModel):
    sku_id: str = Field(max_length=40)
    qty: int = Field(ge=1, le=99)


class ConfirmIn(BaseModel):
    problems: list[ProblemItem] = Field(default_factory=list, max_length=50)
    text: str = Field("", max_length=1000)


@router.post("/orders/{oid}/confirm")
def confirm(oid: str, body: ConfirmIn, request: Request, user: User = Depends(people), db: Session = Depends(get_db)):
    o, _ = _order(db, user, oid)
    orders.confirm_bag(db, o, "app", [p.model_dump() for p in body.problems], body.text, by=user.id)
    db.commit()
    return orders.order_view(db, o, lang_of(request, user))


class ReportIn(BaseModel):
    items: list[ProblemItem] = Field(min_length=1, max_length=50)
    kind: str = Field("quality", pattern="^(damaged|missing|wrong|quality)$")
    text: str = Field("", max_length=1000)


@router.post("/orders/{oid}/problem")
def problem(oid: str, body: ReportIn, user: User = Depends(people), db: Session = Depends(get_db)):
    o, _ = _order(db, user, oid)
    case = orders.report_problem(db, o, user, [i.model_dump() for i in body.items], body.kind, body.text)
    db.commit()
    return {"case": case.id}


class WaitIn(BaseModel):
    choice: str = Field(pattern="^(wait|refund)$")


@router.post("/orders/{oid}/wait")
def wait(oid: str, body: WaitIn, user: User = Depends(people), db: Session = Depends(get_db)):
    o, _ = _order(db, user, oid)
    orders.choose_wait(db, o, body.choice)
    db.commit()
    return {"ok": True}


@router.get("/orders/{oid}/track")
def track(oid: str, user: User = Depends(people), db: Session = Depends(get_db)):
    o, _ = _order(db, user, oid)
    return {"tracking": runs.tracking(db, o)}


class ChoiceIn(BaseModel):
    choice: str = Field(pattern="^(replace|refund)$")


@router.post("/cases/{cid}/choice")
def case_choice(cid: str, body: ChoiceIn, user: User = Depends(people), db: Session = Depends(get_db)):
    case = db.get(Case, cid)
    if case is None:
        raise HTTPException(404, "Not found")
    _order(db, user, case.order_id)
    if case.state != "asked" or case.choice:
        raise HTTPException(409, "This was already decided")
    case.choice = body.choice          # the recovery agent acts on it at its next step
    db.commit()
    return {"ok": True}
