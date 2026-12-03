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

  // Poll every 10 s (and on visibilitychange): redraw #projects-order until the runner takes
  // the order (data-asked="false"), or while the bar is visible, a drag is held or the sheet
  // is open (the owner is busy, the fetch would lose it). A redraw that says asked is false
  // stops the polling.
  let stopping = false;
  const follow = async () => {
    if (stopping) return;
    const bar = find("#order-bar");
    if (bar.hidden === false) return; // moves not sent: the fetch would lose them
    if (Order.dragging()) return; // a drag is held
    if (find("#order-sheet").open) return; // the menu is open
    const fresh = panel.dataset.asked;
    if (fresh === "false") {
      stopping = true;
      return;
    }
    if (!sent) return; // no order sent: ask nothing
    try {
      const answer = await fetch(location.pathname + location.search, { cache: "no-cache" });
      if (!answer.ok) return;
      const page = new DOMParser().parseFromString(await answer.text(), "text/html");
      const newSection = page.getElementById("projects-order");
      if (!newSection) return;
      panel.replaceWith(newSection);
      panel = newSection;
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
