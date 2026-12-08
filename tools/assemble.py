"""Piece together tiles that are parts of one bigger picture: wall murals cut into wall-face strips (the Melos
Soviet mosaics: 8 segments wide, 4 storeys high) and floors whose tiles make a bigger pattern (a medallion from
four quarters, a rug, a logo).

For every sheet, the full wall faces (W and N) and full floor diamonds are taken, and a thin band of color is read
along each of their edges. Two tiles are neighbours when the edge of one runs on into the edge of the other:
  - their edges match (mean RGB distance along the seam, after a little smoothing, under ABS),
  - each is the other's best match in that direction, clearly ahead of the runner-up (RATIO),
  - and neither tile also matches itself across the same seam: a seamless texture (plain brick, wood, carpet) fits
    everything, including itself, so it says nothing about a bigger picture.
Tiles kept next to each other in the sheet the way they'd sit on the wall (mural sheets are laid out like the
picture: next column = next segment, next row = the storey below) only need to fit clearly better than usual
(LOOSE_*); floors next to each other in the sheet get a stricter version of that (FLOOR_*).
The neighbours are laid out on a grid (column, row for walls; dx, dy for floors) and every set of 2+ tiles becomes
one group, with each tile's place in it stored as t["a"] = [dx, dy, level], ready to draw (and paint) whole.
The W and N versions of a mural become one group. Run after group.py (extract.py does):
    .venv/bin/python -I tools/assemble.py
"""
import json, os, collections
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "data", "catalog.json")
ATLAS_DIR = os.path.join(ROOT, "data", "atlas")
CW, CH, COLS = 96, 192, 8

ABS = 22        # max mean RGB distance along a seam
RATIO = 0.62    # the match must beat the runner-up (and the tile's fit with itself) by this factor
BAND = 3        # pixels read inward from an edge
SMOOTH = 5      # moving average along the edge (mosaics are noisy)
MIN_LEN = 20    # shortest seam worth trusting (pixels)
LOOSE_ABS = 80  # sheet neighbours (murals): max seam distance (mosaics are rough)
LOOSE_RATIO = 0.6  # ... and at most this share of the tile's median fit
FLOOR_ABS = 30     # the same for floor neighbours in the sheet, stricter
FLOOR_RATIO = 0.4


def kind_of(t):
    """'W' / 'N' for a full-height wall face, 'F' for a full floor diamond, else None (from the tile's bounds)."""
    b = t.get("b")
    if not b:
        return None
    x, y, w, h = b
    if h >= 160 and y <= 4 and 44 <= w <= 51:
        if x <= 2:
            return "W"
        if 43 <= x <= 48 and x + w >= 92:
            return "N"
    if x <= 1 and w >= 94 and y >= 142 and y <= 146 and h >= 46:
        return "F"
    return None


def floorish(t):
    """A floor overlay that covers part of a square: a rug piece, a hole in the floor, floor art. Pieced together like
    floors (the rug's inner seams run to the diamond's edges; its outer border stays inside the square)."""
    b = t.get("b")
    if not b:
        return False
    x, y, w, h = b
    return y >= 120 and y + h >= 170 and h <= 60 and w >= 40


def smooth(p):
    if len(p) < SMOOTH:
        return p
    h = SMOOTH // 2
    out = []
    for i in range(len(p)):
        a, b = max(0, i - h), min(len(p), i + h + 1)
        n = b - a
        out.append(tuple(sum(c[k] for c in p[a:b]) / n for k in range(3)))
    return out


