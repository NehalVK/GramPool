"""Browser walkthrough of the GramPool website: every interface, the three languages, the live map, and one truck
from confirm to delivery, in a real browser.

Start a fresh site in development mode (codes on screen, demo tools on, admin 9000000001, hub 9000000002), e.g.
    cd backend && DATABASE_URL=sqlite:////tmp/e2e.db GRAMPOOL_WORKER_SECONDS=2 python -m uvicorn app.main:app --port 8780
(after `npm run build` in frontend/), then:
    pip install playwright && python -m playwright install chromium
    E2E_BASE_URL=http://127.0.0.1:8780 E2E_DB_URL=sqlite:////tmp/e2e.db python tools/e2e_walkthrough.py

E2E_DB_URL may also be a postgresql:// URL (needs psycopg). Screenshots go to E2E_SHOTS (default ./e2e-shots).
E2E_CHROME may point at an installed Chrome instead of Playwright's Chromium.
E2E_FAKE_SERVICES=1 when the API's outside services point at tools/fake_outside_services.py (offline machines):
the walkthrough then also checks weather, road routes, PIN codes, DIGIPIN, IFSC, barcodes and translations.
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

BASE = os.environ.get("E2E_BASE_URL", "http://127.0.0.1:8780").rstrip("/")
SHOTS = Path(os.environ.get("E2E_SHOTS", "e2e-shots"))
SHOTS.mkdir(parents=True, exist_ok=True)
DB_URL = os.environ.get("E2E_DB_URL", "sqlite:////tmp/e2e.db")
FAKE = os.environ.get("E2E_FAKE_SERVICES") == "1"
HUB = (13.3409, 77.1010)
HOME = (13.3431, 77.1042)
errors: list[str] = []
notes: list[str] = []
expect.set_options(timeout=15000)


def log(msg: str) -> None:
    print(f"[e2e] {msg}", flush=True)
    notes.append(msg)


def shot(page: Page, name: str, full: bool = False) -> None:
    page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=full)


def watch(page: Page, name: str) -> None:
    def on_console(m):
        if m.type == "error" and "favicon" not in m.text and "ERR_TUNNEL_CONNECTION_FAILED" not in m.text:
            errors.append(f"{name} console: {m.text[:300]}")
    page.on("console", on_console)
    page.on("pageerror", lambda e: errors.append(f"{name} PAGEERROR: {str(e)[:300]}"))


def new_page(browser, name: str, *, geo=None, mobile=False) -> Page:
    c = browser.new_context(
        viewport={"width": 390, "height": 844} if mobile else {"width": 1366, "height": 900},
        device_scale_factor=1, locale="en-IN", service_workers="block",
        geolocation={"latitude": geo[0], "longitude": geo[1], "accuracy": 25} if geo else None,
        permissions=["geolocation"] if geo else [])
    p = c.new_page()
    watch(p, name)
    return p


def sign_in(page: Page, role: str, phone: str, lang_button: str = "English") -> None:
    page.goto(BASE + "/")
    ask = page.get_by_role("heading", name=re.compile("Choose your language"))
    who = page.get_by_role("heading", name=re.compile("Who are you|ನೀವು ಯಾರು|आप कौन"))
    expect(ask.or_(who)).to_be_visible()
    if ask.is_visible():
        page.get_by_role("button", name=lang_button, exact=True).click()
    page.get_by_role("button", name=re.compile(rf"^{role}")).click()
    page.fill("#phone", phone)
    page.locator("form button[type=submit]").click()
    note = page.get_by_text(re.compile(r"(code is|ಕೋಡ್|कोड) \d{6}"))
    expect(note.first).to_be_visible()
    code = re.search(r"(\d{6})\D*$", note.first.inner_text()).group(1)
    page.fill("#code", code)
    page.locator("form button[type=submit]").click()
    page.wait_for_url(re.compile(r"/(setup|buyer|helper|seller|hub|admin)"))


def api(page: Page, method: str, path: str, body=None):
    return page.evaluate("""async ([m, p, b]) => {
        const r = await fetch(p, {method: m, credentials: 'same-origin',
                                  headers: {'Content-Type': 'application/json', 'X-GramPool-Client': 'web'},
                                  body: b === null ? undefined : JSON.stringify(b)});
        const t = await r.text(); let d = null; try { d = JSON.parse(t) } catch { d = t }
        return {status: r.status, data: d};
    }""", [method, path, body])


def db(sql: str, *args):
    """Read the site's database directly (only to look up the delivery codes a driver would be told at the door)."""
    if DB_URL.startswith("postgresql"):
        import psycopg
        with psycopg.connect(DB_URL) as con:
            return con.execute(sql.replace("?", "%s"), args).fetchall()
    con = sqlite3.connect(DB_URL.removeprefix("sqlite:///"))
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


