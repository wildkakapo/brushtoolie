"""Style collections for the Rooms tab (under "Styles"): for now just Cyberpunk.

The picks were made by eye, not by rule: every item in the catalog (one picture per group) was looked at on contact
sheets and judged on whether it reads as cyberpunk (neon signs and lights, arcade machines, computers and servers,
sci-fi and lab gear, sleek black / chrome / glass furniture, club floors and lights, vivid graffiti, synthwave and
space art), then the borderline ones were looked at again larger. The result is the list of sprite names in
tools/cyberpunk.txt; every subzero_* sheet (the Spencer Estate underground lab) is in as well.
A tile that got pieced together with a picked tile (pieces.py, assemble.py) comes along, so a sign is never half in.

Run after group.py, assemble.py and pieces.py (extract.py does):
    .venv/bin/python -I tools/themes.py
To change the collection, add or remove sprite names in tools/cyberpunk.txt and run this again.
"""
import json, os, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.environ.get("BT_CATALOG") or os.path.join(ROOT, "data", "catalog.json")
PICKS = os.path.join(ROOT, "tools", "cyberpunk.txt")
STYLE = ("cyberpunk", "Cyberpunk", "style")
SHEETS = ("subzero_",)


def main():
    picks = {l.strip() for l in open(PICKS) if l.strip() and not l.startswith("#")}
    cat = json.load(open(CATALOG))
    cats = [c["id"] for c in cat["categories"]]
    rooms = [r for r in cat["rooms"] if r["id"] != STYLE[0]]
    bit = 1 << len(rooms)
    rooms.append({"id": STYLE[0], "label": STYLE[1], "group": STYLE[2], "count": 0})
    tiles = [(sh, t) for m in cat["mods"] for sh in m["sheets"] for t in sh["tiles"]]
    hit = {id(t) for sh, t in tiles if f"{sh['name']}_{t['i']}" in picks or sh["name"].startswith(SHEETS)}
    # whole pictures go in whole
    whole = {t["g"] for sh, t in tiles if id(t) in hit and t.get("a") and t.get("g")}
    picked, per_cat = 0, collections.Counter()
    for sh, t in tiles:
        t["r"] = (t.get("r") or 0) & ~bit
        if id(t) in hit or (t.get("a") and t.get("g") in whole):
            t["r"] |= bit
            picked += 1; per_cat[cats[t["c"]]] += 1
    rooms[-1]["count"] = picked
    cat["rooms"] = rooms
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print(f"CYBERPUNK {picked} tiles")
    print("  " + ", ".join(f"{k} {v}" for k, v in per_cat.most_common()))


if __name__ == "__main__":
    main()
