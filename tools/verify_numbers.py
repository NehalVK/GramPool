#!/usr/bin/env python3
"""
GramPool (frozen concept) - number verification.

Every number table in README.md is generated here from named inputs, and the script
checks that each table appears in README.md word for word. Inputs marked ASSUMPTION
are ours and must be replaced by field data and real quotes before a pilot.

    python3 tools/verify_numbers.py            # check README.md
    python3 tools/verify_numbers.py --print    # print the tables (to paste after changing an input)

Exit code is non-zero if any check fails. The audit of the old selection deck lives in
tools/verify_deck_v1.py.
"""

import math
import sys
from pathlib import Path

FAILS = []


def check(label, got, want, tol=0.5):
    ok = abs(got - want) <= tol
    print(f"  [{'OK  ' if ok else 'FAIL'}] {label}: {got:,.2f} (expected {want:,.2f})")
    if not ok:
        FAILS.append(label)


def inr(x):
    """Indian digit grouping: 114000 -> 1,14,000."""
    neg = x < 0
    s = str(int(round(abs(x))))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("−" if neg else "") + "₹" + s


def r0(x):
    return int(math.floor(x + 0.5))


def inr_p(x):
    """Like inr(), but keeps 50 paise (half-sack bills)."""
    whole = math.floor(abs(x) + 1e-9)
    frac = round(abs(x) - whole, 2)
    return ("−" if x < 0 else "") + inr(whole)[0 if x >= 0 else 0:] + (f".{int(round(frac * 100)):02d}" if frac else "")


# ======================================================================================
# Inputs
# ======================================================================================
# Sourced: HCES 2023-24 (PIB) and the research brief, Tables 1 and 4
RURAL_MPCE = 4122            # Rs per person per month, rural, without free items
HH_SIZE = 4.3                # NABARD NAFIS 2021-22, as used in the brief
CORE_BASKET = 3577.6         # brief Table 1: shelf-stable staples + misc goods, per household
NONFARM_MONTH = 3500         # brief Table 4: aggregable basket, non-farm household
FARM_MONTH = 6000            # brief Table 4: + Rs 2,500 seeds, fertiliser, feed
CEREAL_KG_PC = 9.35          # brief Table 1: rural cereal intake, kg per person per month

# ASSUMPTIONS (replace with field data and quotes)
LANE = dict(nonfarm=7, farm=2, business=1)
CAPTURE = {"Conservative": 0.20, "Base": 0.35, "Optimistic": 1.00}
BUSINESS_15D = {"Conservative": 4000, "Base": 6000, "Optimistic": 10250}
DENSITY = 60                 # Rs of goods (at local prices) per kg
GAP = 0.15                   # blended gap: local price vs our purchase price
TIER_KG = {1: 1500, 2: 3000, 3: 5000}
TRIP = {1: 3500, 2: 5500, 3: 7500}          # Rs per run: vehicle, driver, fuel, supplier pickups
PAYLOAD = {1: 2000, 2: 3500, 3: 6000}       # kg
EXTRA = {1: 0.0, 2: 0.015, 3: 0.03}         # extra supplier discount at the tier, share of local price
KIT = 15                     # Rs per sealed bag: packing labour, bag, seal, QR label
CAPTAIN = 5                  # Rs storage credit per bag held by a lane captain
DOOR = 150                   # Rs extra per lane for door-to-door stops
DOOR_SHARE = 0.01            # door-to-door only if it costs <= 1% of the lane's orders
HANDLING_CEIL = 0.04         # published ceiling for kitting + last mile, share of purchase cost
FEE = 0.0275                 # platform fee on purchase cost (published, capped)
RESERVE = 0.0075             # Debt-Relief Reserve, share of purchase cost
EPS = 0.01                   # Never-Worse margin: ceiling <= local price - 1%
PARTNER = 0.01               # brand partner income, share of sales
LOCK_FEE = 250               # Rs per route-drop: supplier pays for the 30-day forward demand lock
TELECOM = 4                  # Rs per house per drop: callbacks and SMS
WELCOME = 120                # Rs per house: welcome item in drop 1
CLOSER = 30                  # Rs per lane per drop: reward to the house that completes the lane
TRUST_DROPS = 3
LOYALTY = 0.20               # share of contribution reinvested from drop 4
F_MONTHLY = 150000           # Rs fixed platform cost per month (placeholder)
CORRIDOR_TRIGGER = 0.70      # day-14 corridor merge when the route is >= 70% of the truck minimum
URGENT_COST_SHARE = 0.10     # express urgent run only if it costs <= 10% of the urgent orders
UPI123_LIMIT = 10000         # Rs per transaction (RBI, Oct 2024)

