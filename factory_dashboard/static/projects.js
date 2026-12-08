// Start a project (F122 D6): /requests keeps only kind, project, subject and value, so the
// form's fields go as D2's JSON in `value`; the plate shows at once, on its way, from the words
(() => {
  const form = document.getElementById("start-form");
  const goesIn = document.getElementById("goes-in");
  const field = (name) => form.elements.namedItem(name);
  const taken = new Set(JSON.parse(goesIn.dataset.taken || "[]"));
  const warning = document.getElementById("name-taken");
  const start = form.querySelector("button[type=submit]");
  // the folder the runner makes from the name (`_slug` in runner/setup.py)
  const slug = (text) => (text.normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase()
    .match(/[a-z0-9]+/g) || []).join("-").slice(0, 40).replace(/^-+|-+$/g, "");
  form.addEventListener("input", () => {
    const folder = slug(field("name").value);
    goesIn.textContent = `${goesIn.dataset.root}/${folder}`;
    const clash = folder !== "" && taken.has(folder);
    warning.hidden = !clash;
    warning.textContent = clash
      ? `${goesIn.dataset.root}/${folder} already exists. Start it makes new projects only: pick another name.`
      : "";
    field("name").setCustomValidity(clash ? warning.textContent : "");
    start.disabled = clash;
  });
  form.addEventListener("htmx:configRequest", (event) => {
    if (event.target !== form) return;
    event.detail.parameters.value = JSON.stringify({
      name: field("name").value.trim(),
      idea: field("idea").value,
      built_with: field("built_with").value.trim(),
      app: field("app").checked,
    });
    for (const name of ["idea", "name", "built_with", "app"]) delete event.detail.parameters[name];
  });
  form.addEventListener("htmx:beforeRequest", (event) => {
    if (event.target !== form) return;
    const plate = document.getElementById("start-plate").content.firstElementChild.cloneNode(true);
    const name = field("name").value.trim();
    if (name) plate.querySelector(".name").textContent = name;
    plate.querySelector(".idea").textContent = field("idea").value;
    document.querySelector("#projects-order .rank").prepend(plate);
    for (const input of form.querySelectorAll("textarea, input:not([type=hidden]), button")) input.disabled = true;
    // record pre-press keys so handle_start_done can find the new project
    sent.dataset.keys = JSON.stringify([...document.querySelectorAll("#rows > li.proj")].map(r => r.dataset.key));
    // show the slip around #start-sent
    const slip = document.getElementById("start-slip").content.firstElementChild.cloneNode(true);
    const sent = document.getElementById("start-sent");
    slip.querySelector(".slip-tag").textContent = `Sent · ${name || "project"}`;
    const stations = slip.querySelector(".slip-stations");
    stations.innerHTML = `<span class="st here">Asked</span><span class="st">Set up by the lead</span><span class="st">ADR 00 for you</span><span class="st">In the factory</span>`;
    const links = slip.querySelector(".slip-links");
    links.innerHTML = `<span class="way-words"><span class="spin lamp" aria-hidden="true"></span>On its way: the runner makes its folder at its next pick. Seconds when it is free; after the job it is running otherwise.</span><div class="links"><a href="#projects-order">Its plate is at the top of the list ↑</a></div>`;
    slip.classList.add("way");
    slip.hidden = false;
    sent.appendChild(slip);
  });
})();
// A request the runner has taken: htmx fires afterSwap on the done line its poll swaps in,
// inside the plate's or crate's `.pause-sent`, whose id says what to redraw (F347 D1).
// A pause or resume (f124-04) redraws that one plate (its class too, for the hazard edge);
// an archive or unarchive redraws the whole section (the list and the bay), unless a new
// order waits unsent, which a redraw would lose.
document.addEventListener("htmx:afterSwap", (event) => {
  const line = event.target;
  if (!(line instanceof Element) ||
      !line.matches(".pause-sent p.request.done") &&
      !line.matches("#start-sent p.request.done")) return;
  const id = line.parentElement.id;
  if (id.startsWith("pause-sent-")) {
    const plate = line.closest("li.proj");
    if (!plate) return;
    htmx.ajax("GET", location.pathname + location.search, {
      target: plate,
      swap: "outerHTML",
      select: `li.proj[data-key="${CSS.escape(plate.dataset.key)}"]`,
    });
  } else if (id.startsWith("archive-sent-") || id.startsWith("unarchive-sent-")) {
    if (!document.getElementById("order-bar").hidden) return;
    htmx.ajax("GET", location.pathname + location.search, {
      target: "#projects-order",
      swap: "outerHTML",
      select: "#projects-order",
    });
  } else if (id === "start-sent") {
    handle_start_done(line);
  }
});

