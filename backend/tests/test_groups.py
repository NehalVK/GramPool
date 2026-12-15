"""Dynamic grouping: nearby paid houses are grouped until their paid value reaches the threshold."""
import random

from app.services.groups import Group, House, _label, cluster
from app.services.runs import riders


def houses_around(lat, lng, n, value_rs, spread_m, seed, prefix="h"):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        out.append(House(f"{prefix}{i:03d}", lat + rnd.uniform(-1, 1) * spread_m / 110540,
                         lng + rnd.uniform(-1, 1) * spread_m / 108000, value_rs * 100, 15.0, f"2026-12-01T00:{i:02d}"))
    return out


def test_a_group_fills_up_to_the_threshold_then_the_next_one_starts():
    hs = houses_around(13.0, 77.6, 12, 1500, 300, 1)
    gs = cluster(hs, 1000, 15000 * 100, 60)
    ready = [g for g in gs if g.ready]
    assert len(ready) == 1 and len(ready[0].houses) == 10 and ready[0].value_paise == 15000 * 100
    # the first ten to pay filled it; the two who paid last are the start of the next group
    assert {h.id for h in ready[0].houses} == {h.id for h in hs[:10]}
    waiting = [g for g in gs if not g.ready]
    assert len(waiting) == 1 and {h.id for h in waiting[0].houses} == {h.id for h in hs[10:]}


def test_no_fixed_number_of_houses():
    big = cluster(houses_around(13.0, 77.6, 6, 2600, 300, 8), 1000, 15000 * 100, 60)
    small = cluster(houses_around(13.0, 77.6, 30, 600, 300, 9), 1000, 15000 * 100, 60)
    assert big[0].ready and len(big[0].houses) == 6           # six big baskets fill a group
    assert small[0].ready and len(small[0].houses) == 25      # it takes twenty-five small ones


def test_a_new_house_joins_the_filling_group_and_full_groups_do_not_change():
    hs = houses_around(13.0, 77.6, 14, 1500, 300, 10)
    before = cluster(hs, 1000, 15000 * 100, 60)
    full = next(g for g in before if g.ready)
    late = House("late", 13.0, 77.6, 1500 * 100, 15.0, "2026-12-01T01:00")
    after = cluster(hs + [late], 1000, 15000 * 100, 60)
    assert any({h.id for h in g.houses} == {h.id for h in full.houses} for g in after)
    filling = next(g for g in after if "late" in {h.id for h in g.houses})
    assert not filling.ready and len(filling.houses) == 5


def test_far_villages_are_never_mixed():
    a = houses_around(13.0, 77.6, 8, 2500, 300, 2, "a")
    b = houses_around(13.2, 77.8, 8, 2500, 300, 3, "b")       # about 30 km away
    gs = cluster(a + b, 1000, 15000 * 100, 60)
    for g in gs:
        assert len({h.id[0] for h in g.houses}) == 1


def test_small_group_waits_below_the_threshold():
    gs = cluster(houses_around(13.0, 77.6, 3, 1000, 200, 4), 1000, 15000 * 100, 60)
    assert len(gs) == 1 and not gs[0].ready and gs[0].value_paise == 300000


def test_no_fixed_size_and_a_cap_per_sweep():
    gs = cluster(houses_around(13.0, 77.6, 130, 800, 400, 5), 1000, 15000 * 100, 50)
    assert all(len(g.houses) <= 50 for g in gs)
    assert sum(len(g.houses) for g in gs) == 130
    assert len({h.id for g in gs for h in g.houses}) == 130


def test_grouping_is_deterministic_and_labels_stay():
    hs = houses_around(13.0, 77.6, 40, 900, 600, 6)
    g1 = cluster(list(hs), 1000, 15000 * 100, 60)
    g2 = cluster(list(reversed(hs)), 1000, 15000 * 100, 60)
    assert [sorted(h.id for h in g.houses) for g in g1] == [sorted(h.id for h in g.houses) for g in g2]
    _label("hubX", g1)
    first = {g.id: {h.id for h in g.houses} for g in g1}
    more = hs + houses_around(13.0, 77.6, 2, 900, 100, 7, "n")
    g3 = cluster(more, 1000, 15000 * 100, 60)
    _label("hubX", g3)
    for g in g3:
        if g.id in first:
            assert len(first[g.id] & {h.id for h in g.houses}) >= len(first[g.id]) // 2


def _g(gid, lat, lng, kg, ready):
    g = Group(id=gid, houses=[House(gid + "h", lat, lng, 100, kg, "")]).finish(1 if ready else 10**9)
    return g


def test_a_filling_group_next_to_a_ready_one_rides_along():
    on_truck = [_g("G1", 13.0, 77.6, 800, True)]
    beside = _g("G2", 13.0 + 600 / 110540, 77.6, 200, False)          # 600 m away: inside the 1 km radius
    far = _g("G3", 13.0 + 5000 / 110540, 77.6, 200, False)            # 5 km away: waits for its own group
    heavy = _g("G4", 13.0, 77.6 + 300 / 108000, 900, False)           # beside, but no room left on the truck
    got = riders(on_truck, [far, heavy, beside], 1000, 200)           # 200 kg of room left
    assert [g.id for g in got] == ["G2"]
    assert riders([], [beside], 1000, 1000) == []                     # no ready group: no truck, nobody rides
