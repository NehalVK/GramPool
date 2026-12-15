#!/usr/bin/env python3
"""Draw one picture for every product in the shop.

    python tools/product_pictures/make.py            # writes frontend/src/assets/products/*.svg
    python tools/product_pictures/make.py --preview /tmp/pictures.html

One file per product type (tomato.svg, toor-dal.svg ...), plus <type>.<pack>.svg where the same product comes in a
pack that looks different (sunflower-oil.tin.svg for the 5 L tin, toothpaste.tube.svg ...). The shop picks the file
from the product's type and pack (frontend/src/components/ProductPicture.tsx).

- Fruit, vegetables and the small pictures on the labels are Fluent Emoji by Microsoft Corporation (MIT licence, see
  LICENSE-fluent-emoji.txt), copied into fluent_emoji.json.
- The packs (pouch, tin, jar, bottle, bag, sack, packet, box, bars, tubes) and the fruit and vegetables Fluent Emoji
  does not have (beans, okra, cabbage, cauliflower, papaya ...) are drawn here.
- No company's name, logo or pack design is copied: every brand of a product shares one plain picture.

Standard library only. The pack shapes come from the catalogue (backend/app/catalog/data.py).
"""
from __future__ import annotations

import argparse
import html
import importlib.util
import json
import math
import random
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "frontend" / "src" / "assets" / "products"
CREDIT = "<!-- GramPool product picture. Fruit, vegetable and label art: Fluent Emoji (c) Microsoft Corporation, MIT licence. -->"


