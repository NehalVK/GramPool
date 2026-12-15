"""Sign-in, the account, places, voice, live updates, payment links and the public batch check."""
from __future__ import annotations

import asyncio
import time

import anyio

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user, lang_of, token_of
from app.catalog import service as cat
from app.config import settings
from app.db import get_db, iso
from app.models import Household, Hub, Notification, Order, OrderLine, Run, User
from app.core import rules as R
from app.integrations import digipin, turnstile
from app.security import CLIENT_HEADER, clear_session_cookie, client_ip, limit, set_session_cookie
from app.services import auth, geo, ledger, notify, orders, sarvam, sellers
from app.services.live import broker

router = APIRouter(prefix="/api")


# ------------------------------------------------------------------------------------------------ health and config
@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    return {"ok": True, "env": settings.env, "db": settings.db_kind, "warnings": settings.check()}


@router.get("/config")
def config():
    return {
        "dev_otp": settings.dev_otp, "maps_key": settings.google_maps_key, "demo_tools": settings.demo_tools,
        "speech": {"server_stt": sarvam.enabled(), "server_tts": sarvam.enabled()},
        "payments": {"mode": "test"}, "sms": settings.sms_provider, "version": "4.0.0",
        "roles": ["buyer", "helper", "seller", "hub", "admin"],
        "turnstile_site_key": settings.turnstile_site_key if turnstile.enabled() else "",
        "external_apis": settings.external_apis,
    }


# ------------------------------------------------------------------------------------------------ sign-in
class CodeIn(BaseModel):
    phone: str = Field(min_length=1, max_length=20)
    role: str = Field(pattern="^(buyer|helper|seller|hub|admin)$")
    lang: str = Field("en", pattern="^(en|kn|hi)$")
    turnstile: str = Field("", max_length=2048)


class VerifyIn(BaseModel):
    phone: str = Field(min_length=1, max_length=20)
    role: str = Field(pattern="^(buyer|helper|seller|hub|admin)$")
    lang: str = Field("en", pattern="^(en|kn|hi)$")
    code: str = Field(min_length=4, max_length=10)


@router.post("/auth/code")
def send_code(body: CodeIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request.scope)
    if not turnstile.verify(body.turnstile, ip):
        raise HTTPException(400, "Please complete the check above the button, then send the code again")
    out = auth.request_code(db, body.phone, body.role, body.lang, ip)
    db.commit()
    return out


@router.post("/auth/verify")
def verify(body: VerifyIn, request: Request, response: Response, db: Session = Depends(get_db)):
    limit(f"verify:{auth.digits(body.phone)}", 12, 900)        # wrong codes across many fresh codes, per number
    try:
        out = auth.verify_code(db, body.phone, body.role, body.code, body.lang, request.headers.get("user-agent", ""))
    except auth.AuthError:
        db.commit()            # keep the count of wrong tries
        raise
    db.commit()
    if request.headers.get(CLIENT_HEADER) == "web":    # the website keeps the session in an HttpOnly cookie only
        set_session_cookie(response, out.pop("token"), R.SESSION_DAYS)
    return out


@router.post("/auth/sign-out")
def sign_out(request: Request, response: Response, db: Session = Depends(get_db)):
    token, _ = token_of(request)
    if token:
        auth.sign_out(db, token)
        db.commit()
    clear_session_cookie(response)
    return {"ok": True}


