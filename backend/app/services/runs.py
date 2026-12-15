"""Truck runs: plan, confirm (freeze prices), receive goods, pack, load, drive, deliver.

A run carries READY groups only, nearest first, up to the truck's capacity, and leaves only with at least the truck
minimum of paid weight. Confirming a run is the freeze: one final price per item for everyone on the truck, the
difference from the ceiling goes back at once, purchase orders go to sellers, and each house gets a delivery code.
"""
from __future__ import annotations

import hmac
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog import service as cat
from app.core import rules as R
from app.core.money import d, r0
from app.db import emit, iso, new_id, next_number, now
from app.models import Bag, Household, Hub, Order, OrderLine, Payout, PurchaseOrder, Run, Seller, StockLot, Truck, User
from app.pricing import openbook as ob
from app.integrations import digipin
from app.services import escrow, groups, ledger, notify
from app.services.geo import distance_m

ROAD_FACTOR = 1.3      # roads are longer than straight lines


class RunError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ------------------------------------------------------------------------------------------------ planning
def _nearest_order(start: tuple[float, float], points: list, key) -> list:
    left, out, cur = list(points), [], start
    while left:
        nxt = min(left, key=lambda p: (distance_m(cur[0], cur[1], *key(p)), str(p)))
        out.append(nxt)
        left.remove(nxt)
        cur = key(nxt)
    return out


def build_route(db: Session, hub: Hub, chosen: list, rules: dict) -> dict:
    speed = float(rules["speed_kmh"]) * 1000 / 60          # metres per minute
    per_house = float(rules["minutes_per_house"])
    homes = {h.id: h for h in db.scalars(select(Household).where(
        Household.id.in_([x.id for g in chosen for x in g.houses])))} if chosen else {}
    ordered_groups = _nearest_order((hub.lat, hub.lng), chosen, lambda g: (g.lat, g.lng))
    path = [[hub.lat, hub.lng]]
    stops, offsets = [], {}
    cur, minutes, metres = (hub.lat, hub.lng), 0.0, 0.0
    for gi, g in enumerate(ordered_groups):
        houses = _nearest_order(cur, [homes[h.id] for h in g.houses if h.id in homes], lambda h: (h.lat, h.lng))
        first = None
        for hh in houses:
            leg = distance_m(cur[0], cur[1], hh.lat, hh.lng) * ROAD_FACTOR
            metres += leg
            minutes += leg / speed
            offsets[hh.id] = round(minutes, 1)
            first = first if first is not None else round(minutes, 1)
            minutes += per_house
            cur = (hh.lat, hh.lng)
            path.append([round(hh.lat, 6), round(hh.lng, 6)])
        stops.append({"index": gi, "group_id": g.id, "lat": round(g.lat, 6), "lng": round(g.lng, 6),
                      "households": [h.id for h in houses], "arrive_min": first, "value_rs": g.value_paise / 100,
                      "kg": g.kg})
    back = distance_m(cur[0], cur[1], hub.lat, hub.lng) * ROAD_FACTOR
    metres += back
    minutes += back / speed
    path.append([hub.lat, hub.lng])
    return {"stops": stops, "path": path, "offsets": offsets, "distance_km": round(metres / 1000, 1),
            "minutes": round(minutes)}


def _truck_for(db: Session, hub_id: str, kg: float = 0) -> Truck | None:
    trucks = list(db.scalars(select(Truck).where(Truck.hub_id == hub_id, Truck.active.is_(True),
                                                 Truck.status == "idle").order_by(Truck.capacity_kg.desc())))
    fit = [t for t in trucks if t.capacity_kg >= kg]
    return (sorted(fit, key=lambda t: t.capacity_kg)[0] if fit else trucks[0]) if trucks else None


def riders(chosen: list, filling: list, radius_m: float, room_kg: float) -> list:
    """Groups still filling that lie within the group radius of a group already on the truck ride along: the truck
    passes those doors anyway. Nearest first, while there is room."""
    if not chosen:
        return []
    near = {g.id: min(distance_m(g.lat, g.lng, c.lat, c.lng) for c in chosen) for g in filling}
    out = []
    for g in sorted(filling, key=lambda g: (near[g.id], g.id)):
        if near[g.id] <= radius_m and g.kg <= room_kg:
            out.append(g)
            room_kg -= g.kg
    return out


