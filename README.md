# Brushtoolie

A local tile gallery for the Project Zomboid (Build 42) mods in the server's Workshop collection
([3476386799](https://steamcommunity.com/sharedfiles/filedetails/?id=3476386799)). Browse and search every
modded tile, plus the base game's own (vanilla) tiles, and star your favorites.

## Use it

```sh
./start.sh
```

Opens http://127.0.0.1:8642.

The left sidebar is the catalog panel, like the Sims' build/buy panel: a small house or floor plan to click, and a grid of icons under it. The tiles fill the rest of the screen.

- **Build tab** (like The Sims' Build mode): every tile, sorted by what it is. Pick a piece from the house picture or the icons (walls, floors, doors, windows, roofs, stairs, fences, plants, street, grime), or a furnishing by function (seating, tables, beds, storage, kitchen, lighting…).
- **Rooms tab** (like Buy mode by room): every tile, sorted by where it goes. Pick a room from the floor plan or the icons. Home rooms are living, bedroom, kids, kitchen, dining, bathroom, office, garage, garden and Structure & Exterior (doors, windows, roofs, stairs and fences, which fit any room; click the plan's outer walls). Community lots are shops, bars, medical, public, fun, industrial and police/military. Under **Styles**, **Cyberpunk** gathers the tiles that fit a neon / high-tech look (furniture too), picked by eye from every item in the catalog: neon signs and lights, arcade and pinball machines, computers, servers and screens, sci-fi and lab gear (the whole Subzero lab), black / chrome / glass furniture, club floors and lights, vivid graffiti, synthwave and space art. The room's categories (Walls, Floors, Seating, Storage, Lighting…) show as tabs above the tiles. Rooms include the walls and floors that suit them: tiled ones in the bathroom and kitchen, wallpaper and wood in bedrooms and living rooms, concrete in the garage, paving and grass in the garden.
- **Subcategories**: once a category is picked, a row of tabs above the tiles splits it further, e.g. Floors → Wood, Marble & Stone, Tiles & Linoleum, Concrete, Paving & Roads, Dirt/Grass/Water…; Walls → Trim & Moulding, Tiled, Wallpaper & Painted, Wood, Brick & Stone, Concrete & Metal, Ruins…; Seating → Sofas, Armchairs, Chairs, Stools…
- **Color**: the swatch row above the tiles (red, orange, yellow, green, blue, purple, pink, brown, beige, white, grey, black) narrows whatever you're looking at to tiles with that color. It works with rooms, types and search, and you can also type a color into the search, e.g. `red couch`.
- **Mods** button (top bar): a checklist of the collection's tile mods. Untick a mod to hide its tiles everywhere, e.g. if the server doesn't run it. "Project Zomboid (vanilla)" is in the list too, if you only want modded tiles. Remembered in your browser.
- **Show whole sheet** (in a tile's details) shows every tile from that sheet; clear it with the × on its chip.
- **Search** matches sprite name, sheet name, the tile's in-game name (`CustomName`/`GroupName`) and mod title. Every word must match, e.g. `blue couch`. Press `/` to jump to search.
- **Click a tile** to see it large, copy its sprite name (what admins type into the brush tool), see its properties, and see the other facings/parts of the same object.
- **Favorites** (★ button, top right): click a tile, then **Add to favorites**. Starred tiles get a ★ in the gallery. In the Favorites panel you can add a note to each one, then **Copy list** or **Copy tile names** to paste them anywhere, e.g. to an admin on Discord. Saved in your browser.
- **One item per object**: the parts and rotations of one thing show as a single catalog item, drawn whole (both halves of a couch, the corner of a wall) with a stack behind it and its piece count. Items run on as one grid under each category heading, whatever mod pack they come from; the sheet and mod pack show once you open one. Click it to open it up: an object shows each of its facings and then every piece; a wall pattern shows the full wall, then its walls & corners, window frames, door frames and other pieces in that texture. The same pattern in another color is its own item; when there are others, a **Colors** row at the top of an opened item switches between them. **‹ Back** (or Esc) returns to the list. **Show whole sheet** still lists every tile one by one.
- **Pieced together**: murals, wide windows, rugs, floor patterns, long shop signs, billboards, double doors and gates,
  graffiti and other things a mod cut into one tile per square show as one item drawn
  whole ("pieced together, 8 wide × 4 high"). Open it to see the full picture large on a W and an N wall, then every
  piece. Click the big picture to place it whole in a room (it opens the planner if needed); while designing, clicking
  the item paints the whole picture (**R** swaps between its W- and N-wall versions, **T** goes back
  to single pieces).
- **Design a room** (top bar): an isometric room planner in the middle, with the catalog in a panel on its right, drawn the way the game draws tiles. Drag the bars between the sidebar, the room and the catalog to resize them (double-click a bar to reset). Click a tile in the catalog to pick it as your brush (clicking a grouped item also opens it up to show its rotations) (Shift-click still opens its details, and a tile's details have **Place in a room**), then click the grid to place it. Dragging paints floors and walls, big objects (beds, cars, counters) go down with all their squares, **R** rotates to the object's other facings (and swaps a wall between its two sides), **T** steps through the item's other pieces that aren't turns of it (a wall pattern's wall, corner, window frame, door frame…; Shift+R / Shift+T go back), right-click or **E** erases (a big object goes as a whole), **Alt**-click picks up what's under the mouse, **Ctrl/⌘+Z** undoes. Scroll to zoom, Space- or middle-drag to pan. **Copy tile names** lists every tile in the room; **Save picture** downloads it as a PNG. The room is saved in your browser.
- Links like `http://127.0.0.1:8642/#t=d_furniture_couches_01_1` open a specific tile.

## Update after mods change

Steam has to have the mods downloaded (it does once you've joined the server). Then:

```sh
tools/fetch_collection.sh            # refresh the collection's mod list from Steam
.venv/bin/python -I tools/extract.py # rebuild data/atlas + data/catalog.json (~12 min, includes categorize, bounds, colors, group, assemble, pieces, puzzle and themes)
```

Tweaking categories only (seconds, no re-extraction): edit the rules in `tools/categorize.py`, then
`.venv/bin/python -I tools/categorize.py --report` and reload the page. `--report` lists which sheets landed in each category.

Before committing a change to `app.js`, `catalog-art.js` or `styles.css`, run `.venv/bin/python -I tools/stamp.py`.
It stamps their links in `index.html` with a version, so people get the new code right away instead of a cached copy
(GitHub Pages lets browsers keep files for 10 minutes; the tile catalog is always re-checked).

First-time setup for the extractor: `python3 -m venv .venv && .venv/bin/pip install pillow`.

## How it works

- `tools/modfiles.py` finds each mod's Build 42 files (`common/` + the highest `42.x` folder) in
  `~/Library/Application Support/Steam/steamapps/workshop/content/108600/`, and the base game's world tiles
  (`Tiles2x`, `Tiles2x.floor`, `Overlays2x`, the Jumbo Trees packs, and `media/tile_definitions/*.tiles`) in the
  Steam game folder. Vanilla is read after the mods, so a mod that re-skins a vanilla sprite wins, as on the server.
- `tools/pzformats.py` reads the game's `.pack` texture packs and `.tiles` tile definitions.
- `tools/extract.py` cuts every sprite out, packs each tile sheet into one WebP thumbnail atlas
  (96×192 cells), and writes `data/catalog.json` with sprite names and their useful properties.
  A sprite that appears in several mods (e.g. Diederik's Tile Palooza, which is also bundled in
  Community Tile Pack and Project Arcade) is listed once, under the first mod in the collection that has it.
- `tools/categorize.py` gives each tile a type (Build piece or furnishing function) from its in-game name, its
  properties (door, window, wall, floor, bed, container…) and its sheet name. It also gives a subcategory within
  that type (`SUBS`) and the rooms the tile fits in. A room comes from the tile or sheet name ("bathroom",
  "restaurant"), otherwise from a default per type (sofa → Living Room, desk → Office). Walls and floors get
  rooms from their material (`SUB_ROOMS`). A tile can be in several rooms. These are keyword rules, so a few
  tiles will land in odd places. `--subs` lists which sheets landed in each subcategory.
- `tools/bounds.py` measures the visible pixels of every tile, so the gallery can show square thumbnails cropped to
  the sprite (game sprites sit on a tall 1:2 canvas that is mostly empty). The tile's detail panel still shows the
  full canvas.
- `tools/categorize.py` also has two catch-up rules for tiles with no in-game name: unnamed wall-mounted or flat
  pieces of storefront/venue sheets count as Signs, and new types Medical and Crafting & Workstations take the
  hospital gear and player-crafted stations. What's still left (about 2,600 unnamed props from mixed sheets) is Misc.
- `tools/colors.py` sorts every tile's visible pixels into 12 color buckets and tags the tile with each color that
  covers at least a fifth of it (plus its main one), for the color filter.
- `tools/group.py` gives the tiles that are one thing a shared group number: the same in-game name in a sheet
  (split into color variants where a facing/part repeats or the colors differ), and the walls, corners and window/door
  frames of a wall sheet that share a texture (W/N faces paired up, then clustered by color in CIELAB and by roughness). What's left is paired with its
  W/N twin (the props say so, or the next few tiles hold its mirror image: paintings, posters, fences, windows), and in
  material and multi-piece categories (floors, roofs, overlays, trim, fences, signs, lighting, street…) pieces of the
  same texture anywhere in the sheet join up, as do look-alike neighbours (not for floors, where neighbours are
  usually different woods or tiles). The gallery shows each group as one item, drawn from its biggest piece. Groups never mix colors; groups in a mod
  with the same shapes in different colors get a shared color family number (`v`), which links them.
- `favicon.svg` is the tab icon (the logo, dark on solid gold, with bolder lines); `sh tools/favicons.sh` renders `favicon.ico` (with a filled
  16px version from `tools/favicon-16.svg`) and `apple-touch-icon.png` from it using headless Chrome.
- `tools/assemble.py` pieces tiles that are parts of one bigger picture back together: wall murals cut into strips
  (the Melos Soviet mosaics, billboards), wide windows and doors, and floor patterns (rugs, borders, holes, floor
  art). It reads a thin band of color along each tile's edges and links two tiles when one's edge runs on into the
  other's, clearly better than anything else and better than the tile fits itself (so plain repeating textures stay
  apart). Each tile's place goes in `a` = [dx, dy, level]; the gallery draws the whole picture as one item and the
  room planner paints it whole.
  Rug and floor overlay pieces (which don't fill the whole square) join too, but only along edges that run on the
  square's own edge, so two rugs' borders can't chain end to end; a rug comes out as a whole rectangle.
  A rug's squares share its name (GroupName + CustomName), so those are laid out together like a jigsaw: border
  edges face out, cut edges meet matching cuts, every square gets used and nothing has a hole (a square none of its
  own pieces fits may borrow another rug piece of the sheet that fits all round). In `tools/pieces.py` two tiles with
  different names are never joined. Set `BT_CATALOG` to build into another copy of the catalog.
  Animal hides have ragged outlines, so their cut edges are found instead as the straight runs of fur along a
  square's edge line. A hide's squares are numbered one after another (a foal 2 x 2, a horse 3 x 3); each such run
  is laid out like a jigsaw until every cut edge meets a matching cut (patchy coats compare each spot with its
  nearest match a pixel or two along). Only a whole hide is taken; anything less keeps the edge-matching result.
- The gallery grid draws each thumbnail into a small canvas of its own, cut from its sheet's atlas decoded off the
  main thread, with only a few atlases kept decoded at once. Unfiltered, one screen mixes ~100 sheets; as CSS
  backgrounds that kept ~800 MB of atlases decoded and scrolling stuttered. Big drawings (an open item) still use
  the atlas directly.
- `tools/pieces.py` pieces together objects and signs cut into one sprite per square (shop signs, billboards, big
  graffiti, double doors and gates, big machines). Two tiles near each other in a sheet are neighbours when one, set
  one square over or one storey up, carries on where the other stops: their outlines meet along an unbroken straight
  cut with matching colors, and neither fits a copy of itself that way (counters, fences and trims are made to
  repeat). Places go in `a` = [dx, dy, level, version]; pieces of an object with several facings keep their group, so
  **R** turns the whole object. A sign on a W wall only carries on along that wall (and the same for N), so signs
  don't get joined round a corner. A sign piece cut off right at its square's edge (the next piece along a W wall,
  or half-square signs sticking out of a wall) meets the next one just outside the square, so those seams are looked
  at from both pieces' sides; such joins only add on to what's already there. Letters with a gap between them never
  touch across the cut, so a sign tile also takes the next tile in its sheet row as the rest of the word when that one
  hangs on the same wall in the reading direction, at the same height, in the same colors and at most a few pixels
  (`LETTER_GAP`) further on; these come last and never take anything from the other joins.
- `tools/puzzle.py` puts big structures back together whole (a rollercoaster, airliner parts, factory chimneys and
  silos, cranes, a shop sign in big block letters): sheets where a mod cut one big picture into columns half a square
  wide and a storey tall. Each tile goes on the screen lattice the game draws squares on (48 px across, 24 px down),
  so pieces can meet anywhere, not just one square over. Two tiles fit when they meet along a straight cut (upright or
  an iso diagonal) and everything that reaches the cut on one side carries on across it on the other, at the same
  height and in the same colors; a fit only counts when it's clearly the best thing for both tiles to have there, and
  clusters join biggest agreement first, only when they then fit everywhere they meet and nothing lands on anything
  else. What `pieces.py` joined is where it starts. It only runs on the sheets named `puzzle <sheet>` in
  `assembly_fixes.txt`.
- `tools/assembly_fixes.txt` holds corrections from looking at every pieced-together result by eye: `reject <sprite>`
  leaves whatever got joined with that tile in pieces, and `grow <sprite>` marks a rug, sign or object that came out
  with pieces missing, so `assemble.py` / `pieces.py` keep looking past its usual size for squares that fit on, until
  nothing more does. `noedge <sprite>` stops just the joins across a square's edge for that tile, `norow <sprite>` just the
  next-letters ones. `puzzle <sheet>` names a structure sheet for `puzzle.py`, `nopuz <sprite>` leaves a tile out of
  it, and `place <sprite>@dx,dy,level ...` puts a group together by hand (one per line), for kits whose pieces are
  made to repeat or whose picture alone can't say where they go (the ferris wheel, chimney stacks, airliner tail fins,
  junkyard car stacks); a placed tile wins over `nopuz` and is left out of the puzzle. The scripts read it.
- `tools/themes.py` builds the style collections under Rooms › Styles (just Cyberpunk for now, room bit 17) from
  `tools/cyberpunk.txt`, a list of sprite names picked by looking at every item in the catalog (plus every
  `subzero_*` sheet). Tiles pieced together with a picked one come along. To change the collection, edit the list and
  run `.venv/bin/python -I tools/themes.py`.
- `catalog-art.js` has the icons and the house / floor-plan pickers (inline SVG; the floor plan has a compact sidebar mode).
- `index.html` / `app.js` / `styles.css` are a plain static site, no build step.
