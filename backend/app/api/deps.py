"""Who is asking: the signed-in user (session cookie from the website, or an Authorization header from other
clients), and the role checks every route uses."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.security import CLIENT_HEADER, COOKIE, UNSAFE
from app.services import auth


def token_of(request: Request) -> tuple[str, str]:
    """(token, where it came from): "header" for API clients, "cookie" for the website, ("", "") for nobody."""
    h = request.headers.get("authorization", "")
    if h.lower().startswith("bearer ") and h[7:].strip():
        return h[7:].strip(), "header"
    c = request.cookies.get(COOKIE, "")
    return (c, "cookie") if c else ("", "")


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token, source = token_of(request)
    # A page on another site can make a browser send our cookie, but it cannot add our header.
    if source == "cookie" and request.method in UNSAFE and request.headers.get(CLIENT_HEADER) != "web":
        raise HTTPException(403, "This request did not come from the GramPool app")
    user = auth.user_for_token(db, token)
    if user is None:
        raise HTTPException(401, "Please sign in again")
    return user


def role(*roles: str):
    def check(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "This page is not for your account")
        return user
    return check


def lang_of(request: Request, user: User | None = None) -> str:
    q = request.query_params.get("lang")
    if q in ("en", "kn", "hi"):
        return q
    return user.language if user and user.language in ("en", "kn", "hi") else "en"