def plan(db: Session, hub: Hub) -> dict:
    res = groups.compute(db, hub.id)
    rules = res["rules"]
    th = int(rules["group_threshold_rs"]) * 100
    truck = _truck_for(db, hub.id)
    capacity = truck.capacity_kg if truck else 0
    ready = [g for g in res["groups"] if g.ready]
    chosen, kg = [], 0.0
    for g in _nearest_order((hub.lat, hub.lng), ready, lambda g: (g.lat, g.lng)):
        if kg + g.kg <= capacity:
            chosen.append(g)
            kg += g.kg
    ride_along = riders(chosen, [g for g in res["groups"] if not g.ready], float(rules["group_radius_m"]), capacity - kg)
    chosen += ride_along
    kg = round(kg + sum(g.kg for g in ride_along), 2)
    route = build_route(db, hub, chosen, rules) if chosen else {"stops": [], "path": [], "distance_km": 0, "minutes": 0}
    reason = ""
    if not truck:
        reason = "no_truck"
    elif not ready:
        reason = "no_ready_group"
    elif kg < float(rules["truck_min_kg"]):
        reason = "below_minimum"
    return {
        "hub_id": hub.id, "ok": not reason, "reason": reason, "kg": kg, "min_kg": rules["truck_min_kg"],
        "capacity_kg": capacity, "truck": {"id": truck.id, "name": truck.name} if truck else None,
        "value_rs": sum(g.value_paise for g in chosen) / 100, "houses": sum(len(g.houses) for g in chosen),
        "groups": [groups.group_view(g, th, float(rules["group_radius_m"])) for g in res["groups"]],
        "chosen": [g.id for g in chosen], "ride_along": [g.id for g in ride_along], "stops": route["stops"],
        "path": route["path"],
        "distance_km": route["distance_km"], "minutes": route["minutes"], "waiting_kg": res["kg"],
        "tier": ob.price_tier(kg), "threshold_rs": int(rules["group_threshold_rs"]),
    }


# ------------------------------------------------------------------------------------------------ confirm (freeze)
def _prorata(demands: list[tuple[str, int]], supply: int) -> dict[str, int]:
    total = sum(q for _, q in demands)
    if supply >= total:
        return {k: q for k, q in demands}
    exact = {k: q * supply / total for k, q in demands}
    out = {k: int(v) for k, v in exact.items()}
    left = supply - sum(out.values())
    for k, _ in sorted(demands, key=lambda kq: (-(exact[kq[0]] - int(exact[kq[0]])), kq[0]))[:left]:
        out[k] += 1
    return out


def _usable_lots(db: Session, hub_id: str, sku_id: str, seller_ids: set[str]) -> list[StockLot]:
    lots = db.scalars(select(StockLot).where(StockLot.hub_id == hub_id, StockLot.sku_id == sku_id,
                                             StockLot.on_shelf > 0).order_by(StockLot.best_before, StockLot.created_at))
    cutoff = now() + timedelta(days=R.MIN_LIFE_LEFT_DAYS)
    return [lot for lot in lots if lot.seller_id in seller_ids and (lot.best_before is None or lot.best_before >= cutoff)
            and lot.on_shelf - sum((lot.reserved or {}).values()) > 0]