def catalogue():
    spec = importlib.util.spec_from_file_location("catalogue_data", ROOT / "backend" / "app" / "catalog" / "data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FLUENT = json.loads((HERE / "fluent_emoji.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------ colour helpers
def _rgb(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def mix(a: str, b: str, t: float) -> str:
    x, y = _rgb(a), _rgb(b)
    return "#" + "".join(f"{round(x[i] + (y[i] - x[i]) * t):02x}" for i in range(3))


def light(c: str, t: float = 0.3) -> str:
    return mix(c, "#ffffff", t)


def dark(c: str, t: float = 0.25) -> str:
    return mix(c, "#000000", t)


def n(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


# ------------------------------------------------------------------------------------------------ the picture
class Pic:
    """One SVG picture on a 96 x 96 canvas: gradients and Fluent symbols go to <defs>, shapes to the body."""

    def __init__(self) -> None:
        self.defs: list[str] = []
        self.body: list[str] = []
        self.count = 0
        self.symbols: dict[str, str] = {}

    def gid(self, prefix: str = "g") -> str:
        self.count += 1
        return f"{prefix}{self.count}"

    def _stops(self, stops) -> str:
        out = []
        for s in stops:
            off, col = s[0], s[1]
            op = f' stop-opacity="{n(s[2])}"' if len(s) > 2 else ""
            out.append(f'<stop offset="{n(off)}" stop-color="{col}"{op}/>')
        return "".join(out)

    def lin(self, stops, x1=0, y1=0, x2=0, y2=1) -> str:
        i = self.gid()
        self.defs.append(f'<linearGradient id="{i}" x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}">'
                         f"{self._stops(stops)}</linearGradient>")
        return f"url(#{i})"

    def rad(self, stops, cx=0.38, cy=0.32, r=0.75, fx=None, fy=None) -> str:
        i = self.gid()
        f = f' fx="{n(fx)}" fy="{n(fy)}"' if fx is not None else ""
        self.defs.append(f'<radialGradient id="{i}" cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}"{f}>'
                         f"{self._stops(stops)}</radialGradient>")
        return f"url(#{i})"

    def clip(self, shape: str) -> str:
        i = self.gid("c")
        self.defs.append(f'<clipPath id="{i}">{shape}</clipPath>')
        return f"url(#{i})"

    def hue(self, degrees: float, saturate: float = 1.0) -> str:
        i = self.gid("f")
        sat = f'<feColorMatrix type="saturate" values="{n(saturate)}"/>' if saturate != 1 else ""
        self.defs.append(f'<filter id="{i}" color-interpolation-filters="sRGB">'
                         f'<feColorMatrix type="hueRotate" values="{n(degrees)}"/>{sat}</filter>')
        return i

    def tint(self, r: float, g: float, b: float) -> str:
        """Multiply the colours: (1, .85, .15) turns white petals mustard-yellow."""
        i = self.gid("f")
        self.defs.append(f'<filter id="{i}" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" '
                         f'values="{n(r)} 0 0 0 0 0 {n(g)} 0 0 0 0 0 {n(b)} 0 0 0 0 0 1 0"/></filter>')
        return i

    def add(self, s: str) -> None:
        self.body.append(s)

    def fluent(self, name: str, x: float, y: float, size: float, style: str = "flat", flt: str | None = None,
               rotate: float = 0, flip: bool = False) -> None:
        key = f"{style}:{name}"
        if key not in self.symbols:
            sid = self.gid("m")
            d = FLUENT[style][name]
            body = re.sub(r'id="([^"]+)"', lambda m: f'id="{sid}{m.group(1)}"', d["body"])
            body = re.sub(r"url\(#([^)]+)\)", lambda m: f"url(#{sid}{m.group(1)})", body)
            body = re.sub(r'href="#([^"]+)"', lambda m: f'href="#{sid}{m.group(1)}"', body)
            self.defs.append(f'<symbol id="{sid}" viewBox="0 0 {d["w"]} {d["h"]}">{body}</symbol>')
            self.symbols[key] = sid
            USED.add(key)
        f = f' filter="url(#{flt})"' if flt else ""
        tr = []
        cx, cy = x + size / 2, y + size / 2
        if rotate:
            tr.append(f"rotate({n(rotate)} {n(cx)} {n(cy)})")
        if flip:
            tr.append(f"translate({n(2 * cx)} 0) scale(-1 1)")
        t = f' transform="{" ".join(tr)}"' if tr else ""
        self.add(f'<use xlink:href="#{self.symbols[key]}" x="{n(x)}" y="{n(y)}" width="{n(size)}" height="{n(size)}"{f}{t}/>')

    def svg(self) -> str:
        return ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 96 96">'
                f'{CREDIT}<defs>{"".join(self.defs)}</defs>{"".join(self.body)}</svg>\n')


USED: set[str] = set()


def place(p: Pic, motif: tuple, cx: float, cy: float) -> None:
    """Put a label picture (name, style, size[, filter]) centred on (cx, cy)."""
    name, style, size = motif[:3]
    p.fluent(name, cx - size / 2, cy - size / 2, size, style, flt=motif[3] if len(motif) > 3 else None)


def shadow(p: Pic, cx=48, cy=87.5, rx=31, ry=5.5, o=0.26) -> None:
    g = p.rad([(0, "#1f1300", o), (1, "#1f1300", 0)], cx=0.5, cy=0.5, r=0.5)
    p.add(f'<ellipse cx="{n(cx)}" cy="{n(cy)}" rx="{n(rx)}" ry="{n(ry)}" fill="{g}"/>')


def side_shade(p: Pic, base: str, edge=0.28, mid=0.16) -> str:
    """Round-object shading from left to right: dark edge, lit middle, darker right edge."""
    return p.lin([(0, dark(base, edge)), (0.16, base), (0.42, light(base, mid)), (0.78, base), (1, dark(base, edge + 0.06))],
                 0, 0, 1, 0)


def zigzag(x0: float, x1: float, y: float, h: float, step: float = 3.0, up: bool = True) -> str:
    """Serrated edge points from x0 to x1 (teeth pointing up or down)."""
    pts = []
    k = max(2, round((x1 - x0) / step))
    for i in range(k + 1):
        x = x0 + (x1 - x0) * i / k
        yy = y - h if (i % 2 == 0) == up else y
        pts.append(f"{n(x)} {n(yy)}")
    return " L".join(pts)


def highlight(p: Pic, x, y, w, h, o=0.38, r=None) -> None:
    r = w / 2 if r is None else r
    g = p.lin([(0, "#ffffff", o), (1, "#ffffff", o * 0.15)], 0, 0, 0, 1)
    p.add(f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(r)}" fill="{g}"/>')


def label_panel(p: Pic, x, y, w, h, r=7, fill="#FFF9EC") -> None:
    g = p.lin([(0, "#ffffff"), (1, fill)], 0, 0, 0, 1)
    p.add(f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(r)}" fill="{g}" '
          f'stroke="{dark(fill, 0.12)}" stroke-opacity=".35" stroke-width=".8"/>')


# ------------------------------------------------------------------------------------------------ what is inside
def _f(v: float) -> str:
    """One decimal, no trailing .0, no -0: short numbers for the many little pieces."""
    t = f"{v:.1f}"
    t = t[:-2] if t.endswith(".0") else t
    return "0" if t in ("-0", "") else t


def _ell(cx: float, cy: float, rx: float, ry: float, a: float) -> str:
    """An ellipse as two arcs, so many of them fit in one compact <path>."""
    r = math.radians(a)
    dx, dy = rx * math.cos(r), rx * math.sin(r)
    head = f"a{rx:g} {ry:g} {a:.0f} 1 0"
    return f"M{_f(cx - dx)} {_f(cy - dy)}{head} {_f(2 * dx)} {_f(2 * dy)}{head} {_f(-2 * dx)} {_f(-2 * dy)}z"


def _sq(cx: float, cy: float, s: float, a: float) -> str:
    """A small turned square (a crystal or a granule)."""
    r = math.radians(a)
    ux, uy = s * math.cos(r), s * math.sin(r)
    return f"M{_f(cx)} {_f(cy)}l{_f(ux)} {_f(uy)}l{_f(-uy)} {_f(ux)}l{_f(-ux)} {_f(-uy)}z"


def contents(p: Pic, shape: str, kind: str, color: str, seed: str, box: tuple[float, float, float, float]) -> None:
    """Fill a window (the shape) with what the pack holds: grains, lentils, powder, crystals, seeds, flakes...
    The little pieces are drawn as a few <path>s (one per shade), which keeps each picture small."""
    x, y, w, h = box
    rnd = random.Random(seed)
    cid = p.clip(shape)
    parts = [f'<g clip-path="{cid}">']
    if kind in ("powder", "granules", "crystals", "pulp"):
        base = p.rad([(0, light(color, 0.28)), (0.7, color), (1, dark(color, 0.12))], cx=0.45, cy=0.35, r=0.8)
    else:
        base = p.lin([(0, light(color, 0.1)), (1, dark(color, 0.18))], 0, 0, 0, 1)
    parts.append(f'<rect x="{n(x - 2)}" y="{n(y - 2)}" width="{n(w + 4)}" height="{n(h + 4)}" fill="{base}"/>')
    shades = [light(color, 0.22), color, dark(color, 0.14)]
    paths: dict[str, list[str]] = {c: [] for c in shades}
    shine: list[str] = []

    def spots(per_area: float):
        for _ in range(max(6, int(w * h / per_area))):
            yield x + rnd.random() * w, y + rnd.random() * h, rnd.random() * 180, rnd.choice(shades)

    stroke = ""
    if kind == "grains":          # rice: long grains
        for cx, cy, a, c in spots(13):
            paths[c].append(_ell(cx, cy, 3.1, 1.15, a))
        stroke = f' stroke="{dark(color, 0.32)}" stroke-opacity=".4" stroke-width=".35"'
    elif kind == "smallgrains":   # ragi, jowar, mustard: tiny round grains
        for i, (cx, cy, a, c) in enumerate(spots(8.5)):
            paths[c].append(_ell(cx, cy, 1.35, 1.35, 0))
            if i % 3 == 0:
                shine.append(_ell(cx - 0.4, cy - 0.45, 0.45, 0.45, 0))
    elif kind == "lentils":       # split dal: little half-discs with a light face
        for i, (cx, cy, a, c) in enumerate(spots(10)):
            paths[c].append(_ell(cx, cy, 2.4, 1.9, a))
            if i % 2 == 0:
                shine.append(_ell(cx - 0.6, cy - 0.6, 0.9, 0.55, a))
        stroke = f' stroke="{dark(color, 0.3)}" stroke-opacity=".45" stroke-width=".4"'
    elif kind == "seeds":         # jeera: thin seeds
        for cx, cy, a, c in spots(8):
            paths[c].append(_ell(cx, cy, 2.6, 0.85, a))
    elif kind == "flakes":        # poha
        for cx, cy, a, c in spots(11):
            paths[c].append(_ell(cx, cy, round(2.2 + rnd.random() * 1.4, 1), round(1.2 + rnd.random(), 1), a))
        stroke = f' stroke="{dark(color, 0.28)}" stroke-opacity=".35" stroke-width=".35"'
    elif kind == "powder":        # flour, spice powders: a soft heap with a few specks
        for cx, cy, a, c in spots(26):
            paths[c].append(_ell(cx, cy, 0.5, 0.5, 0))
    elif kind == "granules":      # tea dust, coffee, detergent
        for cx, cy, a, c in spots(6):
            paths[c].append(_sq(cx, cy, 1.4, a))
    elif kind == "crystals":      # sugar, salt: crystals that catch the light
        for cx, cy, a, c in spots(8):
            paths[c].append(_sq(cx, cy, 1.8, a))
        stroke = f' stroke="{dark(color, 0.22)}" stroke-opacity=".4" stroke-width=".3"'
    elif kind == "pellets":       # cattle and poultry feed
        for cx, cy, a, c in spots(8):
            paths[c].append(_ell(cx, cy, 2, 1.1, a))
    elif kind == "pulp":          # tamarind and jaggery: sticky lumps
        for cx, cy, a, c in spots(20):
            paths[c].append(_ell(cx, cy, round(3 + rnd.random() * 2, 1), round(2 + rnd.random() * 1.5, 1), a))
    for c, ds in paths.items():
        if ds:
            parts.append(f'<path d="{"".join(ds)}" fill="{c}"{stroke}/>')
    if shine:
        parts.append(f'<path d="{"".join(shine)}" fill="#fff" fill-opacity=".5"/>')
    if kind == "powder":
        parts.append(f'<ellipse cx="{n(x + w * 0.42)}" cy="{n(y + h * 0.3)}" rx="{n(w * 0.3)}" ry="{n(h * 0.14)}" '
                     f'fill="#fff" fill-opacity=".22"/>')
    elif kind == "crystals":
        for _ in range(4):
            sx, sy = x + 3 + rnd.random() * (w - 6), y + 3 + rnd.random() * (h - 6)
            parts.append(f'<path d="M{sx:.1f} {sy - 2.6:.1f}l.6 2l2 .6l-2 .6l-.6 2l-.6 -2l-2 -.6l2 -.6z" fill="#fff"/>')
    elif kind == "strands":       # vermicelli
        for i in range(9):
            yy = y + 2 + i * (h - 4) / 8
            d = f"M{n(x - 2)} {n(yy)}"
            for k in range(6):
                xx = x - 2 + (k + 1) * (w + 4) / 6
                d += f" Q{n(xx - (w + 4) / 12)} {n(yy + (2.2 if k % 2 else -2.2))} {n(xx)} {n(yy)}"
            parts.append(f'<path d="{d}" fill="none" stroke="{light(color, 0.25) if i % 2 else dark(color, 0.12)}" '
                         f'stroke-width="1.5" stroke-linecap="round"/>')
    elif kind == "pulp" and seed == "tamarind":
        seeds = "".join(_ell(x + 4 + rnd.random() * (w - 8), y + 4 + rnd.random() * (h - 8), 1.9, 1.4, 0) for _ in range(3))
        parts.append(f'<path d="{seeds}" fill="#3b1d0e"/>')
    parts.append("</g>")
    p.add("".join(parts))


# ------------------------------------------------------------------------------------------------ packs
def pouch(p: Pic, base: str, motif: tuple, oil: str | None = "#F6B60E", label_fill="#FFF9EC") -> None:
    """A 1 L stand-up pouch (oil, ghee, milk): crimped top, printed body, a strip of the oil showing at the bottom."""
    shadow(p, rx=27)
    seal = f"M26 22 L{zigzag(26, 70, 15.5, 2.6, 2.75)} L70 22 Z"
    p.add(f'<path d="{seal}" fill="{dark(base, 0.12)}"/>')
    body = "M29 19 H67 Q72 19 72.5 25 L74 77 Q74.5 86 64 86.5 H32 Q21.5 86 22 77 L23.5 25 Q24 19 29 19 Z"
    p.add(f'<path d="{body}" fill="{side_shade(p, base)}"/>')
    p.add(f'<path d="M24 25 Q48 21 72.5 25" fill="none" stroke="{dark(base, 0.25)}" stroke-width="1" stroke-opacity=".5"/>')
    if oil:
        g = p.lin([(0, light(oil, 0.35)), (0.5, oil), (1, dark(oil, 0.2))], 0, 0, 0, 1)
        p.add(f'<rect x="29" y="70" width="38" height="10.5" rx="4.5" fill="{g}" stroke="#ffffff" stroke-opacity=".7" stroke-width="1"/>')
        p.add('<rect x="32" y="72" width="14" height="2" rx="1" fill="#ffffff" fill-opacity=".6"/>')
    label_panel(p, 29.5, 31, 37, 35, r=9, fill=label_fill)
    place(p, motif, 48, 48.5)
    highlight(p, 26, 27, 3.4, 50, 0.42)


def tin(p: Pic, base: str, motif: tuple, cap="#C81E1E") -> None:
    """A square tin (5 L oil, ghee) with a spout cap and a wire handle."""
    shadow(p, cx=50, rx=33)
    p.add(f'<path d="M21 29 L30 20.5 H80 L71 29 Z" fill="{p.lin([(0, "#F3F4F6"), (1, "#A8AFBA")], 0, 0, 1, 1)}"/>')
    p.add(f'<path d="M71 29 L80 20.5 V77.5 L71 86 Z" fill="{p.lin([(0, dark(base, 0.3)), (1, dark(base, 0.45))], 0, 0, 1, 0)}"/>')
    front = p.lin([(0, light(base, 0.12)), (0.55, base), (1, dark(base, 0.12))], 0, 0, 1, 0)
    p.add(f'<rect x="21" y="29" width="50" height="57" rx="2.5" fill="{front}"/>')
    metal = p.lin([(0, "#F9FAFB"), (1, "#9CA3AF")], 0, 0, 0, 1)
    p.add(f'<rect x="21" y="29" width="50" height="4.5" fill="{metal}"/><rect x="21" y="81.5" width="50" height="4.5" fill="{metal}"/>')
    p.add(f'<path d="M71 29 L80 20.5 V25 L71 33.5 Z" fill="#C3C8D0"/>')
    # spout cap and handle on the lid
    p.add(f'<ellipse cx="38" cy="25.2" rx="5.6" ry="2.4" fill="{dark(cap, 0.25)}"/>'
          f'<rect x="32.4" y="19.8" width="11.2" height="5.4" fill="{cap}"/>'
          f'<ellipse cx="38" cy="19.8" rx="5.6" ry="2.4" fill="{light(cap, 0.3)}"/>')
    p.add('<path d="M52 25.5 C53 11 72 10 73 22.5" fill="none" stroke="#4B5563" stroke-width="2.4" stroke-linecap="round"/>'
          '<path d="M53 24 C54 13.5 70.5 12.5 71.6 22" fill="none" stroke="#D1D5DB" stroke-width=".8" stroke-linecap="round"/>')
    p.add(f'<circle cx="46" cy="57.5" r="17.5" fill="{p.lin([(0, "#ffffff"), (1, "#FFF6E0")], 0, 0, 0, 1)}" '
          f'stroke="{dark(base, 0.2)}" stroke-opacity=".35" stroke-width="1"/>')
    place(p, motif, 46, 57.5)
    highlight(p, 24, 35, 3.2, 44, 0.35)


def jerry(p: Pic, base: str, motif: tuple, oil="#F5B30B", cap="#C81E1E") -> None:
    """A 5 L plastic oil jar with a handle: the oil shows through."""
    shadow(p, rx=29)
    handle = "M50 30 V22 Q50 14 58 14 H66 Q74 14 74 22 V42 H66 V24 Q66 22 64 22 H60 Q58 22 58 24 V30 Z"
    p.add(f'<path d="{handle}" fill="{p.lin([(0, light(oil, 0.45)), (1, dark(oil, 0.1))], 0, 0, 1, 1)}" fill-opacity=".95"/>')
    p.add(f'<rect x="31" y="15" width="13" height="8" rx="1.6" fill="{cap}"/>'
          f'<rect x="31" y="15" width="13" height="2.6" rx="1.3" fill="{light(cap, 0.35)}"/>')
    body = "M22 38 Q22 29 31 29 L34 23 H41 L44 29 H64 Q74 29 74 39 V79 Q74 87 66 87 H30 Q22 87 22 79 Z"
    p.add(f'<path d="{body}" fill="{p.lin([(0, light(oil, 0.55)), (0.3, light(oil, 0.15)), (1, dark(oil, 0.22))], 0, 0, 0, 1)}"/>')
    p.add(f'<path d="{body}" fill="{p.lin([(0, "#ffffff", 0.3), (0.3, "#ffffff", 0), (0.75, "#000000", 0), (1, "#000000", 0.12)], 0, 0, 1, 0)}"/>')
    p.add(f'<path d="M22.6 36 Q48 33 73.4 36" fill="none" stroke="#ffffff" stroke-opacity=".7" stroke-width="1.1"/>')
    p.add(f'<rect x="22" y="51" width="52" height="24" fill="{p.lin([(0, light(base, 0.1)), (1, dark(base, 0.12))], 0, 0, 0, 1)}"/>')
    p.add('<circle cx="48" cy="63" r="13.5" fill="#FFF9EC"/>')
    place(p, motif, 48, 63)
    highlight(p, 25.5, 38, 3, 44, 0.5)


def glass_jar(p: Pic, lid: str, motif: tuple, fill="#4A2511") -> None:
    """A glass jar (instant coffee): dark granules behind the glass, a screw lid."""
    shadow(p, rx=25)
    p.add(f'<rect x="27" y="29" width="42" height="58" rx="9" fill="{p.lin([(0, dark(fill, 0.1)), (0.5, light(fill, 0.12)), (1, dark(fill, 0.35))], 0, 0, 1, 0)}"/>')
    contents(p, '<rect x="29" y="33" width="38" height="52" rx="7"/>', "granules", "#6B3A1F", "jar", (29, 33, 38, 52))
    p.add(f'<rect x="25.5" y="17.5" width="45" height="14" rx="4" fill="{p.lin([(0, light(lid, 0.25)), (1, dark(lid, 0.2))], 0, 0, 0, 1)}"/>')
    for i in range(10):
        x = 29 + i * 4.2
        p.add(f'<rect x="{n(x)}" y="19" width="1.3" height="11" rx=".6" fill="{dark(lid, 0.25)}" fill-opacity=".55"/>')
    p.add(f'<rect x="27" y="47" width="42" height="26" fill="{p.lin([(0, "#ffffff"), (1, "#FFF3DC")], 0, 0, 0, 1)}"/>')
    p.add(f'<rect x="27" y="47" width="42" height="3" fill="{lid}"/><rect x="27" y="70" width="42" height="3" fill="{lid}"/>')
    place(p, motif, 48, 60)
    highlight(p, 30, 34, 3, 48, 0.45)


def bottle(p: Pic, motif: tuple, liquid="#F8C93A", cap="#15803D", label="#15803D", opaque: str | None = None) -> None:
    """A tall bottle: clear with the oil showing (coconut, groundnut) or opaque (floor cleaner)."""
    shadow(p, rx=22)
    path = ("M41.5 15 H54.5 V21 Q54.5 24 57.5 26.5 Q66 32.5 66 41 V80 Q66 87 59 87 H37 Q30 87 30 80 V41 Q30 32.5 "
            "38.5 26.5 Q41.5 24 41.5 21 Z")
    if opaque:
        p.add(f'<path d="{path}" fill="{side_shade(p, opaque, 0.22, 0.25)}"/>')
    else:
        p.add(f'<path d="{path}" fill="{p.lin([(0, "#F4FAFF"), (1, "#DCE8F2")], 0, 0, 0, 1)}" fill-opacity=".9"/>')
        cid = p.clip(f'<path d="{path}"/>')
        p.add(f'<g clip-path="{cid}"><rect x="28" y="33" width="40" height="56" fill="{p.lin([(0, light(liquid, 0.35)), (1, dark(liquid, 0.15))], 0, 0, 0, 1)}"/>'
              f'<path d="M28 33 Q48 30.5 68 33" fill="none" stroke="#ffffff" stroke-opacity=".7" stroke-width="1"/></g>')
        p.add(f'<path d="{path}" fill="{p.lin([(0, "#ffffff", 0.35), (0.35, "#ffffff", 0), (0.8, "#000000", 0), (1, "#000000", 0.12)], 0, 0, 1, 0)}"/>')
    p.add(f'<rect x="40" y="9" width="16" height="9" rx="2" fill="{p.lin([(0, light(cap, 0.3)), (1, dark(cap, 0.2))], 0, 0, 0, 1)}"/>')
    p.add(f'<rect x="30" y="50" width="36" height="27" fill="{p.lin([(0, light(label, 0.08)), (1, dark(label, 0.15))], 0, 0, 0, 1)}"/>')
    p.add('<circle cx="48" cy="63.5" r="11.5" fill="#FFF9EC"/>')
    place(p, motif, 48, 63.5)
    highlight(p, 33, 40, 3, 40, 0.5)


def spray(p: Pic, base: str, motif: tuple, extra: tuple | None = None) -> None:
    """A trigger spray bottle (neem bio-pesticide)."""
    shadow(p, rx=22)
    p.add(f'<path d="M37 18 H57 Q62 18 62 23 V30 H33 V22 Q33 18 37 18 Z" fill="{p.lin([(0, "#6B7280"), (1, "#374151")], 0, 0, 0, 1)}"/>')
    p.add('<rect x="22" y="19.5" width="13" height="5" rx="1.6" fill="#4B5563"/><path d="M40 30 Q38 38.5 44 40.5" fill="none" stroke="#374151" stroke-width="2.6" stroke-linecap="round"/>')
    p.add('<rect x="42" y="29" width="12" height="7" fill="#9CA3AF"/>')
    body = "M42 35 H54 Q65 38 65 48 V80 Q65 87 58 87 H38 Q31 87 31 80 V48 Q31 38 42 35 Z"
    p.add(f'<path d="{body}" fill="{side_shade(p, base, 0.25, 0.2)}"/>')
    p.add(f'<rect x="31" y="52" width="34" height="28" fill="#FFF9EC"/><rect x="31" y="52" width="34" height="3" fill="{dark(base, 0.15)}"/>'
          f'<rect x="31" y="77" width="34" height="3" fill="{dark(base, 0.15)}"/>')
    place(p, motif, 48, 66)
    if extra:
        place(p, extra, 58, 58)
    highlight(p, 34, 44, 3, 36, 0.4)


def bag(p: Pic, base: str, kind: str, content: str, motif: tuple | None, seed: str, body_fill="#F8F6F0") -> None:
    """A woven 5-25 kg bag: stitched top, coloured bands, a window showing the grain or flour."""
    shadow(p, rx=34)
    outline = "M19 24 Q48 18.5 77 24 L79.5 77 Q80.5 87.5 68 87.5 H28 Q15.5 87.5 16.5 77 Z"
    p.add(f'<path d="M19 24 L14.5 17 L26 22.6 Z M77 24 L81.5 17 L70 22.6 Z" fill="{dark(base, 0.15)}"/>')
    p.add(f'<path d="{outline}" fill="{side_shade(p, body_fill, 0.12, 0.3)}"/>')
    cid = p.clip(f'<path d="{outline}"/>')
    band = p.lin([(0, light(base, 0.12)), (1, dark(base, 0.12))], 0, 0, 0, 1)
    weave = "".join(f'<path d="M{n(10 + i * 5)} 18 L{n(i * 5 - 30)} 90" stroke="#000" stroke-opacity=".045" stroke-width=".8"/>'
                    for i in range(18))
    p.add(f'<g clip-path="{cid}"><rect x="10" y="16" width="76" height="21" fill="{band}"/>'
          f'<rect x="10" y="78" width="76" height="12" fill="{band}"/>{weave}</g>')
    p.add('<path d="M20 28.5 Q48 23.4 76 28.5" fill="none" stroke="#ffffff" stroke-width="1.2" stroke-dasharray="2.4 1.7" stroke-opacity=".9"/>')
    p.add(f'<circle cx="48" cy="57" r="18.5" fill="#ffffff" stroke="{dark(base, 0.1)}" stroke-width="1.2"/>')
    contents(p, '<circle cx="48" cy="57" r="16.5"/>', kind, content, seed, (31.5, 40.5, 33, 33))
    p.add('<path d="M36 47 A15 15 0 0 1 52 41.5" fill="none" stroke="#ffffff" stroke-opacity=".7" stroke-width="1.6" stroke-linecap="round"/>')
    if motif:
        p.add(f'<circle cx="64" cy="72" r="{n(motif[2] / 2 + 2.2)}" fill="#ffffff" stroke="{dark(base, 0.1)}" stroke-width="1"/>')
        place(p, motif, 64, 72)


def sack(p: Pic, stripe: str, motif: tuple, content: str = "#B98A4E", seed="sack") -> None:
    """A big woven feed sack (25-50 kg) tied at the corners, with two printed stripes."""
    shadow(p, rx=37, ry=6)
    outline = "M15 27 Q48 20.5 81 27 L83.5 77 Q84 88.5 71 88.5 H25 Q12 88.5 12.5 77 Z"
    p.add(f'<path d="M15 27 L8.5 18 Q13 19.5 21 25 Z M81 27 L87.5 18 Q83 19.5 75 25 Z" fill="#D8CDB4"/>')
    p.add(f'<path d="{outline}" fill="{side_shade(p, "#F1EBDD", 0.14, 0.4)}"/>')
    cid = p.clip(f'<path d="{outline}"/>')
    weave = "".join(f'<path d="M{n(8 + i * 4)} 18 V92" stroke="#7a6a48" stroke-opacity=".07" stroke-width=".7"/>' for i in range(21))
    weave += "".join(f'<path d="M8 {n(22 + i * 4)} H90" stroke="#7a6a48" stroke-opacity=".06" stroke-width=".7"/>' for i in range(18))
    st = p.lin([(0, light(stripe, 0.1)), (1, dark(stripe, 0.12))], 0, 0, 1, 0)
    p.add(f'<g clip-path="{cid}">{weave}<rect x="21" y="16" width="7" height="76" fill="{st}"/>'
          f'<rect x="68" y="16" width="7" height="76" fill="{st}"/></g>')
    p.add('<path d="M16 31.5 Q48 25 80 31.5" fill="none" stroke="#9b8a64" stroke-width="1.2" stroke-dasharray="2.4 1.7"/>')
    contents(p, '<rect x="33" y="72" width="30" height="9" rx="4.5"/>', "pellets", content, seed, (33, 72, 30, 9))
    p.add(f'<circle cx="48" cy="52" r="16.5" fill="#ffffff" stroke="{stripe}" stroke-width="2"/>')
    place(p, motif, 48, 52)


def packet(p: Pic, base: str, kind: str, content: str, motif: tuple | None, seed: str, badge=None) -> None:
    """A pillow packet (100 g - 1 kg) with crimped ends and a window showing what is inside."""
    shadow(p, rx=27)
    top = f"M27 23 L{zigzag(27, 69, 16.5, 2.6, 2.6)} L69 23 Z"
    bottom = f"M26 79 L{zigzag(26, 70, 87, 2.6, 2.75, up=False)} L70 79 Z"
    p.add(f'<path d="{top}" fill="{dark(base, 0.15)}"/><path d="{bottom}" fill="{dark(base, 0.15)}"/>')
    body = "M28 20.5 Q48 18 68 20.5 Q71.5 50 70.5 81 Q48 84 25.5 81 Q24.5 50 28 20.5 Z"
    p.add(f'<path d="{body}" fill="{side_shade(p, base, 0.26, 0.22)}"/>')
    win = '<rect x="31.5" y="43" width="33" height="29" rx="10"/>'
    p.add(f'<rect x="30" y="41.5" width="36" height="32" rx="11.5" fill="#ffffff" fill-opacity=".92"/>')
    contents(p, win, kind, content, seed, (31.5, 43, 33, 29))
    p.add('<path d="M36 47.5 Q40 44.5 46 44.5" fill="none" stroke="#ffffff" stroke-opacity=".75" stroke-width="1.5" stroke-linecap="round"/>')
    if motif:
        p.add(f'<circle cx="48" cy="31.5" r="{n(motif[2] / 2 + 1.8)}" fill="#FFF9EC"/>')
        place(p, motif, 48, 31.5)
    if badge:
        badge(p)
    highlight(p, 28.5, 26, 3, 50, 0.4)


def soft_pack(p: Pic, base: str, motif: tuple) -> None:
    """A soft plastic pack (sanitary pads)."""
    shadow(p, rx=29)
    body = "M30 21 H66 Q76 21 76 31 V75 Q76 86 65 86 H31 Q20 86 20 75 V31 Q20 21 30 21 Z"
    p.add(f'<path d="{body}" fill="{side_shade(p, base, 0.2, 0.3)}"/>')
    p.add(f'<path d="M20 70 H76 V75 Q76 86 65 86 H31 Q20 86 20 75 Z" fill="{dark(base, 0.12)}"/>')
    p.add('<path d="M22 31 Q48 26.5 74 31" fill="none" stroke="#ffffff" stroke-opacity=".55" stroke-width="1.3"/>')
    p.add('<ellipse cx="48" cy="48" rx="17" ry="17" fill="#ffffff" fill-opacity=".92"/>')
    place(p, motif, 48, 48)
    p.add(f'<rect x="33" y="74" width="30" height="5" rx="2.5" fill="#ffffff" fill-opacity=".75"/>')
    highlight(p, 24, 30, 3.4, 38, 0.45)


def carton(p: Pic, base: str, art) -> None:
    """A carton box (biscuits: a box of small packs)."""
    shadow(p, cx=50, rx=36)
    p.add(f'<path d="M14 35 L27 22 H83 L70 35 Z" fill="{light(base, 0.35)}"/>')
    p.add(f'<path d="M70 35 L83 22 V75 L70 88 Z" fill="{dark(base, 0.3)}"/>')
    p.add(f'<rect x="14" y="35" width="56" height="53" fill="{p.lin([(0, light(base, 0.08)), (1, dark(base, 0.1))], 0, 0, 0, 1)}"/>')
    p.add(f'<rect x="14" y="35" width="56" height="9" fill="{dark(base, 0.18)}"/>')
    p.add('<path d="M27 22 L14 35" stroke="#ffffff" stroke-opacity=".5" stroke-width="1"/>')
    art(p)


# ------------------------------------------------------------------------------------------------ small drawings
def glucose_biscuit(p: Pic, x, y, w=24, h=17, rot=0) -> None:
    cx, cy = x + w / 2, y + h / 2
    g = p.lin([(0, "#F7C56A"), (1, "#D9952B")], 0, 0, 0, 1)
    dots = "".join(f'<circle cx="{n(x + w * (0.25 + 0.25 * i))}" cy="{n(y + h * (0.33 + 0.34 * j))}" r=".95" fill="#B9741C"/>'
                   for i in range(3) for j in range(2))
    p.add(f'<g transform="rotate({n(rot)} {n(cx)} {n(cy)})"><rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="2.4" '
          f'fill="{g}" stroke="#B9741C" stroke-width=".8"/><rect x="{n(x + 2)}" y="{n(y + 1.6)}" width="{n(w - 4)}" height="2" rx="1" '
          f'fill="#fff" fill-opacity=".35"/>{dots}</g>')


def round_biscuit(p: Pic, cx, cy, r=12) -> None:
    g = p.rad([(0, "#FAD48A"), (0.8, "#E3A23E"), (1, "#C98A2E")], cx=0.4, cy=0.35, r=0.7)
    teeth = "".join(f'<circle cx="{n(cx + r * math.cos(a))}" cy="{n(cy + r * math.sin(a))}" r="1.5" fill="#E3A23E"/>'
                    for a in [i * math.pi / 10 for i in range(20)])
    dots = "".join(f'<circle cx="{n(cx + r * 0.55 * math.cos(a))}" cy="{n(cy + r * 0.55 * math.sin(a))}" r=".8" fill="#B9741C"/>'
                   for a in [i * math.pi / 4 for i in range(8)])
    p.add(f'{teeth}<circle cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}" fill="{g}"/>{dots}<circle cx="{n(cx)}" cy="{n(cy)}" r=".9" fill="#B9741C"/>')


def jaggery_cubes(p: Pic, ox=0.0, oy=0.0, s=1.0) -> None:
    def cube(x, y, a):
        a *= s
        x, y = ox + x * s, oy + y * s
        top = f"M{n(x)} {n(y)} l{n(a * .87)} {n(-a * .5)} l{n(a * .87)} {n(a * .5)} l{n(-a * .87)} {n(a * .5)} Z"
        left = f"M{n(x)} {n(y)} l{n(a * .87)} {n(a * .5)} v{n(a)} l{n(-a * .87)} {n(-a * .5)} Z"
        right = f"M{n(x + a * .87)} {n(y + a * .5)} l{n(a * .87)} {n(-a * .5)} v{n(a)} l{n(-a * .87)} {n(a * .5)} Z"
        p.add(f'<path d="{top}" fill="#E9A949"/><path d="{left}" fill="#B9701E"/><path d="{right}" fill="#94561A"/>')
        p.add(f'<circle cx="{n(x + a * .6)}" cy="{n(y + a * .1)}" r="{n(a * .07)}" fill="#fff" fill-opacity=".45"/>')
    cube(54, 74, 10)
    cube(64, 68, 10)


def tamarind_pod(p: Pic, x0, y0, x1, y1, w=4.2) -> None:
    pts_top, pts_bot = [], []
    k = 5
    for i in range(k + 1):
        t = i / k
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t - math.sin(t * math.pi) * 4
        bulge = w * (0.8 + 0.35 * abs(math.sin(t * math.pi * k / 1.6)))
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        nx, ny = -dy / L, dx / L
        pts_top.append((x + nx * bulge, y + ny * bulge))
        pts_bot.append((x - nx * bulge, y - ny * bulge))
    d = "M" + " L".join(f"{n(a)} {n(b)}" for a, b in pts_top) + " L" + " L".join(f"{n(a)} {n(b)}" for a, b in reversed(pts_bot)) + " Z"
    p.add(f'<path d="{d}" fill="{p.lin([(0, "#B77B45"), (1, "#7A4A22")], 0, 0, 0, 1)}" stroke="#5c3416" stroke-width=".8" stroke-linejoin="round"/>')


def tube(p: Pic, x, y, rot, body="#F8FAFC", band="#0E9F9A", cap="#0E7490", scale=1.0) -> None:
    """A toothpaste tube lying on its side."""
    s = scale
    t = (f'<g transform="translate({n(x)} {n(y)}) rotate({n(rot)}) scale({n(s)})">'
         f'<rect x="-36" y="-6" width="9" height="12" rx="2" fill="{cap}"/>'
         f'<rect x="-36" y="-6" width="9" height="3.5" rx="1.5" fill="{light(cap, 0.35)}"/>'
         f'<path d="M-27 -7 Q-26 -9 -23 -9 L30 -13 V13 L-23 9 Q-26 9 -27 7 Z" fill="{p.lin([(0, "#ffffff"), (0.5, body), (1, dark(body, 0.18))], 0, 0, 0, 1)}"/>'
         f'<path d="M-14 -10 L12 -12 V12 L-14 10 Z" fill="{band}"/>'
         f'<path d="M-6 -4.5 L8 -5.5 V5.5 L-6 4.5 Z" fill="#ffffff" fill-opacity=".9"/>'
         f'<circle cx="1" cy="0" r="2.4" fill="{band}"/>'
         f'<rect x="30" y="-13.5" width="5" height="27" rx="1" fill="{dark(body, 0.12)}"/>'
         + "".join(f'<rect x="{31 + i * 1.2}" y="-13" width=".5" height="26" fill="#ffffff" fill-opacity=".6"/>' for i in range(3))
         + '<rect x="-22" y="-7" width="46" height="2" rx="1" fill="#ffffff" fill-opacity=".7"/></g>')
    p.add(t)


def bar(p: Pic, x, y, w, h, color, rot=0, wrap: str | None = None) -> None:
    cx, cy = x + w / 2, y + h / 2
    g = p.lin([(0, light(color, 0.3)), (0.5, color), (1, dark(color, 0.22))], 0, 0, 0, 1)
    inner = (f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(h * 0.3)}" fill="{g}"/>'
             f'<rect x="{n(x + 3)}" y="{n(y + 2)}" width="{n(w - 6)}" height="{n(h * 0.22)}" rx="{n(h * 0.11)}" fill="#fff" fill-opacity=".38"/>')
    if wrap:
        inner += (f'<rect x="{n(x + w * 0.3)}" y="{n(y)}" width="{n(w * 0.4)}" height="{n(h)}" fill="{wrap}"/>'
                  f'<rect x="{n(x + w * 0.3)}" y="{n(y)}" width="{n(w * 0.4)}" height="{n(h * 0.25)}" fill="#fff" fill-opacity=".25"/>')
    p.add(f'<g transform="rotate({n(rot)} {n(cx)} {n(cy)})">{inner}</g>')