DOOR_THRESHOLD = DOOR / DOOR_SHARE
SCEN = ["Conservative", "Base", "Optimistic"]


def lane_value(s):
    cap = CAPTURE[s]
    nf = LANE["nonfarm"] * NONFARM_MONTH / 2 * cap
    fm = LANE["farm"] * FARM_MONTH / 2 * cap
    return nf, fm, BUSINESS_15D[s], nf + fm + BUSINESS_15D[s]


def route(local_lane, kg_lane, tier=1):
    n = math.ceil(TIER_KG[tier] / kg_lane)
    kg = n * kg_lane
    local = n * local_lane
    supplier = local * (1 - GAP - EXTRA[tier])
    freight = TRIP[tier]
    fpk = freight / kg
    lane_sup = local_lane * (1 - GAP - EXTRA[tier])
    before_lastmile = lane_sup * (1 + FEE + RESERVE) + kg_lane * fpk + 10 * KIT
    door = before_lastmile >= DOOR_THRESHOLD
    lastmile = n * (DOOR if door else 10 * CAPTAIN)
    handling = n * 10 * KIT + lastmile
    fee, res = FEE * supplier, RESERVE * supplier
    paid = supplier + freight + handling + fee + res
    return dict(n=n, kg=kg, local=local, supplier=supplier, freight=freight, fpk=fpk, door=door,
                handling=handling, hpct=handling / supplier, fee=fee, res=res, paid=paid,
                saving=local - paid, spct=(local - paid) / local, houses=n * 10,
                payload_ok=kg <= PAYLOAD[tier])


# ======================================================================================
# Model
# ======================================================================================
L, R = {}, {}
for s in SCEN:
    nf, fm, b, v = lane_value(s)
    L[s] = dict(nf=nf, fm=fm, b=b, v=v, kg=v / DENSITY)
    R[s] = route(v, v / DENSITY)
    if not R[s]["payload_ok"]:
        FAILS.append(f"{s}: payload exceeded")
    if R[s]["hpct"] > HANDLING_CEIL:
        FAILS.append(f"{s}: kitting + last mile above the published ceiling")

BASE = R["Base"]
HP, FPK = BASE["hpct"], BASE["fpk"]

ITEMS = {
    #             name                                    local    kg    gap
    "oil":       ("Edible oil, 5 L tin",                   880,   4.8,  0.095),
    "atta":      ("Atta, 10 kg",                           450,   10,   0.14),
    "rice":      ("Rice (non-PDS), 10 kg",                 550,   10,   0.14),
    "dal":       ("Toor dal, 1 kg",                        140,   1,    0.14),
    "sugar":     ("Sugar, 5 kg",                           230,   5,    0.10),
    "tea":       ("Tea, 250 g",                            130,   0.25, 0.15),
    "biscuit":   ("Biscuits, carton of 60 small packs",    300,   3,    0.15),
    "detergent": ("Detergent powder, 1 kg",                110,   1,    0.22),
    "soap":      ("Bath soap, 4-pack",                     160,   0.5,  0.22),
    "feed":      ("Cattle feed, 50 kg sack",               1400,  50,   0.18),
}


def ceiling(local, kg, gap, t=1):
    sup = local * (1 - gap - EXTRA[t])
    return sup * (1 + HANDLING_CEIL + FEE + RESERVE) + TRIP[t] / TIER_KG[t] * kg