def profiles(cell, kind):
    """Edge color profiles of one cell (RGBA, 96x192): dict side -> list of colors along the edge."""
    px = cell.load()
    op = lambda x, y: px[x, y][3] >= 128

    def band(x, y, dx, dy):
        cs = []
        for k in range(BAND):
            xx, yy = x + dx * k, y + dy * k
            if 0 <= xx < CW and 0 <= yy < CH and op(xx, yy):
                cs.append(px[xx, yy])
        if not cs:
            cs = [px[x, y]]
        return tuple(sum(c[i] for c in cs) / len(cs) for i in range(3))

    if kind in ("W", "N"):
        rows = {}
        for y in range(CH):
            xs = [x for x in range(CW) if op(x, y)]
            if xs:
                rows[y] = (xs[0], xs[-1])
        if not rows:
            return None
        lo = min(a for a, _ in rows.values()); hi = max(b for _, b in rows.values())
        left = [band(a, y, 1, 0) for y, (a, b) in sorted(rows.items()) if a <= lo + 1]
        right = [band(b, y, -1, 0) for y, (a, b) in sorted(rows.items()) if b >= hi - 1]
        top, bottom = [], []
        for x in range(lo, hi + 1):
            ys = [y for y in range(CH) if op(x, y)]
            if ys:
                top.append(band(x, ys[0], 0, 1)); bottom.append(band(x, ys[-1], 0, -1))
        return {"L": smooth(left), "R": smooth(right), "T": smooth(top), "B": smooth(bottom)}
    # floor diamond: the four edges, each indexed by column within its half
    out = {}
    # Only an edge that runs along the square's own edge can be a seam: a rug's outer border sits inside the square,
    # and two rugs' borders would otherwise "match" end to end.
    for side, xs, top in (("UL", range(0, 48), True), ("UR", range(48, 96), True), ("LL", range(0, 48), False), ("LR", range(48, 96), False)):
        p, on = [], 0
        for x in xs:
            ys = [y for y in range(140, CH) if op(x, y)]
            if not ys:
                continue
            y = ys[0] if top else ys[-1]
            want = 144 + abs(x - 47.5) / 2 if top else 191 - abs(x - 47.5) / 2
            on += abs(y - want) <= 2.5
            p.append(band(x, y, 0, 1) if top else band(x, y, 0, -1))
        out[side] = smooth(p) if on >= 0.8 * len(xs) else []
    return out


def dist(a, b):
    n = min(len(a), len(b))
    if n < MIN_LEN or abs(len(a) - len(b)) > 4:
        return 1e9
    return sum(((a[i][0] - b[i][0]) ** 2 + (a[i][1] - b[i][1]) ** 2 + (a[i][2] - b[i][2]) ** 2) ** .5 for i in range(n)) / n


def mean_rgb(p):
    return tuple(sum(c[k] for c in p) / len(p) for k in range(3)) if p else (-999, -999, -999)


# seams: (from side of A, to side of B, grid step from A to B)
SEAMS = {
    "W": [("R", "L", (1, 0)), ("B", "T", (0, 1))],
    "N": [("R", "L", (1, 0)), ("B", "T", (0, 1))],
    "F": [("LR", "UL", (1, 0)), ("LL", "UR", (0, 1))],
}


