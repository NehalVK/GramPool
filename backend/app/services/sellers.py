"""Sellers: business details and checks, listings with the live open-book check, purchase orders, stock at the hub
(consignment: it stays the seller's until a paid order takes it), and payouts.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from decimal import ROUND_FLOOR, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.catalog import data as D
from app.catalog import service as cat
from app.core import rules as R
from app.db import emit, iso, new_id, now
from app.models import Hub, Listing, Order, OrderLine, Payout, PurchaseOrder, Run, Seller, Shipment, Sku, StockLot, User
from app.services import ledger

GSTIN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
GST_STATES = {f"{i:02d}" for i in range(1, 39)} | {"97", "99"}
_B36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_check_char(first14: str) -> str:
    """The 15th character of a GSTIN: GSTN's base-36 check (alternate weights 1 and 2, digits of the product summed)."""
    total = 0
    for i, ch in enumerate(first14):
        v = _B36.index(ch) * (2 if i % 2 else 1)
        total += v // 36 + v % 36
    return _B36[(36 - total % 36) % 36]


def gstin_problem(g: str) -> str | None:
    if not GSTIN.match(g):
        return "GSTIN should be 15 characters, like 29ABCDE1234F1ZW"
    if g[:2] not in GST_STATES:
        return "A GSTIN starts with a state code from 01 to 38 (29 is Karnataka)"
    if gstin_check_char(g[:14]) != g[14]:
        return "This GSTIN's last character does not match the rest. Please check it for a typo."
    return None
FSSAI = re.compile(r"^\d{14}$")
IFSC = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
AGREEMENT = "2026-12"
KINDS = ("brand", "mill", "fpo", "shg", "distributor", "farmer", "online")
FOOD_AISLES = {"fresh", "grains", "flours", "dals", "oils", "sweet", "spices", "drinks", "snacks"}


class SellerError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ------------------------------------------------------------------------------------------------ profile
def seller_of(db: Session, user: User) -> Seller | None:
    return db.scalar(select(Seller).where(Seller.user_id == user.id))


def create(db: Session, user: User, name: str, kind: str) -> Seller:
    name = (name or "").strip()[:100]
    if len(name) < 2:
        raise SellerError("Give your business name")
    s = seller_of(db, user)
    if s:
        s.name = name
        return s
    s = Seller(id=new_id("s"), user_id=user.id, name=name, kind=kind if kind in KINDS else "brand", state="draft",
               profile={})
    db.add(s)
    db.flush()
    return s


