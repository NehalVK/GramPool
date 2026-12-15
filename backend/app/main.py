"""GramPool API and website.

    uvicorn app.main:app --port 8000

Serves the API under /api and, when frontend/dist exists (npm run build), the website itself, so one process is the
whole site. On first start it creates the tables, loads the catalogue and (optionally) sample sellers.
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app import security
from app.api import admin, common, errors, hub, integrations, seller, shop
from app.config import settings
from app.db import STARTUP_LOCK, SessionLocal, init_db
from app.seed import bootstrap

VERSION = "4.0.0"
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("grampool")


def _sentry() -> None:
    """Optional error reports (SENTRY_DSN, sentry.io free plan). No personal data is sent."""
    if not settings.sentry_dsn:
        return
    try:
        import sentry_sdk
        sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.env, release=f"grampool@{VERSION}",
                        send_default_pii=False, traces_sample_rate=0.0)
        log.info("Error reports go to Sentry")
    except Exception as ex:  # noqa: BLE001 - monitoring must never stop the site
        log.warning("Sentry is not available: %s", ex)


def startup() -> None:
    if settings.production and not os.getenv("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY must be set in production")
    for w in settings.check():
        log.warning("Check before go-live: %s", w)
    _sentry()
    init_db()
    with SessionLocal() as db:
        if settings.db_kind == "postgres":   # held until the commit: a second instance waits, then finds it done
            db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": STARTUP_LOCK + 1})
        out = bootstrap(db)
        db.commit()
    log.info("Ready: %s", out)


@asynccontextmanager
async def lifespan(_: FastAPI):
    startup()
    from app import worker
    w = worker.start()
    yield
    if w:
        w.stop.set()


app = FastAPI(title="GramPool", version=VERSION, lifespan=lifespan,
              docs_url="/api/docs" if settings.api_docs else None, redoc_url=None,
              openapi_url="/api/openapi.json" if settings.api_docs else None)

app.add_middleware(errors.CatchAll)
app.add_middleware(errors.FiniteJSON)
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_credentials=settings.cookie_samesite == "none",
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Content-Type", "Authorization", "X-GramPool-Client"])
if settings.serverless:
    class ServerlessRounds:
        """Serverless: after a screen refreshes its data, run the background round if nothing ran for a while
        (a screen with its live stream open runs it every few seconds; this covers screens without one)."""

        def __init__(self, app_) -> None:
            self.app = app_

        async def __call__(self, scope, receive, send):
            await self.app(scope, receive, send)
            path = scope.get("path", "") if scope["type"] == "http" else ""
            if scope["type"] == "http" and scope.get("method") == "GET" and path.startswith("/api/") \
                    and not path.startswith(("/api/live", "/api/health")):
                import anyio

                from app import worker
                await anyio.to_thread.run_sync(worker.round_now, 12.0)

    app.add_middleware(ServerlessRounds)
app.add_middleware(security.Guard)          # outermost: rate limits, size limits, security headers
errors.register(app)

for r in (common.router, integrations.router, shop.router, seller.router, hub.router, admin.router):
    app.include_router(r)

DIST = Path(settings.frontend_dist)
_NO_CACHE = {"Cache-Control": "no-cache"}
if (DIST / "index.html").exists():
    if (DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/") or path == "api":
            return JSONResponse({"detail": "Not found"}, status_code=404)
        f = (DIST / path).resolve()
        if path and f.is_file() and DIST.resolve() in f.parents:
            return FileResponse(f, headers=_NO_CACHE if f.name in ("sw.js", "manifest.webmanifest") else None)
        return FileResponse(DIST / "index.html", headers=_NO_CACHE)