# ------------------------------------------------------------------------------------------------ produce drawn here
def pod_path(x0, y0, x1, y1, w, bend, taper_start=0.55, taper_end=0.15, k=12) -> str:
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    nx, ny = -dy / L, dx / L
    left, right = [], []
    for i in range(k + 1):
        t = i / k
        cx = x0 + dx * t + nx * bend * math.sin(t * math.pi)
        cy = y0 + dy * t + ny * bend * math.sin(t * math.pi)
        prof = math.sin(math.pi * min(1, max(0, t))) ** 0.6
        ww = w * (taper_start + (1 - taper_start) * prof) * (1 - (1 - taper_end) * t ** 3)
        left.append((cx + nx * ww / 2, cy + ny * ww / 2))
        right.append((cx - nx * ww / 2, cy - ny * ww / 2))
    pts = left + list(reversed(right))
    return "M" + " L".join(f"{n(a)} {n(b)}" for a, b in pts) + " Z"


def beans(p: Pic) -> None:
    shadow(p, rx=32)
    g = p.lin([(0, "#7BE07A"), (0.5, "#2FA84F"), (1, "#167A3A")], 0, 0, 1, 1)
    for i, (x0, y0, x1, y1, b) in enumerate([(14, 70, 80, 36, -6), (12, 62, 76, 26, -5), (18, 80, 84, 50, -4),
                                             (16, 74, 74, 18, -3), (22, 84, 86, 66, -5)]):
        d = pod_path(x0, y0, x1, y1, 7.2, b, 0.75, 0.35)
        p.add(f'<path d="{d}" fill="{g}" stroke="#0f5e2c" stroke-width=".7" stroke-opacity=".6"/>')
        # the seeds showing as bumps and a shine along the pod
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        p.add(f'<path d="M{n(x0 + (x1 - x0) * .15)} {n(y0 + (y1 - y0) * .15 - 1.6)} Q{n(mx)} {n(my + b - 2.4)} '
              f'{n(x0 + (x1 - x0) * .85)} {n(y0 + (y1 - y0) * .85 - 1.4)}" fill="none" stroke="#C8F7B6" stroke-opacity=".7" '
              f'stroke-width="1.1" stroke-linecap="round"/>')
        p.add(f'<path d="M{n(x0 + 1)} {n(y0)} l-4 2" stroke="#3f8a2a" stroke-width="1.6" stroke-linecap="round"/>')


