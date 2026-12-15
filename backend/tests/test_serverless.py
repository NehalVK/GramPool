"""Serverless hosting (Vercel Functions): background work inside requests, signed live tickets, the visitor's address
from the proxy, and a database that several instances may start against at once."""
from __future__ import annotations

import asyncio
import time
from datetime import timedelta

from sqlalchemy import select

from app import worker
from app.config import settings
from app.db import SessionLocal, emit, init_db, now
from app.models import Lease, LiveEvent
from app.security import client_ip, is_https
from app.services import live


def _scope(headers: dict[str, str], client=("10.0.0.1", 1234), scheme="http"):
    return {"type": "http", "client": client, "scheme": scheme,
            "headers": [(k.encode(), v.encode()) for k, v in headers.items()]}


def test_visitor_address_comes_from_the_proxy_only_when_trusted(monkeypatch):
    s = _scope({"x-forwarded-for": "203.0.113.7, 10.1.1.1", "x-forwarded-proto": "https"})
    monkeypatch.setattr(settings, "trust_proxy", False)
    assert client_ip(s) == "10.0.0.1" and not is_https(s)
    monkeypatch.setattr(settings, "trust_proxy", True)
    assert client_ip(s) == "203.0.113.7" and is_https(s)
    assert client_ip(_scope({})) == "10.0.0.1"          # no header: the connection's own address


def test_signed_live_tickets_work_on_any_instance_and_refuse_tampering(monkeypatch):
    monkeypatch.setattr(settings, "serverless", True)
    t = live.broker.ticket({"admin", "user:u1"})
    assert live.Broker().redeem(t) == {"admin", "user:u1"}          # a different broker: another instance
    body, mac = t.split(".", 1)
    assert live.broker.redeem(body + "." + mac[:-2] + "AA") is None
    assert live.broker.redeem("not-a-ticket") is None
    old = live._signed({"admin"}, seconds=-5)
    assert live.broker.redeem(old) is None                            # expired


def test_no_thread_on_serverless_and_rounds_run_inside_requests(client, monkeypatch):
    monkeypatch.setattr(settings, "serverless", True)
    monkeypatch.setattr(settings, "worker", True)
    assert worker.start() is None
    with SessionLocal() as db:                                       # nobody holds the lease
        row = db.get(Lease, "worker")
        if row is not None:
            db.delete(row)
            db.commit()
    monkeypatch.setattr(worker, "_last_round", 0.0)
    assert worker.round_now(5) is True
    assert worker.round_now(5) is False                              # too soon for this instance
    monkeypatch.setattr(worker, "_last_round", 0.0)
    monkeypatch.setattr(worker, "ME", "another-instance")
    assert worker.round_now(5) is False                              # the first instance still holds the lease
    with SessionLocal() as db:
        db.delete(db.get(Lease, "worker"))
        db.commit()


def test_rounds_catch_up_on_sample_payments_when_they_come_late(client, monkeypatch):
    paid = []
    monkeypatch.setattr(settings, "demo_tools", True)
    monkeypatch.setattr(worker.demo, "pay_next", lambda db, n: paid.append(n) or 0)
    monkeypatch.setattr(worker.agents, "tick", lambda db: {})
    monkeypatch.setattr(worker.notify, "send_pending", lambda db: 0)
    with SessionLocal() as db:
        worker.tick(db)                       # the always-on thread: one house a round
        worker.tick(db, since=settings.worker_seconds * 3)
        worker.tick(db, since=3600)           # an hour without visitors: a few at a time, never a flood
    assert paid == [1, 3, 8]


def test_database_setup_can_run_again():
    init_db()                                 # the first instance already did it: nothing breaks, nothing doubles
    init_db()


def test_live_updates_reach_screens_on_another_copy_of_the_site(client, monkeypatch):
    monkeypatch.setattr(settings, "serverless", True)
    monkeypatch.setattr(live, "_relay", {"after": None, "last": 0.0, "seen": {}})

    async def scenario():
        screen = live.broker.subscribe({"admin"})
        try:
            assert await asyncio.to_thread(live.relay_now, 0) == 0          # a copy starts from now
            with SessionLocal() as db:
                db.add(LiveEvent(origin="another-copy", audience='["admin"]', message='{"topic":"order","data":{}}'))
                db.add(LiveEvent(origin="another-copy", audience='["hub:9"]', message='{"topic":"hub","data":{}}'))
                emit(db, "own", {"n": 1}, ["admin"])                          # made by this copy
                db.commit()
            assert '"own"' in await asyncio.wait_for(screen.queue.get(), 2)  # this copy's own: at once
            assert await asyncio.to_thread(live.relay_now, 0) == 2           # the other copy's two, not our own
            assert '"order"' in await asyncio.wait_for(screen.queue.get(), 2)
            assert await asyncio.to_thread(live.relay_now, 0) == 0           # never twice
            assert screen.queue.empty()                                       # the hub's update went to no admin
        finally:
            live.broker.unsubscribe(screen)

    asyncio.run(scenario())


def test_passed_on_updates_are_cleared_after_five_minutes(client, monkeypatch):
    monkeypatch.setattr(settings, "serverless", True)
    with SessionLocal() as db:
        db.add(LiveEvent(origin="x", audience="[]", message="{}", created_at=now() - timedelta(minutes=6)))
        db.add(LiveEvent(origin="x", audience="[]", message="{}", created_at=now()))
        db.commit()
        worker.tick(db)
        left = db.scalars(select(LiveEvent.created_at).where(LiveEvent.origin == "x")).all()
    assert len(left) == 1 and left[0] > now() - timedelta(minutes=1)


def test_live_stream_closes_itself_before_the_host_would(client, admin, monkeypatch):
    monkeypatch.setattr(settings, "serverless", True)
    monkeypatch.setattr(settings, "live_stream_seconds", 1.0)
    monkeypatch.setattr(settings, "worker_seconds", 0.3)
    t = client.post("/api/live/ticket", headers=admin).json()["ticket"]
    started = time.time()
    with client.stream("GET", f"/api/live?ticket={t}") as r:
        assert r.status_code == 200
        body = "".join(r.iter_text())
    assert body.startswith("retry: 4000") and time.time() - started < 10
    assert client.get(f"/api/live?ticket={t}x").status_code == 401
