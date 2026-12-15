"""Tables. Money is always in paise (integers). Times are UTC.

Who owns what:
- a User signs in with a phone number and has exactly one role: buyer, helper, seller, hub or admin;
- a Household is a delivery point: a buyer's own home, or a person a helper orders for;
- an Order belongs to one household and is paid into one EscrowEntry by the person who paid;
- a Run is one truck load (one batch: one price per item for everyone on it).
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, now


def _id() -> Mapped[str]:
    return mapped_column(String(32), primary_key=True)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime, default=now, nullable=False)


# --------------------------------------------------------------------------------------------------- accounts
class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = _id()
    phone: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(12))                 # buyer | helper | seller | hub | admin
    name: Mapped[str] = mapped_column(String(80), default="")
    language: Mapped[str] = mapped_column(String(2), default="en")
    status: Mapped[str] = mapped_column(String(12), default="active")   # active | suspended
    hub_id: Mapped[Optional[str]] = mapped_column(ForeignKey("hubs.id"), nullable=True)
    notify_sms: Mapped[bool] = mapped_column(Boolean, default=True)
    demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created()
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class OtpCode(Base):
    __tablename__ = "otp_codes"
    id: Mapped[str] = _id()
    phone: Mapped[str] = mapped_column(String(16), index=True)
    role: Mapped[str] = mapped_column(String(12))
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    tries: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = _created()


class AuthSession(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = _created()
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    last_used_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    agent: Mapped[str] = mapped_column(String(160), default="")


class Invite(Base):
    """Admins invite hub supervisors (and other admins) by phone number."""
    __tablename__ = "invites"
    id: Mapped[str] = _id()
    phone: Mapped[str] = mapped_column(String(16), index=True)
    role: Mapped[str] = mapped_column(String(12))                 # hub | admin
    hub_id: Mapped[Optional[str]] = mapped_column(ForeignKey("hubs.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(80), default="")
    invited_by: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = _created()
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


# --------------------------------------------------------------------------------------------------- places
class Hub(Base):
    __tablename__ = "hubs"
    id: Mapped[str] = _id()
    name: Mapped[str] = mapped_column(String(80))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    place_name: Mapped[str] = mapped_column(String(200), default="")
    radius_km: Mapped[float] = mapped_column(Float, default=40.0)   # households farther away are not served yet
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _created()


class Truck(Base):
    __tablename__ = "trucks"
    id: Mapped[str] = _id()
    hub_id: Mapped[str] = mapped_column(ForeignKey("hubs.id"), index=True)
    name: Mapped[str] = mapped_column(String(40))                 # number plate or nickname
    capacity_kg: Mapped[int] = mapped_column(Integer, default=2000)
    status: Mapped[str] = mapped_column(String(12), default="idle")   # idle | busy
    lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gps_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    speed_kmh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _created()


class Household(Base):
    """A delivery point. kind=self: a buyer's (or helper's) own home. kind=helped: a person a helper orders for."""
    __tablename__ = "households"
    id: Mapped[str] = _id()
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(8), default="self")
    name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(16), default="")
    language: Mapped[str] = mapped_column(String(2), default="en")
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    accuracy_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    place_name: Mapped[str] = mapped_column(String(200), default="")
    address_line: Mapped[str] = mapped_column(String(200), default="")
    landmark: Mapped[str] = mapped_column(String(120), default="")
    pincode: Mapped[str] = mapped_column(String(6), default="")
    hub_id: Mapped[Optional[str]] = mapped_column(ForeignKey("hubs.id"), nullable=True, index=True)
    notify: Mapped[str] = mapped_column(String(16), default="sms")      # app | sms | sms_call
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    demo: Mapped[bool] = mapped_column(Boolean, default=False)
    nudged_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = _created()


# --------------------------------------------------------------------------------------------------- catalogue
class ProductType(Base):
    __tablename__ = "product_types"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    aisle: Mapped[str] = mapped_column(String(20), index=True)
    names: Mapped[dict] = mapped_column(JSON)                      # {"en", "kn", "hi"}
    data: Mapped[dict] = mapped_column(JSON)                       # search words, gates, icon, colour, HSN, GST, shelf


class Sku(Base):
    __tablename__ = "skus"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    type_id: Mapped[str] = mapped_column(ForeignKey("product_types.id"), index=True)
    brand: Mapped[str] = mapped_column(String(60), default="")
    variant: Mapped[str] = mapped_column(String(80), default="")
    grams: Mapped[int] = mapped_column(Integer)                    # shipping weight
    mrp_rs: Mapped[int] = mapped_column(Integer, default=0)
    local_rs: Mapped[int] = mapped_column(Integer)                 # verified village price (Never-Worse benchmark)
    gap: Mapped[float] = mapped_column(Float, default=0.15)
    status: Mapped[str] = mapped_column(String(12), default="live")    # live | review | rejected | paused
    proposed_by: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)   # seller id for new SKUs
    data: Mapped[dict] = mapped_column(JSON)                       # pack, measure, maker, origin, specs, sack, partner
    created_at: Mapped[datetime] = _created()


class Seller(Base):
    __tablename__ = "sellers"
    id: Mapped[str] = _id()
    user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True, unique=True)
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20), default="brand")   # brand | mill | fpo | shg | distributor | farmer | online
    state: Mapped[str] = mapped_column(String(12), default="draft")  # draft | submitted | approved | rejected
    profile: Mapped[dict] = mapped_column(JSON, default=dict)      # legal name, address, GSTIN, FSSAI, PAN/bank last 4
    review_note: Mapped[str] = mapped_column(Text, default="")
    sample: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created()


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (UniqueConstraint("seller_id", "sku_id"),)
    id: Mapped[str] = _id()
    seller_id: Mapped[str] = mapped_column(ForeignKey("sellers.id"), index=True)
    sku_id: Mapped[str] = mapped_column(ForeignKey("skus.id"), index=True)
    t1_paise: Mapped[int] = mapped_column(Integer)
    t2_paise: Mapped[int] = mapped_column(Integer)
    t3_paise: Mapped[int] = mapped_column(Integer)
    cap_units: Mapped[int] = mapped_column(Integer, default=500)    # most units per truck run
    lead_days: Mapped[int] = mapped_column(Integer, default=2)
    delivery: Mapped[str] = mapped_column(String(12), default="to_order")   # to_order | hub_stock
    case_units: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(12), default="live")  # review | live | paused | rejected
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


# --------------------------------------------------------------------------------------------------- orders and money
class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = _id()
    household_id: Mapped[str] = mapped_column(ForeignKey("households.id"), index=True)
    placed_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    hub_id: Mapped[Optional[str]] = mapped_column(ForeignKey("hubs.id"), nullable=True, index=True)
    # cart | paid | frozen | packed | out | delivered | refunded | problem
    state: Mapped[str] = mapped_column(String(12), default="cart", index=True)
    run_id: Mapped[Optional[str]] = mapped_column(ForeignKey("runs.id"), nullable=True, index=True)
    ceiling_paise: Mapped[int] = mapped_column(Integer, default=0)
    final_paise: Mapped[int] = mapped_column(Integer, default=0)
    kg: Mapped[float] = mapped_column(Float, default=0)
    delivery_code: Mapped[str] = mapped_column(String(4), default="")
    anon_id: Mapped[str] = mapped_column(String(8), default="")      # fresh batch ID shown on the public list
    pay_token: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, unique=True)
    pay_link_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    deadline_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    wait_choice: Mapped[str] = mapped_column(String(8), default="")  # "" | asked | wait | refund
    wait_asked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = _created()
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    frozen_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    demo: Mapped[bool] = mapped_column(Boolean, default=False)


class OrderLine(Base):
    __tablename__ = "order_lines"
    __table_args__ = (UniqueConstraint("order_id", "sku_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    sku_id: Mapped[str] = mapped_column(ForeignKey("skus.id"))
    qty: Mapped[int] = mapped_column(Integer)
    ceiling_paise: Mapped[int] = mapped_column(Integer, default=0)   # per unit, blocked at payment
    final_paise: Mapped[int] = mapped_column(Integer, default=0)     # per unit, fixed when the truck is confirmed
    filled: Mapped[int] = mapped_column(Integer, default=0)          # units actually bought for this order
    problem_qty: Mapped[int] = mapped_column(Integer, default=0)
    refunded_qty: Mapped[int] = mapped_column(Integer, default=0)
    seller_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)


class EscrowEntry(Base):
    __tablename__ = "escrow"
    id: Mapped[str] = _id()
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), unique=True)
    payer_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    payer_phone: Mapped[str] = mapped_column(String(16), default="")    # who paid (refunds go back to them)
    method: Mapped[str] = mapped_column(String(16), default="upi_test")
    held_paise: Mapped[int] = mapped_column(Integer, default=0)      # total ever put in
    released_paise: Mapped[int] = mapped_column(Integer, default=0)  # paid out to GramPool for confirmed goods
    refunded_paise: Mapped[int] = mapped_column(Integer, default=0)  # returned to the payer
    state: Mapped[str] = mapped_column(String(12), default="held")   # held | released | refunded | closed
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class EscrowMove(Base):
    __tablename__ = "escrow_moves"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    escrow_id: Mapped[str] = mapped_column(ForeignKey("escrow.id"), index=True)
    kind: Mapped[str] = mapped_column(String(8))                    # hold | refund | release
    paise: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(200))
    approval_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    ledger_seq: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = _created()


class LedgerEvent(Base):
    """Append-only, hash-chained. Editing any row breaks every hash after it."""
    __tablename__ = "ledger"
    seq: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    type: Mapped[str] = mapped_column(String(40), index=True)
    payload: Mapped[dict] = mapped_column(JSON)
    ts: Mapped[str] = mapped_column(String(32))
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64), unique=True)


class Counter(Base):
    __tablename__ = "counters"
    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[int] = mapped_column(Integer, default=0)


# --------------------------------------------------------------------------------------------------- runs, hub, delivery
class Run(Base):
    """One truck load. Confirming it freezes every order on it: one final price per item for everyone."""
    __tablename__ = "runs"
    id: Mapped[str] = _id()
    number: Mapped[int] = mapped_column(Integer)
    hub_id: Mapped[str] = mapped_column(ForeignKey("hubs.id"), index=True)
    truck_id: Mapped[Optional[str]] = mapped_column(ForeignKey("trucks.id"), nullable=True)
    # confirmed | packing | loaded | on_route | done | cancelled
    state: Mapped[str] = mapped_column(String(12), default="confirmed", index=True)
    tier: Mapped[int] = mapped_column(Integer, default=1)
    kg: Mapped[float] = mapped_column(Float, default=0)
    value_paise: Mapped[int] = mapped_column(Integer, default=0)
    trip_rs: Mapped[int] = mapped_column(Integer, default=0)
    handling_pct: Mapped[float] = mapped_column(Float, default=0)
    prices: Mapped[dict] = mapped_column(JSON, default=dict)       # sku -> {final_paise, parts, seller}
    stops: Mapped[list] = mapped_column(JSON, default=list)        # ordered groups: centroid, households, planned minutes
    path: Mapped[list] = mapped_column(JSON, default=list)         # [[lat, lng], ...] hub -> houses -> hub
    distance_km: Mapped[float] = mapped_column(Float, default=0)
    confirmed_by: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[datetime] = _created()
    dispatched_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    done_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    id: Mapped[str] = _id()
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    seller_id: Mapped[str] = mapped_column(ForeignKey("sellers.id"), index=True)
    source: Mapped[str] = mapped_column(String(12), default="to_order")   # to_order | hub_stock
    lines: Mapped[list] = mapped_column(JSON, default=list)        # [{sku_id, units, unit_paise}]
    received: Mapped[dict] = mapped_column(JSON, default=dict)     # sku -> {good, damaged, short}
    state: Mapped[str] = mapped_column(String(12), default="sent")  # sent | confirmed | received
    created_at: Mapped[datetime] = _created()
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    received_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    reminded_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Bag(Base):
    __tablename__ = "bags"
    id: Mapped[str] = _id()
    label: Mapped[str] = mapped_column(String(20))                 # printed: run number and bag number
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), index=True)
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), unique=True)
    household_id: Mapped[str] = mapped_column(ForeignKey("households.id"))
    stop_index: Mapped[int] = mapped_column(Integer, default=0)
    seq: Mapped[int] = mapped_column(Integer, default=0)           # delivery order on the route
    # to_pack | sealed | loaded | out | delivered | returned
    state: Mapped[str] = mapped_column(String(12), default="to_pack")
    expected_g: Mapped[int] = mapped_column(Integer, default=0)
    checked_g: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    seal_no: Mapped[str] = mapped_column(String(20), default="")
    packed_by: Mapped[str] = mapped_column(String(32), default="")
    sealed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    delivered_how: Mapped[str] = mapped_column(String(12), default="")    # code | app
    note: Mapped[str] = mapped_column(String(200), default="")


class Shipment(Base):
    """A seller sends stock to the hub on consignment: it stays the seller's until a paid order takes it."""
    __tablename__ = "shipments"
    id: Mapped[str] = _id()
    seller_id: Mapped[str] = mapped_column(ForeignKey("sellers.id"), index=True)
    hub_id: Mapped[str] = mapped_column(ForeignKey("hubs.id"))
    lines: Mapped[list] = mapped_column(JSON)                      # [{sku_id, units, best_before}]
    state: Mapped[str] = mapped_column(String(12), default="announced")   # announced | received
    eta: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    vehicle: Mapped[str] = mapped_column(String(40), default="")
    checked: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = _created()
    received_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class StockLot(Base):
    __tablename__ = "stock_lots"
    id: Mapped[str] = _id()
    seller_id: Mapped[str] = mapped_column(ForeignKey("sellers.id"), index=True)
    hub_id: Mapped[str] = mapped_column(ForeignKey("hubs.id"), index=True)
    sku_id: Mapped[str] = mapped_column(ForeignKey("skus.id"), index=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"))
    units_in: Mapped[int] = mapped_column(Integer)
    on_shelf: Mapped[int] = mapped_column(Integer)
    reserved: Mapped[dict] = mapped_column(JSON, default=dict)     # run_id -> units
    picked: Mapped[int] = mapped_column(Integer, default=0)
    returned: Mapped[int] = mapped_column(Integer, default=0)
    best_before: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    return_by: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = _created()


class Payout(Base):
    __tablename__ = "payouts"
    id: Mapped[str] = _id()
    seller_id: Mapped[str] = mapped_column(ForeignKey("sellers.id"), index=True)
    po_id: Mapped[str] = mapped_column(ForeignKey("purchase_orders.id"), unique=True)
    gross_paise: Mapped[int] = mapped_column(Integer)
    storage_paise: Mapped[int] = mapped_column(Integer, default=0)
    net_paise: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(8), default="held")   # held | due | paid
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = _created()


