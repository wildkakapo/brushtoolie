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
    unsorted: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8.5 12h.01M12 12h.01M15.5 12h.01"/>',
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

  /* House cutaway. parts: {id: {label, count}} for build types. */
  function house(parts) {
    const p = (id, body) => {
      const info = parts[id];
      if (!info) return "";
      return `<g class="part" data-type="${id}" tabindex="0" role="button" aria-label="${esc(info.label)}"><title>${esc(info.label)} · ${info.count.toLocaleString()} tiles</title>${body}</g>`;
    };
    const bricks = [];
    for (let y = 168; y < 300; y += 14) {
      const off = ((y - 168) / 14) % 2 ? 0 : 16;
      bricks.push(`<path d="M178 ${y}H442" class="ln"/>`);
      for (let x = 178 + off; x < 442; x += 32) bricks.push(`<path d="M${x} ${y}v14" class="ln"/>`);
    }
    const pickets = [];
    for (let x = 472; x <= 572; x += 20) pickets.push(`<path d="M${x} 312V258l7-9 7 9v54" class="fill"/>`);
    return `<svg class="diagram house" viewBox="0 0 640 400" role="group" aria-label="House: pick a building piece">
      <defs><pattern id="pave" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M0 14h28M14 0v14M0 28h28" class="ln"/></pattern></defs>
      ${p("floors", `<path d="M10 312h620v58a8 8 0 01-8 8H18a8 8 0 01-8-8z" class="fill"/><path d="M10 312h620v58a8 8 0 01-8 8H18a8 8 0 01-8-8z" fill="url(#pave)"/>`)}
      ${p("walls", `<rect x="178" y="168" width="264" height="144" class="fill"/>${bricks.join("")}`)}
      ${p("roofs", `<path d="M156 170L310 70l154 100z" class="fill"/><path d="M190 148h240M222 127h176M254 106h112" class="ln"/><rect x="380" y="78" width="26" height="62" class="fill"/><path d="M376 78h34" class="ln strong"/>`)}
      ${p("overlays", `<path d="M188 266c8-6 22-4 30 2 6 5 4 12 0 14v12c0 3-4 3-4 0v-8c-3 2-8 2-10 0v14c0 3-4 3-4 0v-16c-8-1-14-8-12-18z" class="fill"/>`)}
      ${p("windows", `<rect x="204" y="190" width="62" height="52" class="fill"/><path d="M235 190v52M204 216h62" class="ln"/><rect x="354" y="190" width="62" height="52" class="fill"/><path d="M385 190v52M354 216h62" class="ln"/>`)}
      ${p("doors", `<path d="M286 312V222a24 24 0 0148 0v90z" class="fill"/><circle cx="324" cy="270" r="3" class="dot"/>`)}
      ${p("stairs", `<path d="M270 312h80v12h12v12h12v10H246v-10h12v-12h12z" class="fill"/><path d="M262 324h96M250 336h120" class="ln"/><path d="M246 346v-40M374 346v-40M246 306l24-6M374 306l-24-6" class="ln strong"/>`)}
      ${p("fences", `${pickets.join("")}<path d="M464 272h116M464 298h116" class="ln strong"/>`)}
      ${p("plants", `<path d="M96 312v-60" class="ln strong"/><path d="M96 262c-32 0-52-22-52-50 0-34 26-62 52-74 26 12 52 40 52 74 0 28-20 50-52 50z" class="fill"/><path d="M96 250l-18-20M96 232l16-18" class="ln"/><ellipse cx="140" cy="306" rx="22" ry="10" class="fill"/>`)}
      ${p("street", `<path d="M606 346V150a14 14 0 00-14-14h-6" class="ln strong"/><path d="M578 136h18v10a9 9 0 01-18 0z" class="fill"/><path d="M596 346h20" class="ln strong"/>`)}
    </svg>`;
  }

  /* Floor plan. rooms: {id: {label, count}} */
  function floorplan(rooms, compact = false) {
    // short names fit the drawn rooms; full names are in the tooltip and the hint line
    const SHORT = { living: "Living", bedroom: "Bedroom", kids: "Kids", bathroom: "Bath", office: "Office",
      kitchen: "Kitchen", dining: "Dining", garage: "Garage", garden: "Garden" };
    const r = (id, x, y, w, hgt, iconSize = 30, at = null) => {
      const info = rooms[id];
      if (!info) return "";
      const [cx, cy] = at || [x + w / 2, y + hgt / 2];
      if (compact) {  // small sidebar version: big icon, no text (names are in the tooltip and the hint line)
        const s = Math.min(iconSize * 2, 56);
        return `<g class="part room" data-room="${id}" tabindex="0" role="button" aria-label="${esc(info.label)}">
          <title>${esc(info.label)} · ${info.count.toLocaleString()} tiles</title>
          <rect x="${x}" y="${y}" width="${w}" height="${hgt}" class="fill"/>
          <use href="#i-${id}" x="${cx - s / 2}" y="${cy - s / 2}" width="${s}" height="${s}" class="glyph"/>
        </g>`;
      }
      return `<g class="part room" data-room="${id}" tabindex="0" role="button" aria-label="${esc(info.label)}">
        <title>${esc(info.label)} · ${info.count.toLocaleString()} tiles</title>
        <rect x="${x}" y="${y}" width="${w}" height="${hgt}" class="fill"/>
        <use href="#i-${id}" x="${cx - iconSize / 2}" y="${cy - iconSize / 2 - 14}" width="${iconSize}" height="${iconSize}" class="glyph"/>
        <text x="${cx}" y="${cy + 18}" class="lbl">${esc(SHORT[id] || info.label)}</text>
        <text x="${cx}" y="${cy + 33}" class="cnt">${info.count.toLocaleString()}</text>
      </g>`;
    };
    return `<svg class="diagram plan" viewBox="0 0 640 420" role="group" aria-label="Floor plan: pick a room">
      ${r("garden", 4, 4, 632, 412, 30, compact ? [564, 110] : [564, 100])}
      <rect x="40" y="40" width="452" height="340" class="house-outline"/>
      ${r("bedroom", 40, 40, 150, 150)}
      ${r("kids", 190, 40, 110, 150, 26)}
      ${r("bathroom", 300, 40, 82, 150, 26)}
      ${r("office", 382, 40, 110, 150, 26)}
      ${r("living", 40, 190, 180, 190)}
      ${r("dining", 220, 190, 132, 190)}
      ${r("kitchen", 352, 190, 140, 190)}
      ${r("garage", 492, 190, 118, 190, 28)}
      <path d="M190 112v24M300 100v28M382 100v28M120 190h30M280 190h30M420 190h30M220 290v34M352 290v34M492 300v40" class="door-gap"/>
    </svg>`;
  }

  return { sprite, icon, house, floorplan, ROOM_ICON };
})();
