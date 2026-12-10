"""Extract every tile sprite from the collection's mods (and the base game, as "vanilla") into per-tilesheet WebP atlases + a JSON catalog.

Usage: .venv/bin/python -I tools/extract.py [--only WORKSHOP_ID ...] [--cell 64]
Output: data/atlas/<sheet>.webp, data/catalog.json
"""
import argparse
import io
import json
import math
import os
import re
import sys
import time

from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from modfiles import ROOT, collection_mods, vanilla  # noqa: E402
from pzformats import iter_pack_pages, read_tiles  # noqa: E402

COLS = 8
# Properties worth keeping for search / display (the rest is engine noise).
KEEP_PROPS = {
    "CustomName", "GroupName", "Facing", "IsMoveAble", "container", "ContainerCapacity",
    "SpriteGridPos", "Material", "Material2", "Material3", "solidfloor", "WallN", "WallW", "WallNW",
    "doorN", "doorW", "windowN", "windowW", "DoorWallN", "DoorWallW", "WindowN", "WindowW",
    "lightR", "LightPolyStyle", "IsTable", "IsTableTop", "IsHigh", "IsLow", "isSurfaceOffset",
    "Surface", "BlocksPlacement", "CustomItem", "PickUpWeight", "PickUpLevel", "PickUpTool",
    "streetlight", "WaterPiped", "waterAmount", "FloorOverlay", "attachedFloor", "vegitation",
    "tree", "Bed", "IsFridge", "Freezer", "IsStackable", "CanBreak", "bed", "IsPaintable",
    "GenericCraftingSurface", "CookingCounter", "IsFloorOverlay", "MoveType",
}
NUM_SUFFIX = re.compile(r"^(.*)_(\d+)$")


def sheet_of(name):
    m = NUM_SUFFIX.match(name)
    if m:
        return m.group(1), int(m.group(2))
    return name, 0


def safe_file(name):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--cell", type=int, default=64, help="thumbnail cell width (height = 2x)")
    ap.add_argument("--quality", type=int, default=78)
    args = ap.parse_args()

    cw, ch = args.cell, args.cell * 2
    out_dir = os.path.join(ROOT, "data")
    atlas_dir = os.path.join(out_dir, "atlas")
    os.makedirs(atlas_dir, exist_ok=True)

    seen_sprites = {}  # sprite name -> mod title that provided it first
    catalog = {"generated": time.strftime("%Y-%m-%d %H:%M"), "cell": [cw, ch], "cols": COLS, "mods": []}
    atlas_names = set()

    for mod in [*collection_mods(), *vanilla()]:
        if args.only and mod["workshop_id"] not in args.only:
            continue
        t0 = time.time()
        # Tile definitions: sheet name -> list of props per index
        defs = {}
        for p in mod["tiles"]:
            try:
                for s in read_tiles(p):
                    defs.setdefault(s["name"], s)
            except Exception as err:  # e.g. a .patch.tiles in a format we don't read
                print(f"  skipped {os.path.basename(p)}: {err}", flush=True)

        # Render every sprite into its own cell-sized thumbnail, grouped by sheet.
        sheets = {}  # sheet -> {index: Image}
        dupes = 0
        for p in mod["packs"]:
            for _page_name, entries, png in iter_pack_pages(p):
                page = None
                for e in entries:
                    name = e["name"]
                    if name in seen_sprites:
                        dupes += 1
                        continue
                    if e["w"] <= 0 or e["h"] <= 0:
                        continue
                    if page is None:
                        page = Image.open(io.BytesIO(png)).convert("RGBA")
                    seen_sprites[name] = mod["title"]
                    sprite = page.crop((e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"]))
                    fw, fh = max(e["fw"], 1), max(e["fh"], 1)
                    full = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
                    full.paste(sprite, (e["ox"], e["oy"]))
                    # Scale so a standard 128x256 tile fills the cell; bottom-align anything else.
                    scale = min(cw / 128, ch / 256)
                    if fw * scale > cw or fh * scale > ch:
                        scale = min(cw / fw, ch / fh)
                    tw, th = max(1, round(fw * scale)), max(1, round(fh * scale))
                    thumb = full.resize((tw, th), Image.LANCZOS)
                    cell = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
                    cell.paste(thumb, ((cw - tw) // 2, ch - th))
                    sheet, idx = sheet_of(name)
                    sheets.setdefault(sheet, {})[idx] = cell

        mod_entry = {
            "id": mod["workshop_id"],
            "title": mod["title"],
            "modDir": mod["mod_dir"],
            "sheets": [],
        }
        count = 0
        for sheet in sorted(sheets, key=str.lower):
            cells = sheets[sheet]
            idxs = sorted(cells)
            rows = math.ceil(len(idxs) / COLS)
            atlas = Image.new("RGBA", (COLS * cw, rows * ch), (0, 0, 0, 0))
            tiles = []
            sdef = defs.get(sheet)
            for pos, idx in enumerate(idxs):
                atlas.paste(cells[idx], ((pos % COLS) * cw, (pos // COLS) * ch))
                props = {}
                if sdef and idx < len(sdef["tiles"]):
                    props = {k: v for k, v in sdef["tiles"][idx].items() if k in KEEP_PROPS}
                t = {"i": idx}
                if props:
                    t["p"] = props
                tiles.append(t)
            fname = safe_file(sheet)
            while fname.lower() in atlas_names:
                fname += "_"
            atlas_names.add(fname.lower())
            atlas.save(os.path.join(atlas_dir, fname + ".webp"), "WEBP", quality=args.quality, method=4)
            mod_entry["sheets"].append({"name": sheet, "file": fname + ".webp", "rows": rows, "tiles": tiles})
            count += len(tiles)
        mod_entry["count"] = count
        if count:
            catalog["mods"].append(mod_entry)
        print(f"{mod['title'][:40]:40s} sheets={len(sheets):4d} sprites={count:6d} dupes={dupes:5d} {time.time()-t0:6.1f}s", flush=True)

    with open(os.path.join(out_dir, "catalog.json"), "w") as f:
        json.dump(catalog, f, separators=(",", ":"))
    total = sum(m["count"] for m in catalog["mods"])
    print("TOTAL", total)
    import bounds  # visible area of every tile, for the square cropped thumbnails (categorize uses it too)
    bounds.main()
    import categorize  # tag every tile with a browsing category
    categorize.main()
    import colors  # main colors of every tile, for the color filter (needs the bounds)
    colors.main()
    import group  # one catalog item per object (parts + facings) and per wall pattern (needs the bounds)
    group.main()
    import assemble  # piece murals and floor patterns back together (needs the groups)
    assemble.main()
    import pieces  # piece split signs, objects and graffiti back together
    pieces.main()
    import puzzle  # put big structures (rides, airliners, chimneys) back together whole
    puzzle.main()
    import themes  # style collections (Cyberpunk) for the Rooms tab (needs the rooms)
    themes.main()
    import labels  # hand-given labels: type, rooms, styles and names of every item (tools/labels/*.tsv)
    labels.main()
    import lights  # which tiles give off light and their lit versions, for night mode (data/lights.json)
    lights.main()


if __name__ == "__main__":
    main()