def links(items, prof, kind, idx):
    """Neighbour links [(a, b, step)] among the tiles of one kind in one sheet. idx: position -> sheet index."""
    out = []
    at = {idx[p]: p for p in items}
    for sa, sb, step in SEAMS[kind]:
        # quick filter on the edges' mean colors, then the full comparison
        ma = {i: mean_rgb(prof[i][sa]) for i in items}
        mb = {i: mean_rgb(prof[i][sb]) for i in items}
        score = {}
        for a in items:
            for b in items:
                if a == b:
                    continue
                if sum((ma[a][k] - mb[b][k]) ** 2 for k in range(3)) ** .5 > ABS * 1.6:
                    continue
                score[a, b] = dist(prof[a][sa], prof[b][sb])
        best_from = collections.defaultdict(list)
        best_to = collections.defaultdict(list)
        for (a, b), s in score.items():
            best_from[a].append((s, b)); best_to[b].append((s, a))
        for a in best_from:
            cand = sorted(best_from[a])
            s, b = cand[0]
            if s > ABS:
                continue
            if len(cand) > 1 and s > RATIO * cand[1][0]:
                continue
            back = sorted(best_to[b])
            if back[0][1] != a or (len(back) > 1 and s > RATIO * back[1][0]):
                continue
            # a seamless texture fits itself as well as it fits its neighbour
            if s > RATIO * dist(prof[a][sa], prof[a][sb]) or s > RATIO * dist(prof[b][sa], prof[b][sb]):
                continue
            out.append((a, b, step))
        # Looser, for murals and billboards: the sheet is laid out like the picture (next column = next segment,
        # next row = the storey below). Such a pair only has to fit clearly better than the tile's usual fit.
        # Floors (rugs, floor art) are kept next to each other in the sheet too, but in no fixed direction: they get a
        # stricter version of the same test.
        floor = kind == "F"
        if True:
            have = {(a, b) for a, b, _ in out}
            for a in items:
                if floor:
                    near_b = [at.get(idx[a] + d) for d in (1, -1, COLS, -COLS)]
                else:
                    near_b = [at.get(idx[a] + 1), at.get(idx[a] - 1)] if step == (1, 0) else [at.get(idx[a] + COLS)]
                for b in near_b:
                    if b is None or (a, b) in have or (b, a) in have:
                        continue
                    if not floor and step == (1, 0) and idx[a] // COLS != idx[b] // COLS:
                        continue
                    s = dist(prof[a][sa], prof[b][sb])
                    if s > (FLOOR_ABS if floor else LOOSE_ABS):
                        continue
                    typical = sorted(dist(prof[a][sa], prof[c][sb]) for c in items if c != a)
                    typical = typical[len(typical) // 2]
                    if s > (FLOOR_RATIO if floor else LOOSE_RATIO) * typical:
                        continue
                    if s > RATIO * dist(prof[a][sa], prof[a][sb]) or s > RATIO * dist(prof[b][sa], prof[b][sb]):
                        continue
                    out.append((a, b, step)); have.add((a, b))
            # where the sheet layout gave a seam, a best-match link to a tile elsewhere in the sheet loses
            near = lambda a, b: abs(idx[a] - idx[b]) in ((1, COLS) if floor else (1,) if step == (1, 0) else (COLS,))
            sheet_from = {a for a, b, st in out if st == step and near(a, b)}
            sheet_to = {b for a, b, st in out if st == step and near(a, b)}
            out = [(a, b, st) for a, b, st in out if st != step or near(a, b) or (a not in sheet_from and b not in sheet_to)]
    return out


def layout(items, lk, idx):
    """Grid places for connected tiles: list of {tile: (col, row)} with 2+ tiles. Links between tiles that are next
    to each other in the sheet are followed first, so a best-match link elsewhere (a mural's edges can wrap around)
    can't pull a piece out of the place its sheet neighbours give it."""
    import heapq
    adj = collections.defaultdict(list)
    for a, b, (dc, dr) in lk:
        near = abs(idx[a] - idx[b]) in (1, COLS)
        adj[a].append((0 if near else 1, b, dc, dr)); adj[b].append((0 if near else 1, a, -dc, -dr))
    seen, comps = set(), []
    for s in items:
        if s in seen or s not in adj:
            continue
        place, taken = {s: (0, 0)}, {(0, 0)}
        seen.add(s)
        heap, n = [], 0
        def push(a):
            nonlocal n
            for pr, b, dc, dr in adj[a]:
                n += 1
                heapq.heappush(heap, (pr, n, a, b, dc, dr))
        push(s)
        while heap:
            _, _, a, b, dc, dr = heapq.heappop(heap)
            if b in place or b in seen:  # placed here, or already part of another picture
                continue
            ca, ra = place[a]
            p = (ca + dc, ra + dr)
            if p in taken:  # two tiles want one square: leave it to the first
                continue
            place[b] = p; taken.add(p); seen.add(b); push(b)
        if len(place) >= 2:
            c0 = min(c for c, _ in place.values()); r0 = min(r for _, r in place.values())
            comps.append({t: (c - c0, r - r0) for t, (c, r) in place.items()})
    return comps


def load_fixes():
    """tools/assembly_fixes.txt: what looking at the results said. "reject <sprite>": whatever got pieced together with
    that tile is wrong, leave it in pieces. "grow <sprite>": that rug or sign is missing pieces, look further."""
    out = {"reject": set(), "grow": set()}
    path = os.path.join(ROOT, "tools", "assembly_fixes.txt")
    if os.path.exists(path):
        for line in open(path):
            w = line.split("#")[0].split()
            if len(w) >= 2 and w[0] in out:
                out[w[0]].update(w[1:])
    return out


FIXES = load_fixes()


# a floor piece's neighbour in each direction: (this piece's side, the neighbour's side)
FLOOR_SIDES = {(1, 0): ("LR", "UL"), (-1, 0): ("UL", "LR"), (0, 1): ("LL", "UR"), (0, -1): ("UR", "LL")}


def complete_floor(comps, ps, prof, group, grow=frozenset()):
    """Fill in what's missing: every pattern is whole, so its other pieces are somewhere in the sheet, among the tiles
    group.py put with it (same name). Over and over, the best-fitting move is made: a loose piece (or a smaller
    patch of the same thing) goes into a free square next to a pattern when it fits every neighbour it touches there.
    A rug's border (an edge inside the square) can only sit at the outside, never against an inner seam."""
    comps = [dict(c) for c in comps]
    placed = {p for c in comps for p in c}
    # how big this thing gets: the biggest one the strict matching found whole. A sheet often has the same rug
    # several times (one group, one name), so its loose pieces make more of that size, not one long chain.
    target = collections.Counter()
    for c in comps:
        for g in {group.get(p) for p in c} - {None}:
            target[g] = max(target[g], len(c))
    members = collections.defaultdict(list)
    for p in ps:
        if group.get(p):
            members[group[p]].append(p)
    comps += [{p: (0, 0)} for p in ps if p not in placed and len(members.get(group.get(p), ())) >= 2]

    def seam(x, n, d):
        sx, sn = FLOOR_SIDES[d]
        a, b = prof[x][sx], prof[n][sn]
        if not a and not b:
            return None  # two outer borders side by side: says nothing
        return dist(a, b) if a and b else 1e9  # a border against a seam: these don't go together

    while True:
        where = {p: ci for ci, c in enumerate(comps) for p in c}
        best = None
        for ci, C in enumerate(comps):
            gs = {group.get(p) for p in C} - {None}
            if not gs:
                continue
            occ = {v: p for p, v in C.items()}
            slots = {(c + dc, r + dr) for c, r in occ for dc, dr in FLOOR_SIDES} - occ.keys()
            cap = max(target[g] for g in gs)
            # a rug looked at and found to be missing pieces (tools/assembly_fixes.txt, "grow"): a cut edge that
            # nothing sits against yet means a piece is missing there, however big the rug already is. (Not for
            # every rug: a rug's border can run right to the square's edge too, and then rugs chain end to end.)
            inset = any(not prof[p][side] for p in C for side in ("UL", "UR", "LL", "LR"))
            open_slots = {(c + d[0], r + d[1]) for (c, r), p in occ.items() for d in FLOOR_SIDES
                          if prof[p][FLOOR_SIDES[d][0]]} - occ.keys() if inset and grow & set(C) else set()
            box = (min(c for c, _ in occ), min(r for _, r in occ), max(c for c, _ in occ), max(r for _, r in occ))
            inside = lambda v: box[0] <= v[0] <= box[2] and box[1] <= v[1] <= box[3]
            cands = {q for g in gs for q in members[g]}
            if grow & set(C):  # its missing piece may have been given another name: look all round it in the sheet
                cands |= {q for q in ps if any(abs(q - p) <= 16 for p in C)}
            for q in cands:
                di = where.get(q)
                if di == ci:
                    continue
                D = comps[di] if di is not None else {q: (0, 0)}
                if len(D) > len(C) or (len(D) == len(C) and di is not None and di < ci):
                    continue  # the bigger one takes the smaller
                for sc, sr in slots:
                    oc, orr = sc - D[q][0], sr - D[q][1]
                    new = {p: (c + oc, r + orr) for p, (c, r) in D.items()}
                    if any(v in occ for v in new.values()):
                        continue
                    hole = len(D) == 1 and inside((sc, sr))
                    if not hole and (sc, sr) not in open_slots and len(C) + len(D) > cap:
                        continue  # a hole always gets filled; growing stops at the size of a whole one
                    ds, bad = [], False
                    for p, (c, r) in new.items():
                        for d in FLOOR_SIDES:
                            n = occ.get((c + d[0], r + d[1]))
                            if n is None:
                                continue
                            sd = seam(p, n, d)
                            if sd is None:
                                continue
                            if sd > LOOSE_ABS:
                                bad = True
                                break
                            ds.append(sd)
                        if bad:
                            break
                    if bad or not ds:
                        continue
                    score = sum(ds) / len(ds) - 3 * len(ds)
                    if best is None or score < best[0]:
                        best = (score, ci, di, new)
        if best is None:
            break
        _, ci, di, new = best
        comps[ci].update(new)
        if di is not None:
            comps[di] = {}
        comps = [c for c in comps if c]
    out = []
    for c in comps:
        if len(c) >= 2:
            c0 = min(v[0] for v in c.values()); r0 = min(v[1] for v in c.values())
            out.append({p: (x - c0, y - r0) for p, (x, y) in c.items()})
    return out


def rectangle(comp):
    """The biggest filled rectangle of a laid-out piece (tile -> (col, row)), moved to 0, 0."""
    at = {v: k for k, v in comp.items()}
    cs = sorted({c for c, _ in at}); rs = sorted({r for _, r in at})
    best = {}
    for c0 in cs:
        for c1 in cs:
            for r0 in rs:
                for r1 in rs:
                    if c1 < c0 or r1 < r0 or (c1 - c0 + 1) * (r1 - r0 + 1) <= len(best):
                        continue
                    cells = [(c, r) for c in range(c0, c1 + 1) for r in range(r0, r1 + 1)]
                    if all(x in at for x in cells):
                        best = {at[x]: (x[0] - c0, x[1] - r0) for x in cells}
    return best


def main():
    cat = json.load(open(CATALOG))
    cats = [c["id"] for c in cat["categories"]]
    for m in cat["mods"]:  # forget an earlier run's placements
        for sh in m["sheets"]:
            for t in sh["tiles"]:
                t.pop("a", None)
    next_g = 1 + max((t.get("g") or 0) for m in cat["mods"] for sh in m["sheets"] for t in sh["tiles"])
    n_walls = n_floors = n_tiles = 0
    for m in cat["mods"]:
        for sh in m["sheets"]:
            tiles = sh["tiles"]
            by_kind = collections.defaultdict(list)
            for pos, t in enumerate(tiles):
                k = kind_of(t) or ("F" if cats[t["c"]] in ("rugs", "floors") and floorish(t) else None)
                if k:
                    by_kind[k].append(pos)
            if not any(len(v) >= 2 for v in by_kind.values()):
                continue
            prof = {}
            with Image.open(os.path.join(ATLAS_DIR, sh["file"])) as im:
                im = im.convert("RGBA")
                for k, ps in by_kind.items():
                    if len(ps) < 2:
                        continue
                    for pos in ps:
                        cell = im.crop(((pos % COLS) * CW, (pos // COLS) * CH, (pos % COLS) * CW + CW, (pos // COLS) * CH + CH))
                        prof[pos] = profiles(cell, k)
            found, grow = {}, set()
            for k, ps in by_kind.items():
                ps = [p for p in ps if prof.get(p)]
                if len(ps) >= 2:
                    idx = {p: tiles[p]["i"] for p in ps}
                    found[k] = layout(ps, links(ps, prof, k, idx), idx)
                    if k == "F":
                        grow = {p for p in ps if f'{sh["name"]}_{tiles[p]["i"]}' in FIXES["grow"]}
                        found[k] = complete_floor(found[k], ps, prof, {p: tiles[p].get("g") for p in ps}, grow)
            # a mural's W and N versions: about the same size, nearest in color
            def look(comp):
                cs = [c for p in comp for side in ("L", "R", "T", "B") for c in prof[p][side]]
                return mean_rgb(cs)
            ws, ns = found.get("W", []), found.get("N", [])
            cand = []
            for i, w in enumerate(ws):
                for j, n in enumerate(ns):
                    if min(len(w), len(n)) < 0.75 * max(len(w), len(n)):
                        continue
                    lw, ln = look(w), look(n)
                    d = sum((lw[k] - ln[k]) ** 2 for k in range(3)) ** .5
                    if d < 40:  # the game shades W and N faces differently
                        cand.append((d, i, j))
            pairs, uw, un = [], set(), set()
            for d, i, j in sorted(cand):
                if i not in uw and j not in un:
                    uw.add(i); un.add(j); pairs.append((ws[i], ns[j]))
            pairs += [(w, None) for i, w in enumerate(ws) if i not in uw]
            pairs += [(None, n) for j, n in enumerate(ns) if j not in un]
            groups = []
            for w, n in pairs:
                g = []
                if w:
                    cmax = max(c for c, _ in w.values()); rmax = max(r for _, r in w.values())
                    g += [(p, [0, cmax - c, rmax - r]) for p, (c, r) in w.items()]  # W wall: screen-right is dy - 1
                if n:
                    rmax = max(r for _, r in n.values())
                    g += [(p, [c, 0, rmax - r]) for p, (c, r) in n.items()]     # N wall: screen-right is dx + 1
                groups.append((g, "wall"))
            for f in found.get("F", []):
                if all(cats[tiles[p]["c"]] == "rugs" for p in f) and not grow & set(f):
                    f = rectangle(f)  # a rug is a rectangle; border pieces can also fit together in L and Z shapes
                    if len(f) < 2:
                        continue
                groups.append(([(p, [c, r, 0]) for p, (c, r) in f.items()], "floor"))
            groups = [(g, what) for g, what in groups
                      if not any(f'{sh["name"]}_{tiles[p]["i"]}' in FIXES["reject"] for p, _ in g)]
            for g, what in groups:
                for p, a in g:
                    t = tiles[p]
                    t["g"] = next_g; t["a"] = a; t.pop("v", None)
                next_g += 1
                n_tiles += len(g)
                if what == "wall":
                    n_walls += 1
                else:
                    n_floors += 1
    # groups that lost pieces to an assembly and are down to one tile are no longer groups
    count = collections.Counter(t.get("g") for m in cat["mods"] for sh in m["sheets"] for t in sh["tiles"] if t.get("g"))
    for m in cat["mods"]:
        for sh in m["sheets"]:
            for t in sh["tiles"]:
                if t.get("g") and count[t["g"]] < 2:
                    t.pop("g"); t.pop("v", None); t.pop("a", None)
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print(f"ASSEMBLED {n_walls} murals, {n_floors} floor patterns ({n_tiles} tiles)")


if __name__ == "__main__":
    main()