def okra(p: Pic) -> None:
    shadow(p, rx=32)
    for (x0, y0, x1, y1, b, c) in [(20, 30, 70, 78, 4, "#3FA34D"), (30, 22, 82, 64, 5, "#4CB35A"), (12, 44, 62, 86, 3, "#33964A")]:
        d = pod_path(x0, y0, x1, y1, 12.5, b, 0.95, 0.05)
        g = p.lin([(0, light(c, 0.3)), (0.5, c), (1, dark(c, 0.3))], 0, 0, 1, 1)
        p.add(f'<path d="{d}" fill="{g}" stroke="#1f6b2e" stroke-width=".7"/>')
        for off in (-2.6, 0, 2.6):
            dx, dy = x1 - x0, y1 - y0
            L = math.hypot(dx, dy)
            nx, ny = -dy / L * off, dx / L * off
            p.add(f'<path d="M{n(x0 + dx * .08 + nx)} {n(y0 + dy * .08 + ny)} Q{n((x0 + x1) / 2 + nx - dy / L * b)} '
                  f'{n((y0 + y1) / 2 + ny + dx / L * b)} {n(x0 + dx * .86 + nx * .3)} {n(y0 + dy * .86 + ny * .3)}" '
                  f'fill="none" stroke="#1f6b2e" stroke-opacity=".45" stroke-width=".7"/>')
        p.add(f'<circle cx="{n(x0 + 1)}" cy="{n(y0 + 1)}" r="4.4" fill="#5E8C2F"/><path d="M{n(x0 - 1)} {n(y0 - 1)} l-4 -4" '
              f'stroke="#4d7a25" stroke-width="2.2" stroke-linecap="round"/>')


