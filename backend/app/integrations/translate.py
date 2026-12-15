"""English for the admin when a problem report is written in Kannada or Hindi.

Sarvam AI's Mayura translator when SARVAM_API_KEY is set; otherwise MyMemory (free, no key; MYMEMORY_EMAIL raises
the daily limit). The original words are always kept and shown first: the translation is a help, never the record.
The background worker translates new reports, so no screen waits for a translator.
"""
from __future__ import annotations

import hashlib
import re

from app.config import settings
from app.integrations import core

_KANNADA = re.compile(r"[ಀ-೿]")
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
LANG = {"kn": "kn-IN", "hi": "hi-IN", "en": "en-IN"}


def script_of(text: str) -> str:
    """kn, hi or en, from the letters used (enough for GramPool's three languages)."""
    t = text or ""
    kn, hi = len(_KANNADA.findall(t)), len(_DEVANAGARI.findall(t))
    if kn == 0 and hi == 0:
        return "en"
    return "kn" if kn >= hi else "hi"


def needs_english(text: str) -> bool:
    return bool((text or "").strip()) and script_of(text) != "en"


def _sarvam(text: str, src: str) -> str | None:
    r = core.call("sarvam_translate", "POST", "https://api.sarvam.ai/translate",
                  headers={"api-subscription-key": settings.sarvam_api_key},
                  json={"input": text[:1000], "source_language_code": LANG.get(src, "auto"),
                        "target_language_code": "en-IN", "model": "mayura:v1"}, timeout=10.0)
    if r is not None and r.ok and isinstance(r.body, dict):
        out = (r.body.get("translated_text") or "").strip()
        return out or None
    return None


def _mymemory(text: str, src: str) -> str | None:
    params = {"q": text[:480], "langpair": f"{src}|en"}
    if settings.mymemory_email:
        params["de"] = settings.mymemory_email
    r = core.call("mymemory", "GET", f"{settings.mymemory_url}/get", params=params, timeout=8.0)
    if r is None or not r.ok or not isinstance(r.body, dict):
        return None
    out = ((r.body.get("responseData") or {}).get("translatedText") or "").strip()
    status = r.body.get("responseStatus")
    if not out or "MYMEMORY WARNING" in out.upper() or str(status) not in ("200", "None"):
        core.record("mymemory", False, None, out[:120] or f"status {status}")
        return None
    return out


def to_english(text: str) -> dict | None:
    """{"text", "from", "by"} or None (already English, empty, or no translator answered)."""
    text = (text or "").strip()
    if not needs_english(text):
        return None
    src = script_of(text)
    key = "tr:" + hashlib.sha256(f"{src}:{text}".encode()).hexdigest()[:40]
    hit = core.memo_get(key)
    if hit:
        return hit
    out = None
    if settings.sarvam_api_key:
        t = _sarvam(text, src)
        if t:
            out = {"text": t, "from": src, "by": "Sarvam AI"}
    if out is None:
        t = _mymemory(text, src)
        if t:
            out = {"text": t, "from": src, "by": "MyMemory"}
    if out:
        core.memo_put(key, out, 30 * 86400)
    return out


def self_test() -> dict:
    out = None
    sample = "ಪ್ಯಾಕೆಟ್ ಹರಿದಿದೆ"                                    # "the packet is torn"
    if settings.sarvam_api_key:
        t = _sarvam(sample, "kn")
        out = {"ok": bool(t), "detail": f"Sarvam: {t}" if t else "Sarvam did not answer"}
    if out is None or not out["ok"]:
        t = _mymemory(sample, "kn")
        out = {"ok": bool(t), "detail": f"MyMemory: {t}" if t else "no answer"}
    return out
