"""Put big structures back together whole: a ferris wheel, a rollercoaster, an airliner, a factory chimney. A mod cuts
such a picture into one sprite per square and storey, so its pieces are columns of the picture half a square wide
(the part over one side of a square's floor diamond), cut again a storey up. pieces.py joins tiles that meet one
square over or a storey up; these pieces meet anywhere on screen, and a whole sheet of them is one puzzle.

Every tile is laid out on the screen lattice the game draws squares on: (u, v) puts a tile 48*u across and 24*v down
(a square over is (1, 1) or (-1, 1), a storey up is (0, -6)). Two tiles fit together at an offset when they meet along
a straight cut (vertical, or an iso diagonal) and, all along the stretch of it both cover, whatever reaches the cut on
one side carries on across it on the other, in the same colors (seam()). A fit counts only when it's clearly the best
thing for both tiles to have there (CLEAR). Then the biggest agreeing joins are made first, one at a time, each only if
the two clusters then fit everywhere they meet and nothing lands on anything else (assemble()).

What pieces.py already joined stays joined (it's where this starts from). It runs for the sheets named in
assembly_fixes.txt ("puzzle <sheet>"); "nopuz <sprite>" leaves a tile out; "place <sprite>@dx,dy,level ..." puts
tiles together by hand, one group per line, where the pictures alone can't say (modules made to repeat, flat walls);
"item <sprite> ..." makes those tiles one gallery item (its facings or states, shown one at a time) and takes them out of
whatever item they were in; a single sprite is left on its own ("alone <sheet> <id> ..." does that for many tiles of one sheet). "loose <sheet>" breaks every group on a kit sheet
(floor tiles, wall runs) into single tiles before the place and item lines are applied. "face <sprite> <Facing> <x,y>" fixes a tile whose game data names the wrong facing or grid spot ("-" drops it).
Run after pieces.py:
    .venv/bin/python -I tools/puzzle.py
"""
import collections
import json
import os
import re
import sys
from multiprocessing import Pool