def update_profile(db: Session, s: Seller, d: dict) -> Seller:
    p = dict(s.profile or {})
    for key, n in (("legal_name", 100), ("contact", 60), ("address", 200), ("gst_note", 120)):
        if key in d:
            p[key] = (d[key] or "").strip()[:n]
    if "name" in d and (d["name"] or "").strip():
        s.name = d["name"].strip()[:100]
    if "kind" in d and d["kind"] in KINDS:
        s.kind = d["kind"]
    if "gstin" in d:
        g = (d["gstin"] or "").strip().upper()
        problem = gstin_problem(g) if g else None
        if problem:
            raise SellerError(problem)
        p["gstin"] = g
    if "fssai" in d:
        f = re.sub(r"\D", "", d["fssai"] or "")
        if f and not FSSAI.match(f):
            raise SellerError("The FSSAI licence or registration number has 14 digits")
        p["fssai"] = f
    if d.get("pan"):
        pan = d["pan"].strip().upper()
        if not re.fullmatch(r"[A-Z]{5}\d{4}[A-Z]", pan):
            raise SellerError("PAN should be 10 characters, like ABCDE1234F")
        p["pan_last4"] = pan[-4:]                   # only the last four characters are kept
    if d.get("bank_account"):
        acct = re.sub(r"\D", "", d["bank_account"])
        if not 9 <= len(acct) <= 18:
            raise SellerError("A bank account number has 9 to 18 digits")
        p["bank_last4"] = acct[-4:]
        p["bank_check"] = "test transfer simulated (a real deposit check needs a payout partner)"
    if "ifsc" in d:
        i = (d["ifsc"] or "").strip().upper()
        if i and not IFSC.match(i):
            raise SellerError("IFSC should be 11 characters, like SBIN0001234")
        if not i:
            p.pop("ifsc_bank", None)
        elif i != p.get("ifsc") or not p.get("ifsc_bank") or p["ifsc_bank"].get("unchecked"):
            from app.integrations import lookups
            info = lookups.ifsc(i)                    # RBI's branch list through Razorpay's free IFSC service
            if info is not None and info.get("found") is False:
                raise SellerError("This IFSC is not in RBI's list of bank branches. Please check it.")
            if info and info.get("found"):
                p["ifsc_bank"] = {k: info.get(k, "") for k in ("bank", "branch", "city", "district", "state")}
                p["ifsc_bank"].update(upi=info.get("upi"), neft=info.get("neft"), checked_at=iso(now()))
            else:
                p["ifsc_bank"] = {"unchecked": True}  # the service did not answer: checked again on the next save
        p["ifsc"] = i
    if "delivery" in d:
        modes = [x for x in (d["delivery"] or []) if x in ("to_order", "hub_stock")]
        if not modes:
            raise SellerError("Choose at least one way to deliver: made to order, or stock at the hub")
        p["delivery"] = modes
    if d.get("accept_agreement"):
        p["agreement"] = {"version": AGREEMENT, "accepted_at": iso(now())}
    if s.state == "approved" and any(k in d for k in ("gstin", "fssai", "bank_account", "ifsc", "pan")):
        p["changed_after_approval"] = True
    s.profile = p
    db.flush()
    return s


def checklist(db: Session, s: Seller) -> list[dict]:
    p = s.profile or {}
    listings = list(db.scalars(select(Listing).where(Listing.seller_id == s.id)))
    st = cat.state(db)
    food = any(st.items.get(x.sku_id) and st.items[x.sku_id].aisle in FOOD_AISLES for x in listings)
    return [
        {"key": "business", "done": bool(p.get("legal_name") and p.get("contact") and p.get("address"))},
        {"key": "gst", "done": bool(p.get("gstin") or p.get("gst_note"))},
        {"key": "fssai", "done": bool(p.get("fssai")) or not food},
        {"key": "bank", "done": bool(p.get("bank_last4") and p.get("ifsc"))},
        {"key": "agreement", "done": (p.get("agreement") or {}).get("version") == AGREEMENT},
        {"key": "listing", "done": bool(listings)},
    ]


def submit(db: Session, s: Seller) -> Seller:
    missing = [c["key"] for c in checklist(db, s) if not c["done"]]
    if missing:
        raise SellerError("Finish these first: " + ", ".join(missing))
    if s.state not in ("draft", "rejected"):
        raise SellerError(f"Your account is already {s.state}")
    s.state = "submitted"
    emit(db, "approvals", {"seller": s.id}, ["admin"])
    return s


def review(db: Session, s: Seller, approve: bool, note: str, by: str) -> Seller:
    if s.state != "submitted":
        raise SellerError(f"This seller is {s.state}, not waiting for review", 409)
    if approve:
        missing = [c["key"] for c in checklist(db, s) if not c["done"]]
        if missing:
            raise SellerError("Cannot approve yet: " + ", ".join(missing), 409)
    s.state = "approved" if approve else "rejected"
    s.review_note = (note or "")[:300]
    for lst in db.scalars(select(Listing).where(Listing.seller_id == s.id, Listing.status == "review")):
        sku = db.get(Sku, lst.sku_id)
        if approve and sku and sku.status == "live":
            lst.status = "live"
    ledger.append(db, "SELLER_APPROVED" if approve else "SELLER_REJECTED", {"seller": s.id, "by": by})
    cat.bump()
    emit(db, "seller", {"state": s.state}, [f"seller:{s.id}", "admin"])
    return s


