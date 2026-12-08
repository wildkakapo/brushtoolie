"""Tag every tile in data/catalog.json with a type category and the rooms it belongs in.

Two views, like The Sims' catalogs:
  * Build  - structural pieces: walls, floors, doors, windows, roofs, stairs, fences, landscaping...
  * Rooms  - furnishings sorted into rooms (living room, kitchen, garage, shop...), and inside a room by
             function (seating, surfaces, storage, lighting...). A tile can sit in several rooms.

extract.py runs this automatically; run it by hand after tweaking the rules (takes seconds):
    .venv/bin/python -I tools/categorize.py [--report]

Type of a tile (first hit wins):
  1. sheet name says it's an overlay/grime sheet        -> Grime & Damage
  2. the tile's own in-game name (CustomName/GroupName) -> TYPES in order
  3. door / window properties                           -> Doors / Windows
  4. structural words in the sheet name (walls, roofs…) -> that type
  5. other telling properties (wall, floor, bed, table…)
  6. any type matching the sheet name
  7. unnamed wall-mounted/flat pieces of storefront sheets   -> Signs
  8. Misc
Subcategory of a tile: SUBS[type], first regex hitting the tile's name, then the sheet name; else the catch-all.
Rooms of a tile: a room named by the tile or its sheet ("bathroom", "restaurant"...), otherwise a sensible
default for its type ("sofa" -> Living Room, "desk" -> Office...). Walls and floors get rooms from their
material (tiled -> bathroom/kitchen, carpet -> bedroom...); other build pieces get no room.
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, "data", "catalog.json")

# id, label, view ("build" or "buy"), regex on lower-cased words. Order matters for steps 2 and 6.
TYPES = [
    ("fun", "Fun & Games", "buy", r"\b(auto ?scooters?|scooter|bumper ?cars?|exercise ?balls?|change ?booths?|skateboards?|disco ?ball|roller ?coaster|ferris|carousel|rides?|bouncy|arcades?|casino|slot ?machines?|pinballs?|theme ?park|swing ?sets?|swingset|playground|slides?|mini ?golf|bowling|goals?|sports?|gym|recreational|jukebox)\b"),
    ("doors", "Doors & Gates", "build", r"\b(doors?|doorframes?|door ?frames?|door ?ways?|gates?)\b(?! ?mats?)"),
    ("curtains", "Curtains & Blinds", "buy", r"\b(curtains?|blinds?|drapes?)\b"),
    ("windows", "Windows", "build", r"\b(windows?|shutters?)\b"),
    ("stairs", "Stairs & Railings", "build", r"\b(stairs?|staircases?|escalators?|ladders?|railings?|railing ?posts?|balustrades?|banisters?|ramps?)\b"),
    ("roofs", "Roofs & Chimneys", "build", r"\b(roofs?|roofcaps?|roof ?edges?|chimneys?|gables?|pediments?|gutters?)\b"),
    ("fences", "Fences & Barriers", "build", r"\b(fences?|fencing|fencecover|barbedwire|lattice|barricades?|barriers?|blockades?|bollards?|picket)\b"),
    ("signs", "Signs & Posters", "buy", r"\b(signs?|signage|posters?|graffiti|street ?art|streetart|ads|advertising|adverts?|advertisement|billboards?|logos?|flags?|banners?|apartment ?symbols?|apartment ?numbers?|name ?plates?|nameplate|menus?|letters?|murals?|placards?|notices|papernotices)\b"),
    ("paintings", "Paintings & Frames", "buy", r"\b(paintings?|portraits?|frames?|photos?|photoframes?|pictures?|canvas(es)?|artworks?|drawings?|art ?pieces?|maps?|easels?)\b"),
    ("lighting", "Lighting", "buy", r"\b(lamps?|lighting|lanterns?|chandeliers?|neon|candelabras?|torches?|sconces?|streetlights?|(ceiling|wall|floor|street|flood|spot|string|fairy|hanging|desk|porch|tube|strip|garden|stage|light) ?lights?|light ?(fixtures?|bulbs?|poles?))\b"),
    ("bathroom", "Plumbing & Bath", "buy", r"\b(toilets?|bathtubs?|bath|baths|showers?|towels?|bathroom|urinals?|bidets?|toilet ?paper)\b"),
    ("medical", "Medical", "buy", r"\b(medical|hospital|oxygen|iv ?stands?|blood ?bags?|bloodbag|dentist|stretchers?|wheelchairs?|morgue|surgery|surgical|x ?ray|defibrillators?|clinic|pharmacy|gurney)\b"),
    ("kitchen", "Kitchen & Counters", "buy", r"\b(ovens?|stoves?|fridges?|refrigerators?|refrigeration|freezers?|dishwashers?|microwaves?|counters?|kitchen|kitchenware|kitchen ?tools?|sinks?|buffets?|coffee|cooking|grills?|bbq|toasters?|kettles?|pantry|cutlery|plates|pots|pans|food|dispensers?)\b"),
    ("electronics", "Appliances & Electronics", "buy", r"\b(appliances?|washers?|washing|dryers?|vending|machines?|tvs?|televisions?|radios?|computers?|monitors?|electronics|fuse ?box|fuses?|electric|gas ?counter|generators?|heaters?|furnaces?|fireplaces?|air ?con|ac ?units?|small ?air|large ?air|speakers?|phones?|consoles?|servers?|terminals?|conditioners?|photocopiers?|copiers?|screens?|recorders?|electronic|rooftop|economy)\b"),
    ("beds", "Beds", "buy", r"\b(beds?|bedding|bunk ?beds?|cots?|cribs?|cradles?|mattress(es)?|hammocks?|sleeping ?bags?)\b"),
    ("seating", "Seating", "buy", r"\b(chairs?|couch(es)?|sofas?|benches?|seats?|seating|stools?|armchairs?|recliners?|loveseats?|pews?|ottomans?|bean ?bags?|thrones?)\b"),
    ("tables", "Tables & Desks", "buy", r"\b(tables?|desks?|workbench(es)?|work ?benches?|sidetables?|nightstands?|counter ?tops?|picknic|picnic|bar|bars|cubicles?)\b"),
    ("storage", "Storage", "buy", r"\b(bookshelf|bookshelves|shelves|shelve|shelf|shelving|cabinets?|wardrobes?|dressers?|drawers?|lockers?|crates?|boxes|box|racks?|chests?|bins?|dumpsters?|containers?|storage|trunks?|safes?|cupboards?|closets?|baskets?|luggage|suitcases?|barrels?|bags?|filing|mailbox(es)?|pallets?|bookcases?|vaults?)\b"),
    ("decor", "Decor", "buy", r"\b(sculptures?|statues?|mirrors?|clocks?|exhibits?|diorama|collectibles?|waxworks?|plushies?|plush|trophies|trophy|vases?|figurines?|ornaments?|decorations?|deco|decor|christmas|xmas|candles?|skeletons?|dippy|globes?|museum|antiques?|books?|trinkets?|toys?|dolls?|instruments?|pianos?|guitars?|clutter|clothing|weapons|whiteboards?|chalk|chalk ?boards?|noteboards?|noticeboards?|cork|taxidermy|telescopes?|tel|gnomes?|paper ?chains?|comics|video ?tapes?|organ|lecterns?|pulpit|altar|crosses|cross|bells?|pedest(r)?als?|showcase|cutout|display ?character|moulage|busts?|obelisks?)\b"),
    ("plants", "Plants & Landscaping", "build", r"\b(plants?|planters?|plant ?pots?|trees?|bush(es)?|shrubs?|flowers?|grass|vines?|grapevines?|ivy|moss|hedges?|vegetation|natural|nature|forest|rocks?|boulders?|cliffs?|rockycliff|stones?|logs?|stumps?|garden|gardencenter|crops?|farming|farm|hay|mushrooms?|cactus|leaves|weeds?|ponds?|cave|lake|newgrass|wallvines|foraging|americanlinden|carolinasilverbell|cockspurhawthorn|dogwood|easternredbud|redmaple|riverbirch|yellowwood)\b"),
    ("rugs", "Rugs & Mats", "buy", r"\b(rugs?|carpets?|mats?|door ?mats?|hides?)\b"),
    ("animals", "Animals", "buy", r"\b(horses?|foals?|animals?|cows?|pigs?|sheep|chickens?|deer|dogs?|cats?|rabbits?|skins?)\b"),
    ("crafting", "Crafting & Workstations", "buy", r"\b(crafted|crafting|carpentry|constructedobjects|forges?|anvils?|looms?|pottery ?wheels?|spinning ?wheels?|kilns?|charcoal ?burners?|quench|heckle|ripple|hand ?press|workstations?|inventions?|stationwork|ores?|ironore\w*|copperore\w*|smelt\w*|stashes)\b"),
    ("overlays", "Grime & Damage", "build", r"\b(overlays?|grime|blood|stains?|cracks?|debris|rubble|trash|litter|garbage|corpses?|body ?parts?|burnt|scorch|dirt)\b"),
    ("walls", "Walls & Trim", "build", r"\b(walls?|wallpapers?|plaster|bricks?|trims?|mouldings?|moldings?|wall ?pieces?|framing|beams?|pillars?|columns?|posts?|panels?|siding|timber|wainscot|arch(es)?)\b"),
    ("floors", "Floors & Paving", "build", r"\b(floors?|flooring|floor ?tiles?|tiled|hardwood|marble|blends?|asphalt|concrete|pavement|paving|curbs?|roads?|sidewalks?|parking|tarmac|trafficlines)\b"),
    ("street", "Street & Outdoor", "build", r"\b(street|streets|outdoor|exterior|park|umbrellas?|tents?|canopy|canopies|awnings?|railroad|rails|tracks|bridges?|piers?|docks?|boats?|ships?|hull|vehicles?|cars?|bicycles?|bikes?|oldtimer|vans?|planes?|airplane|airport|water ?towers?|watertower|windmills?|towers?|poles?|hydrants?|phone ?booths?|bus ?stops?|traffic|cones?|camp|campfire|graves?|tombstones?|cemetery|wells?|porch|subway|resort|pools?|pylons?|steamboat|camping|motorcylce|motorcycles?|mopeds?|forklifts?|aeroplanes?|carrera|gravestones?|coffins?|monuments?|cemetary)\b"),
    ("industrial", "Industrial & Junk", "buy", r"\b(industry|industrial|machinery|junk|junkpiles?|junk ?stacks?|junkstacks|junkyard|scrap|drums?|tanks?|pipes?|vents?|ducts?|construction|cranes?|tarpaulins?|tarps?|scaffold(ing)?|tools?|pumps?|wires?|cables?|quarry|mining|factory|warehouse|garage|workshop|military|bunker|ammo|sandbags?|hazmat|quarantine|power ?station|production|toppled ?furniture|overgrown ?objects?|dylans overgrown)\b"),
]
OTHER = ("other", "Misc", "buy")

RX = {cid: re.compile(rx, re.I) for cid, _l, _v, rx in TYPES}
ORDER = [t[0] for t in TYPES]

# Step 4: words in a sheet name that say what the whole sheet is, checked in this order.
SHEET_STRUCTURAL = [
    ("overlays", re.compile(r"\b(overlays?|grime|streetcracks|wallcracks|brokenglass|giblet|rainsplash|animaltracks)\b|^(fire|smoke|d generic|damaged objects)$")),
    ("roofs", re.compile(r"\b(roofs?|roofcaps?|chimneys?)\b")),
    ("stairs", re.compile(r"\b(stairs|railings?)\b")),
    ("fences", re.compile(r"\b(fencing|fences?|barricades)\b")),
    ("curtains", re.compile(r"\b(curtains|blinds)\b")),
    ("windows", re.compile(r"\b(windows)\b")),
    ("doors", re.compile(r"\b(doors|doorframes)\b")),
    ("rugs", re.compile(r"\b(rugs|carpets)\b")),
    ("floors", re.compile(r"\b(floors?|flooring|blends?)\b")),
    ("walls", re.compile(r"\b(walls|wallpapers?|detailing interior|wainscot(ing)?|baseboards?)\b")),
]
# Steps 3 / 5: properties that give a tile away.
PROPS_FIRST = [("doors", ("doorN", "doorW", "DoorWallN", "DoorWallW")), ("windows", ("windowN", "windowW", "WindowN", "WindowW"))]
PROPS_LATER = [
    ("lighting", ("lightR", "streetlight")),
    ("kitchen", ("Freezer",)),
    ("beds", ("bed",)),
    ("tables", ("IsTable", "IsTableTop")),
    ("storage", ("container",)),
    ("plants", ("vegitation", "tree")),
    ("walls", ("WallN", "WallW", "WallNW")),
    ("floors", ("solidfloor", "attachedFloor", "FloorOverlay")),
]

# ---------------------------------------------------------------- rooms
ROOMS = [
    # id, label, group ("home" rooms are drawn on the floor plan, "lot" ones are community lots)
    ("living", "Living Room", "home"),
    ("bedroom", "Bedroom", "home"),
    ("kids", "Kids Room", "home"),
    ("kitchen", "Kitchen", "home"),
    ("dining", "Dining Room", "home"),
    ("bathroom", "Bathroom & Laundry", "home"),
    ("office", "Office & Study", "home"),
    ("garage", "Garage & Workshop", "home"),
    ("garden", "Garden & Outdoors", "home"),
    ("shop", "Shops & Stores", "lot"),
    ("restaurant", "Restaurants & Bars", "lot"),
    ("medical", "Medical", "lot"),
    ("public", "Public & Community", "lot"),
    ("fun", "Fun & Games", "lot"),
    ("industrial", "Industrial & Utility", "lot"),
    ("military", "Police, Military & Bunker", "lot"),
    ("unsorted", "Unsorted", "lot"),
]
RBIT = {rid: 1 << i for i, (rid, _l, _g) in enumerate(ROOMS)}

# A room named by the tile or its sheet. Most specific places first.
ROOM_CONTEXT = [(rid, re.compile(rx)) for rid, rx in [
    ("medical", r"\b(medical|hospital|clinic|doctors?|pharmacy|surgery|surgical|morgue|ambulance|toc ?plus|first ?aid|operating)\b"),
    ("military", r"\b(military|army|police|prison|jail|cells?|bunker|quarantine|armou?ry|ammo|guns?|weapons?|sandbags?|soviet|stalker|umbrella ?corp)\b"),
    ("restaurant", r"\b(restaurant|bars?|diner|cafe|coffee ?shop|pub|nightclub|club|buffet|pizza|burger|fast ?food|bakery|black ?coffee ?co|honeywood|bartender)\b"),
    ("fun", r"\b(arcades?|casino|cinema|theat(er|re)|bowling|gym|sports?|theme ?park|carousel|ferris|roller ?coaster|ride|pinballs?|recreational|resort|bouncy|ghost ?ride)\b"),
    ("shop", r"\b(shops?|stores?|mall|commercial|grocery|market|gas ?station|gas go|fossoil|pit ?stop|retail|bookies|sofa ?king|arcadian|gun ?store|business|shop ?signs?|economy|vending|checkout|cash ?register)\b"),
    ("public", r"\b(church|school|museum|community|library|town ?hall|fire ?station|fire ?tower|post ?office|courthouse|cemetery|cemetary|theatre|gallery|graves?|chapel|exhibits?|waxworks?)\b"),
    ("industrial", r"\b(industry|industrial|factory|warehouse|machinery|power ?station|quarry|construction|cranes?|railroad|junkyard|production|furnace|mining|refinery|airport|ship ?hull)\b"),
    ("garage", r"\b(garage|workshop|workbench(es)?|work ?bench(es)?|tools?|mechanic|car ?parts|junk)\b"),
    ("garden", r"\b(outdoor|garden|gardencenter|yard|patio|porch|park|pool|exterior|picnic|picknic|camp|campfire|lawn|bbq|grill|mailbox|hedge|planter|swing ?set|swingset|playground)\b"),
    ("kids", r"\b(kids?|children|child|nursery|toys?|playroom|cribs?|plush(ies)?|dolls?|teddy)\b"),
    ("bathroom", r"\b(bathroom|toilets?|showers?|laundry|bath|bathtubs?|washing ?machine|washers?|dryers?)\b"),
    ("kitchen", r"\b(kitchen|kitchenware|cooking|pantry)\b"),
    ("bedroom", r"\b(bedroom|bedding)\b"),
    ("office", r"\b(office|study|library|cyberdrive|computers?|filing)\b"),
    ("dining", r"\b(dining|diningroom)\b"),
    ("living", r"\b(living ?room|livingroom|lounge)\b"),
]]

# When nothing names a room: (regex on tile+sheet words, rooms) per type; the "" entry is the fallback.
ROOM_DEFAULTS = {
    "seating": [(r"\b(sofas?|couch(es)?|armchairs?|recliners?|loveseats?|ottomans?|bean ?bags?)\b", ["living"]),
                (r"\b(benches?|outdoor|patio|garden|picnic|park)\b", ["garden"]),
                (r"\b(stools?|bar)\b", ["kitchen", "restaurant"]),
                (r"\b(office|desk)\b", ["office"]),
                (r"\b(pews?)\b", ["public"]),
                ("", ["living", "dining"])],
    "tables": [(r"\b(desks?)\b", ["office"]),
               (r"\b(workbench(es)?|work ?bench(es)?)\b", ["garage"]),
               (r"\b(nightstands?|bedside)\b", ["bedroom"]),
               (r"\b(low|coffee|side|sidetables?|end)\b", ["living"]),
               (r"\b(picnic|picknic|outdoor|patio|garden)\b", ["garden"]),
               (r"\b(counters?|bar)\b", ["kitchen", "restaurant"]),
               ("", ["dining", "kitchen"])],
    "beds": [(r"\b(cribs?|bunk|kids?|child)\b", ["kids"]), ("", ["bedroom"])],
    "storage": [(r"\b(wardrobes?|dressers?|drawers?|closets?|chests?|vanity)\b", ["bedroom"]),
                (r"\b(bookcases?|bookshelf|bookshelves|books?)\b", ["living", "office"]),
                (r"\b(filing)\b", ["office"]),
                (r"\b(cupboards?|pantry|kitchen)\b", ["kitchen"]),
                (r"\b(lockers?|crates?|barrels?|pallets?|toolbox|tool|racks?|drums?)\b", ["garage"]),
                (r"\b(mailbox(es)?|dumpsters?|trash|garbage|bins?)\b", ["garden"]),
                (r"\b(shelves|shelve|shelf|shelving)\b", ["shop", "garage", "living"]),
                ("", ["bedroom", "living"])],
    "kitchen": [("", ["kitchen"])],
    "bathroom": [("", ["bathroom"])],
    "electronics": [(r"\b(tvs?|televisions?|radios?|speakers?|consoles?|stereo|fireplaces?)\b", ["living"]),
                    (r"\b(computers?|monitors?|phones?|servers?|terminals?|printers?)\b", ["office"]),
                    (r"\b(washers?|washing|dryers?|laundry)\b", ["bathroom"]),
                    (r"\b(vending)\b", ["shop"]),
                    (r"\b(generators?|fuse|furnaces?|heaters?|ac|air|vents?|gas ?counter|electric|boilers?)\b", ["garage"]),
                    ("", ["living"])],
    "lighting": [(r"\b(street|outdoor|garden|porch|flood|lantern|torch|pole)\b", ["garden"]),
                 (r"\b(desk)\b", ["office"]),
                 (r"\b(neon)\b", ["restaurant", "shop"]),
                 ("", ["living", "bedroom", "dining", "kitchen", "office"])],
    "curtains": [("", ["living", "bedroom"])],
    "rugs": [(r"\b(bath)\b", ["bathroom"]), (r"\b(door ?mats?)\b", ["garden"]), ("", ["living", "bedroom"])],
    "paintings": [("", ["living", "bedroom", "dining", "office"])],
    "decor": [(r"\b(toys?|plush(ies)?|dolls?)\b", ["kids"]),
              (r"\b(trophy|trophies|globes?)\b", ["office"]),
              (r"\b(statues?|sculptures?)\b", ["living", "garden"]),
              ("", ["living", "bedroom"])],
    "signs": [(r"\b(street|road|traffic|graffiti|street ?art|streetart|murals?|flags?)\b", ["garden"]),
              (r"\b(apartment|name ?plates?|nameplate)\b", ["garden"]),
              ("", ["shop"])],
    "fun": [(r"\b(playground|swing|slides?|toys?)\b", ["kids", "garden"]), ("", ["fun"])],
    "plants": [(r"\b(indoor|pots?|plant ?pots?|vases?)\b", ["living"]), ("", ["garden"])],
    "street": [("", [])],  # build piece: only in a room when its sheet names one
    "industrial": [(r"\b(junk|tools?|scrap|tarps?|tarpaulins?)\b", ["garage"]), ("", ["industrial"])],
    "medical": [("", ["medical"])],
    "crafting": [("", ["garage"])],
    "animals": [("", ["garden"])],
    "other": [("", ["unsorted"])],
}
# ---------------------------------------------------------------- subcategories
# Per type: (id, label, regex). Tried on the tile's own name first, then on the sheet name; first hit wins.
# The last entry has no regex: it is the catch-all for that type.
SUBS = {
    "walls": [
        ("ruins", "Ruins & Overgrown", r"\b(ruins?|broken|damaged|destroyed|overgrown|burnt|collapsed)\b"),
        ("trim", "Trim & Moulding", r"\b(cornice|mouldings?|moldings?|trims?|detailing|wainscot(ing)?|baseboards?|skirting|framing|steps|curved)\b"),
        ("pillars", "Pillars, Beams & Arches", r"\b(pillars?|columns?|beams?|posts?|arch(es)?|triple arch)\b"),
        ("tiled", "Tiled", r"\b(tiled?|tiles|bathroom|pool|shower)\b"),
        ("wallpaper", "Wallpaper & Painted", r"\b(wallpapers?|painted|paint|plaster|stucco|interior)\b"),
        ("wood", "Wood & Timber", r"\b(wood|wooden|timber|logs?|planks?|cabin|siding)\b"),
        ("brick", "Brick & Stone", r"\b(bricks?|stone|limestone|cobble|castle|church|natural|raw)\b"),
        ("metal", "Concrete & Metal", r"\b(concrete|cinder|metal|metalsheets?|steel|garage|corrugated|industry|industrial|chains?|net|cover|soviet)\b"),
        ("tents", "Tents & Fabric", r"\b(tents?|fabric|tarps?|canvas)\b"),
        ("other", "House Walls", None),
    ],
    "floors": [
        ("broken", "Broken & Overgrown", r"\b(broken|damaged|cracked|ruins?|overgrown|destroyed)\b"),
        ("raised", "Raised & Platforms", r"\b(raised|platforms?|stage)\b"),
        ("carpet", "Carpet", r"\b(carpets?|carpeted)\b"),
        ("wood", "Wood", r"\b(hardwood|wood|wooden|parquet|planks?|porch|deck|decking)\b"),
        ("marble", "Marble & Stone", r"\b(marble|stone|granite|mosaic|cobble|cobblestone|slate)\b"),
        ("natural", "Dirt, Grass & Water", r"\b(natural|dirt|grass|sand|gravel|water|mud|cave|quarry|blends?|rocky|rockycliff|grave|soil|junkyard)\b"),
        ("tiles", "Tiles & Linoleum", r"\b(tiles?|tiled|linoleum|lino|diner|mall|pool|checker(ed)?|bathroom|kitchen|fossoil|disco)\b"),
        ("concrete", "Concrete & Metal", r"\b(concrete|cement|metal|steel|garage|industrial|blocks?)\b"),
        ("street", "Paving, Roads & Curbs", r"\b(asphalt|roads?|street|curbs?|sidewalks?|pavement|paving|pavers?|parking|traffic|tarmac|exterior|sewer)\b"),
        ("vehicle", "Vehicles & Rides", r"\b(airplane|ship|boat|train|carousel|theme park|phoenix)\b"),
        ("other", "Mixed Floors", None),
    ],
    "doors": [
        ("garage", "Garage & Roller", r"\b(garage|roller|shutter)\b"),
        ("gates", "Gates", r"\b(gates?|fence)\b"),
        ("double", "Double Doors", r"\b(double)\b"),
        ("glass", "Glass & Sliding", r"\b(glass|sliding|patio)\b"),
        ("frames", "Frames & Doorways", r"\b(frames?|framing|doorways?|arch)\b"),
        ("security", "Metal & Security", r"\b(metal|steel|fire|security|prison|cells?|vault|bunker|quarantine|military)\b"),
        ("other", "Single Doors", None),
    ],
    "windows": [
        ("frames", "Frames & Trim", r"\b(framing|trim|frames?|sills?)\b"),
        ("shutters", "Shutters", r"\b(shutters?)\b"),
        ("broken", "Broken & Boarded", r"\b(broken|boarded|smashed|junk|trash|pit|basement)\b"),
        ("deco", "Window Deco", r"\b(deco|decor|windowdeco|plants?|flowers?|boxes)\b"),
        ("church", "Church & Stained", r"\b(church|stained|gothic|round)\b"),
        ("modern", "Modern & Large", r"\b(modern|large|headlight|extended)\b"),
        ("other", "Windows", None),
    ],
    "stairs": [
        ("rugs", "Stair Rugs", r"\b(rugs?)\b"),
        ("railings", "Railings", r"\b(railings?|balustrades?|banisters?|barriers?)\b"),
        ("ladders", "Ladders", r"\b(ladders?)\b"),
        ("ramps", "Ramps", r"\b(ramps?)\b"),
        ("wood", "Wood Stairs", r"\b(wood|wooden|log)\b"),
        ("concrete", "Concrete & Stone", r"\b(concrete|stone|brick)\b"),
        ("metal", "Metal Stairs", r"\b(metal|steel|iron)\b"),
        ("other", "Stairs", None),
    ],
    "roofs": [
        ("chimneys", "Chimneys & Pipes", r"\b(chimneys?|pipes?|shafts?)\b"),
        ("gables", "Gables", r"\b(gables?|pediments?)\b"),
        ("edges", "Edges & Gutters", r"\b(edges?|gutters?|lining|caps?|roofcaps?|trim)\b"),
        ("slated", "Slate & Shingles", r"\b(slated|slate|shingles?)\b"),
        ("flat", "Flat & Metal", r"\b(flat|metal|tar|industry|industrial|tin)\b"),
        ("other", "Roof Tiles", None),
    ],
    "fences": [
        ("barricades", "Barricades & Bollards", r"\b(barricades?|barriers?|blockades?|bollards?|sandbags?)\b"),
        ("construction", "Construction", r"\b(construction|tarpaulin|tarps?)\b"),
        ("broken", "Broken", r"\b(broken|damaged)\b"),
        ("chainlink", "Chainlink & Wire", r"\b(chainlink|chain|wire|barbed|net)\b"),
        ("metal", "Metal & Iron", r"\b(metal|iron|steel|wrought)\b"),
        ("wood", "Wood & Picket", r"\b(wood|wooden|picket|log|lattice|plank)\b"),
        ("garden", "Garden & Stone", r"\b(garden|hedge|stone|brick)\b"),
        ("other", "Fences", None),
    ],
    "plants": [
        ("vines", "Vines & Ivy", r"\b(vines?|grapevines?|ivy|moss)\b"),
        ("potted", "Potted & Planters", r"\b(pots?|potted|planters?|indoor|vases?|fake)\b"),
        ("trees", "Trees & Logs", r"\b(trees?|stumps?|logs?|fallen|forest|americanlinden|carolinasilverbell|cockspurhawthorn|dogwood|easternredbud|redmaple|riverbirch|yellowwood)\b"),
        ("bushes", "Bushes & Hedges", r"\b(bush(es)?|shrubs?|hedges?)\b"),
        ("flowers", "Flowers", r"\b(flowers?|roses?|tulips?|daisy|daisies)\b"),
        ("rocks", "Rocks & Cliffs", r"\b(rocks?|boulders?|stones?|cliffs?|rockycliff|cave)\b"),
        ("water", "Ponds & Fountains", r"\b(ponds?|lake|water|fountains?)\b"),
        ("ground", "Leaves & Grass", r"\b(leaves|grass|newgrass|weeds?|rugs?|hay)\b"),
        ("garden", "Garden & Farm", r"\b(crops?|farming|farm|vegetables?|garden|gardencenter|wheelbarrow|lawnmower)\b"),
        ("other", "Plants", None),
    ],
    "street": [
        ("vehicles", "Vehicles", r"\b(motorcylce|motorcycles?|mopeds?|forklifts?|aeroplanes?|carrera|vehicles?|cars?|trucks?|pickup|bus|vans?|oldtimer|bicycles?|bikes?|boats?|ships?|planes?|airplane|dodge|taunus|volkswagen|beetle|flipped)\b"),
        ("park", "Park & Benches", r"\b(park|bench(es)?|picnic|picknic)\b"),
        ("canopies", "Tents & Awnings", r"\b(tents?|canopy|canopies|awnings?|umbrellas?)\b"),
        ("towers", "Towers & Windmills", r"\b(towers?|watertower|windmills?)\b"),
        ("traffic", "Poles & Traffic", r"\b(poles?|hydrants?|traffic|cones?|bus ?stops?|phone ?booths?)\b"),
        ("pools", "Pools", r"\b(pools?)\b"),
        ("graves", "Graves & Memorials", r"\b(graves?|gravestones?|tombstones?|cemetery|cemetary|coffins?|monuments?|cross(es)?)\b"),
        ("rail", "Rails, Bridges & Docks", r"\b(rails?|railroad|tracks|bridges?|piers?|docks?|subway)\b"),
        ("camp", "Camping", r"\b(camp|campfire|camping)\b"),
        ("other", "Outdoor Misc", None),
    ],
    "overlays": [
        ("gore", "Blood & Bodies", r"\b(blood|bloody|corpses?|body|gory|bones|torso|limbs?)\b"),
        ("rubble", "Rubble & Debris", r"\b(rubble|debris|bricks?)\b"),
        ("trash", "Trash & Litter", r"\b(trash|litter|garbage)\b"),
        ("overgrown", "Overgrowth", r"\b(overgrown|moss|vines?)\b"),
        ("cracks", "Cracks & Burns", r"\b(cracks?|cracked|damage|damaged|burnt|scorch)\b"),
        ("grime", "Grime & Stains", r"\b(grime|stains?|dirt|mud)\b"),
        ("other", "Other Overlays", None),
    ],
    "seating": [
        ("outdoor", "Garden Seating", r"\b(garden|lawn|patio|deck|picnic|park|outdoor)\b"),
        ("sofas", "Sofas", r"\b(couch(es)?|sofas?|loveseats?)\b"),
        ("armchairs", "Armchairs & Recliners", r"\b(armchairs?|recliners?|ottomans?|bean ?bags?|lazy|comfy)\b"),
        ("stools", "Stools", r"\b(stools?)\b"),
        ("benches", "Benches & Pews", r"\b(bench(es)?|pews?)\b"),
        ("chairs", "Chairs", r"\b(chairs?)\b"),
        ("other", "Other Seating", None),
    ],
    "tables": [
        ("desks", "Desks & Cubicles", r"\b(desks?|cubicles?)\b"),
        ("workbenches", "Workbenches", r"\b(workbench(es)?|work ?bench(es)?)\b"),
        ("games", "Game Tables", r"\b(pool|tennis|ping ?pong|poker|cards|billiards?|foosball)\b"),
        ("bar", "Bars", r"\b(bars?)\b"),
        ("outdoor", "Picnic & Outdoor", r"\b(picnic|picknic|patio|garden|outdoor)\b"),
        ("low", "Coffee & Side Tables", r"\b(low|coffee|side|sidetables?|end|nightstands?|bedside)\b"),
        ("tabletop", "Tabletop Items", r"\b(cloth|runner|tray|object|cartbox)\b"),
        ("other", "Dining Tables", None),
    ],
    "beds": [
        ("loft", "Loft & Bunk", r"\b(loft|bunk)\b"),
        ("kids", "Kids & Cribs", r"\b(cribs?|kids?|child|baby)\b"),
        ("camping", "Mattresses & Cots", r"\b(mattress(es)?|sleeping ?bags?|hammocks?|cots?|crafted)\b"),
        ("store", "Store Display", r"\b(store|display)\b"),
        ("other", "Beds", None),
    ],
    "storage": [
        ("wardrobes", "Wardrobes & Dressers", r"\b(wardrobes?|dressers?|drawers?|closets?|vanity)\b"),
        ("bookcases", "Bookcases", r"\b(bookcases?|bookshelf|bookshelves|books?)\b"),
        ("cabinets", "Cabinets & Lockers", r"\b(cabinets?|cupboards?|lockers?|filing|safes?)\b"),
        ("shelves", "Shelves & Racks", r"\b(shelves|shelve|shelf|shelving|racks?)\b"),
        ("boxes", "Crates & Boxes", r"\b(crates?|boxes|box|chests?|trunks?|luggage|suitcases?|bags?|baskets?|pallets?)\b"),
        ("containers", "Barrels & Bins", r"\b(barrels?|containers?|dumpsters?|bins?|drums?|mailbox(es)?)\b"),
        ("other", "Other Storage", None),
    ],
    "kitchen": [
        ("fridges", "Fridges & Freezers", r"\b(fridges?|freezers?|refrigerators?|refrigeration|coolers?|cooled)\b"),
        ("ovens", "Ovens & Stoves", r"\b(ovens?|stoves?|cookers?|grills?|bbq|fryers?|hoods?|range)\b"),
        ("sinks", "Sinks & Dishwashers", r"\b(sinks?|dishwashers?)\b"),
        ("small", "Small Appliances", r"\b(microwaves?|toasters?|kettles?|coffee|blenders?|mixers?)\b"),
        ("ware", "Kitchenware", r"\b(kitchen ?tools?|kitchenware|cutlery|plates|pots|pans|utensils?)\b"),
        ("counters", "Counters", r"\b(counters?|islands?)\b"),
        ("other", "Kitchen Misc", None),
    ],
    "bathroom": [
        ("towels", "Towels & Mats", r"\b(towels?|toilet ?paper|rugs?|mats?)\b"),
        ("toilets", "Toilets", r"\b(toilets?|urinals?|bidets?)\b"),
        ("baths", "Baths & Showers", r"\b(bathtubs?|baths?|showers?)\b"),
        ("sinks", "Sinks", r"\b(sinks?|basins?)\b"),
        ("other", "Bathroom Misc", None),
    ],
    "electronics": [
        ("tvs", "TVs & Monitors", r"\b(tvs?|televisions?|monitors?|screens?)\b"),
        ("computers", "Computers & Phones", r"\b(photocopiers?|copiers?|recorders?|electronic|computers?|laptops?|printers?|servers?|terminals?|consoles?|phones?)\b"),
        ("audio", "Radios & Audio", r"\b(radios?|speakers?|stereo|amps?|jukebox|gramophone|hifi)\b"),
        ("laundry", "Laundry & Cleaning", r"\b(washing|washers?|dryers?|vacuum|sewing)\b"),
        ("fireplaces", "Fireplaces & Heaters", r"\b(fireplaces?|heaters?|furnaces?|stoves?)\b"),
        ("utility", "Fuse Boxes & Vents", r"\b(conditioners?|rooftop|fuse|electric|vents?|air|generators?|boilers?|gas ?counter|ac|power)\b"),
        ("vending", "Vending & Machines", r"\b(vending|machines?|arcadian)\b"),
        ("other", "Other Appliances", None),
    ],
    "lighting": [
        ("neon", "Neon", r"\b(neon)\b"),
        ("outdoor", "Outdoor & Street", r"\b(street|streetlights?|outdoor|garden|porch|flood|poles?)\b"),
        ("lanterns", "Lanterns & Candles", r"\b(lanterns?|candles?|torch(es)?|candelabras?)\b"),
        ("ceiling", "Ceiling & Chandeliers", r"\b(ceiling|chandeliers?|hanging|pendant)\b"),
        ("wall", "Wall Lamps", r"\b(wall|sconces?)\b"),
        ("table", "Table & Desk Lamps", r"\b(table|desk)\b"),
        ("floor", "Floor Lamps", r"\b(floor)\b"),
        ("other", "Lights", None),
    ],
    "curtains": [
        ("blinds", "Blinds", r"\b(blinds?)\b"),
        ("long", "Long & Drapes", r"\b(long|full|victorian|drapes?|double)\b"),
        ("other", "Curtains", None),
    ],
    "rugs": [
        ("doormats", "Door Mats", r"\b(door ?mats?|mats?)\b"),
        ("hides", "Hides & Furs", r"\b(hides?|skins?|furs?)\b"),
        ("bath", "Bath Rugs", r"\b(bath|bathroom)\b"),
        ("kids", "Kids Rugs", r"\b(kids?|child)\b"),
        ("carpets", "Carpets & Runners", r"\b(carpets?|runners?)\b"),
        ("other", "Rugs", None),
    ],
    "paintings": [
        ("photos", "Photos & Pictures", r"\b(photos?|pictures?|photoframes?)\b"),
        ("portraits", "Portraits", r"\b(portraits?)\b"),
        ("landscapes", "Landscapes", r"\b(landscapes?|lakes?|mountains?|yellowstone|west|western|sea|forest|nature|hills)\b"),
        ("maps", "Maps", r"\b(maps?)\b"),
        ("street", "Street Paintings", r"\b(street|graffiti|murals?)\b"),
        ("frames", "Frames", r"\b(frames?)\b"),
        ("other", "Paintings", None),
    ],
    "decor": [
        ("church", "Church", r"\b(church|organ|lecterns?|pulpit|altar|crosses|cross|bells?)\b"),
        ("boards", "Boards & Notices", r"\b(chalk|whiteboards?|chalk ?boards?|noteboards?|noticeboards?|cork|notices)\b"),
        ("museum", "Museum & Exhibits", r"\b(taxidermy|telescopes?|tel|showcase|pedest(r)?als?|museum|exhibits?|skeletons?|dippy|diorama|waxworks?|dinosaur|rex|triceratops|models?)\b"),
        ("statues", "Statues", r"\b(statues?|sculptures?|busts?)\b"),
        ("holiday", "Holiday & Spooky", r"\b(paper ?chains?|christmas|xmas|halloween|easter|candycane|pumpkins?|ghosts?|spiders?)\b"),
        ("toys", "Toys & Plushies", r"\b(toys?|plush(ies)?|dolls?|teddy)\b"),
        ("instruments", "Instruments", r"\b(instruments?|pianos?|guitars?|amps?)\b"),
        ("clocks", "Clocks & Mirrors", r"\b(clocks?|mirrors?)\b"),
        ("books", "Books", r"\b(books?)\b"),
        ("ornaments", "Vases & Ornaments", r"\b(gnomes?|vases?|ornaments?|figurines?|trophy|trophies|candles?|globes?)\b"),
        ("wall", "Wall Deco", r"\b(wall|walldeco|art)\b"),
        ("other", "Clutter & Other", None),
    ],
    "signs": [
        ("graffiti", "Graffiti & Street Art", r"\b(graffiti|street ?art|streetart|murals?)\b"),
        ("ads", "Ads & Billboards", r"\b(ads|advertising|adverts?|advertisement|billboards?)\b"),
        ("posters", "Posters", r"\b(posters?)\b"),
        ("flags", "Flags & Banners", r"\b(flags?|banners?)\b"),
        ("numbers", "Numbers & Letters", r"\b(apartment|numbers?|letters?|symbols?|name ?plates?|nameplate)\b"),
        ("road", "Road & Warning", r"\b(road|traffic|arrow|stop|alerts?|warning|county|contruction|construction)\b"),
        ("neon", "Neon Signs", r"\b(neon)\b"),
        ("other", "Business Signs", None),
    ],
    "fun": [
        ("arcade", "Arcade & Pinball", r"\b(arcade|pinball|claw|machines?)\b"),
        ("casino", "Casino", r"\b(casino|poker|slots?|roulette)\b"),
        ("playground", "Playground", r"\b(playground|swing ?sets?|swingset|slides?|sandbox|bouncy|seesaw)\b"),
        ("rides", "Rides", r"\b(carousel|ferris|coaster|rides?|theme ?park)\b"),
        ("sports", "Sports & Gym", r"\b(gym|sports?|goals?|mattresses|bowling|basketball|tennis|ball)\b"),
        ("spooky", "Spooky", r"\b(ghost|skulls?|spiders?|cocoon|halloween)\b"),
        ("music", "Jukeboxes", r"\b(jukebox|gramophone)\b"),
        ("other", "Other Fun", None),
    ],
    "industrial": [
        ("pipes", "Pipes & Vents", r"\b(pipes?|ducts?|vents?|airflow|air ?condition)\b"),
        ("military", "Military & Quarantine", r"\b(military|sandbags?|ammo|bullet|casings|quarantine|bunker|martial)\b"),
        ("tanks", "Tanks, Drums & Pumps", r"\b(tanks?|drums?|bottles?|barrels?|fuel|gas|gasoline|pumps?)\b"),
        ("construction", "Construction", r"\b(construction|scaffold(ing)?|sawhorse|cones?|tarps?|tarpaulins?|cranes?)\b"),
        ("tools", "Tools & Workshop", r"\b(tools?|pegboard|welding|tool ?station|workshop)\b"),
        ("junk", "Junk & Scrap", r"\b(toppled|overgrown|junk|junkpiles?|scrap|broken|trash|tyres?|tires?)\b"),
        ("machinery", "Machinery", r"\b(machinery|power ?station|generators?|factory|industrial|industry|production)\b"),
        ("other", "Other Industrial", None),
    ],
    "animals": [
        ("horses", "Horses", r"\b(horses?|foals?|mustang|appaloosa|thoroughbred)\b"),
        ("farm", "Farm Animals", r"\b(cows?|pigs?|sheep|chickens?|goats?)\b"),
        ("pets", "Pets", r"\b(dogs?|cats?|rabbits?)\b"),
        ("other", "Other Animals", None),
    ],
    "medical": [
        ("beds", "Beds & Stretchers", r"\b(beds?|stretchers?|gurney|wheelchairs?)\b"),
        ("stands", "IV Stands & Blood Bags", r"\b(iv|stands?|blood ?bags?|bloodbag|drip)\b"),
        ("equipment", "Equipment & Workstations", r"\b(dentist|workstations?|x ?ray|monitors?|machines?|defibrillators?|scanners?)\b"),
        ("other", "Medical Misc", None),
    ],
    "crafting": [
        ("metal", "Forges, Anvils & Ore", r"\b(forges?|anvils?|quench|smelt\w*|ores?|ironore\w*|copperore\w*|charcoal|kilns?|furnace)\b"),
        ("textile", "Looms & Spinning", r"\b(looms?|spinning|heckle|ripple|combs?|flax)\b"),
        ("pottery", "Pottery", r"\b(pottery|clay)\b"),
        ("carpentry", "Carpentry & Built Pieces", r"\b(carpentry|constructedobjects|crafted|logs?|planks?)\b"),
        ("inventions", "Inventions & Stations", r"\b(inventions?|stations?|stationwork|press)\b"),
        ("other", "Crafting Misc", None),
    ],
    "other": [("other", "Misc", None)],
}
SUBS = {k: [(sid, label, re.compile(rx) if rx else None) for sid, label, rx in v] for k, v in SUBS.items()}


SHOW_LAST = {"ruins", "broken", "raised", "vehicle", "tents"}
MELOS_PREFIX = re.compile(r"\b(melos )?tiles (?=\w)")


def sub_for(cid, sheet, tile):
    """Index (within SUBS[cid]) of the tile's subcategory."""
    subs = SUBS[cid]
    sheet = MELOS_PREFIX.sub("", sheet)  # "melos tiles walls brick" is not a tiled wall
    for text in (tile, sheet):
        if not text:
            continue
        for k, (_sid, _label, rx) in enumerate(subs):
            if rx is not None and rx.search(text):
                return k
    return len(subs) - 1


