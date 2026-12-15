"""The free outside services, answered from recorded replies (no network in tests), and how GramPool uses them.

Each fake reply follows the provider's documented format: Open-Meteo /v1/forecast, OSRM /route/v1, India Post
/pincode/{pin}, Razorpay /{IFSC}, Open Food Facts /api/v2/product/{code}.json, MyMemory /get, Turnstile siteverify.
"""
import json

import httpx
import pytest

from app.config import settings
from app.db import SessionLocal
from app.integrations import core, digipin, lookups, registry, routing, translate, turnstile, upkeep, weather
from app.models import Run
from app.services import notify
from conftest import phone, sign_in

WEATHER = {
    "latitude": 13.28, "longitude": 77.26, "timezone": "Asia/Kolkata",
    "current": {"time": "2026-12-13T10:00", "interval": 900, "temperature_2m": 24.6, "weather_code": 61,
                "precipitation": 0.4, "wind_speed_10m": 9.1},
    "daily": {"time": ["2026-12-13", "2026-12-14", "2026-12-15"], "weather_code": [63, 2, 95],
              "temperature_2m_max": [27.1, 29.0, 39.2], "temperature_2m_min": [17.0, 16.4, 21.0],
              "precipitation_sum": [12.5, 0.0, 30.0], "precipitation_probability_max": [80, 5, 90],
              "wind_speed_10m_max": [14.0, 10.0, 48.0]},
}


def _osrm(request: httpx.Request) -> httpx.Response:
    coords = request.url.path.split("/route/v1/driving/")[1].split(";")
    legs = [{"distance": 1000.0 + i, "duration": 120.0, "steps": [], "summary": "", "weight": 120.0}
            for i in range(len(coords) - 1)]
    pts = [[float(c.split(",")[0]), float(c.split(",")[1])] for c in coords]
    return httpx.Response(200, json={"code": "Ok", "routes": [{"distance": sum(x["distance"] for x in legs),
                                                                 "duration": 120.0 * len(legs), "legs": legs,
                                                                 "geometry": {"type": "LineString", "coordinates": pts}}],
                                     "waypoints": []})


def handler(request: httpx.Request) -> httpx.Response:
    host, path = request.url.host, request.url.path
    if host == "api.open-meteo.com" and path == "/v1/forecast":
        return httpx.Response(200, json=WEATHER)
    if host == "router.project-osrm.org" and path.startswith("/route/v1/driving/"):
        return _osrm(request)
    if host == "api.postalpincode.in":
        pin = path.rsplit("/", 1)[1]
        if pin == "562123":                    # a branch office listed before the PIN's own sub post office
            office = lambda name, kind: {"Name": name, "Description": None, "BranchType": kind, "DeliveryStatus": "Delivery",
                                         "Circle": "Karnataka", "District": "Bangalore Rural", "Division": "Channapatna",
                                         "Region": "Bangalore HQ", "Block": "Nelamangala", "State": "Karnataka",
                                         "Country": "India", "Pincode": "562123"}
            return httpx.Response(200, json=[{"Message": "Number of pincode(s) found:3", "Status": "Success", "PostOffice": [
                office("Arasinakunte", "Branch Post Office"), office("Nelamangala", "Sub Post Office"),
                office("Budihal", "Branch Post Office")]}])
        return httpx.Response(200, json=[{"Message": "No records found", "Status": "Error", "PostOffice": None}])
    if host == "ifsc.razorpay.com":
        code = path.strip("/")
        if code == "SBIN0013284":
            return httpx.Response(200, json={"BANK": "State Bank of India", "IFSC": code, "BRANCH": "NELAMANGALA",
                                             "CENTRE": "NELAMANGALA", "DISTRICT": "NELAMANGALA", "STATE": "KARNATAKA",
                                             "ADDRESS": "CHENNAPPA LAYOUT,B H ROAD,NELAMANGALA,DISTBANGALORE RURAL562123",
                                             "CITY": "BANGALORE RURAL", "UPI": True, "NEFT": True, "IMPS": True, "RTGS": True,
                                             "MICR": "560002160"})
        return httpx.Response(404, text='"Not Found"')
    if host == "world.openfoodfacts.org":
        if "/8901725121129.json" in path:
            return httpx.Response(200, json={"code": "8901725121129", "status": 1, "product": {
                "product_name": "Shudh Chakki Atta", "brands": "Aashirvaad,ITC", "quantity": "5 kg",
                "image_front_small_url": "https://images.openfoodfacts.org/images/products/890/172/512/1129/front_en.3.200.jpg",
                "countries_tags": ["en:india"]}})
        return httpx.Response(404, json={"code": "", "status": 0, "status_verbose": "product not found"})
    if host == "api.mymemory.translated.net":
        return httpx.Response(200, json={"responseData": {"translatedText": "The packet is torn", "match": 0.9},
                                         "responseStatus": 200})
    if host == "challenges.cloudflare.com":
        body = dict(x.split("=", 1) for x in request.content.decode().split("&"))
        ok = body.get("response") == "good-token"
        return httpx.Response(200, json={"success": ok, "error-codes": [] if ok else ["invalid-input-response"]})
    return httpx.Response(503, text="unexpected host in test")