from PIL import Image, ImageChops, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assemble  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.environ.get("BT_CATALOG") or os.path.join(ROOT, "data", "catalog.json")
ATLAS_DIR = os.path.join(ROOT, "data", "atlas")
CW, CH, COLS = 96, 192, 8
# offsets compared: anything whose cells overlap or touch
OFFS = [(u, v) for u in range(-2, 3) for v in range(-9, 10) if (u - v) % 2 == 0 and (u, v) != (0, 0)]
NEAR = 12        # compare tiles at most this far apart in the sheet (a mod keeps a structure's pieces together)
T_DIFF = 75      # most color difference across a seam (sum of |dR|+|dG|+|dB| between the pixels either side)
MIN_MATCH = 6    # places along the cut where both sides carry on
CLEAR = 1.3      # a fit has to beat anything else that could go in that place by this much
FAMS = [lambda x, y: x, lambda x, y: y, lambda x, y: y - x // 2, lambda x, y: y + x // 2]  # cut lines

PIECES = {}


def init(ps):
    global PIECES
    PIECES = ps


def piece(cell):
    m = cell.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    return cell.convert("RGB"), m, m.getbbox(), m.histogram()[255]


def touchbox(ba, bb, o):
    return bb[0] + o[0] <= ba[2] and ba[0] <= bb[2] + o[0] and bb[1] + o[1] <= ba[3] and ba[1] <= bb[3] + o[1]


def seam(a, b, o):
    """Piece b drawn at screen offset o from piece a -> (matched, dangling, color difference, overlap), or None if
    they don't meet. The cut is the straight line most of the pixels where they touch lie on; along it, over the
    stretch both pieces span, each place counts as matched when both sides have something there and dangling when
    only one has (a beam that stops dead at the cut)."""
    A, B = PIECES[a], PIECES[b]
    ox, oy = o
    W, H = CW + abs(ox) + 4, CH + abs(oy) + 4
    pa = (2 + max(0, -ox), 2 + max(0, -oy))
    pb = (pa[0] + ox, pa[1] + oy)
    am = Image.new("L", (W, H)); am.paste(A[1], pa)
    bm = Image.new("L", (W, H)); bm.paste(B[1], pb)
    ov = ImageChops.multiply(am, bm).histogram()[255]
    ad, bd = am.filter(ImageFilter.MaxFilter(3)), bm.filter(ImageFilter.MaxFilter(3))
    ca = ImageChops.multiply(ImageChops.subtract(am, bm), bd)
    cb = ImageChops.multiply(ImageChops.subtract(bm, am), ad)
    if ca.histogram()[255] + cb.histogram()[255] < 6:
        return (0, 0, 999, ov) if ov else None
    pts = []
    for c in (ca, cb):
        bb = c.getbbox()
        if bb is None:
            continue
        cp = c.load()
        pts += [(x, y) for y in range(bb[1], bb[3]) for x in range(bb[0], bb[2]) if cp[x, y]]
    top = None
    for fi, f in enumerate(FAMS):
        cnt = collections.Counter(f(x, y) for x, y in pts)
        for kv in cnt:
            on = cnt[kv] + cnt.get(kv - 1, 0) + cnt.get(kv + 1, 0) + cnt.get(kv + 2, 0)
            if top is None or on > top[0]:
                top = (on, fi, kv)
    on, fi, kv = top
    if on < 0.7 * len(pts):
        return (0, len(pts), 999, ov)  # touching all over the place, not along a cut
    f = FAMS[fi]
    lo, hi = kv - 1, kv + 2
    A0 = (pa[0] + A[2][0], pa[1] + A[2][1], pa[0] + A[2][2], pa[1] + A[2][3])
    B0 = (pb[0] + B[2][0], pb[1] + B[2][1], pb[0] + B[2][2], pb[1] + B[2][3])
    if fi == 0:
        band = [(x, y) for y in range(max(A0[1], B0[1]), min(A0[3], B0[3])) for x in range(lo, hi + 1) if 0 <= x < W]
        run = lambda p: p[1]
    else:
        band = [(x, y) for x in range(max(A0[0], B0[0]), min(A0[2], B0[2])) for y in range(H) if lo <= f(x, y) <= hi]
        run = lambda p: p[0]
    amp, bmp = am.load(), bm.load()
    ar = Image.new("RGB", (W, H)); ar.paste(A[0], pa)
    br = Image.new("RGB", (W, H)); br.paste(B[0], pb)
    arp, brp = ar.load(), br.load()
    at, bt = collections.defaultdict(list), collections.defaultdict(list)
    for p in band:
        if amp[p] and not bmp[p]:
            at[run(p)].append(p)
        elif bmp[p] and not amp[p]:
            bt[run(p)].append(p)
    M = D = 0
    tot = 0.0
    for t in set(at) | set(bt):
        if at[t] and bt[t]:
            M += 1
            p, q = min(((p, q) for p in at[t] for q in bt[t]), key=lambda pq: abs(pq[0][0] - pq[1][0]) + abs(pq[0][1] - pq[1][1]))
            c1, c2 = arp[p], brp[q]
            tot += abs(c1[0] - c2[0]) + abs(c1[1] - c2[1]) + abs(c1[2] - c2[2])
        else:
            D += 1
    return (M, D, tot / M if M else 999, ov)


def pair_job(job):
    a, b = job
    A, B = PIECES[a], PIECES[b]
    out = []
    for u, v in OFFS:
        o = (48 * u, 24 * v)
        if touchbox(A[2], B[2], o):
            r = seam(a, b, o)
            if r:
                out.append((a, b, (u, v)) + r)
    return out


def ok(e, na, nb):
    M, D, d, ov = e
    return ov <= max(3, 0.01 * min(na, nb)) and d <= T_DIFF and M >= MIN_MATCH and D <= M


def quality(e):
    M, D, d, _ = e
    return M * (1 - d / T_DIFF) - 0.5 * D


def assemble_sheet(ps, table, seeds, near=NEAR):
    """ps: {pos: piece}; table: {(a, b, (u, v)): seam}; seeds: [{pos: (u, v)}] already joined.
    -> [{pos: (u, v)}] the clusters after joining."""
    n = {p: ps[p][3] for p in ps}
    allg = [(quality(e), a, b, uv) for (a, b, uv), e in table.items()
            if abs(a - b) <= near and ok(e, n[a], n[b]) and quality(e) > 0]
    slot = collections.defaultdict(list)  # (tile, offset) -> how well each tile that could go there fits
    for sc, a, b, uv in allg:
        slot[a, uv].append(sc)
    for v in slot.values():
        v.sort(reverse=True)

    def clear(sc, a, b, uv):
        for k in ((a, uv), (b, (-uv[0], -uv[1]))):
            v = slot[k]
            if sc < v[0] or (len(v) > 1 and sc < CLEAR * v[1] + 2):
                return False
        return True
    good = [g for g in allg if g[1] < g[2] and clear(*g)]
    pos, cl, members = {}, {}, {}
    for c in seeds:
        r = min(c)
        members[r] = set(c)
        for p, uv in c.items():
            pos[p] = tuple(uv); cl[p] = r
    for p in ps:
        if p not in cl:
            pos[p] = (0, 0); cl[p] = p; members[p] = {p}

    def fits(ca, cb, rel):
        sup, bad = 0.0, 0
        for p in members[ca]:
            for r in members[cb]:
                du, dv = pos[r][0] + rel[0] - pos[p][0], pos[r][1] + rel[1] - pos[p][1]
                if du == 0 and dv == 0:
                    return None
                if abs(du) > 2 or abs(dv) > 9:
                    continue
                e = table.get((p, r, (du, dv)))
                if e is None and touchbox(ps[p][2], ps[r][2], (48 * du, 24 * dv)):
                    e = seam(p, r, (48 * du, 24 * dv))
                    if e:
                        table[p, r, (du, dv)] = e; table[r, p, (-du, -dv)] = e
                if e is None:
                    continue
                if e[3] > max(3, 0.01 * min(n[p], n[r])):
                    return None  # lands on top of it
                if ok(e, n[p], n[r]):
                    sup += quality(e)
                elif e[0] + e[1] >= 4:
                    bad += e[0] + e[1]
        return sup, bad

    while True:
        buckets = collections.defaultdict(float)
        for s, a, b, uv in good:
            ca, cb = cl[a], cl[b]
            if ca == cb:
                continue
            rel = (pos[a][0] + uv[0] - pos[b][0], pos[a][1] + uv[1] - pos[b][1])
            if ca > cb:
                ca, cb, rel = cb, ca, (-rel[0], -rel[1])
            buckets[ca, cb, rel] += s
        done = False
        for (ca, cb, rel), s in sorted(buckets.items(), key=lambda kv: -kv[1]):
            f = fits(ca, cb, rel)
            if f is None or f[1] > 0.15 * f[0] or f[0] < 8:
                continue
            for r in members[cb]:
                pos[r] = (pos[r][0] + rel[0], pos[r][1] + rel[1]); cl[r] = ca
            members[ca] |= members.pop(cb)
            done = True
            break
        if not done:
            break
    return [{p: pos[p] for p in m} for m in members.values()]


def to_squares(c, sides):
    """{pos: (u, v)} -> {pos: [dx, dy, level]}. A screen spot is many squares (three squares back is a storey down),
    so take the plain reading: on a W wall everything along y, on an N wall along x, else as few squares deep as
    can be, and storeys from the bottom up."""
    w = sum(1 for p in c if sides.get(p) == "W"); nn = sum(1 for p in c if sides.get(p) == "N")
    vmax = max(v for u, v in c.values())
    out = {}
    for p, (u, v) in c.items():
        if w >= 0.8 * len(c):
            l = -((u + v) // 6) if (u + v) % 6 == 0 else -round((u + v) / 6)
        elif nn >= 0.8 * len(c):
            l = (u - v) // 6 if (u - v) % 6 == 0 else round((u - v) / 6)
        else:
            l = (vmax - v) // 6
        s = v + 6 * l  # dx + dy
        dx = (s + u) // 2
        out[p] = [dx, dx - u, l]
    m = [min(a[i] for a in out.values()) for i in range(3)]
    return {p: [a[0] - m[0], a[1] - m[1], a[2] - m[2]] for p, a in out.items()}


PLACE_ITEM = re.compile(r"\s*(.+?)@(-?\d+,-?\d+,-?\d+)(?=\s|$)")


def load_places():
    """assembly_fixes.txt "place <sprite>@dx,dy,level ..." lines: {sprite: (line number, [dx, dy, level])}"""
    out = {}
    path = os.path.join(ROOT, "tools", "assembly_fixes.txt")
    for n, line in enumerate(open(path)):
        body = line.split("#")[0].strip()
        if body.startswith("place "):
            # a sheet name may hold a space ("edit_ddd_RUS_Forest Survival_01"), so read sprite@dx,dy,level items whole
            for s, at in PLACE_ITEM.findall(body[6:]):
                out[s.strip()] = (n, [int(x) for x in at.split(",")])
    return out


def load_items():
    """assembly_fixes.txt "item <sprite> ..." lines: [[sprite, ...], ...]"""
    out = []
    path = os.path.join(ROOT, "tools", "assembly_fixes.txt")
    for line in open(path):
        w = line.split("#")[0].split()
        if len(w) >= 2 and w[0] == "item":
            names, part = [], ""
            for x in w[1:]:  # a sheet name may hold a space: a word not ending in a number is half of one
                part = f"{part} {x}" if part else x
                if x.rsplit("_", 1)[-1].isdigit():
                    names.append(part); part = ""
            out.append(names)
        elif len(w) >= 3 and w[0] == "alone":  # "alone <sheet> <id> <id> ...": each of those tiles on its own
            k = next(i for i, x in enumerate(w) if i and x.isdigit())
            out += [[f"{' '.join(w[1:k])}_{x}"] for x in w[k:]]
    return out


def load_loose():
    """assembly_fixes.txt "loose <sheet>" lines: sheets of kit tiles a builder places one at a time"""
    path = os.path.join(ROOT, "tools", "assembly_fixes.txt")
    out = set()
    for line in open(path):
        w = line.split("#")[0].split(None, 1)
        if len(w) == 2 and w[0] == "loose":
            out.add(w[1].strip())
    return out


def load_faces():
    """assembly_fixes.txt "face <sprite> <Facing> <x,y>" lines: a tile whose game data names the wrong facing or
    grid spot (so one rotation of an item draws half of it); "-" drops the tag"""
    path = os.path.join(ROOT, "tools", "assembly_fixes.txt")
    out = {}
    for line in open(path):
        w = line.split("#")[0].split()
        if len(w) == 4 and w[0] == "face":
            out[w[1]] = (w[2], w[3])
    return out


def sheet_job(job):
    file, cands, seeds, near = job
    with Image.open(os.path.join(ATLAS_DIR, file)) as im:
        im = im.convert("RGBA")
        ps = {}
        for pos in cands:
            pc = piece(im.crop(((pos % COLS) * CW, (pos // COLS) * CH, (pos % COLS) * CW + CW, (pos // COLS) * CH + CH)))
            if pc[3] >= 3:
                ps[pos] = pc
    init(ps)
    keys = sorted(ps)
    cache = os.environ.get("BT_PUZZLE_CACHE")  # a folder to keep the seams in between runs (they take a while)
    cf = cache and os.path.join(cache, f"{file}.{near}.json")
    if cf and os.path.exists(cf):
        table = {(a, b, tuple(uv)): tuple(e) for a, b, uv, e in json.load(open(cf)) if a in ps and b in ps}
    else:
        table = {}
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                if b - a > near:
                    break
                for a_, b_, uv, *e in pair_job((a, b)):
                    table[a_, b_, uv] = tuple(e); table[b_, a_, (-uv[0], -uv[1])] = tuple(e)
        if cf:
            json.dump([[a, b, uv, e] for (a, b, uv), e in table.items()], open(cf, "w"))
    # something already joined that can't all be laid out here (a full wall face in it, a speck) stays as it is
    for c in seeds:
        if any(p not in ps for p in c):
            for p in c:
                ps.pop(p, None)
    table = {k: e for k, e in table.items() if k[0] in ps and k[1] in ps}
    return assemble_sheet(ps, table, [c for c in seeds if len(c) > 1 and all(p in ps for p in c)], near)


def main():
    cat = json.load(open(CATALOG))
    sheets = {sh["name"]: sh for m in cat["mods"] for sh in m["sheets"]}
    fixes = assemble.load_fixes()
    sprite = lambda sh, t: f'{sh["name"]}_{t["i"]}'
    placed = set(load_places())  # laid out by hand below, so left out of the puzzle
    jobs, names = [], []
    for name in sorted(os.environ["BT_PUZZLE"].split() if os.environ.get("BT_PUZZLE") else fixes["puzzle"]):
        sh = sheets.get(name)
        if not sh:
            continue
        tiles = sh["tiles"]
        cands = [p for p, t in enumerate(tiles) if t.get("b") and not assemble.kind_of(t) and sprite(sh, t) not in fixes["nopuz"]
                 and sprite(sh, t) not in placed]
        by = collections.defaultdict(dict)
        for p in range(len(tiles)):
            a = tiles[p].get("a")
            if a:
                by[tiles[p].get("g"), a[3] if len(a) > 3 else 0][p] = (a[0] - a[1], a[0] + a[1] - 6 * a[2])
        jobs.append((sh["file"], cands, list(by.values()), NEAR))
        names.append(name)
    with Pool() as pool:
        results = pool.map(sheet_job, jobs, chunksize=1)
    next_g = 1 + max((t.get("g") or 0) for sh in sheets.values() for t in sh["tiles"])
    n_comp = n_tiles = 0
    for name, comps in zip(names, results):
        tiles = sheets[name]["tiles"]
        sides = {p: P_side(tiles[p]["b"]) for c in comps for p in c}
        for c in comps:
            if len(c) < 2:
                continue
            old = {(tiles[p].get("g"), tuple((tiles[p].get("a") or [0, 0, 0, 0])[3:])) for p in c}
            if len(old) == 1 and all(tiles[p].get("a") for p in c):
                continue  # as pieces.py left it
            g = next_g; next_g += 1
            for p, a in to_squares(c, sides).items():
                tiles[p]["g"] = g; tiles[p]["a"] = a + [0]; tiles[p].pop("v", None)
            n_comp += 1; n_tiles += len(c)
    # kit sheets: every tile on its own (a place or item line below can still join some)
    for name in load_loose():
        for t in sheets.get(name, {}).get("tiles", []):
            t.pop("g", None); t.pop("a", None); t.pop("v", None)
    # hand placements
    places = load_places()
    by_line = collections.defaultdict(list)
    for s, (n, a) in places.items():
        by_line[n].append((s, a))
    index = {sprite(sh, t): (sh, t) for sh in sheets.values() for t in sh["tiles"]}
    for n, items in sorted(by_line.items()):
        g = next_g; next_g += 1
        for s, a in items:
            if s in index:
                t = index[s][1]
                t["g"] = g; t["a"] = a + [0]; t.pop("v", None)
        n_comp += 1; n_tiles += len(items)
    # hand-made items: these tiles together, nothing else, no layout (the app shows them as rotations)
    for items in load_items():
        g = next_g; next_g += 1
        for s in items:
            if s in index:
                t = index[s][1]
                t["g"] = g; t.pop("a", None); t.pop("v", None)
    # hand-fixed facing tags
    for s, (face, pos) in load_faces().items():
        if s in index:
            p = index[s][1].setdefault("p", {})
            for k, v in (("Facing", face), ("SpriteGridPos", pos)):
                if v == "-": p.pop(k, None)
                else: p[k] = v
    count_g = collections.Counter(t.get("g") for sh in sheets.values() for t in sh["tiles"] if t.get("g"))
    for sh in sheets.values():
        for t in sh["tiles"]:
            if t.get("g") and count_g[t["g"]] < 2:
                t.pop("g"); t.pop("v", None); t.pop("a", None)
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print(f"PUZZLED {n_comp} structures together ({n_tiles} tiles) in {len(names)} sheets")


def P_side(b):
    x, _, w, _ = b
    return "W" if x + w <= 56 else "N" if x >= 40 else None


if __name__ == "__main__":
    main()
