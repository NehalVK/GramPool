"""The open-book price (README 6.2).

price on a truck run = supplier price at the tier reached
                     + freight (truck run cost / paid kg on the run) x item weight
                     + kitting & last mile (actual cost, shared in proportion to the supplier's price; ceiling 4% of it)
                     + platform fee 2.75% + Debt-Relief Reserve 0.75% of the supplier price

Ceiling (blocked in escrow): the same formula at the tier's minimum weight and the 4% handling ceiling.
Published unit prices are whole rupees; everyone on a truck run pays the same unit price (R2).
"""
from __future__ import annotations

from decimal import Decimal

from app.core import rules as R
from app.core.money import d, r0


def kg(item) -> Decimal:
    return Decimal(item.grams) / 1000


def ref_supplier_rs(item, tier: int) -> Decimal:
    """Reference purchase price used for the published ceiling: local x (1 - gap - extra tier discount)."""
    return d(item.local_rs) * (1 - d(item.gap) - R.EXTRA[tier])


def ceiling_exact(item, tier: int = 1) -> Decimal:
    sup = ref_supplier_rs(item, tier)
    return sup * (1 + R.HANDLING_CEIL + R.FEE + R.RESERVE) + d(R.TRIP_RS[tier]) / R.TIER_KG[tier] * kg(item)


def ceiling_rs(item, tier: int = 1) -> int:
    return r0(ceiling_exact(item, tier))


def first_tier(item) -> int:
    """Lowest tier at which the published (whole-rupee) ceiling is at least 1% below the local price
    (R4 Never-Worse). The gate checks the number households actually see. 0 = never."""
    for t in (1, 2, 3):
        if d(ceiling_rs(item, t)) <= d(item.local_rs) * (1 - R.EPS):
            return t
    return 0


def unit_exact(sup_rs, item, hp, fpk) -> Decimal:
    return d(sup_rs) * (1 + d(hp) + R.FEE + R.RESERVE) + d(fpk) * kg(item)


def estimate_unit_rs(item, tier: int, route_kg: float, hp: float, sup_rs=None) -> int:
    t = max(1, tier)
    sup = ref_supplier_rs(item, t) if sup_rs is None else d(sup_rs)
    fpk = d(R.TRIP_RS[t]) / d(max(route_kg, R.TIER_KG[t]))
    return min(r0(unit_exact(sup, item, hp, fpk)), ceiling_rs(item, first_tier(item) or 1))


def breakdown(item, sup_rs, hp, fpk, tier: int) -> dict:
    """Every line of the formula, item by item, in rupees (shown to every household)."""
    sup = d(sup_rs)
    parts = [
        {"key": "supplier", "label": f"Supplier price at Tier {tier}", "rs": float(round(sup, 2))},
        {"key": "freight", "label": f"Freight ₹{float(fpk):.2f}/kg × {float(kg(item)):g} kg",
         "rs": float(round(d(fpk) * kg(item), 2))},
        {"key": "handling", "label": f"Kitting & last mile {float(hp) * 100:.1f}% (ceiling 4%)",
         "rs": float(round(sup * d(hp), 2))},
        {"key": "fee", "label": "Platform fee 2.75%", "rs": float(round(sup * R.FEE, 2))},
        {"key": "reserve", "label": "Debt-Relief Reserve 0.75%", "rs": float(round(sup * R.RESERVE, 2))},
    ]
    exact = unit_exact(sup, item, hp, fpk)
    return {"parts": parts, "exact": float(round(exact, 2)), "unit_rs": r0(exact),
            "ceiling_rs": ceiling_rs(item, first_tier(item) or 1), "local_rs": item.local_rs}


def vehicle_for(kg_total: float) -> int:
    """Smallest truck whose payload carries the route (tier numbering of the published truck sizes)."""
    for t in (1, 2, 3):
        if kg_total <= R.PAYLOAD_KG[t]:
            return t
    return 3


def price_tier(kg_total: float) -> int:
    """t* = highest tier whose minimum <= paid route weight. 0 = below the solo-dispatch lock."""
    t = 0
    for k in (1, 2, 3):
        if kg_total >= R.TIER_KG[k]:
            t = k
    return t