# --------------------------------------------------------------------------------------------------- recovery and agents
class Case(Base):
    __tablename__ = "cases"
    id: Mapped[str] = _id()
    kind: Mapped[str] = mapped_column(String(12))                  # damaged | missing | wrong | quality | short | not_home
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.id"), index=True)
    items: Mapped[list] = mapped_column(JSON, default=list)        # [{sku_id, qty}]
    text: Mapped[str] = mapped_column(Text, default="")
    fault: Mapped[str] = mapped_column(String(12), default="")     # seller | transport | household | unknown
    choice: Mapped[str] = mapped_column(String(8), default="")     # replace | refund
    state: Mapped[str] = mapped_column(String(12), default="open")
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    opened_by: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[datetime] = _created()
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[str] = _id()
    kind: Mapped[str] = mapped_column(String(16))                  # refund | seller_switch | write_off
    subject: Mapped[str] = mapped_column(String(32))               # case or PO id
    amount_paise: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str] = mapped_column(Text)
    proposed_by: Mapped[str] = mapped_column(String(40))
    state: Mapped[str] = mapped_column(String(10), default="pending")   # pending | approved | denied
    decided_by: Mapped[str] = mapped_column(String(32), default="")
    note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = _created()
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[str] = _id()
    agent: Mapped[str] = mapped_column(String(20), index=True)
    subject: Mapped[str] = mapped_column(String(40), index=True)
    goal: Mapped[str] = mapped_column(String(200))
    state: Mapped[str] = mapped_column(String(10), default="running")   # running | waiting | done | escalated
    step: Mapped[str] = mapped_column(String(30), default="start")
    memory: Mapped[dict] = mapped_column(JSON, default=dict)
    next_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class AgentStep(Base):
    __tablename__ = "agent_steps"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True)
    level: Mapped[str] = mapped_column(String(2))                  # A0 inform | A1 reversible | A2 approval | A3 never
    action: Mapped[str] = mapped_column(String(40))
    detail: Mapped[str] = mapped_column(Text)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _created()