def confirm(db: Session, hub: Hub, user: User, truck_id: str | None = None) -> Run:
    p = plan(db, hub)
    if not p["ok"]:
        raise RunError({"no_truck": "Add a truck for this hub first.",
                        "no_ready_group": "No group has reached the delivery threshold yet.",
                        "below_minimum": f"Ready groups have {p['kg']:,.0f} kg paid; a truck needs "
                                         f"{p['min_kg']:,.0f} kg."}[p["reason"]], 409)
    truck = db.get(Truck, truck_id) if truck_id else _truck_for(db, hub.id, p["kg"])
    if truck is None or truck.hub_id != hub.id or truck.status != "idle":
        raise RunError("That truck is not free.", 409)
    rules = groups.compute(db, hub.id)["rules"]
    st = cat.state(db)
    chosen_ids = set(p["chosen"])
    house_ids = [h for s in p["stops"] for h in s["households"]]
    orders = list(db.scalars(select(Order).where(Order.hub_id == hub.id, Order.state == "paid",
                                                 Order.household_id.in_(house_ids))))
    if not orders:
        raise RunError("Nothing to deliver.", 409)
    number = next_number(db, "run")
    run = Run(id=new_id("run"), number=number, hub_id=hub.id, truck_id=truck.id, confirmed_by=user.id)
    db.add(run)
    db.flush()
    all_lines = list(db.scalars(select(OrderLine).where(OrderLine.order_id.in_([o.id for o in orders]))))
    kg_paid = sum(o.kg for o in orders)
    tier = max(1, ob.price_tier(kg_paid))
    demand: dict[str, list[OrderLine]] = {}
    for ln in all_lines:
        demand.setdefault(ln.sku_id, []).append(ln)

    # supply: hub stock first (stays the seller's until now), then made-to-order listings, cheapest first
    supply_plan: dict[str, list[dict]] = {}
    for sku_id, lines in demand.items():
        want = sum(ln.qty for ln in lines)
        item = st.items.get(sku_id)
        offers = cat.eligible(st, sku_id, tier) or (cat.eligible(st, sku_id, st.first_tier.get(sku_id, 0))
                                                    if st.first_tier.get(sku_id) else [])
        plan_rows = []
        if item and not item.fresh:
            by_seller = {o.seller_id: o for o in offers}
            for lot in _usable_lots(db, hub.id, sku_id, set(by_seller)):
                if want <= 0:
                    break
                free = lot.on_shelf - sum((lot.reserved or {}).values())
                take = min(free, want)
                if take > 0:
                    lot.reserved = {**(lot.reserved or {}), run.id: take}
                    plan_rows.append({"seller_id": lot.seller_id, "units": take, "source": "hub_stock",
                                      "paise": by_seller[lot.seller_id].prices[tier]})
                    want -= take
        for o in offers:
            if want <= 0:
                break
            if o.delivery != "to_order":
                continue
            take = min(o.cap, want)
            if take > 0:
                plan_rows.append({"seller_id": o.seller_id, "units": take, "source": "to_order", "paise": o.prices[tier]})
                want -= take
        supply_plan[sku_id] = plan_rows

    # final prices: one per item, from the dearest seller needed to fill the run
    sup_cost = sum(r["paise"] * r["units"] for rows in supply_plan.values() for r in rows)
    n_bags = len(orders)
    handling = (R.KIT_RS * n_bags + R.DOOR_RS * len(chosen_ids)) * 100
    hp = min(float(R.HANDLING_CEIL), handling / sup_cost) if sup_cost else float(R.HANDLING_CEIL)
    vehicle = ob.vehicle_for(kg_paid)
    fpk = d(R.TRIP_RS[vehicle]) / d(max(kg_paid, R.TIER_KG[1]))
    prices: dict[str, dict] = {}
    for sku_id, rows in supply_plan.items():
        item = st.items.get(sku_id)
        if not rows or item is None:
            continue
        sup = max(r["paise"] for r in rows)
        final = r0(ob.unit_exact(d(sup) / 100, item, hp, fpk))
        cap = min(ln.ceiling_paise for ln in demand[sku_id]) // 100
        bd = ob.breakdown(item, d(sup) / 100, hp, fpk, tier)
        prices[sku_id] = {"final_paise": min(final, cap) * 100, "supplier_paise": sup, "parts": bd["parts"],
                          "units": sum(r["units"] for r in rows), "sellers": sorted({r["seller_id"] for r in rows}),
                          "absorbed_rs": max(0, final - cap)}

    # allocate to orders, refund what could not be filled and the gap to the final price
    alloc: dict[int, int] = {}
    for sku_id, lines in demand.items():
        supply = sum(r["units"] for r in supply_plan.get(sku_id, []))
        got = _prorata([(str(ln.id), ln.qty) for ln in lines], supply)
        for ln in lines:
            alloc[ln.id] = got.get(str(ln.id), 0)
    route = build_route(db, hub, [g for g in groups.compute(db, hub.id)["groups"] if g.id in chosen_ids], rules)
    seq_of = {hid: i for i, hid in enumerate(h for s in route["stops"] for h in s["households"])}
    stop_of = {hid: s["index"] for s in route["stops"] for hid in s["households"]}
    filled_kg, value = 0.0, 0
    by_order: dict[str, list[OrderLine]] = {}
    for ln in all_lines:
        by_order.setdefault(ln.order_id, []).append(ln)
    for o in sorted(orders, key=lambda o: (seq_of.get(o.household_id, 9999), o.id)):
        final_total, back_unfilled = 0, 0
        expected_g = 0
        for ln in by_order.get(o.id, []):
            pr = prices.get(ln.sku_id)
            ln.filled = alloc.get(ln.id, 0)
            ln.final_paise = pr["final_paise"] if pr else 0
            ln.refunded_qty = ln.qty - ln.filled
            final_total += ln.final_paise * ln.filled
            back_unfilled += ln.ceiling_paise * ln.refunded_qty
            it = st.items.get(ln.sku_id)
            expected_g += (it.grams if it else 0) * ln.filled
        o.final_paise = final_total
        o.run_id, o.frozen_at = run.id, now()
        o.anon_id = secrets.token_hex(3).upper()          # fresh batch ID for the public list
        o.delivery_code = f"{secrets.randbelow(10000):04d}"
        hh = db.get(Household, o.household_id)
        back = escrow.refund(db, o, escrow.remaining(escrow.entry(db, o)) - final_total,
                             "Truck confirmed: difference between the ceiling and the final price"
                             + (" and items the sellers could not supply" if back_unfilled else ""))
        if final_total <= 0:
            o.state = "refunded"
            notify.tell_household(db, hh, "refund", {"amount": f"{back / 100:,.0f}",
                                                     "reason": "The sellers could not supply this order."}, ref=o.id)
            continue
        o.state = "frozen"
        filled_kg += expected_g / 1000
        value += final_total
        db.add(Bag(id=new_id("bag"), label=f"R{number}-{seq_of.get(o.household_id, 0) + 1:03d}", run_id=run.id,
                   order_id=o.id, household_id=o.household_id, stop_index=stop_of.get(o.household_id, 0),
                   seq=seq_of.get(o.household_id, 0), expected_g=expected_g))
        notify.tell_household(db, hh, "frozen", {"amount": f"{final_total / 100:,.0f}", "back": f"{back / 100:,.0f}",
                                                 "code": o.delivery_code}, ref=o.id)

    # purchase orders
    per_seller: dict[tuple[str, str], list[dict]] = {}
    for sku_id, rows in supply_plan.items():
        for r in rows:
            per_seller.setdefault((r["seller_id"], r["source"]), []).append(
                {"sku_id": sku_id, "units": r["units"], "unit_paise": r["paise"]})
    for (sid, source), lines in per_seller.items():
        po = PurchaseOrder(id=new_id("po"), run_id=run.id, seller_id=sid, source=source, lines=lines,
                           state="received" if source == "hub_stock" else "sent")
        if source == "hub_stock":
            po.confirmed_at = po.received_at = now()
            po.received = {ln["sku_id"]: {"good": ln["units"], "damaged": 0, "short": 0} for ln in lines}
            for ln in lines:
                _pick(db, hub.id, sid, ln["sku_id"], run.id, ln["units"])
        db.add(po)
        seller = db.get(Seller, sid)
        if seller and seller.user_id and source == "to_order":
            su = db.get(User, seller.user_id)
            if su:
                params = {"po": po.id[-6:], "units": sum(x["units"] for x in lines), "run": number}
                notify.queue(db, su.phone, "po", su.language, params, channel="app", user_id=su.id, ref=po.id)
                notify.queue(db, su.phone, "po", su.language, params, user_id=su.id, ref=po.id)
        emit(db, "seller", {"po": po.id}, [f"seller:{sid}"])

    run.tier, run.kg, run.value_paise = tier, round(filled_kg, 2), value
    run.trip_rs, run.handling_pct = R.TRIP_RS[vehicle], round(hp, 4)
    run.prices = {k: {kk: vv for kk, vv in v.items()} for k, v in prices.items()}
    run.stops = [{**s, "offsets": {h: route["offsets"].get(h, 0) for h in s["households"]}} for s in route["stops"]]
    run.path, run.distance_km = route["path"], route["distance_km"]
    run.state = "confirmed"
    truck.status = "busy"
    db.flush()
    run.state = _state_after_receiving(db, run)
    ledger.append(db, "RUN_CONFIRMED", {
        "run": run.id, "number": number, "tier": tier, "kg": run.kg, "trip_rs": run.trip_rs, "handling_pct": run.handling_pct,
        "prices": {k: v["final_paise"] for k, v in prices.items()},
        "allocations": sorted([{"batch_id": o.anon_id, "paise": o.final_paise} for o in orders], key=lambda x: x["batch_id"]),
    }, run_id=run.id)
    emit(db, "runs", {"run": run.id, "state": run.state, "hub_id": hub.id}, ["admin", f"hub:{hub.id}"])
    db.flush()
    groups.refresh(db, hub.id)
    return run


