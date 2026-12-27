"""Before and after pictures of a card's pages, taken by the runner at the review (ADR 40).

The project's ``[shots]`` says how its app is served. Nothing here may stop a review: a picture
that can't be taken is recorded with its reason in the card's ``shots.json``.

Playwright is a dev dependency, and the installed ``softfield`` has none: the browser runs in a
process of its own, from Softfield's own project (``python -m runner.shots``)."""

import contextlib
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import IO
from urllib.parse import urlsplit

from runner import procs
from runner.config import ConfigError, Shots, project_shots
from runner.gitops import Git
from runner.tasks import milestone_file

DATA_ENV = "SOFTFIELD_SHOTS_DATA"
SHOTS_DIR = Path(".softfield") / "var" / "shots"
LIST_FILE = "shots.json"
WIDTHS = {"phone": 390, "wide": 1440}  # px; the height is only the first screen's, full page
HEIGHTS = {"phone": 844, "wide": 900}

PREPARE_LIMIT = 300.0  # seconds
READY_LIMIT = 180.0  # `uv run` in a new worktree builds its .venv first
PAGE_LIMIT = 30_000  # ms, for a page to load
SETTLE_LIMIT = 5_000  # ms, for what a loaded page still fetches; a page that polls may never rest
QUIET = 0.5  # seconds without a request after a tap, as Playwright's "networkidle" after loading
PICTURE_LIMIT = 60.0  # seconds per picture, for the browser process as a whole
TAP_LIMIT = 10.0  # seconds more per tap
TAIL = 400  # characters of a command's output kept as the reason

TAKEN, NEW, FAILED = "taken", "new", "failed"  # new: the old code answers 404

