"""First run: the catalogue, and (GRAMPOOL_SAMPLE_DATA=1) sample sellers so the shop can take orders on day one.

Sample sellers list every pack at a sample price (the village price less the sample gap). They are marked as
samples; real sellers sign up in the seller portal and their listings compete with the same open-book rules.
"""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog import service as cat
from app.config import settings
from app.db import new_id
from app.models import Listing, Seller, Sku
from app.services import sellers

SAMPLES = (("sample-grocery", "GramPool sample seller", "distributor", False),
           ("sample-growers", "Local growers (sample)", "farmer", True))


def bootstrap(db: Session) -> dict:
    added = cat.seed_catalog(db)
    made = 0
    if settings.sample_data:
        for sid, name, kind, fresh in SAMPLES:
            s = db.get(Seller, sid)
            if s is None:
                s = Seller(id=sid, name=name, kind=kind, state="approved", sample=True,
                           profile={"legal_name": name, "contact": "GramPool", "address": "Sample data",
                                    "gst_note": "Sample seller", "bank_last4": "0000", "ifsc": "SBIN0000000",
                                    "delivery": ["to_order"]})
                db.add(s)
                db.flush()
            have = set(db.scalars(select(Listing.sku_id).where(Listing.seller_id == sid)))
            st = cat.state(db)
            for sku in db.scalars(select(Sku).where(Sku.status == "live")):
                it = st.items.get(sku.id)
                if it is None or sku.id in have or it.fresh != fresh or it.category == "excluded":
                    continue
                t1 = float((Decimal(sku.local_rs) * (1 - Decimal(str(sku.gap)))).quantize(Decimal("0.01")))
                prices = sellers.tier_prices(t1, sku.local_rs)
                pv = sellers.preview(sku.grams, sku.local_rs, prices)
                if not pv["passes"]:
                    continue
                db.add(Listing(id=new_id("l"), seller_id=sid, sku_id=sku.id, t1_paise=int(round(prices[1] * 100)),
                               t2_paise=int(round(prices[2] * 100)), t3_paise=int(round(prices[3] * 100)),
                               cap_units=2000, lead_days=1 if fresh else 2, delivery="to_order", status="live"))
                made += 1
        db.flush()
        cat.bump()
    return {"skus_added": added, "sample_listings": made}
