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
import json, os, re, collections
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.environ.get("BT_CATALOG") or os.path.join(ROOT, "data", "catalog.json")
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
    that tile is wrong, leave it in pieces. "grow <sprite>": that rug or sign is missing pieces, look further.
    "noedge <sprite>": that tile got joined wrongly across its cell's edge (pieces.py, edge_fit()); keep the rest.
    "norow <sprite>": that tile got joined wrongly to its sheet neighbour as the next letters (pieces.py, row_next()).
    "puzzle <sheet>": that sheet is one big structure (or a few) to put together whole (puzzle.py); "nopuz <sprite>":
    leave that tile out of it. "ddoor <sprite>": the 8 tiles from that one are a double door (pieces.py, double_doors()),
    on a sheet whose name doesn't say so."""
    out = {"reject": set(), "grow": set(), "noedge": set(), "norow": set(), "puzzle": set(), "nopuz": set(),
           "ddoor": set()}
    path = os.path.join(ROOT, "tools", "assembly_fixes.txt")
    if os.path.exists(path):
        for line in open(path):
            w = line.split("#")[0].split()
            if len(w) >= 2 and w[0] == "puzzle":
                out["puzzle"].add(" ".join(w[1:]))  # a sheet name may hold a space
            elif len(w) >= 2 and w[0] in out:
                # a sprite is <sheet>_<n>; a word that doesn't end in a number is the first half of a sheet name with
                # a space in it ("edit_ddd_RUS_Forest Survival_01_16")
                names, part = [], ""
                for x in w[1:]:
                    part = f"{part} {x}" if part else x
                    if x.rsplit("_", 1)[-1].isdigit():
                        names.append(part); part = ""
                out[w[0]].update(names)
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


def name_of(t):
    p = t.get("p") or {}
    return f'{p.get("GroupName", "")} {p.get("CustomName", "")}'.strip()


def name_runs(ps, tiles):
    """Runs of tiles in a row of the sheet (sprite numbers one after another) with the same name: a rug's parts."""
    runs, cur = [], []
    for p in sorted(ps, key=lambda p: tiles[p]["i"]):
        nm = name_of(tiles[p])
        if cur and nm and nm == name_of(tiles[cur[-1]]) and tiles[p]["i"] == tiles[cur[-1]]["i"] + 1:
            cur.append(p)
        else:
            if len(cur) >= 2:
                runs.append(cur)
            cur = [p] if nm else []
    if len(cur) >= 2:
        runs.append(cur)
    return runs


HIDE = re.compile(r"\b(hide|pelt|skin|fur)\b", re.I)
HIDE_DIRS = {(1, 0): ("LR", "UL"), (0, 1): ("LL", "UR")}  # neighbour one square on: my side, its side


def hide_edges(cell):
    """What lies along each edge of a floor square, just inside it: a color, or None where it's see-through. Index i
    is the same spot on the line for the two squares that share it (LR with UL, LL with UR)."""
    px = cell.load()
    out = {}
    for side in ("UL", "UR", "LL", "LR"):
        top = side in ("UL", "UR")
        vals = []
        for x in (range(0, 48) if side in ("UL", "LL") else range(48, 96)):
            e = 144 + abs(x - 47.5) / 2 if top else 191 - abs(x - 47.5) / 2
            v = None
            for k in (1, 2, 3):  # the art can stop a pixel or two short of the line
                r, g, b, a = px[x, int(round(e + (k if top else -k)))]
                if a >= 128:
                    v = (r, g, b)
                    break
            vals.append(v)
        out[side] = vals
    return out


def hide_cut(vals):
    """A cut runs along the square's edge for a good stretch; a ragged outline only brushes it here and there."""
    run = top = 0
    for v in vals:
        run = run + 1 if v else 0
        top = max(top, run)
    return top >= 10


