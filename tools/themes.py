"""Style collections: tiles picked for a look rather than a room, shown in the Rooms tab under "Styles".

Cyberpunk: neon and tech. A tile is in when
  - its name (sprite, sheet, GroupName, CustomName) says so: neon, arcade and pinball machines, screens,
    monitors, computers, servers, terminals, security gear, electronics, DJ and disco gear, chrome and steel
    furniture, vending machines, generators, antennas and dishes, metal floors / grates / vents / pipes, graffiti...
  - or its pixels glow: enough of it is bright, strongly saturated pink, magenta, violet, electric blue, cyan or
    acid green (neon signs and lights, LED floors, posters in those colors).
Words that only look alike are kept out (wood, plants, food, animals; "tiled" isn't "LED").

Adds the style as a room bit (the room list grows by one entry with group "style"). Run after categorize.py (the
rooms) and colors.py; extract.py does:
    .venv/bin/python -I tools/themes.py           # tag the catalog
    .venv/bin/python -I tools/themes.py --dry     # just print what would be picked, per category
"""
import json, os, re, sys, colorsys, collections
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "data", "catalog.json")
ATLAS_DIR = os.path.join(ROOT, "data", "atlas")
CW, CH, COLS = 96, 192, 8

STYLE = ("cyberpunk", "Cyberpunk", "style")

# Things whose own name (GroupName / CustomName / sprite name) says cyberpunk.
YES = re.compile(r"\b(" + "|".join([
    r"neon\w*", r"cyber\w*", r"futur\w*", r"sci-?fi", r"holo\w*", r"lasers?", r"robo\w*", r"androids?",
    r"servers?", r"computers?", r"monitors?", r"screens?", r"terminals?", r"consoles?", r"arcades?", r"arcade_\w+",
    r"pinballs?", r"pinball_\w+", r"jukebox\w*", r"disco\w*", r"dj", r"turntables?", r"synth\w*", r"electronics?",
    r"tech", r"technolog\w+", r"premium ?tech\w*", r"valutech", r"circuit\w*", r"televisions?", r"tvs?",
    r"speakers?", r"amplifiers?", r"cameras?", r"cctv", r"security", r"keypads?", r"scanners?", r"reactors?",
    r"generators?", r"antennas?", r"satellite", r"radar", r"cables?", r"chrome", r"vending\w*", r"soda ?machine",
    r"graffiti", r"emote", r"lab", r"laboratory", r"vents?", r"grates?", r"grating", r"pipes?", r"spaceship",
    r"power ?station", r"walkie ?talkie", r"radios?",
]) + r")\b", re.I)
# Sheets named for the look: everything in them counts.
SHEET_YES = re.compile(r"\b(neon\w*|arcades?|pinballs?|graffiti\w*|disco\w*|electronics?|security|computers?|"
                       r"servers?|scifi|sci fi|spaceship|lab|laboratory)\b", re.I)
NO = re.compile(r"\b(wood\w*|wooden|oak|pine|birch|walnut|cherry|mahogany|mahagoni|wicker|rattan|plants?|flowers?|"
                r"trees?|grass|food|fruit|vegetables?|animals?|horse|cow|pig|chicken|clay|brick|thatch|log|cabin|"
                r"antique|vintage|victorian|western|rustic|rusty|crude|grandfather|grandmas|ornamental|oriental|"
                r"farm\w*|chimney|church|painting|bible|sailship\w*|ships?|piano|hide|meat|oven|notice ?board|cork|dino\w*|clocks?)\b", re.I)
# Walls, floors and the like: only the strongest words
STRUCTURE = {"walls", "floors", "roofs", "stairs", "fences", "windows", "doors", "overlays", "street", "plants", "animals"}
STRUCT_YES = re.compile(r"\b(neon\w*|cyber\w*|sci-?fi|spaceship|lab|laboratory|grates?|grating|diamond ?plate|"
                        r"steel|metal ?(floor|wall|panel)s?|graffiti|disco\w*|vents?|tech|led)\b", re.I)