function handle_start_done(done_line) {
  const sent = document.getElementById("start-sent");
  const form = document.getElementById("start-form");
  let slip = sent.querySelector(".slip");
  const result = done_line.textContent.trim();
  // distinguish success (runner took it) from refusal
  const is_success = result.startsWith("Set up");
  if (is_success) {
    // find the new project: li.proj whose data-key wasn't in the list before the press
    const pre_keys = new Set(JSON.parse(sent.dataset.keys || "[]"));
    const rank = document.querySelector("#projects-order .rank");
    const asked = [...rank?.querySelectorAll("li.proj-asked") || []].find(r => !pre_keys.has(r.dataset.key));
    const new_proj = asked || [...rank?.querySelectorAll("li.proj") || []].find(r => !pre_keys.has(r.dataset.key));
    if (new_proj) {
      // the runner took it: redraw the order, settle the slip
      const name = new_proj.querySelector(".name")?.textContent || "";
      if (!document.getElementById("order-bar").hidden) {
        new_proj.remove();
        return;
      }
      htmx.ajax("GET", location.pathname + location.search, {
        target: "#projects-order",
        swap: "outerHTML",
        select: "#projects-order",
      });
      if (!slip) {
        slip = document.getElementById("start-slip").content.firstElementChild.cloneNode(true);
        sent.appendChild(slip);
      }
      slip.classList.remove("way");
      slip.classList.add("started");
      slip.querySelector(".slip-tag").textContent = `Started · ${name}`;
      const stations = slip.querySelector(".slip-stations");
      stations.innerHTML = `<span class="st past">Asked</span><span class="st here">Set up by the lead</span><span class="st">ADR 00 for you</span><span class="st">In the factory</span>`;
      let words_el = slip.querySelector(".slip-words");
      if (!words_el) {
        words_el = document.createElement("span");
        words_el.className = "words";
        slip.insertBefore(words_el, slip.querySelector(".slip-links"));
      }
      words_el.textContent = result;
      const links = slip.querySelector(".slip-links");
      links.innerHTML = `<a href="/planning/m1?project=${encodeURIComponent(name)}">Answer on its first card →</a><a href="#projects-order">See its plate ↑</a>`;
      // reset the form
      form.reset();
      for (const input of form.querySelectorAll("textarea, input:not([type=hidden]), button")) input.disabled = false;
      // re-check the app checkbox
      form.elements.namedItem("app").checked = true;
      slip.hidden = true;
    }
  } else {
    // no new project: not started
    if (!slip) {
      slip = document.getElementById("start-slip").content.firstElementChild.cloneNode(true);
      sent.appendChild(slip);
    }
    slip.classList.remove("way");
    slip.classList.add("fail");
    slip.querySelector(".slip-tag").textContent = "Not started";
    let words_el = slip.querySelector(".slip-words");
    if (!words_el) {
      words_el = document.createElement("span");
      words_el.className = "words";
      slip.insertBefore(words_el, slip.querySelector(".slip-links"));
    }
    words_el.textContent = result;
    const links = slip.querySelector(".slip-links");
    links.innerHTML = "";
    // enable the form, keep the words
    for (const input of form.querySelectorAll("textarea, input:not([type=hidden]), button")) input.disabled = false;
  }
}
// The Projects page's order (F123 D1–D6): each project gets a grip to drag it by and a ⋯ for
// Top, Up, Down and Bottom (order.js moves them). A project out of place reads "moved · was #N ·
// not sent yet" and the bar holds the moves until "Send new order" posts every project's name
// in the order shown. Then each reads "on its way", and can still be moved and sent again.
//
// htmx redraws one plate (a pause) or the whole section (an archive): both are set up again.
(() => {
  const ON_ITS_WAY = "on its way · at the runner's next pick";
  let panel = null; // #projects-order as last set up
  let came = []; // the order as the page came, or as last sent
  let line = []; // and as moved now
  let moved = new Set();
  let sent = false; // an order waits for the runner
  let menuFor = null;

  const find = (selector) => panel.querySelector(selector);
  const rows = () => [...panel.querySelectorAll("#rows > li.proj")];
  const row = (key) => find(`#rows > li.proj[data-key="${CSS.escape(key)}"]`);

  // Each row in its place with its number and its note, and the bar while anything is moved
  const work = () => {
    moved = new Set(Order.outOfPlace(came, line));
    // appended only when out of order: moving a node drops its focus
    if (rows().some((r, i) => r.dataset.key !== line[i])) find("#rows").append(...line.map(row));
    for (const [i, r] of rows().entries()) {
      const key = r.dataset.key, out = moved.has(key);
      r.querySelector(".rankno").textContent = `#${i + 1}`;
      r.classList.toggle("moved", out);
      r.classList.toggle("sent", sent && !out);
      let note = r.querySelector(".order-way");
      if (!out && !sent) {
        note?.remove();
        continue;
      }
      if (!note) {
        note = document.createElement("span");
        note.className = "way order-way";
        r.querySelector(".plate").append(note);
      }
      note.textContent = out ? `moved · was #${came.indexOf(key) + 1} · not sent yet` : ON_ITS_WAY;
    }
    const bar = find("#order-bar");
    bar.hidden = !moved.size;
    document.body.classList.toggle("has-order-bar", !bar.hidden);
    bar.querySelector("p").textContent =
      `${moved.size} project${moved.size === 1 ? "" : "s"} moved. Nothing is sent yet.`;
  };

  // ``key`` goes just before ``before``, or just after ``after``
  const move = (key, to) => {
    const next = Order.move(line, key, to);
    if (next === line) return;
    line = next;
    work();
  };

  const { button } = Order;
  const equip = (r) => {
    const name = r.dataset.key;
    const grip = button("grip", "⠿", `Drag ${name}`);
    Order.drag(grip, r, {
      among: rows,
      foot: () => (find("#order-bar").hidden ? 0 : find("#order-bar").offsetHeight),
      onDrop: move,
    });
    const more = button("more", "⋯", `Move ${name}`);
    more.addEventListener("click", () => {
      menuFor = { key: name, opener: more };
      find("#order-sheet-title").textContent = `Move ${name}`;
      find("#order-sheet").showModal();
    });
    r.classList.add("movable");
    r.prepend(grip);
    r.append(more);
  };

  // The bar and the menu of a section just drawn
  const bind = () => {
    const sheet = find("#order-sheet");
    for (const b of sheet.querySelectorAll("[data-move]")) {
      b.addEventListener("click", () => {
        const { key, opener } = menuFor;
        const to = Order.menuMove(line, key, b.dataset.move);
        if (to) move(key, to);
        sheet.close();
        opener.focus();
      });
    }
    find('[data-order="cancel"]').addEventListener("click", () => {
      line = came.slice();
      work();
    });
    const send = find('[data-order="send"]');
    send.addEventListener("click", async () => {
      const say = find("#order-bar p");
      const value = line.slice();
      send.disabled = true;
      say.textContent = "Sending…";
      const taken = await Order.send("project_order", panel.dataset.project, JSON.stringify(value));
      send.disabled = false;
      if (!taken) {
        say.textContent = "Not sent: the dashboard didn't take it. Your moves are kept; try again.";
        return;
      }
      came = value;
      sent = true;
      panel.dataset.asked = "true"; // what setUp reads on every htmx settle, as the server would
      work();
    });
  };

  const setUp = () => {
    const now = document.getElementById("projects-order");
    const fresh = now !== panel;
    panel = now;
    sent = panel.dataset.asked === "true";
    const bare = rows().filter((r) => !r.querySelector(":scope > .grip"));
    if (fresh) {
      came = rows().map((r) => r.dataset.key);
      line = came.slice();
      bind();
    }
    bare.forEach(equip);
    work();
  };

  // While an order waits, every 10 s (and on coming back to the page) redraw #projects-order
  // from the page, until it says the runner took it (data-asked="false"). Not while the owner
  // is busy: moves not sent, a drag held, or the menu open, which the redraw would lose.
  const follow = async () => {
    if (!sent || !find("#order-bar").hidden || Order.dragging() || find("#order-sheet").open) return;
    try {
      const answer = await fetch(location.pathname + location.search, { cache: "no-cache" });
      if (!answer.ok) return;
      const page = new DOMParser().parseFromString(await answer.text(), "text/html");
      const fresh = page.getElementById("projects-order");
      if (!fresh || !find("#order-bar").hidden || Order.dragging()) return; // moved meanwhile
      panel.replaceWith(fresh);
      htmx.process(fresh); // its pause and archive buttons post through htmx
      setUp();
    } catch {
      // fetch failed: the dashboard doesn't answer
    }
  };
  setInterval(follow, 10000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) follow(); });

  document.addEventListener("htmx:afterSettle", setUp);
  setUp();
})();

