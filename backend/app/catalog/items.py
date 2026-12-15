"""Catalog: branded SKUs built from catalog.data, gates G1-G6 and the Pool-Worthiness Score (README 6.6)."""
from __future__ import annotations

from app.catalog import data as D
from app.core import rules as R
from app.core.models import Item
from app.pricing import openbook as ob

CONTAINER = {
    "tin": ("tin", "ಡಬ್ಬ", "टिन"), "jar": ("jar", "ಜಾರ್", "जार"), "pouch": ("pouch", "ಪೌಚ್", "पाउच"),
    "bottle": ("bottle", "ಬಾಟಲಿ", "बोतल"), "packet": ("packet", "ಪ್ಯಾಕೆಟ್", "पैकेट"), "bag": ("bag", "ಚೀಲ", "बोरी"),
    "sack": ("sack", "ಚೀಲ", "बोरी"), "box": ("box", "ಪೆಟ್ಟಿಗೆ", "डिब्बा"), "pack": ("pack", "ಪ್ಯಾಕ್", "पैक"),
    "tube": ("tube", "ಟ್ಯೂಬ್", "ट्यूब"), "strip": ("strip", "ಪಟ್ಟಿ", "पट्टी"), "piece": ("piece", "", ""),
}
UNIT = {"g": ("g", "ಗ್ರಾಂ", "ग्राम"), "kg": ("kg", "ಕೆಜಿ", "किलो"), "ml": ("ml", "ಮಿಲಿ", "मिली"), "L": ("L", "ಲೀ", "लीटर")}
UNIT_WORDS = {"tin": D.TIN, "jar": D.TIN, "pouch": D.PACKET, "packet": D.PACKET, "bag": D.SACK, "sack": D.SACK,
              "box": D.BOX, "pack": D.PACKET, "bottle": D.BOTTLE, "tube": D.PACKET, "strip": D.PACKET, "piece": []}


def pack_text(measure: dict, lang: str) -> str:
    """'5 L tin' / '5 ಲೀ ಡಬ್ಬ' / '5 लीटर टिन' from a structured measure."""
    i = {"en": 0, "kn": 1, "hi": 2}.get(lang, 0)
    amt, unit, cont = measure.get("amount", 0), measure.get("unit", "g"), measure.get("container", "packet")
    if unit == "pc":
        return {"en": f"pack of {amt:g}", "kn": f"{amt:g} ರ ಪ್ಯಾಕ್", "hi": f"{amt:g} का पैक"}[["en", "kn", "hi"][i]]
    if unit == "g" and amt >= 1000:
        amt, unit = amt / 1000, "kg"
    elif unit == "ml" and amt >= 1000:
        amt, unit = amt / 1000, "L"
    words = CONTAINER.get(cont, CONTAINER["packet"])
    return f"{amt:g} {UNIT[unit][i]} {words[i]}".strip()


def build_item(sku: dict) -> Item:
    t = D.TYPES[sku["type"]]
    amount, unit, cont = sku["measure"]
    measure = {"amount": amount, "unit": unit, "container": cont}
    names = t["names"]
    brand = sku["brand"]
    variant = sku["variant"]
    excluded = t.get("category") == "excluded"

    def nm(i: int) -> str:
        base = names[i]
        if excluded or not brand:
            return base
        return f"{brand} {base[0].lower() + base[1:] if i == 0 and not base.startswith(('Sona', 'Basmati')) else base}"

    pack = {"en": sku["pack"], "kn": sku["pack_kn"] or pack_text(measure, "kn"),
            "hi": sku["pack_hi"] or pack_text(measure, "hi")}
    aliases = [a.lower() for a in sku.get("aliases", [])]
    return Item(
        id=sku["id"], name={"en": nm(0), "kn": nm(1), "hi": nm(2)}, pack=pack, grams=sku["grams"],
        local_rs=sku["local"], gap=sku["gap"], category=t.get("category", "partner" if sku["partner"] else "staple"),
        card=t.get("card", ""), color=t.get("color", "#475569"), icon=t.get("icon", "Package"), aliases=aliases,
        sack=bool(sku["sack"] if sku["sack"] is not None else t.get("sack", False)),
        licensed=bool(t.get("licensed", False)), grade=t.get("grade", "single"),
        shelf_days=sku["shelf"] or t.get("shelf", 365), b=t.get("b", 0.0),
        price_controlled=bool(t.get("price_controlled", False)), fresh=bool(t.get("fresh", False)),
        small_pack_cheaper=bool(t.get("small_pack_cheaper", False)), partner_deal=bool(sku["partner"]),
        unit_words=list(UNIT_WORDS.get(cont, [])), type_id=sku["type"], aisle=t["aisle"], brand=brand, variant=variant,
        measure=measure, mrp_rs=sku["mrp"], hsn=t.get("hsn", ""), gst_pct=t.get("gst", 0), maker=sku["maker"],
        origin=sku["origin"], care="As printed on the pack" if sku["maker"] else "", specs=dict(sku["specs"]),
        status="live")


