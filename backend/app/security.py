"""Protections that sit in front of every request.

- Rate limits: per network address for the whole API (GRAMPOOL_RATE_LIMIT_PER_MIN), tighter for sign-in and the
  public payment and batch-check pages, and per account for lookups (`limit()`), so nobody can flood sign-in codes,
  guess payment links or use GramPool as a free proxy for outside services.
- Size limits: JSON bodies up to 1 MB, uploads (voice clips) up to GRAMPOOL_MAX_BODY_MB; chunked uploads refused.
- Headers: a strict Content-Security-Policy (only this site's own scripts; Google Maps and Cloudflare only when set
  up), HSTS in production, no framing, no sniffing, no caching of personal data, and a tight Permissions-Policy.
- Sessions: an HttpOnly, SameSite cookie scoped to /api (JavaScript never sees the session token); requests that
  change something with that cookie must carry the app's own header, which a page on another site cannot send.
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque

from fastapi import HTTPException, Response

from app.config import settings

COOKIE = "gp_session"
CLIENT_HEADER = "x-grampool-client"
UNSAFE = frozenset({"POST", "PUT", "PATCH", "DELETE"})


# ------------------------------------------------------------------------------------------------ rate limits
class _Windows:
    """Sliding windows in memory (one process; the worker lease keeps GramPool to one process per site)."""

    def __init__(self) -> None:
        self.hits: dict[str, deque] = {}
        self.lock = threading.Lock()
        self.swept = time.time()

    def hit(self, key: str, n: int, window: float) -> float:
        """Count a hit; returns 0 if allowed, else the seconds until the next hit is allowed."""
        t = time.time()
        with self.lock:
            if t - self.swept > 300:
                self.hits = {k: q for k, q in self.hits.items() if q and q[-1] > t - 3600}
                self.swept = t
            q = self.hits.setdefault(key, deque())
            while q and q[0] <= t - window:
                q.popleft()
            if len(q) >= n:
                return max(0.5, window - (t - q[0]))
            q.append(t)
            return 0.0

    def clear(self) -> None:
        with self.lock:
            self.hits.clear()


windows = _Windows()


def limit(key: str, n: int, window: float) -> None:
    """Raise 429 when `key` has been used more than `n` times in `window` seconds."""
    wait = windows.hit(key, n, window)
    if wait:
        raise HTTPException(429, "Too many requests. Please wait a moment and try again.",
                            headers={"Retry-After": str(int(wait) + 1)})


def _header(scope, name: bytes) -> str:
    for k, v in scope.get("headers", []):
        if k == name:
            return v.decode("latin-1")
    return ""


def client_ip(scope) -> str:
    """The visitor's address. Behind a trusted proxy (Vercel sets X-Forwarded-For and overwrites any value the
    browser sent) it is the first address in that header; otherwise the connection's own address."""
    if settings.trust_proxy:
        ip = _header(scope, b"x-forwarded-for").split(",")[0].strip()
        if ip:
            return ip
    c = scope.get("client")
    return c[0] if c else "?"


def is_https(scope) -> bool:
    if scope.get("scheme") == "https":
        return True
    return settings.trust_proxy and _header(scope, b"x-forwarded-proto").split(",")[0].strip() == "https"


_client_ip = client_ip


# (path prefix, requests per minute per address); the first match wins
def _path_limits() -> tuple:
    a = settings.auth_limit_per_min
    return (("/api/auth/", a), ("/api/pay/", max(30, a)), ("/api/check/", max(60, a)), ("/api/speech/", max(30, a)))
_EXEMPT = ("/api/health", "/api/live")


class Guard:
    """ASGI middleware: rate limits, body size limits and security headers for every HTTP request."""

    def __init__(self, app_) -> None:
        self.app = app_

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path: str = scope.get("path", "")
        method: str = scope.get("method", "GET")
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}

        if path.startswith("/api/") and not path.startswith(_EXEMPT):
            ip = _client_ip(scope)
            per = next((n for p, n in _path_limits() if path.startswith(p)), None)
            wait = windows.hit(f"ip:{ip}", settings.rate_limit_per_min, 60)
            if not wait and per and method in UNSAFE | {"GET"}:
                wait = windows.hit(f"ip:{ip}:{path.split('/')[2]}", per, 60)
            if wait:
                await _json(send, 429, {"detail": "Too many requests. Please wait a moment and try again."},
                            [(b"retry-after", str(int(wait) + 1).encode())])
                return
            if method in UNSAFE:
                if "chunked" in headers.get("transfer-encoding", "").lower():
                    await _json(send, 411, {"detail": "Send the length of the request (chunked uploads are not accepted)"})
                    return
                size = headers.get("content-length", "0")
                ctype = headers.get("content-type", "")
                cap = settings.max_body_mb * 1024 * 1024 if ctype.startswith("multipart/") else 1024 * 1024
                if not size.isdigit() or int(size) > cap:
                    await _json(send, 413, {"detail": "This request is too large"})
                    return

        https = is_https(scope)          # behind Render/Railway: --proxy-headers; on Vercel: X-Forwarded-Proto

        async def _send(message):
            if message["type"] == "http.response.start":
                h = message.setdefault("headers", [])
                h += security_headers(path, https)
            await send(message)

        await self.app(scope, receive, _send)