def _pick(db: Session, hub_id: str, seller_id: str, sku_id: str, run_id: str, units: int) -> None:
    for lot in db.scalars(select(StockLot).where(StockLot.hub_id == hub_id, StockLot.seller_id == seller_id,
                                                 StockLot.sku_id == sku_id).order_by(StockLot.best_before)):
        res = dict(lot.reserved or {})
        take = min(res.get(run_id, 0), units)
        if take <= 0:
            continue
        res.pop(run_id, None)
        lot.reserved = res
        lot.on_shelf -= take
        lot.picked += take
        units -= take
        if units <= 0:
            break


def _state_after_receiving(db: Session, run: Run) -> str:
    if run.state not in ("confirmed", "packing"):
        return run.state
    pos = list(db.scalars(select(PurchaseOrder).where(PurchaseOrder.run_id == run.id)))
    return "packing" if all(po.state == "received" for po in pos) else "confirmed"


# ------------------------------------------------------------------------------------------------ receiving
def confirm_po(db: Session, po: PurchaseOrder) -> PurchaseOrder:
    if po.state == "sent":
        po.state, po.confirmed_at = "confirmed", now()
        emit(db, "runs", {"run": po.run_id, "po": po.id}, ["admin", f"hub:{db.get(Run, po.run_id).hub_id}"])
    return po


def receive_po(db: Session, po: PurchaseOrder, counts: dict, user: User) -> PurchaseOrder:
    if po.state == "received":
        raise RunError("Already checked in", 409)
    run = db.get(Run, po.run_id)
    received = {}
    for ln in po.lines:
        c = counts.get(ln["sku_id"]) or {}
        try:
            good, damaged = int(c.get("good", ln["units"])), int(c.get("damaged", 0))
        except (TypeError, ValueError):
            raise RunError("Give whole numbers") from None
        if good < 0 or damaged < 0 or good + damaged > ln["units"]:
            raise RunError(f"Counts for {ln['sku_id']} must add up to at most {ln['units']}")
        received[ln["sku_id"]] = {"good": good, "damaged": damaged, "short": ln["units"] - good - damaged}
    po.received, po.state, po.received_at = received, "received", now()
    po.confirmed_at = po.confirmed_at or now()
    for sku_id, c in received.items():
        missing = c["damaged"] + c["short"]
        if missing:
            _cut_fills(db, run, sku_id, missing, "The seller's delivery was short or damaged")
    run.state = _state_after_receiving(db, run)
    ledger.append(db, "GOODS_RECEIVED", {"po": po.id, "received": received}, run_id=run.id)
    emit(db, "runs", {"run": run.id, "state": run.state}, ["admin", f"hub:{run.hub_id}"])
    db.flush()
    return po


