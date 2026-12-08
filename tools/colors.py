"""Tag every tile with its main colors, for the gallery's color filter (like the Sims' color swatches).

Each sheet's atlas is mapped onto a fixed palette of reference colors (fast: done by Pillow in C), every
reference color belongs to one of the COLORS buckets, and a tile gets every bucket that covers at least
SHARE of its visible pixels (plus its biggest bucket). Stored as a bitmask t["k"] in data/catalog.json,
with the bucket list as cat["colors"].

Needs the tile bounds from bounds.py. extract.py runs both; run by hand after re-making the atlases:
    .venv/bin/python -I tools/colors.py
"""
import colorsys
import json
import os
from collections import Counter

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "data", "catalog.json")
ATLAS_DIR = os.path.join(ROOT, "data", "atlas")

# id, label, swatch color for the UI
COLORS = [
    ("red", "Red", "#c0392b"), ("orange", "Orange", "#e67e22"), ("yellow", "Yellow", "#f1c40f"),
    ("green", "Green", "#4f9d48"), ("blue", "Blue", "#3b7dd8"), ("purple", "Purple", "#8e5cc8"),
    ("pink", "Pink", "#e87aa8"), ("brown", "Brown", "#7a5230"), ("beige", "Beige", "#d8c3a0"),
    ("white", "White", "#f2f2f2"), ("grey", "Grey", "#8a8a8a"), ("black", "Black", "#1e1e1e"),
]
CIDX = {c[0]: i for i, c in enumerate(COLORS)}
SHARE = 0.2      # a color must cover this much of the tile to be tagged
ALPHA_MIN = 128  # pixels at least this opaque count


def bucket(h, s, v):
    """h in degrees, s/v in 0..1 -> color id."""
    if v < 0.2:
        return "black"
    if s < 0.12:
        return "white" if v > 0.82 else "grey"
    warm = 12 <= h < 65
    if s < 0.3:
        if warm:
            return "beige" if v >= 0.6 else "brown"
        return "white" if v > 0.9 else "grey"
    if h < 12 or h >= 345:
        return "pink" if (v > 0.85 and s < 0.5) else "red"
    if h < 45:
        return "orange" if (v >= 0.75 and s >= 0.6) else ("beige" if v >= 0.75 else "brown")
    if h < 68:
        return "yellow" if v >= 0.6 else "green"
    if h < 170:
        return "green"
    if h < 255:
        return "blue"
    if h < 290:
        return "purple"
    return "pink" if v > 0.5 else "purple"


def build_palette():
    """Reference colors on an HSV grid plus greys; returns (palette image, bucket index per palette entry)."""
    refs = []
    for hi in range(18):  # 18 hues x 3 saturations x 4 values = 216
        for s in (0.25, 0.55, 0.9):
            for v in (0.3, 0.55, 0.8, 1.0):
                refs.append(colorsys.hsv_to_rgb(hi / 18, s, v))
    for k in range(16):  # + 16 greys from black to white
        g = k / 15
        refs.append((g, g, g))
    assert len(refs) <= 256
    rgb = [tuple(round(c * 255) for c in r) for r in refs]
    buckets = []
    for r, g, b in rgb:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        buckets.append(CIDX[bucket(h * 360, s, v)])
    flat = [c for px in rgb for c in px]
    flat += flat[:3] * (256 - len(rgb))  # pad: extra entries repeat the first color
    buckets += [buckets[0]] * (256 - len(rgb))
    pal = Image.new("P", (1, 1))
    pal.putpalette(flat)
    return pal, buckets


def main():
    cat = json.load(open(CATALOG))
    cw, ch = cat["cell"]
    cols = cat["cols"]
    pal, buckets = build_palette()
    lut = [0 if a < ALPHA_MIN else 255 for a in range(256)]
    counts = Counter()
    for mod in cat["mods"]:
        for sh in mod["sheets"]:
            with Image.open(os.path.join(ATLAS_DIR, sh["file"])) as im:
                im = im.convert("RGBA")
                q = im.convert("RGB").quantize(palette=pal, dither=Image.Dither.NONE)
                alpha = im.getchannel("A").point(lut)
            for pos, t in enumerate(sh["tiles"]):
                t.pop("k", None)
                if "b" not in t:
                    continue
                bx, by, bw, bh = t["b"]
                x0, y0 = (pos % cols) * cw + bx, (pos // cols) * ch + by
                box = (x0, y0, x0 + bw, y0 + bh)
                hist = q.crop(box).histogram(mask=alpha.crop(box))
                per = [0] * len(COLORS)
                for i, n in enumerate(hist[:256]):
                    if n:
                        per[buckets[i]] += n
                total = sum(per)
                if not total:
                    continue
                top = max(range(len(per)), key=per.__getitem__)
                mask = 1 << top
                for i, n in enumerate(per):
                    if n >= SHARE * total:
                        mask |= 1 << i
                t["k"] = mask
                for i in range(len(COLORS)):
                    if mask & (1 << i):
                        counts[i] += 1
    cat["colors"] = [{"id": cid, "label": label, "hex": hx, "count": counts[i]} for i, (cid, label, hx) in enumerate(COLORS)]
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print("COLORS " + ", ".join(f"{label} {counts[i]}" for i, (_c, label, _h) in enumerate(COLORS)))


if __name__ == "__main__":
    main()
