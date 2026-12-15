"""Sign-in with a phone number and a one-time code. No passwords, no PINs.

- Buyers, helpers and sellers sign themselves up.
- Admins: numbers in GRAMPOOL_ADMIN_PHONES, or invited by an admin.
- Hub supervisors: invited by an admin (or GRAMPOOL_HUB_PHONES on a laptop).
- One number has one role. Codes and session tokens are stored only as hashes.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.core import rules as R
from app.db import new_id, now
from app.models import AuthSession, Household, Hub, Invite, OtpCode, Seller, User


class AuthError(Exception):
    def __init__(self, message: str, status: int = 400, code: str = "", data: dict | None = None):
        super().__init__(message)
        self.status, self.code, self.data = status, code, data or {}


ROLE_NAMES = {"buyer": "Buyer", "helper": "Helper", "seller": "Seller", "hub": "Hub supervisor", "admin": "Admin"}


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise AuthError("Enter a 10-digit mobile number", code="bad_phone")
    return "+91" + digits


def _hash(*parts: str) -> str:
    return hashlib.sha256(":".join((settings.secret_key, *parts)).encode()).hexdigest()


def _allowlisted(phone: str, listed: list[str]) -> bool:
    out = set()
    for p in listed:
        try:
            out.add(normalize_phone(p))
        except AuthError:
            pass
    return phone in out


def _invite(db: Session, phone: str, role: str) -> Invite | None:
    return db.scalar(select(Invite).where(Invite.phone == phone, Invite.role == role, Invite.revoked.is_(False))
                     .order_by(Invite.created_at.desc()))


def may_sign_in(db: Session, phone: str, role: str) -> None:
    if role not in R.ROLES:
        raise AuthError("Choose who you are", code="bad_role")
    user = db.scalar(select(User).where(User.phone == phone))
    if user:
        if user.status != "active":
            raise AuthError("This account is paused. Please contact GramPool support.", 403, "suspended")
        if user.role != role:
            raise AuthError(f"This number is registered as {ROLE_NAMES[user.role]}.", 409, "other_role",
                            {"registered_role": user.role})
        return
    if role in R.SELF_SIGNUP:
        return
    if role == "admin" and (_allowlisted(phone, settings.admin_phones) or _invite(db, phone, "admin")):
        return
    if role == "hub" and (_allowlisted(phone, settings.hub_phones) or _invite(db, phone, "hub")):
        return
    raise AuthError(f"This number has not been added as {ROLE_NAMES[role]}. Ask your GramPool admin to add it.",
                    403, "not_invited")


def request_code(db: Session, raw_phone: str, role: str, lang: str = "en", ip: str = "") -> dict:
    phone = normalize_phone(raw_phone)
    may_sign_in(db, phone, role)
    since = now() - timedelta(minutes=15)
    sent = db.scalar(select(func.count()).select_from(OtpCode).where(OtpCode.phone == phone, OtpCode.created_at > since))
    if sent >= R.OTP_MAX_SENDS:
        raise AuthError("Too many codes for this number. Please wait 15 minutes.", 429, "too_many")
    if ip:
        by_ip = db.scalar(select(func.count()).select_from(OtpCode).where(OtpCode.ip == ip, OtpCode.created_at > since))
        if by_ip >= settings.otp_per_ip_15min:
            raise AuthError("Too many sign-in attempts from this network. Please wait 15 minutes.", 429, "too_many")
    code = f"{secrets.randbelow(10 ** R.OTP_DIGITS):0{R.OTP_DIGITS}d}"
    for old in db.scalars(select(OtpCode).where(OtpCode.phone == phone, OtpCode.used.is_(False))):
        old.used = True
    db.add(OtpCode(id=new_id("otp"), phone=phone, role=role, code_hash=_hash(phone, code),
                   expires_at=now() + timedelta(seconds=R.OTP_TTL_S), ip=ip[:64]))
    from app.services import notify
    notify.queue(db, phone, "otp", lang, {"code": code}, channel="sms", urgent=True)
    out = {"sent": True, "phone": phone, "expires_in": R.OTP_TTL_S}
    if settings.dev_otp:
        out["dev_code"] = code
    return out


def verify_code(db: Session, raw_phone: str, role: str, code: str, lang: str = "en", agent: str = "") -> dict:
    phone = normalize_phone(raw_phone)
    may_sign_in(db, phone, role)
    otp = db.scalar(select(OtpCode).where(OtpCode.phone == phone, OtpCode.role == role, OtpCode.used.is_(False))
                    .order_by(OtpCode.created_at.desc()))
    if otp is None or otp.expires_at < now():
        raise AuthError("This code has expired. Ask for a new one.", 400, "expired")
    otp.tries += 1
    if not hmac.compare_digest(otp.code_hash, _hash(phone, re.sub(r"\D", "", code or ""))):
        left = R.OTP_MAX_TRIES - otp.tries
        if left <= 0:
            otp.used = True
            db.flush()
            raise AuthError("Too many wrong codes. Ask for a new one.", 400, "locked")
        db.flush()
        raise AuthError(f"Wrong code. {left} {'try' if left == 1 else 'tries'} left.", 400, "wrong_code",
                        {"tries_left": left})
    otp.used = True
    user = db.scalar(select(User).where(User.phone == phone))
    created = False
    if user is None:
        user = User(id=new_id("u"), phone=phone, role=role, language=lang if lang in ("en", "kn", "hi") else "en")
        db.add(user)
        created = True
        inv = _invite(db, phone, role) if role in ("hub", "admin") else None
        if inv:
            inv.used_at = now()
            user.name = inv.name or ""
            user.hub_id = inv.hub_id
    if user.role == "hub" and not user.hub_id:
        hubs = list(db.scalars(select(Hub.id).where(Hub.active.is_(True))))
        if len(hubs) == 1:
            user.hub_id = hubs[0]
    user.last_seen_at = now()
    db.flush()
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(token_hash=_hash("session", token), user_id=user.id,
                       expires_at=now() + timedelta(days=R.SESSION_DAYS), agent=(agent or "")[:160]))
    db.flush()
    return {"token": token, "user": public_user(db, user), "created": created}


def user_for_token(db: Session, token: str) -> User | None:
    if not token:
        return None
    s = db.get(AuthSession, _hash("session", token))
    if s is None or s.expires_at < now():
        return None
    user = db.get(User, s.user_id)
    if user is None or user.status != "active":
        return None
    t = now()
    if (t - s.last_used_at).total_seconds() > 300:
        s.last_used_at = t
        user.last_seen_at = t
        db.commit()
    return user


def sign_out(db: Session, token: str) -> None:
    s = db.get(AuthSession, _hash("session", token))
    if s:
        db.delete(s)


def sign_out_all(db: Session, user: User) -> int:
    """End every session of this account (a lost phone, a shared phone)."""
    rows = list(db.scalars(select(AuthSession).where(AuthSession.user_id == user.id)))
    for s in rows:
        db.delete(s)
    return len(rows)


def digits(raw: str) -> str:
    """The last ten digits of what was typed (for limits that must not depend on formatting)."""
    return re.sub(r"\D", "", raw or "")[-10:]


def needs_profile(db: Session, user: User) -> list[str]:
    """What a new account must still give before its home opens."""
    missing = []
    if not user.name.strip():
        missing.append("name")
    if user.role == "buyer" and not db.scalar(select(Household.id).where(Household.owner_id == user.id,
                                                                        Household.kind == "self",
                                                                        Household.active.is_(True))):
        missing.append("location")
    if user.role == "seller" and not db.scalar(select(Seller.id).where(Seller.user_id == user.id)):
        missing.append("business")
    return missing


def public_user(db: Session, user: User) -> dict:
    out = {"id": user.id, "phone": user.phone, "role": user.role, "name": user.name, "language": user.language,
           "notify_sms": user.notify_sms, "hub_id": user.hub_id, "needs": needs_profile(db, user)}
    if user.role == "seller":
        s = db.scalar(select(Seller).where(Seller.user_id == user.id))
        out["seller"] = {"id": s.id, "name": s.name, "state": s.state} if s else None
    if user.role == "hub" and user.hub_id:
        h = db.get(Hub, user.hub_id)
        out["hub"] = {"id": h.id, "name": h.name, "place_name": h.place_name} if h else None
    return out