async def _json(send, status: int, body: dict, extra: list | None = None) -> None:
    data = json.dumps(body).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(data)).encode()),
                            *(extra or []), *security_headers("/api/")]})
    await send({"type": "http.response.body", "body": data})


# ------------------------------------------------------------------------------------------------ headers
def content_security_policy(https: bool = False) -> str:
    from app.integrations import turnstile
    maps = bool(settings.google_maps_key)
    ts = turnstile.enabled()
    g = ["https://*.googleapis.com", "https://*.gstatic.com", "https://*.google.com", "https://*.googleusercontent.com"]
    script = ["'self'"] + (["https://maps.googleapis.com", "https://maps.gstatic.com", "'unsafe-eval'", "blob:"] if maps else []) \
        + (["https://challenges.cloudflare.com"] if ts else [])
    style = ["'self'", "'unsafe-inline'"] + (["https://fonts.googleapis.com"] if maps else [])
    img = ["'self'", "data:", "blob:", "https://tile.openstreetmap.org", "https://*.tile.openstreetmap.org",
           "https://images.openfoodfacts.org", "https://static.openfoodfacts.org"] + (g if maps else [])
    font = ["'self'", "data:"] + (["https://fonts.gstatic.com"] if maps else [])
    connect = ["'self'"] + (g if maps else [])
    frame = (["https://*.google.com"] if maps else []) + (["https://challenges.cloudflare.com"] if ts else [])
    parts = [
        "default-src 'self'", f"script-src {' '.join(script)}", f"style-src {' '.join(style)}", f"img-src {' '.join(img)}",
        f"font-src {' '.join(font)}", f"connect-src {' '.join(connect)}", f"frame-src {' '.join(frame) or chr(39) + 'none' + chr(39)}",
        "media-src 'self' data: blob:", f"worker-src 'self'{' blob:' if maps else ''}", "manifest-src 'self'",
        "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'",
    ]
    if settings.production and https:
        parts.append("upgrade-insecure-requests")
    return "; ".join(parts)


_csp_cache: dict[str, str] = {}
# FastAPI's API explorer (/api/docs, development only unless GRAMPOOL_API_DOCS=1) loads Swagger UI from jsDelivr
_DOCS_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
             "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
             "object-src 'none'; frame-ancestors 'none'")


def security_headers(path: str, https: bool = False) -> list[tuple[bytes, bytes]]:
    key = "https" if https else "http"
    if key not in _csp_cache:
        _csp_cache[key] = content_security_policy(https)
    h = [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"strict-origin-when-cross-origin"),
         (b"x-frame-options", b"DENY"), (b"cross-origin-opener-policy", b"same-origin"),
         (b"x-permitted-cross-domain-policies", b"none"),
         (b"permissions-policy", b"geolocation=(self), microphone=(self), camera=(self), payment=(), usb=(), "
                                 b"interest-cohort=()"),
         (b"content-security-policy", (_DOCS_CSP if path == "/api/docs" else _csp_cache[key]).encode())]
    if settings.production and https:                   # browsers ignore HSTS over plain HTTP anyway
        h.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
    if path.startswith("/api/"):
        h.append((b"cache-control", b"no-store"))
    elif path.startswith("/assets/"):
        h.append((b"cache-control", b"public, max-age=31536000, immutable"))
    return h


def reset_csp() -> None:
    _csp_cache.clear()


# ------------------------------------------------------------------------------------------------ session cookie
def set_session_cookie(response: Response, token: str, days: int) -> None:
    samesite = settings.cookie_samesite if settings.cookie_samesite in ("lax", "strict", "none") else "lax"
    response.set_cookie(COOKIE, token, max_age=days * 86400, path="/api", httponly=True,
                        secure=settings.cookie_secure or samesite == "none", samesite=samesite)


def clear_session_cookie(response: Response) -> None:
    samesite = settings.cookie_samesite if settings.cookie_samesite in ("lax", "strict", "none") else "lax"
    response.delete_cookie(COOKIE, path="/api", httponly=True, secure=settings.cookie_secure or samesite == "none",
                           samesite=samesite)
