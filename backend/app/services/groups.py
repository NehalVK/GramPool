"""Dynamic groups: nearby houses with paid orders are grouped until their paid value reaches the threshold.

No fixed lanes and no fixed number of houses. Houses are allocated the way they pay: for each hub, every time an
order is paid or withdrawn, the waiting houses (paid orders not yet on a truck) are taken in the order they paid, and
1. each house joins the nearest group that is still filling, if that group's centre is within the group radius and the
   group stays compact with it; otherwise it starts a new group;
2. a group whose paid value (at today's "now" price) reaches the threshold is READY for door-to-door delivery and
   takes no more houses: the next houses nearby start the next group. A newly paid house never moves anyone else;
3. groups still filling merge with a near group that is also filling, when the result stays within the radius;
4. when a truck goes, a filling group right next to a ready one rides along (see runs.plan).
Group labels stay the same while their houses mostly stay the same, so the admin map can show houses moving in.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog import service as cat
from app.db import emit
from app.models import Household, Hub, Order, OrderLine
from app.pricing import openbook as ob
from app.services import settings as gs
from app.services.geo import distance_m


@dataclass
class House:
    id: str
    lat: float
    lng: float
    value_paise: int
    kg: float
    since: str
    orders: list[str] = field(default_factory=list)


@dataclass
class Group:
    id: str
    houses: list[House]
    lat: float = 0.0
    lng: float = 0.0
    value_paise: int = 0
    kg: float = 0.0
    ready: bool = False
    spread_m: float = 0.0

    def finish(self, threshold_paise: int) -> "Group":
        n = len(self.houses)
        self.lat = sum(h.lat for h in self.houses) / n
        self.lng = sum(h.lng for h in self.houses) / n
        self.value_paise = sum(h.value_paise for h in self.houses)
        self.kg = round(sum(h.kg for h in self.houses), 2)
        self.ready = self.value_paise >= threshold_paise
        self.spread_m = max((distance_m(self.lat, self.lng, h.lat, h.lng) for h in self.houses), default=0.0)
        return self


# ------------------------------------------------------------------------------------------------ the algorithm
class _Filling:
    """A group while houses are being allocated to it: running centre and value."""

    def __init__(self, first: House):
        self.houses = [first]
        self.slat, self.slng, self.value = first.lat, first.lng, first.value_paise

    @property
    def centre(self) -> tuple[float, float]:
        return self.slat / len(self.houses), self.slng / len(self.houses)

    def spread_with(self, h: House) -> float:
        n = len(self.houses) + 1
        lat, lng = (self.slat + h.lat) / n, (self.slng + h.lng) / n
        return max(distance_m(lat, lng, o.lat, o.lng) for o in [*self.houses, h])

    def add(self, h: House) -> None:
        self.houses.append(h)
        self.slat += h.lat
        self.slng += h.lng
        self.value += h.value_paise


def cluster(houses: list[House], radius_m: float, threshold_paise: int, max_houses: int) -> list[Group]:
    houses = sorted(houses, key=lambda h: (h.since, h.id))          # in the order they paid
    if not houses:
        return []
    alive: list[_Filling] = []                                       # groups still taking houses
    done: list[list[House]] = []
    for h in houses:
        best = None
        for g in alive:
            lat, lng = g.centre
            d = distance_m(h.lat, h.lng, lat, lng)
            if d <= radius_m and (best is None or d < best[0]) and g.spread_with(h) <= radius_m:
                best = (d, g)
        if best is None:
            g = _Filling(h)
            if g.value >= threshold_paise or max_houses <= 1:
                done.append(g.houses)                                # one big basket is a group on its own
            else:
                alive.append(g)
            continue
        g = best[1]
        g.add(h)
        if g.value >= threshold_paise or len(g.houses) >= max_houses:
            alive.remove(g)                                          # full: it takes no more houses
            done.append(g.houses)
    groups = [Group(id="", houses=hs).finish(threshold_paise) for hs in done + [g.houses for g in alive]]
    # merge groups still below the threshold with a near group that is also below it, while the result stays compact
    changed = True
    while changed:
        changed = False
        small = sorted((g for g in groups if not g.ready), key=lambda g: (-g.value_paise, g.houses[0].id))
        for g in small:
            best = None
            for o in groups:
                if o is g or o.ready or len(o.houses) + len(g.houses) > max_houses:
                    continue
                dist = distance_m(g.lat, g.lng, o.lat, o.lng)
                if dist > radius_m:
                    continue
                trial = Group(id="", houses=o.houses + g.houses).finish(threshold_paise)
                if trial.spread_m <= radius_m and (best is None or dist < best[0]):
                    best = (dist, o, trial)
            if best:
                _, o, trial = best
                groups.remove(o)
                groups.remove(g)
                groups.append(trial)
                changed = True
                break
    return sorted(groups, key=lambda g: (not g.ready, -g.value_paise, g.houses[0].id))


# ------------------------------------------------------------------------------------------------ labels and diffs
_lock = threading.Lock()
_labels: dict[str, dict[str, frozenset]] = {}
_counter: dict[str, int] = {}
_last: dict[str, dict[str, str]] = {}


def _label(hub_id: str, groups: list[Group]) -> None:
    with _lock:
        old = dict(_labels.get(hub_id, {}))
        used: set[str] = set()
        pairs = []
        for i, g in enumerate(groups):
            ids = frozenset(h.id for h in g.houses)
            for label, members in old.items():
                overlap = len(ids & members)
                if overlap:
                    pairs.append((overlap / len(ids | members), i, label))
        for _, i, label in sorted(pairs, key=lambda p: (-p[0], p[1], p[2])):
            if groups[i].id or label in used:
                continue
            groups[i].id = label
            used.add(label)
        for g in groups:
            if not g.id:
                _counter[hub_id] = _counter.get(hub_id, 0) + 1
                g.id = f"G{_counter[hub_id]}"
        _labels[hub_id] = {g.id: frozenset(h.id for h in g.houses) for g in groups}


# ------------------------------------------------------------------------------------------------ from the database
def waiting_orders(db: Session, hub_id: str) -> list[Order]:
    return list(db.scalars(select(Order).where(Order.hub_id == hub_id, Order.state == "paid")))


def hub_kg(db: Session, hub_id: str) -> float:
    return round(sum(o.kg for o in waiting_orders(db, hub_id)), 2)


def compute(db: Session, hub_id: str) -> dict:
    rules = gs.get(db)
    st = cat.state(db)
    orders = waiting_orders(db, hub_id)
    kg = round(sum(o.kg for o in orders), 2)
    price: dict[str, int] = {}
    by_house: dict[str, House] = {}
    if orders:
        lines = db.scalars(select(OrderLine).where(OrderLine.order_id.in_([o.id for o in orders])))
        line_map: dict[str, list[OrderLine]] = {}
        for ln in lines:
            line_map.setdefault(ln.order_id, []).append(ln)
        homes = {h.id: h for h in db.scalars(select(Household).where(
            Household.id.in_({o.household_id for o in orders})))}
        for o in orders:
            hh = homes.get(o.household_id)
            if hh is None:
                continue
            value = 0
            for ln in line_map.get(o.id, []):
                if ln.sku_id not in price:
                    price[ln.sku_id] = cat.now_price(st, ln.sku_id, kg) or ln.ceiling_paise // 100
                value += price[ln.sku_id] * 100 * ln.qty
            h = by_house.get(hh.id)
            if h is None:
                h = by_house[hh.id] = House(hh.id, hh.lat, hh.lng, 0, 0.0, (o.paid_at.isoformat() if o.paid_at else ""))
            h.value_paise += value
            h.kg += o.kg
            h.orders.append(o.id)
    threshold = int(rules["group_threshold_rs"]) * 100
    groups = cluster(list(by_house.values()), float(rules["group_radius_m"]), threshold, int(rules["group_max_houses"]))
    _label(hub_id, groups)
    ready = [g for g in groups if g.ready]
    return {"hub_id": hub_id, "kg": kg, "tier": ob.price_tier(kg), "rules": rules, "groups": groups,
            "ready_kg": round(sum(g.kg for g in ready), 2), "ready_count": len(ready),
            "house_group": {h.id: g.id for g in groups for h in g.houses}}


def group_view(g: Group, threshold_paise: int, radius_m: float) -> dict:
    return {"id": g.id, "lat": round(g.lat, 6), "lng": round(g.lng, 6), "houses": len(g.houses),
            "house_ids": [h.id for h in g.houses], "value_rs": g.value_paise / 100, "kg": g.kg,
            "threshold_rs": threshold_paise / 100, "pct": min(100, round(100 * g.value_paise / max(threshold_paise, 1))),
            "missing_rs": max(0, (threshold_paise - g.value_paise) / 100), "ready": g.ready,
            "radius_m": max(radius_m / 4, round(g.spread_m)), "spread_m": round(g.spread_m)}


def refresh(db: Session, hub_id: str | None) -> dict | None:
    """Recompute a hub's groups and send the admin and the hub a live event for every house that moved."""
    if not hub_id:
        return None
    res = compute(db, hub_id)
    new_map = res["house_group"]
    with _lock:
        prev = _last.get(hub_id, {})
        _last[hub_id] = dict(new_map)
    th = int(res["rules"]["group_threshold_rs"]) * 100
    views = {g.id: group_view(g, th, float(res["rules"]["group_radius_m"])) for g in res["groups"]}
    moves = []
    for hid, gid in new_map.items():
        if prev.get(hid) != gid:
            moves.append({"house": hid, "from": prev.get(hid), "to": gid, "group": views[gid]})
    for hid, gid in prev.items():
        if hid not in new_map:
            moves.append({"house": hid, "from": gid, "to": None})
    if moves:
        moves = moves[:200]
        homes = {h.id: h for h in db.scalars(select(Household).where(Household.id.in_([m["house"] for m in moves])))}
        for m in moves:
            h = homes.get(m["house"])
            m["name"], m["place"] = (h.name, h.place_name) if h else ("", "")
            if h:
                m["lat"], m["lng"] = h.lat, h.lng
        emit(db, "groups", {"hub_id": hub_id, "moves": moves, "kg": res["kg"], "ready_kg": res["ready_kg"]},
             ["admin", f"hub:{hub_id}"])
    return res


def for_household(db: Session, hh: Household) -> dict | None:
    """The group a house is in right now, as its own Home shows it."""
    if not hh.hub_id:
        return None
    res = compute(db, hh.hub_id)
    gid = res["house_group"].get(hh.id)
    th = int(res["rules"]["group_threshold_rs"]) * 100
    if not gid:
        return {"in_group": False, "threshold_rs": th / 100, "hub_kg": res["kg"], "truck_min_kg":
                res["rules"]["truck_min_kg"], "ready_kg": res["ready_kg"]}
    g = next(g for g in res["groups"] if g.id == gid)
    v = group_view(g, th, float(res["rules"]["group_radius_m"]))
    v.pop("house_ids", None)
    v.update({"in_group": True, "hub_kg": res["kg"], "truck_min_kg": res["rules"]["truck_min_kg"],
              "ready_kg": res["ready_kg"]})
    return v


def hubs_with_waiting(db: Session) -> list[str]:
    return [h for h in db.scalars(select(Hub.id).where(Hub.active.is_(True)))]