# ------------------------------------------------------------------------------------------------ the open-book check
def _d(x) -> Decimal:
    return Decimal(str(x))


def _amount(v, what: str, *, most: float = 1_000_000) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise SellerError(f"Give {what} as a number") from None
    if not math.isfinite(x) or x <= 0 or x >= most:
        raise SellerError(f"Give {what}: more than 0 and less than {most:,.0f}")
    return x


def _int(v, what: str, lo: int, hi: int) -> int:
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise SellerError(f"Give {what} as a whole number") from None
    if not math.isfinite(x) or x != int(x) or not lo <= x <= hi:
        raise SellerError(f"Give {what} from {lo:,} to {hi:,}")
    return int(x)


def tier_prices(t1: float, local: float, t2: float | None = None, t3: float | None = None) -> dict[int, float]:
    """Default discounts for bigger trucks follow the published schedule (1.5% and 3% of the village price)."""
    p2 = t2 if t2 is not None else round(t1 - float(R.EXTRA[2]) * local, 2)
    p3 = t3 if t3 is not None else round(t1 - float(R.EXTRA[3]) * local, 2)
    return {1: round(t1, 2), 2: round(max(p2, 0.01), 2), 3: round(max(p3, 0.01), 2)}


def prices_from(d: dict, local: float) -> dict[int, float]:
    if not d.get("price_rs"):
        raise SellerError("Give your Tier-1 price per pack (delivered to the hub)")
    t1 = _amount(d["price_rs"], "your Tier-1 price per pack in rupees")
    t2 = _amount(d["price2_rs"], "your Tier-2 price in rupees") if d.get("price2_rs") not in (None, "") else None
    t3 = _amount(d["price3_rs"], "your Tier-3 price in rupees") if d.get("price3_rs") not in (None, "") else None
    prices = tier_prices(t1, float(local), t2, t3)
    if not (prices[1] >= prices[2] >= prices[3] > 0):
        raise SellerError("Prices for bigger trucks must be the same as or lower than Tier 1")
    return prices


def preview(grams: int, local_rs: float, prices: dict[int, float], hp: float = 0.019) -> dict:
    """What households would see for this listing, tier by tier, and the most a seller can ask and still pass."""
    kg = _d(grams) / 1000
    rows = []
    for t in (1, 2, 3):
        sup = _d(prices.get(t) or 0)
        freight = _d(R.TRIP_RS[t]) / R.TIER_KG[t] * kg
        ceiling = sup * (1 + R.HANDLING_CEIL + R.FEE + R.RESERVE) + freight
        ceil_rs = int(ceiling.quantize(Decimal("1"), rounding="ROUND_HALF_UP"))
        est = sup * (1 + _d(hp) + R.FEE + R.RESERVE) + freight
        limit = _d(local_rs) * (1 - R.EPS)
        max_sup = ((limit - freight) / (1 + R.HANDLING_CEIL + R.FEE + R.RESERVE)).quantize(Decimal("0.01"),
                                                                                         rounding=ROUND_FLOOR)
        rows.append({"tier": t, "min_kg": R.TIER_KG[t], "seller_rs": float(sup),
                     "parts": [{"key": "seller", "rs": float(round(sup, 2))},
                               {"key": "freight", "rs": float(round(freight, 2))},
                               {"key": "handling", "rs": float(round(sup * R.HANDLING_CEIL, 2))},
                               {"key": "fee", "rs": float(round(sup * R.FEE, 2))},
                               {"key": "reserve", "rs": float(round(sup * R.RESERVE, 2))}],
                     "ceiling_rs": ceil_rs, "likely_rs": int(est.quantize(Decimal("1"), rounding="ROUND_HALF_UP")),
                     "local_rs": local_rs, "passes": sup > 0 and ceil_rs <= limit, "max_seller_rs": float(max(max_sup, 0)),
                     "saving_rs": round(float(local_rs) - ceil_rs, 2)})
    first = next((r["tier"] for r in rows if r["passes"]), 0)
    return {"tiers": rows, "first_tier": first, "passes": bool(first), "max_tier1_rs": rows[0]["max_seller_rs"]}