def final(local, kg, gap):
    return local * (1 - gap) * (1 + HP + FEE + RESERVE) + FPK * kg


def first_tier(local, kg, gap):
    ok = [t for t in (1, 2, 3) if ceiling(local, kg, gap, t) <= local * (1 - EPS)]
    return ok[0] if ok else 0


ORDERS = {
    "H-01": ("Household", {"oil": 1, "atta": 1, "dal": 1}),
    "H-02": ("Household", {"atta": 1, "detergent": 1}),
    "H-03": ("Household", {"oil": 1, "tea": 1}),
    "H-04": ("Household", {"rice": 1, "dal": 2}),
    "H-05": ("Household", {"atta": 1, "soap": 1}),
    "H-06": ("Household", {"tea": 1, "detergent": 1, "soap": 1}),
    "H-07": ("Household", {"oil": 1}),
    "H-08": ("Farm household", {"feed": 0.5, "atta": 1}),
    "H-09": ("Farm household", {"feed": 0.5, "rice": 1, "dal": 1}),
    "H-10": ("Tea stall", {"tea": 8, "biscuit": 4, "oil": 2, "detergent": 1}),
}
ORDER_TEXT = {
    "H-01": "1 oil, 1 atta, 1 dal",
    "H-02": "1 atta, 1 detergent",
    "H-03": "1 oil, 1 tea",
    "H-04": "1 rice, 2 dal",
    "H-05": "1 atta, 1 soap",
    "H-06": "1 tea, 1 detergent, 1 soap",
    "H-07": "1 oil",
    "H-08": "½ feed sack (split with H-09), 1 atta",
    "H-09": "½ feed sack (split with H-08), 1 rice, 1 dal",
    "H-10": "8 tea, 4 biscuit cartons, 2 oil, 1 detergent",
}

# ======================================================================================
# Tables (exactly as they appear in README.md)
# ======================================================================================
TABLES = {}

# --- 13.2 one lane, one route ---------------------------------------------------------
rows = [
    ("Households buying through GramPool (share of their aggregable basket)",
     [f"{CAPTURE[s]:.0%}" for s in SCEN]),
    ("7 households, 15 days", [inr(L[s]["nf"]) for s in SCEN]),
    ("2 farm households, 15 days", [inr(L[s]["fm"]) for s in SCEN]),
    ("1 micro-business, 15 days", [inr(L[s]["b"]) for s in SCEN]),
    ("**One lane, 15 days (at local prices)**", [f"**{inr(L[s]['v'])}**" for s in SCEN]),
    ("Lane weight", [f"{r0(L[s]['kg'])} kg" for s in SCEN]),
    ("**Lanes needed to fill the 1,500 kg truck minimum**", [f"**{R[s]['n']}**" for s in SCEN]),
    ("Houses on the route", [str(R[s]["houses"]) for s in SCEN]),
    ("Route weight", [f"{r0(R[s]['kg']):,} kg" for s in SCEN]),
    ("Last mile", ["Door to door" if R[s]["door"] else "Lane captain drop" for s in SCEN]),
]
TABLES["lanes"] = "| | Conservative | Base | Optimistic |\n|---|---|---|---|\n" + "\n".join(
    f"| {a} | " + " | ".join(b) + " |" for a, b in rows)

# --- 13.3 open-book stack per route ---------------------------------------------------
disp = {}
for s in SCEN:
    r = R[s]
    d = dict(local=r0(r["local"]), sup=r0(r["supplier"]), fr=r0(r["freight"]), ha=r0(r["handling"]),
             fee=r0(r["fee"]), res=r0(r["res"]))
    d["paid"] = d["sup"] + d["fr"] + d["ha"] + d["fee"] + d["res"]
    d["save"] = d["local"] - d["paid"]
    check(f"{s}: displayed total paid vs exact", d["paid"], r["paid"], tol=2)
    disp[s] = d
