"""Sarvam AI speech client (Saaras speech-to-text, Bulbul text-to-speech) over plain HTTPS.

Optional: without SARVAM_API_KEY the browser's own speech recognition and speech synthesis are used.
Model names are configurable; on a 4xx the client retries older model names before giving up.
"""
from __future__ import annotations

import time

from app.config import settings
from app.integrations import core

STT_URL = "https://api.sarvam.ai/speech-to-text"
TTS_URL = "https://api.sarvam.ai/text-to-speech"
LANG = {"kn": "kn-IN", "hi": "hi-IN", "en": "en-IN"}


def enabled() -> bool:
    return bool(settings.sarvam_api_key)


async def transcribe(audio: bytes, filename: str, content_type: str, lang: str) -> dict:
    import httpx
    headers = {"api-subscription-key": settings.sarvam_api_key}
    models = [settings.sarvam_stt_model, "saaras:v3", "saarika:v2.5"]
    last = ""
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=30) as client:
        for i, model in enumerate(dict.fromkeys(models)):
            data = {"model": model, "language_code": LANG.get(lang, "unknown")}
            if model.startswith("saaras") and i == 0:
                data["mode"] = settings.sarvam_stt_mode
            r = await client.post(STT_URL, headers=headers, data=data,
                                  files={"file": (filename or "speech.wav", audio, content_type or "audio/wav")})
            if r.status_code < 300:
                j = r.json()
                core.record("sarvam_speech", True, int((time.perf_counter() - t0) * 1000))
                return {"transcript": j.get("transcript", ""), "language": j.get("language_code"),
                        "provider": f"sarvam:{model}"}
            last = f"{r.status_code} {r.text[:200]}"
            if r.status_code in (401, 403, 429):
                break
    core.record("sarvam_speech", False, None, f"speech-to-text: {last}")
    raise RuntimeError(f"Sarvam speech-to-text failed: {last}")


async def speak(text: str, lang: str) -> dict:
    import httpx
    headers = {"api-subscription-key": settings.sarvam_api_key, "Content-Type": "application/json"}
    text = text[:2400]
    models = [settings.sarvam_tts_model, "bulbul:v3", "bulbul:v2"]
    last = ""
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=30) as client:
        for model in dict.fromkeys(models):
            for lang_key in ("target_language_code", "language_code"):
                body = {"text": text, lang_key: LANG.get(lang, "en-IN"), "model": model}
                if settings.sarvam_tts_speaker:
                    body["speaker"] = settings.sarvam_tts_speaker
                r = await client.post(TTS_URL, headers=headers, json=body)
                if r.status_code < 300:
                    audios = r.json().get("audios") or []
                    if audios:
                        core.record("sarvam_speech", True, int((time.perf_counter() - t0) * 1000))
                        return {"audio": audios[0], "mime": "audio/wav", "provider": f"sarvam:{model}"}
                last = f"{r.status_code} {r.text[:200]}"
                if r.status_code in (401, 403, 429):
                    core.record("sarvam_speech", False, None, f"read-aloud: {last}")
                    raise RuntimeError(f"Sarvam text-to-speech failed: {last}")
    core.record("sarvam_speech", False, None, f"read-aloud: {last}")
    raise RuntimeError(f"Sarvam text-to-speech failed: {last}")
