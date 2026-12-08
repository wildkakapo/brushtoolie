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
SHAPE = (8, 16)
# --- leftovers (no name, no wall pattern)
MIRROR_WINDOW = 8     # look this many tiles ahead in the sheet for a piece's mirror image (its W/N twin)
MIRROR_SHAPE = 0.8    # silhouettes must overlap this much once one is flipped
MIRROR_COLOR = 28     # and their average colours be this close
# categories made of materials or of multi-piece things: pieces of the same texture anywhere in the sheet join
# up, then neighbouring pieces that look alike run together into one item (not floors: there neighbours are
# usually different woods / tiles, and a sheet is laid out shape by shape)
TEXTURE = 9           # pieces whose average colours are this close are the same texture cut to other shapes
RUN_CATS = {"floors": None, "roofs": 30, "overlays": 30, "walls": 30, "fences": 30, "stairs": 30, "street": 30,
            "signs": 30, "windows": 30, "doors": 30, "lighting": 26, "industrial": 26, "plants": 26}
RUN_GAP = 2           # pieces at most this far apart in the sheet
MAX_PLAIN = 16      # most tiles in a group of same-named objects that have no facings
SAME_TEXTURE = 34   # max distance between average colours (RGB, 0-255) for one wall pattern


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def tile_colors(sh, tiles, cw, ch, cols, shapes=None):
    """Average RGB of the visible pixels of each of `tiles` (positions in the sheet). With a `shapes` dict, also
    fills it with each tile's silhouette at 8x16 and mirrored, for spotting W/N mirror pairs."""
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
            if shapes is not None:
                small = mask.resize(SHAPE, Image.BILINEAR)
                shapes[pos] = (bw, bh, bytes(v > 127 for v in small.tobytes()),
                               bytes(v > 127 for v in small.transpose(Image.FLIP_LEFT_RIGHT).tobytes()))
    return out


def same_shape(a, b):
    """How well silhouette bytes a and b overlap (0..1)."""
    both = sum(1 for x, y in zip(a, b) if x and y)
    either = sum(1 for x, y in zip(a, b) if x or y)
    return both / either if either else 0


def is_structural(t, wall_cat):
    p = t.get("p") or {}
    if p.get("CustomName"):
        return False
    return any(k in p for k in WALLS + FRAMES) or t.get("c") == wall_cat


def wn_twins(p, q):
    """Do tile props p and q say W-version / N-version of the same thing (windowW + windowN, doorW + doorN...)?"""
    ws = {k[:-1] for k in p if len(k) > 1 and k.endswith("W")}
    return bool(ws & {k[:-1] for k in q if len(k) > 1 and k.endswith("N")})


def group_rest(tiles, col, shapes, cat_ids):
    """Groups for the tiles of a sheet nothing else grouped: [[positions]]."""
    rest = [q for q in sorted(range(len(tiles)), key=lambda q: tiles[q]["i"]) if "g" not in tiles[q] and q in col]
    name = lambda q: (tiles[q].get("p") or {}).get("CustomName")
    # 1. twins: the next piece (within a few) that is this one mirrored, or that the props call its N version
    units, used = [], set()
    for k, q in enumerate(rest):
        if q in used:
            continue
        unit = [q]
        p = tiles[q].get("p") or {}
        best, score = None, 0
        for r in rest[k + 1:k + 1 + MIRROR_WINDOW]:
            if r in used or tiles[r]["i"] - tiles[q]["i"] > MIRROR_WINDOW or tiles[r].get("c") != tiles[q].get("c"):
                continue
            if name(q) != name(r):
                continue
            if wn_twins(p, tiles[r].get("p") or {}) and tiles[r]["i"] == tiles[q]["i"] + 1:
                best = r
                break
            a, b = shapes[q], shapes[r]
            if abs(a[0] - b[0]) > 3 or abs(a[1] - b[1]) > 3 or dist(col[q], col[r]) > MIRROR_COLOR:
                continue
            if a[2] == b[2]:
                continue  # the same silhouette unflipped: a variant, not a twin
            sc = same_shape(a[3], b[2])
            if sc >= MIRROR_SHAPE and sc > score and sc > same_shape(a[2], b[2]):
                best, score = r, sc
        if best is not None:
            unit.append(best)
        used.update(unit)
        units.append(unit)
    ucol = lambda u: [sum(col[q][j] for q in u) / len(u) for j in range(3)]
    # 2. same texture, other shape: in material categories, units of (near) identical colour anywhere in the sheet
    merged = []
    for u in units:
        cid = cat_ids[tiles[u[0]].get("c", 0)]
        if cid in RUN_CATS:
            c = ucol(u)
            home = next((m for m in merged if m.get("c") == cid and m["name"] == name(u[0]) and dist(c, m["col"]) < TEXTURE), None)
            if home:
                home["u"] += u
                continue
            merged.append({"c": cid, "name": name(u[0]), "col": c, "u": list(u)})
        else:
            merged.append({"u": list(u)})
    units = sorted((m["u"] for m in merged), key=lambda u: min(tiles[q]["i"] for q in u))
    # 3. runs: in multi-piece categories, neighbouring units that look alike join up
    out, run = [], None
    for u in units:
        cid = cat_ids[tiles[u[0]].get("c", 0)]
        limit = RUN_CATS.get(cid)
        if run and limit and run["c"] == cid and run["name"] == name(u[0]) \
                and min(tiles[q]["i"] for q in u) - run["last"] <= RUN_GAP and dist(ucol(u), [s / run["n"] for s in run["sum"]]) < limit:
            run["members"] += u
            run["sum"] = [s + x * len(u) for s, x in zip(run["sum"], ucol(u))]
            run["n"] += len(u)
            run["last"] = max(tiles[q]["i"] for q in u)
            continue
        if run:
            out.append(run["members"])
        run = {"c": cid, "name": name(u[0]), "members": list(u), "sum": [x * len(u) for x in ucol(u)], "n": len(u),
               "last": max(tiles[q]["i"] for q in u)} if limit else None
        if not limit:
            out.append(u)
    if run:
        out.append(run["members"])
    return [m for m in out if len(m) > 1]


def main():
    cat = json.load(open(CATALOG))
    cw, ch = cat["cell"]
    cols = cat["cols"]
    wall_cat = next(i for i, c in enumerate(cat["categories"]) if c["id"] == "walls")
    next_g = 1
    n_obj = n_wall = tiles_obj = tiles_wall = n_rest = tiles_rest = 0
    cat_ids = [c["id"] for c in cat["categories"]]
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
            shapes = {}
            col = tile_colors(sh, range(len(tiles)), cw, ch, cols, shapes)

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
            # --- leftovers: W/N mirror twins, then runs of look-alike neighbours
            made = group_rest(tiles, col, shapes, cat_ids)
            for members in made:
                for q in members:
                    tiles[q]["g"] = next_g
                next_g += 1
                n_rest += 1
                tiles_rest += len(members)
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print(f"GROUPS {n_obj} objects ({tiles_obj} tiles), {n_wall} wall patterns ({tiles_wall} tiles), "
          f"{n_rest} pairs/runs ({tiles_rest} tiles)")


if __name__ == "__main__":
    main()
