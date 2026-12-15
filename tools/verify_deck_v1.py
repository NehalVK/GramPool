#!/usr/bin/env python3
"""
GramPool - audit of the selection-round deck (v1). Superseded for the README by tools/verify_numbers.py.

Recomputes every number shown in the 7-slide selection deck, plus the corrected
versions proposed in deck_audit_and_numbers.md. Run it before any edit to the deck:

    python3 tools/verify_deck_v1.py

Every input is a named constant at the top, so a changed assumption flows through.
Exit code is non-zero if any hard check fails.
"""

import math
import sys

FAILS = []


def check(label, got, want, tol=0.5):
    ok = abs(got - want) <= tol
    mark = "OK  " if ok else "FAIL"
    print(f"  [{mark}] {label}: computed {got:,.2f}  (deck says {want:,.2f})")
    if not ok:
        FAILS.append(label)


# --------------------------------------------------------------------------------------
# 0. Inputs (all sourced from the research brief unless marked ASSUMPTION)
# --------------------------------------------------------------------------------------
HH_SIZE = 4.3                    # NABARD NAFIS 2021-22, per the brief
RURAL_MPCE = 4122                # HCES 2023-24, without free items (PIB PRID 2088390)
CORE_BASKET = 3577.6             # brief Table 1: core staples + misc goods per household
OIL_PER_HH = 490                 # brief Table 1: edible oil, Rs per household per month
BENCHMARK = 880                  # Rs, 5 L edible-oil tin at the village shop (ASSUMPTION, field-verify)
TIN_LITRES = 5

BASKET = 4850                    # brief: blended aggregable basket per participating household
HOUSEHOLDS = 1000
ADOPTION = 0.25
HUB_FEE = 0.03
PLAT_FEE = 0.02
GST_ON_FEE = 0.18                # ASSUMPTION: GST applies to the platform's service fee

SCEN = {
    #            capture, buyer saving rate
    "Conservative": (0.20, 0.06),
    "Base": (0.35, 0.08),
    "Optimistic": (1.00, 0.10),
}
DEMAND_MIN = 250_000             # Rs per drop, distributor minimum (brief)

# --------------------------------------------------------------------------------------
print("\n1. HCES basket (slide 2)")
# --------------------------------------------------------------------------------------
hh_spend = RURAL_MPCE * HH_SIZE
check("household monthly spend", hh_spend, 17725, tol=1)
check("core basket share of household spend (%)", CORE_BASKET / 17725 * 100, 20.2, tol=0.05)
check("Rs 4,850 blended basket = 46% non-farm @3,500 + 54% farm @6,000", 0.46 * 3500 + 0.54 * 6000, 4850, tol=0.01)

# --------------------------------------------------------------------------------------
print("\n2. Scenario table (slide 5)")
# --------------------------------------------------------------------------------------
active = HOUSEHOLDS * ADOPTION
deck_rows = {
    "Conservative": dict(basket=970, saving=58, fort=1.21, gmv=2.43),
    "Base": dict(basket=1698, saving=136, fort=2.12, gmv=4.24),
    "Optimistic": dict(basket=4850, saving=485, fort=6.06, gmv=12.1),
}
for name, (cap, rate) in SCEN.items():
    basket = BASKET * cap
    saving = basket * rate
    gmv = active * basket
    d = deck_rows[name]
    print(f" {name}")
    check("  pooled basket / HH", basket, d["basket"], tol=1)
    check("  saving / HH / month", saving, d["saving"], tol=1)
    check("  monthly GMV (Rs lakh, deck rounds to 3 s.f.)", gmv / 1e5, d["gmv"], tol=0.03)
    check("  fortnightly drop (Rs lakh)", gmv / 2 / 1e5, d["fort"], tol=0.01)

# --------------------------------------------------------------------------------------
print("\n3. Break-even adoption for a Rs 2.5 L drop (slide 5)")
# --------------------------------------------------------------------------------------
deck_be = {"Conservative": 52, "Base": 30, "Optimistic": 10}
for name, (cap, rate) in SCEN.items():
    per_hh = BASKET * cap
    be_fort = DEMAND_MIN / (per_hh / 2) / HOUSEHOLDS * 100
    be_month = DEMAND_MIN / per_hh / HOUSEHOLDS * 100
    check(f"{name}: fortnightly-drop break-even adoption (%)", be_fort, deck_be[name], tol=1)
    print(f"        monthly-drop break-even adoption would be {be_month:.1f}%")

