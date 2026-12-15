"""Every error the API returns is JSON {"detail": "..."} that the screens can show.

Known refusals (a wrong code, an empty cart, an unknown ID) are mapped to 4xx by the handlers below. Anything else
is caught by CatchAll, logged once with its traceback, and returned as a short readable 500 that never includes
internal details. This middleware sits inside CORS, so a frontend on another origin can still read the message.
"""
from __future__ import annotations

import json
import logging
import time
import traceback

from starlette.responses import JSONResponse


log = logging.getLogger("grampool.api")
ERRORS: list[dict] = []


def _report(ex: Exception) -> None:
    """Send the error to Sentry when SENTRY_DSN is set (no personal data: send_default_pii is off)."""
    try:
        import sentry_sdk
        if getattr(sentry_sdk, "is_initialized", lambda: False)():
            sentry_sdk.capture_exception(ex)
    except Exception:  # noqa: BLE001 - reporting must never fail a request
        pass


class CatchAll:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def _send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, _send)
        except Exception as ex:  # noqa: BLE001
            where = f"{scope.get('method', '')} {scope.get('path', '')}"
            msg = f"{type(ex).__name__}: {ex}"
            ERRORS.append({"ts": time.time(), "where": where, "error": msg[:400]})
            del ERRORS[:-50]
            log.error("%s failed: %s\n%s", where, msg,
                      "".join(traceback.format_exception(type(ex), ex, ex.__traceback__)).rstrip())
            _report(ex)
            if started:
                return          # the response was already streaming; nothing more can be sent
            body = {"detail": "Something went wrong on our side. Please try again.", "server_error": True}
            await JSONResponse(body, status_code=500)(scope, receive, send)


class _NonFinite(ValueError):
    pass


def _reject(name: str):
    raise _NonFinite(name)


class FiniteJSON:
    """Refuse JSON bodies that carry Infinity or NaN.

    Python's json module accepts these words and FastAPI passes them on as floats, where they turn a price into
    a server error or a capacity into infinity. No screen ever sends them, so the API answers 400 before any rule
    runs. Other bodies, and malformed JSON (which FastAPI reports itself), go through unchanged.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") not in ("POST", "PUT", "PATCH"):
            await self.app(scope, receive, send)
            return
        ctype = next((v for k, v in scope.get("headers") or [] if k == b"content-type"), b"")
        if b"json" not in ctype:
            await self.app(scope, receive, send)
            return
        chunks, more = [], True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                break
            chunks.append(message.get("body", b""))
            more = message.get("more_body", False)
        body = b"".join(chunks)
        try:
            json.loads(body or b"null", parse_constant=_reject)
        except _NonFinite as ex:
            await JSONResponse({"detail": f"Numbers must be ordinary amounts: {ex} is not accepted"},
                               status_code=400)(scope, receive, send)
            return
        except ValueError:
            pass
        replayed = False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


def register(app) -> None:
    """Domain refusals become 4xx JSON with a message the screens show as it is."""
    from fastapi import Request
    from fastapi.exceptions import RequestValidationError

    from app.services.auth import AuthError
    from app.services.escrow import EscrowError
    from app.services.geo import GeoError
    from app.services.orders import OrderError
    from app.services.runs import RunError
    from app.services.sellers import SellerError

    @app.exception_handler(AuthError)
    async def _auth(_: Request, ex: AuthError):
        return JSONResponse({"detail": str(ex), "code": ex.code, **ex.data}, status_code=ex.status)

    for cls in (OrderError, RunError, SellerError):
        @app.exception_handler(cls)
        async def _domain(_: Request, ex):
            return JSONResponse({"detail": str(ex)}, status_code=getattr(ex, "status", 400))

    @app.exception_handler(GeoError)
    async def _geo(_: Request, ex: GeoError):
        return JSONResponse({"detail": str(ex)}, status_code=400)

    @app.exception_handler(EscrowError)
    async def _escrow(_: Request, ex: EscrowError):
        return JSONResponse({"detail": str(ex)}, status_code=409)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, ex: RequestValidationError):
        first = (ex.errors() or [{}])[0]
        field = ".".join(str(x) for x in first.get("loc", [])[1:]) or "request"
        return JSONResponse({"detail": f"Please check {field}: {first.get('msg', 'invalid value')}",
                             "errors": [{"loc": e.get("loc"), "msg": e.get("msg")} for e in ex.errors()[:10]]},
                            status_code=422)
