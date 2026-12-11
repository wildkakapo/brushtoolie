/* Room planner: place catalog tiles on an isometric grid, drawn the way the game draws them.

   Every atlas cell is 96x192 and the floor square's diamond is its bottom 48px, so every sprite (floor, wall,
   couch) is drawn at the same spot for its square, like the game does. Squares are drawn back to front
   (x + y), floors first. Walls carry WallN / WallW (the square's upper-right / upper-left edge); objects carry
   Facing (N/E/S/W variants of the same CustomName are the rotations) and SpriteGridPos (one tile per square
   of a big object, "x,y" or "x,y,level"). */
window.Planner = (() => {
  "use strict";

  const SIZE = 32;              // the lot is SIZE x SIZE squares
  const LEVEL = 144;            // one storey up, in atlas pixels
  const FACES = ["N", "E", "S", "W"];
  const SAVE_KEY = "btl:plan";

  function create(api) {
    const { TILES, SHEETS, CAT, COLS, BY_NAME } = api;
    const [CW, CH] = CAT.cell;  // 96 x 192
    const TW = CW, TH = CW / 2; // the floor diamond
    const catId = (t) => CAT.categories[t.c].id;

    // ---------- what a tile is ----------
    const RANK = { floor: 0, attached: 1, wall: 2, object: 3 };
    function kindOf(idx) {
      const t = TILES[idx], p = t.p || {};
      if ("solidfloor" in p) return "floor";
      if (wallSlot(idx)) return "wall";
      if ("attachedFloor" in p || catId(t) === "rugs" || (catId(t) === "floors" && !p.Facing)) return "attached";
      return "object";
    }
    // which edge a wall tile sits on: "N", "W", "NW" (corner piece: both) or null
    function wallSlot(idx) {
      const p = TILES[idx].p;
      if (!p) return null;
      if ("WallNW" in p) return "NW";
      if ("WallN" in p || "DoorWallN" in p || "WallNTrans" in p) return "N";
      if ("WallW" in p || "DoorWallW" in p || "WallWTrans" in p) return "W";
      return null;
    }
    // which wall a piece is made for, from its props: "W" (WallW, WindowW, doorW...), "N", "NW" (corner) or null
    function sideOf(idx) {
      const p = TILES[idx].p;
      if (!p) return null;
      if ("WallNW" in p) return "NW";
      for (const k in p) if (k.length > 1 && /^[A-Za-z]+[WN]$/.test(k) && k !== "IsLow") return k.slice(-1);
      return null;
    }
    // The next piece of the same thing that isn't a turn of this one (T): a wall pattern's wall -> corner ->
    // window frame -> door frame..., kept on the same side; an item's other shapes.
    function otherPiece(idx, dir) {
      const t = TILES[idx], p = t.p || {};
      const ms = t.g ? api.members(t.g) : null;
      if (!ms || ms.length < 2) return null;
      let cands;
      if (p.Facing) {
        cands = ms.filter((j) => { const q = TILES[j].p || {}; return q.Facing === p.Facing && (q.SpriteGridPos || "0,0") === "0,0"; });
      } else {
        const sd = sideOf(idx);
        cands = sd === "W" || sd === "N" ? ms.filter((j) => { const s2 = sideOf(j); return s2 === sd || s2 === "NW" || s2 == null; })
          : sd === "NW" ? ms.filter((j) => { const s2 = sideOf(j); return s2 === "W" || s2 === "NW" || s2 == null; }) : ms;
      }
      if (!cands.includes(idx)) cands = [idx, ...cands];
      if (cands.length < 2) return null;
      return cands[(cands.indexOf(idx) + dir + cands.length) % cands.length];
    }
    const overlaps = (a, b) => a && b && (a === b || a === "NW" || b === "NW");

    // ---------- brushes: one tile, or every part of a big object ----------
    function partsOf(idx) {
      const t = TILES[idx], p = t.p || {};
      if (!p.SpriteGridPos) return [{ idx, dx: 0, dy: 0, l: 0 }];
      const best = new Map(); // grid pos -> nearest matching tile in the sheet (a sheet can hold color variants)
      for (const j of SHEETS[t.s].tiles) {
        const q = TILES[j].p;
        if (!q || !q.SpriteGridPos || q.CustomName !== p.CustomName || q.GroupName !== p.GroupName || q.Facing !== p.Facing) continue;
        if (t.g && TILES[j].g !== t.g) continue; // another color of the same thing
        const cur = best.get(q.SpriteGridPos);
        if (cur == null || Math.abs(j - idx) < Math.abs(cur - idx)) best.set(q.SpriteGridPos, j);
      }
      best.set(p.SpriteGridPos, idx);
      return [...best].map(([pos, j]) => {
        const [dx, dy, l = 0] = pos.split(",").map(Number);
        return { idx: j, dx, dy, l };
      });
    }
    // The same object turned a quarter (dir 1) or back (dir -1); null if it has no other facing.
    function rotated(idx, dir) {
      const t = TILES[idx], p = t.p || {}, sheet = SHEETS[t.s].tiles;
      if (p.Facing && FACES.includes(p.Facing)) {
        for (let k = 1; k < 4; k++) {
          const want = FACES[(FACES.indexOf(p.Facing) + dir * k + 8) % 4];
          let best = null, bestScore = Infinity;
          for (const j of sheet) {
            const q = TILES[j].p;
            if (!q || q.Facing !== want || q.CustomName !== p.CustomName || q.GroupName !== p.GroupName) continue;
            if (t.g && TILES[j].g !== t.g) continue;
            // for a big object prefer its first part, then the closest tile (keeps the color variant)
            const score = Math.abs(j - idx) + (p.SpriteGridPos && q.SpriteGridPos !== "0,0" ? 1000 : 0);
            if (score < bestScore) { best = j; bestScore = score; }
          }
          if (best != null) return best;
        }
        return null;
      }
      // its W / N twin: the nearest piece of its group on the other side (window W <-> window N...), or the other
      // half of a mirror-image pair
      const ms = t.g ? api.members(t.g) : null;
      const side = sideOf(idx);
      if (ms && (side === "W" || side === "N")) {
        const want = side === "W" ? "N" : "W";
        // pair the k-th piece of one side with the k-th of the other (sheet order), so R always turns back
        const mine = ms.filter((j) => sideOf(j) === side).sort((a, b) => a - b);
        const other = ms.filter((j) => sideOf(j) === want).sort((a, b) => a - b);
        if (other.length) return other[Math.min(mine.indexOf(idx), other.length - 1)];
      }
      if (ms && ms.length === 2 && !side) return ms[0] === idx ? ms[1] : ms[0];
      const slot = wallSlot(idx);
      if (slot === "N" || slot === "W") { // walls come in W/N pairs next to each other in the sheet
        const want = slot === "N" ? "W" : "N";
        const k = sheet.indexOf(idx);
        for (let d = 1; d <= 4; d++) {
          for (const j of [sheet[k - d], sheet[k + d]]) if (j != null && wallSlot(j) === want) return j;
        }
      }
      return null;
    }

    // ---------- the plan ----------
    // squares: key -> {f: floor tile name | null, o: [{n: tile name, g: group id (0 = single tile), l: level}]}
    let squares = new Map(), nextGroup = 1;
    const key = (x, y) => y * SIZE + x;
    const inLot = (x, y) => x >= 0 && y >= 0 && x < SIZE && y < SIZE;
    const sq = (x, y) => { const k = key(x, y); let s = squares.get(k); if (!s) squares.set(k, (s = { f: null, o: [] })); return s; };

    function serialize() {
      const out = [];
      for (const [k, s] of squares) if (s.f || s.o.length) out.push([k % SIZE, Math.floor(k / SIZE), s.f, s.o.map((o) => [o.n, o.g, o.l])]);
      return JSON.stringify({ v: 1, size: SIZE, g: nextGroup, sq: out });
    }
    function deserialize(str) {
      squares = new Map();
      nextGroup = 1;
      try {
        const d = JSON.parse(str);
        nextGroup = d.g || 1;
        for (const [x, y, f, o] of d.sq || []) {
          if (!inLot(x, y)) continue;
          squares.set(key(x, y), { f: f && BY_NAME.has(f) ? f : null, o: o.filter(([n]) => BY_NAME.has(n)).map(([n, g, l]) => ({ n, g, l: l || 0 })) });
        }
      } catch { /* empty plan */ }
    }
    let saveTimer;
    function save() {
      clearTimeout(saveTimer);
      saveTimer = setTimeout(() => { try { localStorage.setItem(SAVE_KEY, serialize()); } catch { /* full */ } }, 300);
    }

    // undo / redo: whole-plan snapshots taken before each stroke
    const undoStack = [], redoStack = [];
    function checkpoint() {
      undoStack.push(serialize());
      if (undoStack.length > 150) undoStack.shift();
      redoStack.length = 0;
    }
    function undo() { if (!undoStack.length) return; redoStack.push(serialize()); deserialize(undoStack.pop()); changed(); }
    function redo() { if (!redoStack.length) return; undoStack.push(serialize()); deserialize(redoStack.pop()); changed(); }
    function changed() { save(); dirty(); updateCount(); }

    function placeTile(idx, x, y, l, g) {
      if (!inLot(x, y)) return false;
      const name = TILES[idx].name, s = sq(x, y), kind = kindOf(idx);
      if (kind === "floor") { if (s.f === name) return false; s.f = name; return true; }
      const last = s.o[s.o.length - 1];
      if (last && last.n === name && !g) return false; // dragging over a square that already has it
      if (kind === "wall") {
        const slot = wallSlot(idx);
        s.o = s.o.filter((o) => !(o.l === (l || 0) && kindOf(BY_NAME.get(o.n)) === "wall" && overlaps(wallSlot(BY_NAME.get(o.n)), slot)));
      }
      s.o.push({ n: name, g: g || 0, l: l || 0 });
      return true;
    }
    function placeBrush(x, y) {
      const parts = brush.parts;
      const g = parts.length > 1 ? nextGroup++ : 0;
      let any = false;
      for (const p of parts) any = placeTile(p.idx, x + p.dx, y + p.dy, p.l, g) || any;
      return any;
    }
    // remove the top thing on a square (a whole big object if it's part of one), or its floor
    function eraseAt(x, y) {
      const s = squares.get(key(x, y));
      if (!s) return false;
      if (s.o.length) {
        const top = s.o[s.o.length - 1];
        if (top.g) for (const other of squares.values()) other.o = other.o.filter((o) => o.g !== top.g);
        else s.o.pop();
        return true;
      }
      if (s.f) { s.f = null; return true; }
      return false;
    }
    function topTile(x, y) {
      const s = squares.get(key(x, y));
      if (!s) return null;
      const n = s.o.length ? s.o[s.o.length - 1].n : s.f;
      return n ? BY_NAME.get(n) : null;
    }

    // ---------- DOM ----------
    const root = document.getElementById("planner");
    root.innerHTML = `
      <div class="pl-bar">
        <div class="pl-brush" title="Current brush: click a tile in the catalog to change it"><div class="pl-thumb"></div><div class="pl-bname"></div></div>
        <button class="btn small pl-fav" data-act="fav" title="Add the brush tile to your favorites" hidden>☆ Favorite</button>
        <div class="pl-tools">
          <button class="btn small" data-act="rotate" title="Rotate the brush (R, Shift+R the other way)">⟳ Rotate</button>
          <button class="btn small" data-act="piece" title="Next piece of the same thing: wall, corner, window frame, door frame… (T, Shift+T back)">⇄ Piece</button>
          <button class="btn small" data-act="erase" title="Eraser (E). Right-click always erases">⌫ Erase</button>
          <button class="btn small" data-act="pick" title="Pipette (I): click something in the room to paint with it. Alt-click also picks">⌖ Pipette</button>
          <span class="pl-sep"></span>
          <button class="btn small" data-act="undo" title="Undo (Ctrl/⌘+Z)">↶</button>
          <button class="btn small" data-act="redo" title="Redo (Shift+Ctrl/⌘+Z)">↷</button>
          <span class="pl-sep"></span>
          <button class="btn small" data-act="grid" title="Show the grid (G)">Grid</button>
          <button class="btn small" data-act="fit" title="Fit the room in view (F)">Fit</button>
          <span class="pl-sep"></span>
          <button class="btn small" data-act="names" title="Copy the names of every tile in the room">Copy tile names</button>
          <button class="btn small" data-act="png" title="Download the room as a picture">Save picture</button>
          <button class="btn small ghost danger" data-act="clear" title="Start over">Clear</button>
        </div>
        <span class="pl-count muted"></span>
        <button class="x pl-close" data-act="close" aria-label="Close the planner" title="Close the planner">×</button>
      </div>
      <div class="pl-stage"><canvas></canvas>
        <div class="pl-help"><span class="pl-help-mouse">Pick a tile in the catalog · click to place, drag to paint · right-click removes · <b>R</b> rotates · <b>T</b> toggles pieces · <b>I</b> pipette (or <b>Alt</b>-click) picks up · scroll zooms · <b>Space</b>/middle-drag pans</span><span class="pl-help-touch">Tap a tile in the catalog, then tap here to place it · drag paints · <b>two fingers</b> pan and zoom · <b>Erase</b> removes · <b>Pipette</b> picks up</span></div>
      </div>
`;
    const stage = root.querySelector(".pl-stage");
    const canvas = root.querySelector("canvas");
    const ctx = canvas.getContext("2d");

    // ---------- view ----------
    const cam = { ox: 0, oy: 0, z: 0.5 };
    let showGrid = true, tool = "brush", hover = null, needsDraw = false, fitted = false;
    let brush = { idx: null, parts: [] };

    const corner = (c, x, y) => [c.ox + (x - y) * (TW / 2) * c.z, c.oy + (x + y) * (TH / 2) * c.z];
    function squareAt(mx, my) {
      const X = (mx - cam.ox) / ((TW / 2) * cam.z), Y = (my - cam.oy) / ((TH / 2) * cam.z);
      return [Math.floor((X + Y) / 2), Math.floor((Y - X) / 2)];
    }
    function fit() {
      const w = stage.clientWidth, h = stage.clientHeight;
      if (!w || !h) return;
      // the lot is a diamond SIZE*TW wide and SIZE*TH tall (+ room for tall sprites above the back corner)
      cam.z = Math.min(w / (SIZE * TW * 1.05), h / (SIZE * TH * 1.05 + CH * 0.6));
      cam.ox = w / 2;
      cam.oy = (h - SIZE * TH * cam.z) / 2 + CH * 0.3 * cam.z;
      dirty();
    }
    function resize() {
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.round(stage.clientWidth * dpr);
      canvas.height = Math.round(stage.clientHeight * dpr);
      if (!fitted && stage.clientWidth) { fitted = true; fit(); }
      dirty();
    }
    new ResizeObserver(resize).observe(stage);

    // ---------- drawing ----------
    const atlases = new Map();
    function atlas(file) {
      let img = atlases.get(file);
      if (!img) {
        img = new Image();
        img.onload = dirty;
        img.src = "data/atlas/" + encodeURIComponent(file);
        atlases.set(file, img);
      }
      return img;
    }
    function drawTile(c, g, idx, x, y, l) {
      if (api.lights && api.lights.night) { const on = api.lights.lit(idx); if (on != null) idx = on; } // its lit version
      const t = TILES[idx], img = atlas(SHEETS[t.s].file);
      if (!img.complete || !img.naturalWidth) return;
      const col = t.pos % COLS, row = Math.floor(t.pos / COLS);
      const [sx, sy] = corner(c, x, y);
      g.drawImage(img, col * CW, row * CH, CW, CH, sx - (CW / 2) * c.z, sy - (CH - TH) * c.z - l * LEVEL * c.z, CW * c.z, CH * c.z);
    }
    function diamond(c, g, x, y, w = 1, h = 1) {
      const a = corner(c, x, y), b = corner(c, x + w, y), d = corner(c, x + w, y + h), e = corner(c, x, y + h);
      g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.lineTo(...d); g.lineTo(...e); g.closePath();
    }
    // draw order: back to front by x + y; inside a square floor, rugs, walls, then objects as placed
    function ordered() {
      return [...squares.entries()].filter(([, s]) => s.f || s.o.length)
        .map(([k, s]) => ({ x: k % SIZE, y: Math.floor(k / SIZE), s }))
        .sort((a, b) => a.x + a.y - (b.x + b.y) || a.x - b.x);
    }
    function drawScene(g, c, opts) {
      const list = ordered();
      if (opts.lot) {
        diamond(c, g, 0, 0, SIZE, SIZE);
        g.fillStyle = "#2b3a2c"; g.fill();
        if (opts.grid) {
          g.strokeStyle = "rgba(255,255,255,.07)"; g.lineWidth = 1;
          g.beginPath();
          for (let i = 0; i <= SIZE; i++) {
            g.moveTo(...corner(c, i, 0)); g.lineTo(...corner(c, i, SIZE));
            g.moveTo(...corner(c, 0, i)); g.lineTo(...corner(c, SIZE, i));
          }
          g.stroke();
        }
        diamond(c, g, 0, 0, SIZE, SIZE);
        g.strokeStyle = "rgba(224,189,99,.45)"; g.lineWidth = 1.5; g.stroke();
      }
      for (const { x, y, s } of list) if (s.f) drawTile(c, g, BY_NAME.get(s.f), x, y, 0);
      const ghost = opts.ghost;
      for (const { x, y, s } of list) {
        const objs = s.o.map((o, i) => ({ o, i, idx: BY_NAME.get(o.n) }))
          .sort((a, b) => RANK[kindOf(a.idx)] - RANK[kindOf(b.idx)] || a.o.l - b.o.l || a.i - b.i);
        for (const { o, idx } of objs) drawTile(c, g, idx, x, y, o.l);
      }
      if (ghost) {
        g.globalAlpha = 0.7;
        for (const p of ghost.parts) if (inLot(ghost.x + p.dx, ghost.y + p.dy)) drawTile(c, g, p.idx, ghost.x + p.dx, ghost.y + p.dy, p.l);
        g.globalAlpha = 1;
      }
    }
    // ---------- night ----------
    // A dark blue layer over the room with a pool of light cut out around every lamp (and around every lit sign),
    // squashed to lie on the floor, then the lights' own colors added on top.
    let darkCv = null;
    function nightPass(g, c, onlyDrawn) {
      const L = api.lights;
      if (!L || !L.night) return;
      const src = [];
      for (const { x, y, s } of ordered()) {
        for (const o of s.o) {
          const idx = BY_NAME.get(o.n);
          if (idx == null) continue;
          const lt = L.light(idx), spot = L.spot(idx);
          if (lt) src.push({ x, y, l: o.l, rgb: L.glow(idx), rad: lt[3], spot });
          else if (L.lit(idx) != null) src.push({ x, y, l: o.l, rgb: L.glow(idx), rad: 1.2, sign: true, spot });
        }
      }
      const W = g.canvas.width, H = g.canvas.height;
      if (!W || !H) return; // the planner is closed or hidden
      if (!darkCv) darkCv = document.createElement("canvas");
      if (darkCv.width !== W || darkCv.height !== H) { darkCv.width = W; darkCv.height = H; }
      const d = darkCv.getContext("2d");
      d.setTransform(1, 0, 0, 1, 0, 0);
      d.globalCompositeOperation = "source-over";
      d.clearRect(0, 0, W, H);
      d.fillStyle = "rgba(4, 8, 24, .74)";
      d.fillRect(0, 0, W, H);
      d.setTransform(g.getTransform());
      d.globalCompositeOperation = "destination-out";
      const pool = (ctx, cx, cy, R, squash, stops) => {
        ctx.save(); ctx.translate(cx, cy); ctx.scale(1, squash);
        const gr = ctx.createRadialGradient(0, 0, 0, 0, 0, R);
        for (const [at, col] of stops) gr.addColorStop(at, col);
        ctx.fillStyle = gr; ctx.fillRect(-R, -R, 2 * R, 2 * R); ctx.restore();
      };
      // where on screen the light comes from: the spot in its sprite (bulb, shade, tube), else partway up the square
      const bulb = (p) => {
        const [sx, sy] = corner(c, p.x, p.y), lift = p.l * LEVEL * c.z;
        if (!p.spot) return [sx, sy + TH / 2 * c.z - lift - 70 * c.z];
        return [sx - (CW / 2) * c.z + p.spot[0] * c.z, sy - (CH - TH) * c.z - lift + p.spot[1] * c.z];
      };
      for (const p of src) {
        const [fx, fy] = corner(c, p.x + 0.5, p.y + 0.5);
        const lift = p.l * LEVEL * c.z, [bx, by] = bulb(p);
        const R = Math.max(1.2, Math.min(p.rad, 14)) * TW * 0.55 * c.z;
        if (!p.sign) pool(d, fx, fy - lift, R, 0.5, [[0, "rgba(0,0,0,.95)"], [0.45, "rgba(0,0,0,.6)"], [1, "rgba(0,0,0,0)"]]);
        // the lamp or sign itself shines, brightest at the bulb
        pool(d, bx, by, (p.sign ? 70 : 46) * c.z, 1, [[0, "rgba(0,0,0,1)"], [0.5, "rgba(0,0,0,.8)"], [1, "rgba(0,0,0,0)"]]);
      }
      g.save();
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.globalCompositeOperation = onlyDrawn ? "source-atop" : "source-over";
      g.drawImage(darkCv, 0, 0);
      g.restore();
      g.save();
      g.globalCompositeOperation = onlyDrawn ? "source-atop" : "lighter";
      for (const p of src) {
        const [fx, fy] = corner(c, p.x + 0.5, p.y + 0.5);
        const lift = p.l * LEVEL * c.z, [r, gg, b] = p.rgb, [bx, by] = bulb(p);
        const R = Math.max(1.2, Math.min(p.rad, 14)) * TW * 0.55 * c.z;
        if (!p.sign) pool(g, fx, fy - lift, R, 0.5, [[0, `rgba(${r},${gg},${b},.28)`], [1, `rgba(${r},${gg},${b},0)`]]);
        pool(g, bx, by, 70 * c.z, 1, [[0, `rgba(${r},${gg},${b},.3)`], [0.4, `rgba(${r},${gg},${b},.12)`], [1, `rgba(${r},${gg},${b},0)`]]);
      }
      g.restore();
    }
    function draw() {
      needsDraw = false;
      const dpr = window.devicePixelRatio || 1;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.imageSmoothingQuality = "high";
      let ghost = null;
      if (hover && inLot(...hover)) {
        if (tool === "brush" && brush.idx != null && !panning) ghost = { x: hover[0], y: hover[1], parts: brush.parts };
        // footprint of what the click will touch
        let w = 1, h = 1;
        if (ghost) for (const p of brush.parts) { w = Math.max(w, p.dx + 1); h = Math.max(h, p.dy + 1); }
        diamond(cam, ctx, hover[0], hover[1], w, h);
        ctx.fillStyle = tool === "erase" ? "rgba(220,80,70,.28)" : tool === "pick" ? "rgba(90,170,240,.25)" : "rgba(224,189,99,.18)";
        ctx.fill();
      }
      drawScene(ctx, cam, { lot: true, grid: showGrid, ghost });
      nightPass(ctx, cam, false);
      if (hover && inLot(...hover)) {
        diamond(cam, ctx, hover[0], hover[1]);
        ctx.strokeStyle = tool === "erase" ? "#e06a5a" : tool === "pick" ? "#6cb8f5" : "#f3d27a"; ctx.lineWidth = 1.5; ctx.stroke();
      }
    }
    function dirty() { if (!needsDraw) { needsDraw = true; requestAnimationFrame(draw); } }

    // ---------- input ----------
    let panning = null, stroke = null, spaceDown = false;
    const pos = (e) => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };

    // touch: one finger paints, two fingers pan and pinch-zoom
    const touches = new Map();
    let pinch = null, touchLock = false;  // touchLock: a two-finger gesture happened, ignore fingers until all lift
    function cancelStroke() {
      if (!stroke) return;
      if (stroke.any) { deserialize(undoStack.pop()); changed(); } else undoStack.pop();
      stroke = null;
    }
    function pinchState() {
      const [a, b] = [...touches.values()];
      return { cx: (a[0] + b[0]) / 2, cy: (a[1] + b[1]) / 2, d: Math.max(1, Math.hypot(a[0] - b[0], a[1] - b[1])) };
    }

    canvas.addEventListener("contextmenu", (e) => e.preventDefault());
    canvas.addEventListener("pointerdown", (e) => {
      try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic pointer */ }
      const [mx, my] = pos(e);
      if (e.pointerType === "touch") {
        touches.set(e.pointerId, [mx, my]);
        if (touches.size === 2) {
          cancelStroke(); touchLock = true; hover = null;
          const s = pinchState(); pinch = { ...s, z: cam.z, ox: cam.ox, oy: cam.oy }; dirty(); return;
        }
        if (touches.size > 2 || touchLock) return;
      }
      if (e.button === 1 || (e.button === 0 && spaceDown)) { panning = { mx, my, ox: cam.ox, oy: cam.oy }; canvas.classList.add("panning"); return; }
      const [x, y] = squareAt(mx, my);
      if (e.button === 0 && (e.altKey || tool === "pick")) { pickAt(x, y); return; }
      const mode = e.button === 2 || tool === "erase" ? "erase" : "brush";
      if (mode === "brush" && brush.idx == null) { api.toast("Pick a tile in the catalog first"); return; }
      checkpoint();
      stroke = { mode, last: null, any: false, single: brush.parts.length === 1 };
      strokeAt(x, y);
    });
    function strokeAt(x, y) {
      const k = `${x},${y}`;
      if (!stroke || stroke.last === k || !inLot(x, y)) return;
      stroke.last = k;
      const did = stroke.mode === "erase" ? eraseAt(x, y) : placeBrush(x, y);
      stroke.any = did || stroke.any;
      if (did) changed();
    }
    canvas.addEventListener("pointermove", (e) => {
      const [mx, my] = pos(e);
      if (e.pointerType === "touch" && touches.has(e.pointerId)) {
        touches.set(e.pointerId, [mx, my]);
        if (pinch && touches.size === 2) {
          const s = pinchState();
          const z = Math.min(3, Math.max(0.15, pinch.z * s.d / pinch.d));
          // keep the spot that was under the fingers' midpoint under it
          cam.ox = s.cx - ((pinch.cx - pinch.ox) * z) / pinch.z;
          cam.oy = s.cy - ((pinch.cy - pinch.oy) * z) / pinch.z;
          cam.z = z; dirty(); return;
        }
        if (touchLock) return;
      }
      if (panning) { cam.ox = panning.ox + mx - panning.mx; cam.oy = panning.oy + my - panning.my; dirty(); return; }
      const sqr = squareAt(mx, my);
      if (!hover || hover[0] !== sqr[0] || hover[1] !== sqr[1]) { hover = sqr; dirty(); }
      // drag paints single tiles; big objects go down once per click
      if (stroke && (stroke.mode === "erase" || stroke.single)) strokeAt(...sqr);
    });
    const end = (e) => {
      if (e && e.pointerType === "touch") {
        touches.delete(e.pointerId);
        if (touches.size < 2) pinch = null;
        if (!touches.size) { touchLock = false; hover = null; dirty(); }
      }
      if (stroke && !stroke.any) undoStack.pop(); // nothing changed: drop the snapshot
      stroke = null;
      if (panning) { panning = null; canvas.classList.remove("panning"); }
    };
    canvas.addEventListener("pointerup", end);
    canvas.addEventListener("pointercancel", end);
    canvas.addEventListener("pointerleave", () => { hover = null; dirty(); });
    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      const [mx, my] = pos(e);
      if (!e.ctrlKey && Math.abs(e.deltaX) > 0) { cam.ox -= e.deltaX; cam.oy -= e.deltaY; dirty(); return; } // trackpad pan
      const f = Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015));
      const z = Math.min(3, Math.max(0.15, cam.z * f));
      cam.ox = mx - ((mx - cam.ox) * z) / cam.z;
      cam.oy = my - ((my - cam.oy) * z) / cam.z;
      cam.z = z;
      dirty();
    }, { passive: false });

    function onKey(e) {
      if (root.hidden || /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return;
      if (e.key === " ") { spaceDown = e.type === "keydown"; canvas.classList.toggle("can-pan", spaceDown); if (e.target === document.body) e.preventDefault(); return; }
      if (e.type !== "keydown") return;
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? redo() : undo(); return; }
      if (mod && e.key.toLowerCase() === "y") { e.preventDefault(); redo(); return; }
      if (mod || e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === "r") rotateBrush(e.shiftKey ? -1 : 1);
      else if (k === "t") pieceBrush(e.shiftKey ? -1 : 1);
      else if (k === "e") setTool(tool === "erase" ? "brush" : "erase");
      else if (k === "i") setTool(tool === "pick" ? "brush" : "pick");
      else if (k === "b") setTool("brush");
      else if (k === "g") { showGrid = !showGrid; syncButtons(); dirty(); }
      else if (k === "f") fit();
      else return;
      e.preventDefault();
    }
    document.addEventListener("keydown", onKey);
    document.addEventListener("keyup", onKey);

    // ---------- toolbar ----------
    function setTool(t) { tool = t; syncButtons(); dirty(); }
    function syncButtons() {
      root.querySelector('[data-act="erase"]').classList.toggle("on", tool === "erase");
      root.querySelector('[data-act="pick"]').classList.toggle("on", tool === "pick");
      canvas.classList.toggle("picking", tool === "pick");
      root.querySelector('[data-act="grid"]').classList.toggle("on", showGrid);
      canvas.classList.toggle("erasing", tool === "erase");
    }
    // A pieced-together picture (mural, floor pattern; t.a = [dx, dy, level]) as one brush: every piece of it that
    // faces the same way as idx, or null if idx isn't part of one.
    // (t.a[3] numbers the versions of a pieced-together object or sign; a mural's versions are its W and N faces)
    const faceOf = (i) => { const b = TILES[i].b || [0, 0, 0, 0]; return b[1] >= 100 ? "F" : b[0] <= 2 ? "W" : "N"; };
    const compKey = (i) => (TILES[i].a.length > 3 ? `k${TILES[i].a[3]}` : faceOf(i));
    function wholeParts(idx) {
      const t = TILES[idx], ms = t.a && t.g ? api.members(t.g) : null;
      if (!ms) return null;
      const parts = ms.filter((j) => TILES[j].a && compKey(j) === compKey(idx)).map((j) => { const [dx, dy, l] = TILES[j].a; return { idx: j, dx, dy, l }; });
      return parts.length > 1 ? parts : null;
    }
    // pipette: the topmost thing on the square becomes the brush, then back to painting
    function pickAt(x, y) {
      const t = inLot(x, y) ? topTile(x, y) : null;
      if (t == null) { api.toast("Nothing there to pick up"); return; }
      setBrush(t);
      const p = TILES[t].p || {};
      api.toast(`⌖ Picked ${p.CustomName ? [p.GroupName, p.CustomName].filter(Boolean).join(" ") : TILES[t].name}`);
    }
    function setBrush(idx, whole) {
      const all = whole ? wholeParts(idx) : null;
      brush = { idx, parts: all || partsOf(idx), whole: !!all };
      const t = TILES[idx], p = t.p || {};
      const thumb = root.querySelector(".pl-thumb");
      thumb.textContent = "";
      thumb.append(api.thumb(idx, brush.whole ? brush.parts : null));
      const label = p.CustomName ? [p.GroupName, p.CustomName].filter(Boolean).join(" ") : t.name;
      const extra = [brush.whole ? `whole picture, ${brush.parts.length} pieces` : brush.parts.length > 1 ? `${brush.parts.length} squares` : null, p.Facing ? `facing ${p.Facing}` : null].filter(Boolean).join(" · ");
      root.querySelector(".pl-bname").innerHTML = "";
      root.querySelector(".pl-bname").append(
        Object.assign(document.createElement("b"), { textContent: label }),
        Object.assign(document.createElement("span"), { textContent: extra ? `${t.name} · ${extra}` : t.name }));
      if (tool !== "brush") setTool("brush");
      syncFav();
      dirty();
      api.brushed(idx);
    }
    // the star next to the brush: add / remove the brush tile from the favorites list
    function syncFav() {
      const b = root.querySelector(".pl-fav");
      b.hidden = brush.idx == null;
      if (brush.idx == null) return;
      const on = api.isFav(TILES[brush.idx].name);
      b.textContent = on ? "★ In favorites" : "☆ Favorite";
      b.classList.toggle("on", on);
    }
    function rotateBrush(dir) {
      if (brush.idx == null) return;
      if (brush.whole) { // a mural: its version for the other wall; a pieced-together object: its next version
        const key = compKey(brush.idx), keys = [];
        for (const j of api.members(TILES[brush.idx].g)) {
          if (!TILES[j].a || compKey(j) === "F" || keys.some(([k]) => k === compKey(j)) || !wholeParts(j)) continue;
          keys.push([compKey(j), j]);
        }
        keys.sort((a, b) => (a[0] < b[0] ? -1 : 1));
        const at = keys.findIndex(([k]) => k === key);
        if (keys.length < 2 || at < 0) { api.toast(key[0] === "k" ? "This only comes one way round" : "This picture only comes for one wall"); return; }
        setBrush(keys[(at + (dir < 0 ? keys.length - 1 : 1)) % keys.length][1], true);
        return;
      }
      const r = rotated(brush.idx, dir);
      if (r == null) { api.toast("This piece has no other facings"); return; }
      setBrush(r);
    }
    function pieceBrush(dir) {
      if (brush.idx == null) return;
      if (brush.whole) { setBrush(brush.idx); api.toast("Painting single pieces: T steps through them"); return; }
      const n = otherPiece(brush.idx, dir);
      if (n == null) { api.toast(rotated(brush.idx, 1) != null ? "No other pieces: R turns it" : "This piece has no other pieces"); return; }
      setBrush(n);
    }
    function updateCount() {
      let n = 0;
      for (const s of squares.values()) n += (s.f ? 1 : 0) + s.o.length;
      root.querySelector(".pl-count").textContent = n ? `${n.toLocaleString()} tiles placed` : "";
    }
    function usedNames() {
      const names = new Set();
      for (const s of squares.values()) { if (s.f) names.add(s.f); for (const o of s.o) names.add(o.n); }
      return [...names].sort();
    }
    function exportPng() {
      const list = ordered();
      if (!list.length) { api.toast("The room is empty"); return; }
      const c0 = { ox: 0, oy: 0, z: 1 };
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const { x, y, s } of list) {
        const [sx, sy] = corner(c0, x, y);
        const top = Math.max(0, ...s.o.map((o) => o.l)) * LEVEL;
        x0 = Math.min(x0, sx - CW / 2); x1 = Math.max(x1, sx + CW / 2);
        y0 = Math.min(y0, sy - (CH - TH) - top); y1 = Math.max(y1, sy + TH);
      }
      const pad = 16, out = document.createElement("canvas");
      out.width = Math.ceil(x1 - x0 + pad * 2); out.height = Math.ceil(y1 - y0 + pad * 2);
      const g = out.getContext("2d");
      drawScene(g, { ox: pad - x0, oy: pad - y0, z: 1 }, { lot: false });
      nightPass(g, { ox: pad - x0, oy: pad - y0, z: 1 }, true);
      out.toBlob((blob) => {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "brushtoolie-room.png";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 4000);
      });
    }
    root.querySelector(".pl-bar").addEventListener("click", (e) => {
      const act = e.target.closest("[data-act]")?.dataset.act;
      if (act === "fav") { if (brush.idx != null) { api.toggleFav(TILES[brush.idx].name); syncFav(); } }
      else if (act === "rotate") rotateBrush(1);
      else if (act === "piece") pieceBrush(1);
      else if (act === "erase") setTool(tool === "erase" ? "brush" : "erase");
      else if (act === "pick") setTool(tool === "pick" ? "brush" : "pick");
      else if (act === "undo") undo();
      else if (act === "redo") redo();
      else if (act === "grid") { showGrid = !showGrid; syncButtons(); dirty(); }
      else if (act === "fit") fit();
      else if (act === "names") { const n = usedNames(); n.length ? api.copy(n.join("\n"), `${n.length} tile names copied`) : api.toast("The room is empty"); }
      else if (act === "png") exportPng();
      else if (act === "clear") { if (squares.size && confirm("Clear the whole room?")) { checkpoint(); squares = new Map(); changed(); } }
      else if (act === "close") api.close();
    });

    // ---------- start ----------
    deserialize(localStorage.getItem(SAVE_KEY) || "{}");
    syncButtons();
    updateCount();
    root.querySelector(".pl-bname").innerHTML = "<b>No brush yet</b><span>Click any tile in the catalog</span>";

    return {
      setBrush,
      hasBrush: () => brush.idx != null,
      syncFav,
      shown: resize,
      refresh: () => dirty(),
    };
  }

  return { create };
})();
