"""Lookups that use the free outside services, and the admin's Integrations page.

Every lookup needs a signed-in account and is limited per account, so GramPool cannot be used as a free proxy.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user, role
from app.db import get_db
from app.integrations import digipin, lookups, registry, weather
from app.models import Hub, User
from app.security import limit

router = APIRouter(prefix="/api")
admin = role("admin")


def _hub_for(db: Session, user: User, hub_id: str) -> Hub:
    if user.role == "hub":
        hub_id = user.hub_id or ""
    elif user.role != "admin":
        raise HTTPException(403, "This page is not for your account")
    h = db.get(Hub, hub_id) if hub_id else None
    if h is None and user.role == "admin" and not hub_id:
        h = db.scalar(select(Hub).where(Hub.active.is_(True)).order_by(Hub.created_at))
    if h is None:
        raise HTTPException(404, "Choose a hub")
    return h


@router.get("/weather")
def hub_weather(hub: str = "", user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Today and the next two days at a hub (admin: any hub; hub supervisor: their own)."""
    limit(f"wx:{user.id}", 30, 60)
    h = _hub_for(db, user, hub)
    f = weather.forecast(h.lat, h.lng)
    return {"hub": {"id": h.id, "name": h.name}, "weather": f}


@router.get("/geo/pincode/{pin}")
def pincode(pin: str, user: User = Depends(current_user)):
    limit(f"pin:{user.id}", 30, 60)
    out = lookups.pincode(pin)
    if out is None:
        return {"pin": pin, "found": None, "reason": "unavailable"}
    return out


@router.get("/geo/digipin")
def digipin_for(lat: float, lng: float, user: User = Depends(current_user)):
    code = digipin.safe(lat, lng)
    if not code:
        raise HTTPException(400, "This place is outside India Post's DIGIPIN area")
    return {"digipin": code}


@router.get("/geo/digipin/{code}")
def digipin_place(code: str, user: User = Depends(current_user)):
    try:
        lat, lng = digipin.decode(code)
    except digipin.DigipinError as ex:
        raise HTTPException(400, str(ex)) from None
    return {"digipin": digipin.normalize(code), "lat": lat, "lng": lng}


@router.get("/kyc/ifsc/{code}")
def ifsc(code: str, user: User = Depends(role("seller", "admin"))):
    limit(f"ifsc:{user.id}", 20, 60)
    out = lookups.ifsc(code)
    if out is None:
        return {"ifsc": code.upper(), "found": None, "reason": "unavailable"}
    return out


@router.get("/seller/barcode/{code}")
def barcode(code: str, user: User = Depends(role("seller", "admin"))):
    limit(f"gtin:{user.id}", 20, 60)
    out = lookups.barcode(code)
    if out is None:
        return {"barcode": code, "found": None, "reason": "unavailable"}
    return out


@router.get("/admin/integrations")
def integrations(user: User = Depends(admin)):
    from app.config import settings
    from app.integrations import core
    import time
    return {"services": registry.listing(), "external_apis": core.enabled(),
            "user_agent": core.user_agent(), "public_url": settings.public_url, "now": time.time()}


@router.post("/admin/integrations/{service_id}/test")
def integration_test(service_id: str, user: User = Depends(admin)):
    if service_id not in registry.BY_ID:
        raise HTTPException(404, "No such service")
    limit(f"itest:{service_id}", 3, 20)
    return registry.run_test(service_id)
