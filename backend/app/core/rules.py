"""Published rules and parameters. One place, no magic numbers elsewhere.

Group and truck settings below are defaults: an admin can change them in Settings (stored in the database).
"""
from decimal import Decimal as D

# Truck tiers: paid kg on a truck run, run cost, payload, extra supplier discount (share of the village price)
TIER_KG = {1: 1500, 2: 3000, 3: 5000}
TRIP_RS = {1: 3500, 2: 5500, 3: 7500}
PAYLOAD_KG = {1: 2000, 2: 3500, 3: 6000}
EXTRA = {1: D("0"), 2: D("0.015"), 3: D("0.03")}

# Open-book price components
KIT_RS = 15                 # per sealed bag: packing, bag, seal, label
DOOR_RS = 150               # per group for the door-to-door sweep
HANDLING_CEIL = D("0.04")   # published ceiling for kitting + last mile, as a share of the supplier's price
FEE = D("0.0275")           # platform fee
RESERVE = D("0.0075")       # Debt-Relief Reserve
EPS = D("0.01")             # Never-Worse margin: at least 1% below the village price

# Dynamic groups (defaults; admin-editable)
GROUP_DEFAULTS = {
    "group_radius_m": 1000,        # houses within this distance of a group's centre share one delivery sweep
    "group_threshold_rs": 15000,   # a group's paid orders must reach this for door-to-door delivery
    "group_max_houses": 60,        # largest group one sweep serves
    "truck_min_kg": 1500,          # no truck leaves with less paid weight (solo-dispatch lock)
    "pool_days": 15,               # after this, each household chooses: wait 15 more days or a refund
    "speed_kmh": 25,               # planning speed for estimated truck positions
    "minutes_per_house": 3,        # planned time at each door
}

# Pool and choices
WAIT_CHOICE_H = 48          # no answer to "wait or refund?" within this = refund
LAST_CALL_H = 0             # a run freezes when it is confirmed (the hub confirms only full trucks)

# Handover and recovery
DELIVERY_WINDOW_H = 48      # problems can be reported this long after delivery
HOUSEHOLD_CHOICE_H = 48     # replace or refund; no answer = refund
REFUND_APPROVAL_RS = 1000   # a refund above this (or any seller-fault refund) needs an admin's approval
GPS_FRESH_S = 180           # truck GPS older than this: show the estimated position instead

# Payments (test mode until a payment partner is connected)
ORDER_MAX_RS = 100000       # one order, one payment; payments are never split to fit a limit
PAYMENT_METHODS = ("upi_test",)

# Agents and nudges
NUDGE_GAP_DAYS = 7          # at most one nudge per household per week
NUDGE_AT_SHARE = 0.8        # nudge neighbours when a group is at 80% of its threshold
QUIET_HOURS = (21, 7)       # no calls or SMS nudges from 21:00 to 07:00 (India time)
PO_REMIND_H = 12            # seller has not confirmed a purchase order: remind
PO_SWITCH_H = 24            # still not confirmed: propose another seller (needs approval)

# Accounts: phone number and a one-time code, no passwords
OTP_DIGITS = 6
OTP_TTL_S = 300             # a code works for 5 minutes
OTP_MAX_TRIES = 5           # wrong codes before the code is cancelled
OTP_MAX_SENDS = 5           # codes per phone number per 15 minutes
SESSION_DAYS = 30
ROLES = ("buyer", "helper", "seller", "hub", "admin")
SELF_SIGNUP = ("buyer", "helper", "seller")

# Sellers and the hub: consignment stock stays the seller's until a paid order takes it
STORAGE_PCT_PER_15D = D("0.005")   # storage fee: 0.5% of the seller's price per 15 days on the shelf
CONSIGN_MAX_DAYS = 90              # unsold stock goes back to the seller after 90 days
MIN_LIFE_LEFT_DAYS = 60            # stock is not picked with less than 60 days of shelf life left
SELLER_PAYOUT_DAYS = 2             # paid two days after the households on the run confirm their bags

PUBLISHED = {
    "tiers": {t: {"min_kg": TIER_KG[t], "trip_rs": TRIP_RS[t], "payload_kg": PAYLOAD_KG[t],
                  "extra_discount": float(EXTRA[t])} for t in TIER_KG},
    "kit_rs": KIT_RS, "door_rs": DOOR_RS, "handling_ceiling": float(HANDLING_CEIL), "fee": float(FEE),
    "reserve": float(RESERVE), "eps": float(EPS), "refund_approval_rs": REFUND_APPROVAL_RS,
    "storage_pct_per_15d": float(STORAGE_PCT_PER_15D), "consign_max_days": CONSIGN_MAX_DAYS,
    "min_life_left_days": MIN_LIFE_LEFT_DAYS, "seller_payout_days": SELLER_PAYOUT_DAYS,
}