def main() -> int:
    with sync_playwright() as pw:
        chrome = os.environ.get("E2E_CHROME")
        browser = pw.chromium.launch(executable_path=chrome or None, headless=True,
                                     args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])

        # ---------------------------------------------------------------- front page and languages
        p = new_page(browser, "front", mobile=True)
        p.goto(BASE + "/")
        shot(p, "01-loader")
        expect(p.get_by_role("heading", name=re.compile("Choose your language"))).to_be_visible()
        expect(p.get_by_role("button", name="ಕನ್ನಡ", exact=True)).to_be_visible()
        shot(p, "02-language")
        p.get_by_role("button", name="ಕನ್ನಡ", exact=True).click()
        expect(p.get_by_role("heading", name="ನೀವು ಯಾರು?")).to_be_visible()
        body = p.locator("body").inner_text()
        assert "Twin" not in body and "Tiptur" not in body, "old demo text on the front page"
        shot(p, "03-roles-kn")
        p.get_by_role("button", name=re.compile("^ಖರೀದಿದಾರ")).click()
        expect(p.locator("#phone")).to_be_visible()
        p.fill("#phone", "98450 12345")
        assert p.input_value("#phone") == "98450 12345", "typing the phone number by hand did not work"
        shot(p, "04-phone-kn")
        # switch to Hindi on the phone step: every word changes
        p.get_by_role("button", name="हिंदी", exact=True).click()
        expect(p.get_by_text("आपका मोबाइल नंबर")).to_be_visible()
        assert p.input_value("#phone") == "98450 12345", "the number typed was lost when the language changed"
        shot(p, "05-phone-hi")
        log("front page: language first, five roles, phone typed by hand")
        p.context.close()

        # ---------------------------------------------------------------- admin: first run, create a hub
        a = new_page(browser, "admin", geo=HUB)
        sign_in(a, "Admin", "9000000001")
        expect(a).to_have_url(re.compile("/setup"))
        a.fill("#name", "Asha (admin)")
        a.locator("form button[type=submit]").click()
        a.wait_for_url(re.compile("/admin$"))
        expect(a.get_by_text("Start here")).to_be_visible()
        shot(a, "10-admin-first-run")
        a.goto(BASE + "/admin/hubs?new=1")
        dlg = a.get_by_role("dialog")
        dlg.get_by_label("Hub name").fill("Hosahalli hub")
        dlg.get_by_role("button", name=re.compile("Use this device|Use my current")).click()
        expect(dlg.get_by_text("Hub location")).to_be_visible()
        shot(a, "11-admin-new-hub")
        dlg.get_by_role("button", name="Create a hub").click()
        expect(a.locator("text=Hosahalli hub >> visible=true").first).to_be_visible()
        assert a.evaluate("() => document.cookie.includes('gp_session')") is False, "session cookie readable by JavaScript"
        assert a.evaluate("() => localStorage.getItem('gp.token')") is None, "a session token is stored in localStorage"
        hubs = api(a, "GET", "/api/admin/hubs")["data"]["hubs"]
        hub_id = hubs[0]["id"]
        log(f"hub created at {hubs[0]['place_name']} with {len(hubs[0]['trucks'])} truck")
        shot(a, "12-admin-hubs")

        # ---------------------------------------------------------------- buyer: own home by live location, shop fresh produce, pay
        b = new_page(browser, "buyer", geo=HOME, mobile=True)
        sign_in(b, "Buyer", "9811111111")
        b.fill("#name", "Lakshmi")
        b.get_by_role("button", name=re.compile("Use my current location")).click()
        expect(b.get_by_text("GramPool delivers here")).to_be_visible()
        expect(b.get_by_text(re.compile("DIGIPIN")).first).to_be_visible()
        if FAKE:
            b.get_by_label("PIN code").fill("562123")
            expect(b.get_by_text(re.compile("Nelamangala post office"))).to_be_visible()
            log("buyer setup: DIGIPIN shown, PIN code checked with India Post")
        shot(b, "20-buyer-setup", full=True)
        b.locator("form button[type=submit]").click()
        b.wait_for_url(re.compile("/buyer"))
        shot(b, "21-buyer-home")
        assert b.url.endswith("/buyer") or b.url.endswith("/buyer/"), f"buyer did not land on Home: {b.url}"
        log("buyer lands on Home (not the shop)")
        b.get_by_role("link", name=re.compile("^Shop")).first.click()
        expect(b.get_by_text(re.compile("Fruits and vegetables", re.I)).first).to_be_visible()
        shot(b, "22-buyer-shop")
        b.get_by_text(re.compile("Fruits and vegetables", re.I)).first.click()
        time.sleep(0.8)
        shot(b, "23-buyer-fresh")
        adds = b.get_by_role("button", name=re.compile("^Add"))
        expect(adds.first).to_be_visible()
        n_add = min(3, adds.count())
        for i in range(n_add):
            adds.nth(i).click()
            time.sleep(0.3)
        # a heavy staple too
        b.goto(BASE + "/buyer/shop")
        b.get_by_placeholder(re.compile("Search|search")).first.fill("rice")
        expect(b.get_by_text(re.compile("Which one do you mean"))).to_be_visible()     # searched as she typed
        b.get_by_role("button", name=re.compile("^Add")).first.click()
        time.sleep(0.4)
        b.goto(BASE + "/buyer/cart")
        expect(b.get_by_role("button", name=re.compile("Pay"))).to_be_visible()
        shot(b, "24-buyer-cart")
        b.get_by_role("button", name=re.compile("Pay")).first.click()
        dlg = b.get_by_role("dialog")
        expect(dlg).to_be_visible()
        shot(b, "25-buyer-pay")
        dlg.get_by_role("button", name=re.compile("Pay now")).click()
        b.wait_for_url(re.compile("/buyer/orders"))
        shot(b, "26-buyer-orders")
        log("buyer paid (test mode)")
        # Kannada everywhere, read aloud in Kannada, microphone message
        b.goto(BASE + "/buyer/shop")
        b.get_by_role("combobox", name="Language / ಭಾಷೆ / भाषा").select_option("kn")      # on a phone the header has one language menu
        expect(b.get_by_text("ಹಣ್ಣು ಮತ್ತು ತರಕಾರಿ").first).to_be_visible()
        shot(b, "27-buyer-shop-kn")
        b.get_by_role("combobox", name="Language / ಭಾಷೆ / भाषा").select_option("en")
        log("buyer shop switches to Kannada, aisle names included")

        # ---------------------------------------------------------------- helper: a person they help, with their own address
        h = new_page(browser, "helper", geo=(13.3398, 77.0991), mobile=True)
        sign_in(h, "Helper", "9822222222")
        h.fill("#name", "Ravi")
        h.locator("form button[type=submit]").click()
        h.wait_for_url(re.compile("/helper"))
        expect(h.get_by_role("heading", name="People I help")).to_be_visible()
        shot(h, "30-helper-home")
        h.get_by_role("link", name="Add a person").first.click()
        h.get_by_label("Their name").fill("Kamalamma")
        h.get_by_label(re.compile("Their mobile number")).fill("9845098450")
        h.get_by_role("button", name="ಕನ್ನಡ", exact=True).last.click()
        h.get_by_role("button", name="SMS and a phone call").click()
        h.get_by_role("button", name=re.compile("Use this phone's location")).click()
        expect(h.get_by_text("GramPool delivers here")).to_be_visible()
        h.get_by_label(re.compile("^Landmark")).fill("Behind the temple")
        shot(h, "31-helper-add-person", full=True)
        h.get_by_role("button", name="Save this person").click()
        h.wait_for_url(re.compile(r"/helper/p/"))
        shot(h, "32-helper-person")
        h.get_by_role("link", name=re.compile("^Shop")).first.click()
        with h.expect_response(lambda r: "/api/shop/items" in r.url and "q=toor" in r.url):
            h.get_by_placeholder(re.compile("Search|search")).first.fill("toor dal")     # sugar opens on bigger trucks
        time.sleep(0.4)
        h.get_by_role("button", name=re.compile("^Add")).first.click()
        time.sleep(0.4)
        h.get_by_role("link", name=re.compile("^Cart")).first.click()
        h.get_by_role("button", name=re.compile("Pay")).first.click()
        h.get_by_role("dialog").get_by_role("button", name=re.compile("Pay now")).click()
        h.wait_for_url(re.compile("/orders"))
        shot(h, "33-helper-person-orders")
        hh = db("select name, kind, place_name, landmark, notify, language from households where name = 'Kamalamma'")
        assert hh and hh[0][1] == "helped" and hh[0][3] == "Behind the temple" and hh[0][4] == "sms_call" and hh[0][5] == "kn", hh
        log(f"helper added a person with her own address and paid for her: {hh[0]}")

        # ---------------------------------------------------------------- seller: business, a product with the price check
        s = new_page(browser, "seller")
        sign_in(s, "Seller", "9833333333")
        s.fill("#name", "Manjunath")
        s.fill("#biz", "Manju Traders")
        s.locator("form button[type=submit]").click()
        s.wait_for_url(re.compile("/seller"))
        shot(s, "40-seller-overview")
        s.goto(BASE + "/seller/business")
        s.get_by_label("Legal name").fill("Manju Traders Pvt Ltd")
        s.get_by_label("Contact person").fill("Manjunath")
        s.get_by_label("Address").fill("APMC Yard, shop 14")
        s.get_by_label("No GSTIN? Say why").fill("Turnover below the GST limit")
        s.get_by_label("FSSAI number (14 digits)").fill("12345678901234")
        s.get_by_label("Bank account number").fill("123456789012")
        s.get_by_label("IFSC").fill("SBIN0013284")
        if FAKE:
            expect(s.get_by_text(re.compile("State Bank of India"))).to_be_visible()
            log("seller IFSC checked against RBI's branch list")
        s.locator("label").filter(has_text="I accept the GramPool seller agreement").locator("input").check()
        s.get_by_role("button", name="Save").click()
        expect(s.get_by_text("Saved")).to_be_visible()
        expect(s.get_by_label("Legal name")).to_have_value("Manju Traders Pvt Ltd")      # the form keeps what was saved
        time.sleep(0.8)
        shot(s, "41-seller-business", full=True)
        s.goto(BASE + "/seller/products/new")
        if FAKE:
            s.get_by_role("button", name="A new pack").click()
            s.get_by_label(re.compile("Barcode on the pack")).fill("8901725121129")
            s.get_by_role("button", name="Look up").click()
            expect(s.get_by_text(re.compile("Found: Aashirvaad"))).to_be_visible()
            assert s.get_by_label("Brand").input_value() == "Aashirvaad", "barcode lookup did not fill the brand"
            shot(s, "42a-seller-barcode", full=True)
            log("seller barcode lookup filled brand, name and pack size")
            s.get_by_role("button", name="A pack already in the shop").click()
        s.get_by_label("Find the pack").fill("Toor")
        time.sleep(0.5)
        s.locator("button").filter(has_text=re.compile("Toor", re.I)).first.click()
        s.get_by_label(re.compile("Your price per pack")).fill("400")
        time.sleep(1.2)
        shot(s, "42-seller-check-high", full=True)
        local = float(re.sub(r"[^\d.]", "", s.locator("text=/Price at the village shop/").first.inner_text().split(":")[-1]) or 0)
        s.get_by_label(re.compile("Your price per pack")).fill(str(round(local * 0.8, 2)) if local else "100")
        time.sleep(1.2)
        shot(s, "43-seller-check-ok", full=True)
        s.get_by_role("button", name="Save product").click()
        s.wait_for_url(re.compile("/seller/products$"))
        s.goto(BASE + "/seller")
        s.get_by_role("button", name="Send for review").click()
        time.sleep(0.8)
        shot(s, "44-seller-submitted")
        log("seller sent for review")

        # ---------------------------------------------------------------- admin: review the seller, watch houses join groups live
        a.goto(BASE + "/admin/reviews")
        expect(a.get_by_text("Manju Traders").first).to_be_visible()
        shot(a, "13-admin-review", full=True)
        a.get_by_role("button", name="Approve").first.click()
        time.sleep(0.8)
        a.goto(BASE + f"/admin/map?hub={hub_id}")
        expect(a.get_by_text("Live grouping")).to_be_visible()
        a.get_by_role("button", name="Add sample houses").click()
        time.sleep(14)
        shot(a, "14-admin-live-map-filling")
        feed = a.locator("ol[aria-live=polite] li")
        log(f"live feed shows {feed.count()} moves after 14 s")
        r = api(a, "POST", "/api/admin/demo/households", {"hub_id": hub_id, "count": 80, "spread_km": 3, "stagger": False})
        log(f"added {r['data']} at once")
        time.sleep(3)
        a.reload()
        time.sleep(4)
        shot(a, "15-admin-live-map-ready")
        a.goto(BASE + "/admin")
        time.sleep(1)
        shot(a, "16-admin-overview", full=True)
        a.goto(BASE + "/admin/integrations")
        expect(a.get_by_role("heading", name="Integrations")).to_be_visible()
        expect(a.get_by_text("Open-Meteo").first).to_be_visible()
        a.get_by_role("button", name="Test now").nth(4).click()          # DIGIPIN: offline, always answers
        expect(a.get_by_text(re.compile("39J49LL8T4"))).to_be_visible()
        shot(a, "16a-admin-integrations", full=True)
        log("admin integrations page lists every service; live test works")

        # ---------------------------------------------------------------- hub supervisor: confirm, goods, pack, load, start, deliver
        hb = new_page(browser, "hub", geo=HUB)
        sign_in(hb, "Hub supervisor", "9000000002")
        hb.fill("#name", "Suresh")
        hb.locator("form button[type=submit]").click()
        hb.wait_for_url(re.compile("/hub"))
        time.sleep(1)
        shot(hb, "50-hub-today", full=True)
        if FAKE:
            expect(hb.get_by_text(re.compile("Weather for deliveries")).first).to_be_visible(timeout=20000)
            log("hub Today shows the delivery weather")
        expect(hb.get_by_text("A truck can go now")).to_be_visible(timeout=30000)
        hb.get_by_role("button", name="Confirm this truck").click()
        hb.get_by_role("dialog").get_by_role("button", name="Confirm", exact=True).click()
        hb.wait_for_url(re.compile(r"/hub/runs/"))
        run_id = hb.url.rstrip("/").split("/")[-1]
        time.sleep(1)
        shot(hb, "51-hub-run-goods", full=True)
        # check in every purchase order from the run page
        while hb.get_by_role("button", name="Check in").count():
            hb.get_by_role("button", name="Check in").first.click()
            time.sleep(0.8)
        time.sleep(1)
        shot(hb, "52-hub-pack")
        # seal three bags by hand (one with an odd weight), the rest through the API
        cards = hb.get_by_role("button", name="Seal bag")
        hb.get_by_label("Seal number").first.fill("S-1001")
        hb.get_by_label("Weight on the scale (grams)").first.fill("1")
        cards.first.click()
        expect(hb.get_by_role("button", name="Pack anyway")).to_be_visible()
        shot(hb, "53-hub-weight-warning")
        hb.get_by_role("button", name="Pack anyway").click()
        time.sleep(0.8)
        run = api(hb, "GET", f"/api/hub/runs/{run_id}")["data"]
        for i, bag in enumerate(x for x in run["bag_list"] if x["state"] == "to_pack"):
            api(hb, "POST", f"/api/hub/bags/{bag['id']}/pack", {"grams": bag["expected_g"], "seal": f"S-{2000 + i}"})
        hb.reload()
        time.sleep(1)
        shot(hb, "54-hub-load")
        hb.get_by_role("button", name="Load", exact=True).first.click()
        expect(hb.get_by_role("button", name="Start the trip")).to_be_visible(timeout=60000)
        shot(hb, "55-hub-start")
        hb.get_by_role("button", name="Start the trip").click()
        time.sleep(1.5)
        shot(hb, "56-hub-deliver")
        # deliver the first two stops with their codes; mark the third not delivered
        run = api(hb, "GET", f"/api/hub/runs/{run_id}")["data"]
        out = sorted([x for x in run["bag_list"] if x["state"] == "out"], key=lambda x: x["seq"])
        codes = dict(db("select b.id, o.delivery_code from bags b join orders o on o.id = b.order_id where b.run_id = ?", run_id))
        first = hb.get_by_label("House's 4-digit code").first
        first.fill("0000" if codes[out[0]["id"]] != "0000" else "1111")
        hb.get_by_role("button", name="Delivered", exact=True).first.click()
        time.sleep(0.8)
        shot(hb, "57-hub-wrong-code")
        first.fill(codes[out[0]["id"]])
        hb.get_by_role("button", name="Delivered", exact=True).first.click()
        time.sleep(1)
        hb.get_by_label("House's 4-digit code").first.fill(codes[out[1]["id"]])
        hb.get_by_role("button", name="Delivered", exact=True).first.click()
        time.sleep(1)
        hb.get_by_role("button", name="Not delivered").first.click()
        hb.get_by_role("dialog").get_by_role("button", name="Save").click()
        time.sleep(1)
        shot(hb, "58-hub-after-delivery")
        hb.get_by_role("button", name="ಕನ್ನಡ", exact=True).first.click()
        time.sleep(1)
        shot(hb, "59-hub-deliver-kn")
        hb.get_by_role("button", name="English", exact=True).first.click()
        log("hub: confirmed, checked in, sealed, loaded, started, delivered 2, 1 not at home")

        # ---------------------------------------------------------------- buyer sees the truck; admin sees it on the map
        b.goto(BASE + "/buyer/orders")
        time.sleep(1.5)
        shot(b, "28-buyer-truck", full=True)
        a.goto(BASE + f"/admin/map?hub={hub_id}")
        time.sleep(4)
        shot(a, "17-admin-map-truck")
        a.goto(BASE + "/admin/runs")
        time.sleep(1)
        shot(a, "18-admin-runs")
        a.goto(BASE + "/admin/money")
        time.sleep(1.5)
        shot(a, "19-admin-money", full=True)
        money = api(a, "GET", "/api/admin/escrow")["data"]["audit"]
        led = api(a, "GET", "/api/admin/ledger")["data"]["verify"]
        log(f"escrow ok={money['ok']} held={money['held_rs']} released={money['released_rs']} refunded={money['refunded_rs']}; ledger ok={led['ok']} ({led['length']})")
        for path in ["/admin/orders", "/admin/approvals", "/admin/people", "/admin/messages", "/admin/agents", "/admin/settings",
                     f"/admin/hubs/{hub_id}/desk", f"/admin/hubs/{hub_id}/desk/map"]:
            a.goto(BASE + path)
            time.sleep(1.2)
            shot(a, "19-" + path.strip("/").replace("/", "_")[:40], full=True)
        browser.close()

    print("\n".join(["", "NOTES:"] + notes))
    print("\nCONSOLE ERRORS:" if errors else "\nNo console errors.")
    for e in errors:
        print(" -", e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