@pytest.fixture
def fake_net():
    core.set_transport(httpx.MockTransport(handler))
    routing._last["t"] = 0.0
    yield
    core.set_transport(None)


# ------------------------------------------------------------------------------------------------ DIGIPIN
def test_digipin_matches_india_posts_examples():
    assert digipin.encode(28.622788, 77.213033) == "39J49LL8T4"          # Dak Bhawan (India Post technical document)
    assert digipin.encode(13.11179621, 80.20264269) == "4T396F42L7"     # example in India Post's encoder
    lat, lng = digipin.decode("39j-49l-l8t4")                          # old grouped form and lower case accepted
    assert abs(lat - 28.622788) < 3e-5 and abs(lng - 77.213033) < 3e-5
    assert digipin.safe(51.5, -0.1) == ""                               # outside India: no code, no crash
    with pytest.raises(digipin.DigipinError):
        digipin.decode("39J49LL8T0")                                    # 0 is not a DIGIPIN character


# ------------------------------------------------------------------------------------------------ weather
def test_weather_alerts_and_cache(fake_net):
    f = weather.forecast(13.2779, 77.2585)
    assert f["source"] == "open-meteo" and f["current"]["kind"] == "rain" and len(f["days"]) == 3
    d0, d1, d2 = f["days"]
    assert {a["code"] for a in d0["alerts"]} == {"heavy_rain"}
    assert d1["alerts"] == [] and d1["kind"] == "partly"
    assert {a["code"] for a in d2["alerts"]} == {"storm", "heavy_rain", "heat", "wind"}
    assert weather.rain_likely(d0) and not weather.rain_likely(d1)
    calls = core.snapshot("open_meteo")["calls"]
    weather.forecast(13.2779, 77.2585)                                  # second time: from memory
    assert core.snapshot("open_meteo")["calls"] == calls


def test_weather_screens_never_wait_and_old_answers_are_marked(fake_net):
    assert weather.forecast(20.0, 80.0, network=False) is None           # nothing fetched yet: no call made
    assert core.snapshot("open_meteo")["calls"] == 0
    weather.forecast(20.0, 80.0)
    key = "wx:20.0,80.0"
    fresh_until, keep_until, value = core._memo[key]
    core._memo[key] = (0, keep_until, value)                            # expired, still kept
    core.set_transport(httpx.MockTransport(lambda r: httpx.Response(500)), clear=False)
    old = weather.forecast(20.0, 80.0)
    assert old and old["stale"] is True


def test_weather_one_copy_of_the_site_fetches_every_copy_shows(client, fake_net):
    f = weather.forecast(15.5, 75.5)                                    # the copy that runs the background work
    assert f and not f.get("stale")
    core._memo.pop("wx:15.5,75.5", None)                                # another copy: nothing in its memory
    weather._checked.pop("wx:15.5,75.5", None)
    calls = core.snapshot("open_meteo")["calls"]
    got = weather.forecast(15.5, 75.5, network=False)                  # a screen there never calls Open-Meteo
    assert got and got["fetched_at"] == f["fetched_at"] and core.snapshot("open_meteo")["calls"] == calls


# ------------------------------------------------------------------------------------------------ roads
def test_road_route_joins_chunks(fake_net, monkeypatch):
    monkeypatch.setattr(routing, "CHUNK", 4)
    monkeypatch.setattr(routing.time, "sleep", lambda s: None)
    pts = [[13.0 + i * 0.001, 77.6] for i in range(10)]
    r = routing.road_route(pts)
    assert r and len(r["legs"]) == 9 and r["source"] == "osrm"
    assert r["distance_km"] == round(sum(1000 + i for i in range(3)) * 3 / 1000, 1)   # three chunks of three legs
    assert r["geometry"][0] == [13.0, 77.6] and len(r["geometry"]) == 10            # joining points not doubled