# --------------------------------------------------------------------------------------------------- messages, settings
class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = _id()
    user_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    household_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    to_phone: Mapped[str] = mapped_column(String(16), default="")
    channel: Mapped[str] = mapped_column(String(12))               # sms | missed_call | app
    template: Mapped[str] = mapped_column(String(30))
    lang: Mapped[str] = mapped_column(String(2), default="en")
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="queued")   # queued | sent | logged | failed | read
    provider: Mapped[str] = mapped_column(String(12), default="")
    error: Mapped[str] = mapped_column(String(200), default="")
    ref: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[datetime] = _created()
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)


class GeoCache(Base):
    __tablename__ = "geo_cache"
    key: Mapped[str] = mapped_column(String(160), primary_key=True)
    result: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = _created()


class ApiCache(Base):
    """Answers from outside services kept for a while (road routes for a truck, translations of problem reports).
    Losing this table loses nothing important: every value can be fetched again."""
    __tablename__ = "api_cache"
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = _created()


class LiveEvent(Base):
    """Serverless hosting: each live update is also written beside the data, so every running copy of the site can
    pass it on to the screens connected to it (a copy only knows its own screens). Kept for five minutes."""
    __tablename__ = "live_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    origin: Mapped[str] = mapped_column(String(40))
    audience: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)


class Lease(Base):
    """Only one background worker acts at a time, even with several server processes."""
    __tablename__ = "leases"
    name: Mapped[str] = mapped_column(String(20), primary_key=True)
    holder: Mapped[str] = mapped_column(String(40))
    expires_at: Mapped[datetime] = mapped_column(DateTime)


Index("ix_orders_hub_state", Order.hub_id, Order.state)
