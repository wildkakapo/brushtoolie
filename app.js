/* Brushtoolie — browse Project Zomboid mod tiles Sims-style (Build / Rooms) and keep a list of favorites. */
(() => {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const h = (tag, attrs = {}, ...kids) => {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === "class") el.className = v;
      else if (k === "style") el.style.cssText = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : String(kid));
    return el;
  };
  // Google Apps Script web app that adds "To fix" reports to the team sheet (see tools/report_sheet.gs)
  const REPORT_URL = "";
  const store = {
    get(k, d) { try { const v = localStorage.getItem("btl:" + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem("btl:" + k, JSON.stringify(v)); } catch { /* private mode */ } },
  };
  const Art = window.CatalogArt;
  const icon = Art.icon;
  const fmt = (n) => n.toLocaleString();
  // Steam Workshop page of a mod (the base game has none)
  const modUrl = (mod) => (mod.id === "vanilla" ? null : `https://steamcommunity.com/sharedfiles/filedetails/?id=${mod.id}`);

  // Both views hold every tile, like the Sims 3 catalog: Build sorts it by what a piece is (structure first,
  // then furnishings by function); Rooms sorts it by where it goes (walls & floors, furnishings, then structure).
  const BUILD_ORDER = ["walls", "floors", "doors", "windows", "roofs", "stairs", "fences", "plants", "street", "vehicles", "overlays"];
  const BUY_ORDER = ["seating", "tables", "beds", "storage", "kitchen", "bathroom", "electronics", "lighting", "curtains",
    "rugs", "paintings", "decor", "signs", "shopfit", "fun", "medical", "industrial", "military", "crafting", "clutter", "animals"];
  const ALL_ORDER = [...BUILD_ORDER, ...BUY_ORDER, "other"];
  const ROOMS_ORDER = ["walls", "floors", ...BUY_ORDER, "plants", "doors", "windows", "stairs", "roofs", "fences", "street", "vehicles", "overlays", "other"];
  const VIEWS = { build: "Build", rooms: "Rooms" };
  const orderFor = (view) => (view === "build" ? ALL_ORDER : ROOMS_ORDER);
  // "Police, Military & Bunker" -> "Police": short names for the icon grid (full name in the tooltip)
  const short = (label) => label.split(/ & |, /)[0].replace(/ Room$/, "");

  // ---------- data ----------
  let CAT, COLS, TYPE_IDX, ROOM_IDX, SUBS_OF, HIDDEN_SUB = new Set();
  const TILES = [];          // flat: {name, m, s, pos, p, c, u, r, hay}
  const BY_NAME = new Map(); // sprite name -> tile index
  const SHEETS = [];         // flat: {m, name, file, rows, tiles:[tileIdx]}
  const GROUPS = new Map();  // group number -> tile indexes: one object (all its parts and facings) or one wall pattern
  const FAMILIES = new Map(); // family number -> group numbers: the same pattern / object in other colors
  const FAMILY_OF = new Map(); // group number -> family number
  const LIGHT = new Map();   // tile index -> [r, g, b, radius]: it gives off light (data/lights.json)
  const LIT = new Map();     // tile index -> tile index of its lit version (a "_on" sheet)
  const SPOT = new Map();    // tile index -> [x, y]: where in its atlas cell the light comes from (bulb, shade, tube)
  // the mods give light colors dim (they're added onto the world); at full strength, keeping the hue
  const bright = ([r, g, b]) => { const f = 255 / Math.max(r, g, b, 1); return [r, g, b].map((v) => Math.round(v * f)); };
  // what color a light glows: a tile with lit art glows the color of that art (some mods give a cyan tube a red light);
  // a lamp without, the color of its light
  const glow = (i, lt) => {
    const sp = SPOT.get(i), rad = lt ? lt[3] : 1;
    if (sp && (LIT.has(i) || !lt)) return [...sp.slice(2), rad];
    return lt ? [...bright(lt), rad] : [255, 236, 200, 1];
  };
  let night = false;         // night mode: dark tiles, lights on

  // ---------- state ----------
  const state = {
    view: store.get("view", "build"), // build | rooms
    room: null,      // room index           } a room holds types,
    type: null,      // type (category) index } a type holds subcategories
    sub: null,       // subcategory index     }
    color: null,     // color index (cuts across the rest)
    style: null,     // style index (cuts across the rest too)
    sheet: null,     // sheet index: "show whole sheet" (ignores the other filters)
    group: null,     // group number: one object / wall pattern opened up to show every piece
    hidden: new Set(store.get("hiddenMods", [])), // mod keys unticked in the Mods checklist
    query: "",
    selected: null,
    brush: null,     // tile index the room planner paints with
    req: store.get("req", []),
    fix: store.get("fix", []),  // things marked as broken: {names, label, sheet, note}
    who: store.get("who", ""),
  };
  if (!VIEWS[state.view]) state.view = "build";  // e.g. the old "mods" view

  const main = $("#main"), sectionsEl = $("#sections");
  let observer;

  async function load() {
    const res = await fetch("data/catalog.json", { cache: "no-cache" }); // revalidate: GitHub Pages caches 10 min
    if (!res.ok) throw new Error("data/catalog.json not found — run tools/extract.py first");
    CAT = await res.json();
    COLS = CAT.cols;
    if (!CAT.categories || !CAT.rooms || !CAT.subs) throw new Error("catalog has no categories — run tools/categorize.py");
    CAT.mods.sort((a, b) => b.count - a.count); // big tile packs first
    CAT.mods.forEach((mod) => (mod.key = `${mod.id}/${mod.modDir}`));
    TYPE_IDX = Object.fromEntries(CAT.categories.map((c, i) => [c.id, i]));
    ROOM_IDX = Object.fromEntries(CAT.rooms.map((r, i) => [r.id, i]));
    CAT.colors = CAT.colors || [];
    CAT.styles = CAT.styles || [];
    CAT.names = CAT.names || [];
    // Doors, windows, roofs etc. belong to no particular room: file them under the house itself, so the Rooms
    // view holds every tile too.
    const STRUCT = CAT.rooms.push({ id: "structure", label: "Structure & Exterior", group: "home" }) - 1;
    ROOM_IDX.structure = STRUCT;
    SUBS_OF = CAT.categories.map(() => []);
    CAT.subs.forEach((s, k) => SUBS_OF[s.type].push(k));
    // blank tiles, the mods' "placeholder, not used" fillers and mapping helpers (depth masks, notes): only in the whole-sheet view
    HIDDEN_SUB = new Set(CAT.subs.map((s, k) => (CAT.categories[s.type].id === "other" && ["empty", "placeholder", "markers"].includes(s.id) ? k : -1)).filter((k) => k >= 0));
    CAT.mods.forEach((mod, m) => {
      mod.sheetIdx = [];
      mod.sheets.forEach((sh) => {
        const sIdx = SHEETS.length;
        const entry = { m, name: sh.name, file: sh.file, rows: sh.rows, tiles: [] };
        sh.tiles.forEach((t, pos) => {
          const name = sh.name === "" ? String(t.i) : `${sh.name}_${t.i}`;
          const p = t.p || null;
          const k = t.k || 0;
          const c = t.c || 0, r = t.r || 1 << STRUCT, u = t.u == null ? SUBS_OF[c][SUBS_OF[c].length - 1] : t.u;
          const roomLabels = CAT.rooms.filter((_, k) => r & (1 << k)).map((x) => x.label);
          const colorLabels = CAT.colors.filter((_, j) => k & (1 << j)).map((x) => x.label);
          const y = t.y || 0, nm = t.n != null ? CAT.names[t.n] : null;
          const styleLabels = CAT.styles.filter((_, j) => y & (1 << j)).map((x) => x.label);
          const hay = [nm, name, p && p.CustomName, p && p.GroupName, mod.title, CAT.categories[c].label, CAT.subs[u].label, ...roomLabels, ...styleLabels, ...colorLabels]
            .filter(Boolean).join(" ").toLowerCase();
          const idx = TILES.push({ name, m, s: sIdx, pos, p, c, u, r, k, y, nm, b: t.b, g: t.g || 0, a: t.a || null, hay }) - 1;
          entry.tiles.push(idx);
          BY_NAME.set(name, idx);
          if (t.g) { const gm = GROUPS.get(t.g); gm ? gm.push(idx) : GROUPS.set(t.g, [idx]); }
          if (t.v && t.g && !FAMILY_OF.has(t.g)) {
            FAMILY_OF.set(t.g, t.v);
            const fm = FAMILIES.get(t.v); fm ? fm.push(t.g) : FAMILIES.set(t.v, [t.g]);
          }
        });
        SHEETS.push(entry);
        mod.sheetIdx.push(sIdx);
      });
    });
    $("#stats").textContent = `${fmt(TILES.length)} tiles · ${fmt(SHEETS.length)} sheets · ${CAT.mods.length} mods`;
  }

  const hasRoom = (t, room) => (t.r & (1 << room)) !== 0;
  const typeRank = (c) => { const i = orderFor(state.view).indexOf(CAT.categories[c].id); return i < 0 ? 999 : i; };

  // ---------- filtering ----------
  // Does tile t pass the current filters? The levels nest room > type > sub; ignore = "room" | "type" | "sub"
  // drops that level and the ones under it (for the counts shown on that level's buttons). ignore = "color"
  // drops only the color filter, which cuts across everything.
  function makeFilter(ignore) {
    const terms = state.query.toLowerCase().split(/\s+/).filter(Boolean);
    const { sheet } = state;
    if (sheet != null) return (t) => t.s === sheet;
    const room = ignore === "room" ? null : state.room;
    const type = ignore === "room" || ignore === "type" ? null : state.type;
    const sub = ignore && ignore !== "color" ? null : state.sub;
    const color = ignore === "color" || state.color == null ? 0 : 1 << state.color;
    const style = ignore === "style" || state.style == null ? 0 : 1 << state.style;
    const shown = CAT.mods.map((m) => !state.hidden.has(m.key));
    return (t) => {
      if (!shown[t.m]) return false;
      if (HIDDEN_SUB.has(t.u)) return false;
      if (room != null && !hasRoom(t, room)) return false;
      if (type != null && t.c !== type) return false;
      if (sub != null && t.u !== sub) return false;
      if (color && !(t.k & color)) return false;
      if (style && !(t.y & style)) return false;
      for (const w of terms) if (!t.hay.includes(w)) return false;
      return true;
    };
  }

  // Counts per room / type / subcategory (for the sidebar grid and the chip rows).
  function facetCounts() {
    const fr = makeFilter("room"), ft = makeFilter("type"), fu = makeFilter("sub"), fc = makeFilter("color"), fy = makeFilter("style");
    const types = new Array(CAT.categories.length).fill(0);
    const rooms = new Array(CAT.rooms.length).fill(0);
    const subs = new Array(CAT.subs.length).fill(0);
    const colors = new Array(CAT.colors.length).fill(0);
    const styles = new Array(CAT.styles.length).fill(0);
    for (const t of TILES) {
      if (t.k && fc(t)) for (let j = 0; j < colors.length; j++) if (t.k & (1 << j)) colors[j]++;
      if (t.y && fy(t)) for (let j = 0; j < styles.length; j++) if (t.y & (1 << j)) styles[j]++;
      if (ft(t)) types[t.c]++;
      if (fu(t)) subs[t.u]++;
      if (fr(t)) for (let k = 0; k < rooms.length; k++) if (t.r & (1 << k)) rooms[k]++;
    }
    return { types, rooms, subs, colors, styles };
  }

  // Groups of tiles to render: headed by type (no type picked) or by subcategory (type picked, no sub),
  // otherwise just sheet by sheet.
  // Groups of tiles to render: headed by type (no type picked) or by subcategory (type picked, no sub). Under a
  // heading the items run on as one grid, whatever sheet or mod pack they come from (that shows once you open
  // an item); the grid is cut into chunks so only what's near the screen gets drawn. "Show whole sheet" lists
  // the sheet piece by piece.
  const CHUNK = 240;
  function currentGroups() {
    if (state.group != null) return groupView(state.group);
    const pass = makeFilter();
    if (state.sheet != null) {
      const tiles = SHEETS[state.sheet].tiles.filter((i) => pass(TILES[i]));
      return { groups: tiles.length ? [{ s: state.sheet, tiles, n: tiles.length }] : [], total: tiles.length, sheets: 1 };
    }
    const headBy = state.type == null ? "type" : state.sub == null ? "sub" : null;
    const buckets = new Map(); // heading -> {hk, items, n}
    const open = new Map();    // group number -> its item
    const sheets = new Set();
    let total = 0;
    SHEETS.forEach((sh, s) => {
      for (const i of sh.tiles) {
        const t = TILES[i];
        if (!pass(t)) continue;
        const hk = headBy === "type" ? t.c : headBy === "sub" ? t.u : null;
        let b = buckets.get(hk);
        if (!b) buckets.set(hk, (b = { hk, items: [], n: 0 }));
        b.n++;
        total++;
        sheets.add(s);
        // one item per object / wall pattern
        if (t.g && GROUPS.get(t.g).length > 1) {
          const k = `${hk}:${t.g}`, e = open.get(k);
          if (e) { e.members.push(i); continue; }
          const ne = { g: t.g, members: [i] };
          open.set(k, ne);
          b.items.push(ne);
        } else b.items.push(i);
      }
    });
    const list = [...buckets.values()];
    if (headBy) list.sort((a, b) => (headBy === "type" ? typeRank(a.hk) - typeRank(b.hk) : a.hk - b.hk));
    const groups = [];
    for (const b of list) {
      if (headBy) groups.push({ heading: b.hk, kind: headBy, count: b.n, items: b.items.length });
      for (let k = 0; k < b.items.length; k += CHUNK) groups.push({ chunk: true, tiles: b.items.slice(k, k + CHUNK) });
    }
    return { groups, total, sheets: sheets.size };
  }

  // ---------- groups: one object in all its facings, or one wall pattern ----------
  const FACES = ["N", "E", "S", "W"], FACE_PREF = ["S", "E", "W", "N"];
  const has = (i, k) => !!TILES[i].p && k in TILES[i].p;
  const isWallGroup = (g) => GROUPS.get(g).some((i) => has(i, "WallW") || has(i, "WallN") || has(i, "WallNW"));
  function partsOfFacing(members, face) {
    const byPos = new Map();
    for (const i of members) {
      const p = TILES[i].p || {};
      if ((p.Facing || null) !== face) continue;
      const pos = p.SpriteGridPos || "0,0";
      if (!byPos.has(pos)) byPos.set(pos, i);
      if (!p.SpriteGridPos) break;
    }
    return [...byPos].map(([pos, idx]) => { const [dx, dy, l = 0] = pos.split(",").map(Number); return { idx, dx, dy, l }; });
  }
  // What to draw for a group's catalog item, from `members`: {parts: [{idx, dx, dy, l}], rep: tile to brush / open}.
  // Walls: an inside corner (corner piece, a wall each way); objects: every part of their front-most facing.
  // Pieced-together pictures (tools/assemble.py): each tile knows its place, t.a = [dx, dy, level].
  // A mural has a W-wall and an N-wall version; a floor pattern lies flat.
  const faceOf = (i) => { const b = TILES[i].b || [0, 0, 0, 0]; return b[1] >= 100 ? "F" : b[0] <= 2 ? "W" : "N"; };
  const isAssembled = (g) => GROUPS.get(g).some((i) => TILES[i].a);
  // which whole picture of its group a piece belongs to: a mural's W or N version, a floor pattern, or (t.a[3], from
  // tools/pieces.py) one version of a pieced-together object or sign
  const compKey = (i) => (TILES[i].a.length > 3 ? `k${TILES[i].a[3]}` : faceOf(i));
  function assembledComps(members) {
    const by = new Map();
    for (const i of members) {
      if (!TILES[i].a) continue;
      const k = compKey(i), [dx, dy, l] = TILES[i].a;
      if (!by.has(k)) by.set(k, []);
      by.get(k).push({ idx: i, dx, dy, l });
    }
    return [...by.entries()].filter(([, ps]) => ps.length > 1)
      .map(([key, parts]) => ({ key, parts, rep: parts.reduce((a, p) => (p.dx + p.dy + p.l < a.dx + a.dy + a.l ? p : a)).idx }));
  }
  // "8 wide × 4 high" for a mural, "3 × 2" for a floor pattern
  function assembledSize(members) {
    const c = assembledComps(members)[0];
    if (!c) return null;
    const span = (k) => Math.max(...c.parts.map((p) => p[k])) - Math.min(...c.parts.map((p) => p[k])) + 1;
    if (c.key[0] === "k") {
      const sq = span("dx") * span("dy") > 1 ? `${span("dx")} × ${span("dy")} squares` : null;
      return [sq, span("l") > 1 ? `${span("l")} storeys high` : null].filter(Boolean).join(", ");
    }
    if (faceOf(c.rep) === "F") return `${span("dx")} × ${span("dy")} squares`;
    const wide = faceOf(c.rep) === "W" ? span("dy") : span("dx"), high = span("l");
    return `${wide} wide${high > 1 ? ` × ${high} high` : ""}`;
  }
  function composite(members) {
    if (members.some((i) => TILES[i].a)) { const c = assembledComps(members)[0]; if (c) return c; }
    const W = members.find((i) => has(i, "WallW")), N = members.find((i) => has(i, "WallN")), C = members.find((i) => has(i, "WallNW"));
    if (W != null && N != null) {
      const parts = C != null ? [{ idx: C, dx: 0, dy: 0 }, { idx: W, dx: 0, dy: 1 }, { idx: N, dx: 1, dy: 0 }]
        : [{ idx: W, dx: 0, dy: 0 }, { idx: N, dx: 0, dy: 0 }, { idx: W, dx: 0, dy: 1 }, { idx: N, dx: 1, dy: 0 }];
      return { parts, rep: W };
    }
    const one = W ?? N ?? C;
    if (one != null) return { parts: [{ idx: one, dx: 0, dy: 0 }], rep: one };
    const faces = new Set(members.map((i) => (TILES[i].p || {}).Facing).filter(Boolean));
    const face = FACE_PREF.find((f) => faces.has(f));
    if (face) {
      const parts = partsOfFacing(members, face);
      const rep = (parts.find((p) => !p.dx && !p.dy && !p.l) || parts[0]).idx;
      return { parts, rep };
    }
    // anything else: its biggest piece (a whole floor rather than a half, the full sign rather than an end)
    const area = (i) => { const b = TILES[i].b; return b ? b[2] * b[3] : 0; };
    const big = members.reduce((a, i) => (area(i) > area(a) ? i : a), members[0]);
    return { parts: [{ idx: big, dx: 0, dy: 0 }], rep: big };
  }
  function groupLabel(g) {
    const ms = GROUPS.get(g), t = TILES[ms[0]];
    const given = ms.map((i) => TILES[i].nm).find(Boolean);
    if (given) return given;
    const named = ms.map((i) => TILES[i].p).find((q) => q && q.CustomName);
    if (named && !isWallGroup(g)) return [named.GroupName, named.CustomName].filter(Boolean).join(" ");
    if (isAssembled(g) && !named) {
      const c = assembledComps(ms)[0];
      if (c && c.key[0] !== "k" && faceOf(c.rep) === "F") return "Floor pattern";
      if (c && c.key[0] !== "k" && c.parts.length >= 3 && !isWallGroup(g)) return "Mural";
    }
    if (isWallGroup(g)) return `${CAT.subs[t.u].label} wall`;
    // unnamed twins / look-alike runs: what kind of thing it is
    const sub = CAT.subs[t.u].label, type = CAT.categories[t.c].label;
    return /^(Other|Misc)/i.test(sub) ? type : sub;
  }
  function groupSummary(g) {
    const ms = GROUPS.get(g);
    if (isAssembled(g)) return [["pieced together", assembledSize(ms)].filter(Boolean).join(", "), `${ms.length} pieces`, colorsNote(g)].filter(Boolean).join(" · ");
    if (isWallGroup(g)) return [`${ms.length} pieces`, colorsNote(g)].filter(Boolean).join(" · ");
    const faces = new Set(ms.map((i) => (TILES[i].p || {}).Facing).filter(Boolean)).size;
    const parts = Math.max(...FACES.map((f) => partsOfFacing(ms, f).length));
    return [faces > 1 ? `${faces} facings` : null, parts > 1 ? `${parts} squares` : null, `${ms.length} pieces`, colorsNote(g)].filter(Boolean).join(" · ");
  }
  function colorsNote(g) {
    const f = FAMILY_OF.get(g);
    return f ? `${FAMILIES.get(f).length} colors` : null;
  }
  // Every piece of one group: the whole thing in each facing first, then the pieces sorted by what they are.
  function groupView(g) {
    const ms = GROUPS.get(g), s = TILES[ms[0]].s, out = [];
    const sec = (title, tiles) => { if (tiles.length) out.push({ s, title, tiles, n: tiles.length }); };
    // the same pattern / object in its other colors: each its own item, one click away
    const fam = FAMILY_OF.get(g);
    if (fam) sec("Colors", FAMILIES.get(fam).map((o) => ({ g: o, members: GROUPS.get(o), cur: o === g })));
    if (isAssembled(g)) {
      const name = { W: "On a W wall", N: "On an N wall", F: "Whole pattern" }, comps = assembledComps(ms);
      sec("Pieced together", comps.map((comp, n) => ({ comp, whole: true, big: true,
        label: name[comp.key] || (comps.length > 1 ? `Version ${n + 1}` : "Whole") })));
      sec("Every piece", ms);
    } else if (isWallGroup(g)) {
      const kind = (i) => has(i, "WallW") || has(i, "WallN") || has(i, "WallNW") ? 0
        : has(i, "WindowW") || has(i, "WindowN") ? 1 : has(i, "DoorWallW") || has(i, "DoorWallN") ? 2 : 3;
      sec("Full wall", [{ comp: composite(ms) }]);
      ["Walls & corners", "Window frames", "Door frames", "Other pieces"].forEach((title, k) => sec(title, ms.filter((i) => kind(i) === k)));
    } else {
      const faces = FACES.filter((f) => ms.some((i) => (TILES[i].p || {}).Facing === f));
      const comps = faces.map((f) => { const parts = partsOfFacing(ms, f); return { comp: { parts, rep: (parts.find((p) => !p.dx && !p.dy && !p.l) || parts[0]).idx }, label: `Facing ${f}` }; });
      if (comps.length) sec(comps.length > 1 ? "Rotations" : "Whole object", comps);
      sec("Every piece", ms);
    }
    return { groups: out, total: ms.length, sheets: 1 };
  }
  function openGroup(g) {
    if (state.group == null) state.groupScroll = main.scrollTop;
    state.group = g;
    renderMain();
  }
  function closeGroup() {
    state.group = null;
    renderMain();
    if (state.groupScroll != null) { main.scrollTop = state.groupScroll; state.groupScroll = null; }
  }

  // ---------- tile element ----------
  // Square thumbnail cropped to the sprite's visible pixels (t.b) and scaled to fit, like a Sims catalog icon.
  // --m is the side of the square in atlas pixels; --x/--y shift the atlas so the sprite sits centred in it.
  // CSS turns these into pixels with the --tile size, so the Size slider keeps working.
  function thumbVars(t) {
    const [cw, ch] = CAT.cell;
    const [bx, by, bw, bh] = t.b || [0, 0, cw, ch];
    const m = Math.max(bw + 6, bh + 6, 40); // a little margin; don't blow tiny props up past ~2.4x
    const col = t.pos % COLS, row = Math.floor(t.pos / COLS);
    // the sprite's own atlas cell, placed so its visible part sits centred (nothing from the next cell shows)
    return `--m:${m};--px:${(m - bw) / 2 - bx};--py:${(m - bh) / 2 - by};--bx:${-col * cw};--by:${-row * ch};--aw:${COLS * cw}`;
  }
  // ---------- thumbnails ----------
  // A grid thumbnail is drawn into a little canvas of its own, cut from its sheet's atlas decoded off the main thread
  // (createImageBitmap). As a CSS background the browser keeps every whole atlas decoded while any tile of it shows:
  // unfiltered, a screenful mixes ~100 sheets, ~800 MB decoded, and scrolling stuttered. Here only a few atlases
  // stay decoded and finished thumbnails are kept small. The big drawings (an open item) still use the atlas.
  const ATLAS_KEEP = 30e6, THUMB_KEEP = 3000, LOADS = 4;
  const atlases = new Map(); // file -> {p: Promise<ImageBitmap>, px}, oldest first
  let atlasPx = 0;
  function atlas(file) {
    let e = atlases.get(file);
    if (e) { atlases.delete(file); atlases.set(file, e); return e.p; }
    e = { px: 0 };
    e.p = fetch("data/atlas/" + encodeURIComponent(file)).then((r) => r.blob()).then((b) => createImageBitmap(b)).then((bm) => {
      e.px = bm.width * bm.height; atlasPx += e.px;
      for (const [f, o] of atlases) {
        if (atlasPx <= ATLAS_KEEP || atlases.size <= LOADS) break;
        if (!o.px || o === e) continue;
        atlases.delete(f); atlasPx -= o.px;
        o.p.then((old) => setTimeout(() => old.close(), 3000)); // a draw may still hold it
      }
      return bm;
    });
    e.p.catch(() => atlases.delete(file));
    atlases.set(file, e);
    return e.p;
  }
  const thumbs = new Map(); // key -> ImageBitmap of a finished thumbnail, oldest first
  const queue = [];
  let running = 0;
  // parts: [{t, x, y}] — where the tile's cell goes, in atlas pixels within the m x m square
  function thumbCanvas(key, parts, m) {
    const cv = h("canvas", { class: "th" });
    cv._job = { key, parts, m };
    paint(cv);
    return cv;
  }
  function paint(cv) {
    const { parts, m } = cv._job, key = cv._job.key + (night ? ":n" : "");
    const r = Math.min(640, Math.ceil(tileSize() * (window.devicePixelRatio || 1)));
    const done = thumbs.get(key);
    if (done && done.width >= r) {
      cv.width = cv.height = done.width;
      cv.getContext("2d").drawImage(done, 0, 0);
      thumbs.delete(key); thumbs.set(key, done);
      return;
    }
    cv._r = r;
    queue.push(cv);
    if (!pumping) { pumping = true; queueMicrotask(pump); } // once the new tiles are on the page
  }
  let pumping = false;
  function pump() {
    pumping = false;
    while (running < LOADS && queue.length) {
      const cv = queue.shift();
      if (!cv.isConnected) continue; // its section was emptied again
      running++;
      draw(cv).catch(() => {}).finally(() => { running--; pump(); });
    }
  }
  async function draw(cv) {
    const { m } = cv._job, r = cv._r, [cw, ch] = CAT.cell;
    const dark = night, key = cv._job.key + (dark ? ":n" : "");
    // at night a tile that lights up is drawn as its lit version, and glows
    const parts = cv._job.parts.map((p) => {
      if (!dark) return p;
      const i = BY_NAME.get(p.t.name), on = LIT.get(i), lt = LIGHT.get(i) || (on != null ? LIGHT.get(on) : null);
      return on == null && !lt ? p : { ...p, t: on != null ? TILES[on] : p.t, lt: glow(i, lt), spot: SPOT.get(i), on: on != null };
    });
    const files = [...new Set(parts.map((p) => SHEETS[p.t.s].file))];
    const bms = new Map(await Promise.all(files.map(async (f) => [f, await atlas(f)])));
    const k = r / m;
    cv.width = cv.height = r;
    const g = cv.getContext("2d");
    g.imageSmoothingQuality = "high";
    const put = ({ t, x, y }) => {
      const [bx, by, bw, bh] = t.b || [0, 0, cw, ch];
      g.drawImage(bms.get(SHEETS[t.s].file), (t.pos % COLS) * cw + bx, Math.floor(t.pos / COLS) * ch + by, bw, bh,
        (x + bx) * k, (y + by) * k, bw * k, bh * k);
    };
    parts.forEach(put);
    if (dark) {
      g.globalCompositeOperation = "source-atop"; // night falls on what's drawn...
      g.fillStyle = "rgba(6, 10, 28, .62)";
      g.fillRect(0, 0, r, r);
      g.globalCompositeOperation = "source-over";
      // ...but not on the lights: each is lit from its bulb outwards (the shade glows, the pole and foot fall back into the dark)
      const lights = parts.filter((p) => p.lt).map((p) => {
        const [bx, by, bw, bh] = p.t.b || [0, 0, cw, ch];
        const [sx, sy] = p.spot || [bx + bw / 2, by + bh * 0.3];
        return { ...p, cx: (p.x + sx) * k, cy: (p.y + sy) * k, size: Math.max(bw, bh) * k };
      });
      const lay = document.createElement("canvas"); lay.width = lay.height = r;
      const lg = lay.getContext("2d");
      for (const p of lights) {
        lg.globalCompositeOperation = "source-over"; lg.clearRect(0, 0, r, r); // the part alone, kept only near its light
        const [bx, by, bw, bh] = p.t.b || [0, 0, cw, ch];
        lg.drawImage(bms.get(SHEETS[p.t.s].file), (p.t.pos % COLS) * cw + bx, Math.floor(p.t.pos / COLS) * ch + by, bw, bh,
          (p.x + bx) * k, (p.y + by) * k, bw * k, bh * k);
        const r0 = 14 * k, r1 = r0 + p.size * (p.on ? 0.9 : 0.55);
        const m = lg.createRadialGradient(p.cx, p.cy, 0, p.cx, p.cy, r1);
        m.addColorStop(0, "rgba(0,0,0,1)"); m.addColorStop(r0 / r1, "rgba(0,0,0,1)"); m.addColorStop(1, "rgba(0,0,0,0)");
        lg.globalCompositeOperation = "destination-in"; lg.fillStyle = m; lg.fillRect(0, 0, r, r);
        g.drawImage(lay, 0, 0);
      }
      g.globalCompositeOperation = "destination-over"; // their glow goes behind
      for (const { cx, cy, size, lt } of lights) {
        const [cr, cg, cb] = lt;
        const R = size * (0.55 + Math.min(lt[3], 12) * 0.035);
        const gr = g.createRadialGradient(cx, cy, 0, cx, cy, R);
        gr.addColorStop(0, `rgba(${cr},${cg},${cb},.55)`);
        gr.addColorStop(0.35, `rgba(${cr},${cg},${cb},.22)`);
        gr.addColorStop(1, `rgba(${cr},${cg},${cb},0)`);
        g.fillStyle = gr; g.fillRect(0, 0, r, r);
      }
      g.globalCompositeOperation = "source-over";
    }
    const bm = await createImageBitmap(cv);
    const old = thumbs.get(key);
    if (old) old.close();
    thumbs.delete(key); thumbs.set(key, bm);
    if (thumbs.size > THUMB_KEEP) { const [f, o] = thumbs.entries().next().value; thumbs.delete(f); o.close(); }
  }
  // after the Size slider: redraw what's on screen sharper if it got bigger
  function repaintThumbs() {
    const r = Math.ceil(tileSize() * (window.devicePixelRatio || 1));
    for (const cv of sectionsEl.querySelectorAll("canvas.th")) if (cv.width && cv.width < r) paint(cv);
  }

  function tileEl(idx, opts = {}) {
    const t = TILES[idx];
    const sh = SHEETS[t.s];
    const label = t.nm || (t.p && t.p.CustomName ? `${t.p.GroupName ? t.p.GroupName + " " : ""}${t.p.CustomName}` : "");
    return h("button", {
      class: "tile one" + (state.selected === idx ? " sel" : "") + (inReq(t.name) ? " inreq" : "") + (state.brush === idx ? " isbrush" : ""),
      "data-i": idx,
      title: label ? `${t.name}\n${label}` : t.name,
      style: thumbVars(t),
    }, opts.atlas ? h("i", { style: `background-image:url("data/atlas/${encodeURIComponent(sh.file)}")` }) : tileThumb(t),
    h("span", { class: "mini copybtn", "data-act": "copy", title: `Copy name: ${t.name}` }, "⧉"),
    opts.noLabel ? null : h("span", { class: "lbl" }, t.name));
  }

  function tileThumb(t) {
    const [cw, ch] = CAT.cell, [bx, by, bw, bh] = t.b || [0, 0, cw, ch];
    const m = Math.max(bw + 6, bh + 6, 40);
    return thumbCanvas(`t${t.pos}:${t.s}`, [{ t, x: (m - bw) / 2 - bx, y: (m - bh) / 2 - by }], m);
  }

  // A whole object or wall drawn from several sprites, each cut from its atlas cell and put where the game would
  // put it: square (dx, dy) is (dx - dy) * 48 across and (dx + dy) * 24 down, a storey is 144 up. Cropped to what's
  // visible and scaled to the tile like thumbVars().
  function compEl({ parts, rep }, opts = {}) {
    const [cw, ch] = CAT.cell;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    const cells = parts.slice().sort((a, b) => a.dx + a.dy - (b.dx + b.dy) || a.dx - b.dx || (a.l || 0) - (b.l || 0)).map((p) => {
      const t = TILES[p.idx], ox = ((p.dx - p.dy) * cw) / 2, oy = ((p.dx + p.dy) * cw) / 4 - (p.l || 0) * (ch - cw / 2);
      const [bx, by, bw, bh] = t.b || [0, 0, cw, ch];
      x0 = Math.min(x0, ox + bx); y0 = Math.min(y0, oy + by); x1 = Math.max(x1, ox + bx + bw); y1 = Math.max(y1, oy + by + bh);
      return { t, ox, oy };
    });
    const w = x1 - x0, hgt = y1 - y0, m = Math.max(w + 6, hgt + 6, 40);
    const sx = (m - w) / 2 - x0, sy = (m - hgt) / 2 - y0;
    const t = TILES[rep];
    const n = opts.g ? GROUPS.get(opts.g).length : 0;
    const label = opts.label || (opts.g ? groupLabel(opts.g) : t.name);
    const fix = { names: opts.g ? GROUPS.get(opts.g).map((i) => TILES[i].name) : [...new Set(parts.map((p) => TILES[p.idx].name))],
      label: opts.g ? groupLabel(opts.g) : opts.label && !/^(Whole|Version|On an?|Facing)/.test(opts.label) ? opts.label : groupLabelOf(rep) };
    const el = h("button", {
      class: "tile comp" + (isFix(fix.names) ? " tofix" : "") + (opts.g ? " stack" : "") + (opts.big ? " big" : "") + (opts.cur ? " cur" : "") + (state.selected === rep && !opts.g ? " sel" : "") + (state.brush === rep && !opts.g ? " isbrush" : ""),
      "data-i": rep, "data-g": opts.g || null, "data-whole": opts.whole ? 1 : null,
      title: opts.g ? `${label}\n${groupSummary(opts.g)} — click to see them all`
        : opts.whole ? `${label}\nClick to place the whole picture in a room` : `${label}\n${t.name}`,
      style: `--m:${m};--aw:${COLS * cw}`,
    }, opts.big ? cells.map(({ t: ct, ox, oy }) => h("i", {
      style: `background-image:url("data/atlas/${encodeURIComponent(SHEETS[ct.s].file)}");--px:${ox + sx};--py:${oy + sy};--bx:${-(ct.pos % COLS) * cw};--by:${-Math.floor(ct.pos / COLS) * ch}`,
    })) : thumbCanvas(parts.map((p) => `${p.idx}@${p.dx},${p.dy},${p.l || 0}`).join(" "),
      cells.map(({ t: ct, ox, oy }) => ({ t: ct, x: ox + sx, y: oy + sy })), m), n ? h("span", { class: "gn" }, fmt(n)) : null,
    h("span", { class: "mini fixbtn", "data-act": "fix", title: "Mark to fix (it looks broken)" }, "⚑"),
    h("span", { class: "lbl" }, label));
    el._fix = fix;
    return el;
  }
  // name of whatever a tile belongs to, for the to-fix list
  function groupLabelOf(idx) {
    const t = TILES[idx];
    return t.g && GROUPS.get(t.g) ? groupLabel(t.g) : t.nm || (t.p && t.p.CustomName ? [t.p.GroupName, t.p.CustomName].filter(Boolean).join(" ") : t.name);
  }
  // an entry of a section: a tile index, a collapsed group {g, members}, or a drawing {comp, label}
  function entryEl(e) {
    if (typeof e === "number") return tileEl(e);
    if (e.comp) return compEl(e.comp, { label: e.label, whole: e.whole, big: e.big });
    return compEl(composite(e.members), { g: e.g, cur: e.cur });
  }

  // ---------- main ----------
  function renderMain() {
    if (observer) observer.disconnect();
    sectionsEl.textContent = "";
    $("#facets").textContent = "";
    const counts = facetCounts();
    renderSidebar(counts);
    if (state.sheet == null && state.group == null) renderFacets(counts);
    keyRow();
    const { groups, total, sheets } = currentGroups();
    const items = groups.reduce((a, g) => a + (g.tiles ? g.tiles.length : 0), 0);
    renderCrumbs(total, sheets, items);
    $("#empty").hidden = total > 0;
    $("#empty").textContent = state.hidden.size >= CAT.mods.length ? "Every mod is unticked in the Mods list." : "No tiles match that search.";

    observer = new IntersectionObserver((entries) => {
      for (const e of entries) e.isIntersecting ? fillSection(e.target) : emptySection(e.target);
    }, { root: main, rootMargin: "1200px 0px" });

    const frag = document.createDocumentFragment();
    for (const g of groups) {
      if (g.heading != null) {
        const isSub = g.kind === "sub";
        const c = CAT.categories[isSub ? CAT.subs[g.heading].type : g.heading];
        frag.append(h("h2", { class: "type-head" + (isSub ? " sub" : "") }, icon(c.id), isSub ? CAT.subs[g.heading].label : c.label,
          h("span", { class: "n" }, g.items !== g.count ? `${fmt(g.items)} items · ${fmt(g.count)} tiles` : `${fmt(g.count)} tiles`),
          h("button", { class: "btn small ghost", onclick: () => (isSub ? selectSub(g.heading) : selectType(g.heading)) }, "Only these")));
        continue;
      }
      if (g.chunk) {
        const sec = h("section", { class: "section chunk" }, h("div", { class: "grid", style: `height:${estimateHeight(g.tiles.length)}px` }));
        sec._tiles = g.tiles;
        frag.append(sec);
        continue;
      }
      const sh = SHEETS[g.s];
      const n = g.n == null ? g.tiles.length : g.n;
      const meta = g.title ? `${n}` : `${g.tiles.length !== n ? `${fmt(g.tiles.length)} item${g.tiles.length === 1 ? "" : "s"} · ` : ""}${fmt(n)} tile${n === 1 ? "" : "s"} · ${CAT.mods[sh.m].title}`;
      const sec = h("section", { class: "section", "data-sheet": g.s },
        h("div", { class: "section-head" },
          h("h3", { class: g.title ? "plain" : null }, g.title || sh.name || "(unnamed)"),
          h("span", { class: "meta" }, meta)),
        h("div", { class: "grid", style: `height:${estimateHeight(g.tiles.length)}px` }));
      sec._tiles = g.tiles;
      frag.append(sec);
    }
    sectionsEl.append(frag);
    for (const sec of sectionsEl.querySelectorAll("section")) observer.observe(sec);
    main.scrollTop = 0;
  }

  function tileSize() { return parseInt(getComputedStyle(document.body).getPropertyValue("--tile")) || 80; }
  function estimateHeight(n) {
    const size = tileSize(), gap = 6;
    const cols = Math.max(1, Math.floor(((sectionsEl.clientWidth || 800) + gap) / (size + gap)));
    return Math.ceil(n / cols) * (size + gap) - gap;
  }
  function fillSection(sec) {
    if (sec._filled) return;
    const grid = sec.querySelector(".grid");
    const frag = document.createDocumentFragment();
    for (const e of sec._tiles) frag.append(entryEl(e));
    grid.textContent = "";
    grid.append(frag);
    grid.style.height = "";
    sec._filled = true;
  }
  function emptySection(sec) {
    if (!sec._filled) return;
    const grid = sec.querySelector(".grid");
    grid.style.height = grid.offsetHeight + "px";
    grid.textContent = "";
    sec._filled = false;
  }
  function relayoutPlaceholders() {
    for (const sec of sectionsEl.querySelectorAll("section")) {
      if (!sec._filled) sec.querySelector(".grid").style.height = estimateHeight(sec._tiles.length) + "px";
    }
  }

  // ---------- crumbs + chip rows ----------
  function renderCrumbs(total, nSheets, items) {
    const c = $("#crumbs");
    c.textContent = "";
    c.append(h("button", { class: "crumb-home", onclick: goHome, title: "Clear the picks" }, icon(state.view), VIEWS[state.view]));
    const chip = (iconId, label, onclear) => h("span", { class: "chip" }, iconId ? icon(iconId) : null, label,
      h("button", { class: "chipx", "aria-label": "Clear " + label, onclick: onclear }, "×"));
    const sep = () => h("span", { class: "sep" }, "›");
    if (state.room != null) c.append(sep(), chip(CAT.rooms[state.room].id, CAT.rooms[state.room].label, () => selectRoom(null)));
    if (state.type != null) c.append(sep(), chip(CAT.categories[state.type].id, CAT.categories[state.type].label, () => selectType(null)));
    if (state.sub != null) c.append(sep(), chip(null, CAT.subs[state.sub].label, () => selectSub(null)));
    if (state.style != null) c.append(sep(), chip("st-" + CAT.styles[state.style].id, CAT.styles[state.style].label, () => selectStyle(null)));
    if (state.color != null) c.append(sep(), h("span", { class: "chip" }, h("span", { class: "dotsw", style: `--sw:${CAT.colors[state.color].hex}` }),
      CAT.colors[state.color].label, h("button", { class: "chipx", "aria-label": "Clear color", onclick: () => selectColor(null) }, "×")));
    if (state.sheet != null) {
      const sh = SHEETS[state.sheet], mod = CAT.mods[sh.m];
      c.append(sep(), chip("walls", `Sheet ${sh.name}`, () => { state.sheet = null; renderMain(); }),
        h("span", {}, mod.title));
      if (modUrl(mod)) c.append(h("a", { href: modUrl(mod), target: "_blank", rel: "noopener", class: "wslink" }, "Workshop ↗"));
    }
    if (state.group != null) {
      const g = state.group, t = TILES[GROUPS.get(g)[0]], mod = CAT.mods[t.m];
      c.prepend(h("button", { class: "btn small back", onclick: closeGroup, title: "Back to the list (Esc)" }, "‹ Back"));
      c.append(sep(), chip(CAT.categories[t.c].id, groupLabel(g), closeGroup), h("span", {}, `${groupSummary(g)} · ${SHEETS[t.s].name} · ${mod.title}`));
      const names = GROUPS.get(g).map((i) => TILES[i].name);
      c.append(h("button", { class: "btn small" + (isFix(names) ? " fixon" : ""), id: "groupFix", title: "Add this item to the To fix list",
        onclick: () => toggleFix(names, groupLabel(g)) }, isFix(names) ? "⚑ Marked to fix" : "⚑ Mark to fix"));
      if (isFix(names)) { const box = noteBox(names, { small: true, rows: 1 }); box.id = "groupNote"; c.append(box); }
      return;
    }
    const what = items != null && items !== total ? `${fmt(items)} items (${fmt(total)} tiles)` : `${fmt(total)} tiles`;
    c.append(h("span", { class: "count" }, `${what} in ${fmt(nSheets)} sheets${state.query ? ` matching “${state.query}”` : ""}`));
  }

  // Above the tiles, Sims 3 style: in Rooms, what's in the room as tabs; then the picked type's subcategories;
  // then color swatches.
  function renderFacets(counts) {
    const box = $("#facets");
    if (state.view === "rooms") {
      const types = ROOMS_ORDER.map((id) => TYPE_IDX[id]).filter((c) => c != null && (counts.types[c] > 0 || state.type === c));
      const tab = (on, iconId, label, n, onclick) => h("button", { class: "stab big" + (on ? " on" : ""), title: label, onclick },
        icon(iconId), short(label), h("span", { class: "n" }, fmt(n)));
      if (types.length) box.append(h("div", { class: "subtabs types" },
        tab(state.type == null, state.room != null ? CAT.rooms[state.room].id : "rooms",
          state.room != null ? `All ${short(CAT.rooms[state.room].label).toLowerCase()}` : "Everything",
          types.reduce((a, c) => a + counts.types[c], 0), () => selectType(null)),
        types.map((c) => tab(state.type === c, CAT.categories[c].id, CAT.categories[c].label, counts.types[c], () => selectType(state.type === c ? null : c)))));
    }
    if (state.type != null) {
      const subs = SUBS_OF[state.type].filter((u) => counts.subs[u] > 0 || state.sub === u);
      if (subs.length > 1 || state.sub != null) {
        const tab = (on, label, n, onclick) => h("button", { class: "stab" + (on ? " on" : ""), onclick }, label, h("span", { class: "n" }, fmt(n)));
        box.append(h("div", { class: "subtabs" },
          tab(state.sub == null, "All", subs.reduce((a, u) => a + counts.subs[u], 0), () => selectSub(null)),
          subs.map((u) => tab(state.sub === u, CAT.subs[u].label, counts.subs[u], () => selectSub(state.sub === u ? null : u)))));
      }
    }
    if (CAT.colors.length) box.append(h("div", { class: "facet-row colors" },
      h("span", { class: "rowlbl" }, "Color"),
      CAT.colors.map((col, j) => h("button", {
        class: "swatch" + (state.color === j ? " on" : ""), style: `--sw:${col.hex}`,
        title: `${col.label} · ${fmt(counts.colors[j])} tiles`, "aria-label": col.label, "aria-pressed": String(state.color === j),
        disabled: !counts.colors[j] && state.color !== j, onclick: () => selectColor(state.color === j ? null : j),
      })),
      state.color != null ? h("button", { class: "btn small ghost", onclick: () => selectColor(null) }, `${CAT.colors[state.color].label} only · clear`) : null));
    // on a phone each row scrolls sideways: bring the picked tab into view
    box.querySelectorAll(".subtabs").forEach((row) => {
      const on = row.querySelector(".stab.on");
      if (on && row.scrollWidth > row.clientWidth) row.scrollLeft = on.offsetLeft - row.offsetLeft - 24;
    });
  }

  // While designing a room: the planner's brush keys, spelled out under the color row (also when an item is open).
  function keyRow() {
    const box = $("#facets");
    $(".facet-row.keys", box)?.remove();
    if (!designing()) return;
    const k = (key) => h("kbd", {}, key);
    box.append(h("div", { class: "facet-row keys" },
      h("span", { class: "rowlbl" }, "Keys"),
      h("span", { title: "Turn the brush to its other facing" }, k("R"), " rotates"),
      h("span", { title: "Step through the item's other pieces that aren't turns of it: wall, corner, window frame, door frame…" }, k("T"), " toggles pieces"),
      h("span", { class: "muted", title: "Shift+R / Shift+T go the other way" }, k("Shift"), " reverses")));
  }

  // ---------- sidebar: small diagram + icon grid (like the Sims catalog panel) ----------
  function wireDiagram(host, attr, onpick, describe) {
    const hint = $(".diagram-hint", host.parentNode);
    const pick = (el) => el && onpick(el.getAttribute(attr));
    host.addEventListener("click", (e) => pick(e.target.closest(`[${attr}]`)));
    host.addEventListener("keydown", (e) => {
      if ((e.key === "Enter" || e.key === " ") && e.target.closest(`[${attr}]`)) { e.preventDefault(); pick(e.target.closest(`[${attr}]`)); }
    });
    // a part can be drawn in several pieces (paving front and back): light them all up together
    const light = (id) => host.querySelectorAll(".part").forEach((p) => p.classList.toggle("hl", id != null && p.getAttribute(attr) === id));
    const show = (e) => {
      const el = e.target.closest(`[${attr}]`);
      const id = el ? el.getAttribute(attr) : null;
      hint.textContent = id ? describe(id) : hint.dataset.idle;
      light(id);
    };
    host.addEventListener("mouseover", show);
    host.addEventListener("focusin", show);
    host.addEventListener("mouseleave", () => { hint.textContent = hint.dataset.idle; light(null); });
  }

  function renderSidebar(counts) {
    document.querySelectorAll(".tab").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === state.view)));
    const body = $("#sideBody");
    const scroll = body.scrollTop;
    body.textContent = "";
    const ibtn = (on, iconId, label, n, onclick) => h("button", { class: "ibtn" + (on ? " on" : ""), title: `${label} · ${fmt(n)} tiles`, onclick },
      h("span", { class: "orb" }, icon(iconId)), h("span", { class: "il" }, short(label)), h("span", { class: "in" }, fmt(n)));
    const host = h("div", { class: "diagram-host" });
    const hint = (idle, pickedLabel) => h("p", { class: "diagram-hint", "data-idle": idle }, pickedLabel || idle);

    const typeGrid = (ids) => h("div", { class: "igrid" }, ids.map((c) =>
      ibtn(state.type === c, CAT.categories[c].id, CAT.categories[c].label, counts.types[c], () => selectType(state.type === c ? null : c))));
    const present = (order) => order.map((id) => TYPE_IDX[id]).filter((c) => c != null && counts.types[c]);
    const sum = (ids) => ids.reduce((a, c) => a + counts.types[c], 0);

    if (state.view === "build") {
      const parts = {};
      for (const id of BUILD_ORDER) { const c = TYPE_IDX[id]; if (c != null && counts.types[c]) parts[id] = { label: CAT.categories[c].label, count: counts.types[c] }; }
      host.innerHTML = Art.house(parts);
      const idle = "Click part of the house";
      body.append(h("div", { class: "mini-diagram" }, host, hint(idle, state.type != null ? CAT.categories[state.type].label : null)));
      wireDiagram(host, "data-type", (id) => selectType(TYPE_IDX[id] === state.type ? null : TYPE_IDX[id]), (id) => `${parts[id].label} · ${fmt(parts[id].count)}`);
      const build = present(BUILD_ORDER), buy = present([...BUY_ORDER, "other"]);
      body.append(h("div", { class: "igrid all" }, ibtn(state.type == null, "build", "Everything", sum([...build, ...buy]), () => selectType(null))));
      body.append(h("div", { class: "igroup" }, "Build"), typeGrid(build));
      body.append(h("div", { class: "igroup" }, "Furnishings"), typeGrid(buy));
      if (state.type != null) host.querySelectorAll(`[data-type="${CAT.categories[state.type].id}"]`).forEach((p) => p.classList.add("on"));
    } else {
      const rooms = {};
      CAT.rooms.forEach((r, k) => { if (counts.rooms[k]) rooms[r.id] = { label: r.label, count: counts.rooms[k] }; });
      host.innerHTML = Art.floorplan(rooms, true);
      const idle = "Click a room";
      body.append(h("div", { class: "mini-diagram" }, host, hint(idle, state.room != null ? CAT.rooms[state.room].label : null)));
      wireDiagram(host, "data-room", (id) => selectRoom(ROOM_IDX[id] === state.room ? null : ROOM_IDX[id]), (id) => `${rooms[id].label} · ${fmt(rooms[id].count)}`);
      const GROUP_LABEL = { home: "Home", lot: "Community lots" };
      for (const group of ["home", "lot"]) {
        const rows = CAT.rooms.map((r, k) => ({ r, k })).filter(({ r, k }) => r.group === group && counts.rooms[k]);
        if (!rows.length) continue;
        body.append(h("div", { class: "igroup" }, GROUP_LABEL[group]));
        body.append(h("div", { class: "igrid" }, rows.map(({ r, k }) => ibtn(state.room === k, r.id, r.label, counts.rooms[k], () => selectRoom(state.room === k ? null : k)))));
      }
      if (state.room != null) host.querySelectorAll(`[data-room="${CAT.rooms[state.room].id}"]`).forEach((p) => p.classList.add("on"));
    }
    // Styles cut across both views: Rustic bedrooms, Retro kitchens, Rundown walls
    const sty = CAT.styles.map((st, j) => ({ st, j })).filter(({ j }) => counts.styles[j] || state.style === j);
    if (sty.length) {
      body.append(h("div", { class: "igroup" }, "Styles"));
      body.append(h("div", { class: "igrid" }, sty.map(({ st, j }) => ibtn(state.style === j, "st-" + st.id, st.label, counts.styles[j], () => selectStyle(state.style === j ? null : j)))));
    }
    body.scrollTop = scroll;
  }

  // ---------- navigation ----------
  function setView(v) {
    if (state.view === v) return;
    state.view = v;
    state.group = null;
    store.set("view", v);
    if (v === "build") state.room = null; // Build has no rooms; the type picks carry over
    state.sheet = null;
    renderMain();
  }
  function selectType(c) {
    state.group = null;
    state.type = c;
    state.sub = null;
    state.sheet = null;
    renderMain();
  }
  function selectSub(u) {
    state.group = null;
    state.sub = u;
    state.sheet = null;
    if (u != null) state.type = CAT.subs[u].type;
    renderMain();
  }
  function selectColor(j) {
    state.group = null;
    state.color = j;
    state.sheet = null;
    renderMain();
  }
  function selectStyle(j) {
    state.group = null;
    state.style = j;
    state.sheet = null;
    renderMain();
  }
  function selectRoom(k) {
    state.group = null;
    state.room = k;
    state.sheet = null;
    if (k != null && state.view !== "rooms") { state.view = "rooms"; store.set("view", "rooms"); }
    renderMain();
  }
  function goHome() {
    Object.assign(state, { type: null, sub: null, room: null, color: null, style: null, sheet: null, group: null, query: "" });
    $("#q").value = "";
    renderMain();
  }

  // Show every tile of one sheet (whatever the other filters or the Mods checklist say).
  function showSheet(s) {
    state.group = null;
    state.sheet = s;
    renderMain();
  }

  // ---------- mods checklist ----------
  function renderModPicker() {
    const shown = CAT.mods.length - state.hidden.size;
    $("#modsCount").textContent = shown === CAT.mods.length ? "all" : `${shown}/${CAT.mods.length}`;
    $("#openMods").classList.toggle("filtered", shown !== CAT.mods.length);
    const ul = $("#modChecks");
    ul.textContent = "";
    for (const mod of CAT.mods) {
      const id = "mod-" + mod.key.replace(/[^\w-]/g, "_");
      ul.append(h("li", {},
        h("input", { type: "checkbox", id, checked: !state.hidden.has(mod.key), onchange: (e) => setModShown(mod.key, e.target.checked) }),
        h("label", { for: id }, h("span", { class: "nm" }, mod.title), h("span", { class: "n" }, fmt(mod.count))),
        modUrl(mod) ? h("a", { href: modUrl(mod), target: "_blank", rel: "noopener", title: "Workshop page" }, "↗") : h("span")));
    }
  }
  function saveHidden() { store.set("hiddenMods", [...state.hidden]); renderModPicker(); renderMain(); }
  function setModShown(key, on) { on ? state.hidden.delete(key) : state.hidden.add(key); saveHidden(); }

  // ---------- detail ----------
  function openDetail(idx, push = true) {
    const prev = state.selected;
    state.selected = idx;
    document.querySelectorAll(".tile.sel").forEach((el) => el.classList.remove("sel"));
    document.querySelectorAll(`.tile[data-i="${idx}"]`).forEach((el) => el.classList.add("sel"));
    const t = TILES[idx], sh = SHEETS[t.s], mod = CAT.mods[t.m];
    const p = t.p || {};
    const col = t.pos % COLS, row = Math.floor(t.pos / COLS);
    // a piece of something pieced together: show the whole thing (the version this piece is part of)
    const whole = t.a && t.g ? assembledComps(GROUPS.get(t.g)).find((c) => c.parts.some((q) => q.idx === idx)) : null;
    const big = whole ? h("div", { class: "bigwhole" }, compEl(whole, { whole: true, big: true, label: `${whole.parts.length} pieces` }))
      : h("div", { class: "bigtile",
        style: `background-image:url("data/atlas/${encodeURIComponent(sh.file)}");background-size:${192 * COLS}px auto;background-position:${-col * 192}px ${-row * 384}px` });
    const title = (t.g && GROUPS.get(t.g).length > 1 ? groupLabel(t.g) : t.nm) || (p.CustomName ? [p.GroupName, p.CustomName].filter(Boolean).join(" ") : sh.name);
    const rows = Object.entries(p).sort(([a], [b]) => a.localeCompare(b));
    const reqBtn = h("button", { class: "btn primary", onclick: () => { toggleReq(t.name); openDetail(idx, false); } },
      inReq(t.name) ? "★ In favorites" : "☆ Add to favorites");
    // pieced: every piece's name; mark the whole thing (or this one tile) to fix
    const pieceNames = whole ? [...new Set(whole.parts.map((q) => TILES[q.idx].name))] : null;
    const fixNames = pieceNames || [t.name];
    const fixBtn = h("button", { class: "btn" + (isFix(fixNames) ? " fixon" : ""), title: "Add it to the To fix list",
      onclick: () => { const on = toggleFix(fixNames, title); openDetail(idx, false); if (on) { const n = $("#detail .fixnote"); if (n) n.focus(); } } },
      isFix(fixNames) ? "⚑ Marked to fix" : whole ? "⚑ Mark to fix" : "⚑ Mark tile to fix");
    const piecesEl = pieceNames ? h("div", { class: "pieces" },
      h("div", { class: "pieces-head" }, h("h4", {}, `Pieces (${pieceNames.length})`),
        h("button", { class: "btn small", onclick: () => copy(pieceNames.join("\n"), `Copied ${pieceNames.length} names`) }, "Copy all")),
      pieceNames.map((nm) => h("div", { class: "spritename small" + (nm === t.name ? " cur" : "") }, h("span", {}, nm),
        h("button", { class: "btn small", onclick: () => copy(nm, `Copied ${nm}`) }, "Copy")))) : null;

    let related = [];
    if (t.g && GROUPS.get(t.g).length > 1) related = GROUPS.get(t.g).filter((i) => i !== idx);
    else if (p.CustomName) related = sh.tiles.filter((i) => i !== idx && TILES[i].p && TILES[i].p.CustomName === p.CustomName && TILES[i].p.GroupName === p.GroupName);
    let relTitle = t.g && isWallGroup(t.g) ? "Same wall pattern" : "Same object (other facings / parts)";
    if (!related.length) {
      const k = sh.tiles.indexOf(idx);
      related = sh.tiles.slice(Math.max(0, k - 8), k + 9).filter((i) => i !== idx);
      relTitle = "Nearby in this sheet";
    }
    const cat = CAT.categories[t.c];
    const tags = [h("button", { class: "tag", onclick: () => { state.room = null; state.query = ""; $("#q").value = ""; selectType(t.c); } }, icon(cat.id), cat.label),
      h("button", { class: "tag", onclick: () => { state.room = null; state.query = ""; $("#q").value = ""; selectSub(t.u); } }, CAT.subs[t.u].label)];
    CAT.rooms.forEach((r, k) => {
      if (hasRoom(t, k)) tags.push(h("button", { class: "tag", onclick: () => { state.type = null; state.sub = null; state.query = ""; $("#q").value = ""; selectRoom(k); } }, icon(r.id), r.label));
    });
    CAT.styles.forEach((st, j) => {
      if (t.y & (1 << j)) tags.push(h("button", { class: "tag", onclick: () => { state.query = ""; $("#q").value = ""; selectStyle(j); } }, icon("st-" + st.id), st.label));
    });

    $("#detailBody").replaceChildren(
      big,
      h("div", { class: "spritename" }, h("span", {}, t.name),
        h("button", { class: "btn small", onclick: () => copy(t.name, "Copied tile name") }, "Copy")),
      piecesEl,
      h("h2", { class: "dtitle" }, title),
      h("p", { class: "dsub" }, "From ",
        modUrl(mod) ? h("a", { href: modUrl(mod), target: "_blank", rel: "noopener" }, mod.title) : mod.title,
        ` · sheet ${sh.name}`),
      h("div", { class: "tags" }, tags),
      h("div", { class: "actions" }, reqBtn, fixBtn,
        h("button", { class: "btn", onclick: () => { openPlanner(true); useBrush(idx); } }, "▦ Place in a room"),
        t.g && GROUPS.get(t.g).length > 1 ? h("button", { class: "btn", onclick: () => openGroup(t.g) }, isWallGroup(t.g) ? "Whole wall pattern" : "Every facing") : null,
        h("button", { class: "btn", onclick: () => showSheet(t.s) }, "Show whole sheet")),
      isFix(fixNames) ? noteBox(fixNames, { rows: 3 }) : null,
      rows.length ? h("table", { class: "props" }, h("tbody", {}, rows.map(([k, v]) => h("tr", {}, h("td", {}, k), h("td", {}, v || "✓"))))) :
        h("p", { class: "muted", style: "font-size:12px" }, "No tile properties defined for this sprite."),
      related.length ? h("div", { class: "related" }, h("h4", {}, relTitle),
        h("div", { class: "grid" }, related.slice(0, 60).map((i) => tileEl(i, { noLabel: true })))) : null,
    );
    $("#detail").hidden = false;
    if (push) history.replaceState(null, "", "#t=" + encodeURIComponent(t.name));
    if (prev !== idx) $("#detail").scrollTop = 0;
  }

  function closeDetail() {
    $("#detail").hidden = true;
    state.selected = null;
    document.querySelectorAll(".tile.sel").forEach((el) => el.classList.remove("sel"));
    history.replaceState(null, "", location.pathname);
  }

  // ---------- favorites (stored as "req" so lists saved before the rename survive) ----------
  function inReq(name) { return state.req.some((r) => r.name === name); }
  function saveReq() {
    store.set("req", state.req);
    $("#reqCount").textContent = state.req.length;
  }
  function toggleReq(name) {
    if (inReq(name)) state.req = state.req.filter((r) => r.name !== name);
    else state.req.push({ name, note: "" });
    saveReq();
    const idx = BY_NAME.get(name);
    document.querySelectorAll(`.tile[data-i="${idx}"]`).forEach((el) => el.classList.toggle("inreq", inReq(name)));
    toast(inReq(name) ? `★ Added ${name} to favorites` : `Removed ${name} from favorites`);
    if (planner) planner.syncFav();
  }
  function describe(name) {
    const idx = BY_NAME.get(name);
    if (idx == null) return { label: "", mod: "" };
    const t = TILES[idx], p = t.p || {};
    return { label: [p.GroupName, p.CustomName].filter(Boolean).join(" "), mod: CAT.mods[t.m].title };
  }
  function renderReq() {
    const ul = $("#reqItems");
    ul.textContent = "";
    if (!state.req.length) {
      ul.append(h("li", { class: "reqempty" }, "No favorites yet. Click a tile, then “Add to favorites”."));
      return;
    }
    state.req.forEach((r, k) => {
      const idx = BY_NAME.get(r.name);
      const d = describe(r.name);
      ul.append(h("li", { class: "reqitem" },
        idx != null ? tileEl(idx, { noLabel: true }) : h("div"),
        h("div", {},
          h("div", { class: "nm" }, r.name),
          h("div", { class: "sub" }, [d.label, d.mod].filter(Boolean).join(" · ")),
          h("input", { type: "text", value: r.note, placeholder: "Note…",
            oninput: (e) => { state.req[k].note = e.target.value; store.set("req", state.req); } })),
        h("button", { class: "btn small ghost danger", title: "Remove", onclick: () => { toggleReq(r.name); renderReq(); } }, "Remove")));
    });
  }
  function requestText() {
    const lines = [];
    const who = $("#reqWho").value.trim();
    lines.push(`**Favorite tiles${who ? ` — ${who}` : ""}** (${state.req.length} tile${state.req.length === 1 ? "" : "s"})`);
    state.req.forEach((r, k) => {
      const d = describe(r.name);
      const bits = [d.label, d.mod].filter(Boolean).join(", ");
      lines.push(`${k + 1}. \`${r.name}\`${bits ? ` — ${bits}` : ""}${r.note ? ` — ${r.note}` : ""}`);
    });
    return lines.join("\n");
  }

  // ---------- to fix: things marked as broken; the list is copied and sent to whoever fixes the catalog ----------
  const fixKey = (names) => names.slice().sort().join(" ");
  function fixIndex(names) { const k = fixKey(names); return state.fix.findIndex((f) => fixKey(f.names) === k); }
  function isFix(names) { return fixIndex(names) >= 0; }
  function saveFix() {
    store.set("fix", state.fix);
    $("#fixCount").textContent = state.fix.length;
    $("#openFix").classList.toggle("has", state.fix.length > 0);
  }
  function toggleFix(names, label) {
    const k = fixIndex(names);
    if (k >= 0) state.fix.splice(k, 1);
    else {
      const i = BY_NAME.get(names[0]);
      state.fix.push({ names, label: label || "", sheet: i != null ? SHEETS[TILES[i].s].name : "", note: "" });
    }
    saveFix();
    syncFixMarks();
    toast(k >= 0 ? "Removed from To fix" : `⚑ Marked to fix (${names.length} piece${names.length === 1 ? "" : "s"})`);
    return k < 0;
  }
  // optional comment on what's broken, kept with the marked item
  const NOTE_HINT = "What's broken? (optional) e.g. top half missing, pieces in the wrong place, two things glued together";
  function noteBox(names, opts = {}) {
    const f = state.fix[fixIndex(names)];
    if (!f) return null;
    const box = h("textarea", { class: "fixnote" + (opts.small ? " small" : ""), rows: opts.rows || 2,
      placeholder: opts.small ? "What's broken? (optional)" : NOTE_HINT,
      oninput: (e) => { const g = state.fix[fixIndex(names)]; if (g) { g.note = e.target.value; store.set("fix", state.fix); } } });
    box.value = f.note || "";
    return box;
  }
  // a little box under a card right after its flag is clicked
  function notePop(card, names) {
    closeNotePop();
    const box = noteBox(names, { rows: 3 });
    const pop = h("div", { class: "notepop", id: "notePop" },
      h("div", { class: "notepop-head" }, "⚑ Marked to fix", h("span", { class: "spacer" }),
        h("button", { class: "btn small primary", onclick: closeNotePop }, "Done")), box);
    document.body.append(pop);
    const r = card.getBoundingClientRect(), w = 300;
    pop.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + "px";
    const below = r.bottom + 8, hgt = pop.offsetHeight;
    pop.style.top = (below + hgt < window.innerHeight - 8 ? below : Math.max(8, r.top - hgt - 8)) + "px";
    box.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); closeNotePop(); } if (e.key === "Escape") { e.stopPropagation(); closeNotePop(); } });
    setTimeout(() => box.focus(), 0);
  }
  function closeNotePop() { const p = $("#notePop"); if (p) p.remove(); }
  // cards, the open item's button and the detail button follow the list
  function syncFixMarks() {
    document.querySelectorAll(".tile.comp").forEach((el) => { if (el._fix) el.classList.toggle("tofix", isFix(el._fix.names)); });
    if (state.group != null) {
      const b = $("#groupFix"), names = GROUPS.get(state.group).map((i) => TILES[i].name), on = isFix(names);
      if (b) { b.classList.toggle("fixon", on); b.textContent = on ? "⚑ Marked to fix" : "⚑ Mark to fix"; }
      const old = $("#groupNote");
      if (old) old.remove();
      if (on && b) { const box = noteBox(names, { small: true, rows: 1 }); box.id = "groupNote"; b.after(box); }
    }
    if (state.selected != null && !$("#detail").hidden) openDetail(state.selected, false);
  }
  function renderFix() {
    const ul = $("#fixItems");
    ul.textContent = "";
    if (!state.fix.length) {
      ul.append(h("li", { class: "reqempty" }, "Nothing marked yet. Hover a pieced item and click ⚑, or open a tile and click “Mark to fix”."));
      return;
    }
    state.fix.forEach((f, k) => {
      const i = BY_NAME.get(f.names[0]);
      const parts = f.names.map((nm) => BY_NAME.get(nm)).filter((x) => x != null);
      const thumb = parts.length > 1 && parts.every((x) => TILES[x].a) ? (assembledComps(parts)[0] ? compEl(assembledComps(parts)[0], { label: f.label }) : tileEl(i, { noLabel: true }))
        : i != null ? tileEl(i, { noLabel: true }) : h("div");
      ul.append(h("li", { class: "reqitem" }, thumb,
        h("div", {},
          h("div", { class: "nm" }, f.label || f.names[0]),
          h("div", { class: "sub" }, `${f.sheet} · ${f.names.length} piece${f.names.length === 1 ? "" : "s"}`),
          h("div", { class: "fixnames" }, f.names.join("  ")),
          noteBox(f.names, { rows: 2 })),
        h("button", { class: "btn small ghost danger", title: "Remove", onclick: () => { toggleFix(f.names); renderFix(); } }, "Remove")));
    });
  }
  function fixText() {
    const lines = [`**Brushtoolie: to fix** (${state.fix.length} item${state.fix.length === 1 ? "" : "s"})`];
    state.fix.forEach((f, k) => {
      lines.push(`${k + 1}. ${f.label || "(unnamed)"} — sheet \`${f.sheet}\`${f.note ? ` — ${f.note}` : ""}`);
      lines.push(`   ${f.names.map((nm) => `\`${nm}\``).join(" ")}`);
    });
    return lines.join("\n");
  }  // Send the list to the team sheet, after the reporter confirms; sent items leave the list.
  // Until the sheet is connected (REPORT_URL empty) the button copies the list instead.
  async function sendFix() {
    if (!state.fix.length) return toast("Nothing marked yet");
    if (!REPORT_URL) return copy(fixText(), "To-fix list copied");
    const n = state.fix.length, who = $("#fixWho").value.trim();
    if (!confirm(`Send ${n} item${n === 1 ? "" : "s"} to the fix sheet${who ? ` as ${who}` : ""}?`)) return;
    const btn = $("#sendFix");
    btn.disabled = true; btn.textContent = "Sending…";
    const items = state.fix.map((f) => ({ label: f.label, sheet: f.sheet, names: f.names, note: f.note || "" }));
    try {
      const r = await fetch(REPORT_URL, { method: "POST", headers: { "Content-Type": "text/plain;charset=utf-8" },
        body: JSON.stringify({ who, items, page: location.href }) });
      const res = await r.json().catch(() => ({}));
      if (!r.ok || res.ok === false) throw new Error(res.error || `HTTP ${r.status}`);
      state.fix = []; saveFix(); syncFixMarks(); renderFix();
      toast(`⚑ Sent ${n} item${n === 1 ? "" : "s"}. Thanks!`);
    } catch (err) {
      toast("Couldn't send: " + (err.message || err) + ". Your list is kept, try again.");
    } finally {
      btn.disabled = false; btn.textContent = "Send report";
    }
  }


  // ---------- misc ----------
  let toastTimer;
  function toast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (t.hidden = true), 1600);
  }
  async function copy(text, msg) {
    try { await navigator.clipboard.writeText(text); }
    catch {
      const ta = h("textarea", { style: "position:fixed;opacity:0" }, text);
      document.body.append(ta); ta.select(); document.execCommand("copy"); ta.remove();
    }
    toast(msg || "Copied");
  }
  function setBg(bg) {
    document.body.dataset.bg = bg;
    document.querySelectorAll(".sw").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.bg === bg)));
    store.set("bg", bg);
  }
  function setNight(on) {
    night = !!on;
    document.body.classList.toggle("night", night);
    const b = $("#nightBtn");
    b.setAttribute("aria-pressed", String(night));
    b.textContent = night ? "☾ Night" : "☀ Day";
    store.set("night", night);
    for (const cv of sectionsEl.querySelectorAll("canvas.th")) paint(cv);
    if (planner) planner.refresh();
  }
  async function loadLights() {
    try {
      const res = await fetch("data/lights.json", { cache: "no-cache" });
      if (!res.ok) return;
      const d = await res.json();
      for (const [n, v] of Object.entries(d.light || {})) { const i = BY_NAME.get(n); if (i != null) LIGHT.set(i, v); }
      for (const [n, v] of Object.entries(d.on || {})) { const i = BY_NAME.get(n), j = BY_NAME.get(v); if (i != null && j != null) LIT.set(i, j); }
      for (const [n, v] of Object.entries(d.spot || {})) { const i = BY_NAME.get(n); if (i != null) SPOT.set(i, v); }
      if (night) setNight(true);
    } catch { /* no lights: night mode just darkens */ }
  }
  function setSize(px) {
    document.body.style.setProperty("--tile", px + "px");
    store.set("size", px);
  }

  function wire() {
    let qt;
    if (matchMedia("(max-width: 600px)").matches) $("#q").placeholder = "Search tiles: couch, fridge, sign…";
    $("#q").addEventListener("input", (e) => {
      clearTimeout(qt);
      qt = setTimeout(() => { state.query = e.target.value.trim(); state.group = null; renderMain(); }, 200);
    });
    document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => setView(b.dataset.tab)));
    let st;
    $("#size").addEventListener("input", (e) => {
      setSize(+e.target.value); relayoutPlaceholders();
      clearTimeout(st); st = setTimeout(repaintThumbs, 250);
    });
    $("#names").addEventListener("change", (e) => { document.body.classList.toggle("show-names", e.target.checked); store.set("names", e.target.checked); });
    document.querySelectorAll(".sw").forEach((b) => b.addEventListener("click", () => setBg(b.dataset.bg)));
    $("#nightBtn").addEventListener("click", () => setNight(!night));

    document.addEventListener("click", (e) => { if (!e.target.closest("#notePop, .fixbtn")) closeNotePop(); });
    document.addEventListener("click", (e) => {
      // the small buttons on a card: copy a tile's name, or mark a pieced thing to fix
      const act = e.target.closest(".mini[data-act]");
      if (act) {
        const card = act.closest(".tile");
        if (act.dataset.act === "copy") { const nm = TILES[+card.dataset.i].name; copy(nm, `Copied ${nm}`); }
        else if (card._fix) { if (toggleFix(card._fix.names, card._fix.label)) notePop(card, card._fix.names); }
        return;
      }
      const tile = e.target.closest(".tile[data-i]");
      if (!tile || tile.closest(".reqitem, #planner")) return;
      const idx = +tile.dataset.i;
      // a stacked item (one object / wall pattern) opens up to show every piece; while designing it's also the brush
      if (tile.dataset.g && !e.shiftKey) { if (designing()) useBrush(idx, isAssembled(+tile.dataset.g)); openGroup(+tile.dataset.g); return; }
      // a whole pieced-together picture: straight into the room planner as one brush
      if (tile.dataset.whole && !e.shiftKey) { if (!designing()) openPlanner(true); useBrush(idx, true); return; }
      // while designing, a click picks the brush (Shift-click still opens the details); a pieced-together picture
      // paints whole
      if (designing() && !e.shiftKey && !tile.closest("#detail")) useBrush(idx, !!tile.dataset.whole);
      else openDetail(idx);
    });
    $("#closeDetail").addEventListener("click", closeDetail);

    const pop = $("#modsPop");
    $("#openMods").addEventListener("click", (e) => { e.stopPropagation(); pop.hidden = !pop.hidden; });
    document.addEventListener("click", (e) => { if (!pop.hidden && !e.target.closest("#modsPop, #openMods")) pop.hidden = true; });
    $("#modsAll").addEventListener("click", () => { state.hidden.clear(); saveHidden(); });
    $("#modsNone").addEventListener("click", () => { CAT.mods.forEach((m) => state.hidden.add(m.key)); saveHidden(); });

    $("#openPlanner").addEventListener("click", () => openPlanner(!designing()));
    $("#openReq").addEventListener("click", () => { renderReq(); $("#reqPanel").hidden = false; });
    $("#closeReq").addEventListener("click", () => ($("#reqPanel").hidden = true));
    $("#reqPanel").addEventListener("click", (e) => { if (e.target.id === "reqPanel") $("#reqPanel").hidden = true; });
    $("#reqWho").value = state.who;
    $("#reqWho").addEventListener("input", (e) => store.set("who", e.target.value));
    $("#copyReq").addEventListener("click", () => state.req.length ? copy(requestText(), "Favorites copied") : toast("No favorites yet"));
    $("#copyNames").addEventListener("click", () => state.req.length ? copy(state.req.map((r) => r.name).join("\n"), "Tile names copied") : toast("No favorites yet"));
    $("#openFix").addEventListener("click", () => { renderFix(); $("#fixPanel").hidden = false; });
    $("#closeFix").addEventListener("click", () => ($("#fixPanel").hidden = true));
    $("#fixPanel").addEventListener("click", (e) => { if (e.target.id === "fixPanel") $("#fixPanel").hidden = true; });
    $("#sendFix").addEventListener("click", sendFix);
    if (!REPORT_URL) $("#sendFix").textContent = "Copy list";
    $("#fixWho").value = state.who;
    $("#fixWho").addEventListener("input", (e) => { state.who = e.target.value; store.set("who", e.target.value); $("#reqWho").value = e.target.value; });
    $("#clearFix").addEventListener("click", () => {
      if (!state.fix.length || !confirm("Clear the whole To fix list?")) return;
      state.fix = []; saveFix(); syncFixMarks(); renderFix();
    });
    $("#clearReq").addEventListener("click", () => {
      if (!state.req.length || !confirm("Remove all favorites?")) return;
      state.req = []; saveReq(); renderReq(); if (planner) planner.syncFav();
      document.querySelectorAll(".tile.inreq").forEach((el) => el.classList.remove("inreq"));
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && document.activeElement.tagName !== "INPUT") { e.preventDefault(); $("#q").focus(); }
      if (e.key === "Escape") {
        if ($("#notePop")) closeNotePop();
        else if (!$("#modsPop").hidden) $("#modsPop").hidden = true;
        else if (!$("#reqPanel").hidden) $("#reqPanel").hidden = true;
        else if (!$("#fixPanel").hidden) $("#fixPanel").hidden = true;
        else if (!$("#detail").hidden) closeDetail();
        else if (state.group != null && !designing()) closeGroup();
      }
    });
    let rt;
    window.addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(relayoutPlaceholders, 150); });
  }

  // ---------- room planner ----------
  let planner = null;
  const designing = () => !$("#planner").hidden;
  function openPlanner(on) {
    const el = $("#planner");
    el.hidden = !on;
    document.body.classList.toggle("designing", on);
    $("#openPlanner").classList.toggle("on", on);
    store.set("planner", on);
    relayoutPlaceholders();
    keyRow();
    if (!on) return;
    if (!planner) {
      planner = Planner.create({
        TILES, SHEETS, CAT, COLS, BY_NAME, toast, copy,
        lights: { get night() { return night; }, light: (i) => LIGHT.get(i) || (LIT.has(i) ? LIGHT.get(LIT.get(i)) : null) || null, lit: (i) => LIT.get(i) ?? null, spot: (i) => SPOT.get(i) || null, glow: (i) => glow(i, LIGHT.get(i) || (LIT.has(i) ? LIGHT.get(LIT.get(i)) : null)) },
        thumb: (i, parts) => (parts && parts.length > 1 ? compEl({ parts, rep: i }, { noLabel: true }) : tileEl(i, { noLabel: true })),
        close: () => openPlanner(false),
        brushed: markBrush,
        members: (g) => GROUPS.get(g) || null,
        isFav: inReq,
        toggleFav: (name) => { toggleReq(name); if (state.selected != null && TILES[state.selected].name === name) openDetail(state.selected, false); },
      });
    }
    planner.shown();
  }
  function useBrush(idx, whole) {
    planner.setBrush(idx, whole); // calls markBrush back
  }
  // light up the catalog tile(s) of the current brush (also when it changes in the planner: R, Alt-click)
  function markBrush(idx) {
    state.brush = idx;
    document.querySelectorAll(".tile.isbrush").forEach((el) => el.classList.remove("isbrush"));
    document.querySelectorAll(`#sections .tile[data-i="${idx}"]:not(.stack)`).forEach((el) => el.classList.add("isbrush"));
  }

  // ---------- resizable panels ----------
  // Drag a bar to resize the panel next to it: the sidebar (left of its bar) or, while designing, the catalog
  // (right of its bar, with the room in the middle taking the rest). Widths are kept in this browser.
  function splitter(bar, panel, key, dir, min, maxOf) {
    const apply = (w) => { panel.style.width = Math.round(Math.max(min, Math.min(maxOf(), w))) + "px"; };
    const saved = store.get(key, null);
    if (saved) apply(saved);
    bar.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      try { bar.setPointerCapture(e.pointerId); } catch { /* synthetic pointer */ }
      const x0 = e.clientX, w0 = panel.getBoundingClientRect().width;
      bar.classList.add("drag");
      document.body.classList.add("resizing");
      const move = (ev) => apply(w0 + dir * (ev.clientX - x0));
      const up = () => {
        bar.removeEventListener("pointermove", move); bar.removeEventListener("pointerup", up); bar.removeEventListener("pointercancel", up);
        bar.classList.remove("drag"); document.body.classList.remove("resizing");
        store.set(key, panel.getBoundingClientRect().width);
        relayoutPlaceholders();
      };
      bar.addEventListener("pointermove", move);
      bar.addEventListener("pointerup", up);
      bar.addEventListener("pointercancel", up);
    });
    bar.addEventListener("dblclick", () => { panel.style.width = ""; store.set(key, null); relayoutPlaceholders(); });
  }

  async function start() {
    document.body.insertAdjacentHTML("afterbegin", Art.sprite());
    setBg(store.get("bg", "dark"));
    night = store.get("night", false);
    document.body.classList.toggle("night", night);
    $("#nightBtn").setAttribute("aria-pressed", String(night)); $("#nightBtn").textContent = night ? "☾ Night" : "☀ Day";
    const size = store.get("size", 80);
    setSize(size); $("#size").value = size;
    const names = store.get("names", false);
    $("#names").checked = names; document.body.classList.toggle("show-names", names);
    saveReq();
    saveFix();
    wire();
    splitter($("#sideSplit"), $("#sidebar"), "sideW", 1, 200, () => Math.min(520, window.innerWidth * 0.4));
    splitter($("#catSplit"), main, "catW", -1, 260, () => Math.max(260, $(".center").clientWidth - 320));
    try { await load(); }
    catch (err) { $("#stats").textContent = String(err.message || err); return; }
    renderModPicker();
    loadLights();
    const m = location.hash.match(/^#t=(.+)$/);
    const idx = m ? BY_NAME.get(decodeURIComponent(m[1])) : null;
    if (idx != null) { state.sheet = TILES[idx].s; openDetail(idx, false); }
    renderMain();
    if (store.get("planner", false)) openPlanner(true);
  }
  start();
})();
