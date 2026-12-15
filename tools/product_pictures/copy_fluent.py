#!/usr/bin/env python3
"""Copy the Fluent Emoji pictures that make.py uses into fluent_emoji.json (small numbers, nothing else).

    npm pack @iconify-json/fluent-emoji@1.2.7 @iconify-json/fluent-emoji-flat@1.2.6   # then untar both
    python tools/product_pictures/copy_fluent.py COLOR/icons.json FLAT/icons.json color:tomato flat:sunflower ...

Fluent Emoji is by Microsoft Corporation under the MIT licence (LICENSE-fluent-emoji.txt). make.py prints the
style:name list it used, so after changing a drawing run make.py once, then this, then make.py again.
"""
import json
import re
import sys
from pathlib import Path

NUM = re.compile(r"(?<![\d.])(-?\d*\.\d{3,})")


def _short(m: re.Match) -> str:
    t = f"{round(float(m.group(1)), 2):.2f}".rstrip("0").rstrip(".")
    if t in ("-0", ""):
        t = "0"
    if m.string[m.end():m.end() + 1] == "." and "." not in t:
        t += ".0"          # "1.999.5" is two numbers: keep them two
    if t.startswith("0."):
        t = t[1:]
    elif t.startswith("-0."):
        t = "-" + t[2:]
    return t


def pick(icons: dict, name: str) -> dict:
    ic = icons["icons"].get(name)
    if ic is None:
        alias = icons.get("aliases", {}).get(name)
        ic = icons["icons"][alias["parent"]] if alias else None
    if ic is None:
        raise SystemExit(f"no picture called {name!r}")
    return {"w": ic.get("width", icons.get("width", 32)), "h": ic.get("height", icons.get("height", 32)),
            "body": NUM.sub(_short, ic["body"])}


def main() -> None:
    color, flat, *keys = sys.argv[1:]
    sets = {"color": json.loads(Path(color).read_text()), "flat": json.loads(Path(flat).read_text())}
    out = {"source": "Fluent Emoji by Microsoft Corporation (MIT licence), from the @iconify-json/fluent-emoji and "
                     "@iconify-json/fluent-emoji-flat packages", "color": {}, "flat": {}}
    for key in keys:
        style, name = key.split(":", 1)
        out[style][name] = pick(sets[style], name)
    dest = Path(__file__).resolve().parent / "fluent_emoji.json"
    dest.write_text(json.dumps(out, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"{len(keys)} pictures -> {dest} ({dest.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
