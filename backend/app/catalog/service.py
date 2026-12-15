"""The catalogue as the shop, the search and the pricing see it.

Product types and SKUs live in the database (seeded from catalog/data.py). A pack can be ordered only when at least
one approved seller has a live listing that passes Never-Worse; its ceiling (what is blocked at payment) comes from
the dearest such listing at the first tier where one passes, so the final price can never be higher.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog import data as D
from app.catalog.items import build_item, declarations, gates
from app.catalog.search import index_for
from app.core import rules as R
from app.core.models import Item
from app.core.money import d, r0
from app.models import Listing, ProductType, Seller, Sku
from app.pricing import openbook as ob

LANGS = ("en", "kn", "hi")
TYPICAL_HANDLING = 0.019   # what kitting and last mile usually cost (shown as the likely price before a truck)

_lock = threading.Lock()
_state: dict = {"version": 0, "built": -1, "data": None}


def bump() -> None:
    """Call after any change to SKUs or listings."""
    with _lock:
        _state["version"] += 1


# ------------------------------------------------------------------------------------------------ seeding
def seed_catalog(db: Session) -> int:
    """Insert the product types and SKUs from catalog/data.py that are not in the database yet."""
    have_types = set(db.scalars(select(ProductType.id)))
    for tid, t in D.TYPES.items():
        if tid not in have_types:
            db.add(ProductType(id=tid, aisle=t["aisle"], names={"en": t["names"][0], "kn": t["names"][1],
                                                               "hi": t["names"][2]},
                               data={k: v for k, v in t.items() if k not in ("names", "aisle")}))
    db.flush()
    have = set(db.scalars(select(Sku.id)))
    added = 0
    for s in D.SKUS:
        if s["id"] in have:
            continue
        db.add(Sku(id=s["id"], type_id=s["type"], brand=s["brand"], variant=s["variant"], grams=s["grams"],
                   mrp_rs=s["mrp"], local_rs=s["local"], gap=s["gap"], status="live", data=_sku_data(s)))
        added += 1
    db.flush()
    bump()
    return added


def _sku_data(s: dict) -> dict:
    keys = ("pack", "pack_kn", "pack_hi", "maker", "measure", "specs", "partner", "shelf", "origin", "sack", "aliases")
    out = {k: s.get(k) for k in keys}
    out["measure"] = list(s["measure"])
    return out


def sku_dict(row: Sku) -> dict:
    x = dict(row.data or {})
    return dict(id=row.id, type=row.type_id, brand=row.brand, variant=row.variant, pack=x.get("pack", ""),
                grams=row.grams, mrp=row.mrp_rs, local=row.local_rs, gap=row.gap, maker=x.get("maker", ""),
                measure=tuple(x.get("measure") or (row.grams, "g", "packet")), specs=x.get("specs") or {},
                pack_kn=x.get("pack_kn"), pack_hi=x.get("pack_hi"), partner=bool(x.get("partner")),
                shelf=x.get("shelf"), origin=x.get("origin") or "India", sack=x.get("sack"),
                aliases=x.get("aliases") or [])


# ------------------------------------------------------------------------------------------------ state
@dataclass
class Offer:
    listing_id: str
    seller_id: str
    seller_name: str
    prices: dict[int, int]        # tier -> paise
    cap: int
    lead_days: int
    delivery: str
    passes: dict[int, bool] = field(default_factory=dict)


@dataclass
class CatalogState:
    items: dict[str, Item]
    offers: dict[str, list[Offer]]
    first_tier: dict[str, int]
    ceiling: dict[str, int]       # rupees per unit (blocked at payment)

    def orderable(self, sku_id: str, hub_tier: int = 1) -> bool:
        it = self.items.get(sku_id)
        ft = self.first_tier.get(sku_id, 0)
        return bool(it and it.status == "live" and it.category != "excluded" and ft and ft <= max(1, hub_tier))

    def index(self):
        return index_for(list(self.items.values()))


def listing_ceiling(item: Item, sup_paise: int, tier: int) -> Decimal:
    sup = d(sup_paise) / 100
    return sup * (1 + R.HANDLING_CEIL + R.FEE + R.RESERVE) + d(R.TRIP_RS[tier]) / R.TIER_KG[tier] * ob.kg(item)


def passes(item: Item, sup_paise: int, tier: int) -> bool:
    return sup_paise > 0 and r0(listing_ceiling(item, sup_paise, tier)) <= d(item.local_rs) * (1 - R.EPS)


def state(db: Session) -> CatalogState:
    with _lock:
        if _state["built"] == _state["version"] and _state["data"] is not None:
            return _state["data"]
        version = _state["version"]
    items: dict[str, Item] = {}
    for row in db.scalars(select(Sku)):
        if row.type_id not in D.TYPES:
            continue
        it = build_item(sku_dict(row))
        it = it.model_copy(update={"status": row.status, "seller_id": row.proposed_by})
        items[row.id] = it
    offers: dict[str, list[Offer]] = {}
    q = (select(Listing, Seller).join(Seller, Seller.id == Listing.seller_id)
         .where(Listing.status == "live", Seller.state == "approved"))
    for lst, seller in db.execute(q):
        it = items.get(lst.sku_id)
        if not it:
            continue
        prices = {1: lst.t1_paise, 2: lst.t2_paise, 3: lst.t3_paise}
        o = Offer(lst.id, seller.id, seller.name, prices, lst.cap_units, lst.lead_days, lst.delivery)
        o.passes = {t: passes(it, prices[t], t) for t in (1, 2, 3)}
        offers.setdefault(lst.sku_id, []).append(o)
    first: dict[str, int] = {}
    ceiling: dict[str, int] = {}
    for sid, it in items.items():
        for t in (1, 2, 3):
            ok = [o for o in offers.get(sid, []) if o.passes[t]]
            if ok:
                first[sid] = t
                ceiling[sid] = r0(max(listing_ceiling(it, o.prices[t], t) for o in ok))
                break
        else:
            first[sid] = 0
    st = CatalogState(items, offers, first, ceiling)
    with _lock:
        if _state["version"] == version:
            _state["data"], _state["built"] = st, version
    return st


# ------------------------------------------------------------------------------------------------ quotes
def eligible(st: CatalogState, sku_id: str, tier: int) -> list[Offer]:
    """Offers that pass Never-Worse at this tier, cheapest first (ties: larger capacity, then listing id)."""
    return sorted((o for o in st.offers.get(sku_id, []) if o.passes.get(tier)),
                  key=lambda o: (o.prices[tier], -o.cap, o.listing_id))


def now_price(st: CatalogState, sku_id: str, hub_kg: float) -> int | None:
    """The price if a truck left today with the paid weight seen so far (at least the tier-1 minimum)."""
    it = st.items.get(sku_id)
    ft = st.first_tier.get(sku_id, 0)
    if not it or not ft:
        return None
    t = max(ft, ob.price_tier(hub_kg) or 1)
    offers = eligible(st, sku_id, t) or eligible(st, sku_id, ft)
    if not offers:
        return None
    tier = t if eligible(st, sku_id, t) else ft
    sup = d(offers[0].prices[tier]) / 100
    fpk = d(R.TRIP_RS[tier]) / d(max(hub_kg, R.TIER_KG[tier]))
    return min(r0(ob.unit_exact(sup, it, TYPICAL_HANDLING, fpk)), st.ceiling[sku_id])


def look(it: Item | None) -> dict:
    """What a product is and the shape of its pack: the app draws its picture and emoji from these."""
    if it is None:
        return {"type_id": "", "container": ""}
    return {"type_id": it.type_id, "container": (it.measure or {}).get("container", "")}


def item_card(st: CatalogState, it: Item, lang: str, hub_kg: float, hub_tier: int) -> dict:
    ft = st.first_tier.get(it.id, 0)
    return {
        "id": it.id, "name": it.name.get(lang) or it.name["en"], "names": it.name, "pack": it.pack.get(lang) or
        it.pack.get("en", ""), "brand": it.brand, "variant": it.variant, **look(it), "aisle": it.aisle,
        "icon": it.icon, "color": it.color, "card": it.card, "fresh": it.fresh, "grams": it.grams,
        "local_rs": it.local_rs, "mrp_rs": it.mrp_rs, "ceiling_rs": st.ceiling.get(it.id),
        "now_rs": now_price(st, it.id, hub_kg), "first_tier": ft, "sellers": len(st.offers.get(it.id, [])),
        "orderable": st.orderable(it.id, hub_tier) and it.status == "live",
        "status": it.status, "excluded": it.category == "excluded",
    }


def item_detail(st: CatalogState, it: Item, lang: str, hub_kg: float, hub_tier: int) -> dict:
    card = item_card(st, it, lang, hub_kg, hub_tier)
    ft = card["first_tier"]
    breakdown = None
    if ft:
        t = max(ft, ob.price_tier(hub_kg) or 1)
        offers = eligible(st, it.id, t) or eligible(st, it.id, ft)
        tier = t if eligible(st, it.id, t) else ft
        if offers:
            fpk = d(R.TRIP_RS[tier]) / d(max(hub_kg, R.TIER_KG[tier]))
            breakdown = ob.breakdown(it, d(offers[0].prices[tier]) / 100, TYPICAL_HANDLING, fpk, tier)
            breakdown["ceiling_rs"] = st.ceiling.get(it.id)
    t = D.TYPES.get(it.type_id, {})
    others = [item_card(st, o, lang, hub_kg, hub_tier) for o in st.items.values()
              if o.type_id == it.type_id and o.id != it.id and o.status == "live"]
    g = gates(it)
    g["G1"] = {"ok": bool(ft), "why": (f"A seller's price passes Never-Worse from Tier {ft}" if ft else
                                       "No seller's price is at least 1% below the village price yet")}
    card.update({
        "breakdown": breakdown, "declarations": declarations(it, lang), "gates": g, "specs": it.specs,
        "shelf_days": it.shelf_days, "maker": it.maker, "origin": it.origin,
        "type_name": t.get("names", [it.type_id])[LANGS.index(lang) if lang in LANGS else 0],
        "seller_names": sorted({o.seller_name for o in st.offers.get(it.id, [])}),
        "others": others[:8],
    })
    return card


def aisles(lang: str) -> list[dict]:
    return [{"id": k, "name": v.get(lang) or v["en"], "names": {x: v[x] for x in LANGS}, "icon": v.get("icon", "Package")}
            for k, v in D.AISLES.items()]
