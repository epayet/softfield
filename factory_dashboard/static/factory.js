// The map of the factory (F199): draws svg#map from the document in the JSON block
// #factory-line that line.py's live_line wrote. Every rule lives in that document; this only
// lays it out, as hand-written SVG coloured by the stylesheet's tokens. Every 5 s htmx fetches
// the document alone (f3-17); when it differs, the map is drawn again in place: a node whose
// part didn't change stays the same node, so its animation runs on. The Overview loads this too,
// for While you were away's select alone.
"use strict";

(() => {
  const NS = "http://www.w3.org/2000/svg";

  // A node's name among its siblings: its first data-* attribute; null: matched by tag, in order.
  function key(node) {
    for (const a of node.attributes) if (a.name.startsWith("data-")) return `${a.name}=${a.value}`;
    return null;
  }

  // Gives `old` the children of `fresh` (a scratch drawing), keeping every old node that has a
  // match: by its key, else the next of its tag. Kept nodes never move, so nothing restarts.
  function morph(old, fresh) {
    const named = new Map(), loose = [];
    for (const child of old.children) {
      const k = key(child);
      if (k) named.set(k, child);
      else loose.push(child);
    }
    const kids = [...fresh.children].map((next) => {
      const k = key(next);
      let was = null;
      if (k) {
        was = named.get(k) || null;
        named.delete(k);
      } else {
        const n = loose.findIndex((c) => c.tagName === next.tagName);
        if (n >= 0) was = loose.splice(n, 1)[0];
      }
      if (!was || was.tagName !== next.tagName) return next;
      sync(was, next);
      return was;
    });
    const keep = new Set(kids);
    for (const child of [...old.children]) if (!keep.has(child)) child.remove();
    kids.forEach((kid, n) => { if (old.children[n] !== kid) old.insertBefore(kid, old.children[n] || null); });
  }

  function sync(old, fresh) {
    for (const a of [...old.attributes]) if (!fresh.hasAttribute(a.name)) old.removeAttribute(a.name);
    for (const a of fresh.attributes) if (old.getAttribute(a.name) !== a.value) old.setAttribute(a.name, a.value);
    if (old.children.length || fresh.children.length) morph(old, fresh);
    else if (old.textContent !== fresh.textContent) old.textContent = fresh.textContent;
  }

  // The checks light's flash, started again even when the light flashed the same way before.
  function flash(light, cls) {
    light.className.baseVal = "light";
    light.getBoundingClientRect();  // the style without the flash, so the next one starts over
    light.className.baseVal = `light ${cls}`;
  }

  function add(parent, tag, attrs = {}, words = null) {
    const node = document.createElementNS(NS, tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value !== null && value !== undefined) node.setAttribute(key, value);
    }
    if (words !== null) node.textContent = words;
    parent.appendChild(node);
    return node;
  }

  const text = (parent, x, y, words, cls = "", attrs = {}) =>
    add(parent, "text", { x, y, class: cls, ...attrs }, words);
  const short = (ticket) => ticket.split("-").slice(0, 2).join("-");
  const cut = (words, n) => (words && words.length > n ? `${words.slice(0, n - 1)}…` : words || "");
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const project_query = () => {
    const project = new URLSearchParams(window.location.search).get("project");
    return project ? `?${new URLSearchParams({ project })}` : "";
  };
  // A link from a crate carries the crate's own project (F132 D2), else the page's.
  const own_query = (project) => (project ? `?${new URLSearchParams({ project })}` : project_query());
  // F132 D9: with several projects on the floor a crate's label starts with its project's name.
  let manyProjects = false;  // the document drawn last says (`many_projects`)
  const plate = (crate) => (manyProjects && crate && crate.project ? `${crate.project} · ` : "");
  // A crate's name among its siblings: one ticket id can be in two projects
  const crateKey = (crate) => `${crate.project || ""}/${crate.ticket || crate.role}`;

  let _prev = null;  // the checks' counts last drawn; null until the first draw sets them

  // --- the map (F199): the whole factory from above on a 20-unit grid, one screen ------------
  // D3: geometry lives in these two tables and only here; a shape as wide as tall or wider takes
  // WIDE, else TALL. A zone is [x, y, w, h, name], a box [x, y, w, h], a belt [path, its
  // number's x and y, back]. D5: belts carry no words, only today's number when above zero.

  const WIDE = {
    w: 960, h: 540, statusY: 22,
    zones: { field: [16, 36, 228, 360, "THE FIELD"], lead: [452, 36, 214, 168, "THE LEAD"],
      reviewers: [716, 210, 88, 118, "REVIEWERS"], developers: [452, 300, 214, 168, "DEVELOPER BAY"] },
    seeds: [28, 66, 98, 76], planting: [134, 66, 98, 76],
    rows: { x: 28, y: 178, w: 204, h: 210, tile: 16, pitch: 18, head: 18, first: true },
    queue: { x: 284, y: 170, w: 124, h: 236, cols: 3, most: 15, crate: 28, pitch: 32, rise: 20 },
    machines: { lead: [460, 64, 198, 130], reviewers: [722, 236, 76, 86], developers: [460, 328, 198, 130] },
    most: 130,
    checks: [694, 56, 78, 104], merged: [812, 36, 132, 112], ripe: [812, 196, 132, 116], stash: [812, 360, 132, 164],
    legend: [16, 400, 228, 138],
    belts: {
      "seeds→planting": ["M126 104 H134"], "planting→rows": ["M183 142 V178"], "rows→queue": ["M232 290 H284"],
      "queue→lead": ["M408 230 H430 V120 H452", 430, 180], "queue→developers": ["M408 350 H452", 430, 350],
      "lead→checks": ["M666 90 H694", 680, 80], "checks→lead": ["M694 130 H666", 680, 120, true],
      "developers→checks": ["M666 400 H706 V160", 706, 300], "checks→developers": ["M694 150 H682 V350 H666", 682, 250, true],
      "checks→merged": ["M772 100 H812", 792, 100], "merged→ripe": ["M878 148 V196", 878, 172], "ripe→stash": ["M878 312 V360", 878, 336],
      "merged→reviewers": ["M830 148 V180 H760 V210", 790, 180, true],
    },
  };

  const TALL = {
    w: 360, h: 640, statusY: 14,
    zones: { field: [6, 22, 348, 106, "THE FIELD"], lead: [116, 136, 236, 106, "THE LEAD"],
      reviewers: [272, 262, 80, 112, "REVIEWERS"], developers: [116, 262, 136, 112, "DEVELOPER BAY"] },
    seeds: [12, 42, 58, 80], planting: [76, 42, 58, 80],
    rows: { x: 140, y: 42, w: 208, h: 82, tile: 10, pitch: 11.4, head: 14, first: false },
    queue: { x: 12, y: 146, w: 88, h: 92, cols: 3, most: 6, crate: 19, pitch: 20, rise: 17 },
    machines: { lead: [122, 158, 224, 78], reviewers: [277, 284, 70, 84], developers: [122, 284, 124, 84] },
    most: 124,
    checks: [134, 402, 100, 58], merged: [8, 500, 108, 124], ripe: [126, 500, 108, 124], stash: [244, 500, 108, 124],
    legend: null,  // f199-05: the key behind a "?"
    belts: {
      "seeds→planting": ["M70 82 H76"], "planting→rows": ["M134 82 H140"], "rows→queue": ["M56 128 V146"],
      "queue→lead": ["M100 190 H116", 108, 190], "queue→developers": ["M56 238 V318 H116", 56, 280],
      "lead→checks": ["M257 242 V425 H234", 257, 330], "checks→lead": ["M234 440 H267 V242", 267, 390, true],
      "developers→checks": ["M165 374 V402", 150, 388], "checks→developers": ["M205 402 V374", 220, 388, true],
      "checks→merged": ["M134 432 H62 V500", 62, 470], "merged→ripe": ["M116 562 H126", 121, 562], "ripe→stash": ["M234 562 H244", 239, 546],
      "merged→reviewers": ["M96 500 V480 H312 V374", 200, 480, true],
    },
  };

  const table = () => (window.innerWidth >= window.innerHeight ? WIDE : TALL);
  const CHAR = 6;  // a character's width at the map's 10 px mono, a little over for 9.5 px
  const mapStation = (svg, id, cls = "station") => add(svg, "g", { class: cls, "data-station": id });
  const cardKey = (key) => key.split("-")[0].toUpperCase();  // f7-line-polish → F7

  // The corner ticks: an ornament in the ink, never a status
  function ticks(g, x, y, w, h) {
    const s = 7;
    add(g, "path", { class: "tick", d: `M${x} ${y + s}V${y}H${x + s}M${x + w - s} ${y}H${x + w}V${y + s}M${x + w} ${y + h - s}V${y + h}H${x + w - s}M${x + s} ${y + h}H${x}V${y + h - s}` });
  }

  // A zone: a bay with ticks and a hazard plate naming it; the machines' zones are their stations
  function mapZone(svg, key, [x, y, w, h, name]) {
    const g = key === "field" ? add(svg, "g", { "data-zone": key }) : mapStation(svg, key);
    what(g, key);
    add(g, "rect", { x, y, width: w, height: h, class: "zone" });
    ticks(g, x, y, w, h);
    add(g, "path", { class: "plate-b", d: `M${x} ${y}H${x + name.length * 6.6 + 12}l-6 13H${x}Z` });
    text(g, x + 4, y + 10, name, "plate-t");
  }

  function mapBelt(svg, b, L) {
    const where = L.belts[b.id];
    if (!where) return;
    const cls = ["belt", where[3] ? "back" : "", b.today > 0 ? "today" : "", b.carrying ? "carrying" : ""].join(" ").trim();
    const g = add(svg, "g", { class: cls, "data-belt": b.id });
    what(g, b.id);
    add(g, "title", {}, b.label);
    add(g, "path", { d: where[0], class: "bed" });
    add(g, "path", { d: where[0], class: "rollers" });
  }

  // Today's numbers, over everything they sit by, so no unit covers one
  function chips(svg, doc, L) {
    const g = add(svg, "g", { "data-chips": "" });
    for (const b of doc.belts) {
      const where = L.belts[b.id];
      if (!where || where[1] === undefined || !(b.today > 0)) continue;
      const chip = add(g, "g", { "data-chip": b.id });
      const words = String(b.today), w = words.length * 6 + 6;
      add(chip, "rect", { x: where[1] - w / 2, y: where[2] - 6.5, width: w, height: 13, class: "chip" });
      text(chip, where[1], where[2] + 3, words, "chip-t", { "text-anchor": "middle" });
    }
  }

  // Seed and sprouting: a big number on a plot
  function plot(svg, id, [x, y, w, h], count, name) {
    const g = mapStation(svg, id);
    what(g, id);
    add(g, "rect", { x, y, width: w, height: h, class: "seedplot" });
    text(g, x + w / 2, y + h / 2 + 4, String(count), "num", { "text-anchor": "middle" });
    text(g, x + w / 2, y + h - 7, name, "dim", { "text-anchor": "middle" });
  }

  // D4: the planted cards, live; a replay's document has none, so its rows stand in
  function plantedCards(doc) {
    if (doc.field.planted) return doc.field.planted;
    return doc.field.rows.map((r) => ({ key: r.key, project: r.project, title: r.title, done: r.done,
      total: r.total, growing: r.running > 0 || r.done > 0, bug: r.key === "bugs" }));
  }

  // One tile per planted card, first top left: its merged tickets fill it from the bottom, a
  // ticket started edges it orange, a bug's edge is dashed. Tiles shrink when the cards outgrow P.
  function planted(svg, doc, count, P) {
    const g = mapStation(svg, "rows");
    what(g, "planted");
    add(g, "rect", { x: P.x, y: P.y, width: P.w, height: P.h, class: "plot" });
    text(g, P.x, P.y + 10, `PLANTED · ${count.rows}`, "title");
    const cards = plantedCards(doc);
    const room = P.h - P.head - (P.first ? 16 : 0);
    const height = (pitch) => Math.ceil(cards.length / Math.max(1, Math.floor(P.w / pitch))) * pitch;
    let pitch = P.pitch;
    while (pitch > 4 && height(pitch) > room) pitch -= 0.5;
    const size = (pitch * P.tile) / P.pitch, cols = Math.max(1, Math.floor(P.w / pitch));
    cards.forEach((card, i) => {
      const x = P.x + (i % cols) * pitch, y = P.y + P.head + Math.floor(i / cols) * pitch;
      const tile = add(g, "g", { "data-tile": `${card.project || ""}/${card.key}` });
      add(tile, "title", {}, `${plate(card)}${cardKey(card.key)}${card.title ? ` · ${card.title}` : ""} · ${card.done} of ${card.total} merged`);
      add(tile, "rect", { x, y, width: size, height: size, class: "tilebg" });
      const fill = card.total ? (size * card.done) / card.total : 0;
      if (fill) add(tile, "rect", { x, y: y + size - fill, width: size, height: fill, class: "tilefill" });
      add(tile, "rect", { x, y, width: size, height: size, class: `tileedge${card.growing ? " growing" : ""}${card.bug ? " bug" : ""}` });
    });
    if (P.first && cards.length) {
      const first = cards[0], at = P.y + P.head + Math.ceil(cards.length / cols) * pitch + 10;
      text(g, P.x, at, cut(`first in line: ${cardKey(first.key)}${first.title ? `, ${first.title}` : ""}`, Math.floor(P.w / CHAR)), "dim");
    }
  }

  // The queue's hopper, its count and its first crates in run order, from the bottom up; a wait
  // at the queue clogs it and signs it
  function mapQueue(svg, doc, Q, tall) {
    const wait = doc.wait && doc.wait.station === "queue";
    const g = mapStation(svg, "queue", wait ? "station clogged" : "station");
    what(g, "queue");
    add(g, "path", { class: "hopper", d: `M${Q.x} ${Q.y}H${Q.x + Q.w}L${Q.x + Q.w - 12} ${Q.y + Q.h}H${Q.x + 12}Z` });
    const mid = Q.x + Q.w / 2;
    text(g, mid, Q.y + (tall ? 12 : 16), "QUEUE", "title", { "text-anchor": "middle" });
    if (wait) add(g, "path", { class: "sign", d: `M${Q.x + 14} ${Q.y + (tall ? 4 : 7)} l6 11 h-12 Z` });
    text(g, mid, Q.y + (tall ? 34 : 46), String(doc.queue.length), tall ? "num small" : "num", { "text-anchor": "middle" });
    const left = Q.x + (Q.w - (Q.cols * Q.pitch - (Q.pitch - Q.crate))) / 2;
    doc.queue.slice(0, Q.most).forEach((crate, i) => {
      const cx = left + (i % Q.cols) * Q.pitch, cy = Q.y + Q.h - 4 - Q.rise * (Math.floor(i / Q.cols) + 1);
      // A due review (f4-20) is a batch crate: no ticket, its role names it
      const key = crate.ticket || crate.role;
      const c = add(g, "g", { "data-key": `${crateKey(crate)}/${crate.milestone || ""}`, "data-queue-crate": key,
        "data-crate": key, "data-project": crate.project, tabindex: "0", role: "button" });
      const what = crate.ticket ? `${crate.ticket}: ${crate.title || ""}` : crate.title;
      add(c, "title", {}, `${plate(crate)}${crate.number} ${what}${crate.waits.length ? ` (waits: ${crate.waits.join(", ")})` : ""}`);
      add(c, "rect", { x: cx, y: cy, width: Q.crate, height: Q.rise - 4, class: `crate ${crate.kind}${crate.waits.length ? " waits" : ""}` });
      text(c, cx + Q.crate / 2, cy + Q.rise - 8, String(crate.number), "on", { "text-anchor": "middle" });
    });
  }

  // A machine from above: its plate, a light, a vent where there's room; then what it does. Under
  // 56 units tall it keeps one line under its name. `wait`: the runner waits here, so it's clogged.
  function mapMachine(svg, m, x, y, w, h, wait) {
    const working = m.state === "working" && !wait;
    const cls = ["machine", m.station, wait ? "clogged" : m.state, m.stand_in ? "stand-in" : ""].filter(Boolean).join(" ");
    const g = add(svg, "g", { class: cls, "data-machine": m.id });
    what(g, m.id);
    add(g, "title", {}, `${m.name} · ${m.where} · ${wait ? wait.words : m.state}${m.rating !== "" ? ` · rated ${m.rating}` : ""}`);
    add(g, "path", { class: "unit", d: `M${x} ${y}H${x + w - 8}l8 8V${y + h}H${x}Z` });
    add(g, "rect", { x: x + 5, y: y + 5, width: 5, height: 5, class: "led" });
    const full = h >= 56, vent = full && w >= 90;
    if (vent) add(g, "circle", { cx: x + w - 15, cy: y + 19, r: Math.min(9, 6 + m.scale * 2), class: "vent" });
    const fits = (words, from) => cut(words, Math.floor((w - from - 4) / CHAR));
    text(g, x + 14, y + 11, cut(m.name.toUpperCase(), Math.floor((w - 14 - (vent ? 26 : 4)) / CHAR)), "nm");
    let line = y + Math.min(26, h - 6);
    if (full) {
      text(g, x + 5, y + 24, fits(`${m.local ? "local" : "cloud"}${m.rating !== "" ? ` · ${m.rating}` : ""}`, 5), "dim");
      line = y + (h < 100 ? 44 : 50);
    }
    const second = full && line + 16 <= y + h - 3;  // room for a line under it
    if (wait) {
      add(g, "path", { d: `M${x + 11} ${line - 9} l6 11 h-12 Z`, class: "sign" });
      const who = { claude: " Claude", owner: " you" }[wait.kind] || "";
      text(g, x + 22, line, fits(`waits for${who}`, 22), "nm");
      if (second && m.reset) text(g, x + 5, line + 16, fits(`reset ${m.reset}`, 5), "dim");
    } else if (working && m.crate) {
      const c = m.crate, what = c.ticket ? short(c.ticket) : "job";
      const crate = add(g, "g", { "data-crate": c.ticket || c.role, "data-project": c.project,
        tabindex: "0", role: "button" });
      add(crate, "title", {}, `${plate(c)}${c.ticket || c.role}: ${c.title || ""}`);
      // what a finger hits: the crate, its minutes and the gap between them
      add(crate, "rect", { x: x + 3, y: line - (full ? 13 : 11), width: Math.min(w - 6, full ? 96 : w), height: full ? 20 : 15, class: "hit" });
      if (full) {
        add(crate, "rect", { x: x + 5, y: line - 10, width: 40, height: 15, class: `crate ${c.kind}` });
        text(crate, x + 25, line + 1, what, "on", { "text-anchor": "middle" });
        text(crate, x + 49, line + 1, fits(`${c.minutes} min`, 49), "nm");
        if (second) text(g, x + 5, line + 16, fits(`${plate(c)}attempt ${c.attempt}`, 5), "dim");
      } else {
        add(crate, "rect", { x: x + 5, y: line - 8, width: 8, height: 9, class: `crate ${c.kind}` });
        text(crate, x + 17, line, fits(`${plate(c)}${what} · ${c.minutes} min`, 17), "nm");
      }
    } else {
      const words = m.state === "waiting" ? `limit · reset ${m.reset}` : m.state === "off" ? "off: no role" : m.stand_in ? "standby" : "idle";
      text(g, x + 5, line, fits(words, 5), "dim");
    }
  }

  // Each station's machines side by side while each is 90 wide, else one above the other
  function mapMachines(svg, doc, L) {
    for (const [name, [x, y, w, h]] of Object.entries(L.machines)) {
      const own = doc.machines.filter((m) => m.station === name);
      const n = own.length, gap = 6;
      const across = Math.min(L.most, (w - gap * (n - 1)) / n), down = (h - gap * (n - 1)) / n;
      own.forEach((m, i) => {
        const wait = doc.wait && doc.wait.machine === m.id ? doc.wait : null;
        if (n === 1 || across >= 90) mapMachine(svg, m, x + i * (across + gap), y, across, h, wait);
        else mapMachine(svg, m, x, y + i * (down + gap), w, down, wait);
      });
    }
  }

  // The checks: a gate with the light that flashes for each result
  function mapChecks(svg, [x, y, w, h], tall) {
    const g = mapStation(svg, "checks");
    what(g, "checks");
    add(g, "path", { class: "gate", d: `M${x} ${y + 8}l8 -8H${x + w - 8}l8 8V${y + h - 8}l-8 8H${x + 8}l-8 -8Z` });
    add(g, "circle", { cx: x + w / 2, cy: y + (tall ? 18 : 30), r: tall ? 8 : 11, class: "light" });
    text(g, x + w / 2, y + h - (tall ? 12 : 20), "CHECKS", "title", { "text-anchor": "middle" });
  }

  // Merged today, ripe and harvested: a box with its name and number, then what it holds
  function box(svg, id, [x, y, w, h], name, count, cls, draw = null) {
    const g = mapStation(svg, id);
    what(g, id);
    add(g, "rect", { x, y, width: w, height: h, class: cls });
    ticks(g, x, y, w, h);
    text(g, x + 7, y + 15, name, "title");
    text(g, x + 7, y + 42, String(count), "num");
    if (draw) draw(g, x, y, w, h, x + 7 + String(count).length * 15 + 8);
  }

  function boxes(svg, doc, count, L, tall) {
    box(svg, "merged", L.merged, "MERGED TODAY", count.merged, "unit");
    box(svg, "ripe", L.ripe, "RIPE", count.ripe, "ripebox", (g, x, y, w, h, after) => {
      text(g, after, y + 42, cut(tall ? "sign off" : "yours to sign off", Math.floor((x + w - after - 4) / CHAR)), "dim");
      doc.field.ripe.slice(0, Math.floor((h - 64) / 15)).forEach((m, i) =>
        text(g, x + 7, y + 60 + i * 15, cut(`${plate(m)}${cardKey(m.key)}${m.title ? ` · ${m.title}` : ""}`, Math.floor((w - 14) / CHAR)), "nm"));
    });
    box(svg, "stash", L.stash, "HARVESTED", count.stash, "unit", (g, x, y, w, h) => {
      const cols = 3, tw = (w - 14 - (cols - 1) * 3) / cols;
      doc.field.stash.slice(0, cols * Math.floor((h - 56) / 20)).forEach((m, i) => {
        const tx = x + 7 + (i % cols) * (tw + 3), ty = y + 52 + Math.floor(i / cols) * 20;
        add(g, "rect", { x: tx, y: ty, width: tw, height: 17, class: "seedplot" });
        text(g, tx + tw / 2, ty + 12, cut(cardKey(m.key), Math.floor(tw / 5.5)), "chip-t", { "text-anchor": "middle" });
      });
    });
  }

  // The key, on the wide map (a phone's comes behind a "?", f199-05)
  function legend(svg, [x, y, w, h]) {
    const g = add(svg, "g", { "data-legend": "" });
    add(g, "rect", { x, y, width: w, height: h, class: "zone" });
    ticks(g, x, y, w, h);
    text(g, x + 8, y + 15, "HOW TO READ IT", "title");
    const row = (i) => y + 29 + i * 13;  // each line's baseline
    [["lead", "lead ticket"], ["developer", "developer ticket"], ["batch", "review or planner job"]].forEach(([kind, words], i) => {
      add(g, "rect", { x: x + 8, y: row(i) - 8, width: 14, height: 9, class: `crate ${kind}` });
      text(g, x + 28, row(i), words);
    });
    [["var(--roller)", "1", "belt carrying now"], ["var(--roller)", ".5", "faint: work went this way today"],
      ["var(--critical)", ".5", "failed work coming back"]].forEach(([stroke, opacity, words], i) => {
      add(g, "path", { d: `M${x + 8} ${row(3 + i) - 3}h14`, class: "swatch-line", stroke, opacity });
      text(g, x + 28, row(3 + i), words);
    });
    // A planted card's tile: its fill, then its two edges
    const tile = (tx, ty, edge, fill) => {
      add(g, "rect", { x: tx, y: ty, width: 9, height: 9, class: "tilebg" });
      if (fill) add(g, "rect", { x: tx, y: ty + 4, width: 9, height: 5, class: "tilefill" });
      add(g, "rect", { x: tx, y: ty, width: 9, height: 9, class: `tileedge${edge}` });
    };
    tile(x + 10, row(6) - 8, "", true);
    text(g, x + 28, row(6), "card tile: fill, tickets merged");
    tile(x + 10, row(7) - 8, " growing", false);
    text(g, x + 28, row(7), "started");
    tile(x + 90, row(7) - 8, " bug", false);
    text(g, x + 108, row(7), "dashed: a bug");
    text(g, x + 8, row(8), "numbers: how many went that way today", "dim");
  }

  // What runs now, always at the top: the working machine, its crate and minutes; or the wait's
  // sign and words
  function mapStatus(svg, doc, L) {
    const g = add(svg, "g", { "data-status": doc.wait ? doc.wait.kind : "" });
    const most = Math.floor((L.w - 26) / 6.6);  // at 11 px
    if (doc.wait) {
      add(g, "path", { d: `M12 ${L.statusY - 9} l6 11 h-12 Z`, class: "sign" });
      text(g, 22, L.statusY, cut(doc.wait.words, most), "status");
      return;
    }
    const m = doc.machines.find((one) => one.state === "working" && one.crate);
    const c = m ? m.crate : null;
    const words = c ? `${m.name} · ${plate(c)}${c.ticket ? short(c.ticket) : c.title || c.role} · ${c.minutes} min` : "nothing is running";
    text(g, 8, L.statusY, cut(`NOW · ${words}`, most), "status");
  }

  const WHAT = {
    seeds: ["Seed", "65 ideas and set-aside tickets. A conversation with the lead plans them. On the page: opens the list."],
    sprouting: ["Sprouting", "8 cards being planned with the lead. On the page: opens the Planning room."],
    planted: ["Planted", "57 cards in line for the factory, in the board's order; 19 have a ticket started. On the page: opens this list, each card a link to its page."],
    queue: ["Queue", "105 tickets in run order. Faded, dashed crates wait for another ticket."],
    checks: ["Checks", "The runner's checks on each ticket's work: the light flashes green for a pass, red for a fail."],
    merged: ["Merged today", "Tickets whose work reached main today."],
    ripe: ["Ripe", "Every ticket done and the review written: yours to sign off. On the page: opens the review."],
    stash: ["Harvested", "65 cards signed off, the latest first."],
    legend: ["How to read the map", "Orange crate: a lead ticket. Blue crate: a developer ticket. Peach crate: a review or a planner job.\nYellow belt: carrying now. Faint yellow: work went this way today, and its number says how many. Thin red belt: failed work coming back.\nA tile is a planted card: yellow fill, its merged tickets; orange edge, a ticket started; dashed, a bug."],
  };

  const BELT_LABELS = {
    "seeds→planting": ["sprouting", "Cards move this way when you plan and approve them."],
    "planting→rows": ["planted", "Cards move this way when you plan and approve them."],
    "rows→queue": ["tickets", "Cards move this way when you plan and approve them."],
    "queue→lead": ["lead tickets", "Cards move this way when you plan and approve them."],
    "queue→developers": ["developer", "Cards move this way when you plan and approve them."],
    "lead→checks": ["lead's work", "Cards move this way when you plan and approve them."],
    "developers→checks": ["to checks", "Cards move this way when you plan and approve them."],
    "checks→developers": ["failed: retry", "Cards move this way when you plan and approve them."],
    "checks→lead": ["failed twice: direction · 3×: escalation", "Cards move this way when you plan and approve them."],
    "checks→merged": ["merged", "Cards move this way when you plan and approve them."],
    "merged→ripe": ["ripened", "Cards move this way when you plan and approve them."],
    "ripe→stash": ["your sign-off", "Cards move this way when you plan and approve them."],
    "merged→reviewers": ["checkpoints", "Cards move this way when you plan and approve them."],
  };

  // A zone, station or plot that a tap opens the card for: marks it and records what to show.
  function what(g, key) { g.setAttribute("data-what", key); g.classList.add("tap"); g.setAttribute("tabindex", "0"); g.setAttribute("role", "button"); }

  function drawMap(map, doc, L) {
    map.setAttribute("viewBox", `0 0 ${L.w} ${L.h}`);
    const svg = document.createElementNS(NS, "svg");  // drawn aside, then morphed into `map`
    const tall = L === TALL;
    const count = Object.fromEntries(doc.stations.map((s) => [s.id, s.count]));
    const grid = add(add(svg, "defs"), "pattern", { id: "map-grid", width: 20, height: 20, patternUnits: "userSpaceOnUse" });
    add(grid, "path", { d: "M20 0V20H0", class: "gridline" });
    add(svg, "rect", { x: 0, y: 0, width: L.w, height: L.h, class: "ground" });
    add(svg, "rect", { x: 0, y: 0, width: L.w, height: L.h, fill: "url(#map-grid)" });
    for (const [key, zone] of Object.entries(L.zones)) mapZone(svg, key, zone);
    doc.belts.forEach((b) => mapBelt(svg, b, L));
    plot(svg, "seeds", L.seeds, count.seeds, "SEED");
    plot(svg, "planting", L.planting, count.planting, "SPROUTING");
    planted(svg, doc, count, L.rows);
    mapQueue(svg, doc, L.queue, tall);
    mapMachines(svg, doc, L);
    mapChecks(svg, L.checks, tall);
    boxes(svg, doc, count, L, tall);
    if (L.legend) {
      legend(svg, L.legend);
    } else {
      const g = add(svg, "g", {});
      what(g, "legend");
      add(g, "rect", { x: 330, y: 2, width: 26, height: 17, class: "seedplot" });
      text(g, 343, 15, "?", "title", { "text-anchor": "middle" });
    }
    chips(svg, doc, L);
    mapStatus(svg, doc, L);
    morph(map, svg);
  }

  const narrow = () => window.innerWidth < 640;
  const shown = () => document.getElementById("map");

  let shownDoc = null;  // the document the map last drew, live or replayed: the card's
  let cardCrate = null;  // the crate the card shows; null: closed. A redraw shows it again
  const SEEDS = Symbol("seeds");  // as `cardCrate`: the card lists the set-aside tickets
  let mapCardKey = null;  // the map element the card shows; null: closed. A redraw shows it again

  function drawFloor(doc) {
    manyProjects = Boolean(doc.many_projects);
    drawMap(shown(), doc, table());
    shownDoc = doc;
    if (cardCrate === SEEDS) showSeeds();
    else if (cardCrate) showCard(cardCrate.key, cardCrate.project);
    if (mapCardKey) showMapCard(mapCardKey, doc);
  }

  let drawn = null;  // the live document last drawn, and from which table; null: draw it again

  function drawAll(root) {
    const block = root.querySelector ? root.querySelector("#factory-line") : null;
    if (replaying || !block || !shown()) return;  // a replay holds the map
    const doc = JSON.parse(block.textContent);
    // `at` alone draws nothing; a phone turned draws the map's other table
    const now = JSON.stringify([table() === WIDE, { ...doc, at: null }]);
    if (now === drawn) return;
    drawn = now;
    drawFloor(doc);
    const cur = {};
    for (const b of doc.belts) cur[b.id] = b.today || 0;
    const prev = _prev;
    _prev = cur;
    if (!prev) return;  // the first draw: today's counts so far are no news
    const light = shown().querySelector(".light");
    if (!light) return;
    if (cur["checks→merged"] > prev["checks→merged"]) flash(light, "flash-green");
    else if (cur["checks→developers"] > prev["checks→developers"]) flash(light, "flash-red");
    else if (cur["checks→lead"] > prev["checks→lead"]) flash(light, "flash-orange");
  }

  // --- replay (f3-07): the floor as it was at `since`; f3-11 steps through `replaying.events`

  let replaying = null;  // /line/replay's {since, until, line, events} while replaying
  let step = 0;  // how many of replaying.events the floor shows
  let playing = null;  // Play's timer

  // One event applied to the document `doc` (a copy of replaying.line), as live_line would
  // have it after the event. `crates` remembers each crate's {ticket, project, title, kind} and
  // attempts, by `crateKey`: a ticket id is unique only inside its project (F132 D9).
  function apply(doc, event, crates) {
    if (event.at.slice(0, 10) !== doc.at.slice(0, 10)) {  // past midnight: today's counts restart
      doc.belts.forEach((b) => { if (b.today !== null) b.today = 0; });
      doc.merged = [];
    }
    doc.at = event.at;
    if (event.kind === "trip") {
      const moved = { ticket: event.crate, project: event.project };
      const crate = crates[crateKey(moved)] || { ...moved, title: null, kind: "developer" };
      doc.queue = doc.queue.filter((c) => crateKey(c) !== crateKey(moved));
      if (event.to === "queue") doc.queue.unshift({ ...crate, milestone: null, waits: [] });
      if (event.to === "merged") doc.merged.push({ ticket: crate.ticket, project: crate.project, title: crate.title, kind: crate.kind });
      doc.queue.forEach((c, n) => { c.number = n + 1; });
      doc.belts.forEach((b) => {
        b.carrying = event.belts.includes(b.id);
        if (b.carrying && b.today !== null) b.today += 1;
      });
    } else if (event.kind === "machine") {
      const m = doc.machines.find((one) => one.id === event.machine);
      if (!m) return;
      m.state = event.state;
      m.reset = event.reset;
      const on = { ticket: event.ticket, project: event.project };
      if (!event.ticket) {
        m.crate = null;
      } else if (!m.crate || crateKey(m.crate) !== crateKey(on)) {
        const crate = crates[crateKey(on)] || { ...on, title: null, kind: "developer" };
        crate.attempt = (crate.attempt || 0) + 1;
        crates[crateKey(on)] = crate;
        m.crate = { ticket: crate.ticket, project: crate.project, title: crate.title, kind: crate.kind, role: null, attempt: crate.attempt, minutes: 0 };
        m.started = Date.parse(event.at);
      }
    }
    doc.machines.forEach((m) => {  // a working crate's minutes run on with the clock
      if (m.crate && m.started !== undefined) m.crate.minutes = Math.floor((Date.parse(event.at) - m.started) / 60000);
    });
    const count = { queue: doc.queue.length, merged: doc.merged.length };
    doc.stations.forEach((s) => { if (s.id in count) s.count = count[s.id]; });
  }

  // The event in words, after its own clock (the `at` string's, never the browser's zone).
  function words(event) {
    const clock = event.at.slice(11, 16);
    if (event.kind === "trip") {
      const to = event.to === null ? "leaves the line" : event.to === "queue" ? "goes back to the queue" : `goes to ${event.to}`;
      return `${clock} ${plate(event)}${event.crate} ${to}`;
    }
    if (event.kind === "check") {
      return `${clock} ${plate(event)}${event.crate} ${event.passed ? "passed checks" : `failed checks${event.gate ? `: ${event.gate}` : ""}`}`;
    }
    if (event.kind === "machine") {
      if (event.state === "working") return `${clock} ${event.machine} works on ${plate(event)}${event.ticket}`;
      if (event.state === "waiting") return `${clock} ${event.machine} waits for its limit, resets ${event.reset}`;
      return `${clock} ${event.machine} is ${event.state}`;
    }
    if (event.kind === "limit") {
      return `${clock} ${event.agent} ${event.state === "start" ? "reached its limit" : "is past its limit"}`;
    }
    if (event.kind === "card") {
      return `${clock} ${event.card} ${event.stage ? `moves to ${event.stage}` : "leaves the field"}`;
    }
    return `${clock} nothing works for ${event.minutes} min`;
  }

  // The floor after the first n events, its readout, and the checks light for a check.
  function show(n) {
    step = Math.max(0, Math.min(n, replaying.events.length));
    const doc = structuredClone(replaying.line);  // replaying.line stays as it came, for ◀
    const crates = {};
    for (const c of [...doc.queue, ...doc.merged]) crates[crateKey(c)] = { ticket: c.ticket, project: c.project, title: c.title, kind: c.kind };
    for (const m of doc.machines) {
      if (!m.crate) continue;
      if (m.crate.ticket) crates[crateKey(m.crate)] = { ...m.crate };
      m.started = Date.parse(doc.at) - m.crate.minutes * 60000;
    }
    replaying.events.slice(0, step).forEach((event) => apply(doc, event, crates));
    drawFloor(doc);
    const readout = document.getElementById("replay-readout");
    if (step === 0) {
      const clock = replaying.since.slice(11, 16);  // the server's own clock, not the browser's
      readout.textContent = `${plural(replaying.events.length, "event", "events")} since ${clock}`;
      return;
    }
    const event = replaying.events[step - 1];
    readout.textContent = words(event);
    if (event.kind === "check") {
      const light = shown().querySelector(".light");
      if (light) flash(light, event.passed ? "flash-green" : "flash-red");
    }
  }

  function stop() {
    clearTimeout(playing);
    playing = null;
    document.getElementById("replay-play").textContent = "Play";
  }

  function tick() {
    show(step + 1);
    if (step >= replaying.events.length) return stop();
    playing = setTimeout(tick, Number(document.getElementById("replay-speed").value));
  }

  function play() {
    if (playing) return stop();
    if (step >= replaying.events.length) show(0);
    document.getElementById("replay-play").textContent = "Pause";
    playing = setTimeout(tick, Number(document.getElementById("replay-speed").value));
  }

  async function startReplay() {
    // the chosen stretch's replay: `#replay-span` keeps its address on the page (f3-21)
    const page = document.querySelector("[data-replay]");
    const response = await fetch(page.dataset.replay, { headers: { Accept: "application/json" } });
    if (!response.ok) return;
    stop();
    replaying = await response.json();
    show(0);
    document.getElementById("replay-controls").hidden = false;
    document.getElementById("replay").classList.add("replaying");
  }

  function backToLive() {
    stop();
    replaying = null;
    document.getElementById("replay-controls").hidden = true;
    document.getElementById("replay").classList.remove("replaying");
    drawn = null;  // the floor shows the replay's
    drawAll(document);
  }

  document.addEventListener("htmx:beforeRequest", (event) => {
    if (replaying && event.target.id === "line-live") event.preventDefault();  // paused
  });
  // The 5 s refresh's document: kept in the block, drawn unless a replay holds the floor.
  document.addEventListener("htmx:afterRequest", (event) => {
    if (event.target.id !== "line-live" || !event.detail.successful) return;
    document.getElementById("factory-line").textContent = event.detail.xhr.responseText;
    drawAll(document);
  });
  addEventListener("resize", () => {  // a phone turned: the map's other table
    if (replaying) drawFloor(shownDoc);
    else drawAll(document);
  });
  document.getElementById("replay-start")?.addEventListener("click", startReplay);

  // A stretch chosen in `select`: its address goes in the bar without a reload (f9-14); returns
  // the address's query, its project and since.
  function chosen(select) {
    const query = new URL(select.value, window.location.origin).search;
    window.history.pushState(null, "", window.location.pathname + query);
    return query;
  }
  document.getElementById("replay-span")?.addEventListener("change", (e) => {
    document.querySelector("[data-replay]").dataset.replay = `/line/replay${chosen(e.target)}`;
  });
  // While you were away's own choice (F199 D7): its panel swapped in place. The select moves to
  // the new panel: only the page knows when the owner last looked, since opening it moved the cookie.
  document.getElementById("away-span")?.addEventListener("change", async (e) => {
    const select = e.target, asked = select.value;
    const response = await fetch(`/away${chosen(select)}`);
    if (!response.ok) return;
    const holder = document.createElement("div");
    holder.innerHTML = await response.text();
    if (select.value !== asked) return;  // another stretch was chosen since
    const focused = document.activeElement === select;
    const fresh = holder.querySelector("#away");
    fresh.querySelector(".away-head").append(select);
    document.getElementById("away").replaceWith(fresh);
    if (focused) select.focus();
  });
  document.getElementById("replay-live")?.addEventListener("click", backToLive);
  document.getElementById("replay-play")?.addEventListener("click", play);
  document.getElementById("replay-prev")?.addEventListener("click", () => { stop(); show(step - 1); });
  document.getElementById("replay-next")?.addEventListener("click", () => { stop(); show(step + 1); });

  // --- crate card (f3-19): click a crate to see its details -------------------------------
  // Built from nodes and text, never HTML: a title, an id or the page's ?project= could hold
  // markup (f3 review, f3-F1). It reads the document the map last drew, live or replayed. One card
  // shows at a time: this one or the map's.

  function crateInfo(doc, key, project) {
    // a batch: its role; the same id in another project is another crate
    const own = (c) => (c.ticket === key || (!c.ticket && c.role === key)) && (!project || c.project === project);
    for (const c of doc.queue) if (own(c)) return { ...c, _source: "queue" };
    for (const m of doc.machines) if (m.crate && own(m.crate)) return { ...m.crate, _source: "machine", _agent: m.name };
    for (const c of doc.merged) if (own(c)) return { ...c, _source: "merged" };
    return null;
  }

  function el(tag, cls, words = null) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (words !== null) node.textContent = String(words);
    return node;
  }

  function meta(pairs) {
    const dl = el("dl", "card-meta");
    for (const [term, value] of pairs) dl.append(el("dt", "", term), el("dd", "", value));
    return dl;
  }

  function showCard(key, project = null) {
    const card = document.getElementById("crate-card");
    if (!card || !key || !shownDoc) return;
    const info = crateInfo(shownDoc, key, project);
    if (!info) return;
    cardCrate = { key, project };
    const parts = [];
    if (plate(info)) parts.push(el("span", "proj", info.project));  // whose crate (F132 D3)
    if (info.ticket) {
      const link = el("a", "card-ticket", info.ticket);
      link.setAttribute("href", `/tickets/${encodeURIComponent(info.ticket)}${own_query(info.project)}`);
      parts.push(link);
      if (info.title) parts.push(el("div", "card-title", info.title));
      if (info.kind === "lead" || info.kind === "developer") parts.push(meta([["role", info.kind]]));
      if (info._source === "machine" && info._agent) {
        parts.push(meta([["agent", info._agent], ["attempt", info.attempt], ["time", `${info.minutes} min`]]));
      }
      if (info.waits && info.waits.length) parts.push(el("div", "card-waits", info.waits.join(", ")));
    } else {
      parts.push(el("span", "card-ticket", info.role || "batch"));
      if (info.title) parts.push(el("div", "card-title", info.title));
    }
    fillCard(card, parts);
  }

  function fillCard(card, parts) {
    hideMapCard();
    card.replaceChildren(...parts);
    // Close button on phone (f9-24)
    if (narrow()) {
      const close = el("button", "card-close", "Close");
      close.addEventListener("click", () => hideCard());
      card.append(close);
    }
    card.hidden = false;
  }

  // The seeds' card (f9-25): every set-aside ticket as a link, then the Tickets page's list.
  function showSeeds() {
    const card = document.getElementById("crate-card");
    if (!card || !shownDoc) return;
    cardCrate = SEEDS;
    const query = project_query();
    const list = el("ul", "card-list");
    for (const seed of shownDoc.field.later || []) {
      const item = el("li");
      if (plate(seed)) item.append(el("span", "proj", seed.project));
      const link = el("a", "card-ticket", seed.ticket);
      link.setAttribute("href", `/tickets/${encodeURIComponent(seed.ticket)}${own_query(seed.project)}`);
      item.append(link);
      if (seed.title) item.append(el("span", "card-title", seed.title));
      list.append(item);
    }
    const all = el("a", "card-all", "All set-aside tickets");
    all.setAttribute("href", `/tickets${query}#later`);
    fillCard(card, [el("div", "card-head", `${plural(list.children.length, "ticket", "tickets")} set aside`), list, all]);
  }

  function hideCard() {
    const card = document.getElementById("crate-card");
    if (card) card.hidden = true;
    cardCrate = null;
  }

  // The map card (F199-04): a tap on anything on the map says what it is, in plain words,
  // and links to where it lives. Built from nodes and text, never HTML.
  function showMapCard(key, doc) {
    const card = document.getElementById("map-card");
    if (!card || !key || !doc) return;
    const parts = [];
    if (key === "queue") {
      const words = `${doc.queue.length} tickets in run order. Faded, dashed crates wait for another ticket.`;
      const head = el("div", "card-head", `Queue · ${doc.queue.length}`);
      parts.push(head, el("div", "card-words", words));
      const first10 = doc.queue.slice(0, 10);
      if (first10.length) {
        const list = el("ul", "card-list");
        for (const crate of first10) {
          const item = el("li");
          if (plate(crate)) item.append(el("span", "proj", crate.project));
          const link = el("a", "card-ticket", crate.ticket || crate.role);
          link.setAttribute("href", `/tickets${own_query(crate.project)}`);
          item.append(link);
          if (crate.title) item.append(el("span", "card-title", crate.title));
          list.append(item);
        }
        parts.push(list);
      }
      const a = document.createElement("a");
      a.className = "card-all";
      a.href = `/tickets${project_query()}`;
      a.textContent = "The whole queue ›";
      parts.push(a);
    } else if (key === "planted") {
      const cards = plantedCards(doc);
      const head = el("div", "card-head", `${plural(cards.length, "card", "cards")} planted`);
      parts.push(head);
      const list = el("ul", "card-list");
      for (const card of cards) {
        const item = el("li");
        if (plate(card)) item.append(el("span", "proj", card.project));
        const link = el("a", "card-ticket", card.key);
        link.setAttribute("href", `/milestones/${encodeURIComponent(card.key)}${own_query(card.project)}`);
        item.append(link);
        if (card.title) item.append(el("span", "card-title", card.title));
        list.append(item);
      }
      parts.push(list);
    } else if (key in BELT_LABELS) {
      const [label, desc] = BELT_LABELS[key];
      parts.push(el("div", "card-head", `Belt: ${label}`), el("div", "card-words", desc));
    } else if (key === "checks") {
      const [title, words] = ["Checks", "The runner's checks on each ticket's work: the light flashes green for a pass, red for a fail."];
      parts.push(el("div", "card-head", title), el("div", "card-words", words));
    } else if (key === "merged") {
      const [title, words] = ["Merged today", "Tickets whose work reached main today."];
      parts.push(el("div", "card-head", title), el("div", "card-words", words));
    } else if (key === "ripe") {
      const items = doc.field.ripe || [];
      const head = el("div", "card-head", `Ripe · ${items.length}`);
      parts.push(head, el("div", "card-words", "Every ticket done and the review written: yours to sign off."));
      const first10 = items.slice(0, 10);
      if (first10.length) {
        const list = el("ul", "card-list");
        for (const m of first10) {
          const item = el("li");
          if (plate(m)) item.append(el("span", "proj", m.project));
          const link = el("a", "card-ticket", m.key);
          link.setAttribute("href", `/milestones/${encodeURIComponent(m.key)}${own_query(m.project)}`);
          item.append(link);
          if (m.title) item.append(el("span", "card-title", m.title));
          list.append(item);
        }
        parts.push(list);
      }
    } else if (key === "stash") {
      const items = doc.field.stash || [];
      const head = el("div", "card-head", `Harvested · ${items.length}`);
      parts.push(head, el("div", "card-words", "Cards signed off, the latest first."));
      const first10 = items.slice(0, 10);
      if (first10.length) {
        const list = el("ul", "card-list");
        for (const m of first10) {
          const item = el("li");
          if (plate(m)) item.append(el("span", "proj", m.project));
          const link = el("a", "card-ticket", m.key);
          link.setAttribute("href", `/milestones/${encodeURIComponent(m.key)}${own_query(m.project)}`);
          item.append(link);
          if (m.title) item.append(el("span", "card-title", m.title));
          list.append(item);
        }
        parts.push(list);
      }
    } else if (key === "legend") {
      const words = "Orange crate: a lead ticket. Blue crate: a developer ticket.\nA tile is a planted card: yellow fill its merged tickets; orange edge a ticket started; dashed, a bug.";
      parts.push(el("div", "card-head", "How to read the map"), el("div", "card-words", words));
    } else if (key === "sprouting" || key === "planting") {
      const count = doc.field.planted ? doc.field.planted.length : 0;
      const words = count ? `${count} cards being planned with the lead. On the page: opens the Planning room.` : "Cards being planned with the lead. On the page: opens the Planning room.";
      const a = document.createElement("a");
      a.className = "card-all";
      a.href = `/planning${project_query()}`;
      a.textContent = "Planning ›";
      parts.push(el("div", "card-head", "Sprouting"), el("div", "card-words", words), a);
    } else {
      const m = doc.machines.find((one) => one.id === key);
      if (!m) return;
      const title = m.name;
      const rating = m.rating !== "" ? `rated ${m.rating}` : "not rated yet";
      const station = m.station === "developers" ? "the developer bay" : m.station === "lead" ? "the lead" : "reviewers";
      const working = m.state === "working" && m.crate;
      const on = working ? `${m.crate.ticket || "job"} · ${m.crate.minutes} min` : m.state;
      const parts2 = [el("div", "card-head", title), el("div", "card-words", `${m.where}, ${rating}. Station: ${station}. On the page: its crate, and a link to the agent.`)];
      if (working) {
        parts2.push(meta([["on", on], ["station", station]]));
      }
      const agentsLink = document.createElement("a");
      agentsLink.className = "card-all";
      agentsLink.href = `/agents#${m.station}`;
      agentsLink.textContent = "Agents ›";
      parts2.push(agentsLink);
      parts.push(...parts2);
    }
    hideCard();
    mapCardKey = key;
    card.replaceChildren(...parts);
    card.hidden = false;
  }

  function hideMapCard() {
    const card = document.getElementById("map-card");
    if (card) card.hidden = true;
    mapCardKey = null;
  }

  // The card for what was tapped: a crate's own before the station's it sits in; the seeds' list;
  // else the map's words. False when nothing tapped has one.
  function openCard(target) {
    const crate = target.closest("[data-crate]");
    const part = target.closest("[data-what]");
    if (crate) showCard(crate.dataset.crate, crate.dataset.project);
    else if (part && part.dataset.what === "seeds") showSeeds();
    else if (part) showMapCard(part.dataset.what, shownDoc);
    return Boolean(crate || part);
  }

  document.addEventListener("click", (e) => {
    if (openCard(e.target)) return;
    const mapCard = document.getElementById("map-card");
    if (mapCard && !mapCard.hidden && !mapCard.contains(e.target)) hideMapCard();
    const card = document.getElementById("crate-card");
    if (card && !card.hidden && !card.contains(e.target)) hideCard();
  });

  // Keyboard: Enter opens, Escape closes
  document.addEventListener("keydown", (e) => {
    const card = document.getElementById("crate-card");
    if (e.key === "Escape" && card && !card.hidden) { hideCard(); return; }
    const mapCard = document.getElementById("map-card");
    if (e.key === "Escape" && mapCard && !mapCard.hidden) { hideMapCard(); return; }
    if (e.key === "Enter" && openCard(e.target)) e.preventDefault();
  });

  // The map's Full screen button (f199-05): only on the map's page, and only where the browser
  // allows it; its words follow the state, which Escape changes too
  const fsBtn = document.querySelector(".map-fullscreen");
  if (fsBtn && document.fullscreenEnabled) {
    fsBtn.hidden = false;
    fsBtn.addEventListener("click", () => {
      if (document.fullscreenElement) document.exitFullscreen();
      else document.documentElement.requestFullscreen();
    });
    document.addEventListener("fullscreenchange", () => {
      fsBtn.textContent = document.fullscreenElement ? "Exit full screen" : "Full screen";
    });
  }

  drawAll(document);
  document.addEventListener("htmx:load", (event) => drawAll(event.detail.elt));
})();
