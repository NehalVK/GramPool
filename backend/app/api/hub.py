"""The hub supervisor's work: plan and confirm trucks, check goods in, pack and seal bags, load, drive, deliver.

A hub supervisor sees only their own hub. An admin can act for any hub with ?hub=<id>.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import lang_of, role
from app.db import get_db, iso
from app.models import Bag, Hub, PurchaseOrder, Run, Seller, Shipment, StockLot, Truck, User
from app.integrations import weather
from app.services import groups, runs, sellers
from app.services.geo import check_point

router = APIRouter(prefix="/api/hub")
staff = role("hub", "admin")


def _hub(db: Session, user: User, request: Request) -> Hub:
    if user.role == "hub" and not user.hub_id:      # signed in before the admin created the (only) hub
        only = list(db.scalars(select(Hub.id).where(Hub.active.is_(True)).limit(2)))
        if len(only) == 1:
            user.hub_id = only[0]
            db.commit()
    hid = user.hub_id if user.role == "hub" else request.query_params.get("hub")
    hub = db.get(Hub, hid) if hid else None
    if hub is None:
        if user.role == "hub":
            raise HTTPException(409, "Your account is not linked to a hub yet. Ask your GramPool admin.")
        raise HTTPException(400, "Choose a hub")
    return hub


def _run(db: Session, hub: Hub, rid: str) -> Run:
    run = db.get(Run, rid)
    if run is None or run.hub_id != hub.id:
        raise HTTPException(404, "Not found")
    return run


def _bag(db: Session, hub: Hub, bid: str) -> Bag:
    bag = db.get(Bag, bid)
    if bag is None or db.get(Run, bag.run_id).hub_id != hub.id:
        raise HTTPException(404, "Not found")
    return bag


@router.get("/today")
def today(request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    lang = lang_of(request, user)
    plan = runs.plan(db, hub)
    active = list(db.scalars(select(Run).where(Run.hub_id == hub.id, Run.state.not_in(("done", "cancelled")))
                             .order_by(Run.created_at)))
    inbound = db.scalar(select(PurchaseOrder.id).join(Run, Run.id == PurchaseOrder.run_id).where(
        Run.hub_id == hub.id, PurchaseOrder.state.in_(("sent", "confirmed"))))
    ships = list(db.scalars(select(Shipment).where(Shipment.hub_id == hub.id, Shipment.state == "announced")))
    trucks = list(db.scalars(select(Truck).where(Truck.hub_id == hub.id, Truck.active.is_(True))))
    return {
        "hub": {"id": hub.id, "name": hub.name, "place_name": hub.place_name, "lat": hub.lat, "lng": hub.lng},
        "plan": {k: plan[k] for k in ("ok", "reason", "kg", "min_kg", "capacity_kg", "houses", "value_rs", "chosen",
                                       "waiting_kg", "distance_km", "minutes", "truck", "threshold_rs",
                                       "ride_along")},
        "groups": plan["groups"],
        "runs": [runs.run_view(db, r, lang) for r in active],
        "inbound_waiting": bool(inbound), "shipments_waiting": len(ships),
        "trucks": [{"id": t.id, "name": t.name, "capacity_kg": t.capacity_kg, "status": t.status} for t in trucks],
        "returns_due": sum(1 for r in sellers.stock_rows(db, hub_id=hub.id) if r["return_due"]),
        "weather": weather.forecast(hub.lat, hub.lng, network=False),
    }


@router.get("/plan")
def plan(request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    return runs.plan(db, _hub(db, user, request))


class ConfirmIn(BaseModel):
    truck_id: str | None = Field(None, max_length=32)


@router.post("/runs")
def confirm_run(body: ConfirmIn, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    run = runs.confirm(db, hub, user, body.truck_id)
    db.commit()
    return runs.run_view(db, run, lang_of(request, user), detail=True)


@router.get("/runs")
def list_runs(request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    rows = db.scalars(select(Run).where(Run.hub_id == hub.id).order_by(Run.created_at.desc()).limit(40))
    return {"runs": [runs.run_view(db, r, lang_of(request, user)) for r in rows]}


@router.get("/runs/{rid}")
def get_run(rid: str, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    return runs.run_view(db, _run(db, hub, rid), lang_of(request, user), detail=True)


# ------------------------------------------------------------------------------------------------ goods in
@router.get("/inbound")
def inbound(request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    lang = lang_of(request, user)
    from app.catalog import service as cat
    st = cat.state(db)
    names = {s.id: s.name for s in db.scalars(select(Seller))}
    pos = db.scalars(select(PurchaseOrder).join(Run, Run.id == PurchaseOrder.run_id).where(
        Run.hub_id == hub.id, PurchaseOrder.state.in_(("sent", "confirmed"))).order_by(PurchaseOrder.created_at))
    ships = db.scalars(select(Shipment).where(Shipment.hub_id == hub.id, Shipment.state == "announced"))

    def nm(sku):
        it = st.items.get(sku)
        return {"name": (it.name.get(lang) or it.name["en"]) if it else sku,
                "pack": (it.pack.get(lang) or it.pack.get("en", "")) if it else "", **cat.look(it)}
    return {
        "purchase_orders": [{"id": p.id, "seller": names.get(p.seller_id, ""), "state": p.state,
                             "run": db.get(Run, p.run_id).number, "created_at": iso(p.created_at),
                             "lines": [{**ln, **nm(ln["sku_id"])} for ln in p.lines]} for p in pos],
        "shipments": [{"id": s.id, "seller": names.get(s.seller_id, ""), "eta": iso(s.eta), "vehicle": s.vehicle,
                       "lines": [{**ln, **nm(ln["sku_id"])} for ln in s.lines]} for s in ships],
    }


class Count(BaseModel):
    good: int = Field(ge=0, le=100000)
    damaged: int = Field(0, ge=0, le=100000)


class ReceiveIn(BaseModel):
    counts: dict[str, Count] = Field(default_factory=dict)


@router.post("/pos/{po_id}/receive")
def receive_po(po_id: str, body: ReceiveIn, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    po = db.get(PurchaseOrder, po_id)
    if po is None or db.get(Run, po.run_id).hub_id != hub.id:
        raise HTTPException(404, "Not found")
    runs.receive_po(db, po, {k: v.model_dump() for k, v in body.counts.items()}, user)
    db.commit()
    return {"ok": True}


@router.post("/shipments/{sid}/receive")
def receive_shipment(sid: str, body: ReceiveIn, request: Request, user: User = Depends(staff),
                     db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    sh = db.get(Shipment, sid)
    if sh is None or sh.hub_id != hub.id:
        raise HTTPException(404, "Not found")
    sellers.check_in(db, sh, {k: v.model_dump() for k, v in body.counts.items()}, user.id)
    db.commit()
    return {"ok": True}


@router.get("/stock")
def stock(request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    return {"lots": sellers.stock_rows(db, hub_id=hub.id, lang=lang_of(request, user))}


@router.post("/stock/{lot_id}/return")
def return_lot(lot_id: str, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    lot = db.get(StockLot, lot_id)
    if lot is None or lot.hub_id != hub.id:
        raise HTTPException(404, "Not found")
    sellers.return_lot(db, lot)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------------------------------------ bags and the truck
class PackIn(BaseModel):
    grams: int | None = Field(None, ge=1, le=200000)
    seal: str = Field(min_length=1, max_length=20)
    force: bool = False


@router.post("/bags/{bid}/pack")
def pack(bid: str, body: PackIn, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    runs.pack(db, _bag(db, hub, bid), body.grams, body.seal, user, body.force)
    db.commit()
    return {"ok": True}


@router.post("/bags/{bid}/load")
def load(bid: str, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    runs.load(db, _bag(db, hub, bid))
    db.commit()
    return {"ok": True}


@router.post("/runs/{rid}/start")
def start(rid: str, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    run = runs.start(db, _run(db, hub, rid), user)
    db.commit()
    return runs.run_view(db, run, lang_of(request, user), detail=True)


class GpsIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    speed_kmh: float | None = Field(None, ge=0, le=200)


@router.post("/trucks/{tid}/gps")
def gps(tid: str, body: GpsIn, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    truck = db.get(Truck, tid)
    if truck is None or truck.hub_id != hub.id:
        raise HTTPException(404, "Not found")
    lat, lng = check_point(body.lat, body.lng)
    runs.gps(db, truck, lat, lng, body.speed_kmh)
    db.commit()
    return {"ok": True}


class CodeIn(BaseModel):
    code: str = Field(min_length=4, max_length=8)


@router.post("/bags/{bid}/deliver")
def deliver(bid: str, body: CodeIn, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    runs.deliver_with_code(db, _bag(db, hub, bid), body.code, user)
    db.commit()
    return {"ok": True}


class ReasonIn(BaseModel):
    reason: str = Field("", max_length=200)


@router.post("/bags/{bid}/not-delivered")
def not_delivered(bid: str, body: ReasonIn, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    runs.not_delivered(db, _bag(db, hub, bid), body.reason, user)
    db.commit()
    return {"ok": True}


@router.get("/groups")
def hub_groups(request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    hub = _hub(db, user, request)
    res = groups.compute(db, hub.id)
    th = int(res["rules"]["group_threshold_rs"]) * 100
    return {"groups": [groups.group_view(g, th, float(res["rules"]["group_radius_m"])) for g in res["groups"]],
            "kg": res["kg"], "ready_kg": res["ready_kg"], "rules": res["rules"]}