def green_chilli(p: Pic) -> None:
    shadow(p, rx=31)
    for (x0, y0, x1, y1, b) in [(22, 26, 78, 76, 7), (14, 38, 70, 84, 6), (30, 18, 86, 62, 8)]:
        d = pod_path(x0, y0, x1, y1, 8.5, b, 0.95, 0.05)
        g = p.lin([(0, "#8FE36B"), (0.45, "#2E9E33"), (1, "#14691F")], 0, 0, 1, 1)
        p.add(f'<path d="{d}" fill="{g}"/>')
        p.add(f'<path d="M{n(x0 + (x1 - x0) * .12)} {n(y0 + (y1 - y0) * .12 - 1.8)} Q{n((x0 + x1) / 2 + 2)} {n((y0 + y1) / 2 - b / 2 - 2)} '
              f'{n(x0 + (x1 - x0) * .7)} {n(y0 + (y1 - y0) * .7 - 1.6)}" fill="none" stroke="#E6FFD9" stroke-opacity=".75" '
              f'stroke-width="1.2" stroke-linecap="round"/>')
        p.add(f'<path d="M{n(x0 + 2)} {n(y0 + 1)} q-3 -1 -6 -6" fill="none" stroke="#5B7F2A" stroke-width="2.4" stroke-linecap="round"/>'
              f'<ellipse cx="{n(x0 + 2.5)}" cy="{n(y0 + 2)}" rx="4" ry="3" fill="#4A7A25" transform="rotate(40 {n(x0 + 2.5)} {n(y0 + 2)})"/>')