def seed_items() -> list[Item]:
    items = [build_item(s) for s in D.SKUS]
    for it in items:
        if it.category == "partner":
            pass
        assert it.local_rs <= it.mrp_rs or not it.mrp_rs, f"{it.id}: the village price cannot be above the MRP"
    return items


# ------------------------------------------------------------------------- display helpers
def type_of(item: Item) -> dict:
    return D.TYPES.get(item.type_id, {})


def type_name(type_id: str, lang: str = "en") -> str:
    t = D.TYPES.get(type_id)
    if not t:
        return type_id
    return t["names"][{"en": 0, "kn": 1, "hi": 2}.get(lang, 0)]


_PER = {"kg": ("per kg", "ಕೆಜಿಗೆ", "प्रति किलो"), "litre": ("per litre", "ಲೀಟರ್‌ಗೆ", "प्रति लीटर"),
        "piece": ("per piece", "ಒಂದಕ್ಕೆ", "प्रति नग")}
_L = {"en": 0, "kn": 1, "hi": 2}


def unit_price(item: Item, rs: float, lang: str = "en") -> str:
    """Unit sale price as Legal Metrology asks for it: per kg, per litre or per piece."""
    m = item.measure or {}
    amt, unit = m.get("amount") or 0, m.get("unit")
    if not amt:
        return ""
    per, value = {"g": ("kg", rs / amt * 1000), "ml": ("litre", rs / amt * 1000), "pc": ("piece", rs / amt)}.get(unit, (None, 0))
    if not per:
        return ""
    word = _PER[per][_L.get(lang, 0)]
    return f"₹{value:,.2f} {word}" if lang == "en" else (f"{word} ₹{value:,.2f}" if lang == "kn" else f"₹{value:,.2f} {word}")


# the declarations' labels and the site's own words in them, in English, Kannada and Hindi
_DECL = {
    "name": ("Common name", "ಸಾಮಾನ್ಯ ಹೆಸರು", "सामान्य नाम"),
    "brand": ("Brand", "ಬ್ರ್ಯಾಂಡ್", "ब्रांड"),
    "qty": ("Net quantity", "ನಿವ್ವಳ ಪ್ರಮಾಣ", "शुद्ध मात्रा"),
    "mrp": ("MRP (incl. of all taxes)", "ಗರಿಷ್ಠ ಚಿಲ್ಲರೆ ಬೆಲೆ (ಎಲ್ಲಾ ತೆರಿಗೆ ಸೇರಿ)", "अधिकतम खुदरा मूल्य (सभी कर सहित)"),
    "loose": ("Not applicable (loose fresh produce)", "ಅನ್ವಯಿಸುವುದಿಲ್ಲ (ಬಿಡಿ ತಾಜಾ ಉತ್ಪನ್ನ)", "लागू नहीं (खुली ताज़ा उपज)"),
    "unit": ("Unit sale price (at MRP)", "ಒಂದು ಘಟಕದ ಬೆಲೆ (MRP ಪ್ರಕಾರ)", "इकाई बिक्री मूल्य (MRP पर)"),
    "maker": ("Manufacturer or packer", "ತಯಾರಕರು ಅಥವಾ ಪ್ಯಾಕ್ ಮಾಡಿದವರು", "निर्माता या पैक करने वाले"),
    "origin": ("Country of origin", "ಮೂಲ ದೇಶ", "मूल देश"),
    "care": ("Consumer care", "ಗ್ರಾಹಕ ಸಹಾಯ", "उपभोक्ता सहायता"),
    "printed": ("As printed on the pack", "ಪ್ಯಾಕ್ ಮೇಲೆ ಮುದ್ರಿಸಿದಂತೆ", "पैक पर छपे अनुसार"),
    "best": ("Best before", "ಇದರೊಳಗೆ ಬಳಸಿ", "इससे पहले इस्तेमाल करें"),
    "fresh": ("Fresh: eat within about {n} days of delivery", "ತಾಜಾ: ತಲುಪಿದ ಸುಮಾರು {n} ದಿನಗಳೊಳಗೆ ಬಳಸಿ",
              "ताज़ा: पहुँचने के लगभग {n} दिन के भीतर खाएँ"),
    "packed": ("{n} days from packing (date printed on the pack)", "ಪ್ಯಾಕ್ ಮಾಡಿದ ದಿನದಿಂದ {n} ದಿನ (ದಿನಾಂಕ ಪ್ಯಾಕ್ ಮೇಲೆ ಇದೆ)",
               "पैकिंग से {n} दिन (तारीख़ पैक पर छपी है)"),
    "veg": ("Veg / non-veg", "ಸಸ್ಯಾಹಾರ / ಮಾಂಸಾಹಾರ", "शाकाहारी / मांसाहारी"),
    "isveg": ("Vegetarian", "ಸಸ್ಯಾಹಾರ", "शाकाहारी"),
    "nonveg": ("Non-vegetarian", "ಮಾಂಸಾಹಾರ", "मांसाहारी"),
    "gst": ("HSN and GST", "HSN ಮತ್ತು GST", "HSN और GST"),
    "sample": ("sample rate, check before filing", "ಮಾದರಿ ದರ, ಸಲ್ಲಿಸುವ ಮೊದಲು ಪರಿಶೀಲಿಸಿ", "नमूना दर, दाखिल करने से पहले जाँचें"),
    "India": ("India", "ಭಾರತ", "भारत"),
}


