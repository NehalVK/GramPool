"""Every outside service GramPool uses, for the admin's Integrations page: what it is for, whether it needs a key,
whether it is set up, how it has been doing since the server started, and a live "test now".
"""
from __future__ import annotations

from typing import Callable

from app.config import settings
from app.integrations import core, digipin, lookups, routing, translate, turnstile, weather


def _call_test(service: str, method: str, url: str, check: Callable[[core.Reply], str | None], **kw) -> dict:
    r = core.call(service, method, url, force=True, **kw)
    if r is None:
        return {"ok": False, "detail": core.snapshot(service).get("last_error") or "no answer"}
    msg = check(r)
    return {"ok": msg is not None, "detail": msg or f"HTTP {r.status}"}


def _nominatim() -> dict:
    return _call_test("nominatim", "GET", f"{settings.nominatim_url}/reverse",
                      lambda r: (r.body.get("display_name") or "")[:90] if r.ok and isinstance(r.body, dict) else None,
                      params={"format": "jsonv2", "lat": 12.9716, "lon": 77.5946, "zoom": 14})


def _google_geocoding() -> dict:
    if not settings.google_geocoding_key:
        return {"ok": False, "detail": "no key"}
    return _call_test("google_geocoding", "GET", "https://maps.googleapis.com/maps/api/geocode/json",
                      lambda r: (r.body.get("results") or [{}])[0].get("formatted_address", "")[:90]
                      if r.ok and isinstance(r.body, dict) and r.body.get("status") == "OK" else None,
                      params={"latlng": "12.9716,77.5946", "key": settings.google_geocoding_key})


def _sarvam_speech() -> dict:
    if not settings.sarvam_api_key:
        return {"ok": False, "detail": "no key"}
    return _call_test("sarvam_speech", "POST", "https://api.sarvam.ai/text-to-speech",
                      lambda r: "read-aloud works (Kannada)" if r.ok and isinstance(r.body, dict) and r.body.get("audios") else None,
                      headers={"api-subscription-key": settings.sarvam_api_key},
                      json={"text": "ನಮಸ್ಕಾರ", "target_language_code": "kn-IN", "model": settings.sarvam_tts_model},
                      timeout=20.0)


def _twilio() -> dict:
    if not (settings.twilio_sid and settings.twilio_token):
        return {"ok": False, "detail": "no account keys"}
    return _call_test("twilio", "GET", f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_sid}.json",
                      lambda r: f"account {r.body.get('status')}" if r.ok and isinstance(r.body, dict) else None,
                      auth=(settings.twilio_sid, settings.twilio_token))


def _gemini() -> dict:
    if not settings.gemini_api_key:
        return {"ok": False, "detail": "no key"}
    return _call_test("gemini", "GET", f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}",
                      lambda r: f"model {r.body.get('displayName') or settings.gemini_model} ready"
                      if r.ok and isinstance(r.body, dict) else None,
                      params={"key": settings.gemini_api_key})


def _osm_tiles() -> dict:
    return _call_test("osm_tiles", "GET", "https://tile.openstreetmap.org/0/0/0.png",
                      lambda r: "map tiles reachable" if r.ok else None, headers={"Accept": "image/png"})


def _digipin() -> dict:
    code = digipin.encode(28.622788, 77.213033)
    return {"ok": code == "39J49LL8T4", "detail": f"Dak Bhawan, New Delhi → {code}"}