def hide_seam(a, b):
    both = [i for i in range(48) if a[i] and b[i]]
    odd = sum(1 for i in range(48) if bool(a[i]) != bool(b[i]))
    if len(both) < 5:
        return None
    # patchy coats: a pixel or two along the line lands on another patch, so each spot takes its nearest match
    near = lambda i: min(sum((a[i][k] - b[j][k]) ** 2 for k in range(3)) ** .5
                         for j in range(max(0, i - 2), min(48, i + 3)) if b[j])
    color = sum(near(i) for i in both) / len(both)
    miss = odd / (len(both) + odd)
    # a leg or tail crossing the cut is only a few pixels wide: its outline can be a few pixels off and still meet
    limit = 0.45 if len(both) >= 24 else 0.55 if len(both) >= 12 else 0.65
    return color + 80 * miss if color <= 60 and miss <= limit else None


def solve_hides(unit, edges, num=None):
    """Piece hides back together: every cut edge of a hide square meets the cut edge of another square of the same
    hide (same name), where the fur and its outline carry straight on. Best matches first; a match is kept only when
    everything it brings side by side fits too. [{pos: (col, row)}]"""
    cut = {p: {s: hide_cut(edges[p][s]) for s in edges[p]} for p in unit}
    cand = []
    for p in unit:
        for q in unit:
            if p == q:
                continue
            for d, (sp, sq) in HIDE_DIRS.items():
                if cut[p][sp] or cut[q][sq]:
                    gap = abs(num[p] - num[q]) if num else 0
                    if gap > 12:  # a sheet often has the same hide several times: its own pieces are numbered together
                        continue
                    c = hide_seam(edges[p][sp], edges[q][sq])
                    if c is not None:
                        cand.append((c + 3 * gap, p, q, d))
    comp = {p: {p: (0, 0)} for p in unit}  # pos -> its piece (shared dict)

    def fits(a, va, b, vb):
        """Two squares side by side in a layout: their shared edges must both be cuts that match, or both not cuts."""
        dc, dr = vb[0] - va[0], vb[1] - va[1]
        if (dc, dr) in HIDE_DIRS:
            x, y, d = a, b, (dc, dr)
        elif (-dc, -dr) in HIDE_DIRS:
            x, y, d = b, a, (-dc, -dr)
        else:
            return True
        sx, sy = HIDE_DIRS[d]
        if not cut[x][sx] and not cut[y][sy]:
            return True
        return hide_seam(edges[x][sx], edges[y][sy]) is not None  # one side's cut can fall just short of the test

    for c, p, q, d in sorted(cand):
        A, B = comp[p], comp[q]
        want = (A[p][0] + d[0], A[p][1] + d[1])
        if A is B:
            continue
        sh = (want[0] - B[q][0], want[1] - B[q][1])
        moved = {x: (v[0] + sh[0], v[1] + sh[1]) for x, v in B.items()}
        at = {v: x for x, v in A.items()}
        if any(v in at for v in moved.values()):
            continue
        ok = True
        for x, v in moved.items():
            for dd in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                y = at.get((v[0] + dd[0], v[1] + dd[1]))
                if y is not None and not fits(x, v, y, A[y]):
                    ok = False
                    break
            if not ok:
                break
        if not ok:
            continue
        A.update(moved)
        for x in moved:
            comp[x] = A
    out, seen = [], set()
    for d in comp.values():
        if id(d) in seen or len(d) < 2:
            continue
        seen.add(id(d))
        c0 = min(v[0] for v in d.values()); r0 = min(v[1] for v in d.values())
        out.append({x: (v[0] - c0, v[1] - r0) for x, v in d.items()})
    return out