def _sku_for(db: Session, s: Seller, d: dict) -> tuple[Sku | None, dict]:
    """An existing pack (sku_id) or a new one the seller describes (it waits for an admin's price check)."""
    if d.get("sku_id"):
        sku = db.get(Sku, d["sku_id"])
        if sku is None or sku.status == "rejected":
            raise SellerError("Choose a product from the list", 404)
        return sku, {"grams": sku.grams, "local": sku.local_rs, "new": False}
    tid = d.get("type_id")
    if tid not in D.TYPES or D.TYPES[tid].get("category") == "excluded":
        raise SellerError("Choose the kind of product")
    brand = (d.get("brand") or "").strip()[:60]
    pack = (d.get("pack") or "").strip()[:40]
    if not pack:
        raise SellerError("Describe the pack, like 1 kg packet")
    grams = _int(d.get("grams"), "the shipping weight in grams", 1, 100000)
    mrp = 0 if D.TYPES[tid].get("fresh") else _int(d.get("mrp_rs"), "the MRP in rupees", 1, 1_000_000)
    local = _amount(d.get("local_rs") or mrp or 0, "the village shop price in rupees", most=1_000_000)
    if mrp and local > mrp:
        raise SellerError("The village price cannot be above the MRP")
    return None, {"grams": grams, "local": local, "new": True, "type_id": tid, "brand": brand, "pack": pack, "mrp": mrp,
                  "variant": (d.get("variant") or "").strip()[:80], "maker": (d.get("maker") or s.name).strip()[:100],
                  "origin": (d.get("origin") or "India").strip()[:40],
                  "barcode": re.sub(r"\D", "", d.get("barcode") or "")[:14],
                  "shelf": _int(d.get("shelf_days") or D.TYPES[tid].get("shelf", 365), "the shelf life in days", 1, 3650)}


def check(db: Session, s: Seller, d: dict) -> dict:
    sku, info = _sku_for(db, s, d)
    prices = prices_from(d, info["local"])
    out = preview(info["grams"], info["local"], prices)
    out["sku_id"] = sku.id if sku else None
    out["new_sku"] = info["new"]
    return out