# Walls and floors go in the rooms their material suits (a room named by the sheet wins, as for furniture).
ROOM_GROUP_HOME_INDOOR = {"living", "bedroom", "kids", "kitchen", "dining", "bathroom", "office"}
HOME_INDOOR = ["living", "bedroom", "kids", "dining", "office"]  # kitchens and bathrooms get the tiled ones
SUB_ROOMS = {
    "walls": {"trim": ["living", "bedroom", "dining", "office"], "pillars": ["living", "dining", "public"],
              "tiled": ["bathroom", "kitchen"], "wallpaper": ["living", "bedroom", "kids", "dining", "office"],
              "wood": ["living", "bedroom", "office", "garage"], "brick": ["living", "dining", "garage", "shop"],
              "metal": ["garage", "industrial", "military"], "tents": ["garden"], "other": HOME_INDOOR},
    "floors": {"carpet": ["living", "bedroom", "kids", "office"], "wood": ["living", "bedroom", "kids", "dining", "office"],
               "marble": ["bathroom", "living", "dining", "shop", "public"],
               "tiles": ["bathroom", "kitchen", "shop", "restaurant", "medical"],
               "concrete": ["garage", "industrial", "military"], "street": ["garden"], "natural": ["garden"],
               "other": HOME_INDOOR},
}