print("\n   What the 25%-adoption cluster actually clears:")
for name, (cap, rate) in SCEN.items():
    gmv = active * BASKET * cap
    gmv = round(gmv)  # whole rupees; lakh figures below are rounded half-up for display
    print(f"   {name:13s} fortnightly {gmv/2/1e5 + 1e-9:5.2f} L -> {'CLEARS' if gmv/2 >= DEMAND_MIN else 'misses'} 2.5 L;"
          f"  monthly {gmv/1e5 + 1e-9:5.2f} L -> {'CLEARS' if gmv >= DEMAND_MIN else f'misses ({gmv/DEMAND_MIN*100:.0f}% of 2.5 L)'}")

# --------------------------------------------------------------------------------------
print("\n4. Price stack for one 5 L tin (slide 3 / slide 5)")
# --------------------------------------------------------------------------------------
def stack(price, pack_premium=16, benchmark=BENCHMARK, retail_margin=0.07, drop_before=0.06, drop_after=0.015,
          credit=0.015, hub=HUB_FEE, plat=PLAT_FEE):
    inv = benchmark * (1 - retail_margin)               # distributor invoice ~ 818
    rows = {
        "kirana margin removed": benchmark * retail_margin,
        "hub fee": -hub * price,
        "drop+beat cost saved": (drop_before - drop_after) * inv,
        "credit cost removed": credit * inv,
        "pack premium removed": pack_premium,
        "platform fee": -plat * price,
    }
    total = sum(rows.values())
    buyer = benchmark - price
    return rows, total, buyer, total - buyer, inv

rows, total, buyer, supplier, inv = stack(795)
print(f"  distributor invoice base = {inv:.1f}")
for k, v in rows.items():
    print(f"    {k:26s} {v:+7.1f}")
check("total system saving", total, 87, tol=1)
check("buyer takes", buyer, 85, tol=0.01)
check("supplier keeps (deck: ~2)", supplier, 2, tol=1)
check("distributor-side saving (drop+credit)", rows["drop+beat cost saved"] + rows["credit cost removed"], 49, tol=1)
check("sensitivity: Rs per 1 pp drop-cost saving", 0.01 * inv, 8, tol=0.5)

print("\n   Same stack WITHOUT the unverified Rs 16 pack premium (the benchmark is already a 5 L tin):")
rows0, total0, buyer0, supplier0, _ = stack(795, pack_premium=0)
print(f"    total saving {total0:.1f}, buyer takes {buyer0:.0f}, supplier keeps {supplier0:+.1f}  <-- supplier LOSES money at Rs 795")

print("\n   Recomputed slab options (no pack premium):")
print(f"    {'price':>6} {'buyer saves':>12} {'(% of 880)':>11} {'system saving':>14} {'supplier keeps':>15}")
for p in (850, 840, 830, 820, 810, 800, 795):
    r, t, b, s, _ = stack(p, pack_premium=0)
    print(f"    {p:>6} {b:>12.0f} {b/BENCHMARK*100:>10.1f}% {t:>14.1f} {s:>+15.1f}")

# --------------------------------------------------------------------------------------
print("\n5. Worked example: the 'Rs 55 released' line")
# --------------------------------------------------------------------------------------
CEIL = 850
for final in (795, 810):
    print(f"   ceiling {CEIL}, clearing {final}: release/tin = {CEIL-final}, 110 tins = Rs {110*(CEIL-final):,}")
check("deck 'Rs 55 released' = 850 - 795", CEIL - 795, 55, tol=0)
check("deck '9.7%' = 85 / 880", 85 / 880 * 100, 9.7, tol=0.05)

# --------------------------------------------------------------------------------------
print("\n6. Is the 110-tin top slab reachable?")
# --------------------------------------------------------------------------------------
tins_per_hh = OIL_PER_HH / (BENCHMARK)                      # tins / household / month
print(f"   Oil spend Rs {OIL_PER_HH}/HH/month / Rs {BENCHMARK} per tin = {tins_per_hh:.3f} tins ({tins_per_hh*TIN_LITRES:.2f} L) per HH per month")
print(f"   households needed for 110 tins at 100% capture: {110 / tins_per_hh:.0f}")
for name, (cap, rate) in SCEN.items():
    tins = active * tins_per_hh * cap
    print(f"   {name:13s} 250 active HH x {cap:.0%} capture -> {tins:6.1f} tins/month")
