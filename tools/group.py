"""Group tiles that are one thing, so the gallery can show it as one catalog item (like the Sims catalog).

Two kinds of group, stored as a group number t["g"] on each member tile in data/catalog.json:

- Objects: the tiles of a sheet with the same in-game name (GroupName + CustomName), e.g. both halves of a
  couch in all four rotations (Facing / SpriteGridPos). Names with no facings are grouped when small. A sheet can hold
  the same name in several colours, so a name is split into variants: walking the tiles in order, a variant
  ends when a facing/part repeats.
- Wall patterns: the walls, corners, pillars, window frames and door frames of a sheet that share a texture.
  A wall sheet often holds several textures (vanilla puts two per atlas row), so the pieces are clustered by
  the average colour of their visible pixels; clusters with no whole wall of their own (frames, odd pieces)
  join the nearest cluster that has one. The W and N faces are shaded differently, so a piece is first paired with
  its other face (W then N next to it in the sheet; a corner joins the pair before it) and pairs are compared
  by their average.

Needs the tile bounds from bounds.py. extract.py runs it; run by hand after re-making the atlases:
    .venv/bin/python -I tools/group.py
"""
import json
import math
import os

from PIL import Image, ImageStat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "data", "catalog.json")
ATLAS_DIR = os.path.join(ROOT, "data", "atlas")