def whole_hide(seg, edges, budget=30000):
    """The squares of one hide, laid out like a jigsaw: start from the square with the most cut edges, then over and
    over fill the open cut with the fewest pieces that fit there, backing up when one has none. A layout using every
    square with every cut met, or None."""
    cut = {p: {s: hide_cut(edges[p][s]) for s in edges[p]} for p in seg}
    sides = [((1, 0), "LR", "UL"), ((-1, 0), "UL", "LR"), ((0, 1), "LL", "UR"), ((0, -1), "UR", "LL")]
    cache = {}

    def seam(a, sa, b, sb):
        if (a, sa, b) not in cache:
            cache[a, sa, b] = (hide_seam(edges[a][sa], edges[b][sb])
                               if cut[a][sa] or cut[b][sb] else 0)
        return cache[a, sa, b]

    def fits_at(q, v, at):
        for d, sq, sn in sides:
            n = at.get((v[0] + d[0], v[1] + d[1]))
            if n is not None and seam(q, sq, n, sn) is None:
                return False
        return True

    nodes = [0]

    def grow(at, left):
        nodes[0] += 1
        if nodes[0] > budget:
            return None
        opens = [(v, d, sp) for v, p in at.items() for d, sp, _ in sides
                 if cut[p][sp] and (v[0] + d[0], v[1] + d[1]) not in at]
        if not opens:
            return dict(at) if not left else None
        best = None
        for v, d, sp in opens:
            w = (v[0] + d[0], v[1] + d[1])
            opts = [q for q in left if fits_at(q, w, at)]
            if best is None or len(opts) < len(best[1]):
                best = (w, opts)
            if not opts:
                return None
        w, opts = best
        for q in opts:
            at[w] = q
            r = grow(at, left - {q})
            del at[w]
            if r:
                return r
        return None

    seed = max(seg, key=lambda p: sum(cut[p].values()))
    r = grow({(0, 0): seed}, frozenset(seg) - {seed})
    if not r:
        return None
    c0 = min(v[0] for v in r); r0 = min(v[1] for v in r)
    return {p: (v[0] - c0, v[1] - r0) for v, p in r.items()}


def hide_runs(unit, edges, num):
    """Hides by their numbers: one hide is a run of sprites numbered one after another that pieces together into a
    single whole hide with every cut edge met. The sheet is cut into such runs, covering as many squares as it can;
    what's left over is pieced together as well as it goes."""
    order = sorted(unit, key=lambda p: num[p])
    n = len(order)
    whole = {}

    def ok(i, j):
        if (i, j) not in whole:
            whole[i, j] = whole_hide(order[i:j], edges)
        return whole[i, j]

    best = [(0, [])] * (n + 1)  # from square i on: (squares covered, [(i, j)])
    for i in range(n - 1, -1, -1):
        best[i] = best[i + 1]
        for j in range(i + 2, min(n, i + 16) + 1):
            if ok(i, j) and (j - i) + best[j][0] > best[i][0]:
                best[i] = ((j - i) + best[j][0], [(i, j)] + best[j][1])
    out = [whole[seg] for seg in best[0][1]]
    used = {p for c in out for p in c}
    rest = [p for p in unit if p not in used]
    return out + (solve_hides(rest, edges, num) if len(rest) >= 2 else [])


def open_cuts(comp, edges):
    """Cut edges of a pieced hide with nothing against them: pieces still missing."""
    cut = lambda p, s: hide_cut(edges[p][s])
    n = 0
    for p, (c, r) in comp.items():
        for (dc, dr), (sp, sq) in HIDE_DIRS.items():
            fwd = {v: x for x, v in comp.items()}
            if cut(p, sp) and (c + dc, r + dr) not in fwd:
                n += 1
            if cut(p, sq) and (c - dc, r - dr) not in fwd:
                n += 1
    return n


def rug_units(ps, tiles, prof):
    """Sets of rug squares to lay out together: every square of the sheet with the same name, or when those don't
    make whole rugs, each run of them one after another in the sheet."""
    by = collections.defaultdict(list)
    for p in ps:
        nm = name_of(tiles[p])
        # an animal hide has a ragged outline, not a border: its cut edges can't be told from its edge that way
        if nm and not re.search(r"\b(hide|pelt|skin|fur)\b", nm, re.I):
            by[nm].append(p)
    for nm, members in by.items():
        if 2 <= len(members) <= 48 and solve_rug(members, prof, budget=20000):
            yield members
        else:
            yield from (r for r in name_runs(members, tiles) if len(r) <= 48)