print("   -> only the optimistic scenario reaches 100+ tins; base lands in tier 2, conservative in tier 1.")

# --------------------------------------------------------------------------------------
print("\n7. Break-even clusters N* = F / (r - c)  (slide 6)")
# --------------------------------------------------------------------------------------
F = 150_000
def nstar(r, c, gst=False):
    r_eff = r / (1 + GST_ON_FEE) if gst else r
    return F / (r_eff - c) if r_eff > c else math.inf

r_by = {name: active * BASKET * cap * PLAT_FEE for name, (cap, _) in SCEN.items()}
deck_n = {"Conservative": 81, "Base": 27, "Optimistic": 7}
for name in SCEN:
    check(f"{name}: N* with c=3,000 (deck)", nstar(r_by[name], 3000), deck_n[name], tol=1)
print("\n   Sensitivity (what the deck leaves out):")
print(f"   {'':13s} {'r':>8} {'c=3k':>8} {'c=6k (2 helpers)':>18} {'c=3k + GST':>12} {'c=6k + GST':>12}")
for name in SCEN:
    r = r_by[name]
    f = lambda v: "never" if math.isinf(v) else f"{v:,.0f}"
    print(f"   {name:13s} {r:>8,.0f} {f(nstar(r,3000)):>8} {f(nstar(r,6000)):>18} {f(nstar(r,3000,True)):>12} {f(nstar(r,6000,True)):>12}")

# --------------------------------------------------------------------------------------
print("\n8. Hub income per kirana (slide 6)")
# --------------------------------------------------------------------------------------
for name, (cap, _) in SCEN.items():
    gmv = active * BASKET * cap
    total_hub = gmv * HUB_FEE
    print(f"   {name:13s} cluster hub income Rs {total_hub:>7,.0f}/month -> per hub (3-5 hubs) Rs {total_hub/5:,.0f} - {total_hub/3:,.0f}")
check("base: per-hub low (5 hubs)", 0.35*BASKET*active*HUB_FEE/5, 2500, tol=100)
check("base: per-hub high (3 hubs)", 0.35*BASKET*active*HUB_FEE/3, 4200, tol=100)

# --------------------------------------------------------------------------------------
print("\n9. Kirana Make-Whole: s*m vs f")
# --------------------------------------------------------------------------------------
for s, m in ((0.5, 0.07), (0.3, 0.07), (0.7, 0.10), (1.0, 0.10)):
    gap = s * m - HUB_FEE
    print(f"   s={s:.1f}, m={m:.0%}: displaced margin {s*m:.1%} vs hub fee 3.0% -> gap {gap:+.1%}"
          f"{'  (needs top-up)' if gap > 0 else ''}{'  EXCEEDS 5% ceiling' if s*m > 0.05 else ''}")

# --------------------------------------------------------------------------------------
print("\n10. Street-group bill (Section 4.3) and dynamic merging (Section 4.2)")
# --------------------------------------------------------------------------------------
orders = {"A": (2, 1), "B": (1, 0), "C": (0, 2), "D": (1, 1)}   # (oil tins, atta bags)
deck_bill = {"A": (2080, 130), "B": (830, 50), "C": (840, 60), "D": (1250, 80)}
for h, (o, a) in orders.items():
    check(f"house {h} pays", o * 830 + a * 420, deck_bill[h][0], tol=0)
    check(f"house {h} saves", o * 50 + a * 30, deck_bill[h][1], tol=0)
check("street group total bill", sum(o * 830 + a * 420 for o, a in orders.values()), 5000, tol=0)
check("street group total saving", sum(o * 50 + a * 30 for o, a in orders.values()), 320, tol=0)
for name, want in (("Base", 295), ("Conservative", 516)):
    cap = SCEN[name][0]
    need = DEMAND_MIN / (BASKET * cap / 2)
    check(f"{name}: households needed for a 2.5 L fortnightly batch", math.ceil(need), want, tol=0)

print()
if FAILS:
    print("FAILED CHECKS:", *FAILS, sep="\n  - ")
    sys.exit(1)
print("All hard checks passed.")
