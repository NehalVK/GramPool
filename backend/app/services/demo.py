"""Admin demo tools (GRAMPOOL_DEMO_TOOLS=1): sample households around a hub, to show dynamic grouping live.

Sample households are marked demo=True, never get SMS or calls, and can be removed in one click.
"""
from __future__ import annotations

import math
import random
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.catalog import service as cat
from app.db import new_id
from app.models import (EscrowEntry, EscrowMove, Household, Hub, Order, OrderLine, Run, Setting, User)
from app.services import groups, orders

QUEUE_KEY = "demo_queue"
NAMES = ["Lakshmi", "Shivanna", "Gowramma", "Ramesh", "Sunita", "Manjunath", "Kavitha", "Basavaraj", "Asha", "Prakash",
         "Meena", "Suresh", "Rekha", "Anand", "Savitri", "Mahesh", "Geetha", "Ravi", "Shanta", "Naveen"]


def _point(lat: float, lng: float, radius_m: float, rnd: random.Random) -> tuple[float, float]:
    r = radius_m * math.sqrt(rnd.random())
    a = rnd.random() * 2 * math.pi
    return (lat + r * math.cos(a) / 110540.0, lng + r * math.sin(a) / (111320.0 * math.cos(math.radians(lat))))


def generate(db: Session, hub: Hub, count: int = 30, spread_km: float = 6.0, stagger: bool = True,
             seed: int | None = None) -> dict:
    count = max(1, min(int(count), 300))
    rnd = random.Random(seed)
    st = cat.state(db)
    choices = [i for i in st.items.values() if st.orderable(i.id, 1) and i.status == "live" and i.grams <= 25000]
    light = [i for i in choices if i.grams <= 5000]
    heavy = [i for i in choices if i.grams > 5000]
    if not choices:
        raise ValueError("No products can be ordered yet: add or approve a seller first")
    centres = [_point(hub.lat, hub.lng, spread_km * 1000, rnd) for _ in range(max(2, count // 12))]
    made, queued = [], []
    for i in range(count):
        c = centres[i % len(centres)]
        lat, lng = _point(c[0], c[1], 450, rnd)
        n = len(list(db.scalars(select(User.id).where(User.demo.is_(True))))) + 1
        phone = f"+91{6000000000 + n:010d}"[:13]
        u = User(id=new_id("u"), phone=phone, role="buyer", name=f"{rnd.choice(NAMES)} (sample)", demo=True,
                 notify_sms=False)
        db.add(u)
        db.flush()
        hh = Household(id=new_id("h"), owner_id=u.id, kind="self", name=u.name, phone=phone, lat=lat, lng=lng,
                       place_name=f"Sample house {n}", hub_id=hub.id, notify="app", demo=True)
        db.add(hh)
        db.flush()
        basket = rnd.sample(light, k=min(len(light), rnd.randint(3, 6)))
        if heavy and rnd.random() < 0.6:         # most homes also buy a big bag (rice, atta, feed)
            basket.append(rnd.choice(heavy))
        for it in basket:
            orders.set_qty(db, hh, u, it.id, rnd.randint(1, 3) if it.grams <= 5000 else 1)
        cart = orders.cart_of(db, hh, u, create=False)
        cart.demo = True
        made.append(hh.id)
        if stagger:
            queued.append(hh.id)
        else:
            orders.pay(db, hh, u)
    if queued:
        row = db.get(Setting, QUEUE_KEY)
        items = list((row.value or {}).get("items", [])) if row else []
        items += queued
        if row:
            row.value = {"items": items}
        else:
            db.add(Setting(key=QUEUE_KEY, value={"items": items}))
    db.flush()
    groups.refresh(db, hub.id)
    return {"created": len(made), "queued": len(queued)}


def pay_next(db: Session, n: int = 1) -> int:
    """Pay the next queued sample households one by one, so the admin map shows them joining groups."""
    row = db.get(Setting, QUEUE_KEY)
    items = list((row.value or {}).get("items", [])) if row else []
    done = 0
    while items and done < n:
        hid = items.pop(0)
        hh = db.get(Household, hid)
        if hh is None:
            continue
        u = db.get(User, hh.owner_id)
        try:
            orders.pay(db, hh, u)
            done += 1
        except orders.OrderError:
            continue
    if row:
        row.value = {"items": items}
    return done


def fast_forward(db: Session, run: Run, minutes: int) -> Run:
    if run.state != "on_route" or not run.dispatched_at:
        raise ValueError("The truck is not on the road")
    run.dispatched_at = run.dispatched_at - timedelta(minutes=max(1, min(int(minutes), 600)))
    return run


def clear(db: Session) -> dict:
    """Remove sample households that are not on a truck; sample orders already on a truck finish normally."""
    busy = set(db.scalars(select(Order.household_id).where(Order.demo.is_(False) | Order.state.in_(
        ("frozen", "packed", "out", "problem")))))
    homes = [h for h in db.scalars(select(Household).where(Household.demo.is_(True))) if h.id not in busy]
    ids = [h.id for h in homes]
    hubs = {h.hub_id for h in homes}
    removed = 0
    if ids:
        order_ids = list(db.scalars(select(Order.id).where(Order.household_id.in_(ids), Order.run_id.is_(None))))
        if order_ids:
            esc = list(db.scalars(select(EscrowEntry.id).where(EscrowEntry.order_id.in_(order_ids))))
            if esc:
                db.execute(delete(EscrowMove).where(EscrowMove.escrow_id.in_(esc)))
                db.execute(delete(EscrowEntry).where(EscrowEntry.id.in_(esc)))
            db.execute(delete(OrderLine).where(OrderLine.order_id.in_(order_ids)))
            db.execute(delete(Order).where(Order.id.in_(order_ids)))
        for h in homes:
            if db.scalar(select(Order.id).where(Order.household_id == h.id)):
                h.active = False
                continue
            owner = h.owner_id
            db.delete(h)
            db.flush()
            u = db.get(User, owner)
            if u and u.demo:
                db.delete(u)
            removed += 1
    row = db.get(Setting, QUEUE_KEY)
    if row:
        row.value = {"items": []}
    db.flush()
    for hub_id in hubs - {None}:
        groups.refresh(db, hub_id)
    return {"removed": removed}
