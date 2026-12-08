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

Colours are compared in CIELAB with lightness counted at half weight: the game shades a wall's W and N faces
differently, but a red brick and a blue brick of the same pattern must never be one item. Those colour variants
are linked instead: groups of a mod with the same set of silhouettes (the same pattern or object, recoloured)
share a family number t["v"], so the gallery can offer the other colours of what's open.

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
MIRROR_COLOR = 10     # and their colours be this close (cdist)
# categories made of materials or of multi-piece things: pieces of the same texture anywhere in the sheet join
# up, then neighbouring pieces that look alike run together into one item (not floors: there neighbours are
# usually different woods / tiles, and a sheet is laid out shape by shape)
TEXTURE = 5           # pieces whose colours are this close are the same texture cut to other shapes (cdist)
RUN = 9               # neighbouring look-alike pieces (cdist)
RUN_CATS = {"floors": False, "roofs": True, "overlays": True, "walls": True, "fences": True, "stairs": True,
            "street": True, "signs": True, "windows": True, "doors": True, "lighting": True, "industrial": True,
            "plants": True}
RUN_GAP = 2           # pieces at most this far apart in the sheet
BANDS = {"signs", "lighting"}  # a sign cut into pieces keeps its height: a new height is a new sign
MAX_PLAIN = 16      # most tiles in a group of same-named objects that have no facings
SAME_TEXTURE = 9    # max colour distance (cdist) between the pieces of one wall pattern
ORPHAN_JOIN = 12    # frames / odd pieces join the nearest wall pattern only when this close in colour
SAME_NAME = 10      # same-named pieces with no facings split where colours differ more than this
ROUGH_DIFF = 7      # textures this much busier/plainer are different patterns
FAMILY_MAX = 64     # a family bigger than this is a generic shape (a plain floor square), not one pattern


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def lab(rgb):
    """sRGB 0-255 -> CIELAB (D65)."""
    lin = [((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92 for c in rgb]
    x = (0.4124 * lin[0] + 0.3576 * lin[1] + 0.1805 * lin[2]) / 0.95047
    y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    z = (0.0193 * lin[0] + 0.1192 * lin[1] + 0.9505 * lin[2]) / 1.08883
    f = lambda v: v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def cdist(a, b):
    """Colour difference of two average colours: hue and saturation count fully, lightness at half (shading)."""
    la, lb = lab(a), lab(b)
    return math.sqrt(((la[0] - lb[0]) * 0.5) ** 2 + (la[1] - lb[1]) ** 2 + (la[2] - lb[2]) ** 2)


def mean(cols):
    return [sum(c[j] for c in cols) / len(cols) for j in range(3)]


def color_split(members, col, limit):
    """Split positions into runs of one colour: each joins the first cluster whose mean is within `limit`."""
    clusters = []
    for q in members:
        if q not in col:
            continue  # nothing visible: leave it out
        home = next((c for c in clusters if cdist(col[q], mean([col[r] for r in c if r in col])) < limit), None)
        if home:
            home.append(q)
        else:
            clusters.append([q])
    return clusters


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
            st = ImageStat.Stat(rgb.crop(box), mask)
            out[pos] = tuple(st.mean)
            ROUGH[id(out), pos] = sum(st.stddev) / 3
            if shapes is not None:
                small = mask.resize(SHAPE, Image.BILINEAR)
                shapes[pos] = (bw, bh, bytes(v > 127 for v in small.tobytes()),
                               bytes(v > 127 for v in small.transpose(Image.FLIP_LEFT_RIGHT).tobytes()))
    return out


ROUGH = {}  # (id(colour dict), pos) -> how busy the texture is: stddev of its pixels


def rough(col, q):
    return ROUGH.get((id(col), q), 0)


def same_look(col, a, b, limit):
    """Same colour (cdist under `limit`) and about as busy a texture (plain teal vs patterned teal differ)."""
    return cdist(col[a] if isinstance(a, int) else a[0], col[b] if isinstance(b, int) else b[0]) < limit and \
        abs((rough(col, a) if isinstance(a, int) else a[1]) - (rough(col, b) if isinstance(b, int) else b[1])) < ROUGH_DIFF


def same_shape(a, b):
    """How well silhouette bytes a and b overlap (0..1)."""
    both = sum(1 for x, y in zip(a, b) if x and y)
    either = sum(1 for x, y in zip(a, b) if x or y)
    return both / either if either else 0


def col_of(qs, col):
    return mean([col[q] for q in qs if q in col]) if any(q in col for q in qs) else [0, 0, 0]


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
            if wn_twins(p, tiles[r].get("p") or {}) and tiles[r]["i"] == tiles[q]["i"] + 1 \
                    and same_look(col, q, r, MIRROR_COLOR * 2):
                best = r
                break
            a, b = shapes[q], shapes[r]
            if abs(a[0] - b[0]) > 3 or abs(a[1] - b[1]) > 3 or not same_look(col, q, r, MIRROR_COLOR):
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
    urough = lambda u: sum(rough(col, q) for q in u) / len(u)
    # 2. same texture, other shape: in material categories, units of (near) identical colour anywhere in the sheet
    merged = []
    for u in units:
        cid = cat_ids[tiles[u[0]].get("c", 0)]
        if cid in RUN_CATS:
            c = ucol(u)
            home = next((m for m in merged if m.get("c") == cid and m["name"] == name(u[0])
                         and same_look(col, (c, urough(u)), (m["col"], m["rough"]), TEXTURE)), None)
            if home:
                home["u"] += u
                continue
            merged.append({"c": cid, "name": name(u[0]), "col": c, "rough": urough(u), "u": list(u)})
        else:
            merged.append({"u": list(u)})
    units = sorted((m["u"] for m in merged), key=lambda u: min(tiles[q]["i"] for q in u))
    # 3. runs: in multi-piece categories, neighbouring units that look alike join up
    out, run = [], None
    for u in units:
        cid = cat_ids[tiles[u[0]].get("c", 0)]
        limit = RUN_CATS.get(cid)
        if run and limit and run["c"] == cid and run["name"] == name(u[0]) \
                and min(tiles[q]["i"] for q in u) - run["last"] <= RUN_GAP \
                and same_look(col, (ucol(u), urough(u)), ([s / run["n"] for s in run["sum"]], run["rough"]), RUN) \
                and (cid not in BANDS or abs(tiles[u[0]]["b"][3] - run["bh"]) <= 4):
            run["members"] += u
            run["sum"] = [s + x * len(u) for s, x in zip(run["sum"], ucol(u))]
            run["n"] += len(u)
            run["last"] = max(tiles[q]["i"] for q in u)
            continue
        if run:
            out.append(run["members"])
        run = {"c": cid, "name": name(u[0]), "members": list(u), "sum": [x * len(u) for x in ucol(u)], "n": len(u),
               "rough": urough(u), "bh": tiles[u[0]]["b"][3],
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
    next_v = 1
    n_fam = 0
    for mod in cat["mods"]:
        sigs = {}  # silhouette set -> [(sheet, group), ...] in this mod
        for sh in mod["sheets"]:
            tiles = sh["tiles"]
            for t in tiles:
                t.pop("g", None)
                t.pop("v", None)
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
                    for part in color_split(sorted(members, key=lambda q: tiles[q]["i"]), col, SAME_NAME):
                        if len(part) < 2:
                            continue
                        for q in part:
                            tiles[q]["g"] = next_g
                        next_g += 1
                        n_obj += 1
                        tiles_obj += len(part)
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
                    ur = sum(rough(col, q) for q in seen) / len(seen)
                    best, bd = None, SAME_TEXTURE
                    for c in clusters:
                        d = cdist(ucol, [s / c[1] for s in c[0]])
                        if d < bd and abs(ur - c[4] / c[1]) < ROUGH_DIFF:
                            best, bd = c, d
                    if best is None:
                        best = [[0, 0, 0], 0, [], set(), 0]
                        clusters.append(best)
                    best[0] = [s + x for s, x in zip(best[0], ucol)]
                    best[1] += 1
                    best[4] += ur
                    best[2].extend(unit)
                    best[3] |= {k for q in unit for k in WALLS if k in (tiles[q].get("p") or {})}
                # a pattern needs a whole wall (both faces, or the corner piece); the rest join the nearest one
                walled = [c for c in clusters if "WallNW" in c[3] or {"WallW", "WallN"} <= c[3]]
                if not walled:
                    continue
                for c in clusters:
                    if c in walled:
                        continue
                    m = [s / c[1] for s in c[0]]
                    near = min(walled, key=lambda w: cdist(m, [s / w[1] for s in w[0]]))
                    if cdist(m, [s / near[1] for s in near[0]]) < ORPHAN_JOIN:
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
            # --- this sheet's groups by silhouette set, for linking colour variants across the mod
            by_g = {}
            for q, t in enumerate(tiles):
                if "g" in t:
                    by_g.setdefault(t["g"], []).append(q)
            for g, qs in by_g.items():
                named = {(tiles[q].get("p") or {}).get("CustomName") for q in qs} - {None}
                if len(qs) < 3 and not named:
                    continue  # a pair of plain twins: same-sized pictures are different pictures, not colours
                if any(q not in shapes for q in qs):
                    continue
                key = (tuple(sorted(named)), tuple(sorted((shapes[q][0], shapes[q][1], shapes[q][2]) for q in qs)))
                sigs.setdefault(key, []).append(qs and (sh, g, col_of(qs, col)))
        # families: same silhouettes, different colours
        for fam in sigs.values():
            if len(fam) < 2 or len(fam) > FAMILY_MAX:
                continue
            # recolours only: drop groups that are the same colour as one already in (duplicates)
            keep = []
            for sh, g, c in fam:
                if all(cdist(c, k[2]) >= TEXTURE for k in keep):
                    keep.append((sh, g, c))
            if len(keep) < 2:
                continue
            for sh, g, _ in keep:
                for t in sh["tiles"]:
                    if t.get("g") == g:
                        t["v"] = next_v
            next_v += 1
            n_fam += 1
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print(f"GROUPS {n_obj} objects ({tiles_obj} tiles), {n_wall} wall patterns ({tiles_wall} tiles), "
          f"{n_rest} pairs/runs ({tiles_rest} tiles); {n_fam} colour families")


if __name__ == "__main__":
    main()