rows = [
    ("Route order value at local prices", [inr(disp[s]["local"]) for s in SCEN]),
    ("Our purchase cost (85% of local price, blended)", [inr(disp[s]["sup"]) for s in SCEN]),
    ("Truck run", [f"{inr(disp[s]['fr'])} (₹{R[s]['fpk']:.2f}/kg)" for s in SCEN]),
    ("Kitting and last mile", [f"{inr(disp[s]['ha'])} ({R[s]['hpct']*100:.1f}%)" for s in SCEN]),
    ("Platform fee, 2.75%", [inr(disp[s]["fee"]) for s in SCEN]),
    ("Debt-Relief Reserve, 0.75%", [inr(disp[s]["res"]) for s in SCEN]),
    ("**Households pay**", [f"**{inr(disp[s]['paid'])}**" for s in SCEN]),
    ("**Saving against local prices**",
     [f"**{inr(disp[s]['save'])} ({disp[s]['save']/disp[s]['local']*100:.1f}%)**" for s in SCEN]),
    ("Saving per household per month", [inr(2 * NONFARM_MONTH / 2 * CAPTURE[s] * R[s]["spct"]) for s in SCEN]),
    ("Saving per farm household per month", [inr(2 * FARM_MONTH / 2 * CAPTURE[s] * R[s]["spct"]) for s in SCEN]),
    ("Saving per micro-business per month", [inr(2 * BUSINESS_15D[s] * R[s]["spct"]) for s in SCEN]),
]
TABLES["stack"] = "| Per route, per 15-day drop (Tier 1) | Conservative | Base | Optimistic |\n|---|---|---|---|\n" + "\n".join(
    f"| {a} | " + " | ".join(b) + " |" for a, b in rows)

# --- 13.4 tiers -----------------------------------------------------------------------
rows = []
for t in (1, 2, 3):
    r = route(L["Base"]["v"], L["Base"]["kg"], t)
    if not r["payload_ok"]:
        FAILS.append(f"tier {t}: payload")
    rows.append(f"| Tier {t} | {TIER_KG[t]:,} kg | {r['n']} ({r['houses']} houses) | {r0(r['kg']):,} kg | "
                f"{inr(TRIP[t])} | ₹{r['fpk']:.2f} | {EXTRA[t]*100:.1f} points | **{r['spct']*100:.1f}%** |")
TABLES["tiers"] = ("| Tier | Route minimum (paid) | Base-case lanes | Route weight | Truck run | Freight per kg "
                   "| Extra supplier discount | Saving |\n|---|---|---|---|---|---|---|---|\n" + "\n".join(rows))

# --- 13.5 items -----------------------------------------------------------------------
rows = []
for k, (name, local, kg, gap) in ITEMS.items():
    c = r0(ceiling(local, kg, gap))
    f = r0(final(local, kg, gap))
    ft = first_tier(local, kg, gap)
    if ft == 1:
        rows.append(f"| {name} | {inr(local)} | {gap*100:.1f}% | {inr(c)} | {inr(f)} | "
                    f"{inr(local - f)} ({(local - f)/local*100:.1f}%) | Yes |")
    else:
        rows.append(f"| {name} | {inr(local)} | {gap*100:.1f}% | {inr(c)} (above the local price) | — | — | "
                    f"No: offered from Tier {ft} |")
TABLES["items"] = ("| Item (illustrative local price) | Local price | Assumed gap | Tier-1 ceiling (blocked) | Final price "
                   "| Saving | Offered at Tier 1? |\n|---|---|---|---|---|---|---|\n" + "\n".join(rows))

