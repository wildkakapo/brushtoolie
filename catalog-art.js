/* Icons and the two Sims-style picker diagrams (house cutaway for Build, floor plan for Rooms). */
window.CatalogArt = (() => {
  "use strict";

  // 24x24 stroke icons, drawn with currentColor.
  const ICONS = {
    // views
    build: '<path d="M14.5 3.5l6 6-2.5 2.5-6-6z"/><path d="M12 6L3.5 14.5a1.5 1.5 0 000 2.1l3.9 3.9a1.5 1.5 0 002.1 0L18 12"/>',
    rooms: '<path d="M5 11V8.5A2.5 2.5 0 017.5 6h9A2.5 2.5 0 0119 8.5V11"/><path d="M3 11.5A1.5 1.5 0 014.5 10h0A1.5 1.5 0 016 11.5V13h12v-1.5a1.5 1.5 0 013 0V18H3z"/><path d="M5 18v2M19 18v2"/>',
    mods: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>',
    // build pieces
    walls: '<rect x="3" y="5" width="18" height="14" rx="1"/><path d="M3 9.7h18M3 14.3h18M9 5v4.7M15 5v4.7M6 9.7v4.6M12 9.7v4.6M18 9.7v4.6M9 14.3V19M15 14.3V19"/>',
    floors: '<path d="M12 5l9 5-9 5-9-5z"/><path d="M7.5 7.5l9 5M16.5 7.5l-9 5"/><path d="M3 10v3l9 5 9-5v-3"/>',
    doors: '<path d="M6 21V4a1 1 0 011-1h10a1 1 0 011 1v17"/><path d="M3 21h18"/><circle cx="15" cy="12.5" r="1"/>',
    windows: '<rect x="4" y="4" width="16" height="16" rx="1"/><path d="M12 4v16M4 12h16"/>',
    roofs: '<path d="M2.5 13L12 4.5l9.5 8.5"/><path d="M15.5 7.5V4h2.5v5.8"/><path d="M5.5 11v9h13v-9"/>',
    stairs: '<path d="M3 20h5v-4.5h4.5V11H17V6.5h4"/><path d="M3 20V16"/>',
    fences: '<path d="M5 21V7.5L6.5 5 8 7.5V21M11 21V7.5L12.5 5 14 7.5V21M17 21V7.5L18.5 5 20 7.5V21"/><path d="M3 11h18M3 17h18"/>',
    plants: '<path d="M12 21v-6"/><path d="M12 15a5.5 5.5 0 01-5.5-5.5C6.5 6.5 9 4 12 3c3 1 5.5 3.5 5.5 6.5A5.5 5.5 0 0112 15z"/><path d="M8 21h8"/>',
    street: '<path d="M8 21h8M12 21V5.5a2.5 2.5 0 012.5-2.5H17"/><path d="M15 3v2.5a1.5 1.5 0 003 0V3"/>',
    overlays: '<path d="M5 3h14v7c-1 1.5-2 1.5-2.5 0s-1.5 4-3 3-1-3-2.5-2-1.5 5-3 4S6.5 11 5 12z"/><path d="M9 21h.01M15 18h.01"/>',
    // functions (buy types)
    seating: '<path d="M7 4h10v8H7z"/><path d="M5 12h14v3H5zM7 15v5M17 15v5"/>',
    tables: '<path d="M3 8h18M5 8v12M19 8v12M8 8v5h8V8"/>',
    beds: '<path d="M3 18V7M3 13h18v5M21 18v-5"/><path d="M6 13v-2a1 1 0 011-1h4a1 1 0 011 1v2"/>',
    storage: '<rect x="5" y="3" width="14" height="18" rx="1"/><path d="M5 9h14M5 15h14M10 6h4M10 12h4M10 18h4"/>',
    kitchen: '<path d="M5 10h14v7a3 3 0 01-3 3H8a3 3 0 01-3-3z"/><path d="M3 10h2M19 10h2M9.5 7c0-1.2 1-1.2 1-2.5M13.5 7c0-1.2 1-1.2 1-2.5"/>',
    bathroom: '<path d="M3 12h18v2.5a4.5 4.5 0 01-4.5 4.5h-9A4.5 4.5 0 013 14.5z"/><path d="M6 12V6a2 2 0 014 0M7 19l-1 2M17 19l1 2"/>',
    electronics: '<rect x="3" y="5" width="18" height="12" rx="1"/><path d="M8 21h8M12 17v4"/>',
    lighting: '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 00-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0012 3z"/>',
    curtains: '<path d="M3 4h18M5 4v16c2-1 3-4 3-8S6.5 6 5 4zM19 4v16c-2-1-3-4-3-8s1.5-6 3-8z"/>',
    rugs: '<path d="M12 6l9 5-9 5-9-5z"/><path d="M7.5 8.5l9 5M3 11v0M5 12.1l-1.5.9M19 12.1l1.5.9"/>',
    paintings: '<rect x="3" y="5" width="18" height="14" rx="1"/><path d="M3 16l5-5 4 4 3-3 6 6"/><circle cx="15.5" cy="9" r="1.5"/>',
    decor: '<path d="M9 3h6l-1 3a5 5 0 013 4.6V17a4 4 0 01-4 4h-2a4 4 0 01-4-4v-6.4A5 5 0 0110 6z"/>',
    signs: '<path d="M12 21V11"/><rect x="4" y="3" width="16" height="8" rx="1"/><path d="M8 7h8"/>',
    fun: '<path d="M6.5 8.5h11a4.5 4.5 0 014.5 4.5v.5a3 3 0 01-5.3 1.9L15 13.5H9l-1.7 1.9A3 3 0 012 13.5V13a4.5 4.5 0 014.5-4.5z"/><path d="M7.5 10.5v4M5.5 12.5h4M16 11.5h.01M18 13.5h.01"/>',
    industrial: '<path d="M3 21V11l5 3v-3l5 3V8l5 3V4h3v17z"/><path d="M3 21h18"/>',
    animals: '<circle cx="7" cy="9" r="1.8"/><circle cx="17" cy="9" r="1.8"/><circle cx="10" cy="5.5" r="1.8"/><circle cx="14" cy="5.5" r="1.8"/><path d="M12 12c-3 0-5.5 3.5-5.5 6 0 1.7 1.5 2.5 3 2.2 1-.2 1.7-.7 2.5-.7s1.5.5 2.5.7c1.5.3 3-.5 3-2.2 0-2.5-2.5-6-5.5-6z"/>',
    crafting: '<path d="M4 9h11l-1.5 3H9.5L8 15h7l1 3H6l1-3 1.5-3H6.5z"/><path d="M15 9l5-2v4l-5-2"/><path d="M5 21h13"/>',
    other: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8.5 12h.01M12 12h.01M15.5 12h.01"/>',
    // rooms
    living: '<path d="M5 11V8.5A2.5 2.5 0 017.5 6h9A2.5 2.5 0 0119 8.5V11"/><path d="M3 11.5A1.5 1.5 0 014.5 10h0A1.5 1.5 0 016 11.5V13h12v-1.5a1.5 1.5 0 013 0V18H3z"/><path d="M5 18v2M19 18v2"/>',
    bedroom: '<path d="M3 18V7M3 13h18v5M21 18v-5"/><path d="M6 13v-2a1 1 0 011-1h4a1 1 0 011 1v2"/>',
    kids: '<rect x="3.5" y="12" width="8" height="8" rx="1"/><rect x="12.5" y="12" width="8" height="8" rx="1"/><rect x="8" y="4" width="8" height="8" rx="1"/><path d="M11 7l2 2M13 7l-2 2"/>',
    dining: '<path d="M7 3v7M5 3v4.5a2 2 0 004 0V3M7 10v11"/><path d="M17 21V3c-2 0-3.5 3-3.5 7.5H17"/>',
    office: '<rect x="3" y="4" width="18" height="12" rx="1"/><path d="M8 20h8M12 16v4"/>',
    garage: '<path d="M14.7 6.3a4 4 0 00-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 005.4-5.4l-2.5 2.5-2.4-.6-.6-2.4z"/>',
    garden: '<circle cx="12" cy="7.5" r="3"/><path d="M12 10.5V21"/><path d="M12 17c-3 0-5-2-5-4 3 0 5 2 5 4zM12 15c3 0 5-2 5-4-3 0-5 2-5 4z"/>',
    shop: '<path d="M5 8h14l-1 13H6z"/><path d="M9 8V6a3 3 0 016 0v2"/>',
    restaurant: '<path d="M5 4h14l-7 8z"/><path d="M12 12v8M8 20h8"/>',
    medical: '<path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z"/>',
    public: '<path d="M3 21h18M4 10h16M12 3l9 5H3zM6 10v9M10 10v9M14 10v9M18 10v9"/>',
    military: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    structure: '<path d="M3 11l9-7 9 7"/><path d="M5 9.5V20h14V9.5"/><path d="M9 20v-6h6v6"/>',
    cyberpunk: '<path d="M13 2L4.5 13.5H11L10 22l8.5-11.5H12z"/>',
    unsorted: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8.5 12h.01M12 12h.01M15.5 12h.01"/>',
    // added with the hand-labelled sorting
    vehicles: '<path d="M3 16v-3l2-5h10l4 5h2v3z"/><circle cx="7" cy="16.5" r="2"/><circle cx="17" cy="16.5" r="2"/><path d="M6 13h13M10 8v5"/>',
    shopfit: '<path d="M4 21V4M20 21V4M4 8h16M4 14h16M4 20h16"/><path d="M7 8V6h3v2M13 14v-3h4v3M7 20v-2h3v2"/>',
    clutter: '<path d="M3 20h18"/><path d="M4 20l2-6h5l2 6M11 20l3-9h5l2 9"/><path d="M7 14l1.5-3h3"/>',
    hotel: '<path d="M3 20V9h18v11M3 14h18"/><path d="M7 9V6h10v3"/><circle cx="7.5" cy="11.5" r="1"/>',
    pool: '<path d="M3 17c1.5 1 3 1 4.5 0s3-1 4.5 0 3 1 4.5 0 3-1 4.5 0M3 21c1.5 1 3 1 4.5 0s3-1 4.5 0 3 1 4.5 0 3-1 4.5 0"/><path d="M8 15V5a2 2 0 014 0M14 15V5a2 2 0 014 0M8 9h6"/>',
    church: '<path d="M12 2v5M10 4h4"/><path d="M6 21V11l6-4 6 4v10z"/><path d="M10 21v-4a2 2 0 014 0v4"/>',
    sports: '<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5v17M3.5 12h17"/><path d="M6 6c3 3 3 9 0 12M18 6c-3 3-3 9 0 12"/>',
    auto: '<path d="M4 21V5a1 1 0 011-1h8a1 1 0 011 1v16M3 21h12"/><path d="M6 7h6v4H6z"/><path d="M14 9h2.5a1.5 1.5 0 011.5 1.5V17a1.5 1.5 0 003 0V8l-3-3"/>',
    farm: '<path d="M4 21V10l8-6 8 6v11z"/><path d="M9 21v-6h6v6M9 15l6 6M15 15l-6 6"/>',
    street: '<path d="M5 21L9 3M19 21L15 3"/><path d="M12 5v2M12 10v3M12 16v4"/>',
    wild: '<path d="M3 20h18"/><path d="M5 20l5-9 4 6"/><path d="M12 20l5-11 4 11"/><path d="M14 6h.01"/>',
    "st-modern": '<rect x="4" y="4" width="16" height="16" rx="1"/><path d="M4 12h9V4"/>',
    "st-classic": '<path d="M4 20h16M5 17h14M7 17V9M12 17V9M17 17V9M4 9l8-5 8 5z"/>',
    "st-rustic": '<path d="M3 20h18M5 20V9l7-5 7 5v11"/><path d="M5 12h14M5 16h14"/>',
    "st-retro": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 4v2M12 18v2"/>',
    "st-luxury": '<path d="M6 4h12l3 5-9 11L3 9z"/><path d="M3 9h18M9 4l3 16 3-16"/>',
    "st-industrial": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2"/>',
    "st-cyberpunk": '<path d="M13 2L4.5 13.5H11L10 22l8.5-11.5H12z"/>',
    "st-medieval": '<path d="M4 21V8h3v3h3V8h4v3h3V8h3v13z"/><path d="M10 21v-4a2 2 0 014 0v4"/>',
    "st-soviet": '<path d="M12 3l2.6 5.5 6 .8-4.4 4.2 1.1 6L12 16.6 6.7 19.5l1.1-6L3.4 9.3l6-.8z"/>',
    "st-military": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    "st-rundown": '<path d="M4 20l4-8 3 3 3-7 6 12z"/><path d="M14 4l1 3M18 6l-2 2"/>',
    "st-tropical": '<path d="M12 21v-9"/><path d="M12 12c-1-4-5-5-8-3M12 12c1-4 5-5 8-3M12 12c-3-3-3-7 0-9 3 2 3 6 0 9"/><path d="M8 21h8"/>',
    "st-holiday": '<path d="M12 3l6 9h-3l4 6H5l4-6H6z"/><path d="M12 18v3"/>',
    "st-spooky": '<path d="M6 21V10a6 6 0 0112 0v11l-2-2-2 2-2-2-2 2-2-2z"/><path d="M10 11h.01M14 11h.01"/>',
    "st-playful": '<circle cx="9" cy="9" r="4"/><circle cx="16" cy="15" r="4"/><path d="M4 20l3-3"/>',
    // ui
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
  };
  // room ids that share a type icon id
  const ROOM_ICON = { fun: "fun", industrial: "industrial", bathroom: "bathroom", kitchen: "kitchen" };

  function sprite() {
    return '<svg xmlns="http://www.w3.org/2000/svg" style="display:none">' +
      Object.entries(ICONS).map(([id, body]) =>
        `<symbol id="i-${id}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${body}</symbol>`).join("") +
      "</svg>";
  }

  function icon(id, cls = "ico") {
    const s = document.createElement("span");
    s.className = cls;
    s.innerHTML = `<svg aria-hidden="true"><use href="#i-${ICONS[id] ? id : "other"}"/></svg>`;
    return s;
  }

  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  /* ---- isometric helpers: 2:1 projection like the game. Units: x runs to the lower right, y to the lower
     left, z up. box() draws the three faces you can see (top, +y face, +x face). ---- */
  function isoKit(ox, oy, u) {
    const C = Math.cos(Math.PI / 6);
    const P = (x, y, z = 0) => [ox + (x - y) * C * u, oy + (x + y) * 0.5 * u - z * u];
    const f = (n) => n.toFixed(1);
    const pts = (list) => list.map((p) => P(...p).map(f).join(",")).join(" ");
    const poly = (fill, list, extra = "") => `<polygon points="${pts(list)}" fill="${fill}" ${extra}/>`;
    const seg = (a, b, stroke, w = 1, extra = "") => {
      const [x1, y1] = P(...a), [x2, y2] = P(...b);
      return `<line x1="${f(x1)}" y1="${f(y1)}" x2="${f(x2)}" y2="${f(y2)}" stroke="${stroke}" stroke-width="${w}" stroke-linecap="round" ${extra}/>`;
    };
    const box = (x0, x1, y0, y1, z0, z1, top, left, right, extra = "") =>
      poly(left, [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], extra) +
      poly(right, [[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]], extra) +
      poly(top, [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], extra);
    const circ = (p, r, fill, extra = "") => { const [cx, cy] = P(...p); return `<circle cx="${f(cx)}" cy="${f(cy)}" r="${r}" fill="${fill}" ${extra}/>`; };
    return { P, poly, seg, box, circ };
  }

  // A clickable part. The same part can appear in several places in the drawing (paving at the front and the
  // back); only the first one takes keyboard focus.
  function partMaker(attr, info) {
    const seen = new Set();
    return (id, body) => {
      const it = info[id];
      if (!it) return "";
      const first = !seen.has(id);
      seen.add(id);
      return `<g class="part" ${attr}="${id}" ${first ? 'tabindex="0" ' : ""}role="button" aria-label="${esc(it.label)}">` +
        `<title>${esc(it.label)} · ${it.count.toLocaleString()} tiles</title>${body}</g>`;
    };
  }

  /* Build mode picker: a little isometric diorama of a house on its lot. parts: {typeId: {label, count}} */
  function house(parts) {
    const { P, poly, seg, box, circ } = isoKit(252, 116, 26);
    const g = partMaker("data-type", parts);
    const HX = 5.4, HY = 4.8, BASE = 0.4, TOP = 2.7, RISE = 1.5, OV = 0.3;
    const slope = RISE / (HY / 2);
    const roofZ = (y) => TOP + RISE - Math.abs(y - HY / 2) * slope;  // roof height above a given y
    const out = [];

    // --- the lot: grass slab with dirt sides, road and sidewalk along the front right
    out.push(box(-2, 10, -1.5, 8.6, -0.45, 0, "#5f8c46", "#6b4d33", "#57402b"));
    out.push(poly("rgba(0,0,0,.16)", [[0.5, 0.6], [HX + 0.7, 0.6], [HX + 0.7, HY + 0.7], [0.5, HY + 0.7]]));  // house shadow
    const paving = [];
    paving.push(poly("#3a3e44", [[8.3, -1.5], [10, -1.5], [10, 8.6], [8.3, 8.6]]));
    for (let y = -1.2; y < 8.4; y += 1.1) paving.push(seg([9.15, y, 0], [9.15, y + 0.55, 0], "#e2c868", 2));
    paving.push(poly("#bdb6a8", [[7.2, -1.5], [8.3, -1.5], [8.3, 8.6], [7.2, 8.6]]));
    paving.push(seg([8.3, -1.5, 0], [8.3, 8.6, 0], "#8d877b", 2));
    for (let y = -0.5; y < 8.6; y += 1) paving.push(seg([7.2, y, 0], [8.3, y, 0], "#a39c8f", 1));
    for (let x = HX + 0.95; x < 7.15; x += 0.42) paving.push(poly("#cbbf9f", [[x, 2.05], [x + 0.32, 2.05], [x + 0.32, 2.75], [x, 2.75]]));
    out.push(g("floors", paving.join("")));

    // --- side fence (left), behind the house
    const pickets = (plane, from, to, fixed) => {
      const s = [];
      const at = (a, z) => (plane === "y" ? [a, fixed, z] : [fixed, a, z]);
      s.push(poly("#cfc7b6", [at(from, 0.2), at(to, 0.2), at(to, 0.3), at(from, 0.3)]));
      s.push(poly("#cfc7b6", [at(from, 0.52), at(to, 0.52), at(to, 0.62), at(from, 0.62)]));
      for (let a = from; a < to - 0.1; a += 0.42) {
        s.push(poly("#f1ece1", [at(a, 0), at(a + 0.2, 0), at(a + 0.2, 0.72), at(a + 0.1, 0.84), at(a, 0.72)], 'stroke="#a8a090" stroke-width=".6"'));
      }
      return s.join("");
    };
    out.push(g("fences", pickets("x", 3.6, 7.9, -1.75)));

    // --- tree, left of the house
    const tree = [];
    tree.push(`<ellipse cx="${P(-0.5, 6.6)[0].toFixed(1)}" cy="${P(-0.5, 6.6)[1].toFixed(1)}" rx="34" ry="13" fill="rgba(0,0,0,.2)"/>`);
    tree.push(box(-0.95, -0.65, 6.15, 6.45, 0, 1.4, "#6b4a2c", "#5d3f25", "#4c331e"));
    tree.push(circ([-0.6, 6.5, 2.3], 24, "#2f5a28"));
    tree.push(circ([-1.3, 6.1, 2.7], 22, "#3a6b30"));
    tree.push(circ([-0.2, 6.9, 2.5], 21, "#3a6b30"));
    tree.push(circ([-0.9, 6.4, 3.3], 20, "#467c38"));
    tree.push(circ([-1.2, 6.0, 3.25], 11, "#5a9447"));
    tree.push(circ([-0.5, 6.7, 2.9], 9, "#5a9447"));
    out.push(g("plants", tree.join("")));

    // --- house body
    const walls = [];
    walls.push(box(0, HX, 0, HY, 0, BASE, "#8f897e", "#8a8479", "#77716a"));                      // foundation
    walls.push(poly("#ddd0b6", [[0, HY, BASE], [HX, HY, BASE], [HX, HY, TOP], [0, HY, TOP]]));      // front-left wall
    walls.push(poly("#c5b69b", [[HX, 0, BASE], [HX, HY, BASE], [HX, HY, TOP], [HX, 0, TOP]]));      // front-right wall
    walls.push(poly("#c5b69b", [[HX, 0, TOP], [HX, HY, TOP], [HX, HY / 2, TOP + RISE]]));          // gable
    for (let z = BASE + 0.26; z < TOP; z += 0.26) {                                                  // siding boards
      walls.push(seg([0, HY, z], [HX, HY, z], "rgba(80,60,30,.18)", 1));
      walls.push(seg([HX, 0, z], [HX, HY, z], "rgba(80,60,30,.18)", 1));
    }
    for (let z = TOP + 0.26; z < TOP + RISE - 0.1; z += 0.26) {
      const half = (TOP + RISE - z) / slope;
      walls.push(seg([HX, HY / 2 - half, z], [HX, HY / 2 + half, z], "rgba(80,60,30,.18)", 1));
    }
    walls.push(circ([HX, HY / 2, TOP + 0.6], 6, "#8a7a62", 'stroke="#f3efe6" stroke-width="2"'));    // attic vent
    for (const [a, b] of [[[0, HY, BASE], [0, HY, TOP]], [[HX, HY, BASE], [HX, HY, TOP]], [[HX, 0, BASE], [HX, 0, TOP]]]) {
      walls.push(seg(a, b, "#f4efe5", 3));                                                         // corner trim
    }
    walls.push(seg([0, HY, TOP], [HX, HY, TOP], "#f4efe5", 2.5));
    out.push(g("walls", walls.join("")));

    // --- grime on the wall
    const stain = [[3.9, 0.55], [4.3, 0.5], [4.7, 0.62], [5.05, 0.55], [5.0, 0.95], [4.75, 1.25], [4.4, 1.1], [4.05, 1.3], [3.85, 1.0]];
    out.push(g("overlays",
      poly("rgba(58,44,30,.62)", stain.map(([x, z]) => [x, HY, z])) +
      seg([4.2, HY, 1.05], [4.18, HY, 0.6], "rgba(58,44,30,.6)", 2) + seg([4.6, HY, 1.0], [4.62, HY, 0.45], "rgba(58,44,30,.55)", 1.6) +
      seg([4.85, HY, 1.6], [4.6, HY, 1.35], "rgba(40,30,20,.7)", 1) + seg([4.6, HY, 1.35], [4.7, HY, 1.15], "rgba(40,30,20,.7)", 1)));

    // --- windows (frame, glass, cross bars, sill; shutters on the long side)
    const z0 = BASE + 0.75, z1 = BASE + 1.75;
    const winY = (a, b) =>
      poly("#3d5b3a", [[a - 0.32, HY, z0], [a - 0.06, HY, z0], [a - 0.06, HY, z1], [a - 0.32, HY, z1]]) +
      poly("#3d5b3a", [[b + 0.06, HY, z0], [b + 0.32, HY, z0], [b + 0.32, HY, z1], [b + 0.06, HY, z1]]) +
      poly("#f4efe5", [[a - 0.06, HY, z0 - 0.06], [b + 0.06, HY, z0 - 0.06], [b + 0.06, HY, z1 + 0.06], [a - 0.06, HY, z1 + 0.06]]) +
      poly("url(#bt-glass)", [[a, HY, z0], [b, HY, z0], [b, HY, z1], [a, HY, z1]]) +
      seg([(a + b) / 2, HY, z0], [(a + b) / 2, HY, z1], "#f4efe5", 2) + seg([a, HY, (z0 + z1) / 2], [b, HY, (z0 + z1) / 2], "#f4efe5", 2) +
      box(a - 0.1, b + 0.1, HY, HY + 0.12, z0 - 0.14, z0 - 0.06, "#ffffff", "#d9d2c4", "#cfc8ba");
    const winX = (a, b) =>
      poly("#f4efe5", [[HX, a - 0.06, z0 - 0.06], [HX, b + 0.06, z0 - 0.06], [HX, b + 0.06, z1 + 0.06], [HX, a - 0.06, z1 + 0.06]]) +
      poly("url(#bt-glass2)", [[HX, a, z0], [HX, b, z0], [HX, b, z1], [HX, a, z1]]) +
      seg([HX, (a + b) / 2, z0], [HX, (a + b) / 2, z1], "#f4efe5", 2) + seg([HX, a, (z0 + z1) / 2], [HX, b, (z0 + z1) / 2], "#f4efe5", 2) +
      box(HX, HX + 0.12, a - 0.1, b + 0.1, z0 - 0.14, z0 - 0.06, "#ffffff", "#d9d2c4", "#cfc8ba");
    out.push(g("windows", winY(0.75, 1.75) + winY(2.75, 3.6) + winX(0.55, 1.35) + winX(3.5, 4.3)));

    // --- front door with a little canopy
    const d0 = 2.0, d1 = 2.85, dz = BASE + 1.85;
    out.push(g("doors",
      poly("#f4efe5", [[HX, d0 - 0.1, BASE], [HX, d1 + 0.1, BASE], [HX, d1 + 0.1, dz + 0.1], [HX, d0 - 0.1, dz + 0.1]]) +
      poly("#7a4423", [[HX, d0, BASE], [HX, d1, BASE], [HX, d1, dz], [HX, d0, dz]]) +
      poly("#8c5230", [[HX, d0 + 0.12, BASE + 1.0], [HX, d1 - 0.12, BASE + 1.0], [HX, d1 - 0.12, dz - 0.15], [HX, d0 + 0.12, dz - 0.15]]) +
      poly("#8c5230", [[HX, d0 + 0.12, BASE + 0.15], [HX, d1 - 0.12, BASE + 0.15], [HX, d1 - 0.12, BASE + 0.85], [HX, d0 + 0.12, BASE + 0.85]]) +
      circ([HX, d1 - 0.16, BASE + 0.95], 2.2, "#e8c35a") +
      box(HX, HX + 0.45, d0 - 0.25, d1 + 0.25, dz + 0.12, dz + 0.22, "#7b3f33", "#5e2f26", "#6c372c")));

    // --- chimney (behind the ridge, so drawn before the roof) and the roof
    const roof = [];
    roof.push(box(1.0, 1.6, 0.9, 1.5, TOP, TOP + RISE + 0.75, "#4d342b", "#9c5643", "#86493a"));
    roof.push(box(0.92, 1.68, 0.82, 1.58, TOP + RISE + 0.75, TOP + RISE + 0.88, "#5a4038", "#7d4537", "#6c3b2f"));
    const eaveZ = roofZ(HY + OV);
    roof.push(poly("#7b3f33", [[-OV, HY / 2, TOP + RISE], [HX + OV, HY / 2, TOP + RISE], [HX + OV, HY + OV, eaveZ], [-OV, HY + OV, eaveZ]]));
    for (let y = HY / 2 + 0.32; y < HY + OV; y += 0.32) roof.push(seg([-OV, y, roofZ(y)], [HX + OV, y, roofZ(y)], "rgba(40,15,10,.35)", 1));
    for (let x = 0; x < HX + OV; x += 0.6) {                                                        // staggered shingle joints
      for (let y = HY / 2 + 0.32, k = 0; y < HY + OV - 0.3; y += 0.32, k++) {
        const xx = x + (k % 2 ? 0.3 : 0);
        if (xx < HX + OV - 0.05) roof.push(seg([xx, y, roofZ(y)], [xx, y + 0.32, roofZ(y + 0.32)], "rgba(40,15,10,.22)", 1));
      }
    }
    const band = (y0, y1) => poly("#5e2f26", [[HX + OV, y0, roofZ(y0)], [HX + OV, y1, roofZ(y1)], [HX + OV, y1, roofZ(y1) - 0.16], [HX + OV, y0, roofZ(y0) - 0.16]]);
    roof.push(band(-OV, HY / 2) + band(HY / 2, HY + OV));
    roof.push(seg([HX + OV, -OV, roofZ(-OV) - 0.17], [HX + OV, HY / 2, TOP + RISE - 0.17], "#f4efe5", 1.6));
    roof.push(seg([HX + OV, HY / 2, TOP + RISE - 0.17], [HX + OV, HY + OV, eaveZ - 0.17], "#f4efe5", 1.6));
    roof.push(seg([-OV, HY / 2, TOP + RISE], [HX + OV, HY / 2, TOP + RISE], "#5e2f26", 3));       // ridge cap
    roof.push(seg([-OV, HY + OV, eaveZ], [HX + OV, HY + OV, eaveZ], "#f4efe5", 2));                 // gutter
    out.push(g("roofs", roof.join("")));

    // --- deck in front of the long wall (more floors)
    const deck = [box(0.5, 4.6, HY, HY + 1.3, 0, 0.3, "#a87b4d", "#7f5a36", "#6d4c2e")];
    for (let y = HY + 0.22; y < HY + 1.3; y += 0.22) deck.push(seg([0.5, y, 0.3], [4.6, y, 0.3], "rgba(70,45,20,.35)", 1));
    out.push(g("floors", deck.join("")));

    // --- porch steps up to the door
    const steps = [];
    for (let i = 0; i < 3; i++) {
      const x0 = HX + i * 0.3, zt = BASE * (3 - i) / 3;
      steps.push(box(x0, x0 + 0.3, d0 - 0.15, d1 + 0.15, 0, zt, "#ddd6c9", "#b5aea1", "#a39c90"));
    }
    steps.push(seg([HX + 0.9, d0 - 0.15, 0], [HX + 0.9, d0 - 0.15, 0.75], "#3b3f45", 2) + seg([HX, d0 - 0.15, BASE + 0.75], [HX + 0.9, d0 - 0.15, 0.75], "#3b3f45", 2));
    out.push(g("stairs", steps.join("")));

    // --- bush with flowers by the deck
    out.push(g("plants",
      circ([4.95, 6.55, 0.45], 13, "#355f2c") + circ([5.3, 6.35, 0.6], 11, "#43773a") + circ([4.7, 6.75, 0.55], 10, "#43773a") +
      circ([5.05, 6.5, 0.85], 8, "#55904a") + circ([4.8, 6.6, 0.75], 2.4, "#e78fb3") + circ([5.25, 6.4, 0.95], 2.4, "#f2d16b") +
      circ([5.1, 6.65, 0.55], 2.4, "#e78fb3")));

    // --- front fence
    out.push(g("fences", pickets("y", -1.6, 6.8, 8.0)));

    // --- street furniture: mailbox and a street lamp with a warm glow
    const [lx, ly] = P(7.75, 7.0, 3.05);
    out.push(g("street",
      seg([7.55, 3.4, 0], [7.55, 3.4, 0.8], "#3b3f45", 2.5) + box(7.4, 7.75, 3.25, 3.55, 0.8, 1.05, "#2f5f8f", "#28507a", "#214467") +
      `<circle cx="${lx.toFixed(1)}" cy="${(ly + 4).toFixed(1)}" r="26" fill="url(#bt-glow)"/>` +
      seg([7.75, 7.0, 0], [7.75, 7.0, 3.0], "#2b2e33", 3.5) + seg([7.75, 7.0, 0], [7.75, 7.0, 0.25], "#2b2e33", 6) +
      `<path d="M${(lx - 7).toFixed(1)} ${(ly - 2).toFixed(1)}h14l-3 8h-8z" fill="#2b2e33"/>` +
      `<circle cx="${lx.toFixed(1)}" cy="${(ly + 7).toFixed(1)}" r="3.4" fill="#ffe7a6"/>`));

    return `<svg class="diagram house" viewBox="0 0 520 380" role="group" aria-label="House: pick a building piece">
      <defs>
        <linearGradient id="bt-glass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe9f3"/><stop offset="1" stop-color="#5f93ad"/></linearGradient>
        <linearGradient id="bt-glass2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#b3d7e6"/><stop offset="1" stop-color="#4f7f98"/></linearGradient>
        <radialGradient id="bt-glow"><stop offset="0" stop-color="rgba(255,214,120,.8)"/><stop offset="1" stop-color="rgba(255,214,120,0)"/></radialGradient>
      </defs>
      ${out.join("\n")}
    </svg>`;
  }

  /* Rooms picker: a top-down floor plan with floors and furniture outlines. rooms: {roomId: {label, count}}.
     compact: the sidebar version, big icons and no text. */
  function floorplan(rooms, compact = false) {
    const g = partMaker("data-room", rooms);
    const SHORT = { living: "Living", bedroom: "Bedroom", kids: "Kids", bathroom: "Bath", office: "Office",
      kitchen: "Kitchen", dining: "Dining", garage: "Garage", garden: "Garden" };
    const FLOOR = { living: "wood", dining: "wood", office: "wood", bedroom: "carpet", kids: "carpet2",
      kitchen: "check", bathroom: "tile", garage: "concrete" };
    const furn = (d) => `<g class="furn">${d}</g>`;
    const R = (x, y, w, h, rx = 3) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}"/>`;
    const Cc = (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}"/>`;
    const FURN = {
      bedroom: R(58, 58, 72, 96, 5) + R(64, 62, 28, 16) + R(96, 62, 28, 16) + R(140, 60, 26, 26) + R(140, 150, 40, 26),
      kids: R(204, 56, 42, 66, 4) + R(208, 60, 34, 14) + Cc(268, 150, 9) + Cc(284, 168, 6) + R(256, 60, 34, 22),
      bathroom: R(306, 48, 32, 74, 12) + `<ellipse cx="365" cy="168" rx="10" ry="13"/>` + R(356, 176, 18, 8) + R(346, 50, 30, 18, 6),
      office: R(394, 52, 84, 26) + Cc(436, 94, 11) + R(470, 104, 16, 70),
      living: R(54, 318, 112, 28, 6) + R(54, 248, 28, 98, 6) + R(98, 246, 82, 58, 4) + R(196, 252, 12, 64) + Cc(118, 214, 10),
      dining: R(250, 250, 72, 62, 8) + R(258, 234, 14, 12) + R(300, 234, 14, 12) + R(258, 316, 14, 12) + R(300, 316, 14, 12),
      kitchen: R(362, 200, 122, 24) + R(460, 200, 24, 120) + R(380, 292, 62, 32, 4) + R(362, 226, 26, 30),
      garage: R(512, 226, 78, 126, 20) + R(522, 250, 58, 26, 8) + R(522, 312, 58, 20, 6),
    };
    const room = (id, x, y, w, h, at = null) => {
      const info = rooms[id];
      if (!info) return "";
      const [cx, cy] = at || [x + w / 2, y + h / 2];
      const r = compact ? 25 : 19, s = compact ? 30 : 24;
      const label = compact ? "" :
        `<text x="${cx}" y="${cy + r + 16}" class="lbl">${esc(SHORT[id] || info.label)}</text>`;
      return g(id, `<rect x="${x}" y="${y}" width="${w}" height="${h}" class="floor" fill="url(#fp-${FLOOR[id]})"/>` +
        (FURN[id] ? furn(FURN[id]) : "") +
        `<rect x="${x}" y="${y}" width="${w}" height="${h}" class="hlbox"/>` +
        `<circle cx="${cx}" cy="${cy}" r="${r}" class="badge"/>` +
        `<use href="#i-${id}" x="${cx - s / 2}" y="${cy - s / 2}" width="${s}" height="${s}" class="glyph"/>` + label);
    };
    const gardenInfo = rooms.garden;
    const garden = gardenInfo ? g("garden",
      `<rect x="4" y="4" width="632" height="412" rx="22" fill="url(#fp-grass)" class="floor"/>` +
      `<g class="furn garden-deco">` +
      [[124, 392], [124, 404], [140, 398]].map(([x, y]) => `<ellipse cx="${x}" cy="${y}" rx="9" ry="5" fill="#cbbf9f" stroke="none"/>`).join("") +
      `</g>` +
      [[22, 24, 14], [616, 26, 13], [618, 398, 15], [22, 396, 13], [590, 330, 30]].map(([x, y, r]) =>
        `<circle cx="${x}" cy="${y}" r="${r}" fill="#2f5a28"/><circle cx="${x - r / 3}" cy="${y - r / 3}" r="${r * 0.55}" fill="#4f8a3f"/>`).join("") +
      `<rect x="4" y="4" width="632" height="412" rx="22" class="hlbox"/>` +
      `<circle cx="564" cy="110" r="${compact ? 25 : 19}" class="badge"/>` +
      `<use href="#i-garden" x="${564 - (compact ? 15 : 12)}" y="${110 - (compact ? 15 : 12)}" width="${compact ? 30 : 24}" height="${compact ? 30 : 24}" class="glyph"/>` +
      (compact ? "" : `<text x="564" y="${110 + 35}" class="lbl">Garden</text>`)) : "";
    return `<svg class="diagram plan" viewBox="0 0 640 420" role="group" aria-label="Floor plan: pick a room">
      <defs>
        <pattern id="fp-wood" width="64" height="12" patternUnits="userSpaceOnUse"><rect width="64" height="12" fill="#8e6943"/><path d="M0 11.5h64M22 0v12M54 0v12" stroke="#6f5032" stroke-width="1"/><path d="M0 4h64" stroke="rgba(255,255,255,.06)"/></pattern>
        <pattern id="fp-carpet" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#6f5f88"/><circle cx="2" cy="2" r=".8" fill="#7c6c96"/></pattern>
        <pattern id="fp-carpet2" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#4d8792"/><circle cx="2" cy="2" r=".8" fill="#5b96a1"/></pattern>
        <pattern id="fp-check" width="22" height="22" patternUnits="userSpaceOnUse"><rect width="22" height="22" fill="#d9d1c0"/><rect width="11" height="11" fill="#b9af9b"/><rect x="11" y="11" width="11" height="11" fill="#b9af9b"/></pattern>
        <pattern id="fp-tile" width="14" height="14" patternUnits="userSpaceOnUse"><rect width="14" height="14" fill="#b4d0d7"/><path d="M0 13.5h14M13.5 0v14" stroke="#8fb0b8"/></pattern>
        <pattern id="fp-concrete" width="40" height="40" patternUnits="userSpaceOnUse"><rect width="40" height="40" fill="#7d8083"/><circle cx="7" cy="9" r="1.2" fill="#8b8e91"/><circle cx="27" cy="21" r="1" fill="#6f7275"/><circle cx="16" cy="33" r="1.3" fill="#8b8e91"/><path d="M0 39.5h40" stroke="#6c6f72"/></pattern>
        <pattern id="fp-grass" width="28" height="28" patternUnits="userSpaceOnUse"><rect width="28" height="28" fill="#4c7a3c"/><rect width="14" height="28" fill="#558743"/></pattern>
      </defs>
      ${garden}
      ${room("bedroom", 40, 40, 150, 150)}
      ${room("kids", 190, 40, 110, 150)}
      ${room("bathroom", 300, 40, 82, 150)}
      ${room("office", 382, 40, 110, 150)}
      ${room("living", 40, 190, 180, 190)}
      ${room("dining", 220, 190, 132, 190)}
      ${room("kitchen", 352, 190, 140, 190)}
      ${room("garage", 492, 190, 118, 190)}
      <path d="M40 190H492M190 40V190M300 40V190M382 40V190M220 190V380M352 190V380" class="iwall"/>
      <path d="M492 190H610V380H492" class="iwall garage-wall"/>
      ${rooms.structure ? g("structure", `<rect x="40" y="40" width="452" height="340" class="owall hit"/><rect x="40" y="40" width="452" height="340" class="owall"/>` +
        `<circle cx="40" cy="40" r="${compact ? 25 : 19}" class="badge"/>` +
        `<use href="#i-structure" x="${40 - (compact ? 15 : 12)}" y="${40 - (compact ? 15 : 12)}" width="${compact ? 30 : 24}" height="${compact ? 30 : 24}" class="glyph"/>`)
        : `<rect x="40" y="40" width="452" height="340" class="owall"/>`}
      <path d="M100 190h34M232 190h34M402 190h34M190 96v34M300 120v34M382 120v34M220 300v34M352 300v34M492 256v34M130 380h34" class="dgap"/>
    </svg>`;
  }

  return { sprite, icon, house, floorplan, ROOM_ICON };
})();
