"""Measure the visible part of every tile so the gallery can show square, cropped thumbnails.

Project Zomboid sprites sit on a tall 1:2 canvas (room for walls and tall furniture above the floor
diamond), so most tiles are a small picture at the bottom of a mostly empty cell. This reads each
sheet's atlas and stores the bounding box of the non-transparent pixels of every cell as
t["b"] = [x, y, w, h] (in atlas cell pixels) in data/catalog.json. Fully transparent tiles get no "b".

extract.py runs this automatically; run it by hand after re-making the atlases (about a minute):
    .venv/bin/python -I tools/bounds.py
"""
import json
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "data", "catalog.json")
ATLAS_DIR = os.path.join(ROOT, "data", "atlas")
ALPHA_MIN = 16  # ignore near-invisible fringe pixels from resizing / compression


def main():
    cat = json.load(open(CATALOG))
    cw, ch = cat["cell"]
    cols = cat["cols"]
    lut = [0 if a < ALPHA_MIN else 255 for a in range(256)]
    n = empty = 0
    for mod in cat["mods"]:
        for sh in mod["sheets"]:
            with Image.open(os.path.join(ATLAS_DIR, sh["file"])) as im:
                alpha = im.convert("RGBA").getchannel("A").point(lut)
            for pos, t in enumerate(sh["tiles"]):
                x0, y0 = (pos % cols) * cw, (pos // cols) * ch
                box = alpha.crop((x0, y0, x0 + cw, y0 + ch)).getbbox()
                n += 1
                if box:
                    t["b"] = [box[0], box[1], box[2] - box[0], box[3] - box[1]]
                else:
                    t.pop("b", None)
                    empty += 1
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print(f"bounds: {n} tiles measured, {empty} fully transparent")


if __name__ == "__main__":
    main()