def _cut_fills(db: Session, run: Run, sku_id: str, units: int, reason: str) -> None:
    lines = list(db.scalars(select(OrderLine).join(Order, Order.id == OrderLine.order_id).where(
        Order.run_id == run.id, OrderLine.sku_id == sku_id, OrderLine.filled > 0)))
    have = sum(ln.filled for ln in lines)
    keep = _prorata([(str(ln.id), ln.filled) for ln in lines], max(0, have - units))
    for ln in lines:
        cut = ln.filled - keep.get(str(ln.id), 0)
        if cut <= 0:
            continue
        ln.filled -= cut
        ln.refunded_qty += cut
        o = db.get(Order, ln.order_id)
        o.final_paise -= ln.final_paise * cut
        back = escrow.refund(db, o, ln.final_paise * cut, reason)
        hh = db.get(Household, o.household_id)
        notify.tell_household(db, hh, "refund", {"amount": f"{back / 100:,.0f}", "reason": reason}, ref=o.id)
        bag = db.scalar(select(Bag).where(Bag.order_id == o.id))
        st = cat.state(db)
        it = st.items.get(sku_id)
        if bag and it:
            bag.expected_g -= it.grams * cut
        if o.final_paise <= 0:
            o.state = "refunded"
            if bag:
                db.delete(bag)


# ------------------------------------------------------------------------------------------------ packing and loading
def bag_lines(db: Session, bag: Bag, lang: str = "en") -> list[dict]:
    st = cat.state(db)
    out = []
    for ln in db.scalars(select(OrderLine).where(OrderLine.order_id == bag.order_id, OrderLine.filled > 0)):
        it = st.items.get(ln.sku_id)
        out.append({"sku_id": ln.sku_id, "qty": ln.filled, "name": (it.name.get(lang) or it.name["en"]) if it else ln.sku_id, **cat.look(it),
                    "pack": (it.pack.get(lang) or it.pack.get("en", "")) if it else "", "fresh": bool(it and it.fresh)})
    return out


def pack(db: Session, bag: Bag, grams: int | None, seal: str, user: User, force: bool = False) -> Bag:
    run = db.get(Run, bag.run_id)
    if run.state not in ("packing", "loaded"):
        raise RunError("Goods for this truck have not all arrived yet", 409)
    if bag.state not in ("to_pack", "sealed"):
        raise RunError("This bag is already on the truck", 409)
    seal = (seal or "").strip()[:20]
    if not seal:
        raise RunError("Enter the seal number")
    if grams is not None:
        if grams <= 0 or grams > 200000:
            raise RunError("Enter the weight in grams")
        low, high = bag.expected_g * 0.9, bag.expected_g * 1.1 + 200
        if not (low <= grams <= high) and not force:
            raise RunError(f"Weight is {grams:,} g but {bag.expected_g:,} g was expected. Check the bag, or pack "
                           "anyway with a note.", 422)
    bag.checked_g, bag.seal_no, bag.state = grams, seal, "sealed"
    bag.packed_by, bag.sealed_at = user.id, now()
    o = db.get(Order, bag.order_id)
    o.state = "packed"
    ledger.append(db, "BAG_SEALED", {"bag": bag.label, "batch_id": o.anon_id, "grams": grams, "seal": seal},
                  run_id=run.id)
    emit(db, "runs", {"run": run.id, "bag": bag.id, "state": bag.state}, ["admin", f"hub:{run.hub_id}"])
    return bag


def load(db: Session, bag: Bag) -> Bag:
    if bag.state != "sealed":
        raise RunError("Seal the bag before loading it", 409)
    bag.state = "loaded"
    run = db.get(Run, bag.run_id)
    left = db.scalar(select(Bag.id).where(Bag.run_id == run.id, Bag.state.in_(("to_pack", "sealed"))))
    if not left:
        run.state = "loaded"
    emit(db, "runs", {"run": run.id, "bag": bag.id, "state": bag.state}, ["admin", f"hub:{run.hub_id}"])
    return bag


