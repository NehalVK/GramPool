"""Catalogue rules, Never-Worse on every pack, seller price checks, and refusals that are never server errors."""
import re

from app.catalog import data as D
from app.catalog import service as cat
from app.core.money import d
from app.db import SessionLocal
from conftest import phone, sign_in


def test_fruits_and_vegetables_are_in_the_shop(client):
    b = sign_in(client, phone(), "buyer", "Geetha", {"lat": 13.002, "lng": 77.601})
    aisles = [a["id"] for a in client.get("/api/shop/aisles", headers=b).json()["aisles"]]
    assert aisles[0] == "fresh"
    fresh = client.get("/api/shop/items?aisle=fresh", headers=b).json()["items"]
    assert len(fresh) >= 20 and all(i["fresh"] for i in fresh)
    kn = client.get("/api/shop/items?aisle=fresh&lang=kn", headers=b).json()["items"]
    assert any(i["name"] == "ಟೊಮ್ಯಾಟೊ" for i in kn)


def test_no_static_place_names_in_the_catalogue():
    text = repr(D.TYPES) + repr(D.SKUS) + repr(D.BRAND_SCRIPT)
    for place in ("Tiptur", "Chitradurga", "Tumkur", "Tumakuru", "Hosahalli", "Mandya", "Chamarajanagar", "Malnad",
                  "Sakleshpur", "Kalaburagi", "Twin"):
        assert place not in text, place


def test_never_worse_on_every_orderable_pack(client):
    with SessionLocal() as db:
        st = cat.state(db)
        for sid, it in st.items.items():
            if st.first_tier.get(sid):
                assert d(st.ceiling[sid]) <= d(it.local_rs) * d("0.99"), sid


def test_search_never_swaps_products(client):
    b = sign_in(client, phone(), "buyer", "Rekha", {"lat": 13.003, "lng": 77.602})
    r = client.get("/api/shop/items?q=turmeric powder", headers=b).json()
    assert r["found"]["status"] in ("choose", "found")
    assert all(i["type_id"] == "turmeric" for i in r["items"])
    r = client.get("/api/shop/items?q=powder", headers=b).json()
    assert r["found"]["status"] != "found"


def test_seller_listing_check(client, admin):
    s = sign_in(client, phone(), "seller", "Naveen", business="Naveen Traders")
    r = client.post("/api/seller/listings/check", json={"sku_id": "oil", "price_rs": 2000}, headers=s).json()
    assert not r["passes"] and r["max_tier1_rs"] > 0
    r = client.post("/api/seller/listings", json={"sku_id": "oil", "price_rs": 2000}, headers=s)
    assert r.status_code == 422 and "at most" in r.json()["detail"]
    r = client.post("/api/seller/listings", json={"sku_id": "oil", "price_rs": 700, "price2_rs": 800}, headers=s)
    assert r.status_code == 400                                      # bigger trucks cannot cost more
    r = client.post("/api/seller/listings", json={"sku_id": "oil", "price_rs": 700, "cap_units": 50}, headers=s)
    assert r.status_code == 200 and r.json()["listings"][0]["status"] == "review"
    r = client.post("/api/seller/listings", json={"sku_id": "tomato-1", "price_rs": 20, "delivery": "hub_stock"},
                    headers=s)
    assert r.status_code == 400                                      # fresh produce is never stocked at the hub


def test_impossible_numbers_get_a_plain_refusal(client):
    s = sign_in(client, phone(), "seller", "Prakash", business="Prakash Foods")
    for body in ('{"sku_id": "oil", "price_rs": Infinity}', '{"sku_id": "oil", "price_rs": NaN}'):
        r = client.post("/api/seller/listings/check", content=body, headers={**s, "content-type": "application/json"})
        assert r.status_code == 400
    for v in (-5, 0, 1e308):
        r = client.post("/api/seller/listings/check", json={"sku_id": "oil", "price_rs": v}, headers=s)
        assert r.status_code in (400, 422)
    b = sign_in(client, phone(), "buyer", "Sunita", {"lat": 13.0, "lng": 77.6})
    hid = client.get("/api/households", headers=b).json()["households"][0]["id"]
    assert client.put(f"/api/households/{hid}/cart", json={"sku_id": "oil", "qty": 1000}, headers=b).status_code == 422
    r = client.post("/api/me/profile", json={"name": "X", "place": {"lat": 51.5, "lng": -0.12}}, headers=b)
    assert r.status_code == 400 and "India" in r.json()["detail"]


def test_sms_templates_exist_in_three_languages():
    from app.services.notify import T
    for key, t in T.items():
        assert set(t) == {"en", "kn", "hi"}, key
        assert all(v.strip() for v in t.values())
        assert not re.search(r"Tiptur|Hosahalli", repr(t))


def test_pack_facts_are_in_the_buyers_language(client):
    """The Legal Metrology facts on a product page: labels and the site's own words follow the language."""
    b = sign_in(client, phone(), "buyer", "Geetha", {"lat": 13.002, "lng": 77.601})
    packed = next(i for i in client.get("/api/shop/items", headers=b).json()["items"] if not i["fresh"])
    fresh = client.get("/api/shop/items?aisle=fresh", headers=b).json()["items"][0]
    for it in (packed, fresh):
        en = client.get(f"/api/shop/items/{it['id']}?lang=en", headers=b).json()["declarations"]
        assert en[0]["label"] == "Common name"
        for lang, script in (("kn", r"[ಀ-೿]"), ("hi", r"[ऀ-ॿ]")):
            ds = client.get(f"/api/shop/items/{it['id']}?lang={lang}", headers=b).json()["declarations"]
            assert len(ds) == len(en)
            assert all(re.search(script, x["label"]) for x in ds), ds          # every label in that language
            words = " ".join(x["value"] for x in ds)
            for english in ("Vegetarian", "Fresh: eat within", "days from packing", "sample rate", "As printed on the pack",
                            "per kg", "per litre", "per piece", "Not applicable"):
                assert english not in words, (lang, english, ds)
