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
// bottom unless the owner scrolled up, as on the logs page.
(() => {
  const boxOf = (button) => document.getElementById(button.getAttribute("aria-controls"));
  const sync = () => {
    for (const button of document.querySelectorAll("[data-tail]")) {
      const open = !boxOf(button)?.hidden;
      button.setAttribute("aria-expanded", String(open));
      button.textContent = open ? "Logs ▾" : "Logs ▸";
    }
  };
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-tail]");
    const box = button && boxOf(button);
    if (!box) return;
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