def declarations(item: Item, lang: str = "en") -> list[dict]:
    """The Legal Metrology declarations an e-commerce entity must show (rule 6(10); month of packing excepted),
    in the buyer's language. Names a maker printed (brand, maker) stay as printed."""
    i = _L.get(lang, 0)

    def w(key: str, **kw) -> str:
        text = _DECL[key][i]
        for k, v in kw.items():
            text = text.replace("{" + k + "}", str(v))
        return text

    care = item.care or "—"
    if care == _DECL["printed"][0]:
        care = w("printed")
    origin = item.origin or "—"
    if origin in _DECL and origin == _DECL[origin][0]:
        origin = w(origin)
    return [
        {"label": w("name"), "value": type_name(item.type_id, lang)},
        {"label": w("brand"), "value": item.brand or "—"},
        {"label": w("qty"), "value": item.pack.get(lang) or item.pack.get("en", "")},
        {"label": w("mrp"), "value": f"₹{item.mrp_rs:,}" if item.mrp_rs else (w("loose") if item.fresh else "—")},
        {"label": w("unit"), "value": unit_price(item, item.mrp_rs, lang) or "—"},
        {"label": w("maker"), "value": item.maker or "—"},
        {"label": w("origin"), "value": origin},
        {"label": w("care"), "value": care},
        {"label": w("best"), "value": w("fresh" if item.fresh else "packed", n=item.shelf_days)},
        {"label": w("veg"), "value": w("isveg" if item.veg else "nonveg")},
        {"label": w("gst"), "value": f"{item.hsn or '—'}, {item.gst_pct:g}% ({w('sample')})"},
    ]


# ------------------------------------------------------------------------- gates
def gates(item: Item) -> dict:
    """All six gates. Returns pass/fail with a human reason for each."""
    ft = ob.first_tier(item)
    g = {
        "G1": {"ok": ft > 0, "why": (f"Ceiling is at least 1% below the local price from Tier {ft}" if ft
                                      else "Ceiling is above the local price at every tier")},
        "G2": {"ok": not item.small_pack_cheaper,
               "why": "Small pack is cheaper per unit than bulk: left to the shop" if item.small_pack_cheaper
               else "Bulk pack is cheaper per unit"},
        "G3": ({"ok": True, "why": "Fresh produce: bought from local growers the day before the truck leaves, "
                                   "never stocked at the hub"} if item.fresh else
               {"ok": item.shelf_days >= 90, "why": f"Shelf life {item.shelf_days} days (needs 90, no cold chain)"}),
        "G4": {"ok": item.b < 0.3, "why": (f"Quality spread b = {item.b:g}: " +
                                            ("one grade" if item.b < 0.1 else "certified grades only" if item.b < 0.3
                                             else "too much quality variation for v1"))},
        "G5": {"ok": not item.price_controlled,
               "why": "Retail price fixed by government: freight would make us dearer" if item.price_controlled
               else "Not price-controlled"},
        "G6": {"ok": True, "why": ("Licensed goods: sold by a licensed partner dealer, own sealed crate"
                                   if item.licensed else "No licence needed")},
    }
    return g


def sellable(item: Item) -> bool:
    return item.status == "live" and all(v["ok"] for v in gates(item).values())


def pool_worthiness(item: Item, expected_units: float) -> float:
    """PWS = expected fortnightly route volume x (local price - final price) x (1 - quality-spread penalty)."""
    if not sellable(item):
        return 0.0
    t = ob.first_tier(item)
    est = ob.estimate_unit_rs(item, t, R.TIER_KG[1] * 1.1, 0.019)
    return round(expected_units * max(0, item.local_rs - est) * (1 - min(item.b, 0.3)), 1)