def test_short_circuit_after_repeated_failures():
    core.set_transport(httpx.MockTransport(lambda r: httpx.Response(502)))
    try:
        for _ in range(3):
            assert routing._route_chunk([[13.0, 77.6], [13.1, 77.7]]) is None
        snap = core.snapshot("osrm")
        assert snap["failures"] == 3 and snap["skipping"]
        calls = snap["calls"]
        assert core.call("osrm", "GET", "https://router.project-osrm.org/x") is None   # skipped, not called
        assert core.snapshot("osrm")["calls"] == calls
    finally:
        core.set_transport(None)


# ------------------------------------------------------------------------------------------------ lookups
def test_pincode_ifsc_barcode(fake_net):
    p = lookups.pincode("562123")
    assert p["found"] and p["district"] == "Bangalore Rural" and p["offices"][0]["block"] == "Nelamangala"
    assert [o["name"] for o in p["offices"]] == ["Nelamangala", "Arasinakunte", "Budihal"]   # the PIN's own office first
    assert lookups.pincode("999999")["found"] is False
    assert lookups.pincode("12345")["reason"] == "format"                # never sent to India Post
    i = lookups.ifsc("sbin0013284")
    assert i["found"] and i["bank"] == "State Bank of India" and i["branch"] == "NELAMANGALA" and i["upi"]
    assert lookups.ifsc("ABCD0123456")["found"] is False                 # 404 = no such branch (a real answer)
    assert core.snapshot("razorpay_ifsc")["failures"] == 0
    assert lookups.gtin_ok("8901725121129") and not lookups.gtin_ok("8901725121128")
    b = lookups.barcode("8901725121129")
    assert b["found"] and b["brand"] == "Aashirvaad" and b["quantity"] == "5 kg" and b["india"]
    assert b["image"].startswith("https://images.openfoodfacts.org/")
    assert lookups.barcode("4006381333931")["found"] is False


def test_lookups_say_unavailable_when_offline():
    assert not core.enabled()                                           # tests run with GRAMPOOL_EXTERNAL_APIS=0
    assert lookups.pincode("562123") is None and lookups.ifsc("SBIN0013284") is None


# ------------------------------------------------------------------------------------------------ translation
def test_translation_of_kannada_reports(fake_net):
    assert translate.script_of("ಪ್ಯಾಕೆಟ್ ಹರಿದಿದೆ") == "kn" and translate.script_of("पैकेट फटा है") == "hi"
    assert translate.to_english("The packet is torn") is None            # already English: nothing to do
    out = translate.to_english("ಪ್ಯಾಕೆಟ್ ಹರಿದಿದೆ")
    assert out == {"text": "The packet is torn", "from": "kn", "by": "MyMemory"}


def test_mymemory_quota_warning_is_not_a_translation():
    core.set_transport(httpx.MockTransport(lambda r: httpx.Response(200, json={
        "responseData": {"translatedText": "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS FOR TODAY"},
        "responseStatus": 429})))
    try:
        assert translate.to_english("ಪ್ಯಾಕೆಟ್ ಹರಿದಿದೆ") is None
    finally:
        core.set_transport(None)


# ------------------------------------------------------------------------------------------------ Turnstile
def test_turnstile(fake_net, monkeypatch):
    assert turnstile.verify("") is True                                 # off: nothing to check
    monkeypatch.setattr(settings, "turnstile_site_key", "1x00000000000000000000AA")
    monkeypatch.setattr(settings, "turnstile_secret", "1x0000000000000000000000000000000AA")
    assert turnstile.verify("good-token", "1.2.3.4") is True
    assert turnstile.verify("bad-token") is False
    assert turnstile.verify("") is False


def test_sign_in_code_needs_turnstile_when_set_up(client, fake_net, monkeypatch):
    monkeypatch.setattr(settings, "turnstile_site_key", "1x00000000000000000000AA")
    monkeypatch.setattr(settings, "turnstile_secret", "1x0000000000000000000000000000000AA")
    n = phone()
    assert client.post("/api/auth/code", json={"phone": n, "role": "buyer"}).status_code == 400
    r = client.post("/api/auth/code", json={"phone": n, "role": "buyer", "turnstile": "good-token"})
    assert r.status_code == 200 and r.json()["sent"]
    assert client.get("/api/config").json()["turnstile_site_key"] == "1x00000000000000000000AA"


