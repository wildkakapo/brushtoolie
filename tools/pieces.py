"""Piece together objects and signs that a mod cut into one sprite per square: a long shop sign, a billboard on legs,
a double door, a big machine, a graffiti piece across two walls. Each piece is one tile of its own, so the gallery
showed them as loose fragments.

Two tiles of a sheet are neighbours when one, set down one square over (or one storey up), carries on exactly where
the other stops:
  - their outlines touch along a stretch of at least MIN_CONTACT pixels without lying on top of each other,
  - the colors on either side of that seam agree (mean RGB distance under MAX_DIFF),
  - each is the other's best fit in that direction,
  - and neither fits a copy of itself the same way (counters, fences, trims and grime are made to repeat, so fitting
    says nothing about them being one thing).
Only tiles near each other in the sheet (or in the same group) are compared, since that's where mods keep the pieces.
Linked tiles are laid out in squares and storeys and stored like assemble.py's pictures, with a 4th number:
t["a"] = [dx, dy, level, k]. Pieces of one existing group (an object with several facings) keep their group, k numbering
the whole versions in it, so R can still turn the object. Run after assemble.py (extract.py does):
    .venv/bin/python -I tools/pieces.py
"""
import json, os, sys, collections
from multiprocessing import Pool
from PIL import Image, ImageChops, ImageFilter, ImageStat

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assemble  # noqa: E402  (kind_of: full wall faces and floors, which assemble.py handles)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.environ.get("BT_CATALOG") or os.path.join(ROOT, "data", "catalog.json")
ATLAS_DIR = os.path.join(ROOT, "data", "atlas")
CW, CH, COLS = 96, 192, 8

MIN_CONTACT = 12   # pixels of shared outline
MAX_DIFF = 40      # mean RGB distance across the seam
MAX_DIFF_ROW = 55  # ... for tiles side by side in a sheet row (glow and soft edges spill over the cut)
STRAIGHT = 0.6    # share of the seam that must lie on one straight line (vertical, horizontal or iso diagonal)
MIN_RUN = 10       # ... and run unbroken for this many pixels
MIN_PIXELS = 350   # thinner pieces (neon tube bends, bulb strings) are modular parts, not slices of one picture
NEAR = 9           # compare tiles at most this far apart in the sheet
LETTER_GAP = 6     # the most room between two letters of a word across a cut (separate posters and labels sit further apart)
SKIP_CATS = {"walls", "roofs", "floors", "rugs", "fences", "stairs", "plants"}
# the slices of a sign cut off at their cells' edges (see edge_fit()); elsewhere things next to each other in a sheet are mostly different
# ones (window colors, paintings), and big structures would chain up into one heap
EDGE_CATS = {"signs"}
# one step to the next square / storey -> where its sprite is drawn, relative to this one (atlas pixels)
STEPS = {(1, 0, 0): (48, 24), (0, 1, 0): (-48, 24), (0, 0, 1): (0, -144)}


def eligible(t, cats):

    p = t.get("p") or {}
    b = t.get("b")
    return (b and b[2] * b[3] >= 60 and "a" not in t and "SpriteGridPos" not in p
            and cats[t["c"]] not in SKIP_CATS and not assemble.kind_of(t))


def shifted(img, o, mode="L", size=(CW, CH)):
    c = Image.new(mode, size, 0)
    c.paste(img, o)
    return c


def count(m):
    return m.histogram()[255]


class Piece:
    def __init__(self, cell):
        self.rgb = cell.convert("RGB")
        self.m = cell.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
        self.dil = self.m.filter(ImageFilter.MaxFilter(3))
        # the same with a pixel of room round the cell: a piece cut off at its cell's edge still reaches past it
        self.dil_out = shifted(self.m, (1, 1), size=(CW + 2, CH + 2)).filter(ImageFilter.MaxFilter(3))
        self.px = self.rgb.load()
        self.n = count(self.m)
        self.mean = ImageStat.Stat(self.rgb, self.m).mean if self.n else [0, 0, 0]


