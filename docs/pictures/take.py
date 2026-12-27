"""Takes the README's pictures of the dashboard again (F335 D5):

    uv run --frozen python docs/pictures/take.py

It serves a copy of the metrics database without the other projects, and removes it afterwards;
the real one is only read. The repo is public, so no picture is written unless all of them are
free of the other projects' names and of any address but 127.0.0.1. That reads the pages' text
only: look at the pictures before you commit them."""

import contextlib
import json
import os
import re
import sqlite3
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from playwright.sync_api import Browser, Error, Route, sync_playwright

from runner import metrics, shots
from runner.backup import copy
from runner.config import machine_metrics_db, project_shots

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PROJECT = "softfield"
MAX_BYTES = 500_000
ADDRESS = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")


@dataclass(frozen=True)
class Picture:
    file: str
    address: str
    width: str  # a key of shots.WIDTHS
    scale: int = 1
    show: str = ""  # what to scroll to, under the top bar; the page's top without it


PICTURES = (
    Picture("overview.png", "/", "wide"),
    Picture("board.png", "/board", "wide"),
    # F412, the menu's order: signed off, and its thread is in .softfield/planning/
    Picture("planning-phone.png", "/planning/f412", "phone", 2, ".lead-message:has(.deck)"),
)

# Opens the folds around the first match and brings it to the top; false when there is none.
SHOW_JS = """(selector) => {
  const found = document.querySelector(selector);
  if (!found) return false;
  for (let el = found; el; el = el.parentElement) if (el.matches("details")) el.open = true;
  found.style.scrollMarginTop = "72px";
  found.scrollIntoView({block: "start", behavior: "instant"});
  return true;
}"""

# The words on the screen: what is drawn in the viewport, and what its fields hold.
SEEN_JS = """() => {
  const inView = (box) => box.width > 0 && box.height > 0 && box.bottom > 0 && box.right > 0
    && box.top < innerHeight && box.left < innerWidth;
  const words = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const range = document.createRange();
    range.selectNodeContents(walker.currentNode);
    if ([...range.getClientRects()].some(inView)) words.push(walker.currentNode.data);
  }
  for (const field of document.querySelectorAll("input, textarea, select")) {
    if (inView(field.getBoundingClientRect())) {
      words.push(field.value, field.placeholder || "");
    }
  }
  return words.join("\\n");
}"""


def without_others(db: Path) -> list[str]:
    """Leaves ``PROJECT`` alone in the copy at ``db``; the names that went, and their folders'."""
    with contextlib.closing(metrics.open_db(db)) as conn:
        others = conn.execute(
            "SELECT id, name, repo FROM projects WHERE name != ?", (PROJECT,)
        ).fetchall()
        for other in others:
            metrics.delete_project(conn, other["id"])
        _own_plan(conn)
    names = {other["name"] for other in others}
    names |= {Path(other["repo"]).name for other in others if other["repo"]}
    return sorted(names - {PROJECT})


def _own_plan(conn: sqlite3.Connection) -> None:
    """The stored plan is one JSON of the whole factory's queue: only ``PROJECT``'s lines stay."""
    plan = metrics.latest_queue_plan(conn)
    if plan is None:
        return
    kept = [(n, line) for n, line in enumerate(plan["lines"]) if line["project"] == PROJECT]
    picked = next((new for new, (old, _) in enumerate(kept) if old == plan["picked"]), None)
    body = {**plan, "lines": [line for _, line in kept], "picked": picked}
    conn.execute("UPDATE queue_plan SET picked = ?, body = ?", (picked, json.dumps(body)))


def private(seen: str, others: Sequence[str]) -> list[str]:
    """What the words on a page must not say."""
    found = [name for name in others if name.lower() in seen.lower()]
    return found + [ip for ip in ADDRESS.findall(seen) if ip != "127.0.0.1"]


def take(browser: Browser, origin: str, picture: Picture, others: Sequence[str]) -> bytes:
    def guard(route: Route) -> None:
        if shots.allowed(route.request.method, route.request.url, origin):
            route.continue_()
        else:
            route.abort()

    size = {"width": shots.WIDTHS[picture.width], "height": shots.HEIGHTS[picture.width]}
    with browser.new_context(
        viewport={"width": size["width"], "height": size["height"]},
        device_scale_factor=picture.scale,
        color_scheme="dark",
        service_workers="block",
    ) as context:
        context.route("**/*", guard)
        context.route_web_socket("**/*", lambda socket: socket.close())
        page = context.new_page()
        address = f"{origin}{picture.address}?project={PROJECT}"
        response = page.goto(address, timeout=shots.PAGE_LIMIT, wait_until="load")
        if response is None or not response.ok:
            sys.exit(f"{picture.address} didn't load")
        with contextlib.suppress(Error):  # a page that polls may never rest
            page.wait_for_load_state("networkidle", timeout=shots.SETTLE_LIMIT)
        if picture.show and not page.evaluate(SHOW_JS, picture.show):
            sys.exit(f"{picture.address} has no {picture.show}")
        page.wait_for_timeout(500)  # what a scroll moves (the top bar) comes to rest
        before = page.evaluate(SEEN_JS)
        drawn = page.screenshot(animations="disabled")
        # read again after it: a live page may have changed in between
        if found := private(before + page.evaluate(SEEN_JS), others):
            sys.exit(f"{picture.file} would show {', '.join(found)}: no picture was written")
    if len(drawn) >= MAX_BYTES:
        sys.exit(f"{picture.file} is {len(drawn):,} bytes, over {MAX_BYTES:,}")
    return drawn


def main() -> None:
    served = project_shots(REPO)
    if served is None:
        sys.exit("no [shots] in .softfield/project.toml")
    with tempfile.TemporaryDirectory(prefix="softfield-pictures-") as tmp:
        db = copy(machine_metrics_db(), Path(tmp), datetime.now(UTC))
        db = db.rename(db.with_name("metrics.sqlite"))  # the name [shots] serves
        others = without_others(db)
        env = {**os.environ, shots.DATA_ENV: tmp}
        with shots._serving(served, REPO, env) as origin, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                args=["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]
            )
            drawn = {p.file: take(browser, origin, p, others) for p in PICTURES}
            browser.close()
    for file, content in drawn.items():
        (HERE / file).write_bytes(content)
        print(f"{file}: {len(content) // 1000} KB")


if __name__ == "__main__":
    main()
