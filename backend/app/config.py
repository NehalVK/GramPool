"""Settings from environment variables (and backend/.env if present).

Every external service is optional. Without keys the site still works end to end:
- sign-in codes are printed in the server log (and shown on screen when GRAMPOOL_DEV_OTP=1),
- SMS and phone calls are written to the admin's message log instead of being sent,
- maps fall back to OpenStreetMap, place names to coordinates, voice to the browser's own engines.
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_DIR / ".env")
except Exception:  # noqa: BLE001
    pass


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _flag(name: str, default: bool) -> bool:
    """1/true/yes/on or 0/false/no/off; unset or empty (as copied from .env.example) means the default."""
    v = _get(name).lower()
    if not v:
        return default
    return v in ("1", "true", "yes", "on")


ON_VERCEL = bool(os.getenv("VERCEL"))       # set by Vercel on its build machines and functions


def _db_url() -> str:
    url = _get("DATABASE_URL") or _get("POSTGRES_URL")      # Neon / Vercel Postgres name it either way
    if not url:
        if ON_VERCEL:   # only /tmp is writable there; a fallback until a database is connected (each instance its own)
            return "sqlite:////tmp/grampool.db"
        return f"sqlite:///{(BACKEND_DIR / 'grampool.db').as_posix()}"
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _phones(raw: str) -> list[str]:
    return [p.strip() for p in raw.split(",") if p.strip()]


ENV = _get("APP_ENV", "development").lower()
PROD = ENV == "production"


@dataclass
class Settings:
    env: str = ENV
    production: bool = PROD
    database_url: str = field(default_factory=_db_url)
    secret_key: str = _get("SECRET_KEY") or ("" if PROD else "dev-only-secret-" + "x" * 16)
    public_url: str = _get("PUBLIC_URL", "http://localhost:8000").rstrip("/")
    cors_origins: list[str] = field(default_factory=lambda: _phones(
        _get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173")))
    frontend_dist: str = _get("FRONTEND_DIST", str(BACKEND_DIR.parent / "frontend" / "dist"))

    # Accounts
    dev_otp: bool = _flag("GRAMPOOL_DEV_OTP", not PROD)          # show sign-in codes on screen (never in production)
    admin_phones: list[str] = field(default_factory=lambda: _phones(
        _get("GRAMPOOL_ADMIN_PHONES", "" if PROD else "9000000001")))
    hub_phones: list[str] = field(default_factory=lambda: _phones(
        _get("GRAMPOOL_HUB_PHONES", "" if PROD else "9000000002")))

    # Data and tools
    sample_data: bool = _flag("GRAMPOOL_SAMPLE_DATA", True)      # sample catalogue and one sample seller
    demo_tools: bool = _flag("GRAMPOOL_DEMO_TOOLS", not PROD)    # admin: create sample households to show grouping
    worker: bool = _flag("GRAMPOOL_WORKER", True)               # background agents, messages, truck positions
    worker_seconds: float = float(_get("GRAMPOOL_WORKER_SECONDS", "4") or 4)
    # Serverless hosting (Vercel Functions): no process stays running between requests, so the background work runs
    # inside requests instead of a thread: every few seconds while a screen has its live stream open, and after a
    # page refresh when nothing has run for a while. On by itself on Vercel.
    serverless: bool = _flag("GRAMPOOL_SERVERLESS", ON_VERCEL)
    # A live stream closes itself after this long (0 = never) and the browser reconnects: serverless functions are
    # stopped after 300 seconds, so the default there is 240
    live_stream_seconds: float = float(_get("GRAMPOOL_LIVE_STREAM_SECONDS")
                                       or ("240" if _flag("GRAMPOOL_SERVERLESS", ON_VERCEL) else "0"))
    # The visitor's own address comes from X-Forwarded-For when the site runs behind a proxy that sets it
    # (Vercel always does and overwrites what the browser sent). Rate limits then count each visitor separately.
    trust_proxy: bool = _flag("GRAMPOOL_TRUST_PROXY", ON_VERCEL)

    # Maps and places
    google_maps_key: str = _get("GOOGLE_MAPS_API_KEY")          # browser key (restrict it to your domain)
    google_geocoding_key: str = _get("GOOGLE_GEOCODING_API_KEY") or _get("GOOGLE_MAPS_API_KEY")
    nominatim_url: str = _get("NOMINATIM_URL", "https://nominatim.openstreetmap.org").rstrip("/")
    geo_contact: str = _get("GEO_CONTACT_EMAIL", "")        # the team's own address; never a made-up default
    geo_lookups: bool = _flag("GRAMPOOL_GEO_LOOKUPS", True)

    # Voice (Sarvam AI)
    sarvam_api_key: str = _get("SARVAM_API_KEY")
    sarvam_stt_model: str = _get("SARVAM_STT_MODEL", "saaras:v4")
    sarvam_stt_mode: str = _get("SARVAM_STT_MODE", "transcribe")
    sarvam_tts_model: str = _get("SARVAM_TTS_MODEL", "bulbul:v4-flash")
    sarvam_tts_speaker: str = _get("SARVAM_TTS_SPEAKER", "")

    # SMS and phone calls (spoken, or missed)
    sms_provider: str = _get("SMS_PROVIDER", "console").lower()  # console | twilio
    twilio_sid: str = _get("TWILIO_ACCOUNT_SID")
    twilio_token: str = _get("TWILIO_AUTH_TOKEN")
    twilio_from: str = _get("TWILIO_FROM")

    # Optional language model for the agents' complaint reading and wording
    gemini_api_key: str = _get("GEMINI_API_KEY") or _get("GOOGLE_API_KEY")
    gemini_model: str = _get("GEMINI_MODEL", "gemini-2.5-flash")
    groq_api_key: str = _get("GROQ_API_KEY")
    groq_model: str = _get("GROQ_MODEL", "llama-3.3-70b-versatile")
    llm_timeout: float = float(_get("LLM_TIMEOUT", "8") or 8)

    # Free outside services (admin -> Integrations shows each one live). Every one is optional: when it is slow or
    # down the site carries on without it.
    external_apis: bool = _flag("GRAMPOOL_EXTERNAL_APIS", True)       # 0 = never call any outside service
    open_meteo_url: str = _get("OPEN_METEO_URL", "https://api.open-meteo.com").rstrip("/")
    osrm_url: str = _get("OSRM_URL", "https://router.project-osrm.org").rstrip("/")
    pincode_url: str = _get("PINCODE_API_URL", "https://api.postalpincode.in").rstrip("/")
    ifsc_url: str = _get("IFSC_API_URL", "https://ifsc.razorpay.com").rstrip("/")
    off_url: str = _get("OPEN_FOOD_FACTS_URL", "https://world.openfoodfacts.org").rstrip("/")
    mymemory_url: str = _get("MYMEMORY_URL", "https://api.mymemory.translated.net").rstrip("/")
    mymemory_email: str = _get("MYMEMORY_EMAIL")                      # raises MyMemory's free daily limit
    rain_allowance_pct: int = int(_get("GRAMPOOL_RAIN_ALLOWANCE_PCT", "15") or 15)   # extra travel time when rain is likely

    # Bot check before a sign-in code is sent (Cloudflare Turnstile, free). Both keys or neither.
    turnstile_site_key: str = _get("TURNSTILE_SITE_KEY")
    turnstile_secret: str = _get("TURNSTILE_SECRET_KEY")
    turnstile_fail_open: bool = _flag("TURNSTILE_FAIL_OPEN", True)   # if Cloudflare cannot be reached, still send

    # Spoken calls for keypad phones: "say" reads the message aloud in the person's language, "missed" only rings
    twilio_call_mode: str = _get("TWILIO_CALL_MODE", "say").lower()
    twilio_voice_kn: str = _get("TWILIO_VOICE_KN", "Google.kn-IN-Standard-A")
    twilio_voice_hi: str = _get("TWILIO_VOICE_HI", "Google.hi-IN-Standard-A")
    twilio_voice_en: str = _get("TWILIO_VOICE_EN", "Google.en-IN-Standard-A")

    # Security
    api_docs: bool = _flag("GRAMPOOL_API_DOCS", not PROD)            # /api/docs (off in production unless asked)
    cookie_secure: bool = _flag("SESSION_COOKIE_SECURE", PROD)        # HTTPS-only session cookie
    cookie_samesite: str = _get("SESSION_COOKIE_SAMESITE", "lax").lower()   # "none" only when screens and API differ
    rate_limit_per_min: int = int(_get("GRAMPOOL_RATE_LIMIT_PER_MIN", "600") or 600)   # per address, whole API
    auth_limit_per_min: int = int(_get("GRAMPOOL_AUTH_LIMIT_PER_MIN", "20") or 20)     # per address, sign-in
    otp_per_ip_15min: int = int(_get("GRAMPOOL_OTP_PER_IP_15MIN", "40") or 40)        # sign-in codes per address
    max_body_mb: float = float(_get("GRAMPOOL_MAX_BODY_MB", "8") or 8)               # largest upload (voice clips)
    sentry_dsn: str = _get("SENTRY_DSN")                              # optional error reports (sentry.io free plan)

    @property
    def db_kind(self) -> str:
        return "postgres" if self.database_url.startswith("postgresql") else "sqlite"

    def check(self) -> list[str]:
        """Problems that must be fixed before the site takes real users."""
        out = []
        if self.production and not self.secret_key:
            out.append("SECRET_KEY is not set")
        if self.production and self.dev_otp:
            out.append("GRAMPOOL_DEV_OTP is on in production: sign-in codes would be shown on screen")
        if self.production and self.sms_provider == "console":
            out.append("SMS_PROVIDER=console in production: sign-in codes and delivery messages are not sent")
        if self.production and self.db_kind == "sqlite":
            out.append("DATABASE_URL is SQLite in production: use PostgreSQL")
        if bool(self.turnstile_site_key) != bool(self.turnstile_secret):
            out.append("Set both TURNSTILE_SITE_KEY and TURNSTILE_SECRET_KEY, or neither")
        if self.production and self.turnstile_secret.startswith(("1x0000", "2x0000", "3x0000")):
            out.append("TURNSTILE_SECRET_KEY is a Cloudflare test key: it lets every request through")
        if self.production and self.external_apis and not self.geo_contact:
            out.append("GEO_CONTACT_EMAIL is not set: OpenStreetMap's and Open Food Facts' rules ask callers for a contact")
        if self.production and not self.cookie_secure:
            out.append("SESSION_COOKIE_SECURE=0 in production: the sign-in cookie could travel without HTTPS")
        return out


settings = Settings()
if not settings.secret_key:          # production without a key: refuse to guess, but keep tests importable
    settings.secret_key = secrets.token_hex(32)