def save_listing(db: Session, s: Seller, d: dict, listing: Listing | None = None) -> Listing:
    if listing is not None:
        sku = db.get(Sku, listing.sku_id)
        info = {"grams": sku.grams, "local": sku.local_rs, "new": False}
    else:
        sku, info = _sku_for(db, s, d)
    prices = prices_from(d, info["local"]) if (listing is None or d.get("price_rs")) else {
        1: listing.t1_paise / 100, 2: listing.t2_paise / 100, 3: listing.t3_paise / 100}
    pv = preview(info["grams"], info["local"], prices)
    if not pv["passes"]:
        raise SellerError(f"Too high: households would pay more than the village shop. Your Tier-1 price can be at most "
                          f"₹{pv['max_tier1_rs']:,.2f}.", 422)
    cap = _int(d.get("cap_units", listing.cap_units if listing else 200), "the most packs per truck", 1, 10000)
    lead = _int(d.get("lead_days", listing.lead_days if listing else 2), "the days you need to deliver", 0, 30)
    case = _int(d.get("case_units", listing.case_units if listing else 1), "the packs in one case", 1, 1000)
    delivery = d.get("delivery", listing.delivery if listing else "to_order")
    if delivery not in ("to_order", "hub_stock"):
        delivery = "to_order"
    if sku is None:
        tid = info["type_id"]
        sid = re.sub(r"[^a-z0-9]+", "-", f"{info['brand']} {tid} {info['pack']}".lower()).strip("-")[:30]
        sid = f"{sid}-{new_id('x', 4)[2:].lower()}"
        amount, unit = info["grams"], "g"
        sku = Sku(id=sid, type_id=tid, brand=info["brand"], variant=info["variant"], grams=info["grams"],
                  mrp_rs=info["mrp"], local_rs=int(round(info["local"])), gap=0.15, status="review", proposed_by=s.id,
                  data={"pack": info["pack"], "maker": info["maker"], "origin": info["origin"],
                        "measure": [amount, unit, "packet"], "specs": {}, "shelf": info["shelf"], "partner": False,
                        **({"barcode": info["barcode"]} if info.get("barcode") else {})})
        db.add(sku)
        db.flush()
    if delivery == "hub_stock" and D.TYPES.get(sku.type_id, {}).get("fresh"):
        raise SellerError("Fruits and vegetables are bought fresh for each truck: they cannot be stocked at the hub")
    if listing is None:
        listing = db.scalar(select(Listing).where(Listing.seller_id == s.id, Listing.sku_id == sku.id))
    if listing is None:
        listing = Listing(id=new_id("l"), seller_id=s.id, sku_id=sku.id, t1_paise=0, t2_paise=0, t3_paise=0)
        db.add(listing)
    listing.t1_paise, listing.t2_paise, listing.t3_paise = (int(round(prices[t] * 100)) for t in (1, 2, 3))
    listing.cap_units, listing.lead_days, listing.case_units, listing.delivery = cap, lead, case, delivery
    if d.get("pause") is True:
        listing.status = "paused"
    elif s.state == "approved" and sku.status == "live":
        listing.status = "live"
    else:
        listing.status = "review"
    db.flush()
    cat.bump()
    emit(db, "approvals", {"listing": listing.id}, ["admin"])
    return listing


def review_sku(db: Session, sku: Sku, approve: bool, local_rs: float | None, by: str) -> Sku:
    if sku.status != "review":
        raise SellerError("This product is not waiting for review", 409)
    if approve:
        if local_rs is not None:
            sku.local_rs = int(round(_amount(local_rs, "the checked village price")))
        sku.status = "live"
        for lst in db.scalars(select(Listing).where(Listing.sku_id == sku.id, Listing.status == "review")):
            seller = db.get(Seller, lst.seller_id)
            if seller and seller.state == "approved":
                lst.status = "live"
    else:
        sku.status = "rejected"
        for lst in db.scalars(select(Listing).where(Listing.sku_id == sku.id)):
            lst.status = "rejected"
    ledger.append(db, "PRODUCT_APPROVED" if approve else "PRODUCT_REJECTED", {"sku": sku.id, "by": by,
                                                                              "local_rs": sku.local_rs})
    cat.bump()
    return sku


def listing_rows(db: Session, s: Seller, lang: str = "en") -> list[dict]:
    st = cat.state(db)
    out = []
    for lst in db.scalars(select(Listing).where(Listing.seller_id == s.id).order_by(Listing.created_at.desc())):
        sku = db.get(Sku, lst.sku_id)
        it = st.items.get(lst.sku_id)
        pv = preview(sku.grams, sku.local_rs, {1: lst.t1_paise / 100, 2: lst.t2_paise / 100, 3: lst.t3_paise / 100})
        out.append({"id": lst.id, "sku_id": lst.sku_id, "name": (it.name.get(lang) if it else sku.id), **cat.look(it),
                    "pack": (it.pack.get(lang) or it.pack.get("en")) if it else (sku.data or {}).get("pack", ""),
                    "sku_status": sku.status, "status": lst.status, "prices_rs": [lst.t1_paise / 100, lst.t2_paise / 100,
                                                                               lst.t3_paise / 100],
                    "cap_units": lst.cap_units, "lead_days": lst.lead_days, "delivery": lst.delivery,
                    "case_units": lst.case_units, "local_rs": sku.local_rs, "first_tier": pv["first_tier"],
                    "ceiling_rs": pv["tiers"][max(pv["first_tier"], 1) - 1]["ceiling_rs"]})
    return out