_SOFTFIELD = Path(__file__).resolve().parents[1]
_BROWSER = ["uv", "run", "--frozen", "python", "-m", "runner.shots"]
_PAGE_RE = re.compile(r"^\s*[-*]\s+`(/[^`]*)`", re.MULTILINE)
_SECTION_RE = re.compile(r"^## Before and after[ \t]*\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)
_WORDS = r'"\s*[^"`\s][^"`]*"'  # a control's words; no backtick, so never into the next bullet
_TAPS_RE = re.compile(rf",\s*tap\s+{_WORDS}(?:,?\s*then\s+{_WORDS})*")
_ENTRY_RE = re.compile(r'(.*?), tap ("[^"]+"(?:, then "[^"]+")*)')  # what ``pages`` writes

# Taps the control a list's words name (F434 D3); false when there is none. Texts are compared as
# written in the page, not as the stylesheet draws them, without case or spacing. The click is the
# control's own, not one at its place on the screen: it can't land on a link inside it, and it
# doesn't scroll the page being pictured.
_TAP_JS = """(words) => {
  const plain = (text) => (text || "").replace(/\\s+/g, "").toLowerCase();
  const visible = (el) => {
    const box = el.getBoundingClientRect();
    return el.checkVisibility({visibilityProperty: true, opacityProperty: true})
      && box.width > 0 && box.height > 0
      && box.right + scrollX > 0 && box.bottom + scrollY > 0;
  };
  const written = (el) => {
    if (el.matches("input")) {
      return /^(button|submit|reset)$/.test(el.type)
        ? el.value : [...(el.labels || [])].map(written).join("");
    }
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let text = "";
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (node.parentElement.checkVisibility({visibilityProperty: true})) text += node.data;
    }
    return text;
  };
  const names = (el) => [
    el.getAttribute("aria-label"),
    (el.getAttribute("aria-labelledby") || "").split(/\\s+/).filter(Boolean)
      .map((id) => document.getElementById(id)?.textContent || "").join(""),
    [...el.querySelectorAll("img[alt]")].map((img) => img.alt).join(""),
    el.getAttribute("alt"),
    el.getAttribute("title"),
    ...(el.control ? names(el.control) : []),
  ];
  const kinds = "button, summary, label, "
    + ["button", "submit", "reset", "image", "checkbox", "radio"]
      .map((type) => `input[type=${type}]`).join(", ")
    + ["button", "checkbox", "radio", "tab", "switch"]
      .map((role) => `, [role=${role}]`).join("");
  const controls = [...document.querySelectorAll(kinds)].filter((el) =>
    !el.closest("a[href], [inert]") && !(el.control || el).matches(":disabled") && visible(el));
  const wanted = plain(words);
  const found = controls.find((el) => [written(el), ...names(el)].some((n) => plain(n) === wanted))
    || controls.find((el) => plain(written(el)).startsWith(wanted));
  if (found) found.click();
  return Boolean(found);
}"""


@dataclass(frozen=True)
class Picture:
    state: str  # TAKEN, NEW or FAILED
    reason: str = ""


@dataclass(frozen=True)
class Wanted:
    file: str
    address: str
    taps: tuple[str, ...] = ()  # the words on each control, tapped in order before the picture


class _Failed(Exception):
    """What keeps a tree from being pictured, in plain words."""


def pages(doc_text: str) -> list[str]:
    """The entries under ``## Before and after``, in order; none without it. An entry is a
    bullet's backticked address, with its taps when it names some, in the one form ``steps``
    reads: ``/planning, tap "Build", then "Fast lane"``."""
    section = _SECTION_RE.search(doc_text)
    if not section:
        return []
    entries = []
    for bullet in _PAGE_RE.finditer(section[1]):
        taps = _TAPS_RE.match(section[1], bullet.end())
        words = [f'"{" ".join(w.split())}"' for w in _quoted(taps[0])] if taps else []
        entries.append(bullet[1] + (f", tap {', then '.join(words)}" if words else ""))
    return entries


def _quoted(text: str) -> list[str]:
    return re.findall(r'"([^"]+)"', text)


def steps(entry: str) -> tuple[str, list[str]]:
    """An entry of ``pages`` as its address and the words to tap, in order."""
    found = _ENTRY_RE.fullmatch(entry)
    return (found[1], _quoted(found[2])) if found else (entry, [])


def allowed(method: str, url: str, origin: str) -> bool:
    """The browser's one rule (ADR 40 item 3): GET, to the app being pictured, and nothing else."""
    parts = urlsplit(url)
    return method == "GET" and f"{parts.scheme}://{parts.netloc}" == origin


def picture_file(when: str, width: str, n: int) -> str:
    return f"{when}-{width}-{n}.png"


def _wanted(when: str, entries: Sequence[str]) -> list[Wanted]:
    return [
        Wanted(picture_file(when, width, n), address, tuple(taps))
        for n, (address, taps) in enumerate(map(steps, entries), start=1)
        for width in WIDTHS
    ]


def _width_of(file: str) -> str:
    return file.split("-")[1]


def _failed(wanted: Sequence[Wanted], reason: str) -> dict[str, Picture]:
    return {w.file: Picture(FAILED, reason) for w in wanted}


def _tail(text: str) -> str:
    return text.strip()[-TAIL:]


def _shoot(origin: str, wanted: Sequence[Wanted], folder: Path) -> dict[str, Picture]:
    """Each wanted picture, from the browser's own process."""
    spec = {
        "origin": origin,
        "folder": str(folder),
        "wanted": [[w.file, w.address, w.taps] for w in wanted],
    }
    limit = PICTURE_LIMIT * len(wanted) + TAP_LIMIT * sum(len(w.taps) for w in wanted)
    code, out, err = procs.run_bounded([*_BROWSER, json.dumps(spec)], _SOFTFIELD, limit)
    if code is None:
        return _failed(wanted, "the browser ran out of time")
    if code != 0:
        return _failed(wanted, f"the browser failed: {_tail(err)}")
    return {file: Picture(**picture) for file, picture in json.loads(out).items()}


def _browse(origin: str, wanted: Sequence[Wanted], folder: Path) -> dict[str, Picture]:
    """In the browser's process. The routes refuse everything but GETs to ``origin``; a redirect
    isn't routed again, so the browser also resolves no name but 127.0.0.1."""
    from playwright.sync_api import (
        Error,
        Page,
        Request,
        Response,
        Route,
        WebSocketRoute,
        sync_playwright,
    )

    def guard(route: Route) -> None:
        if allowed(route.request.method, route.request.url, origin):
            route.continue_()
        else:
            route.abort()

    def refuse_socket(socket: WebSocketRoute) -> None:
        socket.close()

    def tap(page: Page, words: str) -> bool:
        """Whether something was tapped; the page has settled again after it. Playwright's own
        "networkidle" is over once per page, so what the tap asks for is watched here."""
        asked: set[Request] = set()
        last = time.monotonic()

        def begun(request: Request) -> None:
            asked.add(request)

        def ended(request: Request) -> None:
            nonlocal last
            asked.discard(request)
            last = time.monotonic()

        page.on("request", begun)
        page.on("requestfinished", ended)
        page.on("requestfailed", ended)
        found = bool(page.evaluate(_TAP_JS, words))
        last = time.monotonic()
        deadline = last + SETTLE_LIMIT / 1000
        while found and time.monotonic() < deadline and (asked or time.monotonic() - last < QUIET):
            page.wait_for_timeout(50)
        page.remove_listener("request", begun)
        page.remove_listener("requestfinished", ended)
        page.remove_listener("requestfailed", ended)
        return found

    def make_taps(page: Page, want: Wanted) -> Picture:
        """TAKEN when the page can be pictured, with a reason if the old code lacks a control."""
        opened = urlsplit(page.url)[:3]
        for n, words in enumerate(want.taps, start=1):
            if not tap(page, words):
                missing = f'nothing says "{words}" to tap'
                if not want.file.startswith("before-"):
                    return Picture(FAILED, missing)
                rest = " and the taps after it" if n < len(want.taps) else ""
                return Picture(TAKEN, f"{missing}: pictured without it{rest}")
            now = urlsplit(page.url)
            if now[:3] != opened:
                where = now.path if now.scheme == "http" else "a page that is refused"
                return Picture(FAILED, f'the tap on "{words}" left the page for {where}')
        return Picture(TAKEN)

    def draw(page: Page, want: Wanted) -> Picture:
        unstyled: list[str] = []

        def lost(request: Request) -> None:
            if request.resource_type == "stylesheet":
                path = urlsplit(request.url).path or "/"
                if allowed(request.method, request.url, origin):
                    unstyled.append(f"{path} failed to load")
                else:
                    unstyled.append(f"{request.url} was refused")

        def answered(response: Response) -> None:
            request = response.request
            if request.resource_type == "stylesheet" and response.status >= 400:
                path = urlsplit(request.url).path or "/"
                unstyled.append(f"{path} answered {response.status}")

        page.on("requestfailed", lost)
        page.on("response", answered)
        response = page.goto(origin + want.address, timeout=PAGE_LIMIT, wait_until="load")
        if response is None:
            return Picture(FAILED, "no answer")
        if response.status == 404 and want.file.startswith("before-"):
            return Picture(NEW)
        if response.status >= 400:
            return Picture(FAILED, f"it answered {response.status}")
        with contextlib.suppress(Error):
            page.wait_for_load_state("networkidle", timeout=SETTLE_LIMIT)
        picture = make_taps(page, want)
        if picture.state == FAILED:
            return picture
        page.screenshot(path=folder / want.file, full_page=True, animations="disabled")
        if unstyled:
            return Picture(FAILED, f"drawn without its stylesheet: {unstyled[0]}")
        return picture

    results: dict[str, Picture] = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            args=["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]
        )
        for want in wanted:
            width = _width_of(want.file)
            context = browser.new_context(
                viewport={"width": WIDTHS[width], "height": HEIGHTS[width]},
                color_scheme="dark",  # D3; "no-preference" still matches light in Chromium
                service_workers="block",  # a service worker's requests skip the routes
            )
            context.route("**/*", guard)
            context.route_web_socket("**/*", refuse_socket)
            try:
                results[want.file] = draw(context.new_page(), want)
            except Error as exc:
                results[want.file] = Picture(FAILED, _tail(str(exc).split("\n", 1)[0]))
            context.close()
        browser.close()
    return results


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _listening(port: int) -> bool:
    """Whether the port takes a connection. No request is made, so the app has nothing to
    answer, and nothing is left running in it."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def _output(file: IO[str]) -> str:
    file.seek(0)
    return _tail(file.read())


@contextlib.contextmanager
def _serving(shots: Shots, tree: Path, env: Mapping[str, str]) -> Iterator[str]:
    """The app of ``tree`` on a free port, up, as its origin; stopped with its children after."""
    port = _free_port()
    command = ["sh", "-c", shots.serve.replace("{port}", str(port))]
    with tempfile.TemporaryFile("w+") as output:
        proc, folder = procs._start(command, tree, env, subprocess.DEVNULL, output, output)
        with procs._owned(proc, folder):
            deadline = time.monotonic() + READY_LIMIT
            while not _listening(port):
                code = proc.poll()
                if code is not None:
                    raise _Failed(f"the app stopped with code {code}: {_output(output)}")
                if time.monotonic() >= deadline:
                    raise _Failed(f"the app didn't open its port in {READY_LIMIT:.0f} s")
                time.sleep(0.2)
            yield f"http://127.0.0.1:{port}"
        proc.wait()


@contextlib.contextmanager
def _worktree(repo: Path, base: str, where: Path) -> Iterator[Path]:
    git = Git(repo)
    git.run("worktree", "add", "--detach", str(where), base)
    try:
        yield where
    finally:
        git.run("worktree", "remove", "--force", str(where), check=False)
        git.run("worktree", "prune", check=False)


def _pictures(
    shots: Shots, tree: Path, env: Mapping[str, str], wanted: Sequence[Wanted], folder: Path
) -> dict[str, Picture]:
    try:
        with _serving(shots, tree, env) as origin:
            return _shoot(origin, wanted, folder)
    except Exception as exc:  # a failing picture never stops the review (D6)
        return _failed(wanted, str(exc))


def _round(
    repo: Path,
    shots: Shots,
    base: str,
    after: Sequence[Wanted],
    before: Sequence[Wanted],
    folder: Path,
) -> dict[str, Picture]:
    """Everything a round pictures, on one data folder: the only difference is the code (D2)."""
    with tempfile.TemporaryDirectory(  # the worktree and its .venv: in memory when it can (f305)
        prefix=f"{os.getpid()}-shots-", dir=procs.temp_dir(), ignore_cleanup_errors=True
    ) as tmp:
        data = Path(tmp) / "data"
        data.mkdir()
        env = {**os.environ, DATA_ENV: str(data)}
        code, out, err = procs.run_bounded(["sh", "-c", shots.prepare], repo, PREPARE_LIMIT, env)
        if code != 0:
            why = "ran out of time" if code is None else f"failed: {_tail(err or out)}"
            return _failed([*after, *before], f"prepare {why}")
        results = _pictures(shots, repo, env, after, folder)
        if before:
            try:
                with _worktree(repo, base, Path(tmp) / "tree") as tree:
                    results |= _pictures(shots, tree, env, before, folder)
            except Exception as exc:  # no start tag, say (D6)
                results |= _failed(before, str(exc))
        return results


def _kept_before(listed: Mapping[str, object], folder: Path) -> dict[str, Picture]:
    """The befores already taken: they stay as they are for as long as the review lasts."""
    kept = {}
    pictures = listed.get("pictures")
    for file, picture in pictures.items() if isinstance(pictures, dict) else ():
        state = picture["state"]
        if file.startswith("before-") and (
            state == NEW or (state == TAKEN and (folder / file).is_file())
        ):
            kept[file] = Picture(state, picture.get("reason", ""))
    return kept


def read_list(folder: Path) -> dict[str, object]:
    try:
        listed = json.loads((folder / LIST_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return listed if isinstance(listed, dict) else {}


def card_pages(repo: Path, key: str) -> list[str]:
    """``pages`` of the card's doc; none without a doc."""
    doc = milestone_file(repo, "cards", key)
    return pages(doc.read_text(encoding="utf-8")) if doc.is_file() else []


def _fingerprint(shots: Shots) -> str:
    """Of the values as read, so a comment in project.toml changes nothing (F85 D14)."""
    return hashlib.sha256(json.dumps(asdict(shots), sort_keys=True).encode()).hexdigest()


def stale(repo: Path, key: str) -> bool:
    """Whether the card's pictures weren't taken with today's ``[shots]`` and list of pages
    (F85 D14). A failed picture alone doesn't make them so; nor does a setup that can't be read,
    and nothing here raises."""
    try:
        addresses = card_pages(repo, key)
        shots = project_shots(repo) if addresses else None
        if shots is None:
            return False
        listed = read_list(repo / SHOTS_DIR / key)
        return listed.get("setup") != _fingerprint(shots) or listed.get("pages") != addresses
    except (ConfigError, OSError, ValueError):
        return False


def _take(repo: Path, key: str, base: str, log: Callable[[str], None]) -> None:
    addresses = card_pages(repo, key)
    if not addresses:
        return
    shots = project_shots(repo)
    if shots is None:
        return
    folder = repo / SHOTS_DIR / key
    folder.mkdir(parents=True, exist_ok=True)
    listed = read_list(folder)
    setup = _fingerprint(shots)
    was = (listed.get("pages"), listed.get("base"), listed.get("setup"))
    same = was == (addresses, base, setup)
    kept = _kept_before(listed, folder) if same else {}
    after = _wanted("after", addresses)
    before = [w for w in _wanted("before", addresses) if w.file not in kept]
    for leftover in folder.glob("*.png"):  # a picture that fails now shows no old one
        if leftover.name not in kept:
            leftover.unlink()
    results = _round(repo, shots, base, after, before, folder)
    (folder / LIST_FILE).write_text(
        json.dumps(
            {
                "pages": addresses,
                "base": base,
                "setup": setup,
                "pictures": {f: asdict(p) for f, p in sorted((kept | results).items())},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    taken = sum(p.state == TAKEN for p in results.values())
    failed = sum(p.state == FAILED for p in results.values())
    log(f"Pictures of {key}: {taken} taken, {failed} couldn't be (see {LIST_FILE}).")


def take(repo: Path, key: str, base: str, log: Callable[[str], None]) -> None:
    """The card's pictures, for a review round or a changed setup, in ``repo``'s
    ``.softfield/var/shots/<key>/``: the after again, the before once per setup and list. Nothing
    to do without ``[shots]`` or a list of pages, and whatever goes wrong, the caller goes on."""
    try:
        _take(repo, key, base, log)
    except Exception as exc:
        log(f"Pictures of {key}: none, {exc}")


def _main(spec_text: str) -> int:
    """`python -m runner.shots <spec>`: the browser's process (see ``_shoot``)."""
    spec = json.loads(spec_text)
    wanted = [Wanted(file, address, tuple(taps)) for file, address, taps in spec["wanted"]]
    results = _browse(spec["origin"], wanted, Path(spec["folder"]))
    print(json.dumps({file: asdict(picture) for file, picture in results.items()}))
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1]))