ROOM_DEFAULTS = {k: [(re.compile(rx) if rx else None, rooms) for rx, rooms in v] for k, v in ROOM_DEFAULTS.items()}
VIEW = {t[0]: t[2] for t in TYPES}
VIEW[OTHER[0]] = OTHER[2]


def words(s):
    """'melos_tiles_furniture_seating_01' -> 'melos tiles furniture seating'"""
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s or "")
    s = re.sub(r"[_\-./&]+|\d+", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def first_rule(text):
    for cid in ORDER:
        if RX[cid].search(text):
            return cid
    return None


STOREFRONT = re.compile(r"\b(location|theatre|phoenix|gas2go|fossoil|spiffos|pizzawhirled|zippee|greenes|pileocrepe|seahorse|"
                        r"bargnclothes|genericsigns|sunstarmotel|motel|mall|bank|diner|pitstop|bookies|honeywood|puk|store|shop)\b")


def classify(sheet, tile, props, bbox=None):
    """sheet, tile: lower-cased word strings. Returns a type id."""
    if SHEET_STRUCTURAL[0][1].search(sheet):
        return "overlays"
    if tile:
        cid = first_rule(tile)
        if cid:
            if cid in ("kitchen", "storage") and "bathroom" in sheet:  # a sink in a bathroom sheet
                return "bathroom"
            return cid
    for cid, ps in PROPS_FIRST:
        if any(p in props for p in ps):
            return cid
    for cid, rx in SHEET_STRUCTURAL[1:]:
        if rx.search(sheet):
            return cid
    for cid, ps in PROPS_LATER:
        if any(p in props for p in ps):
            return cid
    cid = first_rule(sheet)
    if cid:
        return cid
    # Unnamed pieces of storefront / venue sheets: wall-mounted or flat ones are their signs and lettering.
    if bbox and STOREFRONT.search(sheet):
        _x, y, _w, hgt = bbox
        if y + hgt < 176 or hgt <= 40:
            return "signs"
    return OTHER[0]


def context_room(sheet, tile):
    """A room named by the tile, else by its sheet ("bathroom", "restaurant"...), or None."""
    for text in (tile, sheet):
        if not text:
            continue
        for rid, rx in ROOM_CONTEXT:
            if rx.search(text):
                return rid
    return None


def rooms_for(cid, sheet, tile, sub=0):
    """Bitmask of rooms a tile of type cid belongs in. Structural pieces other than walls/floors get none."""
    if cid in SUB_ROOMS:
        rooms = SUB_ROOMS[cid].get(SUBS[cid][sub][0])
        if not rooms:
            return 0  # ruins, broken floors, raised platforms... no room for them
        ctx = context_room(sheet, tile)
        if ctx in ROOM_GROUP_HOME_INDOOR:  # "bathroom" tiles also suit a kitchen
            return RBIT[ctx] | sum(RBIT[r] for r in rooms)
        return RBIT[ctx] if ctx else sum(RBIT[r] for r in rooms)
    if cid not in ROOM_DEFAULTS:
        return 0
    ctx = context_room(sheet, tile)
    if ctx:
        return RBIT[ctx]
    both = f"{tile} {sheet}"
    for rx, rooms in ROOM_DEFAULTS[cid]:
        if rx is None or rx.search(both):
            return sum(RBIT[r] for r in rooms)  # 0 when the list is empty
    return RBIT["unsorted"]


def main():
    cat = json.load(open(CATALOG))
    ids = ORDER + [OTHER[0]]
    labels = {t[0]: t[1] for t in TYPES}
    labels[OTHER[0]] = OTHER[1]
    counts, rcounts, ucounts = Counter(), Counter(), Counter()
    # Display order: the usual subcategories, the catch-all, then the damaged/odd ones (matched first, shown last).
    sub_at, sub_list = {}, []
    for cid in ids:
        subs = SUBS[cid]
        last = len(subs) - 1
        order = [k for k in range(last) if subs[k][0] not in SHOW_LAST] + [last] + [k for k in range(last) if subs[k][0] in SHOW_LAST]
        for k in order:
            sub_at[(cid, k)] = len(sub_list)
            sub_list.append((cid, subs[k][0], subs[k][1]))
    usamples = defaultdict(Counter)
    samples = defaultdict(Counter)
    rsamples = defaultdict(Counter)
    for mod in cat["mods"]:
        for sh in mod["sheets"]:
            sheet = words(sh["name"])
            for t in sh["tiles"]:
                props = t.get("p") or {}
                tile = words(" ".join(filter(None, [props.get("CustomName"), props.get("GroupName")])))
                cid = classify(sheet, tile, props, t.get("b"))
                sub = sub_for(cid, sheet, tile)
                rmask = rooms_for(cid, sheet, tile, sub)
                t["c"] = ids.index(cid)
                t["u"] = sub_at[(cid, sub)]
                if rmask:
                    t["r"] = rmask
                else:
                    t.pop("r", None)
                counts[cid] += 1
                ucounts[t["u"]] += 1
                usamples[t["u"]][sh["name"]] += 1
                samples[cid][sh["name"]] += 1
                for rid, bit in RBIT.items():
                    if rmask & bit:
                        rcounts[rid] += 1
                        rsamples[rid][f"{sh['name']}:{labels[cid]}"] += 1
    cat["categories"] = [{"id": i, "label": labels[i], "view": VIEW[i], "count": counts[i]} for i in ids]
    cat["subs"] = [{"id": sid, "type": ids.index(cid), "label": label, "count": ucounts[k]} for k, (cid, sid, label) in enumerate(sub_list)]
    cat["rooms"] = [{"id": rid, "label": label, "group": group, "count": rcounts[rid]} for rid, label, group in ROOMS]
    with open(CATALOG, "w") as f:
        json.dump(cat, f, separators=(",", ":"))
    print("TYPES")
    for i in ids:
        print(f"  [{VIEW[i]:5s}] {labels[i]:26s} {counts[i]:7d}")
    print("ROOMS")
    for rid, label, group in ROOMS:
        print(f"  [{group:4s}] {label:26s} {rcounts[rid]:7d}")
    print("SUBS")
    for k, (cid, sid, label) in enumerate(sub_list):
        print(f"  {labels[cid][:14]:14s} {label:26s} {ucounts[k]:7d}")
    if "--subs" in sys.argv:
        for k, (cid, sid, label) in enumerate(sub_list):
            print(f"\n## {labels[cid]} / {label}:", ", ".join(f"{n}({v})" for n, v in usamples[k].most_common(14)))
    if "--report" in sys.argv:
        for i in ids:
            print("\n## type:", labels[i])
            print("  ", ", ".join(f"{k}({v})" for k, v in samples[i].most_common(25)))
        for rid, label, _g in ROOMS:
            print("\n## room:", label)
            print("  ", ", ".join(f"{k}({v})" for k, v in rsamples[rid].most_common(25)))


if __name__ == "__main__":
    main()
