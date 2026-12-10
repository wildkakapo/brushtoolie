"""Sort the catalog by hand-given labels: what each item is, where it goes, how it looks and what it's called.

Every gallery item (an object in all its facings, a wall or floor pattern, an assembled structure, a lone tile) was
looked at and labelled with a type and subtype, the rooms it suits, its styles and a short plain name. The vocabulary
is tools/taxonomy.json; the labels are tools/labels/*.tsv, one line per sprite:
    <sprite>\t<type>/<sub>\t<room,room or empty>\t<style,style or empty>\t<name>
This replaces the word rules of categorize.py for every labelled tile. A tile with no label (a new mod, a new sheet)
keeps its rule-based type and rooms, moved onto the new vocabulary, until someone labels it.

Writes into the catalog:
    categories / subs / rooms / styles  the vocabulary, with tile counts
    names                               every distinct item name
    tile c, u   type and subtype index;  r  rooms bit mask;  y  styles bit mask (omitted when 0);  n  name index

Run after categorize.py and themes.py (extract.py does):
    .venv/bin/python -I tools/labels.py
"""
import json, os, glob, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.environ.get("BT_CATALOG") or os.path.join(ROOT, "data", "catalog.json")
TAX = os.path.join(ROOT, "tools", "taxonomy.json")
LABELS = os.path.join(ROOT, "tools", "labels")


def load_labels():
    out = {}
    for f in sorted(glob.glob(os.path.join(LABELS, "*.tsv"))):
        for line in open(f, encoding="utf-8"):
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            spr, ts, rooms, styles, name = (line.split("\t") + [""] * 5)[:5]
            out[spr] = (ts, [x for x in rooms.split(",") if x], [x for x in styles.split(",") if x], name.strip())
    return out


def main():
    tax = json.load(open(TAX))
    cat = json.load(open(CATALOG))
    types = [t["id"] for t in tax["types"]]
    TI = {t: i for i, t in enumerate(types)}
    subs = [(ti, s[0], s[1]) for ti, t in enumerate(tax["types"]) for s in t["subs"]]
    SI = {(types[ti], sid): k for k, (ti, sid, _l) in enumerate(subs)}
    last_sub = {}
    for k, (ti, sid, _l) in enumerate(subs):
        if sid == "other" or ti not in last_sub:
            last_sub[ti] = k
    rooms = tax["rooms"]
    RB = {r[0]: 1 << i for i, r in enumerate(rooms)}
    styles = tax["styles"]
    YB = {s[0]: 1 << i for i, s in enumerate(styles)}
    assert len(rooms) < 31 and len(styles) < 31

    old_types = [c["id"] for c in cat["categories"]]
    old_rooms = [r["id"] for r in cat["rooms"]]
    old_styles = [x["id"] for x in cat.get("styles", [])]  # when run twice
    labels = load_labels()
    # one label per gallery item: a group whose tiles were labelled apart (or regrouped since) takes the label most of
    # its tiles have, the first tile's on a tie
    votes = collections.defaultdict(collections.Counter)
    first = {}
    for mod in cat["mods"]:
        for sh in mod["sheets"]:
            for t in sh["tiles"]:
                lab = labels.get(f'{sh["name"]}_{t["i"]}' if sh["name"] else str(t["i"]))
                if t.get("g") and lab:
                    key = (lab[0], tuple(lab[1]), tuple(lab[2]), lab[3])
                    votes[t["g"]][key] += 1
                    first.setdefault(t["g"], key)
    group_label = {}
    for g, c in votes.items():
        top = max(c.values())
        key = first[g] if c[first[g]] == top else c.most_common(1)[0][0]
        group_label[g] = (key[0], list(key[1]), list(key[2]), key[3])
    names, NI = [], {}
    cnt_t, cnt_u, cnt_r, cnt_y = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    done = left = 0
    for mod in cat["mods"]:
        for sh in mod["sheets"]:
            for t in sh["tiles"]:
                spr = f'{sh["name"]}_{t["i"]}' if sh["name"] else str(t["i"])
                old_r = t.get("r") or 0
                old_room_ids = [rid for k, rid in enumerate(old_rooms) if old_r & (1 << k)]
                old_y = [sid for k, sid in enumerate(old_styles) if (t.get("y") or 0) & (1 << k)]
                y = YB["cyberpunk"] if "cyberpunk" in old_room_ids or "cyberpunk" in old_y else 0  # themes.py's picks
                lab = group_label.get(t.get("g")) or labels.get(spr)
                t.pop("n", None)
                if lab:
                    ts, rl, sl, name = lab
                    tid, sid = ts.split("/")
                    t["c"], t["u"] = TI[tid], SI[(tid, sid)]
                    t["r"] = sum(RB[x] for x in rl if x in RB)
                    for x in sl:
                        y |= YB.get(x, 0)
                    if name:
                        if name not in NI:
                            NI[name] = len(names); names.append(name)
                        t["n"] = NI[name]
                    done += 1
                else:
                    oid = old_types[t["c"]]
                    ti = TI.get(oid, TI["other"])
                    t["c"], t["u"] = ti, last_sub[ti]
                    t["r"] = sum(RB[x] for x in old_room_ids if x in RB)
                    left += 1
                if y:
                    t["y"] = y
                else:
                    t.pop("y", None)
                cnt_t[t["c"]] += 1; cnt_u[t["u"]] += 1
                for i in range(len(rooms)):
                    if t["r"] & (1 << i): cnt_r[i] += 1
                for i in range(len(styles)):
                    if y & (1 << i): cnt_y[i] += 1
    cat["categories"] = [{"id": t["id"], "label": t["label"], "view": t["view"], "count": cnt_t[i]} for i, t in enumerate(tax["types"])]
    cat["subs"] = [{"id": sid, "type": ti, "label": label, "count": cnt_u[k]} for k, (ti, sid, label) in enumerate(subs)]
    cat["rooms"] = [{"id": r[0], "label": r[1], "group": r[2], "count": cnt_r[i]} for i, r in enumerate(rooms)]
    cat["styles"] = [{"id": s[0], "label": s[1], "count": cnt_y[i]} for i, s in enumerate(styles)]
    cat["names"] = names
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print(f"LABELS {done} tiles labelled, {left} on rules; {len(names)} names")


if __name__ == "__main__":
    main()
