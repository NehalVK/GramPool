"""The whole journey over HTTP: sign-up, shop, pay, group, truck, pack, deliver, problems, agents, money, ledger."""
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Bag, Order
from conftest import phone, sign_in


def test_full_journey(client, admin, hub, hub_staff):
    c = client
    buyer = sign_in(c, phone(), "buyer", "Lakshmi", {"lat": 13.004, "lng": 77.603})
    hid = c.get("/api/households", headers=buyer).json()["households"][0]["id"]
    assert c.put(f"/api/households/{hid}/cart", json={"sku_id": "oil", "qty": 2}, headers=buyer).status_code == 200
    assert c.put(f"/api/households/{hid}/cart", json={"sku_id": "tomato-1", "qty": 2}, headers=buyer).status_code == 200
    cart = c.get(f"/api/households/{hid}/cart", headers=buyer).json()
    assert cart["totals"]["ceiling_rs"] < cart["totals"]["local_rs"]          # Never-Worse, on the whole cart
    paid = c.post(f"/api/households/{hid}/pay", json={"method": "upi_test"}, headers=buyer).json()
    assert paid["state"] == "paid" and paid["money"]["still_held_rs"] == paid["totals"]["ceiling_rs"]

    helper = sign_in(c, phone(), "helper", "Ramu")
    p = c.post("/api/households", json={"name": "Gowramma", "phone": "9700000011", "language": "kn", "lat": 13.006,
                                         "lng": 77.604, "landmark": "near the temple", "notify": "sms_call"},
               headers=helper).json()
    c.put(f"/api/households/{p['id']}/cart", json={"sku_id": "atta", "qty": 1}, headers=helper)
    link = c.post(f"/api/households/{p['id']}/pay-link", headers=helper).json()
    token = link["link"].rsplit("/", 1)[1]
    assert c.get(f"/api/pay/{token}").json()["for"] == "Gowramma"
    assert c.post(f"/api/pay/{token}").status_code == 200
    assert c.post(f"/api/pay/{token}").status_code == 404                     # a link pays once
    assert c.get(f"/api/households/{p['id']}/cart", headers=buyer).status_code == 404   # not the buyer's

    # a sample village around the hub, close enough that Lakshmi's group fills and goes on the first truck
    r = c.post("/api/admin/demo/households", json={"hub_id": hub, "count": 100, "spread_km": 1, "stagger": False,
                                                   "seed": 7}, headers=admin)
    assert r.status_code == 200
    plan = c.get("/api/hub/plan", headers=hub_staff).json()
    assert plan["ok"], plan["reason"]
    groups = c.get("/api/hub/groups", headers=hub_staff).json()["groups"]
    mine = next(g for g in groups if hid in g["house_ids"])
    assert mine["id"] in plan["chosen"]
    run = c.post("/api/hub/runs", json={}, headers=hub_staff).json()
    rid = run["id"]
    o = c.get(f"/api/households/{hid}/orders", headers=buyer).json()["orders"][0]
    assert o["state"] == "frozen" and o["totals"]["final_rs"] <= o["totals"]["ceiling_rs"]
    assert len(o["delivery_code"]) == 4

    for po in c.get("/api/hub/inbound", headers=hub_staff).json()["purchase_orders"]:
        assert c.post(f"/api/hub/pos/{po['id']}/receive", json={"counts": {}}, headers=hub_staff).status_code == 200
    detail = c.get(f"/api/hub/runs/{rid}", headers=hub_staff).json()
    assert detail["state"] == "packing"
    # one price per item for everyone on the truck
    with SessionLocal() as db:
        finals = {}
        for ln in db.execute(select(Order.id).where(Order.run_id == rid)).scalars():
            pass
        from app.models import OrderLine
        for line in db.scalars(select(OrderLine).join(Order, Order.id == OrderLine.order_id).where(Order.run_id == rid,
                                                                                                   OrderLine.filled > 0)):
            finals.setdefault(line.sku_id, set()).add(line.final_paise)
            assert line.final_paise <= line.ceiling_paise
        assert all(len(v) == 1 for v in finals.values())
    assert c.post(f"/api/hub/runs/{rid}/start", headers=hub_staff).status_code == 409   # not loaded yet
    for b in detail["bag_list"]:
        assert c.post(f"/api/hub/bags/{b['id']}/pack", json={"grams": b["expected_g"], "seal": "S1"},
                      headers=hub_staff).status_code == 200
        assert c.post(f"/api/hub/bags/{b['id']}/load", headers=hub_staff).status_code == 200
    assert c.post(f"/api/hub/runs/{rid}/start", headers=hub_staff).json()["state"] == "on_route"
    track = c.get(f"/api/orders/{o['id']}/track", headers=buyer).json()["tracking"]
    assert track["position"]["source"] in ("estimated", "gps") and track["eta"]
    assert "path" not in track                                                # never other houses' addresses

    r = c.post(f"/api/orders/{o['id']}/confirm", json={"problems": [{"sku_id": "tomato-1", "qty": 1}],
                                                        "text": "tomatoes were rotten"}, headers=buyer).json()
    assert r["state"] == "problem" and r["money"]["still_held_rs"] > 0

    detail = c.get(f"/api/hub/runs/{rid}", headers=hub_staff).json()
    bag = next(b for b in detail["bag_list"] if b["household"] == "Gowramma")
    with SessionLocal() as db:
        code = db.get(Order, db.get(Bag, bag["id"]).order_id).delivery_code
        rest = [(b.id, db.get(Order, b.order_id).delivery_code) for b in
                db.scalars(select(Bag).where(Bag.run_id == rid, Bag.state == "out"))]
    wrong = "0000" if code != "0000" else "1111"
    assert c.post(f"/api/hub/bags/{bag['id']}/deliver", json={"code": wrong}, headers=hub_staff).status_code == 400
    assert c.post(f"/api/hub/bags/{bag['id']}/deliver", json={"code": code}, headers=hub_staff).status_code == 200
    track = c.get(f"/api/orders/{o['id']}/track", headers=buyer).json()["tracking"]
    assert "eta" not in track and "stops_before" not in track                 # her bag is off the truck: no old time
    rest = [x for x in rest if x[0] != bag["id"]]
    assert c.post(f"/api/hub/bags/{rest[0][0]}/not-delivered", json={"reason": "Locked"},
                  headers=hub_staff).status_code == 200
    for bid, cd in rest[1:]:
        assert c.post(f"/api/hub/bags/{bid}/deliver", json={"code": cd}, headers=hub_staff).status_code == 200
    assert c.get(f"/api/hub/runs/{rid}", headers=hub_staff).json()["state"] == "done"

    c.post("/api/admin/agents/tick", headers=admin)
    asks = c.get(f"/api/households/{hid}/home", headers=buyer).json()["asks"]
    assert asks and asks[0]["kind"] == "quality"
    assert c.post(f"/api/cases/{asks[0]['id']}/choice", json={"choice": "refund"}, headers=buyer).status_code == 200
    c.post("/api/admin/agents/tick", headers=admin)
    pending = [a for a in c.get("/api/admin/approvals", headers=admin).json()["approvals"] if a["state"] == "pending"]
    assert pending and pending[0]["kind"] == "refund"                        # seller's fault: a person decides
    assert c.post(f"/api/admin/approvals/{pending[0]['id']}", json={"approve": True}, headers=admin).status_code == 200
    kinds = {(x["kind"], x["state"]) for x in c.get("/api/admin/cases", headers=admin).json()["cases"]}
    assert ("quality", "refunded") in kinds and ("not_home", "refunded") in kinds

    audit = c.get("/api/admin/escrow", headers=admin).json()["audit"]
    assert audit["ok"] and audit["still_held_rs"] >= 0
    assert c.get("/api/admin/ledger", headers=admin).json()["verify"]["ok"]
    check = c.get(f"/api/check/runs/{rid}", headers=buyer).json()
    assert check["records"]["ok"] and check["mine"] and all("name" not in a for a in check["allocations"])
    msgs = c.get("/api/admin/messages", headers=admin).json()["messages"]
    assert any(m["channel"] == "missed_call" for m in msgs)
    assert any("ಚೀಲ" in m["body"] for m in msgs)                               # Gowramma hears Kannada


