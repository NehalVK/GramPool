"""Security: headers, the session cookie and its app-header check, rate and size limits, and who may see what."""
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.security import windows
from conftest import phone, sign_in

WEB = {"X-GramPool-Client": "web"}


def test_security_headers_on_api_and_site(client):
    r = client.get("/api/health")
    h = r.headers
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
    assert h["cache-control"] == "no-store"
    csp = h["content-security-policy"]
    assert "default-src 'self'" in csp and "object-src 'none'" in csp and "frame-ancestors 'none'" in csp
    assert "unsafe-eval" not in csp                                     # only when Google Maps is set up
    assert "geolocation=(self)" in h["permissions-policy"] and "camera=(self)" in h["permissions-policy"]
    assert "strict-transport-security" not in h                         # HSTS only in production (HTTPS)


def test_cookie_session_never_reaches_javascript():
    c = TestClient(app)                                                 # its own cookie jar
    n = phone()
    code = c.post("/api/auth/code", json={"phone": n, "role": "buyer"}, headers=WEB).json()["dev_code"]
    r = c.post("/api/auth/verify", json={"phone": n, "role": "buyer", "code": code}, headers=WEB)
    assert r.status_code == 200 and "token" not in r.json()            # the website never sees the token
    cookie = r.headers["set-cookie"].lower()
    assert "gp_session=" in cookie and "httponly" in cookie and "path=/api" in cookie and "samesite=lax" in cookie
    assert c.get("/api/me").status_code == 200                          # the cookie signs the website in
    assert c.patch("/api/me", json={"name": "Asha"}).status_code == 403  # no app header: refused (CSRF)
    assert c.patch("/api/me", json={"name": "Asha"}, headers=WEB).status_code == 200
    assert c.post("/api/auth/sign-out", headers=WEB).status_code == 200
    assert c.get("/api/me").status_code == 401


def test_api_clients_still_use_a_bearer_token(client):
    h = sign_in(client, phone(), "buyer")
    assert client.get("/api/me", headers=h).status_code == 200


def test_sign_out_everywhere_ends_every_session(client):
    n = phone()
    a = sign_in(client, n, "buyer", "Ravi", {"lat": 13.004, "lng": 77.603})
    b = sign_in(client, n, "buyer")
    assert client.post("/api/auth/sign-out-everywhere", headers=a).json()["sessions"] >= 2
    assert client.get("/api/me", headers=b).status_code == 401


def test_rate_limit_on_sign_in(client, monkeypatch):
    windows.clear()
    monkeypatch.setattr(settings, "auth_limit_per_min", 3)
    try:
        codes = [client.post("/api/auth/code", json={"phone": phone(), "role": "buyer"}).status_code for _ in range(4)]
        assert codes[:3] == [200, 200, 200] and codes[3] == 429
        r = client.post("/api/auth/code", json={"phone": phone(), "role": "buyer"})
        assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1
    finally:
        windows.clear()


def test_wrong_codes_are_limited_per_number(client):
    windows.clear()
    n = phone()
    statuses = []
    for _ in range(4):
        client.post("/api/auth/code", json={"phone": n, "role": "buyer"})
        for _ in range(4):
            statuses.append(client.post("/api/auth/verify", json={"phone": n, "role": "buyer", "code": "000000"}).status_code)
    assert 429 in statuses and statuses.index(429) == 12               # the 13th wrong guess within 15 minutes
    windows.clear()


def test_size_limits(client):
    big = b"{" + b" " * (1024 * 1024 + 10) + b"}"
    r = client.post("/api/auth/code", content=big, headers={"content-type": "application/json"})
    assert r.status_code == 413

    def chunks():
        yield b'{"phone": "9876543210",'
        yield b' "role": "buyer"}'
    r = client.post("/api/auth/code", content=chunks(), headers={"content-type": "application/json"})
    assert r.status_code == 411


def test_api_docs_follow_the_setting(client):
    assert client.get("/api/openapi.json").status_code == (200 if settings.api_docs else 404)


# ------------------------------------------------------------------------------------------------ who may see what
def test_households_and_orders_are_private(client, hub):
    a = sign_in(client, phone(), "buyer", "Anita", {"lat": 13.004, "lng": 77.603})
    b = sign_in(client, phone(), "buyer", "Bhavya", {"lat": 13.005, "lng": 77.604})
    ha = client.get("/api/households", headers=a).json()["households"][0]["id"]
    client.put(f"/api/households/{ha}/cart", json={"sku_id": "oil", "qty": 1}, headers=a)
    oid = client.post(f"/api/households/{ha}/pay", json={"method": "upi_test"}, headers=a).json()["id"]
    for url in (f"/api/households/{ha}/cart", f"/api/households/{ha}/home", f"/api/orders/{oid}", f"/api/orders/{oid}/track"):
        assert client.get(url, headers=b).status_code in (403, 404), url
    assert client.put(f"/api/households/{ha}/cart", json={"sku_id": "oil", "qty": 5}, headers=b).status_code in (403, 404)
    assert client.post(f"/api/orders/{oid}/withdraw", headers=b).status_code in (403, 404)
    assert client.get(f"/api/orders/{oid}", headers=a).status_code == 200


@pytest.mark.parametrize("url", ["/api/admin/overview", "/api/admin/people", "/api/admin/ledger", "/api/hub/today",
                                 "/api/seller/me", "/api/admin/integrations"])
def test_buyers_cannot_open_staff_pages(client, url):
    b = sign_in(client, phone(), "buyer", "Chandra", {"lat": 13.004, "lng": 77.603})
    assert client.get(url, headers=b).status_code == 403


def test_hub_supervisor_sees_only_their_hub(client, admin, hub, hub_staff):
    other = client.post("/api/admin/hubs", json={"name": "Other hub", "lat": 15.3, "lng": 75.1, "place_name": "Elsewhere"},
                        headers=admin).json()["id"]
    today = client.get(f"/api/hub/today?hub={other}", headers=hub_staff).json()
    assert today["hub"]["id"] == hub                                    # ?hub= is ignored for a supervisor
    assert client.get("/api/admin/overview", headers=hub_staff).status_code == 403


def test_staff_roles_cannot_be_self_assigned(client):
    r = client.post("/api/auth/code", json={"phone": phone(), "role": "admin"})
    assert r.status_code == 403
    r = client.post("/api/auth/code", json={"phone": phone(), "role": "hub"})
    assert r.status_code == 403


def test_hsts_and_https_upgrade_only_over_https_in_production(monkeypatch):
    from app import security
    monkeypatch.setattr(settings, "production", True)
    security.reset_csp()
    try:
        h = TestClient(app, base_url="https://testserver").get("/api/health").headers
        assert "max-age=31536000" in h["strict-transport-security"]
        assert "upgrade-insecure-requests" in h["content-security-policy"]
        h2 = TestClient(app).get("/api/health").headers                  # plain HTTP (a laptop running Docker)
        assert "strict-transport-security" not in h2 and "upgrade-insecure-requests" not in h2["content-security-policy"]
    finally:
        security.reset_csp()