def start(db: Session, run: Run, user: User) -> Run:
    if run.state != "loaded":
        raise RunError("Load every bag first", 409)
    truck = db.get(Truck, run.truck_id)
    hub = db.get(Hub, run.hub_id)
    run.state, run.dispatched_at = "on_route", now()
    if truck:
        truck.lat, truck.lng, truck.gps_at = hub.lat, hub.lng, None
    timing = dispatch_timing(db, run, hub)
    if timing:
        run.stops = [{**s, "offsets": {h: timing["offsets"].get(h, (s.get("offsets") or {}).get(h, 0))
                                       for h in s.get("households", [])},
                      "arrive_min": timing["offsets"].get((s.get("households") or [None])[0], s.get("arrive_min"))}
                     for s in run.stops]
        from app.integrations import core
        core.db_put(db, f"dispatch:{run.id}", timing["facts"], 30 * 86400)
    offsets = _offsets(run)
    for bag in db.scalars(select(Bag).where(Bag.run_id == run.id, Bag.state == "loaded")):
        bag.state = "out"
        o = db.get(Order, bag.order_id)
        o.state = "out"
        hh = db.get(Household, bag.household_id)
        eta = run.dispatched_at + timedelta(minutes=offsets.get(hh.id, 0))
        notify.tell_household(db, hh, "out", {"eta": eta, "code": o.delivery_code}, ref=o.id, call="call_out")
    ledger.append(db, "TRUCK_LEFT", {"run": run.id, "truck": truck.name if truck else ""}, run_id=run.id)
    emit(db, "runs", {"run": run.id, "state": run.state}, ["admin", f"hub:{run.hub_id}"] + _owner_audience(db, run))
    return run


def _clock(dt) -> str:
    ist = dt + timedelta(hours=5, minutes=30)
    return ist.strftime("%I:%M %p").lstrip("0")


def _owner_audience(db: Session, run: Run) -> list[str]:
    ids = {hid for s in run.stops for hid in s.get("households", [])}
    if not ids:
        return []
    return [f"user:{u}" for u in set(db.scalars(select(Household.owner_id).where(Household.id.in_(ids))))]


def _offsets(run: Run) -> dict[str, float]:
    """Planned minutes from departure to each house, from the stored route."""
    out = {}
    for s in run.stops:
        for hid in s.get("households", []):
            out[hid] = float((s.get("offsets") or {}).get(hid, s.get("arrive_min") or 0))
    return out


def dispatch_timing(db: Session, run: Run, hub: Hub | None) -> dict | None:
    """Arrival times at departure: road driving times (OSRM) when known, plus a rain allowance when the forecast
    for the hub says rain is likely. None when neither is known (the planned straight-line times stand)."""
    from app.config import settings
    from app.integrations import upkeep, weather
    from app.services import settings as gs
    road = upkeep.road_of(db, run)
    day = weather.today(hub.lat, hub.lng) if hub else None
    allowance = settings.rain_allowance_pct / 100 if weather.rain_likely(day) else 0.0
    if not road and not allowance:
        return None
    order = [h for s in run.stops for h in s.get("households", [])]
    if road:
        dwell = float(gs.get(db)["minutes_per_house"])
        t, offsets = 0.0, {}
        for i, hid in enumerate(order):
            t += road["legs"][i]["s"] / 60 * (1 + allowance)
            offsets[hid] = round(t, 1)
            t += dwell
    else:
        offsets = {h: round(m * (1 + allowance), 1) for h, m in _offsets(run).items()}
    facts = {"road": bool(road), "road_km": road["distance_km"] if road else None, "allowance_pct": round(allowance * 100),
             "weather": {k: day.get(k) for k in ("date", "kind", "rain_prob", "rain_mm", "tmax", "alerts")} if day else None}
    return {"offsets": offsets, "facts": facts}


def dispatch_facts(db: Session, run: Run) -> dict | None:
    from app.integrations import core
    return core.db_get(db, f"dispatch:{run.id}")


def _leg_minutes(db: Session, run: Run) -> list[float] | None:
    """Minutes for each leg of run.path from the road route (with the rain allowance used at departure)."""
    from app.integrations import upkeep
    road = upkeep.road_of(db, run)
    if not road:
        return None
    facts = dispatch_facts(db, run) or {}
    k = 1 + (facts.get("allowance_pct") or 0) / 100
    return [lg["s"] / 60 * k for lg in road["legs"]]


def gps(db: Session, truck: Truck, lat: float, lng: float, speed: float | None) -> Truck:
    truck.lat, truck.lng, truck.gps_at, truck.speed_kmh = lat, lng, now(), speed
    run = db.scalar(select(Run).where(Run.truck_id == truck.id, Run.state == "on_route"))
    aud = ["admin", f"hub:{truck.hub_id}"] + (_owner_audience(db, run) if run else [])
    emit(db, "truck", {"truck": truck.id, "lat": lat, "lng": lng, "source": "gps", "run": run.id if run else None}, aud)
    return truck


def deliver_with_code(db: Session, bag: Bag, code: str, user: User) -> Order:
    o = db.get(Order, bag.order_id)
    if bag.state != "out":
        raise RunError("This bag is not out for delivery", 409)
    if not hmac.compare_digest(o.delivery_code, "".join(c for c in (code or "") if c.isdigit())):
        raise RunError("Wrong code. Ask the household for the 4-digit code from their SMS or app.", 400)
    from app.services import orders as orders_svc
    return orders_svc.confirm_bag(db, o, "code", by=user.id)