# id, provider, needs a key?, env vars, docs, set up?, live test
SERVICES: list[dict] = [
    {"id": "open_meteo", "provider": "Open-Meteo", "keyless": True, "env": ["OPEN_METEO_URL"],
     "docs": "https://open-meteo.com/en/docs", "ready": lambda: True, "test": weather.self_test},
    {"id": "osrm", "provider": "OSRM · OpenStreetMap", "keyless": True, "env": ["OSRM_URL"],
     "docs": "https://project-osrm.org/docs/v5.24.0/api/", "ready": lambda: True, "test": routing.self_test},
    {"id": "nominatim", "provider": "OpenStreetMap Nominatim", "keyless": True, "env": ["NOMINATIM_URL", "GEO_CONTACT_EMAIL"],
     "docs": "https://nominatim.org/release-docs/latest/api/Overview/", "ready": lambda: settings.geo_lookups,
     "test": _nominatim},
    {"id": "india_post", "provider": "India Post PIN codes (postalpincode.in)", "keyless": True, "env": ["PINCODE_API_URL"],
     "docs": "http://www.postalpincode.in/Api-Details", "ready": lambda: True, "test": lookups.self_test_pincode},
    {"id": "digipin", "provider": "India Post DIGIPIN (open algorithm, offline)", "keyless": True, "env": [],
     "docs": "https://github.com/INDIAPOST-gov/digipin", "ready": lambda: True, "test": _digipin, "offline": True},
    {"id": "razorpay_ifsc", "provider": "Razorpay IFSC (RBI data)", "keyless": True, "env": ["IFSC_API_URL"],
     "docs": "https://github.com/razorpay/ifsc/wiki/API", "ready": lambda: True, "test": lookups.self_test_ifsc},
    {"id": "open_food_facts", "provider": "Open Food Facts", "keyless": True, "env": ["OPEN_FOOD_FACTS_URL"],
     "docs": "https://openfoodfacts.github.io/openfoodfacts-server/api/", "ready": lambda: True,
     "test": lookups.self_test_barcode},
    {"id": "mymemory", "provider": "MyMemory translation", "keyless": True, "env": ["MYMEMORY_EMAIL"],
     "docs": "https://mymemory.translated.net/doc/spec.php", "ready": lambda: True, "test": translate.self_test},
    {"id": "osm_tiles", "provider": "OpenStreetMap map tiles (Leaflet)", "keyless": True, "env": [],
     "docs": "https://operations.osmfoundation.org/policies/tiles/", "ready": lambda: True, "test": _osm_tiles},
    {"id": "sarvam_speech", "provider": "Sarvam AI (speech and translation)", "keyless": False, "env": ["SARVAM_API_KEY"],
     "docs": "https://docs.sarvam.ai/", "ready": lambda: bool(settings.sarvam_api_key), "test": _sarvam_speech},
    {"id": "twilio", "provider": "Twilio (SMS and spoken calls)", "keyless": False,
     "env": ["SMS_PROVIDER", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM"],
     "docs": "https://www.twilio.com/docs/voice/twiml/say",
     "ready": lambda: settings.sms_provider == "twilio" and bool(settings.twilio_sid and settings.twilio_token), "test": _twilio},
    {"id": "gemini", "provider": "Google Gemini", "keyless": False, "env": ["GEMINI_API_KEY", "GEMINI_MODEL"],
     "docs": "https://ai.google.dev/gemini-api/docs", "ready": lambda: bool(settings.gemini_api_key), "test": _gemini},
    {"id": "turnstile", "provider": "Cloudflare Turnstile", "keyless": False, "env": ["TURNSTILE_SITE_KEY", "TURNSTILE_SECRET_KEY"],
     "docs": "https://developers.cloudflare.com/turnstile/", "ready": turnstile.enabled, "test": turnstile.self_test},
    {"id": "google_maps", "provider": "Google Maps (optional)", "keyless": False,
     "env": ["GOOGLE_MAPS_API_KEY", "GOOGLE_GEOCODING_API_KEY"], "docs": "https://developers.google.com/maps/documentation",
     "ready": lambda: bool(settings.google_maps_key or settings.google_geocoding_key), "test": _google_geocoding},
]
BY_ID = {s["id"]: s for s in SERVICES}
# services whose calls are counted under another id
ALSO = {"open_meteo": [], "sarvam_speech": ["sarvam_translate"], "google_maps": ["google_geocoding"]}


def listing() -> list[dict]:
    out = []
    for s in SERVICES:
        st = core.snapshot(s["id"])
        for extra in ALSO.get(s["id"], []):
            e = core.snapshot(extra)
            st["calls"] += e["calls"]
            st["failures"] += e["failures"]
            for k in ("last_ok_at", "last_error_at"):
                if e[k] and (not st[k] or e[k] > st[k]):
                    st[k] = e[k]
            if e["last_error_at"] and e["last_error_at"] == st["last_error_at"]:
                st["last_error"] = e["last_error"]
        ready = bool(s["ready"]())
        if s.get("offline"):
            state = "ok"
        elif not ready:
            state = "off"
        elif not core.enabled():
            state = "disabled"
        elif st["skipping"]:
            state = "down"
        elif st["last_error_at"] and (not st["last_ok_at"] or st["last_error_at"] > st["last_ok_at"]):
            state = "error"
        elif st["last_ok_at"]:
            state = "ok"
        else:
            state = "waiting"
        out.append({"id": s["id"], "provider": s["provider"], "keyless": s["keyless"], "env": s["env"], "docs": s["docs"],
                    "ready": ready, "state": state, "offline": bool(s.get("offline")), **st})
    return out


def run_test(service_id: str) -> dict:
    s = BY_ID.get(service_id)
    if not s:
        raise KeyError(service_id)
    if not core.enabled() and not s.get("offline"):
        return {"ok": False, "detail": "outside services are switched off (GRAMPOOL_EXTERNAL_APIS=0)"}
    try:
        res = s["test"]()
    except Exception as ex:  # noqa: BLE001 - a broken answer is a failed test, not a crashed page
        res = {"ok": False, "detail": f"{type(ex).__name__}: {str(ex)[:160]}"}
    return {"id": service_id, **res}