# --- 13.6 example lane bill -------------------------------------------------------------
rows, tot = [], dict(local=0, blk=0, fin=0, kg=0.0)
for h, (kind, o) in ORDERS.items():
    loc = sum(ITEMS[i][1] * q for i, q in o.items())
    # published unit prices are whole rupees and the same for everyone (R2): a bill is unit price x quantity
    blk = sum(r0(ceiling(*ITEMS[i][1:])) * q for i, q in o.items())
    fin = sum(r0(final(*ITEMS[i][1:])) * q for i, q in o.items())
    kg = sum(ITEMS[i][2] * q for i, q in o.items())
    tot["local"] += loc; tot["blk"] += blk; tot["fin"] += fin; tot["kg"] += kg
    rows.append(f"| {h} | {kind} | {ORDER_TEXT[h]} | {inr(loc)} | {inr_p(blk)} | {inr_p(fin)} | {inr_p(blk - fin)} | "
                f"{inr_p(loc - fin)} ({(loc - fin)/loc*100:.1f}%) |")
unit_fin = sum(r0(final(*ITEMS[i][1:])) * q for _, o in ORDERS.values() for i, q in o.items())
check("lane bill: rows add up to unit prices x quantities", tot["fin"], unit_fin, tol=0)
exact_fin = sum(final(*ITEMS[i][1:]) * q for _, o in ORDERS.values() for i, q in o.items())
units = sum(q for _, o in ORDERS.values() for q in o.values())
check("lane bill: whole-rupee unit prices stay within ₹0.50 a unit of the exact formula", tot["fin"], exact_fin,
      tol=0.5 * units)
rows.append(f"| **Lane** | | | **{inr(tot['local'])}** | **{inr(tot['blk'])}** | **{inr(tot['fin'])}** | "
            f"**{inr(tot['blk'] - tot['fin'])}** | **{inr(tot['local'] - tot['fin'])} "
            f"({(tot['local'] - tot['fin'])/tot['local']*100:.1f}%)** |")
TABLES["bill"] = ("| House | Type | 15-day order | At local prices | Blocked in escrow (Tier-1 ceiling) | Final price "
                  "| Released at freeze | Saving |\n|---|---|---|---|---|---|---|---|\n" + "\n".join(rows))
LANE_KG = tot["kg"]
LANE_PAID = tot["fin"]
FEED_HALF = r0(final(*ITEMS["feed"][1:]) / 2)

# --- 13.7 platform ----------------------------------------------------------------------
P = {}
for s in SCEN:
    r, d = R[s], disp[s]
    p = dict(fee=d["fee"], partner=r0(PARTNER * d["paid"]), lock=LOCK_FEE, tel=TELECOM * r["houses"])
    p["contrib"] = p["fee"] + p["partner"] + p["lock"] - p["tel"]
    p["invest"] = WELCOME * r["houses"] + CLOSER * r["n"] * TRUST_DROPS
    p["perhouse"] = p["invest"] / r["houses"]
    p["payback"] = p["invest"] / p["contrib"]
    p["net"] = r0(p["contrib"] * (1 - LOYALTY))
    p["month"] = 2 * p["net"]
    p["routes"] = math.ceil(F_MONTHLY / p["month"])
    p["houses"] = p["routes"] * r["houses"]
    p["resm"] = 2 * d["res"]
    exact = FEE * r["supplier"] + PARTNER * r["paid"] + LOCK_FEE - TELECOM * r["houses"]
    check(f"{s}: displayed contribution vs exact", p["contrib"], exact, tol=2)
    P[s] = p
rows = [
    ("Platform fee", [inr(P[s]["fee"]) for s in SCEN]),
    ("Brand partner income (1% of sales)", [inr(P[s]["partner"]) for s in SCEN]),
    ("Supplier demand-lock fee", [inr(P[s]["lock"]) for s in SCEN]),
    ("Calls and SMS (₹4 per house)", [inr(-P[s]["tel"]) for s in SCEN]),
    ("**Contribution per drop**", [f"**{inr(P[s]['contrib'])}**" for s in SCEN]),
    ("Trust investment over drops 1–3 (welcome item ₹120 per house, closer reward ₹30 per lane per drop)",
     [f"{inr(P[s]['invest'])} ({inr(P[s]['perhouse'])} per house)" for s in SCEN]),
    ("Trust investment paid back after", [f"{P[s]['payback']:.1f} drops" for s in SCEN]),
    ("From drop 4: net per drop after 20% loyalty reinvestment", [inr(P[s]["net"]) for s in SCEN]),
    ("Net per route per month (2 drops)", [inr(P[s]["month"]) for s in SCEN]),
    ("**Routes to cover ₹1.5 lakh a month of fixed cost**", [f"**{P[s]['routes']}**" for s in SCEN]),
    ("Houses at break-even", [f"{P[s]['houses']:,}" for s in SCEN]),
    ("Debt-Relief Reserve built per route per month", [inr(P[s]["resm"]) for s in SCEN]),
    ("Working capital per route if suppliers give no credit", [inr(disp[s]["sup"]) for s in SCEN]),
]
TABLES["platform"] = "| Per route, per drop | Conservative | Base | Optimistic |\n|---|---|---|---|\n" + "\n".join(
    f"| {a} | " + " | ".join(b) + " |" for a, b in rows)

