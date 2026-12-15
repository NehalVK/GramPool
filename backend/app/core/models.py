"""The catalogue item as pricing and search see it (built from the product type and the SKU rows)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict


class Item(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: dict[str, str]
    pack: dict[str, str] = {}
    grams: int
    local_rs: int                  # verified village price (the Never-Worse benchmark)
    gap: float                     # sample gap between the village price and a supplier's price
    category: str = "staple"
    card: str = ""
    color: str = "#166534"
    icon: str = "Package"
    aliases: list[str] = []
    sack: bool = False
    licensed: bool = False
    grade: str = "single"
    shelf_days: int = 365
    b: float = 0.0                 # quality-expenditure elasticity (Rags and Riches, Table 10)
    price_controlled: bool = False
    small_pack_cheaper: bool = False
    partner_deal: bool = False
    fresh: bool = False            # fruits and vegetables: bought the day before delivery, never stocked at the hub
    unit_words: list[str] = []
    type_id: str = ""
    aisle: str = ""
    brand: str = ""
    variant: str = ""
    measure: dict = {}
    mrp_rs: int = 0
    hsn: str = ""
    gst_pct: float = 0
    maker: str = ""
    origin: str = "India"
    care: str = ""
    veg: bool = True
    specs: dict[str, str] = {}
    status: str = "live"
    seller_id: Optional[str] = None