# ------------------------------------------------------------------------------------------------ orders, stock, payouts
def purchase_orders(db: Session, s: Seller, lang: str = "en") -> list[dict]:
    st = cat.state(db)
    out = []
    for po in db.scalars(select(PurchaseOrder).where(PurchaseOrder.seller_id == s.id)
                         .order_by(PurchaseOrder.created_at.desc()).limit(100)):
        run = db.get(Run, po.run_id)
        hub = db.get(Hub, run.hub_id) if run else None
        out.append({"id": po.id, "run": run.number if run else None, "hub": hub.name if hub else "",
                    "hub_place": hub.place_name if hub else "", "source": po.source, "state": po.state,
                    "created_at": iso(po.created_at), "received": po.received,
                    "lines": [{**ln, "name": st.items[ln["sku_id"]].name.get(lang) if ln["sku_id"] in st.items else
                               ln["sku_id"], **cat.look(st.items.get(ln["sku_id"])),
                               "rs": ln["unit_paise"] * ln["units"] / 100} for ln in po.lines],
                    "total_rs": sum(ln["unit_paise"] * ln["units"] for ln in po.lines) / 100})
    return out


def announce(db: Session, s: Seller, d: dict) -> Shipment:
    if s.state != "approved":
        raise SellerError("Your account must be approved before you send stock", 409)
    hub = db.get(Hub, d.get("hub_id") or "")
    if hub is None or not hub.active:
        raise SellerError("Choose a hub")
    lines = []
    for ln in d.get("lines") or []:
        lst = db.scalar(select(Listing).where(Listing.seller_id == s.id, Listing.sku_id == ln.get("sku_id")))
        if lst is None or lst.delivery != "hub_stock" or lst.status != "live":
            raise SellerError("Only live listings set to 'stock at the hub' can be sent")
        units = _int(ln.get("units"), "the number of packs", 1, 100000)
        bb = ln.get("best_before")
        try:
            best = datetime.fromisoformat(bb) if bb else None
        except ValueError:
            raise SellerError("Best-before must be a date like 2027-06-30") from None
        if best and best < now() + timedelta(days=R.MIN_LIFE_LEFT_DAYS):
            raise SellerError(f"Stock needs at least {R.MIN_LIFE_LEFT_DAYS} days of shelf life left")
        lines.append({"sku_id": lst.sku_id, "units": units, "best_before": iso(best) if best else None})
    if not lines:
        raise SellerError("Add at least one product")
    hours = _amount(d.get("eta_hours") or 24, "hours until it arrives", most=24 * 30)
    sh = Shipment(id=new_id("sh"), seller_id=s.id, hub_id=hub.id, lines=lines, eta=now() + timedelta(hours=hours),
                  vehicle=(d.get("vehicle") or "")[:40])
    db.add(sh)
    emit(db, "hub", {"shipment": sh.id}, [f"hub:{hub.id}", "admin"])
    return sh


def check_in(db: Session, sh: Shipment, checked: dict, by: str) -> list[StockLot]:
    if sh.state != "announced":
        raise SellerError("Already checked in", 409)
    lots = []
    result = {}
    for ln in sh.lines:
        c = checked.get(ln["sku_id"]) or {}
        good = _int(c.get("good", ln["units"]), "good packs", 0, ln["units"])
        damaged = _int(c.get("damaged", 0), "damaged packs", 0, ln["units"])
        if good + damaged > ln["units"]:
            raise SellerError(f"Counts for {ln['sku_id']} add up to more than were sent")
        result[ln["sku_id"]] = {"good": good, "damaged": damaged, "short": ln["units"] - good - damaged}
        if good:
            bb = datetime.fromisoformat(ln["best_before"].rstrip("Z")) if ln.get("best_before") else None
            lot = StockLot(id=new_id("lot"), seller_id=sh.seller_id, hub_id=sh.hub_id, sku_id=ln["sku_id"],
                           shipment_id=sh.id, units_in=good, on_shelf=good, reserved={}, best_before=bb,
                           return_by=now() + timedelta(days=R.CONSIGN_MAX_DAYS))
            db.add(lot)
            lots.append(lot)
    sh.checked, sh.state, sh.received_at = result, "received", now()
    ledger.append(db, "STOCK_CHECKED_IN", {"shipment": sh.id, "checked": result, "by": by})
    emit(db, "seller", {"shipment": sh.id}, [f"seller:{sh.seller_id}"])
    db.flush()
    return lots


