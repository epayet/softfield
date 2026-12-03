// Ordering a list (F123 D5), shared by the board and the Projects page: what is out of place,
// a move, the ⋯ menu's moves, the drag and the send. A plain script loaded before the page's
// own, which keeps what a row looks like and what to do after a send. A row is a node with
// its key in ``data-key``, class ``movable``, a ``grip`` to drag it by and a ``more`` for the
// menu; dashboard.css draws a dragged row (``dragging``) and where it lands (``drop-before``,
// ``drop-after``).
window.Order = (() => {
  // The keys of ``after`` outside the longest common run with ``before``, as board.py's
  // _out_of_place. A key put back where it was is not moved, nor the keys it passed.
  const outOfPlace = (before, after) => {
    const n = before.length, m = after.length;
    const run = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
    for (let i = n - 1; i >= 0; i--) {
      for (let j = m - 1; j >= 0; j--) {
        run[i][j] = before[i] === after[j] ? run[i + 1][j + 1] + 1 : Math.max(run[i + 1][j], run[i][j + 1]);
      }
    }
    const kept = new Set();
    let i = 0, j = 0;
    while (i < n && j < m) {
      if (before[i] === after[j]) { kept.add(before[i]); i++; j++; }
      else if (run[i][j + 1] >= run[i + 1][j]) j++;
      else i++;
    }
    return after.filter((key) => !kept.has(key));
  };

  // A new line with ``key`` just before ``before``, or just after ``after``; the same line when
  // ``key`` is either
  const move = (line, key, { before = null, after = null }) => {
    if (key === before || key === after) return line;
    const rest = line.filter((k) => k !== key);
    rest.splice(before !== null ? rest.indexOf(before) : rest.indexOf(after) + 1, 0, key);
    return rest;
  };

  // The menu: top, up, down and bottom among the keys shown; null when ``key`` can't go there
  const moves = {
    top: (shown, i) => i > 0 && { before: shown[0] },
    up: (shown, i) => i > 0 && { before: shown[i - 1] },
    down: (shown, i) => i < shown.length - 1 && { after: shown[i + 1] },
    bottom: (shown, i) => i < shown.length - 1 && { after: shown[shown.length - 1] },
  };
  const menuMove = (shown, key, which) => {
    const i = shown.indexOf(key);
    return (i >= 0 && moves[which]?.(shown, i)) || null;
  };

  // Drag: the row follows the pointer, a line shows where it lands among ``among()``'s nodes,
  // the page scrolls near its top and bottom edges (above ``foot()``'s height, a bar's). On
  // release ``onDrop(key, {before}|{after})``. One drag at a time, on the whole page.
  let drag = null;
  const target = () => {
    const others = drag.among().filter((n) => n !== drag.node);
    const above = others.find((n) => { const r = n.getBoundingClientRect(); return drag.y < r.top + r.height / 2; });
    return { others, above };
  };
  const tick = () => {
    if (!drag) return;
    const edge = 90, h = innerHeight, foot = drag.foot();
    if (drag.y < edge) scrollBy(0, -Math.ceil((edge - drag.y) / 6));
    else if (drag.y > h - edge - foot) scrollBy(0, Math.ceil((drag.y - (h - edge - foot)) / 6));
    drag.node.style.transform = `translateY(${drag.y - drag.y0 + scrollY - drag.s0}px)`;
    const { others, above } = target();
    for (const n of others) n.classList.remove("drop-before", "drop-after");
    if (above) above.classList.add("drop-before");
    else if (others.length) others[others.length - 1].classList.add("drop-after");
    drag.frame = requestAnimationFrame(tick);
  };
  const onMove = (e) => { if (drag) { drag.y = e.clientY; e.preventDefault(); } };
  const endDrag = () => {
    if (!drag) return;
    cancelAnimationFrame(drag.frame);
    const { others, above } = target();
    const { node, onDrop } = drag;
    drag = null;
    removeEventListener("pointermove", onMove);
    removeEventListener("pointerup", endDrag);
    removeEventListener("pointercancel", endDrag);
    node.classList.remove("dragging");
    node.style.transform = "";
    for (const n of others) n.classList.remove("drop-before", "drop-after");
    if (above) onDrop(node.dataset.key, { before: above.dataset.key });
    else if (others.length) onDrop(node.dataset.key, { after: others[others.length - 1].dataset.key });
  };
  const dragBy = (grip, node, { among, foot = () => 0, onDrop }) => {
    grip.addEventListener("pointerdown", (e) => {
      if (drag || e.button !== 0) return;
      e.preventDefault();
      drag = { node, among, foot, onDrop, y0: e.clientY, s0: scrollY, y: e.clientY };
      node.classList.add("dragging");
      addEventListener("pointermove", onMove, { passive: false });
      addEventListener("pointerup", endDrag);
      addEventListener("pointercancel", endDrag);
      drag.frame = requestAnimationFrame(tick);
    });
  };

  // A row's grip or ⋯: a plain button with its label
  const button = (cls, text, label) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = cls;
    b.textContent = text;
    b.setAttribute("aria-label", label);
    return b;
  };

  // One request to the dashboard (POST /requests); true when it took it. ``more`` adds fields,
  // as an archive's subject.
  const send = async (kind, project, value, more = {}) => {
    const body = new URLSearchParams({ kind, project, value, ...more });
    try {
      const asked = await fetch("/requests", { method: "POST", headers: { "HX-Request": "true" }, body });
      return asked.ok;
    } catch {
      return false;
    }
  };

  return { outOfPlace, move, menuMove, drag: dragBy, dragging: () => Boolean(drag), button, send };
})();
