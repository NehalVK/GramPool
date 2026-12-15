"""Every product in the catalogue has a picture and an emoji in the app, and the pictures are safe to ship.

The pictures are drawn by tools/product_pictures/make.py into frontend/src/assets/products/; the emojis are listed
in emoji.json beside them. A new product type in the catalogue needs both, or the shop shows a plain icon.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.catalog import data as D

ART = Path(__file__).resolve().parents[2] / "frontend" / "src" / "assets" / "products"
pytestmark = pytest.mark.skipif(not ART.is_dir(), reason="the frontend sources are not here (backend-only copy)")


def test_every_product_type_has_a_picture_and_an_emoji():
    emoji = json.loads((ART / "emoji.json").read_text(encoding="utf-8"))
    no_picture = [t for t in D.TYPES if not (ART / f"{t}.svg").is_file()]
    no_emoji = [t for t in D.TYPES if not emoji.get(t)]
    assert not no_picture, f"product types without a picture: {no_picture} (run tools/product_pictures/make.py)"
    assert not no_emoji, f"product types without an emoji in emoji.json: {no_emoji}"
    unknown = [t for t in emoji if t not in D.TYPES]
    assert not unknown, f"emoji.json lists types the catalogue does not have: {unknown}"


def test_pack_pictures_belong_to_real_packs():
    """sunflower-oil.tin.svg is only there because some sunflower oil really comes in a tin."""
    packs = {(s["type"], s["measure"][2]) for s in D.SKUS}
    for f in ART.glob("*.*.svg"):
        t, pack = f.name[:-4].split(".", 1)
        assert (t, pack) in packs, f"{f.name}: no {t} is sold in a {pack}"


def test_pictures_are_small_self_contained_and_credited():
    files = list(ART.glob("*.svg"))
    assert len(files) >= len(D.TYPES)
    for f in files:
        svg = f.read_text(encoding="utf-8")
        assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>"), f.name
        assert "Microsoft Corporation, MIT licence" in svg, f"{f.name}: the Fluent Emoji credit is missing"
        # nothing fetched from elsewhere, no scripts: a picture is only shapes
        assert not re.search(r"https?://(?!www\.w3\.org/)", svg), f"{f.name} points outside the file"
        assert "<script" not in svg and "<image" not in svg and "<text" not in svg, f.name
        assert f.stat().st_size < 40_000, f"{f.name} is {f.stat().st_size} bytes: too heavy for a village phone"
