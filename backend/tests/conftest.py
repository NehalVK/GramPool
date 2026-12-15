"""Test setup: a fresh database, no background worker, no network lookups, codes shown on screen.

SQLite in a temp folder by default. To run the same tests on PostgreSQL, point TEST_DATABASE_URL at an empty database:
    TEST_DATABASE_URL=postgresql://user@localhost:5432/grampool_test pytest
"""
import itertools
import os
import tempfile

_db = os.environ.get("TEST_DATABASE_URL") or "sqlite:///" + os.path.join(tempfile.mkdtemp(prefix="grampool-test-"), "test.db")
os.environ.update(DATABASE_URL=_db, GRAMPOOL_WORKER="0", GRAMPOOL_GEO_LOOKUPS="0", GRAMPOOL_DEV_OTP="1",
                  GRAMPOOL_DEMO_TOOLS="1", GRAMPOOL_SAMPLE_DATA="1", APP_ENV="development",
                  GRAMPOOL_ADMIN_PHONES="9000000001", GRAMPOOL_HUB_PHONES="9000000002", SMS_PROVIDER="console",
                  GRAMPOOL_RATE_LIMIT_PER_MIN="100000", GRAMPOOL_AUTH_LIMIT_PER_MIN="100000", GRAMPOOL_OTP_PER_IP_15MIN="100000",
                  GRAMPOOL_EXTERNAL_APIS="0")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

if os.environ.get("TEST_DATABASE_URL"):
    # A PostgreSQL test database is reused between runs: start every run from empty tables (only a database whose
    # name says "test" is ever cleared).
    from app.db import Base, engine  # noqa: E402
    if "test" not in engine.url.database:
        raise RuntimeError("TEST_DATABASE_URL must name a test database (its name must contain 'test')")
    from app import models as _models  # noqa: E402,F401  (registers every table; must not rebind "app")
    Base.metadata.drop_all(engine)

_phones = itertools.count(9100000001)


def phone() -> str:
    return str(next(_phones))


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def sign_in(c, number, role, name=None, place=None, business=None, lang="en"):
    r = c.post("/api/auth/code", json={"phone": number, "role": role, "lang": lang})
    assert r.status_code == 200, r.text
    r = c.post("/api/auth/verify", json={"phone": number, "role": role, "code": r.json()["dev_code"], "lang": lang})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    if name:
        body = {"name": name}
        if place:
            body["place"] = place
        if business:
            body["business_name"] = business
        r = c.post("/api/me/profile", json=body, headers=h)
        assert r.status_code == 200, r.text
    return h


@pytest.fixture(scope="session")
def admin(client):
    return sign_in(client, "9000000001", "admin", "Admin")


@pytest.fixture(scope="session")
def hub(client, admin):
    r = client.post("/api/admin/hubs", json={"name": "Test hub", "lat": 13.0, "lng": 77.6, "place_name": "Test place"},
                    headers=admin)
    assert r.status_code == 200, r.text
    return r.json()["id"]


@pytest.fixture(scope="session")
def hub_staff(client, hub):
    return sign_in(client, "9000000002", "hub", "Hub supervisor")
