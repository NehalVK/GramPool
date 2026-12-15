"""The seller's own account: business details, listings, purchase orders, hub stock and payouts."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import lang_of, role
from app.catalog import data as D
from app.catalog import service as cat
from app.db import get_db, iso
from app.models import Listing, PurchaseOrder, Seller, Shipment, User
from app.services import runs, sellers

router = APIRouter(prefix="/api/seller")
only = role("seller")


def _me(db: Session, user: User) -> Seller:
    s = sellers.seller_of(db, user)
    if s is None:
        raise HTTPException(409, "Add your business name first")
    return s


def _view(db: Session, s: Seller) -> dict:
    p = s.profile or {}
    return {"id": s.id, "name": s.name, "kind": s.kind, "state": s.state, "review_note": s.review_note,
            "profile": {k: p.get(k, "") for k in ("legal_name", "contact", "address", "gstin", "gst_note", "fssai",
                                                   "pan_last4", "bank_last4", "ifsc", "bank_check", "ifsc_bank")},
            "delivery": p.get("delivery", ["to_order"]), "agreement": bool((p.get("agreement") or {}).get("version")),
            "checklist": sellers.checklist(db, s)}


@router.get("/me")
def me(request: Request, user: User = Depends(only), db: Session = Depends(get_db)):
    s = _me(db, user)
    lang = lang_of(request, user)
    pos = sellers.purchase_orders(db, s, lang)
    pay = sellers.payouts(db, s)
    return {**_view(db, s), "counts": {"listings": db.query(Listing).filter(Listing.seller_id == s.id).count(),
                                       "open_orders": sum(1 for p in pos if p["state"] != "received"),
                                       "due_rs": pay["due_rs"], "paid_rs": pay["paid_rs"]},
            "demand": sellers.demand_brief(db, s, lang)[:10]}


class ProfileIn(BaseModel):
    name: str | None = Field(None, max_length=100)
    kind: str | None = Field(None, max_length=20)
    legal_name: str | None = Field(None, max_length=100)
    contact: str | None = Field(None, max_length=60)
    address: str | None = Field(None, max_length=200)
    gstin: str | None = Field(None, max_length=20)
    gst_note: str | None = Field(None, max_length=120)
    fssai: str | None = Field(None, max_length=20)
    pan: str | None = Field(None, max_length=12)
    bank_account: str | None = Field(None, max_length=24)
    ifsc: str | None = Field(None, max_length=11)
    delivery: list[str] | None = Field(None, max_length=2)
    accept_agreement: bool | None = None


@router.patch("/me")
def update(body: ProfileIn, user: User = Depends(only), db: Session = Depends(get_db)):
    s = _me(db, user)
    sellers.update_profile(db, s, body.model_dump(exclude_none=True))
    db.commit()
    return _view(db, s)


@router.post("/submit")
def submit(user: User = Depends(only), db: Session = Depends(get_db)):
    s = _me(db, user)
    sellers.submit(db, s)
    db.commit()
    return _view(db, s)


@router.get("/catalog")
def catalog(request: Request, user: User = Depends(only), db: Session = Depends(get_db)):
    """Product types and existing packs a seller can list."""
    lang = lang_of(request, user)
    st = cat.state(db)
    i = {"en": 0, "kn": 1, "hi": 2}.get(lang, 0)
    types = [{"id": tid, "name": t["names"][i], "aisle": t["aisle"], "fresh": bool(t.get("fresh"))}
             for tid, t in D.TYPES.items() if t.get("category") != "excluded"]
    skus = [{"id": it.id, "type_id": it.type_id, "name": it.name.get(lang) or it.name["en"],
             "pack": it.pack.get(lang) or it.pack.get("en", ""), "local_rs": it.local_rs, "grams": it.grams,
             "mrp_rs": it.mrp_rs, "fresh": it.fresh} for it in st.items.values() if it.status == "live"
            and it.category != "excluded"]
    return {"types": types, "skus": skus, "aisles": cat.aisles(lang)}


class ListingIn(BaseModel):
    sku_id: str | None = Field(None, max_length=40)
    type_id: str | None = Field(None, max_length=40)
    brand: str | None = Field(None, max_length=60)
    variant: str | None = Field(None, max_length=80)
    pack: str | None = Field(None, max_length=40)
    grams: float | None = None
    mrp_rs: float | None = None
    local_rs: float | None = None
    maker: str | None = Field(None, max_length=100)
    origin: str | None = Field(None, max_length=40)
    shelf_days: float | None = None
    price_rs: float | None = None
    price2_rs: float | None = None
    price3_rs: float | None = None
    cap_units: float | None = None
    lead_days: float | None = None
    case_units: float | None = None
    delivery: str | None = Field(None, pattern="^(to_order|hub_stock)$")
    pause: bool | None = None
    barcode: str | None = Field(None, max_length=14, pattern=r"^\d{0,14}$")


@router.get("/listings")
def listings(request: Request, user: User = Depends(only), db: Session = Depends(get_db)):
    return {"listings": sellers.listing_rows(db, _me(db, user), lang_of(request, user))}


@router.post("/listings/check")
def check(body: ListingIn, user: User = Depends(only), db: Session = Depends(get_db)):
    return sellers.check(db, _me(db, user), body.model_dump(exclude_none=True))


@router.post("/listings")
def create_listing(body: ListingIn, request: Request, user: User = Depends(only), db: Session = Depends(get_db)):
    s = _me(db, user)
    sellers.save_listing(db, s, body.model_dump(exclude_none=True))
    db.commit()
    return {"listings": sellers.listing_rows(db, s, lang_of(request, user))}


@router.patch("/listings/{lid}")
def update_listing(lid: str, body: ListingIn, request: Request, user: User = Depends(only), db: Session = Depends(get_db)):
    s = _me(db, user)
    lst = db.get(Listing, lid)
    if lst is None or lst.seller_id != s.id:
        raise HTTPException(404, "Not found")
    d = body.model_dump(exclude_none=True)
    if d.get("pause") is False and lst.status == "paused":
        lst.status = "review"
    sellers.save_listing(db, s, d, lst)
    db.commit()
    return {"listings": sellers.listing_rows(db, s, lang_of(request, user))}


@router.get("/orders")
def purchase_orders(request: Request, user: User = Depends(only), db: Session = Depends(get_db)):
    return {"orders": sellers.purchase_orders(db, _me(db, user), lang_of(request, user))}


@router.post("/orders/{po_id}/confirm")
def confirm_po(po_id: str, user: User = Depends(only), db: Session = Depends(get_db)):
    s = _me(db, user)
    po = db.get(PurchaseOrder, po_id)
    if po is None or po.seller_id != s.id:
        raise HTTPException(404, "Not found")
    runs.confirm_po(db, po)
    db.commit()
    return {"ok": True, "state": po.state}


@router.get("/stock")
def stock(request: Request, user: User = Depends(only), db: Session = Depends(get_db)):
    s = _me(db, user)
    shipments = db.scalars(select(Shipment).where(Shipment.seller_id == s.id).order_by(Shipment.created_at.desc()).limit(50))
    return {"lots": sellers.stock_rows(db, seller_id=s.id, lang=lang_of(request, user)),
            "shipments": [{"id": sh.id, "state": sh.state, "lines": sh.lines, "checked": sh.checked,
                           "eta": iso(sh.eta), "created_at": iso(sh.created_at)} for sh in shipments]}


class ShipLine(BaseModel):
    sku_id: str = Field(max_length=40)
    units: float
    best_before: str | None = Field(None, max_length=10)


class ShipIn(BaseModel):
    hub_id: str = Field(max_length=32)
    lines: list[ShipLine] = Field(min_length=1, max_length=50)
    eta_hours: float | None = None
    vehicle: str | None = Field(None, max_length=40)


@router.post("/shipments")
def ship(body: ShipIn, user: User = Depends(only), db: Session = Depends(get_db)):
    sh = sellers.announce(db, _me(db, user), body.model_dump())
    db.commit()
    return {"id": sh.id, "state": sh.state}


@router.get("/payouts")
def payouts(user: User = Depends(only), db: Session = Depends(get_db)):
    return sellers.payouts(db, _me(db, user))