// An app's Logs (F284 D7): a press opens or closes the box under its row, which asks for its
// lines at once and then every 5 s while open (its hx-trigger reads `hidden`). The row is swapped
// on its own, so its button is set again from the box after every swap. The lines stay at the
// bottom unless the owner scrolled up, as on the logs page. Run opens the same box (F352 D2),
// never closes it; the build's lines come by the box's own poll (D3).
(() => {
  const boxOf = (button) =>
    document.getElementById(button.dataset.opensTail || button.getAttribute("aria-controls"));
  const sync = () => {
    for (const button of document.querySelectorAll("[data-tail]")) {
      const open = !boxOf(button)?.hidden;
      button.setAttribute("aria-expanded", String(open));
      button.textContent = open ? "Logs ▾" : "Logs ▸";
    }
  };
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-tail], [data-opens-tail]");
    const box = button && boxOf(button);
    if (!box || (!box.hidden && button.dataset.opensTail)) return;
    box.hidden = !box.hidden;
    sync();
    if (!box.hidden) htmx.trigger(box.querySelector("pre"), "tail-open");
  });
  const lines = (event) => event.detail.target.closest?.(".tail pre");
  document.addEventListener("htmx:beforeSwap", (event) => {
    const pre = lines(event);
    if (pre) pre.dataset.atBottom = String(pre.scrollHeight - pre.scrollTop - pre.clientHeight < 8);
  });
  document.addEventListener("htmx:afterSwap", (event) => {
    const pre = lines(event);
    if (pre && pre.dataset.atBottom !== "false") pre.scrollTop = pre.scrollHeight;
  });
  document.addEventListener("htmx:afterSettle", sync);
})();