def not_delivered(db: Session, bag: Bag, reason: str, user: User) -> Bag:
    if bag.state != "out":
        raise RunError("This bag is not out for delivery", 409)
    bag.state, bag.note = "returned", (reason or "Nobody at home")[:200]
    o = db.get(Order, bag.order_id)
    o.state = "problem"
    from app.models import Case
    db.add(Case(id=new_id("case"), kind="not_home", order_id=o.id, text=bag.note, amount_paise=o.final_paise,
                opened_by=user.id, fault="household"))
    ledger.append(db, "BAG_RETURNED", {"bag": bag.label, "batch_id": o.anon_id, "reason": bag.note}, run_id=bag.run_id)
    maybe_finish(db, bag.run_id)
    return bag


def maybe_finish(db: Session, run_id: str | None) -> None:
    if not run_id:
        return
    run = db.get(Run, run_id)
    if run is None or run.state != "on_route":
        return
    if db.scalar(select(Bag.id).where(Bag.run_id == run.id, Bag.state == "out")):
        return
    run.state, run.done_at = "done", now()
    truck = db.get(Truck, run.truck_id)
    if truck:
        truck.status = "idle"
    for po in db.scalars(select(PurchaseOrder).where(PurchaseOrder.run_id == run.id)):
        if db.scalar(select(Payout.id).where(Payout.po_id == po.id)):
            continue
        gross = sum(ln["unit_paise"] * (po.received.get(ln["sku_id"], {}).get("good", 0)) for ln in po.lines)
        storage = _storage_fee(db, po)
        db.add(Payout(id=new_id("pay"), seller_id=po.seller_id, po_id=po.id, gross_paise=gross, storage_paise=storage,
                      net_paise=max(0, gross - storage), state="due",
                      due_at=now() + timedelta(days=R.SELLER_PAYOUT_DAYS)))
    ledger.append(db, "RUN_DONE", {"run": run.id}, run_id=run.id)
    emit(db, "runs", {"run": run.id, "state": run.state}, ["admin", f"hub:{run.hub_id}"])