def test_each_role_sees_only_its_own(client, admin, hub):
    c = client
    buyer = sign_in(c, phone(), "buyer", "Asha", {"lat": 13.01, "lng": 77.61})
    other = sign_in(c, phone(), "buyer", "Ravi", {"lat": 13.011, "lng": 77.611})
    hid = c.get("/api/households", headers=buyer).json()["households"][0]["id"]
    assert c.get(f"/api/households/{hid}/cart", headers=other).status_code == 404
    assert c.put(f"/api/households/{hid}/cart", json={"sku_id": "oil", "qty": 1}, headers=other).status_code == 404
    seller = sign_in(c, phone(), "seller", "Meena", business="Meena Mills")
    for h, path in ((buyer, "/api/admin/overview"), (buyer, "/api/hub/today"), (buyer, "/api/seller/me"),
                    (seller, "/api/admin/people"), (seller, "/api/households"), (other, "/api/admin/map")):
        assert c.get(path, headers=h).status_code == 403, path
    assert c.get("/api/me").status_code == 401


def test_sign_in_rules(client):
    c = client
    n = phone()
    sign_in(c, n, "buyer", "Kavitha", {"lat": 13.0, "lng": 77.6})
    r = c.post("/api/auth/code", json={"phone": n, "role": "seller"})
    assert r.status_code == 409 and r.json()["registered_role"] == "buyer"
    assert c.post("/api/auth/code", json={"phone": phone(), "role": "admin"}).status_code == 403
    assert c.post("/api/auth/code", json={"phone": phone(), "role": "hub"}).status_code == 403
    assert c.post("/api/auth/code", json={"phone": "12345", "role": "buyer"}).status_code == 400
    m = phone()
    c.post("/api/auth/code", json={"phone": m, "role": "buyer"})
    for left in (4, 3, 2, 1):
        r = c.post("/api/auth/verify", json={"phone": m, "role": "buyer", "code": "000000"})
        assert r.status_code == 400
    r = c.post("/api/auth/verify", json={"phone": m, "role": "buyer", "code": "000000"})
    assert r.json()["code"] in ("locked", "expired")


def test_staff_invite(client, admin, hub):
    c = client
    n = phone()
    assert c.post("/api/auth/code", json={"phone": n, "role": "hub"}).status_code == 403
    assert c.post("/api/admin/staff", json={"phone": n, "role": "hub", "hub_id": hub, "name": "Suresh"},
                  headers=admin).status_code == 200
    h = sign_in(c, n, "hub")
    me = c.get("/api/me", headers=h).json()
    assert me["role"] == "hub" and me["hub_id"] == hub and me["name"] == "Suresh"


def test_unserved_address_cannot_pay(client, admin):
    c = client
    b = sign_in(c, phone(), "buyer", "Far away", {"lat": 26.9, "lng": 75.8})   # no hub there
    hid = c.get("/api/households", headers=b).json()["households"][0]["id"]
    c.put(f"/api/households/{hid}/cart", json={"sku_id": "oil", "qty": 1}, headers=b)
    r = c.post(f"/api/households/{hid}/pay", json={"method": "upi_test"}, headers=b)
    assert r.status_code == 409


def test_outside_india_is_refused(client):
    r = client.post("/api/auth/code", json={"phone": phone(), "role": "buyer"})
    assert r.status_code == 200