# ======================================================================================
# Inline numbers quoted in the README prose
# ======================================================================================
hh = RURAL_MPCE * HH_SIZE
INLINE = {
    "household spend": ("₹17,725", inr(hh)),
    "core basket share": ("20.2%", f"{CORE_BASKET/hh*100:.1f}%"),
    "cereal kg": ("40 kg", f"{r0(CEREAL_KG_PC*HH_SIZE)} kg"),
    "team claim share of spend": ("56%", f"{50000/10*2/hh*100:.0f}%"),
    "team claim kg per house": ("250 kg", f"{1250/10*2:.0f} kg"),
    "door threshold": ("₹15,000", inr(DOOR_THRESHOLD)),
    "corridor trigger": ("1,050 kg", f"{CORRIDOR_TRIGGER*TIER_KG[1]:,.0f} kg"),
    "urgent express min order": ("₹35,000", inr(TRIP[1] / URGENT_COST_SHARE)),
    "tier-1 freight ceiling": ("₹2.33 per kg", f"₹{TRIP[1]/TIER_KG[1]:.2f} per kg"),
    "example lane weight": ("156.5 kg", f"{LANE_KG:.1f} kg"),
    "example lane paid": ("₹11,653", inr(LANE_PAID)),
    "example lane short of door": ("₹3,347", inr(DOOR_THRESHOLD - LANE_PAID)),
    "feed half": ("₹658", inr(FEED_HALF)),
    "base saving": ("6.9%", f"{BASE['spct']*100:.1f}%"),
    "base freight per kg": ("₹2.12", f"₹{BASE['fpk']:.2f}"),
    "base handling": ("1.9%", f"{BASE['hpct']*100:.1f}%"),
    "base lanes": ("8 lanes", f"{BASE['n']} lanes"),
    "base routes to break even": ("30 routes", f"{P['Base']['routes']} routes"),
    "trust per house": ("₹129", inr(P["Base"]["perhouse"])),
    "upi123 limit": ("₹10,000", inr(UPI123_LIMIT)),
}

# ======================================================================================
# Check README
# ======================================================================================
if __name__ == "__main__":
    args = sys.argv[1:]
    if "--print" in args:
        for k, v in TABLES.items():
            print(f"\n<!-- table: {k} -->\n{v}\n")
        sys.exit(0)
    path = Path(args[args.index("--readme") + 1]) if "--readme" in args else Path(__file__).resolve().parent.parent / "README.md"
    text = path.read_text(encoding="utf-8")
    print(f"\nChecking {path}")
    for k, v in TABLES.items():
        ok = v in text
        print(f"  [{'OK  ' if ok else 'FAIL'}] table '{k}' appears in README")
        if not ok:
            FAILS.append(f"table {k}")
            print(v)
    for k, (shown, computed) in INLINE.items():
        ok = shown == computed and shown in text
        print(f"  [{'OK  ' if ok else 'FAIL'}] {k}: README says {shown}, model gives {computed}")
        if not ok:
            FAILS.append(k)
    print()
    if FAILS:
        print("FAILED CHECKS:", *FAILS, sep="\n  - ")
        sys.exit(1)
    print("All checks passed.")