def fit(A, B, o, loose=False, edge=False):
    """(contact pixels, mean color difference) of B drawn at offset o next to A, or None if they don't meet.
    edge: B is cut off right at its cell's edge (see edge_fit())."""
    bm = shifted(B.m, o)
    bd = shifted(B.dil_out, (o[0] - 1, o[1] - 1)) if edge else shifted(B.dil, o)
    contact = ImageChops.multiply(ImageChops.multiply(A.m, bd), ImageChops.invert(bm))
    n = count(contact)
    if n < MIN_CONTACT:
        return None
    if count(ImageChops.multiply(A.m, bm)) > max(6, n // 2):  # on top of each other, not side by side
        return None
    bbox = contact.getbbox()
    cp, bp, ap = contact.load(), bm.load(), A.px
    ox, oy = o
    tot = k = 0
    lines = [collections.defaultdict(list) for _ in range(4)]  # x, y, and the two iso diagonals -> places along them
    for y in range(bbox[1], bbox[3]):
        for x in range(bbox[0], bbox[2]):
            if not cp[x, y]:
                continue
            for c, key, along in zip(lines, (x, y, round(y - x / 2), round(y + x / 2)), (y, x, x, x)):
                c[key].append(along)
            cs = [B.px[xx - ox, yy - oy] for xx, yy in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                  if 0 <= xx < CW and 0 <= yy < CH and bp[xx, yy]]
            if not cs:
                continue
            a = ap[x, y]
            m = [sum(c[i] for c in cs) / len(cs) for i in range(3)]
            tot += ((a[0] - m[0]) ** 2 + (a[1] - m[1]) ** 2 + (a[2] - m[2]) ** 2) ** .5
            k += 1
    if not k:
        return None
    # a slice is cut along a straight line, and meets the next one along an unbroken stretch of it; things that
    # merely bump into each other (clutter, lattice, mesh) meet along a ragged or broken one
    best = max((len(c[v - 1]) + len(c[v]) + len(c[v + 1]), sorted(set(c[v - 1] + c[v] + c[v + 1])))
               for c in lines for v in list(c))
    if best[0] < STRAIGHT * n:
        return None
    run = top = 1
    for p, q in zip(best[1], best[1][1:]):
        run = run + 1 if q - p <= 2 else 1
        top = max(top, run)
    return (n, tot / k) if top >= MIN_RUN else None


def edge_fit(A, B, o, loose=False):
    """fit() for the next piece of a sign where one of them runs right up to its cell's edge: B drawn half outside A's
    cell (48px to the left along a W wall, to the right along an N wall) can hardly be seen from there, so look from
    its side too, and either way let the cut piece's outline reach past its edge."""
    fs = [f for f in (fit(A, B, o, loose, edge=True), fit(B, A, (-o[0], -o[1]), loose, edge=True)) if f]
    return min(fs, key=lambda f: f[1]) if fs else None


def wall_side(b):
    """'W' for a sprite hanging on a W wall (left half of the square), 'N' for one on an N wall, else None."""
    x, _, w, _ = b
    return "W" if x + w <= 56 else "N" if x >= 40 else None


def along_wall(ba, bb, step):
    """A sign on a W wall carries on along y, one on an N wall along x: not round the corner onto the other wall."""
    sides = {wall_side(ba), wall_side(bb)}
    return not (step[0] and "W" in sides or step[1] and "N" in sides)


def row_next(p, n, step, o, box, pieces):
    """For a sign found incomplete: tile n carries on tile p's lettering when it comes right before or after it in the
    sheet row, hangs on the same wall, sits in the reading direction (along x on an N wall, back along y on a W wall)
    at the same height and has the same colors. Letters with a gap between them never touch across the cut, so this
    is how the rest of a word gets found. A score like fit()'s color difference, or None."""
    side = wall_side(box[p])
    if abs(p - n) != 1 or step[2] or side is None or wall_side(box[n]) != side:
        return None
    ahead = (1, 0, 0) if side == "N" else (0, -1, 0)
    if tuple(step) != (ahead if n > p else tuple(-v for v in ahead)):
        return None
    (ax, ay, aw, ah), (bx, by, bw, bh) = box[p], box[n]
    if abs(by + bh + o[1] - ay - ah) > 40 or by + o[1] > ay + ah or ay > by + bh + o[1]:
        return None
    d = sum((x - y) ** 2 for x, y in zip(pieces[p].mean, pieces[n].mean)) ** .5
    return MAX_DIFF_ROW + d / 2 if d <= 60 else None


def touches(ba, bb, o):
    ax, ay, aw, ah = ba
    bx, by, bw, bh = bb
    bx += o[0]; by += o[1]
    return bx <= ax + aw + 1 and ax <= bx + bw + 1 and by <= ay + ah + 1 and ay <= by + bh + 1


def sheet_links(job):
    """The pieced-together things of one sheet: [{pos: [dx, dy, level]}]. job: (atlas file, [(pos, bbox, g)], {pos to
    complete})."""
    file, cand, grow, names, edge_ok, row_ok, rejected = job
    # parts of one thing share its name: two tiles with different names are different things
    other = lambda x, y: names[x] and names[y] and names[x] != names[y]
    if len(cand) < 2:
        return []
    with Image.open(os.path.join(ATLAS_DIR, file)) as im:
        im = im.convert("RGBA")
        pieces = {pos: Piece(im.crop(((pos % COLS) * CW, (pos // COLS) * CH, (pos % COLS) * CW + CW, (pos // COLS) * CH + CH)))
                  for pos, _, _ in cand}
    box = {pos: b for pos, b, _ in cand}
    grp = collections.defaultdict(list)
    for pos, _, g in cand:
        if g:
            grp[g].append(pos)
    pairs = set()
    ps = sorted(box)
    for i, a in enumerate(ps):
        for b in ps[i + 1:]:
            if b - a > NEAR:
                break
            pairs.add((a, b))
    for members in grp.values():
        if len(members) <= 24:
            for a in members:
                for b in members:
                    if a < b:
                        pairs.add((a, b))
    selfcache = {}

    def self_fit(a, step):
        if (a, step) not in selfcache:
            o = STEPS[step]
            selfcache[a, step] = fit(pieces[a], pieces[a], o) if touches(box[a], box[a], o) else None
        return selfcache[a, step]

    def edge_self(a, step):
        if (a, step, "edge") not in selfcache:
            o = STEPS[step]
            selfcache[a, step, "edge"] = edge_fit(pieces[a], pieces[a], o) if touches(box[a], box[a], o) else None
        return selfcache[a, step, "edge"]

    found = []  # (diff, -contact, a, b, step)
    edge_found = []  # the same for the next piece of a sign cut off at its cell's edge, see edge_fit()
    pairs = {(a, b) for a, b in pairs if pieces[a].n >= MIN_PIXELS and pieces[b].n >= MIN_PIXELS}
    for a, b in pairs:
        for x, y in ((a, b), (b, a)):
            for step, o in STEPS.items():
                if not touches(box[x], box[y], o) or other(x, y):
                    continue
                row = abs(x - y) == 1 and x // COLS == y // COLS or names[x] and names[x] == names[y]
                # a sign's pieces side by side in the sheet, on the same side of their squares (so not round a corner;
                # signs sticking out of a wall run across it, so either way)
                if not step[2] and row and x in edge_ok and y in edge_ok and wall_side(box[x]) and \
                        wall_side(box[x]) == wall_side(box[y]):
                    f = edge_fit(pieces[x], pieces[y], o, loose=True)
                    if f and f[1] <= MAX_DIFF_ROW and not any(
                            s and s[1] <= f[1] + 2 for s in (edge_self(x, step), edge_self(y, step))):  # not made to repeat
                        edge_found.append((f[1], -f[0], x, y, step))
                if not along_wall(box[x], box[y], step):
                    continue
                f = fit(pieces[x], pieces[y], o, loose=row)
                if not f or f[1] > (MAX_DIFF_ROW if row else MAX_DIFF):
                    continue
                if any(s and s[1] <= f[1] + 2 for s in (self_fit(x, step), self_fit(y, step))):
                    continue  # made to repeat
                found.append((f[1], -f[0], x, y, step))
    # letters of a sign with a gap between them never touch across the cut: the next tile in the sheet row, on the same
    # wall in the reading direction, at the same height and in the same colors carries the word on (see row_next()).
    # Scored after every real seam, so these come last
    rows = set()
    for p in row_ok & set(box):
        n = p + 1
        if n not in row_ok or n not in box or n // COLS != p // COLS or other(p, n):
            continue
        for step in ((1, 0, 0), (0, -1, 0)):
            o = tuple(STEPS[tuple(abs(v) for v in step)][i] * (-1 if min(step) < 0 else 1) for i in range(2))
            r = row_next(p, n, step, o, box, pieces)
            (ax, _, aw, _), (bx, _, bw, _) = box[p], box[n]
            if r is not None and max(bx + o[0] - ax - aw, ax - bx - o[0] - bw) <= LETTER_GAP:
                e = (r, 0, p, n, step) if min(step) >= 0 else (r, 0, n, p, tuple(-v for v in step))
                edge_found.append(e)
                rows.add(e[2:])
    best_from, best_to = collections.defaultdict(list), collections.defaultdict(list)
    for f in sorted(found):
        _, _, x, y, step = f
        best_from[x, step].append(f)
        best_to[y, step].append(f)
    clear = lambda fs: len(fs) < 2 or fs[1][0] > fs[0][0] * 1.25 + 3  # well ahead of the runner-up
    cand = {fs[0] for (x, step), fs in best_from.items()
            if clear(fs) and best_to[fs[0][3], step][0] == fs[0] and clear(best_to[fs[0][3], step])}
    # tiles side by side in a sheet row are usually the next slice: any good fit between them counts too
    cand |= {f for f in found if abs(f[2] - f[3]) == 1 and f[2] // COLS == f[3] // COLS}
    # each tile gets at most one neighbour per side, one way round per pair: sheet neighbours first, then best fit
    out, pair, side = [], set(), set()
    for d, _, x, y, step in sorted(cand, key=lambda f: (abs(f[2] - f[3]) != 1, f[0])):
        if (min(x, y), max(x, y)) in pair or (x, step, 1) in side or (y, step, -1) in side:
            continue
        pair.add((min(x, y), max(x, y))); side.add((x, step, 1)); side.add((y, step, -1))
        out.append((x, y, step))
    # then the next pieces of signs cut off at their cells' edges, where both still have that side free: these only
    # add on, and leave what grows (below) as it was looked at. One that ends up in something rejected would take what
    # it joined with down too, so drop those again
    root = {}
    find = lambda t: t if root.get(t, t) == t else find(root[t])
    for x, y, _ in out:
        root[find(x)] = find(y)
    growing = {find(t) for t in grow}

    def assign(edge_found, banned):
        edge, pair2, side2 = [], set(pair), set(side)
        for d, _, x, y, step in sorted(edge_found):
            if (x, y, step) in banned or find(x) in growing or find(y) in growing:
                continue
            if (min(x, y), max(x, y)) in pair2 or (x, step, 1) in side2 or (y, step, -1) in side2:
                continue
            pair2.add((min(x, y), max(x, y))); side2.add((x, step, 1)); side2.add((y, step, -1))
            edge.append((x, y, step))
        return edge

    def build(edge_found):
        banned = set()
        while True:
            edge = assign(edge_found, banned)
            comps = layout(out + edge)
            if grow:
                comps = complete(comps, grow, pieces, box, other)
            lost = {t for c in comps if rejected & c.keys() for t in c}
            drop = {e for e in edge if e[0] in lost or e[1] in lost}
            if not drop:
                return comps
            banned |= drop & rows or drop  # row links go first: what the seams found alone stays as it was

    if grow and rows:
        # what grows takes its pieces before any row link does
        grown = {t for c in build([e for e in edge_found if e[2:] not in rows]) if grow & c.keys() for t in c}
        edge_found = [e for e in edge_found if e[2:] not in rows or not {e[2], e[3]} & grown]
    return build(edge_found)


def complete(comps, grow, pieces, box, other=lambda x, y: False):
    """Find the missing pieces of a sign or object that was looked at and found incomplete (assembly_fixes.txt,
    "grow"): over and over, the best-fitting loose tile or smaller piece of the sheet goes next to it, wherever it
    meets every piece it touches there along a clean seam."""
    comps = [dict(c) for c in comps]
    for p in box:
        if not any(p in c for c in comps):
            comps.append({p: [0, 0, 0]})
    dirs = [(s, o, 1) for s, o in STEPS.items()] + [(tuple(-v for v in s), (-o[0], -o[1]), -1) for s, o in STEPS.items()]
    for _ in range(40):
        best = None
        for ci, C in enumerate(comps):
            if not grow & set(C):
                continue
            occ = {tuple(v): p for p, v in C.items()}
            slots = {(v[0] + s[0], v[1] + s[1], v[2] + s[2]) for v in occ for s, _, _ in dirs} - occ.keys()
            near = {q for p in C for q in box if abs(q - p) <= 2 * NEAR}
            for di, D in enumerate(comps):
                if di == ci or len(D) > len(C) or not near & set(D):
                    continue
                for q in near & set(D):
                    for slot in slots:
                        sh = [slot[i] - D[q][i] for i in range(3)]
                        new = {p: tuple(D[p][i] + sh[i] for i in range(3)) for p in D}
                        if any(v in occ for v in new.values()):
                            continue
                        ds, bad = [], False
                        for p, v in new.items():
                            for s, o, sign in dirs:
                                n = occ.get((v[0] + s[0], v[1] + s[1], v[2] + s[2]))
                                if n is None:
                                    continue
                                if other(p, n):
                                    bad = True
                                near_by = touches(box[p], box[n], o)
                                if near_by and not along_wall(box[p], box[n], s):
                                    bad = True
                                f = fit(pieces[p], pieces[n], o, loose=True) if near_by else None
                                if f and f[1] <= MAX_DIFF_ROW:
                                    ds.append(f[1])
                                    continue
                                if near_by and count(ImageChops.multiply(pieces[p].m, shifted(pieces[n].m, o))) > 20:
                                    bad = True  # lands on top of a piece
                                    continue
                                r = row_next(p, n, s, o, box, pieces)
                                if r is not None:
                                    ds.append(r)
                        if bad or not ds:
                            continue
                        score = sum(ds) / len(ds) - 3 * len(ds)
                        if best is None or score < best[0]:
                            best = (score, ci, di, new)
        if best is None:
            break
        _, ci, di, new = best
        comps[ci].update({p: list(v) for p, v in new.items()})
        grow = grow | set(comps[di])
        comps[di] = {}
        comps = [c for c in comps if c]
    out = []
    for c in comps:
        if len(c) >= 2:
            m = [min(v[i] for v in c.values()) for i in range(3)]
            out.append({p: [v[0] - m[0], v[1] - m[1], v[2] - m[2]] for p, v in c.items()})
    return out


def layout(links):
    adj = collections.defaultdict(list)  # links come best first (sheet neighbours), and are followed in that order
    for a, b, (dx, dy, dl) in links:
        adj[a].append((b, dx, dy, dl)); adj[b].append((a, -dx, -dy, -dl))
    seen, comps = set(), []
    for s in sorted(adj):
        if s in seen:
            continue
        place, taken, queue = {s: (0, 0, 0)}, {(0, 0, 0)}, [s]
        seen.add(s)
        while queue:
            a = queue.pop(0)
            for b, dx, dy, dl in adj[a]:
                if b in seen:
                    continue
                x, y, l = place[a]
                p = (x + dx, y + dy, l + dl)
                if p in taken:
                    continue
                place[b] = p; taken.add(p); seen.add(b); queue.append(b)
        if len(place) >= 2:
            m = [min(v[i] for v in place.values()) for i in range(3)]
            comps.append({t: [v[0] - m[0], v[1] - m[1], v[2] - m[2]] for t, v in place.items()})
    return comps


def double_doors(sheets, marked=frozenset()):
    """A double door is 8 tiles in a row: leaf A closed on a W wall, closed on an N wall, open (W), open (N), then
    leaf B the same. Closed, the two leaves stand side by side along the wall, A first, so the handles meet in the
    middle; open, each leaf stays on its own square, swung back at its hinge. Matching pixels pairs a closed leaf with
    an open one, so they're laid out by that order instead: one group, four versions (closed W/N, open W/N), R turns
    it. A door the fixes mark ("ddoor <first tile>") counts wherever it is. Returns how many doors."""
    next_g = 1 + max((t.get("g") or 0) for sh in sheets for t in sh["tiles"])
    door = lambda t, side: t is not None and f"door{side}" in (t.get("p") or {})
    n = 0
    for sh in sheets:
        # named "Double Door", or on a sheet of double doors (pert's "dbl" sheets don't name them)
        whole = any(w in sh["name"].lower() for w in ("dbl", "double"))
        double = lambda t: t is not None and (whole or "double" in ((t.get("p") or {}).get("CustomName", "") + " " + (t.get("p") or {}).get("GroupName", "")).lower())
        by_i = {t["i"]: t for t in sh["tiles"]}
        i0, top = min(by_i, default=0), max(by_i, default=-1)
        while i0 <= top:
            block = [by_i.get(i0 + k) for k in range(8)]
            if ((f'{sh["name"]}_{i0}' in marked or all(double(t) for t in block)) and door(block[0], "W") and door(block[1], "N") and door(block[4], "W")
                    and door(block[5], "N") and not any(door(block[k], s_) for k in (2, 3, 6, 7) for s_ in "WN")):
                gs = {t.get("g") for t in block}
                g = gs.pop() if len(gs) == 1 and None not in gs else None
                # keep the door's own group, unless that group holds other tiles too (a sheet group of several doors)
                if g is not None and sum(t.get("g") == g for t in sh["tiles"]) != 8:
                    g = None
                if g is None:
                    g = next_g; next_g += 1
                # version: (leaf A, leaf B, where B goes)
                for k, (a, b, step) in enumerate(((0, 4, (0, 1)), (1, 5, (1, 0)), (2, 6, (0, 1)), (3, 7, (1, 0)))):
                    for t, (dx, dy) in ((block[a], (0, 0)), (block[b], step)):
                        t["g"] = g; t["a"] = [dx, dy, 0, k]; t.pop("v", None)
                n += 1
                i0 += 8
            else:
                i0 += 1
    return n


def main():
    cat = json.load(open(CATALOG))
    cats = [c["id"] for c in cat["categories"]]
    sheets = [sh for m in cat["mods"] for sh in m["sheets"]]
    fixes = assemble.load_fixes()
    n_doors = double_doors(sheets, fixes["ddoor"])  # before the pixel matching, which pairs a closed leaf with an open one
    jobs = []
    for sh in sheets:
        cand = [(pos, t["b"], t.get("g")) for pos, t in enumerate(sh["tiles"]) if eligible(t, cats)]
        grow = {pos for pos, _, _ in cand if f'{sh["name"]}_{sh["tiles"][pos]["i"]}' in fixes["grow"]}
        names = {pos: assemble.name_of(sh["tiles"][pos]) for pos, _, _ in cand}
        edge_ok = {pos for pos, _, _ in cand if cats[sh["tiles"][pos]["c"]] in EDGE_CATS
                   and f'{sh["name"]}_{sh["tiles"][pos]["i"]}' not in fixes["noedge"]}
        row_ok = {pos for pos in edge_ok if f'{sh["name"]}_{sh["tiles"][pos]["i"]}' not in fixes["norow"]}
        rejected = {pos for pos, _, _ in cand if f'{sh["name"]}_{sh["tiles"][pos]["i"]}' in fixes["reject"]}
        jobs.append((sh["file"], cand, grow, names, edge_ok, row_ok, rejected))
    with Pool() as pool:
        results = pool.map(sheet_links, jobs, chunksize=4)
    next_g = 1 + max((t.get("g") or 0) for sh in sheets for t in sh["tiles"])
    versions = collections.Counter()
    n_comp = n_tiles = 0
    for sh, comps in zip(sheets, results):
        tiles = sh["tiles"]
        comps = [c for c in comps if not ({f'{sh["name"]}_{tiles[p]["i"]}' for p in c} & fixes["reject"])]
        loose = []  # comps that aren't one existing group: a sign along an N wall and along a W wall, kept apart
        for comp in comps:
            gs = {tiles[p].get("g") for p in comp}
            if len(gs) == 1 and None not in gs:
                g = gs.pop()
            else:
                loose.append(comp)
                continue
            k = versions[g]; versions[g] += 1
            for p, (dx, dy, l) in comp.items():
                t = tiles[p]
                t["g"] = g; t["a"] = [dx, dy, l, k]; t.pop("v", None)
            n_comp += 1; n_tiles += len(comp)
        # ... pair them up like murals: the same number of pieces, one running along x and the other along y,
        # nearest in the sheet. They become two versions of one thing, so R turns it.
        axis = lambda c: "x" if len({v[1] for v in c.values()}) == 1 and len({v[0] for v in c.values()}) > 1 else \
            "y" if len({v[0] for v in c.values()}) == 1 and len({v[1] for v in c.values()}) > 1 else None
        cand = sorted((abs(min(a) - min(b)), i, j) for i, a in enumerate(loose) for j, b in enumerate(loose)
                      if axis(a) == "x" and axis(b) == "y" and len(a) == len(b) and abs(min(a) - min(b)) <= 4 * COLS)
        mate, used = {}, set()
        for _, i, j in cand:
            if i not in used and j not in used:
                used |= {i, j}; mate[i] = j
        partner = {**mate, **{j: i for i, j in mate.items()}}
        done = set()
        for i in range(len(loose)):
            if i in done:
                continue
            both = sorted({i, partner.get(i, i)}, key=lambda n: n not in mate)  # the x one first
            g = next_g; next_g += 1
            for k, n in enumerate(both):
                for p, (dx, dy, l) in loose[n].items():
                    t = tiles[p]
                    t["g"] = g; t["a"] = [dx, dy, l, k]; t.pop("v", None)
                n_comp += 1; n_tiles += len(loose[n])
                done.add(n)
    count_g = collections.Counter(t.get("g") for sh in sheets for t in sh["tiles"] if t.get("g"))
    for sh in sheets:
        for t in sh["tiles"]:
            if t.get("g") and count_g[t["g"]] < 2:
                t.pop("g"); t.pop("v", None); t.pop("a", None)
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print(f"PIECED {n_comp} objects and signs back together ({n_tiles} tiles), {n_doors} double doors")


if __name__ == "__main__":
    main()