# ------------------------------------------------------------------------------------------------ calls
def test_spoken_call_in_kannada(monkeypatch):
    monkeypatch.setattr(settings, "twilio_call_mode", "say")
    with SessionLocal() as db:
        n = notify._call(db, "+919800000001", "call_out", "kn", {"eta": "10:40 AM", "code": "6890"})
        assert n.template == "say_out" and "6 8 9 0" in n.body and "ಗ್ರಾಮ್‌ಪೂಲ್" in n.body
        x = notify.twiml_for(n)
        assert x.count("<Say") == 2 and 'language="kn-IN"' in x and 'voice="Google.kn-IN-Standard-A"' in x
        n2 = notify.queue(db, "+919800000002", "say_out", "en", {"eta": "<b>&", "code_spoken": "1 2 3 4"},
                          channel="missed_call")
        assert "&lt;b&gt;&amp;" in notify.twiml_for(n2)                   # text is escaped inside the call markup
        monkeypatch.setattr(settings, "twilio_call_mode", "missed")
        n3 = notify._call(db, "+919800000003", "call_done", "hi", {"amount": "467"})
        assert notify.twiml_for(n3) == "<Response><Hangup/></Response>"
        db.rollback()


# ------------------------------------------------------------------------------------------------ admin page
def test_integrations_page_lists_every_service_and_tests_live(client, admin, fake_net):
    r = client.get("/api/admin/integrations", headers=admin)
    assert r.status_code == 200
    ids = {s["id"] for s in r.json()["services"]}
    assert {"open_meteo", "osrm", "nominatim", "india_post", "digipin", "razorpay_ifsc", "open_food_facts", "mymemory",
            "sarvam_speech", "twilio", "gemini", "turnstile", "google_maps", "osm_tiles"} <= ids
    t = client.post("/api/admin/integrations/digipin/test", headers=admin).json()
    assert t["ok"] and "39J49LL8T4" in t["detail"]
    t = client.post("/api/admin/integrations/open_meteo/test", headers=admin).json()
    assert t["ok"], t
    t = client.post("/api/admin/integrations/india_post/test", headers=admin).json()
    assert t["ok"] is False                                             # the fake only knows 562123
    assert client.post("/api/admin/integrations/nope/test", headers=admin).status_code == 404
    buyer = sign_in(client, phone(), "buyer", "B", {"lat": 13.004, "lng": 77.603})
    assert client.get("/api/admin/integrations", headers=buyer).status_code == 403


def test_lookup_endpoints(client, fake_net):
    seller = sign_in(client, phone(), "seller", "Manju", business="Manju Traders")
    buyer = sign_in(client, phone(), "buyer", "Asha", {"lat": 13.004, "lng": 77.603})
    assert client.get("/api/geo/pincode/562123", headers=buyer).json()["state"] == "Karnataka"
    assert client.get("/api/kyc/ifsc/SBIN0013284", headers=seller).json()["found"] is True
    assert client.get("/api/kyc/ifsc/SBIN0013284", headers=buyer).status_code == 403
    assert client.get("/api/seller/barcode/8901725121129", headers=seller).json()["brand"] == "Aashirvaad"
    d = client.get("/api/geo/digipin", params={"lat": 28.622788, "lng": 77.213033}, headers=buyer).json()
    assert d["digipin"] == "39J49LL8T4"
    back = client.get("/api/geo/digipin/39J49LL8T4", headers=buyer).json()
    assert abs(back["lat"] - 28.622788) < 1e-4
    s = client.get("/api/geo/search", params={"q": "39J49LL8T4"}, headers=buyer).json()["items"]
    assert s and s[0]["source"] == "digipin"
    assert client.get("/api/geo/pincode/562123").status_code == 401                 # signed-in accounts only


def test_seller_kyc_checks_gstin_and_ifsc(client, fake_net):
    seller = sign_in(client, phone(), "seller", "Ravi", business="Ravi Mills")
    bad = client.patch("/api/seller/me", json={"gstin": "29ABCDE1234F1Z5"}, headers=seller)
    assert bad.status_code == 400 and "typo" in bad.json()["detail"]
    assert client.patch("/api/seller/me", json={"gstin": "29ABCDE1234F1ZW"}, headers=seller).status_code == 200
    assert client.patch("/api/seller/me", json={"gstin": "45ABCDE1234F1Z3"}, headers=seller).status_code == 400
    r = client.patch("/api/seller/me", json={"ifsc": "ABCD0123456"}, headers=seller)
    assert r.status_code == 400 and "RBI" in r.json()["detail"]
    r = client.patch("/api/seller/me", json={"ifsc": "SBIN0013284", "bank_account": "123456789012"}, headers=seller)
    assert r.status_code == 200, r.text
    me = client.get("/api/seller/me", headers=seller).json()
    assert me["profile"]["ifsc_bank"]["bank"] == "State Bank of India" and me["profile"]["bank_last4"] == "9012"