def _storage_fee(db: Session, po: PurchaseOrder) -> int:
    if po.source != "hub_stock":
        return 0
    fee = 0
    for ln in po.lines:
        lots = db.scalars(select(StockLot).where(StockLot.seller_id == po.seller_id, StockLot.sku_id == ln["sku_id"],
                                                 StockLot.hub_id == db.get(Run, po.run_id).hub_id))
        days = max([(now() - lot.created_at).days for lot in lots] or [0])
        periods = max(1, -(-days // 15))
        fee += int(ln["unit_paise"] * ln["units"] * R.STORAGE_PCT_PER_15D * periods)
    return fee


# ------------------------------------------------------------------------------------------------ where is the truck
def position(db: Session, run: Run) -> dict | None:
    if run.state != "on_route" or not run.dispatched_at:
        return None
    truck = db.get(Truck, run.truck_id)
    if truck and truck.gps_at and (now() - truck.gps_at).total_seconds() <= R.GPS_FRESH_S and truck.lat is not None:
        return {"lat": truck.lat, "lng": truck.lng, "source": "gps", "at": iso(truck.gps_at)}
    pts = run.path or []
    if len(pts) < 2:
        return None
    from app.services import settings as gs
    rules = gs.get(db)
    speed = float(rules["speed_kmh"]) * 1000 / 60
    dwell = float(rules["minutes_per_house"])
    elapsed = (now() - run.dispatched_at).total_seconds() / 60
    # houses already confirmed: the truck is at least past them
    done = {b.household_id for b in db.scalars(select(Bag).where(Bag.run_id == run.id, Bag.state.in_(("delivered", "returned"))))}
    order = [h for s in run.stops for h in s.get("households", [])]
    legs = _leg_minutes(db, run)
    t = 0.0
    for i in range(1, len(pts)):
        a, b = pts[i - 1], pts[i]
        leg = legs[i - 1] if legs and i - 1 < len(legs) else distance_m(a[0], a[1], b[0], b[1]) * ROAD_FACTOR / speed
        house = order[i - 1] if i - 1 < len(order) else None
        if t + leg >= elapsed and not (house and house in done):
            f = 0 if leg <= 0 else max(0.0, min(1.0, (elapsed - t) / leg))
            return {"lat": a[0] + (b[0] - a[0]) * f, "lng": a[1] + (b[1] - a[1]) * f, "source": "estimated",
                    "at": iso(now())}
        t += leg + (dwell if house else 0)
        if t >= elapsed and not (house and house in done):
            return {"lat": b[0], "lng": b[1], "source": "estimated", "at": iso(now())}
    return {"lat": pts[-1][0], "lng": pts[-1][1], "source": "estimated", "at": iso(now())}


def eta_for(db: Session, run: Run, household_id: str) -> dict:
    offsets = _offsets(run)
    order = [h for s in run.stops for h in s.get("households", [])]
    bags = {b.household_id: b for b in db.scalars(select(Bag).where(Bag.run_id == run.id))}
    before = 0
    if household_id in order:
        for hid in order[:order.index(household_id)]:
            b = bags.get(hid)
            if b and b.state == "out":
                before += 1
    eta = run.dispatched_at + timedelta(minutes=offsets.get(household_id, 0)) if run.dispatched_at else None
    return {"eta": iso(eta), "eta_clock": _clock(eta) if eta else None, "stops_before": before}


def tracking(db: Session, o: Order) -> dict | None:
    """What a household sees about its truck (never other houses' addresses)."""
    if not o.run_id:
        return None
    run = db.get(Run, o.run_id)
    truck = db.get(Truck, run.truck_id) if run.truck_id else None
    hub = db.get(Hub, run.hub_id)
    hh = db.get(Household, o.household_id)
    out = {"run": run.number, "state": run.state, "truck": truck.name if truck else "",
           "hub": {"name": hub.name, "lat": hub.lat, "lng": hub.lng},
           "home": {"lat": hh.lat, "lng": hh.lng}, "position": position(db, run)}
    if run.state == "on_route" and o.state == "out":       # only while this home's bag is still on the truck
        out.update(eta_for(db, run, hh.id))
        facts = dispatch_facts(db, run) or {}
        out["timing"] = {"road": bool(facts.get("road")), "allowance_pct": facts.get("allowance_pct") or 0}
    if run.state in ("confirmed", "packing", "loaded", "on_route"):
        from app.integrations import weather
        day = weather.today(hub.lat, hub.lng)
        if day:
            out["weather"] = {k: day.get(k) for k in ("date", "kind", "rain_prob", "tmax", "alerts", "stale")}
    return out


def _bag_row(db: Session, b: Bag, hh: Household | None, owners: dict[str, str], offsets: dict[str, float],
             lang: str) -> dict:
    """One bag for the hub: what goes in it, and where and to whom it goes (the driver may need to call)."""
    phone = (hh.phone or owners.get(hh.owner_id, "")) if hh else ""
    return {"id": b.id, "label": b.label, "state": b.state, "seq": b.seq, "expected_g": b.expected_g,
            "checked_g": b.checked_g, "seal_no": b.seal_no, "note": b.note, "lines": bag_lines(db, b, lang),
            "household": hh.name if hh else "", "place": hh.place_name if hh else "",
            "lat": hh.lat if hh else None, "lng": hh.lng if hh else None, "landmark": hh.landmark if hh else "",
            "address": hh.address_line if hh else "", "phone": "" if (hh and hh.demo) else phone,
            "digipin": digipin.safe(hh.lat, hh.lng) if hh else "",
            "arrive_min": offsets.get(b.household_id)}


def run_view(db: Session, run: Run, lang: str = "en", detail: bool = False) -> dict:
    truck = db.get(Truck, run.truck_id) if run.truck_id else None
    bags = list(db.scalars(select(Bag).where(Bag.run_id == run.id).order_by(Bag.seq)))
    counts: dict[str, int] = {}
    for b in bags:
        counts[b.state] = counts.get(b.state, 0) + 1
    pos = list(db.scalars(select(PurchaseOrder).where(PurchaseOrder.run_id == run.id)))
    out = {"id": run.id, "number": run.number, "state": run.state, "tier": run.tier, "kg": run.kg,
           "value_rs": run.value_paise / 100, "truck": {"id": truck.id, "name": truck.name} if truck else None,
           "created_at": iso(run.created_at), "dispatched_at": iso(run.dispatched_at), "done_at": iso(run.done_at),
           "bags": len(bags), "bag_states": counts, "distance_km": run.distance_km, "stops": len(run.stops),
           "pos_total": len(pos), "pos_received": sum(1 for p in pos if p.state == "received"),
           "position": position(db, run)}
    if detail:
        st = cat.state(db)
        sellers = {s.id: s.name for s in db.scalars(select(Seller).where(Seller.id.in_({p.seller_id for p in pos})))} if pos else {}
        homes = {h.id: h for h in db.scalars(select(Household).where(Household.id.in_([b.household_id for b in bags])))} if bags else {}
        owners = {u.id: u.phone for u in db.scalars(select(User).where(User.id.in_({h.owner_id for h in homes.values()})))} \
            if homes else {}
        offsets = _offsets(run)
        out["path"] = run.path
        from app.integrations import upkeep
        road = upkeep.road_of(db, run)
        out["road"] = {"geometry": road["geometry"], "distance_km": road["distance_km"], "drive_min": road["drive_min"]} \
            if road else None
        out["dispatch"] = dispatch_facts(db, run)
        out["stops_detail"] = run.stops
        out["purchase_orders"] = [{"id": p.id, "seller": sellers.get(p.seller_id, p.seller_id), "source": p.source,
                                   "state": p.state, "received": p.received,
                                   "lines": [{**ln, "name": (st.items[ln["sku_id"]].name.get(lang) if ln["sku_id"] in st.items
                                                             else ln["sku_id"]), **cat.look(st.items.get(ln["sku_id"]))}
                                             for ln in p.lines]} for p in pos]
        out["bag_list"] = [_bag_row(db, b, homes.get(b.household_id), owners, offsets, lang) for b in bags]
        out["prices"] = {k: {**v, "name": st.items[k].name.get(lang) if k in st.items else k, **cat.look(st.items.get(k))}
                         for k, v in run.prices.items()}
    return out
