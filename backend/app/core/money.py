"""Money helpers. Prices are computed in Decimal and settled in whole paise (int).

Published unit prices are whole rupees, so every household pays exactly the same
unit price for an item (rule R2) and half-sack amounts are exact in paise.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

D = Decimal


def d(x) -> Decimal:
    return x if isinstance(x, Decimal) else Decimal(str(x))


def r0(x) -> int:
    """Round half up to a whole rupee (same as floor(x + 0.5) for positive x)."""
    return int(d(x).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def to_paise(rupees) -> int:
    return int((d(rupees) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def rs(paise: int) -> float:
    """Paise to rupees for JSON (exact for whole and half rupees)."""
    return paise / 100


def line_paise(unit_paise: int, qty: float) -> int:
    return int((Decimal(unit_paise) * d(qty)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def inr(rupees, decimals: bool = False) -> str:
    """Indian digit grouping: 114000 -> ₹1,14,000."""
    v = d(rupees)
    neg = v < 0
    v = abs(v)
    whole = int(v) if decimals else r0(v)
    frac = ""
    if decimals:
        cents = int(((v - int(v)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        if cents:
            frac = f".{cents:02d}"
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("−" if neg else "") + "₹" + s + frac


def inr_paise(paise: int) -> str:
    return inr(Decimal(paise) / 100, decimals=True)


def grams_to_kg(g: int) -> float:
    return round(g / 1000, 3)