def solve_rug(run, prof, extra=(), budget=60000):
    """Lay a run of rug squares out as whole rectangles, like a jigsaw: a side that runs on the square's edge is a cut
    and must meet another piece's cut along a matching seam, a side inside the square is the rug's border and must
    face out. Every piece gets used and nothing is left with a hole. [{pos: (col, row)}] or None."""
    cut = {p: {s: bool(prof[p][s]) for s in ("UL", "UR", "LL", "LR")} for p in list(run) + list(extra)}
    extra = [p for p in extra if p not in run]
    if not any(not cut[p]["UL"] and not cut[p]["UR"] for p in run):
        return None  # no corner piece: not a rug with a border all round
    best = [None, 1e18]
    nodes = [0]

    def seam(a, sa, b, sb):  # the two edges can cover a little more or less of the line: slide to the best overlap
        x, y = prof[a][sa], prof[b][sb]
        best_d = 1e9
        for sh in range(-8, 9):
            pairs = [(x[i], y[i + sh]) for i in range(len(x)) if 0 <= i + sh < len(y)]
            if len(pairs) >= min(len(x), len(y)) - 8 and len(pairs) >= MIN_LEN:
                d = sum(sum((u[k] - v[k]) ** 2 for k in range(3)) ** .5 for u, v in pairs) / len(pairs)
                best_d = min(best_d, d)
        return best_d

    def place(left, rects, cur, c, r, width, last, cost, borrowed=frozenset()):
        nodes[0] += 1
        if nodes[0] > budget or cost >= best[1]:
            return
        if not cur and not left:
            best[0], best[1] = [dict(x) for x in rects], cost
            return
        if not cur and not any(not cut[p]["UL"] and not cut[p]["UR"] for p in left):
            return
        if not cur:  # a new rug starts at its top corner
            for p in sorted(left):
                if not cut[p]["UL"] and not cut[p]["UR"]:
                    place(left - {p}, rects + [{p: (0, 0)}], {(0, 0): p}, 1, 0,
                          None if cut[p]["LR"] else 1, not cut[p]["LL"], cost, borrowed)
                    if best[0] and nodes[0] > budget:
                        return
            return
        if width is not None and c == width:  # row done
            if last:
                place(left, rects, {}, 0, 0, None, None, cost, borrowed)
                return
            c, r, last = 0, r + 1, None
        opts = []
        # a square none of its own pieces fits: another rug piece of the sheet that fits every neighbour there
        spare = [q for q in extra if q not in borrowed] if len(borrowed) < 2 and (c > 0 and r > 0) else []
        for p in list(left) + spare:
            k = cut[p]
            if (c > 0) != k["UL"] or (r > 0) != k["UR"]:
                continue
            if width is not None and (c < width - 1) != k["LR"]:
                continue
            if last is not None and k["LL"] == last:  # every piece of the last row has its border below
                continue
            d = 0
            if c > 0:
                x = seam(cur[(c - 1, r)], "LR", p, "UL")
                if x > LOOSE_ABS:
                    continue
                d += x
            if r > 0:
                x = seam(cur[(c, r - 1)], "LL", p, "UR")
                if x > LOOSE_ABS:
                    continue
                d += x
            opts.append((d + (40 if p not in left else 0), p))
        for d, p in sorted(opts):
            w = width if width is not None else (c + 1 if not cut[p]["LR"] else None)
            ls = last if last is not None else (not cut[p]["LL"])
            cur2 = dict(cur); cur2[(c, r)] = p
            rects2 = rects[:-1] + [{**rects[-1], p: (c, r)}]
            place(left - {p}, rects2, cur2, c + 1, r, w, ls, cost + d, borrowed | ({p} - left))

    place(frozenset(run), [], {}, 0, 0, None, None, 0)
    if best[0] is None:
        return None
    return [x for x in best[0] if len(x) >= 2]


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
            hides = collections.defaultdict(list)  # animal hides, by name
            for pos, t in enumerate(tiles):
                if cats[t["c"]] == "rugs" and t.get("b") and HIDE.search(name_of(t) or ""):
                    hides[name_of(t)].append(pos)
            if not any(len(v) >= 2 for v in by_kind.values()) and not hides:
                continue
            prof, hedges = {}, {}
            with Image.open(os.path.join(ATLAS_DIR, sh["file"])) as im:
                im = im.convert("RGBA")
                for k, ps in by_kind.items():
                    if len(ps) < 2:
                        continue
                    for pos in ps:
                        cell = im.crop(((pos % COLS) * CW, (pos // COLS) * CH, (pos % COLS) * CW + CW, (pos // COLS) * CH + CH))
                        prof[pos] = profiles(cell, k)
                for pos in (p for u in hides.values() for p in u):
                    hedges[pos] = hide_edges(im.crop(((pos % COLS) * CW, (pos // COLS) * CH,
                                                      (pos % COLS) * CW + CW, (pos // COLS) * CH + CH)))
            found, grow, named, done = {}, set(), set(), set()
            # a hide's squares are numbered one after another and piece together with every cut edge met; only a
            # whole hide is taken, anything less keeps what the edge matching below makes of it
            whole_hides = []
            for unit in hides.values():
                E = {p: hedges[p] for p in unit}
                whole_hides += [c for c in hide_runs(unit, E, {p: tiles[p]["i"] for p in unit})
                                if len(c) >= 2 and not open_cuts(c, E)]
            hide_taken = {p for c in whole_hides for p in c}
            done.update(hide_taken)
            for k, ps in by_kind.items():
                ps = [p for p in ps if prof.get(p)]
                if len(ps) >= 2:
                    idx = {p: tiles[p]["i"] for p in ps}
                    found[k] = layout(ps, links(ps, prof, k, idx), idx)
                    if k == "F":
                        grow = {p for p in ps if f'{sh["name"]}_{tiles[p]["i"]}' in FIXES["grow"]}
                        found[k] = complete_floor(found[k], ps, prof, {p: tiles[p].get("g") for p in ps}, grow)
                        # a rug's parts share a name and come one after another in the sheet: those fit together
                        rps = [p for p in ps if cats[tiles[p]["c"]] == "rugs"]
                        for run in rug_units(rps, tiles, prof):
                            rugs = solve_rug(run, prof, [q for q in rps if q not in run and q not in done])
                            taken = {p for r in rugs for p in r} if rugs else set()
                            before = max((len(f) for f in found[k] if taken & set(f)), default=0)
                            if rugs and max(map(len, rugs)) >= before:  # never breaks a bigger piecing up
                                done.update(taken)
                                found[k] = [f for f in found[k] if not taken & set(f)] + rugs
                                named.update(id(r) for r in rugs)
            if whole_hides:
                for k in found:
                    found[k] = [f for f in found[k] if not hide_taken & set(f)]
                found.setdefault("F", []).extend(whole_hides)
                named.update(id(c) for c in whole_hides)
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
                if id(f) in named:
                    groups.append(([(p, [c, r, 0]) for p, (c, r) in f.items()], "named"))
                    continue
                if all(cats[tiles[p]["c"]] == "rugs" for p in f) and not grow & set(f):
                    f = rectangle(f)  # a rug is a rectangle; border pieces can also fit together in L and Z shapes
                    if len(f) < 2:
                        continue
                groups.append(([(p, [c, r, 0]) for p, (c, r) in f.items()], "floor"))
            groups = [(g, what) for g, what in groups if what == "named"
                      or not any(f'{sh["name"]}_{tiles[p]["i"]}' in FIXES["reject"] for p, _ in g)]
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