WALLS = ("WallW", "WallN", "WallNW")
FRAMES = ("WindowW", "WindowN", "DoorWallW", "DoorWallN", "WallWTrans", "WallNTrans")
ALPHA_MIN = 128
MAX_PLAIN = 16      # most tiles in a group of same-named objects that have no facings
SAME_TEXTURE = 34   # max distance between average colours (RGB, 0-255) for one wall pattern


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def tile_colors(sh, tiles, cw, ch, cols):
    """Average RGB of the visible pixels of each of `tiles` (positions in the sheet)."""
    out = {}
    with Image.open(os.path.join(ATLAS_DIR, sh["file"])) as im:
        im = im.convert("RGBA")
        rgb, alpha = im.convert("RGB"), im.getchannel("A").point(lambda a: 255 if a >= ALPHA_MIN else 0)
        for pos in tiles:
            t = sh["tiles"][pos]
            if "b" not in t:
                continue
            bx, by, bw, bh = t["b"]
            x0, y0 = (pos % cols) * cw + bx, (pos // cols) * ch + by
            box = (x0, y0, x0 + bw, y0 + bh)
            mask = alpha.crop(box)
            if not mask.getbbox():
                continue
            out[pos] = tuple(ImageStat.Stat(rgb.crop(box), mask).mean)
    return out


def is_structural(t, wall_cat):
    p = t.get("p") or {}
    if p.get("CustomName"):
        return False
    return any(k in p for k in WALLS + FRAMES) or t.get("c") == wall_cat


def main():
    cat = json.load(open(CATALOG))
    cw, ch = cat["cell"]
    cols = cat["cols"]
    wall_cat = next(i for i, c in enumerate(cat["categories"]) if c["id"] == "walls")
    next_g = 1
    n_obj = n_wall = tiles_obj = tiles_wall = 0
    for mod in cat["mods"]:
        for sh in mod["sheets"]:
            tiles = sh["tiles"]
            for t in tiles:
                t.pop("g", None)
            # --- objects: same name with facings / parts
            names = {}
            for pos, t in enumerate(tiles):
                p = t.get("p") or {}
                if p.get("CustomName"):
                    names.setdefault((p.get("GroupName"), p["CustomName"]), []).append(pos)
            # a name with no facings at all is kept whole when small (a chair drawn four ways without Facing tags);
            # a big one is more likely a catch-all name ("Painting") over different things
            oriented = lambda v: any((tiles[q].get("p") or {}).get("Facing") or (tiles[q].get("p") or {}).get("SpriteGridPos") for q in v)
            objs = [v for v in names.values() if len(v) > 1 and (oriented(v) or len(v) <= MAX_PLAIN)]
            # --- wall pieces
            struct = [pos for pos, t in enumerate(tiles) if is_structural(t, wall_cat)]
            has_wall = sum(1 for q in struct if any(k in (tiles[q].get("p") or {}) for k in WALLS))
            if not objs and has_wall < 2:
                continue
            need = [q for v in objs for q in v] + (struct if has_wall >= 2 else [])
            col = tile_colors(sh, need, cw, ch, cols)

            for members in objs:
                if not oriented(members):
                    for q in members:
                        tiles[q]["g"] = next_g
                    next_g += 1
                    n_obj += 1
                    tiles_obj += len(members)
                    continue
                variants, cur, seen = [], [], set()
                for q in sorted(members, key=lambda q: tiles[q]["i"]):
                    p = tiles[q]["p"]
                    k = (p.get("Facing"), p.get("SpriteGridPos"))
                    if k in seen:
                        variants.append(cur)
                        cur, seen = [], set()
                    cur.append(q)
                    seen.add(k)
                variants.append(cur)
                for v in variants:
                    if len(v) < 2:
                        continue
                    for q in v:
                        tiles[q]["g"] = next_g
                    next_g += 1
                    n_obj += 1
                    tiles_obj += len(v)

            if has_wall >= 2:
                # pair each piece with its other face: W then N, window W then N, door W then N; a corner joins the pair
                by_i = {tiles[q]["i"]: q for q in struct if "g" not in tiles[q]}
                face = lambda q: next((k for k in ("WallNW",) + WALLS[:2] + FRAMES if k in (tiles[q].get("p") or {})), None)
                units, used = [], set()
                for q in sorted(by_i.values(), key=lambda q: tiles[q]["i"]):
                    if q in used:
                        continue
                    unit, i, f = [q], tiles[q]["i"], face(q)
                    partner = {"WallW": "WallN", "WindowW": "WindowN", "DoorWallW": "DoorWallN", "WallWTrans": "WallNTrans"}.get(f)
                    nxt = by_i.get(i + 1)
                    if partner and nxt is not None and nxt not in used and face(nxt) == partner:
                        unit.append(nxt)
                        c3 = by_i.get(i + 2)
                        if f == "WallW" and c3 is not None and c3 not in used and face(c3) == "WallNW":
                            unit.append(c3)
                    used.update(unit)
                    units.append(unit)
                clusters = []  # [sum rgb, n, members, has a plain wall]
                orphans = []
                for unit in units:
                    seen = [q for q in unit if q in col]
                    if not seen:
                        orphans.extend(unit)
                        continue
                    ucol = [sum(col[q][j] for q in seen) / len(seen) for j in range(3)]
                    best, bd = None, SAME_TEXTURE
                    for c in clusters:
                        d = dist(ucol, [s / c[1] for s in c[0]])
                        if d < bd:
                            best, bd = c, d
                    if best is None:
                        best = [[0, 0, 0], 0, [], set()]
                        clusters.append(best)
                    best[0] = [s + x for s, x in zip(best[0], ucol)]
                    best[1] += 1
                    best[2].extend(unit)
                    best[3] |= {k for q in unit for k in WALLS if k in (tiles[q].get("p") or {})}
                # a pattern needs a whole wall (both faces, or the corner piece); the rest join the nearest one
                walled = [c for c in clusters if "WallNW" in c[3] or {"WallW", "WallN"} <= c[3]]
                if not walled:
                    continue
                for c in clusters:
                    if c in walled:
                        continue
                    mean = [s / c[1] for s in c[0]]
                    near = min(walled, key=lambda w: dist(mean, [s / w[1] for s in w[0]]))
                    near[2].extend(c[2])
                # pieces with nothing visible go with the sheet's first pattern
                walled[0][2].extend(orphans)
                for c in walled:
                    if len(c[2]) < 2:
                        continue
                    for q in c[2]:
                        tiles[q]["g"] = next_g
                    next_g += 1
                    n_wall += 1
                    tiles_wall += len(c[2])
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print(f"GROUPS {n_obj} objects ({tiles_obj} tiles), {n_wall} wall patterns ({tiles_wall} tiles)")


if __name__ == "__main__":
    main()