def cabbage(p: Pic) -> None:
    shadow(p, rx=33)
    outer = p.rad([(0, "#C8F09A"), (0.6, "#7CC24A"), (1, "#3F8B2B")], cx=0.45, cy=0.35, r=0.75)
    p.add(f'<path d="M12 56 Q8 30 30 20 Q36 30 30 52 Z" fill="{outer}"/><path d="M84 56 Q88 30 66 20 Q60 30 66 52 Z" fill="{outer}"/>')
    head = p.rad([(0, "#F1FFD9"), (0.55, "#B6E38A"), (1, "#6FAE45")], cx=0.42, cy=0.35, r=0.7)
    p.add(f'<circle cx="48" cy="54" r="31" fill="{head}"/>')
    p.add('<path d="M22 66 Q30 38 52 26 Q44 46 48 84 Q30 82 22 66 Z" fill="#9BD06A" fill-opacity=".85"/>')
    p.add('<path d="M74 66 Q68 40 50 28 Q60 50 52 84 Q68 82 74 66 Z" fill="#8CC85A" fill-opacity=".85"/>')
    for d in ("M48 84 Q42 60 50 30", "M48 70 Q36 62 30 50", "M49 58 Q60 52 66 44", "M48 76 Q60 70 68 62", "M47 64 Q38 56 36 44"):
        p.add(f'<path d="{d}" fill="none" stroke="#EAFBD2" stroke-width="1.3" stroke-opacity=".85" stroke-linecap="round"/>')
    p.add('<ellipse cx="38" cy="38" rx="8" ry="4" fill="#fff" fill-opacity=".35" transform="rotate(-30 38 38)"/>')


def cauliflower(p: Pic) -> None:
    shadow(p, rx=34)
    leaf = p.lin([(0, "#6CC04A"), (1, "#2D7A2E")], 0, 0, 0, 1)
    for d in ("M10 70 Q6 44 26 40 Q36 56 30 80 Z", "M86 70 Q90 44 70 40 Q60 56 66 80 Z", "M24 84 Q30 62 48 64 Q66 62 72 84 Q48 90 24 84 Z"):
        p.add(f'<path d="{d}" fill="{leaf}"/>')
    p.add('<path d="M18 62 Q24 52 30 50 M78 62 Q72 52 66 50" fill="none" stroke="#B8E89A" stroke-width="1.2" stroke-opacity=".8"/>')
    cur = p.rad([(0, "#FFFDF2"), (0.65, "#F3E7C3"), (1, "#D9C48E")], cx=0.4, cy=0.3, r=0.75)
    for (cx, cy, r) in [(30, 54, 11), (66, 54, 11), (40, 44, 12), (56, 44, 12), (48, 36, 11), (36, 60, 11), (60, 60, 11),
                        (48, 56, 12), (48, 66, 10)]:
        p.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{cur}" stroke="#D2BE86" stroke-width=".7" stroke-opacity=".7"/>')
    for (cx, cy) in [(30, 54), (40, 44), (56, 44), (48, 36), (66, 54), (48, 56)]:
        p.add(f'<circle cx="{cx - 2.5}" cy="{cy - 2.5}" r="2.6" fill="#fff" fill-opacity=".75"/>')


def banana_bunch(p: Pic) -> None:
    shadow(p, rx=33)
    for i, (x0, y0, x1, y1, b) in enumerate([(30, 24, 84, 56, -12), (28, 26, 78, 70, -10), (26, 28, 64, 80, -8), (24, 30, 44, 84, -6)]):
        d = pod_path(x0, y0, x1, y1, 13, b, 0.6, 0.35)
        g = p.lin([(0, "#FFF08A"), (0.45, "#F9D423"), (1, "#D9A20B")], 0, 0, 1, 1)
        p.add(f'<path d="{d}" fill="{g}" stroke="#B08A12" stroke-width=".8" stroke-opacity=".7"/>')
        p.add(f'<path d="M{n(x0 + (x1 - x0) * .2)} {n(y0 + (y1 - y0) * .2)} Q{n((x0 + x1) / 2 - 2)} {n((y0 + y1) / 2 + b * .5 - 2)} '
              f'{n(x0 + (x1 - x0) * .8)} {n(y0 + (y1 - y0) * .8)}" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="1.4" stroke-linecap="round"/>')
        p.add(f'<circle cx="{n(x1)}" cy="{n(y1)}" r="2.1" fill="#4b3a14"/>')
    p.add('<path d="M18 20 Q26 18 32 28 L26 34 Q20 28 18 20 Z" fill="#7A8F2A"/><circle cx="18.5" cy="20" r="3" fill="#5f6f1e"/>')


def papaya(p: Pic) -> None:
    shadow(p, rx=34)
    whole = p.rad([(0, "#FFE27A"), (0.5, "#F6A623"), (0.85, "#E07A1C"), (1, "#7FA73A")], cx=0.4, cy=0.35, r=0.8)
    p.add(f'<ellipse cx="38" cy="46" rx="20" ry="30" fill="{whole}" transform="rotate(-28 38 46)"/>')
    p.add('<path d="M50 20 q4 -6 9 -5" fill="none" stroke="#5c7a24" stroke-width="3" stroke-linecap="round"/>')
    p.add('<ellipse cx="30" cy="36" rx="5" ry="10" fill="#fff" fill-opacity=".35" transform="rotate(-28 30 36)"/>')
    # the cut half: orange flesh, a hollow of black seeds
    p.add(f'<ellipse cx="60" cy="64" rx="20" ry="22" fill="#6E9B2F" transform="rotate(20 60 64)"/>')
    flesh = p.rad([(0, "#FFB46B"), (0.7, "#FB8C3C"), (1, "#E8692A")], cx=0.5, cy=0.5, r=0.6)
    p.add(f'<ellipse cx="60" cy="64" rx="17.5" ry="19.5" fill="{flesh}" transform="rotate(20 60 64)"/>')
    p.add('<ellipse cx="60" cy="64" rx="7" ry="10" fill="#F6C089" transform="rotate(20 60 64)"/>')
    rnd = random.Random("papaya")
    for _ in range(16):
        a, r = rnd.random() * math.pi * 2, rnd.random() ** 0.5
        x, y = 60 + math.cos(a) * 5 * r, 64 + math.sin(a) * 8 * r
        p.add(f'<circle cx="{n(x)}" cy="{n(y)}" r="1.5" fill="#1d1208"/><circle cx="{n(x - .5)}" cy="{n(y - .5)}" r=".45" fill="#fff" fill-opacity=".6"/>')


def guava(p: Pic) -> None:
    shadow(p, rx=33)
    skin = p.rad([(0, "#E8FF9E"), (0.55, "#9BD34A"), (1, "#4F8F22")], cx=0.4, cy=0.32, r=0.75)
    p.add(f'<circle cx="34" cy="46" r="22" fill="{skin}"/>')
    p.add('<path d="M28 24 l4 -4 l4 4 l-4 2 Z" fill="#5E7F2A"/><ellipse cx="26" cy="38" rx="6" ry="4" fill="#fff" fill-opacity=".4" transform="rotate(-35 26 38)"/>')
    p.add(f'<circle cx="62" cy="62" r="23" fill="{skin}"/>')
    flesh = p.rad([(0, "#FFE4E6"), (0.6, "#FDA4AF"), (1, "#FB7185")], cx=0.5, cy=0.5, r=0.6)
    p.add(f'<circle cx="62" cy="62" r="19.5" fill="#FFF7E8"/><circle cx="62" cy="62" r="13" fill="{flesh}"/>')
    rnd = random.Random("guava")
    for _ in range(22):
        a, r = rnd.random() * math.pi * 2, 4 + rnd.random() * 7.5
        p.add(f'<circle cx="{n(62 + math.cos(a) * r)}" cy="{n(62 + math.sin(a) * r)}" r=".95" fill="#F4E3B5" stroke="#C9A86A" stroke-width=".3"/>')


def pomegranate(p: Pic) -> None:
    shadow(p, rx=33)
    skin = p.rad([(0, "#FF8A80"), (0.45, "#E02424"), (1, "#8E1414")], cx=0.38, cy=0.32, r=0.75)
    p.add('<path d="M28 18 l3 -7 l3 5 l3 -6 l3 6 l3 -5 l2 8 Z" fill="#9B1C1C"/>')
    p.add(f'<circle cx="36" cy="44" r="25" fill="{skin}"/>')
    p.add('<ellipse cx="27" cy="34" rx="7" ry="4.5" fill="#fff" fill-opacity=".4" transform="rotate(-35 27 34)"/>')
    # the cut half full of seeds
    p.add('<circle cx="63" cy="63" r="22" fill="#B91C1C"/><circle cx="63" cy="63" r="19" fill="#FDE8D7"/>')
    rnd = random.Random("pomegranate")
    for _ in range(46):
        a, r = rnd.random() * math.pi * 2, (rnd.random() ** 0.6) * 16
        x, y = 63 + math.cos(a) * r, 63 + math.sin(a) * r
        c = "#E11D48" if rnd.random() < 0.6 else "#BE123C"
        p.add(f'<ellipse cx="{n(x)}" cy="{n(y)}" rx="2.2" ry="1.7" fill="{c}" transform="rotate({n(a * 57)} {n(x)} {n(y)})"/>'
              f'<circle cx="{n(x - .6)}" cy="{n(y - .6)}" r=".55" fill="#fff" fill-opacity=".75"/>')


