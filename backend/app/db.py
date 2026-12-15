"""Database: SQLAlchemy 2.0 (sync). SQLite on a laptop, PostgreSQL in production (DATABASE_URL).

Endpoints commit explicitly. Live events queued on a session are published only after its commit, so screens never
see a change that was rolled back.
"""
from __future__ import annotations

import secrets
import string
from datetime import datetime, timezone

from sqlalchemy import String, create_engine, event, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

_sqlite = settings.db_kind == "sqlite"
_pooler = "-pooler." in settings.database_url      # Neon's PgBouncer: no server-side prepared statements
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_recycle=280 if not _sqlite else -1,       # managed Postgres closes idle connections (Neon after 5 minutes)
    connect_args={"check_same_thread": False, "timeout": 30} if _sqlite
    else ({"prepare_threshold": None} if _pooler else {}),
)

if _sqlite:
    @event.listens_for(engine, "connect")
    def _pragmas(dbapi_conn, _):  # pragma: no cover - driver detail
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=30000")
        cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=True, expire_on_commit=False)


@event.listens_for(Session, "before_flush")
def _fit_text(session: Session, _ctx, _instances) -> None:
    """PostgreSQL refuses text longer than a column; SQLite does not. Trim free text (reasons, notes, place names,
    provider errors) to its column on every database, so a long value never fails a write in production."""
    for obj in [*session.new, *session.dirty]:
        mapper = inspect(obj).mapper
        for col in mapper.columns:
            if col.primary_key or col.unique or not isinstance(col.type, String) or not col.type.length:
                continue
            key = mapper.get_property_by_column(col).key
            v = obj.__dict__.get(key)
            if isinstance(v, str) and len(v) > col.type.length:
                setattr(obj, key, v[: col.type.length - 1] + "…")


class Base(DeclarativeBase):
    pass


def now() -> datetime:
    """UTC, without tzinfo (portable across SQLite and PostgreSQL)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


_ALPHA = "".join(c for c in string.ascii_uppercase + string.digits if c not in "O0I1")


def new_id(prefix: str, n: int = 8) -> str:
    return f"{prefix}_{''.join(secrets.choice(_ALPHA) for _ in range(n))}"


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        if db.in_transaction():
            db.rollback()
        db.close()


def emit(db: Session, topic: str, data: dict, audience: list[str]) -> None:
    """Queue a live event; it is published after the session commits. On serverless hosting it is also saved with the
    same commit, so the other running copies of the site can pass it on (see services/live.relay_now)."""
    db.info.setdefault("events", []).append({"topic": topic, "data": data, "audience": audience})
    if settings.serverless:
        from app.services.live import outbox_row
        db.add(outbox_row(topic, data, audience))


@event.listens_for(Session, "after_commit")
def _publish(session: Session) -> None:
    events = session.info.pop("events", None)
    if events:
        from app.services.live import broker
        for e in events:
            broker.publish(e["topic"], e["data"], e["audience"])


@event.listens_for(Session, "after_rollback")
def _drop(session: Session) -> None:
    session.info.pop("events", None)


def next_number(db: Session, name: str) -> int:
    """Human-friendly sequence numbers (runs, bags) that survive restarts."""
    from app.models import Counter
    row = db.execute(select(Counter).where(Counter.name == name).with_for_update()).scalar_one_or_none()
    if row is None:
        row = Counter(name=name, value=0)
        db.add(row)
    row.value += 1
    db.flush()
    return row.value


STARTUP_LOCK = 724300      # PostgreSQL advisory lock: one starting server sets up the database at a time


def init_db() -> None:
    from app import models  # noqa: F401  (registers the tables)
    with engine.begin() as conn:
        if not _sqlite:      # several serverless instances can start at once on a new database
            conn.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": STARTUP_LOCK})
        Base.metadata.create_all(conn)
