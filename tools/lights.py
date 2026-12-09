"""Which tiles give off light, for the site's night mode.

Reads the light settings from every mod's tile definitions (lightR / lightG / lightB / LightRadius) and pairs each
sprite with its lit version, if there is one (a sheet "<name>_on" with the same tile number: neon signs, lamps,
arcade machines, ovens...). Writes data/lights.json:
  {"light": {sprite: [r, g, b, radius]}, "on": {sprite: lit sprite}}
Only sprites that are in data/catalog.json are listed.

Usage: .venv/bin/python -I tools/lights.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from modfiles import ROOT, collection_mods, vanilla  # noqa: E402
from pzformats import read_tiles  # noqa: E402

CATALOG = os.environ.get("BT_CATALOG", os.path.join(ROOT, "data", "catalog.json"))
OUT = os.path.join(ROOT, "data", "lights.json")


def num(v, default):
    try:
        return max(0, min(255, int(float(v))))
    except (TypeError, ValueError):
        return default


def main():
    cat = json.load(open(CATALOG))
    sheets = {sh["name"]: {t["i"] for t in sh["tiles"]} for m in cat["mods"] for sh in m["sheets"]}
    light = {}
    for mod in [*collection_mods(), *vanilla()]:
        for p in mod["tiles"]:
            try:
                defs = list(read_tiles(p))
            except Exception:  # a .patch.tiles in a format we don't read
                continue
            for s in defs:
                have = sheets.get(s["name"])
                if not have:
                    continue
                for i, t in enumerate(s["tiles"]):
                    if i not in have or "lightR" not in t:
                        continue
                    sprite = f'{s["name"]}_{i}'
                    if sprite in light:
                        continue
                    r, g = num(t.get("lightR"), 255), num(t.get("lightG"), 255)
                    b = num(t.get("lightB", t.get("lightb")), 255)
                    rad = num(t.get("LightRadius"), 5) or 5
                    light[sprite] = [r, g, b, rad]
    on = {}
    for name, idxs in sheets.items():
        m = re.match(r"^(.*)_on$", name) or re.match(r"^(.*)_ON(_\d+)$", name)
        if not m:
            continue
        base = m.group(1) + (m.group(2) if m.lastindex == 2 else "")
        if base not in sheets:
            continue
        for i in idxs & sheets[base]:
            on[f"{base}_{i}"] = f"{name}_{i}"
    with open(OUT, "w") as f:
        json.dump({"light": light, "on": on}, f, separators=(",", ":"))
    print(f"LIGHTS {len(light)} light sources, {len(on)} lit versions -> {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