def coriander_bunch(p: Pic) -> None:
    shadow(p, rx=30)
    for (x, y, s, r) in [(4, 6, 56, -22), (36, 6, 56, 20), (18, 0, 60, 0)]:
        p.fluent("herb", x, y, s, "color", rotate=r)
    p.add('<path d="M44 66 L40 88 M48 66 L48 88 M52 66 L56 88" stroke="#6E9B3A" stroke-width="2" stroke-linecap="round"/>')
    p.add('<rect x="39" y="70" width="18" height="6" rx="2" fill="#C0392B"/><rect x="39" y="70" width="18" height="2" rx="1" fill="#fff" fill-opacity=".35"/>')


def two(p: Pic, name: str, back=(10, 14, 48), front=(34, 30, 56), flt: str | None = None, style="color", flip_back=True) -> None:
    """A heap of two: a smaller one behind, a bigger one in front."""
    shadow(p, rx=34)
    p.fluent(name, *back, style=style, flt=flt, flip=flip_back)
    p.fluent(name, *front, style=style, flt=flt)


# ------------------------------------------------------------------------------------------------ every product
F = "flat"
C = "color"


def draw(type_id: str, pack: str) -> Pic | None:
    p = Pic()
    t = type_id
    # fruit and vegetables: the produce itself, whatever bag it is weighed into
    if t == "tomato":
        two(p, "tomato", flt=p.hue(12, 1.15))
    elif t == "onion":
        two(p, "onion", back=(10, 12, 50), front=(34, 28, 58), flt=p.hue(-42, 1.35))
    elif t == "potato":
        shadow(p, rx=35)
        p.fluent("potato", 4, 18, 50, C, rotate=-20)
        p.fluent("potato", 40, 14, 48, C, rotate=25, flip=True)
        p.fluent("potato", 20, 34, 56, C)
    elif t == "carrot":
        shadow(p, rx=33)
        p.fluent("carrot", 2, 6, 66, C, rotate=-12)
        p.fluent("carrot", 26, 20, 68, C)
    elif t == "beans":
        beans(p)
    elif t == "cabbage":
        cabbage(p)
    elif t == "cauliflower":
        cauliflower(p)
    elif t == "brinjal":
        two(p, "eggplant", back=(8, 10, 54), front=(30, 26, 62))
    elif t == "okra":
        okra(p)
    elif t == "green-chilli":
        green_chilli(p)
    elif t == "coriander-leaves":
        coriander_bunch(p)
    elif t == "ginger":
        shadow(p, rx=34)
        p.fluent("ginger-root", 6, 6, 84, C)
    elif t == "banana":
        banana_bunch(p)
    elif t == "apple":
        two(p, "red-apple")
    elif t == "orange":
        two(p, "tangerine")
    elif t == "papaya":
        papaya(p)
    elif t == "guava":
        guava(p)
    elif t == "pomegranate":
        pomegranate(p)
    elif t == "coconut":
        shadow(p, rx=34)
        p.add(f'<circle cx="36" cy="40" r="24" fill="{p.rad([(0, "#A26B3C"), (0.7, "#6B3F1D"), (1, "#4A2A12")])}"/>')
        p.add("".join(f'<path d="M{n(36 + 20 * math.cos(a))} {n(40 + 20 * math.sin(a))} l{n(3 * math.cos(a + 1.2))} {n(3 * math.sin(a + 1.2))}" '
                      f'stroke="#3b2210" stroke-width=".9"/>' for a in [i * 0.55 for i in range(12)]))
        p.add('<circle cx="30" cy="30" r="2.2" fill="#2a170a"/><circle cx="37" cy="28" r="2.2" fill="#2a170a"/><circle cx="33" cy="35" r="2.2" fill="#2a170a"/>')
        p.fluent("coconut", 30, 28, 60, C)
    elif t == "lemon":
        shadow(p, rx=34)
        p.fluent("lemon", 4, 18, 48, C, flip=True)
        p.fluent("lemon", 44, 14, 46, C)
        p.fluent("lemon", 22, 34, 54, C)
    # oils
    elif t in ("sunflower-oil", "groundnut-oil", "mustard-oil", "ricebran-oil", "palmolein-oil", "coconut-oil", "ghee"):
        motif = {"sunflower-oil": ("sunflower", F, 27), "groundnut-oil": ("peanuts", F, 26), "mustard-oil": ("blossom", F, 27),
                 "ricebran-oil": ("sheaf-of-rice", F, 27), "palmolein-oil": ("palm-tree", F, 26), "coconut-oil": ("coconut", F, 21),
                 "ghee": ("butter", F, 27)}[t]
        base = {"sunflower-oil": "#F2A900", "groundnut-oil": "#B8461B", "mustard-oil": "#D4A20E", "ricebran-oil": "#2F8F46",
                "palmolein-oil": "#E36A12", "coconut-oil": "#1F9D74", "ghee": "#E0B23A"}[t]
        oil = {"coconut-oil": "#FBEFB0", "ghee": "#F7CE55", "mustard-oil": "#E5A410", "groundnut-oil": "#F0B030"}.get(t, "#F6B60E")
        if t == "mustard-oil":   # mustard flowers are yellow
            motif = (*motif, p.tint(1, 0.86, 0.12))
        if pack == "tin":
            tin(p, base, motif)
        elif pack == "jar":
            jerry(p, base, motif, oil=oil)
        elif pack == "bottle":
            bottle(p, (motif[0], motif[1], 21, *motif[3:]), liquid=oil, cap=dark(base, 0.1), label=base)
        else:
            pouch(p, base, motif, oil=oil, label_fill="#FFF9EC")
    # grains and flours
    elif t in ("sona-rice", "boiled-rice", "basmati-rice"):
        base = {"sona-rice": "#2E7D32", "boiled-rice": "#9B2C2C", "basmati-rice": "#6B3FA0"}[t]
        grain = {"sona-rice": "#F4F1E6", "boiled-rice": "#D9A08A", "basmati-rice": "#FBF6EA"}[t]
        if pack == "packet":
            packet(p, base, "grains", grain, ("cooked-rice", F, 17), t)
        else:
            bag(p, base, "grains", grain, ("cooked-rice", F, 15), t)
    elif t in ("ragi", "jowar"):
        base, grain = {"ragi": ("#8B3A1E", "#9A4A2A"), "jowar": ("#B7791F", "#EFE3C2")}[t]
        if pack == "packet":
            packet(p, base, "smallgrains", grain, ("sheaf-of-rice", F, 17), t)
        else:
            bag(p, base, "smallgrains", grain, ("sheaf-of-rice", F, 15), t)
    elif t == "poha":
        packet(p, "#E0782B", "flakes", "#F3EBD8", ("cooked-rice", F, 17), t)
    elif t == "atta":
        bag(p, "#C2410C", "powder", "#E8D2AE", ("sheaf-of-rice", F, 15), t)
    elif t in ("ragi-flour", "besan", "rava", "rice-flour"):
        base, fill, motif = {"ragi-flour": ("#7C2D12", "#A86A55", ("sheaf-of-rice", F, 17)),
                             "besan": ("#CA8A04", "#F2C94C", ("beans", F, 17)),
                             "rava": ("#0E7490", "#F1E3BF", ("sheaf-of-rice", F, 17)),
                             "rice-flour": ("#4D7C0F", "#FAF7F0", ("cooked-rice", F, 17))}[t]
        packet(p, base, "powder" if t != "rava" else "smallgrains", fill, motif, t)
    # dals
    elif t in ("toor-dal", "moong-dal", "urad-dal", "chana-dal"):
        base, fill = {"toor-dal": ("#B45309", "#F2B632"), "moong-dal": ("#3F8F3F", "#F3E27A"),
                      "urad-dal": ("#334155", "#F3EEDC"), "chana-dal": ("#C2410C", "#F0B429")}[t]
        if pack == "bag":
            bag(p, base, "lentils", fill, ("pot-of-food", F, 15), t)
        else:
            packet(p, base, "lentils", fill, ("pot-of-food", F, 17), t)
    # sweet and salt
    elif t == "sugar":
        if pack == "bag":
            bag(p, "#1D4ED8", "crystals", "#D5DEEA", ("sparkles", F, 15), t)
        else:
            packet(p, "#2563EB", "crystals", "#D5DEEA", ("sparkles", F, 17), t)
    elif t == "salt":
        packet(p, "#1E40AF", "crystals", "#D3DCE8", ("salt", F, 17), t)
    elif t == "jaggery":
        packet(p, "#92400E", "pulp", "#C98A3B", None, t, badge=lambda q: jaggery_cubes(q, -38, -46, 1.35))
    # spices
    elif t in ("turmeric", "chilli", "coriander", "jeera", "mustard-seed", "sambar-powder", "rasam-powder", "garam-masala", "tamarind"):
        spec = {"turmeric": ("#D97706", "powder", "#F5B700", ("ginger-root", F, 17)),
                "chilli": ("#B91C1C", "powder", "#C8331E", ("hot-pepper", F, 17)),
                "coriander": ("#3F6212", "powder", "#9C8B55", ("herb", F, 17)),
                "jeera": ("#78350F", "seeds", "#8B6B3D", ("seedling", F, 17)),
                "mustard-seed": ("#374151", "smallgrains", "#3A2A20", ("blossom", F, 17)),
                "sambar-powder": ("#C2410C", "powder", "#B8541E", ("pot-of-food", F, 17)),
                "rasam-powder": ("#9F1239", "powder", "#A63A22", ("bowl-with-spoon", F, 17)),
                "garam-masala": ("#57270F", "powder", "#7A4A25", ("fire", F, 16)),
                "tamarind": ("#7C3E12", "pulp", "#7B3F16", None)}[t]
        base, kind, fill, motif = spec
        if t == "mustard-seed":   # yellow mustard flowers
            motif = (*motif, p.tint(1, 0.86, 0.12))
        elif t == "turmeric":     # a more orange root than ginger's
            motif = (*motif, p.hue(-8, 1.6))
        badge = (lambda q: (q.add('<circle cx="48" cy="31.5" r="10.3" fill="#FFF9EC"/>'),
                            tamarind_pod(q, 39, 34, 57, 31, 2.6))) if t == "tamarind" else None
        packet(p, base, kind, fill, motif, t, badge=badge)
    # drinks
    elif t == "tea":
        packet(p, "#14532D", "granules", "#3B2314", ("teacup-without-handle", F, 18), t)
    elif t == "filter-coffee":
        packet(p, "#5B2A12", "powder", "#5E3720", ("hot-beverage", F, 18), t)
    elif t == "instant-coffee":
        glass_jar(p, "#9A3412", ("hot-beverage", F, 18))
    # snacks
    elif t == "biscuit":
        if pack == "box":
            carton(p, "#F59E0B", lambda q: (glucose_biscuit(q, 16, 48, 34, 23, -10), glucose_biscuit(q, 34, 58, 34, 23, 8)))
        else:
            shadow(p, rx=32)
            p.add(f'<path d="M14 30 L{zigzag(14, 82, 26, 2.6, 2.8)} L82 30 V66 L{zigzag(82, 14, 70, 2.6, 2.8, up=False)} L14 66 Z" '
                  f'fill="{side_shade(p, "#1D4ED8", 0.2, 0.2)}" transform="rotate(-8 48 48)"/>')
            round_biscuit(p, 40, 50, 13)
            round_biscuit(p, 58, 56, 13)
    elif t == "rusk":
        packet(p, "#B45309", "granules", "#D99A4E", None, t, badge=lambda q: q.fluent("bread", 30, 38, 36, C))
    elif t == "vermicelli":
        packet(p, "#B91C1C", "strands", "#E9B95B", None, t)
    # personal care
    elif t == "bath-soap":
        shadow(p, rx=34)
        p.fluent("soap", 4, 8, 54, C, flip=True)
        p.fluent("soap", 26, 26, 64, C)
    elif t == "toothpaste":
        shadow(p, rx=34)
        if pack == "tube":
            tube(p, 50, 52, -24)
            p.fluent("toothbrush", 4, 30, 44, F, rotate=10)
        else:
            tube(p, 50, 40, -14, scale=.9)
            tube(p, 48, 56, -14, scale=.9)
            tube(p, 46, 72, -14, scale=.9)
    elif t == "tooth-powder":
        packet(p, "#0E7490", "powder", "#F4F1EC", ("tooth", F, 17), t)
    elif t == "sanitary-pads":
        soft_pack(p, "#A855F7", ("cherry-blossom", F, 24))
    # home
    elif t == "detergent":
        packet(p, "#1D4ED8", "granules", "#DCE9FB", ("t-shirt", F, 17), t,
               badge=lambda q: q.fluent("bubbles", 54, 54, 22, F))
    elif t == "detergent-bar":
        shadow(p, rx=34)
        bar(p, 12, 52, 60, 22, "#2563EB", rot=-6, wrap="#FDE047")
        bar(p, 24, 34, 60, 22, "#3B82F6", rot=-6, wrap="#FDE047")
        p.fluent("bubbles", 4, 10, 34, F)
    elif t == "dishwash":
        shadow(p, rx=34)
        bar(p, 10, 50, 46, 26, "#16A34A", rot=-4)
        bar(p, 20, 34, 46, 26, "#22C55E", rot=-4)
        p.fluent("sponge", 48, 42, 42, F)
        p.fluent("bubbles", 6, 6, 30, F)
    elif t == "phenyl":
        bottle(p, ("broom", F, 20), cap="#111827", label="#0F766E", opaque="#F3F4F6")
    # farm
    elif t == "cattle-feed":
        sack(p, "#15803D", ("cow-face", F, 24), seed=t)
    elif t == "poultry-feed":
        sack(p, "#C2410C", ("chicken", F, 24), content="#D9A441", seed=t)
    elif t == "mineral-mixture":
        packet(p, "#166534", "powder", "#C9C2B0", ("cow-face", F, 18), t)
    elif t == "pesticide":
        spray(p, "#166534", ("leaf-fluttering-in-wind", F, 20), extra=("bug", F, 12))
    # not sold through GramPool, but still shown when someone searches for them
    elif t == "milk":
        pouch(p, "#1E66C9", ("glass-of-milk", F, 24), oil=None)
    elif t == "shampoo":
        shadow(p, rx=34)
        for i, (x, rot) in enumerate([(6, -12), (34, 0), (62, 12)]):
            g = p.lin([(0, "#C084FC"), (1, "#7E22CE")], 0, 0, 0, 1)
            p.add(f'<g transform="rotate({rot} {x + 14} 52)"><path d="M{x} 26 L{zigzag(x, x + 28, 26, 2.2, 2.8)} L{x + 28} 26 V78 '
                  f'L{zigzag(x + 28, x, 78, 2.2, 2.8, up=False)} L{x} 78 Z" fill="{g}"/>'
                  f'<circle cx="{x + 14}" cy="50" r="8" fill="#fff" fill-opacity=".9"/></g>')
            p.fluent("droplet", x + 8, 44, 12, F)
    elif t == "urea":
        bag(p, "#15803D", "smallgrains", "#FAFAFA", ("seedling", F, 15), t)
    elif t == "shirt":
        shadow(p, rx=32)
        p.fluent("t-shirt", 8, 8, 80, C)
    else:
        return None
    return p


