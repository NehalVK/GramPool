"""The admin's view of everything: overview, live map, groups, trucks, orders and money, approvals, reviews,
people and staff, hubs and trucks, messages, agents, settings, the ledger, and (when enabled) demo tools.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import lang_of, role
from app.catalog import service as cat
from app.config import settings
from app.db import get_db, iso, new_id, now
from app.models import (Approval, Case, EscrowEntry, EscrowMove, Household, Hub, Invite, LedgerEvent, Listing,
                        Notification, Order, Payout, Run, Seller, Sku, Truck, User)
from app.integrations import digipin, upkeep, weather
from app.services import agents, auth, demo, escrow, geo, groups, ledger, orders, runs, sellers
from app.services import settings as gs

router = APIRouter(prefix="/api/admin")
admin = role("admin")


# ------------------------------------------------------------------------------------------------ overview
@router.get("/overview")
def overview(user: User = Depends(admin), db: Session = Depends(get_db)):
    count = lambda q: int(db.scalar(q) or 0)  # noqa: E731
    by_state = dict(db.execute(select(Order.state, func.count()).group_by(Order.state)).all())
    roles = dict(db.execute(select(User.role, func.count()).where(User.status == "active").group_by(User.role)).all())
    hubs = list(db.scalars(select(Hub).where(Hub.active.is_(True))))
    hub_rows = []
    for h in hubs:
        res = groups.compute(db, h.id)
        hub_rows.append({"id": h.id, "name": h.name, "place_name": h.place_name, "waiting_kg": res["kg"],
                         "ready_kg": res["ready_kg"], "groups": len(res["groups"]), "ready_groups": res["ready_count"],
                         "min_kg": res["rules"]["truck_min_kg"], "houses": len(res["house_group"]),
                         "weather": weather.today(h.lat, h.lng), "digipin": digipin.safe(h.lat, h.lng)})
    money = escrow.audit(db)
    return {
        "people": {"buyers": roles.get("buyer", 0), "helpers": roles.get("helper", 0), "sellers": roles.get("seller", 0),
                   "hub": roles.get("hub", 0), "admins": roles.get("admin", 0),
                   "households": count(select(func.count()).select_from(Household).where(Household.active.is_(True))),
                   "unserved": count(select(func.count()).select_from(Household).where(Household.active.is_(True),
                                                                                       Household.hub_id.is_(None)))},
        "orders": by_state, "hubs": hub_rows,
        "money": {k.replace("_paise", "_rs"): v / 100 if k.endswith("_paise") else v for k, v in money.items()},
        "runs_active": count(select(func.count()).select_from(Run).where(Run.state.not_in(("done", "cancelled")))),
        "approvals": count(select(func.count()).select_from(Approval).where(Approval.state == "pending")),
        "reviews": count(select(func.count()).select_from(Seller).where(Seller.state == "submitted"))
        + count(select(func.count()).select_from(Sku).where(Sku.status == "review")),
        "cases_open": count(select(func.count()).select_from(Case).where(Case.state.not_in(("refunded", "replaced",
                                                                                            "closed")))),
        "messages_failed": count(select(func.count()).select_from(Notification).where(Notification.status == "failed")),
        "warnings": settings.check(), "demo_tools": settings.demo_tools,
        "services": _services_summary(),
    }


def _services_summary() -> dict:
    from app.integrations import registry
    rows = registry.listing()
    return {"working": sum(1 for r in rows if r["state"] in ("ok", "waiting")), "total": len(rows),
            "set_up": sum(1 for r in rows if r["ready"]),
            "problems": [r["provider"] for r in rows if r["state"] in ("error", "down")]}


# ------------------------------------------------------------------------------------------------ live map
@router.get("/map")
def live_map(request: Request, hub: str = "", user: User = Depends(admin), db: Session = Depends(get_db)):
    hubs = list(db.scalars(select(Hub).where(Hub.active.is_(True))))
    sel = [h for h in hubs if not hub or h.id == hub]
    out_groups, house_group, ready = [], {}, set()
    for h in sel:
        res = groups.compute(db, h.id)
        th = int(res["rules"]["group_threshold_rs"]) * 100
        for g in res["groups"]:
            v = groups.group_view(g, th, float(res["rules"]["group_radius_m"]))
            v["hub_id"] = h.id
            out_groups.append(v)
            if g.ready:
                ready.add(g.id)
        house_group.update(res["house_group"])
    q = select(Household).where(Household.active.is_(True))
    if hub:
        q = q.where(Household.hub_id == hub)
    on_truck = {o.household_id: o.state for o in db.scalars(select(Order).where(Order.state.in_(("frozen", "packed", "out"))))}
    houses = [{"id": h.id, "name": h.name, "place": h.place_name, "lat": h.lat, "lng": h.lng, "kind": h.kind,
               "hub_id": h.hub_id, "group": house_group.get(h.id), "on_truck": on_truck.get(h.id), "demo": h.demo}
              for h in db.scalars(q.limit(5000))]
    active = list(db.scalars(select(Run).where(Run.state.not_in(("done", "cancelled")))))
    trucks = []
    for t in db.scalars(select(Truck).where(Truck.active.is_(True))):
        run = next((r for r in active if r.truck_id == t.id), None)
        pos = runs.position(db, run) if run else None
        h = db.get(Hub, t.hub_id)
        trucks.append({"id": t.id, "name": t.name, "hub_id": t.hub_id, "status": t.status, "capacity_kg": t.capacity_kg,
                       "run": {"id": run.id, "number": run.number, "state": run.state} if run else None,
                       "position": pos or {"lat": h.lat, "lng": h.lng, "source": "hub", "at": None}})
    return {"hubs": [{"id": h.id, "name": h.name, "place_name": h.place_name, "lat": h.lat, "lng": h.lng,
                      "radius_km": h.radius_km} for h in hubs],
            "groups": out_groups, "houses": houses, "trucks": trucks,
            "routes": [{"run": r.id, "number": r.number, "state": r.state, "path": r.path, "hub_id": r.hub_id,
                        "road": (upkeep.road_of(db, r) or {}).get("geometry")}
                       for r in active if r.path]}


@router.get("/groups")
def admin_groups(hub: str, user: User = Depends(admin), db: Session = Depends(get_db)):
    h = db.get(Hub, hub)
    if h is None:
        raise HTTPException(404, "Not found")
    res = groups.compute(db, h.id)
    th = int(res["rules"]["group_threshold_rs"]) * 100
    homes = {x.id: x for x in db.scalars(select(Household).where(Household.id.in_(list(res["house_group"]))))} \
        if res["house_group"] else {}
    out = []
    for g in res["groups"]:
        v = groups.group_view(g, th, float(res["rules"]["group_radius_m"]))
        v["members"] = [{"id": x.id, "name": homes[x.id].name if x.id in homes else "", "place":
                         homes[x.id].place_name if x.id in homes else "", "value_rs": x.value_paise / 100, "kg": round(x.kg, 2)}
                        for x in g.houses]
        out.append(v)
    return {"groups": out, "kg": res["kg"], "ready_kg": res["ready_kg"], "rules": res["rules"],
            "plan": {k: v for k, v in runs.plan(db, h).items() if k in ("ok", "reason", "kg", "min_kg", "capacity_kg",
                                                                          "chosen", "houses", "value_rs")}}


# ------------------------------------------------------------------------------------------------ runs, orders, money
@router.get("/runs")
def admin_runs(request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Run).order_by(Run.created_at.desc()).limit(60))
    return {"runs": [{**runs.run_view(db, r, lang_of(request, user)), "hub": db.get(Hub, r.hub_id).name, "hub_id": r.hub_id}
                     for r in rows]}


@router.get("/runs/{rid}")
def admin_run(rid: str, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    r = db.get(Run, rid)
    if r is None:
        raise HTTPException(404, "Not found")
    return runs.run_view(db, r, lang_of(request, user), detail=True)


@router.get("/orders")
def admin_orders(request: Request, state: str = "", q: str = "", user: User = Depends(admin), db: Session = Depends(get_db)):
    query = select(Order).where(Order.state != "cart").order_by(Order.created_at.desc())
    if state:
        query = query.where(Order.state == state)
    rows = list(db.scalars(query.limit(300)))
    homes = {h.id: h for h in db.scalars(select(Household).where(Household.id.in_({o.household_id for o in rows})))} if rows else {}
    out = []
    for o in rows:
        h = homes.get(o.household_id)
        if q and h and q.lower() not in (h.name + " " + h.place_name + " " + h.phone + " " + o.id).lower():
            continue
        e = escrow.entry(db, o)
        out.append({"id": o.id, "state": o.state, "household": h.name if h else "", "place": h.place_name if h else "",
                    "phone": h.phone if h else "", "kind": h.kind if h else "", "ceiling_rs": o.ceiling_paise / 100,
                    "final_rs": o.final_paise / 100 if o.final_paise else None, "kg": o.kg, "paid_at": iso(o.paid_at),
                    "run": db.get(Run, o.run_id).number if o.run_id else None,
                    "still_held_rs": escrow.remaining(e) / 100 if e else 0, "demo": o.demo})
    return {"orders": out[:200]}


@router.get("/orders/{oid}")
def admin_order(oid: str, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    o = db.get(Order, oid)
    if o is None:
        raise HTTPException(404, "Not found")
    v = orders.order_view(db, o, lang_of(request, user))
    e = escrow.entry(db, o)
    v["moves"] = [{"kind": m.kind, "rs": m.paise / 100, "reason": m.reason, "at": iso(m.created_at),
                   "approval": m.approval_id} for m in db.scalars(select(EscrowMove).where(
                       EscrowMove.escrow_id == e.id).order_by(EscrowMove.id))] if e else []
    v["tracking"] = runs.tracking(db, o)
    return v


@router.get("/escrow")
def admin_escrow(user: User = Depends(admin), db: Session = Depends(get_db)):
    a = escrow.audit(db)
    moves = db.execute(select(EscrowMove, EscrowEntry.order_id).join(EscrowEntry, EscrowEntry.id == EscrowMove.escrow_id)
                       .order_by(EscrowMove.id.desc()).limit(80)).all()
    return {"audit": {k.replace("_paise", "_rs"): v / 100 if k.endswith("_paise") else v for k, v in a.items()},
            "moves": [{"order": oid, "kind": m.kind, "rs": m.paise / 100, "reason": m.reason, "at": iso(m.created_at)}
                      for m, oid in moves]}


@router.post("/payouts/{pid}/paid")
def payout_paid(pid: str, user: User = Depends(admin), db: Session = Depends(get_db)):
    p = db.get(Payout, pid)
    if p is None or p.state == "paid":
        raise HTTPException(409, "Not due")
    p.state, p.paid_at = "paid", now()
    ledger.append(db, "PAYOUT_PAID", {"payout": p.id, "seller": p.seller_id, "paise": p.net_paise})
    db.commit()
    return {"ok": True}


@router.get("/payouts")
def admin_payouts(user: User = Depends(admin), db: Session = Depends(get_db)):
    names = {s.id: s.name for s in db.scalars(select(Seller))}
    return {"payouts": [{"id": p.id, "seller": names.get(p.seller_id, ""), "net_rs": p.net_paise / 100,
                         "gross_rs": p.gross_paise / 100, "storage_rs": p.storage_paise / 100, "state": p.state,
                         "due_at": iso(p.due_at)} for p in db.scalars(select(Payout).order_by(Payout.created_at.desc()).limit(100))]}


# ------------------------------------------------------------------------------------------------ approvals and reviews
@router.get("/approvals")
def approvals(user: User = Depends(admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Approval).order_by(Approval.state != "pending", Approval.created_at.desc()).limit(100))
    return {"approvals": [{"id": a.id, "kind": a.kind, "subject": a.subject, "amount_rs": a.amount_paise / 100,
                           "summary": a.summary, "proposed_by": a.proposed_by, "state": a.state, "note": a.note,
                           "created_at": iso(a.created_at), "decided_at": iso(a.decided_at)} for a in rows]}


class DecideIn(BaseModel):
    approve: bool
    note: str = Field("", max_length=200)


@router.post("/approvals/{aid}")
def decide(aid: str, body: DecideIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    a = db.get(Approval, aid)
    if a is None:
        raise HTTPException(404, "Not found")
    try:
        agents.decide(db, a, body.approve, user, body.note)
    except ValueError as ex:
        raise HTTPException(409, str(ex)) from None
    db.commit()
    return {"ok": True, "state": a.state}


@router.get("/review")
def review_queue(user: User = Depends(admin), db: Session = Depends(get_db)):
    sellers_rows = []
    for s in db.scalars(select(Seller).where(Seller.state.in_(("submitted", "approved", "rejected", "draft")))
                        .order_by(Seller.state != "submitted", Seller.created_at.desc()).limit(100)):
        u = db.get(User, s.user_id) if s.user_id else None
        sellers_rows.append({"id": s.id, "name": s.name, "kind": s.kind, "state": s.state, "phone": u.phone if u else "",
                             "profile": {k: v for k, v in (s.profile or {}).items() if k != "agreement"},
                             "agreement": bool((s.profile or {}).get("agreement")), "sample": s.sample,
                             "checklist": sellers.checklist(db, s),
                             "listings": db.scalar(select(func.count()).select_from(Listing).where(Listing.seller_id == s.id))})
    skus = []
    for k in db.scalars(select(Sku).where(Sku.status == "review")):
        seller = db.get(Seller, k.proposed_by) if k.proposed_by else None
        lst = db.scalar(select(Listing).where(Listing.sku_id == k.id))
        from app.catalog.data import TYPES
        t = TYPES.get(k.type_id, {})
        skus.append({"id": k.id, "type": t.get("names", [k.type_id])[0], "type_id": k.type_id, "brand": k.brand, "variant": k.variant,
                     "pack": (k.data or {}).get("pack", ""), "grams": k.grams, "mrp_rs": k.mrp_rs, "local_rs": k.local_rs,
                     "maker": (k.data or {}).get("maker", ""), "barcode": (k.data or {}).get("barcode", ""),
                     "seller": seller.name if seller else "",
                     "price_rs": lst.t1_paise / 100 if lst else None})
    return {"sellers": sellers_rows, "skus": skus}


@router.post("/sellers/{sid}/review")
def review_seller(sid: str, body: DecideIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    s = db.get(Seller, sid)
    if s is None:
        raise HTTPException(404, "Not found")
    sellers.review(db, s, body.approve, body.note, user.id)
    db.commit()
    return {"ok": True, "state": s.state}


class SkuReviewIn(BaseModel):
    approve: bool
    local_rs: float | None = Field(None, gt=0, lt=1_000_000)


@router.post("/skus/{sku_id}/review")
def review_sku(sku_id: str, body: SkuReviewIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    k = db.get(Sku, sku_id)
    if k is None:
        raise HTTPException(404, "Not found")
    sellers.review_sku(db, k, body.approve, body.local_rs, user.id)
    db.commit()
    return {"ok": True, "status": k.status}


@router.get("/cases")
def cases(user: User = Depends(admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Case).order_by(Case.created_at.desc()).limit(100))
    out = []
    for c in rows:
        o = db.get(Order, c.order_id)
        h = db.get(Household, o.household_id) if o else None
        out.append({"id": c.id, "kind": c.kind, "state": c.state, "choice": c.choice, "fault": c.fault,
                    "amount_rs": c.amount_paise / 100, "text": c.text, "text_en": upkeep.english_of(db, c),
                    "items": c.items, "order": c.order_id,
                    "household": h.name if h else "", "created_at": iso(c.created_at), "closed_at": iso(c.closed_at)})
    return {"cases": out}


# ------------------------------------------------------------------------------------------------ people and staff
@router.get("/people")
def people(role_: str = "", q: str = "", user: User = Depends(admin), db: Session = Depends(get_db)):
    query = select(User).where(User.status != "deleted").order_by(User.created_at.desc())
    if role_:
        query = query.where(User.role == role_)
    rows = []
    for u in db.scalars(query.limit(500)):
        if q and q.lower() not in (u.name + " " + u.phone).lower():
            continue
        homes = list(db.scalars(select(Household).where(Household.owner_id == u.id, Household.active.is_(True))))
        rows.append({"id": u.id, "name": u.name, "phone": u.phone, "role": u.role, "status": u.status,
                     "language": u.language, "created_at": iso(u.created_at), "last_seen_at": iso(u.last_seen_at),
                     "households": len(homes), "place": next((h.place_name for h in homes if h.kind == "self"), ""),
                     "hub_id": u.hub_id, "demo": u.demo})
    invites = [{"id": i.id, "phone": i.phone, "role": i.role, "hub_id": i.hub_id, "name": i.name,
                "used_at": iso(i.used_at), "created_at": iso(i.created_at)}
               for i in db.scalars(select(Invite).where(Invite.revoked.is_(False)).order_by(Invite.created_at.desc()))]
    return {"people": rows[:300], "invites": invites, "admin_phones": settings.admin_phones}


class StaffIn(BaseModel):
    phone: str = Field(min_length=6, max_length=20)
    role: str = Field(pattern="^(hub|admin)$")
    hub_id: str | None = Field(None, max_length=32)
    name: str = Field("", max_length=80)


@router.post("/staff")
def invite(body: StaffIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    phone = auth.normalize_phone(body.phone)
    existing = db.scalar(select(User).where(User.phone == phone))
    if existing and existing.role != body.role:
        raise HTTPException(409, f"This number already has a {existing.role} account")
    if body.role == "hub":
        if not body.hub_id or db.get(Hub, body.hub_id) is None:
            raise HTTPException(400, "Choose the hub this person works at")
    if existing:
        existing.hub_id = body.hub_id if body.role == "hub" else existing.hub_id
        if body.name:
            existing.name = body.name
    db.add(Invite(id=new_id("inv"), phone=phone, role=body.role, hub_id=body.hub_id if body.role == "hub" else None,
                  name=body.name.strip(), invited_by=user.id))
    db.commit()
    return {"ok": True}


@router.delete("/staff/{iid}")
def revoke(iid: str, user: User = Depends(admin), db: Session = Depends(get_db)):
    inv = db.get(Invite, iid)
    if inv is None:
        raise HTTPException(404, "Not found")
    inv.revoked = True
    db.commit()
    return {"ok": True}


class StatusIn(BaseModel):
    status: str = Field(pattern="^(active|suspended)$")


@router.post("/users/{uid}/status")
def set_status(uid: str, body: StatusIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "Not found")
    if u.id == user.id:
        raise HTTPException(409, "You cannot pause your own account")
    u.status = body.status
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------------------------------------ hubs and trucks
class HubIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    place_name: str = Field("", max_length=200)
    radius_km: float = Field(40, ge=1, le=300)


@router.get("/hubs")
def list_hubs(user: User = Depends(admin), db: Session = Depends(get_db)):
    out = []
    for h in db.scalars(select(Hub).order_by(Hub.created_at)):
        trucks = list(db.scalars(select(Truck).where(Truck.hub_id == h.id)))
        out.append({"id": h.id, "name": h.name, "lat": h.lat, "lng": h.lng, "place_name": h.place_name,
                    "radius_km": h.radius_km, "active": h.active,
                    "trucks": [{"id": t.id, "name": t.name, "capacity_kg": t.capacity_kg, "status": t.status,
                                "active": t.active} for t in trucks],
                    "households": db.scalar(select(func.count()).select_from(Household).where(Household.hub_id == h.id))})
    return {"hubs": out}


def _attach_households(db: Session) -> None:
    for hh in db.scalars(select(Household).where(Household.active.is_(True))):
        hub = geo.nearest_hub(db, hh.lat, hh.lng)
        if (hub.id if hub else None) != hh.hub_id:
            hh.hub_id = hub.id if hub else None
            for o in db.scalars(select(Order).where(Order.household_id == hh.id, Order.state.in_(("cart", "paid")))):
                o.hub_id = hh.hub_id


@router.post("/hubs")
def create_hub(body: HubIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    lat, lng = geo.check_point(body.lat, body.lng)
    place = body.place_name.strip()
    if not place:
        found = geo.reverse(db, lat, lng, user.language)
        place = found["place_name"] if found else geo.coords_label(lat, lng)
    h = Hub(id=new_id("hub"), name=body.name.strip(), lat=lat, lng=lng, place_name=place, radius_km=body.radius_km)
    db.add(h)
    db.flush()
    db.add(Truck(id=new_id("t"), hub_id=h.id, name="Truck 1", capacity_kg=2000))
    _attach_households(db)
    for u in db.scalars(select(User).where(User.role == "hub", User.hub_id.is_(None))):
        u.hub_id = h.id
    db.flush()
    groups.refresh(db, h.id)
    db.commit()
    return {"id": h.id}


class HubEditIn(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=80)
    radius_km: float | None = Field(None, ge=1, le=300)
    active: bool | None = None


@router.patch("/hubs/{hid}")
def edit_hub(hid: str, body: HubEditIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    h = db.get(Hub, hid)
    if h is None:
        raise HTTPException(404, "Not found")
    if body.name:
        h.name = body.name.strip()
    if body.radius_km is not None:
        h.radius_km = body.radius_km
    if body.active is not None:
        h.active = body.active
    _attach_households(db)
    db.flush()
    groups.refresh(db, h.id)
    db.commit()
    return {"ok": True}


class TruckIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    capacity_kg: int = Field(ge=100, le=40000)
    active: bool | None = None


@router.post("/hubs/{hid}/trucks")
def add_truck(hid: str, body: TruckIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    if db.get(Hub, hid) is None:
        raise HTTPException(404, "Not found")
    db.add(Truck(id=new_id("t"), hub_id=hid, name=body.name.strip(), capacity_kg=body.capacity_kg))
    db.commit()
    return {"ok": True}


@router.patch("/trucks/{tid}")
def edit_truck(tid: str, body: TruckIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    t = db.get(Truck, tid)
    if t is None:
        raise HTTPException(404, "Not found")
    t.name, t.capacity_kg = body.name.strip(), body.capacity_kg
    if body.active is not None:
        if not body.active and t.status == "busy":
            raise HTTPException(409, "This truck is on a run")
        t.active = body.active
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------------------------------------ messages, agents, settings, ledger
@router.get("/messages")
def messages(channel: str = "", user: User = Depends(admin), db: Session = Depends(get_db)):
    q = select(Notification).where(Notification.channel != "app").order_by(Notification.created_at.desc())
    if channel:
        q = q.where(Notification.channel == channel)
    rows = db.scalars(q.limit(200))
    return {"messages": [{"id": n.id, "channel": n.channel, "to": n.to_phone, "template": n.template, "lang": n.lang,
                          "body": n.body if n.template != "otp" else "GramPool code: ••••••", "status": n.status,
                          "provider": n.provider, "error": n.error, "at": iso(n.created_at)} for n in rows],
            "provider": settings.sms_provider}


@router.get("/agents")
def agent_runs(user: User = Depends(admin), db: Session = Depends(get_db)):
    return {"runs": agents.runs_view(db)}


@router.get("/settings")
def get_settings(user: User = Depends(admin), db: Session = Depends(get_db)):
    from app.core import rules as R
    return {"rules": gs.get(db), "limits": gs.LIMITS, "published": R.PUBLISHED, "warnings": settings.check(),
            "integrations": {"maps": bool(settings.google_maps_key), "geocoding": bool(settings.google_geocoding_key),
                             "speech": bool(settings.sarvam_api_key), "sms": settings.sms_provider,
                             "llm": bool(settings.gemini_api_key), "db": settings.db_kind}}


@router.put("/settings")
def put_settings(body: dict, user: User = Depends(admin), db: Session = Depends(get_db)):
    try:
        out = gs.update(db, body)
    except ValueError as ex:
        raise HTTPException(400, str(ex)) from None
    for h in db.scalars(select(Hub.id)):
        groups.refresh(db, h)
    db.commit()
    return {"rules": out}


@router.get("/ledger")
def ledger_view(user: User = Depends(admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(LedgerEvent).order_by(LedgerEvent.seq.desc()).limit(60))
    return {"verify": ledger.verify(db), "head": ledger.head(db),
            "events": [{"seq": e.seq, "type": e.type, "run": e.run_id, "payload": e.payload, "ts": e.ts,
                        "hash": e.hash} for e in rows]}


@router.get("/catalog")
def admin_catalog(request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    lang = lang_of(request, user)
    st = cat.state(db)
    return {"items": [{**cat.item_card(st, it, lang, 0, 1), "offers": len(st.offers.get(it.id, []))}
                      for it in st.items.values()]}


# ------------------------------------------------------------------------------------------------ demo tools
def _demo_on() -> None:
    if not settings.demo_tools:
        raise HTTPException(404, "Demo tools are switched off (GRAMPOOL_DEMO_TOOLS=0)")


class DemoIn(BaseModel):
    hub_id: str = Field(max_length=32)
    count: int = Field(30, ge=1, le=300)
    spread_km: float = Field(6, ge=0.5, le=60)
    stagger: bool = True
    seed: int | None = Field(None, ge=0, le=2**31)      # the same seed draws the same sample village again


@router.post("/demo/households")
def demo_households(body: DemoIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    _demo_on()
    hub = db.get(Hub, body.hub_id)
    if hub is None:
        raise HTTPException(404, "Choose a hub")
    try:
        out = demo.generate(db, hub, body.count, body.spread_km, body.stagger, body.seed)
    except ValueError as ex:
        raise HTTPException(409, str(ex)) from None
    db.commit()
    return out


@router.post("/demo/clear")
def demo_clear(user: User = Depends(admin), db: Session = Depends(get_db)):
    _demo_on()
    out = demo.clear(db)
    db.commit()
    return out


class FastIn(BaseModel):
    run_id: str = Field(max_length=32)
    minutes: int = Field(15, ge=1, le=600)


@router.post("/demo/fast-forward")
def demo_fast(body: FastIn, user: User = Depends(admin), db: Session = Depends(get_db)):
    _demo_on()
    run = db.get(Run, body.run_id)
    if run is None:
        raise HTTPException(404, "Not found")
    try:
        demo.fast_forward(db, run, body.minutes)
    except ValueError as ex:
        raise HTTPException(409, str(ex)) from None
    db.commit()
    return {"ok": True}


@router.post("/agents/tick")
def agents_tick(user: User = Depends(admin), db: Session = Depends(get_db)):
    out = agents.tick(db)
    db.commit()
    return out



