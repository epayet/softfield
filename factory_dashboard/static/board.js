// The board's field (F15 D2): under 900 px one stage shows at a time, the planted one at first
// or the one the address names (#stage-ripe), and a press on a plot shows its stage. From
// 900 px dashboard.css shows every stage whatever is picked, so a plot is only a count there.
// Without this script every stage shows, stacked.
//
// The board's order (F15 D1, D3, D9, after .softfield/cards/f15-mockup/board-edit.html): a card
// of a stage the owner orders is dragged by its grip, or moved with its ⋯ menu, inside its
// stage. What is out of place is worked out from the order, not from what was touched, and
// shows dashed until sent. "Send new order" posts one reorder: the page's whole open line
// (#board-line), each moved card just before the card it was dropped above. Then the field is
// fetched again and shows the order on its way.
//
// The field follows the work (F209 D4–D6): every 10 s, and at once on coming back to the page,
// it fetches itself and swaps only the parts whose text changed since the last answer, so an
// unchanged board touches nothing. A drag, moves not sent, the ⋯ menu or liveIdle hold it, and
// the plate's small line says when it isn't fresh.
(() => {
  const field = document.getElementById("field");
  const plots = [...document.querySelectorAll(".plot")];
  if (!field || !plots.length) return;
  // The parts as the server last sent them: setUp and show change the page's own copy.
  const textOf = (doc) => ({
    now: doc.getElementById("board-now")?.outerHTML,
    stages: doc.querySelector("#field .stages")?.outerHTML,
    line: doc.getElementById("board-line")?.textContent,
  });
  let last = textOf(document);
  const stages = plots.map((plot) => plot.dataset.stage);
  const named = () => {
    const stage = location.hash.replace(/^#stage-/, "");
    return stages.includes(stage) ? stage : null;
  };
  const show = (stage) => {
    field.dataset.shown = stage;
    for (const plot of plots) plot.setAttribute("aria-pressed", String(plot.dataset.stage === stage));
    for (const column of field.querySelectorAll(".stage")) {
      column.classList.toggle("shown", column.id === `stage-${stage}`);
    }
  };
  const pick = (stage) => {
    show(stage);
    // the address keeps the stage for a reload, without the jump a link would make
    history.replaceState(null, "", `#stage-${stage}`);
  };
  for (const plot of plots) plot.addEventListener("click", () => pick(plot.dataset.stage));
  addEventListener("hashchange", () => named() && show(named()));
  show(named() || "planted");

  const PLACED = ["seed", "sprouting", "planted"]; // the stages the owner orders
  const bar = document.getElementById("order-bar");
  const sheet = document.getElementById("order-sheet");
  let stageOf = {}; // each open card's stage, by its key
  let came = []; // the open line as the page came
  let line = []; // and as moved now
  let moved = new Set();

  // The plate's small line (D6): moves not sent hold the refresh; a failed fetch says since when
  const EVERY = "refreshes every 10 s";
  let goodAt = new Date(); // the last good answer, the page's own load at first
  let failed = false;
  let held = false; // liveIdle held the last follow turn
  const clock = (d) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  const sayFresh = () => {
    const text = moved.size ? "Refresh held: your moves aren't sent yet"
      : failed ? `Not updated since ${clock(goodAt)}: the dashboard doesn't answer`
      : held ? "Refresh held while you scroll or type" : EVERY;
    for (const s of document.querySelectorAll("#board-now .fresh")) {
      s.textContent = text;
      s.classList.toggle("stale", text !== EVERY);
    }
  };

  const inStage = (keys, stage) => keys.filter((key) => stageOf[key] === stage);
  const slot = (key) => field.querySelector(`.slot[data-key="${CSS.escape(key)}"]`);
  const shownIn = (stage) => [...field.querySelectorAll(`.slot[data-stage="${stage}"]`)].map((s) => s.dataset.key);

  // Each card in its place, marked when moved (order.js says which are), and the bar while
  // anything is
  const work = () => {
    moved = new Set();
    for (const stage of PLACED) {
      const now = inStage(line, stage), before = inStage(came, stage);
      for (const key of Order.outOfPlace(before, now)) moved.add(key);
      const list = field.querySelector(`#stage-${stage} .cards`);
      const slots = now.map(slot).filter(Boolean);
      for (const s of slots) list.append(s);
      for (const s of slots) {
        const key = s.dataset.key, card = s.querySelector(".card"), out = moved.has(key);
        const place = card.querySelector(".card-meta b");
        if (place) place.textContent = `#${now.indexOf(key) + 1}`;
        card.classList.toggle("moved", out);
        const way = card.querySelector(".card-way:not(.card-moved)");
        if (way) way.hidden = out; // the order on its way, replaced by this one
        let note = card.querySelector(".card-moved");
        if (out && !note) {
          note = document.createElement("span");
          note.className = "card-way card-moved";
          card.append(note);
        }
        if (out) note.textContent = `moved · was #${before.indexOf(key) + 1} · not sent yet`;
        else if (note) note.remove();
      }
    }
    bar.hidden = !moved.size;
    document.body.classList.toggle("has-order-bar", !bar.hidden);
    document.body.style.setProperty("--order-bar-h", `${bar.hidden ? 0 : bar.offsetHeight}px`);
    bar.querySelector("p").textContent =
      `${moved.size} card${moved.size === 1 ? "" : "s"} moved. Nothing is sent yet.`;
    sayFresh();
  };

  // ``key`` goes just before ``before`` in the whole line, or just after ``after``
  const move = (key, to) => {
    const next = Order.move(line, key, to);
    if (next === line) return;
    line = next;
    work();
  };

  // The menu: Top, Up, Down and Bottom among the cards shown in the card's stage
  let menuFor = null;
  for (const button of sheet.querySelectorAll("[data-move]")) {
    button.addEventListener("click", () => {
      const { key, stage, opener } = menuFor;
      const to = Order.menuMove(shownIn(stage), key, button.dataset.move);
      if (to) move(key, to);
      sheet.close();
      opener.focus();
    });
  }

  // The card's own actions, copied from its slot's template on each ⋯ (F15 D7). "Set aside"
  // posts an archive request for its conversation, which the runner does at its next pick.
  const actions = sheet.querySelector(".order-actions");
  actions.addEventListener("click", async (e) => {
    const aside = e.target.closest(".set-aside");
    if (!aside || aside.disabled) return;
    const { key } = menuFor;
    aside.disabled = true;
    aside.textContent = "Set aside · on its way";
    if (!(await Order.send("archive", field.dataset.project, "on", { subject: aside.dataset.thread }))) {
      aside.disabled = false;
      aside.textContent = "Set aside · not sent, try again";
      return;
    }
    // the slot's own copy says so too, for the next ⋯ before the page is fetched again
    const own = slot(key)?.querySelector("template.card-actions")?.content.querySelector(".set-aside");
    if (own) { own.disabled = true; own.textContent = aside.textContent; }
  });

  // A card is dragged by its grip (order.js) and lands among its own stage's cards only, above
  // the bar
  const footOf = () => (bar.hidden ? 0 : bar.offsetHeight);

  // Find (F283 D1, D2, D4): typing lights up the cards whose shown key or title holds every
  // word, and fades the others in their places, with no request. A card number (f38, 38) matches
  // a key whole. Nothing is lit until the box is typed in or Enter is pressed in it.
  const box = document.querySelector("#board-filter input[type=search]");
  // beside it "N lit" and Next ›, and on each plot its stage's share (D3)
  const found = document.querySelector("#board-filter .found");
  const count = found.querySelector("[data-count]");
  const next = found.querySelector("[data-next]");
  let words = [];
  let at = null; // the index in the lit list that Next › went to last
  const NUMBER = /^f?(\d+)$/;
  const escape = (word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const tally = () => {
    const lit = [...field.querySelectorAll(".slot.lit")];
    found.hidden = !words.length;
    count.textContent = `${lit.length} lit`;
    next.disabled = !lit.length;
    for (const plot of plots) {
      const share = lit.filter((s) => s.dataset.stage === plot.dataset.stage).length;
      const tag = plot.querySelector(".hits");
      tag.hidden = !words.length;
      tag.textContent = `${share} lit`;
      tag.classList.toggle("none", !share);
    }
    // the floating plate (F283-03 D5): "N of M lit" and what was typed
    const plate = document.getElementById("find-plate");
    const where = plate.querySelector("[data-where]");
    const what = plate.querySelector("[data-what]");
    const pos = lit.findIndex((s) => s.dataset.key === at);
    where.textContent = (pos < 0 ? "–" : pos + 1) + " of " + lit.length + " lit";
    what.textContent = box.value;
    // show the plate only while words aren't empty and the form is out of sight
    plate.hidden = !words.length || plate._inView !== false;
  };
  const light = () => {
    field.classList.toggle("finding", words.length > 0);
    // the words marked in a title, the longest first; a card number is the key's alone
    const plain = words.filter((word) => !NUMBER.test(word)).sort((a, b) => b.length - a.length);
    const marked = plain.length ? new RegExp(`(${plain.map(escape).join("|")})`, "i") : null;
    for (const s of field.querySelectorAll(".slot")) {
      const key = s.querySelector(".card-meta span").textContent.toLowerCase();
      const title = s.querySelector(".card-title");
      const text = title.textContent;
      const hit = words.length > 0 && words.every((word) => {
        const number = word.match(NUMBER);
        if (number) return key === `f${number[1]}`;
        return key.includes(word) || text.toLowerCase().includes(word);
      });
      s.classList.toggle("lit", hit);
      // split on a captured group: every odd part is a match. Text nodes only, never HTML
      const parts = hit && marked ? text.split(marked) : [text];
      title.replaceChildren(...parts.map((part, i) => {
        if (!(i % 2)) return part;
        const mark = document.createElement("mark");
        mark.textContent = part;
        return mark;
      }));
    }
    tally();
  };
  const find = () => {
    words = box.value.toLowerCase().split(/\s+/).filter(Boolean);
    light();
  };
  // step through lit cards in the page's order, round at both ends; ``dir`` is -1 or 1
  const step = (dir) => {
    const lit = [...field.querySelectorAll(".slot.lit")];
    if (!lit.length) return;
    const idx = lit.findIndex((s) => s.dataset.key === at);
    const nextIdx = (idx + dir + lit.length) % lit.length;
    at = lit[nextIdx].dataset.key;
    const stage = lit[nextIdx].dataset.stage;
    if (matchMedia("(max-width: 899px)").matches && field.dataset.shown !== stage) pick(stage);
    // the focus first, without its own jump, which would cut the smooth scroll short
    lit[nextIdx].querySelector(".card").focus({ preventScroll: true });
    lit[nextIdx].scrollIntoView({ block: "center", behavior: "smooth" });
    tally();
  };
  // the lit card after the last one gone to, in the page's order, and round again
  next.addEventListener("click", () => step(1));
  box.addEventListener("input", () => { at = null; find(); });
  box.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" && e.key !== "Escape") return;
    e.preventDefault(); // Enter lights up and never reloads
    if (e.key === "Escape") box.value = "";
    find();
  });
  // the floating plate (F283-03 D5): IntersectionObserver on the form
  const plate = document.getElementById("find-plate");
  const form = document.getElementById("board-filter");
  new IntersectionObserver(([entry]) => {
    plate._inView = entry.isIntersecting;
    tally();
  }, { root: null }).observe(form);
  plate.querySelectorAll("[data-step]").forEach((b) => b.addEventListener("click", () => {
    step(Number(b.dataset.step));
  }));
  plate.querySelector("[data-clear]").addEventListener("click", () => {
    box.value = "";
    at = null;
    find();
  });

  // Each card of a stage the owner orders gets its grip and its ⋯ (order.js makes them)
  const { button } = Order;
  const setUp = () => {
    const sent = JSON.parse(document.getElementById("board-line").textContent);
    stageOf = Object.fromEntries(sent);
    came = sent.map(([key]) => key);
    line = came.slice();
    for (const s of field.querySelectorAll(".slot")) {
      if (!PLACED.includes(s.dataset.stage)) continue;
      const card = s.querySelector(".card");
      const name = card.querySelector(".card-meta span").textContent;
      const grip = button("grip", "⠿", `Drag ${name}`);
      Order.drag(grip, s, {
        among: () => [...s.parentNode.querySelectorAll(".slot")], foot: footOf, onDrop: move,
      });
      const more = button("more", "⋯", `Actions for ${name}`);
      more.addEventListener("click", () => {
        menuFor = { key: s.dataset.key, stage: s.dataset.stage, opener: more };
        sheet.querySelector("h3").textContent = `${name} · ${card.querySelector(".card-title").textContent}`;
        const own = s.querySelector("template.card-actions");
        actions.replaceChildren(...(own ? [own.content.cloneNode(true)] : []));
        sheet.showModal();
      });
      s.classList.add("movable");
      s.prepend(grip);
      s.append(more);
    }
    light(); // new cards are lit again after a swap
    work();
  };

  bar.querySelector('[data-order="cancel"]').addEventListener("click", () => {
    line = came.slice();
    work();
  });

  // What holds the 10 s fetch, and drops an answer that comes back into it (D5)
  const busy = () => Boolean(Order.dragging() || moved.size || sheet.open);

  // Redraw the field as it is now, past the browser's cache: after a send, on the way back, and
  // every 10 s (``follow``). False, with the page left as it is, when no board came; null when
  // a followed answer came into a drag, moves or the menu, and was dropped. A send redraws the
  // field whatever came; the 10 s fetch swaps only the parts whose text changed.
  const refresh = async (follow = false) => {
    let page;
    try {
      const answer = await fetch(location.href, { cache: "no-cache" });
      if (!answer.ok) return false;
      page = new DOMParser().parseFromString(await answer.text(), "text/html");
    } catch {
      return false;
    }
    const fresh = textOf(page);
    if (fresh.stages === undefined || fresh.line === undefined) return false;
    if (follow && busy()) return null;
    if (!follow || fresh.stages !== last.stages || fresh.line !== last.line) {
      field.querySelector(".stages").replaceWith(page.querySelector("#field .stages"));
      document.getElementById("board-line").textContent = fresh.line;
      show(field.dataset.shown);
      setUp(); // the grips and ⋯ of the new cards, only after a swap of .stages
    }
    const now = page.getElementById("board-now");
    if (now && fresh.now !== last.now) document.getElementById("board-now").replaceWith(now);
    // each plot keeps its node and its listener; only its count and its ripe light change
    for (const plot of plots) {
      const came = page.querySelector(`.plot[data-stage="${plot.dataset.stage}"]`);
      if (!came) continue;
      const count = came.querySelector("b").textContent;
      if (plot.querySelector("b").textContent !== count) plot.querySelector("b").textContent = count;
      plot.classList.toggle("ripe", came.classList.contains("ripe"));
    }
    last = fresh;
    sayFresh(); // a new plate comes with the template's words
    return true;
  };

  // Every 10 s, and at once on coming back to the page, unless something holds it (D5)
  let fetching = false;
  const follow = async () => {
    if (fetching || document.hidden || busy() || !window.liveIdle()) {
      held = !window.liveIdle();
      sayFresh();
      return;
    }
    held = false;
    fetching = true;
    try {
      const drawn = await refresh(true);
      if (drawn === false) failed = true;
      else if (drawn) { failed = false; goodAt = new Date(); }
    } finally {
      fetching = false;
      sayFresh();
    }
  };
  setInterval(follow, 10000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) follow(); });
  document.addEventListener("live-resume", () => { follow(); });

  const send = bar.querySelector('[data-order="send"]');
  const say = bar.querySelector("p");
  send.addEventListener("click", async () => {
    send.disabled = true;
    say.textContent = "Sending…";
    if (!(await Order.send("reorder", field.dataset.project, JSON.stringify(line)))) {
      send.disabled = false;
      say.textContent = "Not sent: the dashboard didn't take it. Your moves are kept; try again.";
      return;
    }
    send.disabled = false;
    if (!(await refresh())) location.reload(); // sent: the page as it is now shows it on its way
  });

  // Coming back with the phone's back button shows the field as it is now (D3): from the
  // browser's memory (persisted), or by back or forward, which may load the browser's old copy.
  addEventListener("pageshow", (event) => {
    const back = performance.getEntriesByType("navigation")[0]?.type === "back_forward";
    if (!event.persisted && !back) return; // normal load: fetch nothing
    if (moved.size) return; // moves not sent: keep them
    refresh();
  });

  setUp();
})();