# ------------------------------------------------------------------------------------------------ files
FRESH_OR_SINGLE = {"tomato", "onion", "potato", "carrot", "beans", "cabbage", "cauliflower", "brinjal", "okra", "green-chilli",
                   "coriander-leaves", "ginger", "banana", "apple", "orange", "papaya", "guava", "pomegranate", "coconut",
                   "lemon", "milk", "shampoo", "urea", "shirt", "poha", "atta", "ragi-flour", "besan", "rava", "rice-flour",
                   "salt", "jaggery", "turmeric", "chilli", "coriander", "jeera", "mustard-seed", "sambar-powder",
                   "rasam-powder", "garam-masala", "tamarind", "tea", "filter-coffee", "instant-coffee", "rusk", "vermicelli",
                   "bath-soap", "tooth-powder", "sanitary-pads", "detergent", "detergent-bar", "dishwash", "phenyl",
                   "cattle-feed", "poultry-feed", "mineral-mixture", "pesticide"}


def plan(cat) -> dict[str, tuple[str, str]]:
    """File key -> (type, pack). Each type gets <type>.svg in its commonest pack; other packs get <type>.<pack>.svg."""
    packs: dict[str, Counter] = {}
    for s in cat.SKUS:
        packs.setdefault(s["type"], Counter())[s["measure"][2]] += 1
    out: dict[str, tuple[str, str]] = {}
    for t in cat.TYPES:
        c = packs.get(t, Counter())
        common = c.most_common(1)[0][0] if c else ""
        out[t] = (t, common)
        if t in FRESH_OR_SINGLE:
            continue
        for pk in c:
            if pk != common:
                out[f"{t}.{pk}"] = (t, pk)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--preview", help="also write an HTML page showing every picture at phone sizes")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    cat = catalogue()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    keys = plan(cat)
    written = []
    for key, (t, pk) in sorted(keys.items()):
        pic = draw(t, pk)
        if pic is None:
            raise SystemExit(f"no drawing for product type {t!r} (pack {pk!r}): add one to draw()")
        (out / f"{key}.svg").write_text(pic.svg(), encoding="utf-8")
        written.append(key)
    for old in out.glob("*.svg"):
        if old.stem not in keys:
            old.unlink()
    total = sum((out / f"{k}.svg").stat().st_size for k in written)
    print(f"{len(written)} pictures, {total // 1024} KB, in {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
    print("Fluent pictures used:", ", ".join(sorted(USED)))
    if a.preview:
        tiles = []
        for k in written:
            t = keys[k][0]
            colour = cat.TYPES[t].get("color") or "#64748B"
            src = (out / f"{k}.svg").as_uri()
            tiles.append(f'<figure><div class="row">' + "".join(
                f'<span class="tile" style="width:{s}px;height:{s}px;background:{colour}1a"><img src="{src}" width="{s}" height="{s}"></span>'
                for s in (40, 64, 112)) + f'</div><figcaption>{html.escape(k)} · {(out / f"{k}.svg").stat().st_size // 1024} KB</figcaption></figure>')
        Path(a.preview).write_text(
            "<!doctype html><meta charset=utf-8><style>body{font:12px system-ui;margin:12px;display:grid;"
            "grid-template-columns:repeat(4,1fr);gap:10px}figure{margin:0;border:1px solid #e5e7eb;border-radius:8px;padding:8px}"
            ".row{display:flex;gap:8px;align-items:flex-end}.tile{display:grid;place-items:center;border-radius:12px;overflow:hidden}"
            ".tile img{width:100%;height:100%}figcaption{margin-top:4px;color:#374151}</style>" + "".join(tiles), encoding="utf-8")
        print("preview:", a.preview)


if __name__ == "__main__":
    main()
