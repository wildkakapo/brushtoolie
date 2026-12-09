"""Which tiles give off light, for the site's night mode.

Reads the light settings from every mod's tile definitions (lightR / lightG / lightB / LightRadius) and pairs each
sprite with its lit version, if there is one (a sheet "<name>_on" with the same tile number: neon signs, lamps,
arcade machines, ovens...). Writes data/lights.json:
  {"light": {sprite: [r, g, b, radius]}, "on": {sprite: lit sprite}, "spot": {sprite: [x, y, r, g, b]}}
"spot" is where the light comes from, in pixels of the sprite's atlas cell (96 x 192): the bulb or shade of a lamp,
the tube of a sign. With a lit version it's the middle of what changes when it's switched on; without, the brightest
part of the top of the sprite (lamps shine from their heads). r, g, b is the color of that part at full strength,
for the glow of signs that have no light color of their own (a cyan tube glows cyan).
Only sprites that are in data/catalog.json are listed.

Usage: .venv/bin/python -I tools/lights.py
"""
import json
import os
import re
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from modfiles import ROOT, collection_mods, vanilla  # noqa: E402
from pzformats import read_tiles  # noqa: E402

CATALOG = os.environ.get("BT_CATALOG", os.path.join(ROOT, "data", "catalog.json"))
OUT = os.path.join(ROOT, "data", "lights.json")
ATLAS = os.path.join(ROOT, "data", "atlas")
CW, CH, COLS = 96, 192, 8


class Cells:
    """Atlas cells as RGBA arrays, one atlas file open at a time."""
    def __init__(self, cat):
        self.where = {f'{sh["name"]}_{t["i"]}': (sh["file"], pos, t.get("b"))
                      for m in cat["mods"] for sh in m["sheets"] for pos, t in enumerate(sh["tiles"])}
        self.files = {}

    def get(self, sprite):
        if sprite not in self.where:
            return None, None
        f, pos, b = self.where[sprite]
        if f not in self.files:
            if len(self.files) > 6:
                self.files.pop(next(iter(self.files)))
            self.files[f] = np.asarray(Image.open(os.path.join(ATLAS, f)).convert("RGBA")).astype(np.float32)
        x, y = (pos % COLS) * CW, (pos // COLS) * CH
        return self.files[f][y:y + CH, x:x + CW], b


def lum(a):
    return a[..., 0] * 0.3 + a[..., 1] * 0.59 + a[..., 2] * 0.11


def centroid(w, a):
    tot = w.sum()
    if tot <= 0:
        return None
    ys, xs = np.mgrid[0:w.shape[0], 0:w.shape[1]]
    rgb = [float((a[..., c] * w).sum() / tot) for c in range(3)]
    f = 255 / max(max(rgb), 1)
    return [round(float((xs * w).sum() / tot)), round(float((ys * w).sum() / tot)), *[round(v * f) for v in rgb]]


def spot(cells, sprite, lit):
    a, b = cells.get(sprite)
    if a is None:
        return None
    if lit:
        c, _ = cells.get(lit)
        if c is not None:
            gain = np.clip(lum(c) * c[..., 3] / 255 - lum(a) * a[..., 3] / 255, 0, None)
            if (gain > 40).sum() >= 6:
                # weight by how colorful as well as how much brighter: a tube's color, not its white-hot core
                sat = c[..., :3].max(axis=2) - c[..., :3].min(axis=2)
                return centroid(np.where(gain > 40, gain * (sat + 20), 0), c)
            a = c
    alpha = a[..., 3] > 128
    if not alpha.any():
        return None
    rows = np.where(alpha.any(axis=1))[0]
    top, bot = rows[0], rows[-1]
    head = alpha.copy()
    head[top + max(6, int((bot - top) * 0.4)) + 1:] = False  # the top 40% of the sprite
    L = np.where(head, lum(a), 0)
    if not head.any():
        return None
    cut = np.percentile(L[head], 75)
    return centroid(np.where(head & (L >= cut), L + 1, 0), a)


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
    cells, spots = Cells(cat), {}
    for sprite in sorted(set(light) | set(on), key=lambda n: cells.where.get(n, ("", 0, None))[:2]):
        xy = spot(cells, sprite, on.get(sprite))
        if xy:
            spots[sprite] = xy
    with open(OUT, "w") as f:
        json.dump({"light": light, "on": on, "spot": spots}, f, separators=(",", ":"))
    print(f"LIGHTS {len(light)} light sources, {len(on)} lit versions, {len(spots)} light spots -> {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()