@router.post("/auth/sign-out-everywhere")
def sign_out_everywhere(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = auth.sign_out_all(db, user)
    db.commit()
    clear_session_cookie(response)
    return {"ok": True, "sessions": n}


# ------------------------------------------------------------------------------------------------ the account
@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return auth.public_user(db, user)


class MeIn(BaseModel):
    name: str | None = Field(None, max_length=80)
    language: str | None = Field(None, pattern="^(en|kn|hi)$")
    notify_sms: bool | None = None


@router.patch("/me")
def update_me(body: MeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.name is not None:
        if not body.name.strip():
            raise HTTPException(400, "Give your name")
        user.name = body.name.strip()[:80]
    if body.language:
        user.language = body.language
        for hh in db.scalars(select(Household).where(Household.owner_id == user.id, Household.kind == "self")):
            hh.language = body.language
    if body.notify_sms is not None:
        user.notify_sms = body.notify_sms
    db.commit()
    return auth.public_user(db, user)


class PlaceIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy: float | None = Field(None, ge=0, le=100000)
    place_name: str = Field("", max_length=200)
    address_line: str = Field("", max_length=200)
    landmark: str = Field("", max_length=120)
    pincode: str = Field("", max_length=6)


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    language: str | None = Field(None, pattern="^(en|kn|hi)$")
    business_name: str | None = Field(None, max_length=100)
    seller_kind: str | None = Field(None, max_length=20)
    place: PlaceIn | None = None


@router.post("/me/profile")
def complete_profile(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.name = body.name.strip()[:80]
    if body.language:
        user.language = body.language
    if body.place is not None and user.role in ("buyer", "helper"):
        home = orders.own_home(db, user)
        orders.save_household(db, user, {**body.place.model_dump(), "name": user.name, "language": user.language},
                              home, kind="self")
    if user.role == "buyer" and body.place is None and not orders.own_home(db, user):
        raise HTTPException(400, "Share your location or choose your place so we know where to deliver")
    if user.role == "seller":
        sellers.create(db, user, body.business_name or "", body.seller_kind or "brand")
    db.commit()
    return auth.public_user(db, user)


@router.delete("/me")
def delete_me(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role in ("admin", "hub"):
        raise HTTPException(409, "Staff accounts are removed by an admin")
    homes = [h.id for h in db.scalars(select(Household).where(Household.owner_id == user.id))]
    busy = db.scalar(select(Order.id).where(Order.household_id.in_(homes),
                                            Order.state.in_(("paid", "frozen", "packed", "out", "problem")))) if homes else None
    if busy:
        raise HTTPException(409, "You have an order on its way. Delete your account after it is delivered or withdrawn.")
    if user.role == "seller":
        s = sellers.seller_of(db, user)
        if s:
            s.state, s.user_id = "rejected", None
    for h in db.scalars(select(Household).where(Household.owner_id == user.id)):
        h.active, h.name, h.phone, h.address_line, h.landmark = False, "Deleted", "", "", ""
    user.status, user.name = "deleted", ""
    user.phone = f"deleted-{user.id[-8:]}"[:16]
    auth.sign_out_all(db, user)
    db.commit()
    clear_session_cookie(response)
    return {"ok": True}


@router.get("/me/inbox")
def inbox(user: User = Depends(current_user), db: Session = Depends(get_db)):
    items = notify.inbox(db, user)
    return {"items": items, "unread": sum(1 for x in items if not x["read"])}


@router.post("/me/inbox/read")
def inbox_read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.channel == "app",
                                                   Notification.status == "sent")):
        n.status = "read"
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------------------------------------ places
@router.get("/geo/reverse")
def reverse(lat: float, lng: float, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit(f"geo:{user.id}", 40, 60)
    lang = lang_of(request, user)
    found = geo.reverse(db, lat, lng, lang)
    hub = geo.nearest_hub(db, lat, lng)
    db.commit()
    return {"found": bool(found), **(found or {}), "coords": geo.coords_label(lat, lng),
            "digipin": digipin.safe(lat, lng),
            "served": bool(hub), "hub": {"id": hub.id, "name": hub.name} if hub else None}


@router.get("/geo/search")
def search_place(q: str, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit(f"geo:{user.id}", 40, 60)
    lang = lang_of(request, user)
    if digipin.looks_like(q):                       # a DIGIPIN is an exact spot: no search service needed
        lat, lng = digipin.decode(q)
        found = geo.reverse(db, lat, lng, lang) or {}
        db.commit()
        return {"items": [{"place_name": found.get("place_name") or geo.coords_label(lat, lng), "lat": lat, "lng": lng,
                           "district": found.get("district", ""), "state": found.get("state", ""),
                           "pincode": found.get("pincode", ""), "source": "digipin", "digipin": digipin.normalize(q)}]}
    items = geo.search(db, q, lang)
    db.commit()
    return {"items": items}


# ------------------------------------------------------------------------------------------------ voice
@router.post("/speech/stt")
async def stt(file: UploadFile = File(...), lang: str = Form("en"), user: User = Depends(current_user)):
    if not sarvam.enabled():
        raise HTTPException(503, "Server speech is not set up (SARVAM_API_KEY)")
    audio = await file.read()
    if not audio or len(audio) > 5_000_000:
        raise HTTPException(400, "Speak for up to 30 seconds")
    try:
        return await sarvam.transcribe(audio, file.filename or "speech.wav", file.content_type or "audio/wav", lang)
    except Exception as ex:  # noqa: BLE001
        raise HTTPException(502, "The speech service did not answer. Please type instead.") from ex


class TtsIn(BaseModel):
    text: str = Field(min_length=1, max_length=2400)
    lang: str = Field("en", pattern="^(en|kn|hi)$")


@router.post("/speech/tts")
async def tts(body: TtsIn, user: User = Depends(current_user)):
    if not sarvam.enabled():
        raise HTTPException(503, "Server speech is not set up (SARVAM_API_KEY)")
    try:
        return await sarvam.speak(body.text, body.lang)
    except Exception as ex:  # noqa: BLE001
        raise HTTPException(502, "The speech service did not answer.") from ex


# ------------------------------------------------------------------------------------------------ live updates
@router.post("/live/ticket")
def live_ticket(user: User = Depends(current_user), db: Session = Depends(get_db)):
    aud = {f"user:{user.id}"}
    if user.role == "admin":
        aud.add("admin")
    if user.role == "hub" and user.hub_id:
        aud.add(f"hub:{user.hub_id}")
    if user.role == "seller":
        s = sellers.seller_of(db, user)
        if s:
            aud.add(f"seller:{s.id}")
    return {"ticket": broker.ticket(aud)}


@router.get("/live")
async def live(ticket: str, request: Request):
    aud = broker.redeem(ticket)
    if aud is None:
        raise HTTPException(401, "Live updates need a fresh ticket")
    client = broker.subscribe(aud)
    serverless = settings.serverless
    limit_s = settings.live_stream_seconds          # 0 = no limit; serverless functions stop at 300 seconds
    beat = settings.worker_seconds if serverless else 20

    async def stream():
        start = time.monotonic()
        try:
            yield "retry: 4000\n\n"
            while True:
                if await request.is_disconnected():
                    break
                if limit_s and time.monotonic() - start > limit_s:
                    break                            # close before the host does; the browser reconnects
                try:
                    msg = await asyncio.wait_for(client.queue.get(), timeout=beat)
                    yield f"data: {msg}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                if serverless:    # an open screen keeps the background work going and hears the other copies
                    from app import worker
                    await anyio.to_thread.run_sync(worker.beat)
        finally:
            broker.unsubscribe(client)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ------------------------------------------------------------------------------------------------ payment links
def _link_order(db: Session, token: str) -> Order:
    o = db.scalar(select(Order).where(Order.pay_token == token))
    if o is None or o.state != "cart":
        raise HTTPException(404, "This payment link has been used or has expired")
    return o


@router.get("/pay/{token}")
def pay_link_view(token: str, request: Request, db: Session = Depends(get_db)):
    o = _link_order(db, token)
    hh = db.get(Household, o.household_id)
    lang = request.query_params.get("lang") or hh.language
    view = orders.order_view(db, o, lang, for_owner=False)
    return {"for": hh.name, "place": hh.place_name, "lines": view["lines"], "total_rs": view["totals"]["ceiling_rs"],
            "language": hh.language}


@router.post("/pay/{token}")
def pay_link_pay(token: str, db: Session = Depends(get_db)):
    o = _link_order(db, token)
    hh = db.get(Household, o.household_id)
    orders.pay(db, hh, None, payer_phone=hh.phone, order=o)
    o.pay_token = None
    db.commit()
    return {"ok": True, "order": o.id}


# ------------------------------------------------------------------------------------------------ the batch check
@router.get("/check/runs")
def check_runs(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Run).where(Run.state != "cancelled").order_by(Run.created_at.desc()).limit(30)
    if user.role in ("buyer", "helper"):
        homes = [h.id for h in db.scalars(select(Household).where(Household.owner_id == user.id))]
        mine = set(db.scalars(select(Order.run_id).where(Order.household_id.in_(homes), Order.run_id.is_not(None))))
        q = q.where(Run.id.in_(mine)) if mine else q.where(Run.id == "-")
    elif user.role == "hub":
        q = q.where(Run.hub_id == user.hub_id)
    elif user.role == "seller":
        raise HTTPException(403, "This page is not for your account")
    return {"runs": [{"id": r.id, "number": r.number, "state": r.state, "created_at": iso(r.created_at), "kg": r.kg}
                     for r in db.scalars(q)]}


@router.get("/check/runs/{run_id}")
def check_run(run_id: str, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    run = db.get(Run, run_id)
    if run is None or user.role == "seller":
        raise HTTPException(404, "Not found")
    lang = lang_of(request, user)
    st = cat.state(db)
    homes = {h.id for h in db.scalars(select(Household).where(Household.owner_id == user.id))}
    rows = []
    mine = []
    for o in db.scalars(select(Order).where(Order.run_id == run.id).order_by(Order.anon_id)):
        lines = list(db.scalars(select(OrderLine).where(OrderLine.order_id == o.id, OrderLine.filled > 0)))
        is_mine = o.household_id in homes
        rows.append({"batch_id": o.anon_id, "items": sum(ln.filled for ln in lines), "total_rs": o.final_paise / 100,
                     "mine": is_mine})
        if is_mine:
            mine.append(o.anon_id)
    prices = []
    for sku, p in sorted(run.prices.items(), key=lambda kv: kv[0]):
        it = st.items.get(sku)
        prices.append({"sku_id": sku, "name": (it.name.get(lang) or it.name["en"]) if it else sku, **cat.look(it),
                       "icon": it.icon if it else "Package", "color": it.color if it else "#475569",
                       "pack": (it.pack.get(lang) or it.pack.get("en", "")) if it else "",
                       "final_rs": p["final_paise"] / 100, "units": p.get("units", 0),
                       "local_rs": it.local_rs if it else None, "parts": p.get("parts", [])})
    if user.role in ("buyer", "helper") and not mine:
        raise HTTPException(404, "Not found")
    ver = ledger.verify(db)
    return {"run": {"id": run.id, "number": run.number, "state": run.state, "tier": run.tier, "kg": run.kg,
                    "created_at": iso(run.created_at)},
            "prices": prices, "allocations": rows, "mine": mine,
            "records": {"ok": ver["ok"], "count": ver["length"], "reason": ver["reason"]}}


@router.get("/check/receipt/{h}")
def check_receipt(h: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return ledger.verify_hash(db, h)


@router.get("/hubs/public")
def hubs_public(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Hubs a seller can send stock to."""
    if user.role not in ("seller", "admin"):
        raise HTTPException(403, "This page is not for your account")
    return {"hubs": [{"id": h.id, "name": h.name, "place_name": h.place_name}
                     for h in db.scalars(select(Hub).where(Hub.active.is_(True)))]}

