"""Small lookups that make forms right the first time, all free and keyless:

- India Post PIN codes (api.postalpincode.in): post office, block, district and state for a 6-digit PIN.
- Bank branches by IFSC (ifsc.razorpay.com, Razorpay's open IFSC data from RBI): bank, branch and city, so a
  seller's payouts go to a branch that exists.
- Packed products by barcode (Open Food Facts, ODbL): name, brand and pack size for a seller's new listing.

Each answer is kept in memory (PIN codes and IFSC for a month, barcodes for a week). Not found is an answer too.
"""
from __future__ import annotations

import re

from app.config import settings
from app.integrations import core

DAY = 86400
PIN_RE = re.compile(r"^[1-9]\d{5}$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")


# ------------------------------------------------------------------------------------------------ PIN codes
def pincode(pin: str, *, fresh: bool = False) -> dict | None:
    """{"pin", "found", "district", "state", "offices": [...]} or None when India Post's API could not be reached."""
    pin = re.sub(r"\D", "", pin or "")
    if not PIN_RE.match(pin):
        return {"pin": pin, "found": False, "reason": "format"}
    key = f"pin:{pin}"
    hit = None if fresh else core.memo_get(key)
    if hit:
        return hit
    r = core.call("india_post", "GET", f"{settings.pincode_url}/pincode/{pin}", timeout=8.0, force=fresh)
    if r is None or not r.ok:
        return None
    body = r.body[0] if isinstance(r.body, list) and r.body else r.body
    offices = (body.get("PostOffice") or []) if isinstance(body, dict) else []
    if not offices:
        out = {"pin": pin, "found": False, "reason": "unknown"}
        core.memo_put(key, out, 7 * DAY)
        return out
    rows = [{"name": o.get("Name", ""), "branch": o.get("BranchType", ""), "delivery": o.get("DeliveryStatus", ""),
             "block": o.get("Block", ""), "district": o.get("District", ""), "state": o.get("State", "")}
            for o in offices[:30]]
    # The PIN's own head or sub post office first: India Post lists its branch offices in no useful order, and the
    # screens name the first office ("Nelamangala post office", not one village branch among twenty).
    rows.sort(key=lambda o: 0 if "head" in o["branch"].lower() else 1 if "sub" in o["branch"].lower() else 2)
    out = {"pin": pin, "found": True, "district": rows[0]["district"], "state": rows[0]["state"], "offices": rows,
           "source": "India Post"}
    core.memo_put(key, out, 30 * DAY)
    return out


# ------------------------------------------------------------------------------------------------ IFSC
def ifsc(code: str, *, fresh: bool = False) -> dict | None:
    """{"ifsc", "found", "bank", "branch", ...} or None when the IFSC service could not be reached."""
    code = (code or "").strip().upper()
    if not IFSC_RE.match(code):
        return {"ifsc": code, "found": False, "reason": "format"}
    key = f"ifsc:{code}"
    hit = None if fresh else core.memo_get(key)
    if hit:
        return hit
    r = core.call("razorpay_ifsc", "GET", f"{settings.ifsc_url}/{code}", expected=(404,), force=fresh)
    if r is None:
        return None
    if r.status == 404:
        out = {"ifsc": code, "found": False, "reason": "unknown"}
        core.memo_put(key, out, 7 * DAY)
        return out
    if not r.ok or not isinstance(r.body, dict) or not r.body.get("BANK"):
        return None
    b = r.body
    out = {"ifsc": code, "found": True, "bank": b.get("BANK", ""), "branch": b.get("BRANCH", ""),
           "city": b.get("CITY") or b.get("CENTRE", ""), "district": b.get("DISTRICT", ""), "state": b.get("STATE", ""),
           "address": (b.get("ADDRESS") or "")[:200], "upi": bool(b.get("UPI")), "neft": bool(b.get("NEFT")),
           "imps": bool(b.get("IMPS")), "rtgs": bool(b.get("RTGS")), "source": "Razorpay IFSC (RBI data)"}
    core.memo_put(key, out, 30 * DAY)
    return out


# ------------------------------------------------------------------------------------------------ barcodes
def gtin_ok(code: str) -> bool:
    """EAN-8, UPC-A, EAN-13 or GTIN-14 with a correct check digit (GS1 modulo 10)."""
    if not re.fullmatch(r"\d{8}|\d{12,14}", code or ""):
        return False
    digits = [int(c) for c in code]
    body, check = digits[:-1], digits[-1]
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


def barcode(code: str, *, fresh: bool = False) -> dict | None:
    """{"barcode", "found", "name", "brand", "quantity", "image", ...} or None when Open Food Facts could not answer."""
    code = re.sub(r"\D", "", code or "")
    if not gtin_ok(code):
        return {"barcode": code, "found": False, "reason": "format"}
    key = f"gtin:{code}"
    hit = None if fresh else core.memo_get(key)
    if hit:
        return hit
    r = core.call("open_food_facts", "GET", f"{settings.off_url}/api/v2/product/{code}.json",
                  params={"fields": "code,product_name,product_name_en,brands,quantity,image_front_small_url,"
                                    "categories_tags,countries_tags"},
                  expected=(404,), timeout=8.0, force=fresh)
    if r is None:
        return None
    p = r.body.get("product") if isinstance(r.body, dict) else None
    if r.status == 404 or not p or (isinstance(r.body, dict) and r.body.get("status") == 0):
        out = {"barcode": code, "found": False, "reason": "unknown"}
        core.memo_put(key, out, DAY)
        return out
    img = p.get("image_front_small_url") or ""
    out = {"barcode": code, "found": True, "name": (p.get("product_name_en") or p.get("product_name") or "")[:100],
           "brand": (p.get("brands") or "").split(",")[0].strip()[:60], "quantity": (p.get("quantity") or "")[:40],
           "image": img if img.startswith("https://images.openfoodfacts.org/") or
           img.startswith("https://static.openfoodfacts.org/") else "",
           "india": "en:india" in (p.get("countries_tags") or []),
           "source": "Open Food Facts (ODbL)", "url": f"https://world.openfoodfacts.org/product/{code}"}
    core.memo_put(key, out, 7 * DAY)
    return out


def self_test_pincode() -> dict:
    r = pincode("560001", fresh=True)
    return {"ok": bool(r and r.get("found")), "detail": f"560001 → {r['offices'][0]['name']}, {r['district']}, "
            f"{r['state']}" if r and r.get("found") else "no answer"}


def self_test_ifsc() -> dict:
    r = ifsc("HDFC0CAGSBK", fresh=True)
    return {"ok": bool(r and r.get("found")), "detail": f"HDFC0CAGSBK → {r['bank']}, {r['branch']}"
            if r and r.get("found") else "no answer"}


def self_test_barcode() -> dict:
    r = barcode("3017620422003", fresh=True)                 # the example in Open Food Facts' API documentation
    return {"ok": bool(r and r.get("found")), "detail": f"3017620422003 → {r['brand']} {r['name']}"
            if r and r.get("found") else "no answer"}