def stock_rows(db: Session, seller_id: str | None = None, hub_id: str | None = None, lang: str = "en") -> list[dict]:
    st = cat.state(db)
    q = select(StockLot).order_by(StockLot.created_at.desc())
    if seller_id:
        q = q.where(StockLot.seller_id == seller_id)
    if hub_id:
        q = q.where(StockLot.hub_id == hub_id)
    sellers = {s.id: s.name for s in db.scalars(select(Seller))}
    out = []
    for lot in db.scalars(q.limit(300)):
        it = st.items.get(lot.sku_id)
        out.append({"id": lot.id, "sku_id": lot.sku_id, "name": it.name.get(lang) if it else lot.sku_id, **cat.look(it),
                    "pack": (it.pack.get(lang) or it.pack.get("en")) if it else "", "seller": sellers.get(lot.seller_id, ""),
                    "units_in": lot.units_in, "on_shelf": lot.on_shelf, "reserved": sum((lot.reserved or {}).values()),
                    "picked": lot.picked, "returned": lot.returned, "best_before": iso(lot.best_before),
                    "return_by": iso(lot.return_by), "return_due": lot.return_by <= now() and lot.on_shelf > 0})
    return out


def return_lot(db: Session, lot: StockLot) -> StockLot:
    free = lot.on_shelf - sum((lot.reserved or {}).values())
    if free <= 0:
        raise SellerError("Nothing free to return", 409)
    lot.on_shelf -= free
    lot.returned += free
    ledger.append(db, "STOCK_RETURNED", {"lot": lot.id, "units": free})
    return lot


def payouts(db: Session, s: Seller) -> dict:
    rows = list(db.scalars(select(Payout).where(Payout.seller_id == s.id).order_by(Payout.created_at.desc())))
    return {"rows": [{"id": p.id, "po": p.po_id, "gross_rs": p.gross_paise / 100, "storage_rs": p.storage_paise / 100,
                      "net_rs": p.net_paise / 100, "state": p.state, "due_at": iso(p.due_at), "paid_at": iso(p.paid_at)}
                     for p in rows],
            "due_rs": sum(p.net_paise for p in rows if p.state == "due") / 100,
            "paid_rs": sum(p.net_paise for p in rows if p.state == "paid") / 100}


def demand_brief(db: Session, s: Seller, lang: str = "en") -> list[dict]:
    """Forward demand for this seller's packs: paid orders waiting for a truck, by hub."""
    st = cat.state(db)
    mine = {x.sku_id for x in db.scalars(select(Listing).where(Listing.seller_id == s.id))}
    if not mine:
        return []
    q = (select(OrderLine.sku_id, Order.hub_id, func.sum(OrderLine.qty)).join(Order, Order.id == OrderLine.order_id)
         .where(Order.state == "paid", OrderLine.sku_id.in_(mine)).group_by(OrderLine.sku_id, Order.hub_id))
    hubs = {h.id: h.name for h in db.scalars(select(Hub))}
    out = []
    for sku_id, hub_id, units in db.execute(q):
        it = st.items.get(sku_id)
        out.append({"sku_id": sku_id, "name": it.name.get(lang) if it else sku_id, **cat.look(it), "hub": hubs.get(hub_id, ""),
                    "units_waiting": int(units or 0)})
    return sorted(out, key=lambda r: -r["units_waiting"])
