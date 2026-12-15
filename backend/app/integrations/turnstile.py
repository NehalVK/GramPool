"""Cloudflare Turnstile (free): a quiet check that a person, not a script, is asking for a sign-in code.

Sign-in codes are SMS that cost money; scripts that request thousands of them ("SMS pumping") are a real fraud.
On when both TURNSTILE_SITE_KEY and TURNSTILE_SECRET_KEY are set. The screens show the widget above "Send code";
the server checks the token with Cloudflare's siteverify before sending. If Cloudflare cannot be reached the code is
still sent (TURNSTILE_FAIL_OPEN=1, the default), because the per-number and per-network limits still apply.
"""
from __future__ import annotations

from app.config import settings
from app.integrations import core

SITEVERIFY = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def enabled() -> bool:
    return bool(settings.turnstile_site_key and settings.turnstile_secret)


def verify(token: str, ip: str = "") -> bool:
    if not enabled():
        return True
    if not token or len(token) > 2048:
        return False
    data = {"secret": settings.turnstile_secret, "response": token}
    if ip:
        data["remoteip"] = ip
    r = core.call("turnstile", "POST", SITEVERIFY, data=data, timeout=6.0, force=True)
    if r is None or not isinstance(r.body, dict):
        return settings.turnstile_fail_open
    return bool(r.body.get("success"))


def self_test() -> dict:
    if not enabled():
        return {"ok": False, "detail": "not set up (TURNSTILE_SITE_KEY and TURNSTILE_SECRET_KEY)"}
    r = core.call("turnstile", "POST", SITEVERIFY, data={"secret": settings.turnstile_secret,
                                                        "response": "XXXX.DUMMY.TOKEN.XXXX"}, force=True)
    if r is None or not isinstance(r.body, dict):
        return {"ok": False, "detail": "Cloudflare did not answer"}
    codes = r.body.get("error-codes") or []
    if "invalid-input-secret" in codes:
        return {"ok": False, "detail": "Cloudflare does not know this secret key"}
    return {"ok": True, "detail": "Cloudflare answered" + (f" ({', '.join(codes)})" if codes else "")}
