"""Admin-editable settings (group radius, threshold, truck minimum...). Defaults live in core/rules.py."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core import rules as R
from app.models import Setting

LIMITS = {
    "group_radius_m": (100, 20000), "group_threshold_rs": (1000, 500000), "group_max_houses": (2, 500),
    "truck_min_kg": (100, 20000), "pool_days": (3, 60), "speed_kmh": (5, 80), "minutes_per_house": (0, 30),
}


def get(db: Session) -> dict:
    row = db.get(Setting, "rules")
    out = dict(R.GROUP_DEFAULTS)
    if row and isinstance(row.value, dict):
        out.update({k: v for k, v in row.value.items() if k in out})
    return out


def update(db: Session, changes: dict) -> dict:
    cur = get(db)
    for k, v in changes.items():
        if k not in LIMITS:
            raise ValueError(f"Unknown setting: {k}")
        lo, hi = LIMITS[k]
        try:
            num = float(v)
        except (TypeError, ValueError):
            raise ValueError(f"{k} must be a number") from None
        if not (lo <= num <= hi):
            raise ValueError(f"{k} must be between {lo:,} and {hi:,}")
        cur[k] = int(num) if float(num).is_integer() else num
    row = db.get(Setting, "rules")
    if row is None:
        db.add(Setting(key="rules", value=cur))
    else:
        row.value = dict(cur)
    db.flush()
    return cur