def test_seller_ifsc_saved_unchecked_when_service_is_down(client):
    seller = sign_in(client, phone(), "seller", "Gowri", business="Gowri SHG")
    r = client.patch("/api/seller/me", json={"ifsc": "SBIN0013284"}, headers=seller)
    assert r.status_code == 200
    assert client.get("/api/seller/me", headers=seller).json()["profile"]["ifsc_bank"] == {"unchecked": True}


# ------------------------------------------------------------------------------------------------ trucks
def test_road_times_and_rain_allowance_at_departure(client, admin, hub, hub_staff, fake_net, monkeypatch):
    """A confirmed truck load gets road legs from the worker; at departure, arrival times use them plus the rain
    allowance (the fake forecast says heavy rain today)."""
    monkeypatch.setattr(routing.time, "sleep", lambda s: None)
    monkeypatch.setattr(weather, "_india_today", lambda: __import__("datetime").date(2026, 12, 13))
    with SessionLocal() as db:
        from app.db import new_id
        rid = new_id("run")
        run = Run(id=rid, number=999, hub_id=hub, state="loaded", stops=[
            {"index": 0, "group_id": "g", "lat": 13.0, "lng": 77.6, "households": ["hh_A", "hh_B"], "arrive_min": 5,
             "offsets": {"hh_A": 5, "hh_B": 9}}],
            path=[[13.0, 77.6], [13.004, 77.603], [13.006, 77.604], [13.0, 77.6]], distance_km=2.0)
        db.add(run)
        db.commit()
        assert upkeep.road_of(db, run) is None
        out = upkeep.tick(db)
        db.commit()
        assert out.get("road") == rid and out.get("weather_hubs", 0) >= 1
        road = upkeep.road_of(db, run)
        assert road and len(road["legs"]) == 3
        from app.models import Hub
        from app.services import runs
        timing = runs.dispatch_timing(db, run, db.get(Hub, hub))
        assert timing["facts"]["road"] and timing["facts"]["allowance_pct"] == settings.rain_allowance_pct
        dwell = float(__import__("app.services.settings", fromlist=["get"]).get(db)["minutes_per_house"])
        k = 1 + settings.rain_allowance_pct / 100
        assert timing["offsets"]["hh_A"] == round(2 * k, 1)                       # 120 s by road, plus rain
        assert timing["offsets"]["hh_B"] == round(2 * k + dwell + 2 * k, 1)
        view = runs.run_view(db, run, detail=True)
        assert view["road"]["distance_km"] == 3.0 and len(view["road"]["geometry"]) == 4
        db.delete(run)
        db.commit()


def test_hub_today_and_admin_overview_carry_weather(client, admin, hub, hub_staff, fake_net):
    with SessionLocal() as db:
        upkeep._last["weather"] = 0
        upkeep.tick(db)
        db.commit()
    today = client.get("/api/hub/today", headers=hub_staff).json()
    assert today["weather"] and today["weather"]["days"][0]["alerts"]
    ov = client.get("/api/admin/overview", headers=admin).json()
    row = next(h for h in ov["hubs"] if h["id"] == hub)
    assert row["digipin"] and len(row["digipin"]) == 10
    assert row["weather"] and "alerts" in row["weather"]


def test_kannada_problem_report_gets_english_for_the_admin(client, admin, hub, fake_net):
    from app.db import new_id, now
    from app.models import Case
    buyer = sign_in(client, phone(), "buyer", "Kamala", {"lat": 13.004, "lng": 77.603})
    hid = client.get("/api/households", headers=buyer).json()["households"][0]["id"]
    client.put(f"/api/households/{hid}/cart", json={"sku_id": "oil", "qty": 1}, headers=buyer)
    oid = client.post(f"/api/households/{hid}/pay", json={"method": "upi_test"}, headers=buyer).json()["id"]
    with SessionLocal() as db:
        c = Case(id=new_id("case"), kind="damaged", order_id=oid, text="ಪ್ಯಾಕೆಟ್ ಹರಿದಿದೆ", state="closed",
                 created_at=now())
        db.add(c)
        db.commit()
        upkeep.tick(db)
        db.commit()
    cases = client.get("/api/admin/cases", headers=admin).json()["cases"]
    mine = next(x for x in cases if x["id"] == c.id)
    assert mine["text"] == "ಪ್ಯಾಕೆಟ್ ಹರಿದಿದೆ" and mine["text_en"]["text"] == "The packet is torn"


def test_registry_listing_states(fake_net):
    rows = {r["id"]: r for r in registry.listing()}
    assert rows["digipin"]["state"] == "ok"
    assert rows["sarvam_speech"]["state"] == "off" and not rows["sarvam_speech"]["ready"]   # no key in tests
    json.dumps(rows)                                                     # the page gets plain JSON