# Furniture: sleek, dark, metal, glass, or modern in neon-ish colors
FURNITURE = {"seating", "tables", "beds", "storage", "decor", "kitchen", "bathroom", "rugs"}
FURN_YES = re.compile(r"\b(chrome|steel|metal|glass|neon\w*|robo\w*|office chair|gaming|bar stool|leather bar)\b"
                      r"|\bmodern\b.*\b(black|grey|gray|purple|pink|turquois\w*|blue)\b"
                      r"|\b(black|grey|gray|purple|pink|turquois\w*|blue)\b.*\bmodern\b"
                      r"|\bblack\b.*\b(leather|glass|granite|office|bar|lazy|low|floating|shag|geometry)\b", re.I)
GLOW_SKIP = {"plants", "animals", "paintings"}  # colorful pictures and nature aren't neon

NEON_SHARE = 0.12   # share of a tile's visible pixels that glow


def glow(cell):
    """Share of visible pixels that are neon: bright, very saturated, violet-magenta-pink, cyan or acid green
    (plain red and blue are ordinary paint)."""
    small = cell.resize((24, 48), Image.BILINEAR)
    vis = neon = 0
    px = small.tobytes()
    for k in range(0, len(px), 4):
        r, g, b, a = px[k], px[k + 1], px[k + 2], px[k + 3]
        if a < 128:
            continue
        vis += 1
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        h *= 360
        if s > 0.65 and v > 0.82 and (265 <= h <= 335 or 170 <= h <= 195 or 80 <= h <= 140):
            neon += 1
    return neon / vis if vis >= 12 else 0.0


def words(sh, t):
    p = t.get("p") or {}
    name = f"{sh['name']}_{t['i']}"
    return " ".join([sh["name"].replace("_", " "), name, p.get("GroupName", ""), p.get("CustomName", "")])


def words_own(sh, t):
    """The tile's own name: GroupName, CustomName and its sprite name (not the sheet's)."""
    p = t.get("p") or {}
    return " ".join([p.get("GroupName", ""), p.get("CustomName", "")]).strip() or f"{sh['name']}_{t['i']}"


def main():
    dry = "--dry" in sys.argv
    cat = json.load(open(CATALOG))
    cats = [c["id"] for c in cat["categories"]]
    rooms = [r for r in cat["rooms"] if r["id"] != STYLE[0]]
    bit = 1 << len(rooms)
    rooms.append({"id": STYLE[0], "label": STYLE[1], "group": STYLE[2], "count": 0})
    picked, why = 0, collections.Counter()
    per_cat = collections.Counter()
    out = []
    for m in cat["mods"]:
        for sh in m["sheets"]:
            tiles = sh["tiles"]
            im = None
            for pos, t in enumerate(tiles):
                t["r"] = (t.get("r") or 0) & ~bit
                cid = cats[t.get("c", 0)]
                w = words(sh, t)
                own = words_own(sh, t)
                hit = None
                if not NO.search(w):
                    if cid in STRUCTURE:
                        hit = "name" if STRUCT_YES.search(w) else None
                    elif cid in FURNITURE:
                        hit = "name" if FURN_YES.search(own) or YES.search(own) or SHEET_YES.search(sh["name"].replace("_", " ")) else None
                    elif YES.search(own) or SHEET_YES.search(sh["name"].replace("_", " ")):
                        hit = "name"
                if not hit and cid not in GLOW_SKIP:
                    if im is None:
                        im = Image.open(os.path.join(ATLAS_DIR, sh["file"])).convert("RGBA")
                    cell = im.crop(((pos % COLS) * CW, (pos // COLS) * CH, (pos % COLS) * CW + CW, (pos // COLS) * CH + CH))
                    if glow(cell) >= NEON_SHARE:
                        hit = "glow"
                if hit:
                    t["r"] |= bit
                    picked += 1; why[hit] += 1; per_cat[cid] += 1
                    out.append((cid, hit, sh["name"], pos, t["i"]))
            if im is not None:
                im.close()
    rooms[-1]["count"] = picked
    print(f"CYBERPUNK {picked} tiles ({why['name']} by name, {why['glow']} glowing)")
    print("  " + ", ".join(f"{k} {v}" for k, v in per_cat.most_common()))
    if dry:
        json.dump(out, open(os.path.join(os.environ.get("TMPDIR", "/tmp"), "cyberpunk_picks.json"), "w"))
        return
    cat["rooms"] = rooms
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))


if __name__ == "__main__":
    main()
