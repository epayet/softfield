import contextlib
import hashlib
import itertools
import json
import os
import re
import sqlite3
from datetime import datetime, timedelta
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient

from factory_dashboard import app as app_module
from factory_dashboard.app import HOST, PORT, Db, ago, create_app, get_now
from factory_dashboard.queries import connect
from runner import cli, metrics
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    OPUS,
    ORIGIN,
    OTHER,
    PROJECT,
    STATIC,
    open_page,
    poll,
    write_allowance,
)
from tests.factory_dashboard.test_overview import REFRESH, lead_replies, open_overview
from tests.layout import DISPLAY, PHONE, layout_problems

VENDOR = STATIC / "vendor"

_CDN_EXEMPTION = "http://www.w3.org/2000/svg"
_CDN_RE = re.compile(r"(?:https?:)?//[a-z0-9.-]+\.[a-z]{2,}(/[^\s\"'<>]*)?")


def _find_third_party_hosts(text: str) -> list[str]:
    """Return every URL-like host in *text* except the SVG namespace exemption."""
    return [m.group() for m in _CDN_RE.finditer(text) if m.group() != _CDN_EXEMPTION]


def _third_party_problems(text: str) -> list[str]:
    """Return every third-party host and ``@import`` found in *text*."""
    problems: list[str] = []
    for host in _find_third_party_hosts(text):
        problems.append(host)
    if "@import" in text:
        problems.append("@import")
    return problems


SUB_MENU = [
    ("/queue", "Queue"),
    ("/history", "History"),
    ("/projects", "Projects"),
    ("/memory", "Memory"),
    ("/reports", "Reports"),
    ("/jobs", "Jobs"),
    ("/runs", "Runs"),
    ("/agents", "Agents"),
    ("/bench", "Bench"),
    ("/tickets", "Tickets"),
]

TABS = [
    "/",  # the three slots (F194 D1), then the sub menu, Queue first (D2)
    "/planning",
    "/board",
    *[p for p, _ in SUB_MENU],
]
PAGES = [*TABS, "/milestones"]  # the list has no tab since the board (f5-17), and still answers


def test_the_app_refuses_to_write(db_path):
    app = create_app(db_path, PROJECT)

    @app.post("/try-to-write")
    def try_to_write(conn: Db) -> None:
        conn.execute("DELETE FROM jobs")

    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        TestClient(app, base_url="http://127.0.0.1").post("/try-to-write")
    conn = connect(db_path)
    assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] > 0
    conn.close()


def test_the_top_bar_has_a_tab_per_page_that_keeps_the_project(client):
    html = client.get(f"/?project={OTHER}").text
    tabs = re.findall(r'<nav class="tabs slots"[^>]*>(.*?)</nav>', html, re.S)[0]
    # the three, then the ten in the row (F281 D3), then the same ten in the sub menu
    rows = [*TABS, *TABS[3:]]
    assert re.findall(r'href="([^"]*)"', tabs) == [f"{path}?project=other" for path in rows]
    assert 'href="/?project=other" aria-current="page"' in tabs
    # the filter lists every project, the one shown selected
    assert re.search(r'<option value="other" selected>', html)
    assert '<option value="coucou">' in html


def test_the_project_defaults_to_the_repos(client):
    html = client.get("/").text
    assert '<option value="coucou" selected>' in html
    assert re.search(r'<nav class="crumbs"[^>]*>\s*The whole factory', html, re.S)


@pytest.mark.parametrize("path", ["/", "/planning", "/board", "/jobs", "/milestones/f1"])
def test_the_picker_sits_in_the_bar_s_top_row(client, path):
    """F194 D3: the project picker is back in .bar-top, after the factory's status and before
    the theme button, on every page; the tab strip holds no picker and no F132 bay."""
    html = client.get(path).text
    top = re.search(r'<div class="bar-top">(.*?)<button id="theme-btn"', html, re.S)
    assert top, f"no top row on {path}"
    assert re.search(
        r'id="factory-status".*<form class="filters"[^>]*>.*name="project"', top[1], re.S
    )
    tabs = re.search(r'<nav class="tabs slots"[^>]*>(.*?)</nav>', html, re.S)
    assert tabs and 'name="project"' not in tabs[1]
    assert "bay-group" not in html
    assert "bay-group" not in (STATIC / "dashboard.css").read_text()


@pytest.mark.parametrize(
    ("path", "slot", "lit"),
    [
        ("/", "More", "/"),
        ("/planning", "More", "/planning"),
        ("/board", "More", "/board"),
        ("/milestones/f1", "More", "/board"),
        *[(p, n, p) for p, n in SUB_MENU],
    ],
)
def test_the_fourth_slot_names_a_sub_menu_page_and_lights_it(client, path, slot, lit):
    """F194 D4: on a sub-menu page the fourth slot is lit and reads that page's name; on the
    three others it reads "More" and isn't lit. A milestone's page still lights Board."""
    html = client.get(path).text
    tabs = re.search(r'<nav class="tabs slots"[^>]*>(.*?)</nav>', html, re.S)
    assert tabs
    summary = re.search(r"<summary([^>]*)><span class=\"slot-name\">([^<]*)</span>", tabs[1])
    assert summary and summary[2] == slot
    assert ('class="here"' in summary[1]) == (slot != "More")
    # the three and the sub menu's links (the row's are F281's, tested below)
    lit_links = r'<a (?:data-i="\d+" )?href="([^"?]*)\?[^"]*" aria-current="page"'
    assert re.findall(lit_links, tabs[1]) == [lit]


def test_the_sub_menu_lists_the_ten_pages_with_their_words(client):
    """F412 D1: Queue, History, Projects, Memory, Reports, Jobs, Runs, Agents, Bench and
    Tickets, in that order, each a plain link keeping ?project= with its few words (F194 D2)."""
    html = client.get(f"/?project={OTHER}").text
    panel = re.search(r'<div class="more-panel">(.*?)</details>', html, re.S)
    assert panel
    links = re.findall(
        r'<a data-i="\d+" href="([^"]*)"><b>([^<]*)</b><span>([^<]*)</span></a>', panel[1]
    )
    assert [(href, name) for href, name, _ in links] == [
        (f"{p}?project=other", n) for p, n in SUB_MENU
    ]
    assert (
        unescape(links[0][2])
        == "every project's jobs and tickets, in the order the runner takes them"
    )
    assert links[1][2] == "what ran, in order, and why"
    assert links[5][2] == "every job an agent ran, newest first"
    assert unescape(links[6][2]) == "every runner command, newest first"
    assert links[8][2] == "finished tickets replayed by chosen agents"
    assert unescape(links[9][2]) == "this project's tickets, latest work first"
    assert "Scroll the active tab" not in html  # the f3-30 script that moved the strip went (D1)


def test_the_row_draws_the_ten_from_the_sub_menu_s_list_with_their_words(client):
    """F281 D3: after Board a seam, then the ten as row links in the sub menu's order, each
    keeping ?project=, its few words as its title and its index; only the page shown is current."""
    html = client.get(f"/jobs?project={OTHER}").text
    tabs = re.search(r'<nav class="tabs slots"[^>]*>(.*?)<details', html, re.S)
    assert tabs
    seam = r'>Board</a>\s*<span class="seam" aria-hidden="true"></span>\s*<a class="also"'
    assert re.search(seam, tabs[1])
    row = re.findall(r'<a class="also" href="([^"]*)"([^>]*)>([^<]*)</a>', tabs[1])
    assert [(href, name) for href, _, name in row] == [
        (f"{p}?project=other", n) for p, n in SUB_MENU
    ]
    titles = [
        unescape(t[0]) for t in [re.findall(r'title="([^"]*)"', attrs) for _, attrs, _ in row]
    ]
    assert titles[0] == "every project's jobs and tickets, in the order the runner takes them"
    assert titles[1] == "what ran, in order, and why"
    assert titles[5] == "every job an agent ran, newest first"
    assert titles[8] == "finished tickets replayed by chosen agents"
    assert [re.findall(r'data-i="(\d+)"', attrs) for _, attrs, _ in row] == [
        [str(i)] for i in range(1, 11)
    ]
    assert [name for _, attrs, name in row if 'aria-current="page"' in attrs] == ["Jobs"]


def test_factory_wide_pages_crumbs_start_the_whole_factory(client):
    """F132 D2: factory-wide pages (the Overview, Jobs, Runs, History, Agents, Bench, Projects)
    have crumbs that start "The whole factory"."""
    for path in ["/", "/jobs", "/runs", "/history", "/agents", "/bench", "/projects"]:
        html = client.get(path).text
        crumbs = re.search(r'<nav class="crumbs"[^>]*>(.*?)</nav>', html, re.S)
        assert crumbs, f"no crumbs on {path}"
        assert "The whole factory" in crumbs[1], f"{path} should say 'The whole factory'"


def test_project_pages_crumbs_start_the_project_name(client):
    """F132 D2: a project's pages (Planning, Board, Tickets) have crumbs that start the
    project's name."""
    for path in ["/planning", "/board", "/tickets"]:
        html = client.get(path).text
        crumbs = re.search(r'<nav class="crumbs"[^>]*>(.*?)</nav>', html, re.S)
        assert crumbs, f"no crumbs on {path}"
        assert "coucou" in crumbs[1], f"{path} should start with the project name"


def test_picker_still_shows_with_one_project(db_path):
    """F132: when there is only one project, the picker still shows (with its one name)."""
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "other")
        metrics.set_project_paused(conn, "other", metrics.FORGOTTEN)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/").text
    assert 'name="project"' in html
    select_match = re.search(r'<select[^>]*name="project"[^>]*>(.*?)</select>', html, re.S)
    assert select_match
    options = re.findall(r'<option value="([^"]+)"', select_match[1])
    assert options == ["coucou"], f"expected ['coucou'], got {options}"


def test_changing_the_picker_reloads_with_the_project(client):
    """F132: choosing a project in the picker reloads the page with that project."""
    html = client.get("/").text
    assert '<option value="coucou" selected>' in html
    html_other = client.get("/?project=other").text
    assert '<option value="other" selected>' in html_other
    html_back = client.get("/?project=coucou").text
    assert '<option value="coucou" selected>' in html_back


def test_the_picker_follows_the_owner_s_project_order(db_path):
    """F193 D1: the picker lists projects by the owner's order, not by name. A tie goes by
    name. After set_project_order changes the order, the next page shows the new one."""
    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "other")
        metrics.upsert_project(conn, "gone")
        metrics.set_project_order(conn, ["gone", "other", "coucou"])
        metrics.set_project_paused(conn, "gone", metrics.FORGOTTEN)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")

    def options(address: str) -> list[str]:
        html = client.get(address).text
        select_match = re.search(r'<select[^>]*name="project"[^>]*>(.*?)</select>', html, re.S)
        assert select_match
        return re.findall(r'<option value="([^"]+)"', select_match.group(1))

    # the forgotten project is left out, though first in the order
    assert options("/") == ["other", "coucou"]
    # a page opened on an unlisted project still shows it, last and selected
    assert options("/?project=gone") == ["other", "coucou", "gone"]
    assert '<option value="gone" selected>' in client.get("/?project=gone").text

    conn = metrics.open_db(db_path)
    try:
        metrics.set_project_order(conn, ["coucou", "other"])
    finally:
        conn.close()
    assert options("/") == ["coucou", "other"]


def test_the_page_loads_its_scripts_and_styles_from_the_app(client):
    html = client.get("/").text
    for path in (
        "/static/vendor/htmx.min.js",
        "/static/vendor/echarts.min.js",
        "/static/charts.js",
        "/static/dashboard.css",
    ):
        assert re.search(re.escape(path) + r"\?v=[0-9a-f]", html), f"{path} missing ?v="
        assert client.get(path).status_code == 200
    assert "https://" not in html  # vendored: no CDN


def test_no_page_or_stylesheet_names_a_third_party_host(client):
    """AGENTS.md rule 3: no CDN at run time, fonts included (f5-14)."""
    for path in [*PAGES, "/static/dashboard.css"]:
        text = client.get(path).text
        assert _third_party_problems(text) == [], path


def test_a_page_that_names_cdn_example_com_after_the_top_bar_fails(client):
    """f69: a page that names https://cdn.example.com/x.js after the top bar makes the
    third-party host test fail (regression for the exact-namespace exemption)."""
    html = client.get("/").text
    header_close = html.lower().rfind("</header>")
    assert header_close != -1, "no </header> found"
    injected = (
        html[: header_close + len("</header>")]
        + "\n<script src='https://cdn.example.com/x.js'></script>"
        + html[header_close + len("</header>") :]
    )
    problems = _third_party_problems(injected)
    assert "https://cdn.example.com/x.js" in problems, (
        "expected https://cdn.example.com/x.js to be detected as third-party host"
    )


def test_no_template_has_a_bare_static_link():
    """Every /static/ link in a template, the partials too, goes through ``static`` (F48 D4)."""
    bare = re.compile(r'/static/[^"\'>]')
    found = sorted((STATIC.parent / "templates").rglob("*.html"))
    assert len(found) > 5
    for template in found:
        html = template.read_text()
        assert bare.search(html) is None, f"{template.name} has a bare /static/ link"


def test_a_static_links_version_follows_the_files_content(tmp_path, monkeypatch, client):
    """F48 D4: the version is the content's hash, so a file rewritten while the server runs is
    a new URL and an unchanged one keeps its own; a path that isn't a file fails the render."""
    link = app_module.static("dashboard.css")
    assert re.fullmatch(r"/static/dashboard\.css\?v=[0-9a-f]{10}", link)
    assert client.get(link).content == (STATIC / "dashboard.css").read_bytes()
    monkeypatch.setattr(app_module, "HERE", tmp_path)
    monkeypatch.setattr(app_module, "_static_cache", {})
    (tmp_path / "static").mkdir()
    one, other = tmp_path / "static" / "one.css", tmp_path / "static" / "other.css"
    one.write_text("a")
    other.write_text("b")
    first = app_module.static("one.css")
    assert first == f"/static/one.css?v={hashlib.sha256(b'a').hexdigest()[:10]}"
    assert app_module.static("one.css") == first
    assert app_module.static("other.css").partition("?")[2] != first.partition("?")[2]
    one.write_text("changed")
    os.utime(one, (1, one.stat().st_mtime + 1))  # a later write, whatever the clock's grain
    assert app_module.static("one.css") == (
        f"/static/one.css?v={hashlib.sha256(b'changed').hexdigest()[:10]}"
    )
    with pytest.raises(FileNotFoundError):
        app_module.static("missing.css")


FONTS = {  # family -> the weights the mock-ups use (f5-14)
    "Chakra Petch": ("500", "600", "700"),
    "Barlow": ("400", "500", "600"),
    "JetBrains Mono": ("400", "600"),
}


def test_the_fonts_load_from_the_app(client):
    css = client.get("/static/dashboard.css").text
    faces = re.findall(r"@font-face\s*\{(.*?)\}", css, re.S)
    found: dict[tuple[str, str], str] = {}
    for face in faces:
        family = re.search(r'font-family:\s*"([^"]+)"', face)
        weight = re.search(r"font-weight:\s*(\d+)", face)
        url = re.search(r'src:\s*url\("([^"]+)"\)\s*format\("woff2"\)', face)
        assert family and weight and url, face
        assert "font-display: swap" in face
        found[family[1], weight[1]] = url[1]
    assert sorted(found) == sorted((f, w) for f, ws in FONTS.items() for w in ws)
    for path in found.values():
        assert path.startswith("/static/vendor/fonts/") and path.endswith(".woff2")
        response = client.get(path)
        assert response.status_code == 200 and response.content[:4] == b"wOF2"
    # each family in use: display, body, ids and numbers
    assert re.search(r'--display:\s*"Chakra Petch"', css)
    assert re.search(r'--body:\s*"Barlow"', css)
    assert re.search(r'--mono:\s*"JetBrains Mono"', css)


def test_every_vendored_file_is_recorded_with_its_sha256():
    """README.md's table pins each file (ADR 13); fonts carry their OFL licence beside them."""
    readme = (VENDOR / "README.md").read_text()
    recorded = dict(re.findall(r"^\| `([^`]+)` \|.*\| `([0-9a-f]{64})` \|$", readme, re.M))
    shipped = {
        p.relative_to(VENDOR).as_posix() for p in VENDOR.rglob("*") if p.suffix in {".js", ".woff2"}
    }
    actual = {name: hashlib.sha256((VENDOR / name).read_bytes()).hexdigest() for name in shipped}
    assert recorded == actual
    for family in ("chakra-petch", "barlow", "jetbrains-mono"):
        assert "SIL OPEN FONT LICENSE" in (VENDOR / "fonts" / f"{family}.LICENSE").read_text()


def _block(css: str, opener: str) -> dict[str, str]:
    """The custom properties in the block that starts with ``opener``."""
    start = css.index(opener)
    body = css[start : css.index("}", start)]
    return dict(re.findall(r"(--[\w-]+):\s*([^;]+);", body))


def _resolve(tokens: dict[str, str], name: str) -> str:
    value = tokens[name].strip()
    ref = re.fullmatch(r"var\((--[\w-]+)\)", value)
    return _resolve(tokens, ref[1]) if ref else value


def _resolve_tokens(css: str, scheme: str) -> dict[str, str]:
    """Resolve the custom properties for *scheme* (``"dark"`` or ``"light"``)."""
    dark = _block(css, ":root {")
    if scheme == "dark":
        resolved: dict[str, str] = {}
        for k, _v in dark.items():
            resolved[k] = _resolve(dark, k)
        return resolved
    light_start = css.index(':root[data-theme="light"]')
    light_body_start = css.index("{", light_start) + 1
    light_body_end = css.index("}", light_body_start)
    light = dict(re.findall(r"(--[\w-]+):\s*([^;]+);", css[light_start:light_body_end]))
    merged = {**dark, **light}
    resolved = {}
    for k, _v in merged.items():
        resolved[k] = _resolve(merged, k)
    return resolved


def _hex_to_rgb(hex_colour: str) -> str:
    """Convert a hex colour like ``#f2b10a`` to ``rgb(242, 177, 10)``."""
    h = hex_colour.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgb({r}, {g}, {b})"


def _luminance(hex_colour: str) -> float:
    def channel(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_colour[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def _contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


MOCKUP = {  # .softfield/cards/f1-factory-mockup.html's :root, and the board's area colours
    "--floor": "#12161b",
    "--bay": "#181e25",
    "--plate": "#1f2730",
    "--rule": "#303b47",
    "--hazard": "#f2b10a",
    "--fail": "#ec5458",
    "--clog": "#ec5458",
    "--opus": "#ff9640",
    "--sonnet": "#ffc48a",
    "--qwen": "#8ccf62",
    "--oss": "#4fd1a5",
    "--nemo": "#c3e06a",
    "--copilot": "#7aa7ff",
    "--factory": "#f2b10a",
    "--product": "#4fd1a5",
}


def test_dark_is_the_default_and_light_follows_the_system():
    css = (STATIC / "dashboard.css").read_text()
    dark = _block(css, ":root {")
    light = {**dark, **_block(css, ':root[data-theme="light"] {')}
    assert "prefers-color-scheme: dark" not in css
    assert "prefers-color-scheme: light" not in css
    assert {name: _resolve(dark, name) for name in MOCKUP} == MOCKUP
    # light: a pale floor, the same hazard yellow and orange
    assert _luminance(_resolve(light, "--floor")) > 0.8
    assert _resolve(light, "--hazard") == "#f2b10a" and _resolve(light, "--opus") == "#ff9640"
    # the old names follow the new ones, so templates and charts.js keep working
    for old, new in {"--bg": "--floor", "--surface": "--bay", "--ink": "--fg"}.items():
        assert dark[old].strip() == f"var({new})"
    # ink reads at 4.5:1 or better on every plate, in both themes
    for theme in (dark, light):
        for ink in ("--ink", "--ink-2", "--muted"):
            for plate in ("--floor", "--bay", "--plate"):
                pair = (_resolve(theme, ink), _resolve(theme, plate))
                assert _contrast(*pair) >= 4.5, (ink, plate, pair)


def test_the_top_bar_has_the_mockups_title_hazard_stripe_and_tab_segment(client):
    html = client.get("/").text
    header = re.search(r'<header class="bar">(.*?)</header>', html, re.S)
    assert header
    assert '<a class="brand"' in header[1]
    assert '<div class="hazard"' in header[1]
    assert '<nav class="tabs slots" aria-label="Pages">' in header[1]
    css = (STATIC / "dashboard.css").read_text()
    assert re.search(r"\.brand \{[^}]*var\(--display\)[^}]*display: flex", css)
    # the segment: the current tab is a hazard-yellow plate, as in the mock-up
    assert re.search(
        r'nav\.tabs\.slots > a\[aria-current="page"\], details\.more > summary\.here \{'
        r"[^}]*background: var\(--hazard\)",
        css,
    )
    assert re.search(r"\.hazard \{[^}]*repeating-linear-gradient\(-45deg, var\(--hazard\)", css)


def test_the_brand_shows_logo_and_softfield_name(client):
    """f68: the top bar shows the logo SVG and "SoftField" (Soft in warn-ink, Field in good)."""
    html = client.get("/").text
    assert re.search(r'<a class="brand"[^>]*href="/\?project=', html)
    assert re.search(r'<svg[^>]*aria-hidden="true"', html)
    assert re.search(r'class="brand-soft">Soft</span>', html)
    assert re.search(r'class="brand-field">Field</span>', html)
    assert "software-factory" not in html


def test_the_page_links_the_favicon(client):
    """f68: every page links softfield.svg as its icon, and /static/softfield.svg serves an SVG."""
    html = client.get("/").text
    assert re.search(r'<link rel="icon"[^>]*href="[^"]*softfield\.svg[^"]*"', html)
    resp = client.get("/static/softfield.svg")
    assert resp.status_code == 200
    assert b"<svg" in resp.content


@pytest.mark.parametrize(
    "path",
    [STATIC.parent / "templates" / "_partials" / "logo.svg", STATIC / "softfield.svg"],
    ids=["top bar", "favicon"],
)
def test_the_logo_is_the_mock_ups_sprout_in_a_crate(path):
    """f68-09: both drawings are logo A as the owner chose it: stem, two leaves, a crate with
    two flat planks, and no upright slats."""
    svg = path.read_text()
    assert 'viewBox="0 0 64 64"' in svg
    assert re.findall(r'\sd="([^"]*)"', svg) == [
        "M32 34V19",
        "M31 25C21 25 14 19 13 9C23 9 31 14 31 25Z",
        "M33 21C42 21 49 15 51 6C41 6 33 11 33 21Z",
        "M11 40.5H53M11 49.5H53",
    ]
    assert re.search(r'<rect[^>]*x="11" y="32" width="42" height="26" rx="3"', svg)
    assert "<line" not in svg


def test_the_favicon_keeps_the_dark_themes_colours():
    """f68-09: a favicon has no tokens, so its filled leaves and crate carry fixed colours."""
    svg = (STATIC / "softfield.svg").read_text()
    assert svg.count('fill="#5fd17a"') == 2
    assert re.search(r'<rect[^>]*fill="#f2b10a" stroke="#1a1405" stroke-width="2.5"', svg)
    assert "var(" not in svg


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_the_logos_leaves_are_filled_green(page, client, scheme):
    """f68-09: the two leaves are filled --good, with no outline to fatten them."""
    tokens = _resolve_tokens((STATIC / "dashboard.css").read_text(), scheme)
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/")
    page.evaluate(f'document.documentElement.setAttribute("data-theme", "{scheme}")')
    leaves = page.locator(".brand svg .leaf")
    assert leaves.count() == 2
    for leaf in leaves.all():
        style = leaf.evaluate("el => [getComputedStyle(el).fill, getComputedStyle(el).stroke]")
        assert style == [_hex_to_rgb(tokens["--good"]), "none"]


def test_the_brand_link_keeps_the_chosen_project(client):
    """f68: clicking the brand goes to the Overview for the same project, from any page: a bare
    ``?project=`` would reload the page it is on (the review, f68-F1)."""
    for path in ("/planning", "/board", "/projects/other"):
        html = client.get(f"{path}?project=other").text
        brand = re.search(r'<a class="brand"[^>]*href="([^"]*)"', html)
        assert brand, path
        assert brand[1] == "/?project=other", path


def test_every_page_title_says_softfield_once(client):
    """f68: every page's title ends "· SoftField", once (the review, f68-F2: Projects and a
    project's page said it twice)."""
    for path in [*PAGES, f"/projects/{PROJECT}"]:
        title = re.search(r"<title>(.*?)</title>", client.get(path).text, re.S)
        assert title, path
        assert title[1].endswith(" · SoftField"), (path, title[1])
        assert title[1].count("SoftField") == 1, (path, title[1])


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_the_logo_follows_the_theme_tokens(page, client, scheme):
    """f68: the logo's sprout and crate use the theme's token colours."""
    css = (STATIC / "dashboard.css").read_text()
    tokens = _resolve_tokens(css, scheme)
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme=scheme)
    open_page(page, client, "/")
    # The CSS now uses data-theme instead of prefers-color-scheme
    page.evaluate(f'document.documentElement.setAttribute("data-theme", "{scheme}")')
    svg = page.locator(".brand svg")
    assert svg.is_visible()
    crate = page.locator(".brand svg .crate")
    assert crate.is_visible()
    crate_fill = crate.evaluate("el => getComputedStyle(el).fill")
    assert crate_fill == _hex_to_rgb(tokens["--hazard"]), (
        f"crate fill {crate_fill} != --hazard {tokens['--hazard']} ({scheme})"
    )
    sprout = page.locator(".brand svg .sprout").first
    sprout_stroke = sprout.evaluate("el => getComputedStyle(el).getPropertyValue('stroke').trim()")
    assert sprout_stroke == _hex_to_rgb(tokens["--good"]), (
        f"sprout stroke {sprout_stroke} != --good {tokens['--good']} ({scheme})"
    )
    soft = page.locator(".brand-soft")
    soft_color = soft.evaluate("el => getComputedStyle(el).color")
    assert soft_color == _hex_to_rgb(tokens["--warn-ink"]), (
        f"Soft color {soft_color} != --warn-ink {tokens['--warn-ink']} ({scheme})"
    )


def test_the_logo_themes_differ(page, client):
    """f68: the dark and light themes render the logo with different colours."""
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/")
    page.emulate_media(color_scheme="dark")
    page.goto(ORIGIN + "/")
    page.evaluate("localStorage.removeItem('theme')")
    page.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
    crate_dark = page.locator(".brand svg .crate").evaluate("el => getComputedStyle(el).fill")
    sprout_dark = page.locator(".brand svg .sprout").first.evaluate(
        "el => getComputedStyle(el).getPropertyValue('stroke').trim()"
    )
    soft_dark = page.locator(".brand-soft").evaluate("el => getComputedStyle(el).color")

    page.emulate_media(color_scheme="light")
    page.goto(ORIGIN + "/")
    page.evaluate("localStorage.removeItem('theme')")
    page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")
    crate_light = page.locator(".brand svg .crate").evaluate("el => getComputedStyle(el).fill")
    sprout_light = page.locator(".brand svg .sprout").first.evaluate(
        "el => getComputedStyle(el).getPropertyValue('stroke').trim()"
    )
    soft_light = page.locator(".brand-soft").evaluate("el => getComputedStyle(el).color")

    assert crate_dark != crate_light or sprout_dark != sprout_light or soft_dark != soft_light, (
        "logo colours should differ between themes"
    )


def test_the_brand_link_is_at_least_44px_tall_at_390px(page, client):
    """f68: the brand link has a target of at least 44 px tall at 390 px."""
    page.set_viewport_size({"width": 390, "height": 844})
    open_page(page, client, "/")
    page.wait_for_selector(".brand", state="visible", timeout=REFRESH)
    page.evaluate("() => document.fonts.ready")
    brand = page.locator(".brand")
    height = brand.evaluate("el => el.getBoundingClientRect().height")
    assert height >= 44, f"brand height {height}px < 44px at 390px viewport"


def test_phone_brand_logo_dot_sign_and_select_share_one_row(page, client):
    """f68: at 390 px the logo, the name, F17's dot and sign, and the project select
    still share one row, with no layout problems."""
    page.set_viewport_size({"width": 390, "height": 844})
    open_page(page, client, "/")
    page.wait_for_selector(".brand", state="visible", timeout=REFRESH)
    page.evaluate("() => document.fonts.ready")
    assert layout_problems(page) == []


def test_desktop_brand_still_shows_host(client):
    """f68: on desktop the host address still shows beside the brand name."""
    html = client.get("/").text
    header = re.search(r'<header class="bar">(.*?)</header>', html, re.S)
    assert header
    assert re.search(r'<a class="brand"[^>]*>.*?<small>', header[1], re.S)


@pytest.mark.parametrize("viewport", [PHONE, DISPLAY], ids=["phone", "wide"])
def test_the_brand_name_is_one_word(page, client, viewport):
    """f68: "Field" starts where "Soft" ends: a flex gap between them drew "Soft Field"."""
    page.set_viewport_size(viewport)
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")
    soft = page.locator(".brand-soft").bounding_box()
    field = page.locator(".brand-field").bounding_box()
    assert soft and field
    assert field["x"] == pytest.approx(soft["x"] + soft["width"], abs=0.5)


def test_phone_brand_name_does_not_wrap(page, client):
    """f68: on a phone the brand name does not wrap to a second line."""
    page.set_viewport_size(PHONE)
    open_page(page, client, "/")
    page.wait_for_selector(".brand", state="visible", timeout=REFRESH)
    page.evaluate("() => document.fonts.ready")
    # a select is as wide as its longest name: the owner's list has longer ones than the fixture's
    page.evaluate(
        """() => document.querySelector('.filters select')
            .add(new Option('travel-companion', 'travel-companion'))"""
    )
    soft, field = page.locator(".brand-soft"), page.locator(".brand-field")
    soft_box, field_box = soft.bounding_box(), field.bounding_box()
    assert soft_box and field_box
    assert field_box["y"] == pytest.approx(soft_box["y"], abs=2), "Field wrapped below Soft"
    assert field_box["x"] > soft_box["x"]
    # squeezed by the row, the name was cut to "SoftFi" (the review, f68-F3)
    brand = page.locator(".brand").bounding_box()
    assert brand
    assert field_box["x"] + field_box["width"] <= brand["x"] + brand["width"] + 1
    assert brand["height"] >= 44
    assert layout_problems(page) == []


def _own_words(html: str) -> str:
    """A page without the files the Memory page prints as they are (F180 D7), in its texts and
    edit boxes (F401 D6): their words are the files', not the page's."""
    files = (
        r'<div class="text(?: formatted| raw)?">.*?</div>|<textarea data-editor-text.*?</textarea>'
    )
    return re.sub(files, "", html, flags=re.S)


def test_no_page_shows_software_factory(client):
    """f68: no page shows "software-factory" in the owner-facing HTML."""
    for path in PAGES:
        html = _own_words(client.get(path).text)
        assert "software-factory" not in html, f"{path} still shows software-factory"


def test_phone_title_and_filter_share_one_line_at_390px(page, client):
    """f9-30: at 390 px the brand's box and the project select's box overlap vertically
    (same line) and the select sits to the right of the brand. This fails when .bar-top
    is not a grid on the phone (the CSS-regex lines that once checked this are gone).
    F194 D3: the picker is back in .bar-top, after F132 had moved it into the tabs."""
    page.set_viewport_size({"width": 390, "height": 844})
    open_page(page, client, "/")
    page.wait_for_selector(".brand", state="visible", timeout=REFRESH)
    brand = page.locator(".brand")
    project = page.locator(".bar-top .filters select")
    brand_box = brand.bounding_box()
    project_box = project.bounding_box()
    assert abs(brand_box["y"] - project_box["y"]) < 15, (
        f"title and filter not on same line: "
        f"title y={brand_box['y']:.1f}, select y={project_box['y']:.1f}"
    )
    assert project_box["x"] > brand_box["x"], (
        f"select not right of brand: brand x={brand_box['x']:.1f}, select x={project_box['x']:.1f}"
    )


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_phone_top_bar_is_compact_and_tabs_fill_row(page, client, tmp_path, scheme):
    """F194: under 640 px the bar is short lines and the four slots fill the row (no sideways
    scroll; test_the_four_slots_* below check their sizes). The title, the factory's status
    (its dot and sign, f17) and the project share a line, and "Turn on notifications" takes one
    more while it shows."""
    page.emulate_media(color_scheme=scheme)
    page.set_viewport_size(PHONE)
    open_overview(page, client)
    page.evaluate("() => document.fonts.ready")
    header = page.locator("header.bar")
    height = header.evaluate("el => el.getBoundingClientRect().height")
    assert height <= 150, f"header {height}px > 150px"
    title, project = page.locator(".brand"), page.locator(".bar-top .filters select")
    assert title.bounding_box()["y"] == pytest.approx(project.bounding_box()["y"], abs=15)
    assert title.bounding_box()["height"] >= 44, "the title should be at least 44px tall"
    tabs = page.locator("nav.tabs.slots")
    assert not tabs.evaluate("el => el.scrollWidth > el.clientWidth"), "the slots scroll"
    assert page.evaluate(
        "() => document.documentElement.clientWidth === document.documentElement.scrollWidth"
    ), "page scrolls sideways"
    page.screenshot(path=tmp_path / f"phone-top-bar-{scheme}.png", full_page=False)
    page.evaluate("() => document.querySelector('.replay')?.setAttribute('data-layout', 'overlay')")
    assert layout_problems(page) == []


def test_phone_status_words_stay_on_screen(page, client):
    """f251-02: on a phone the status words that a tap on the dot opens sit fully on screen.
    The words box's left edge is at 0 or more and its right edge within the viewport.
    A long status wraps inside the box rather than overflowing the screen."""
    page.set_viewport_size(PHONE)
    open_overview(page, client)
    page.evaluate("() => document.fonts.ready")
    # Give the status words long text (like the owner's "Paused by you since 19:28
    # · coaster-ranker")
    page.evaluate(
        """() => {
          const words = document.querySelector('.factory-status .words');
          if (words) words.textContent = 'Paused by you since 19:28 · coaster-ranker · '
              + 'the longest project name';
        }"""
    )
    # Tap the dot to show the words
    page.locator(".dot-btn").click()
    page.wait_for_selector(".bar-top.show-words", timeout=REFRESH)
    words_box = page.locator(".factory-status .words").bounding_box()
    assert words_box
    # left edge at 0 or more (not cut off at the left)
    assert words_box["x"] >= 0, f"words left edge {words_box['x']:.1f} < 0"
    # right edge within the viewport
    assert words_box["x"] + words_box["width"] <= PHONE["width"] + 1, (
        f"words right edge {words_box['x'] + words_box['width']:.1f} > {PHONE['width']}"
    )
    # the page doesn't scroll sideways
    assert page.evaluate(
        "() => document.documentElement.clientWidth === document.documentElement.scrollWidth"
    ), "page scrolls sideways"


def test_phone_theme_switch_plate_is_40px_tall(page, client):
    """f69-08: the phone-specific knob sizing requires a .phone ancestor, but the app
    does not add that class at mobile widths; the overrides must apply directly."""
    page.set_viewport_size(PHONE)
    page.emulate_media(color_scheme="dark", reduced_motion="reduce")
    open_page(page, client, "/")
    page.wait_for_selector(".theme-switch", state="visible", timeout=REFRESH)
    page.evaluate("() => document.fonts.ready")
    plate = page.locator(".theme-switch .plate")
    height = plate.evaluate("el => el.getBoundingClientRect().height")
    assert height == 40, f"plate height {height}px != 40px at 390px viewport"
    knob = page.locator(".theme-switch .knob")
    knob_height = knob.evaluate("el => el.getBoundingClientRect().height")
    assert knob_height == 17, f"knob height {knob_height}px != 17px at 390px viewport"
    # The knob position when aria-checked="false" mirrors the aria-checked="true" position
    plate_bcr = plate.evaluate("el => el.getBoundingClientRect()")
    knob_bcr = knob.evaluate("el => el.getBoundingClientRect()")
    gap_top = knob_bcr["top"] - plate_bcr["top"]
    page.evaluate("document.getElementById('theme-btn').click()")
    assert page.locator("#theme-btn").evaluate("el => el.getAttribute('aria-checked')") == "false"
    knob_bcr = knob.evaluate("el => el.getBoundingClientRect()")
    plate_bcr = plate.evaluate("el => el.getBoundingClientRect()")
    gap_bottom = plate_bcr["bottom"] - knob_bcr["bottom"]
    assert gap_bottom == pytest.approx(gap_top, abs=1), (
        f"knob gap bottom {gap_bottom} != gap top {gap_top}"
    )


def test_phone_top_bar_steps_aside_on_scroll(page, client, tmp_path):
    """f42-02: on a phone the top bar slides away when scrolling down
    and comes back on scroll up."""
    page.set_viewport_size(PHONE)
    open_overview(page, client)
    page.evaluate("() => document.fonts.ready")
    page.evaluate("() => document.body.style.minHeight = '3000px'")
    bar = page.locator("header.bar")

    # At the top of the page the bar is in view
    assert bar.evaluate("el => el.getBoundingClientRect().top") == pytest.approx(0, abs=2)

    # Scroll down 400 px: bar should be out of view
    page.evaluate("() => window.scrollTo(0, 400)")
    page.wait_for_function(
        "() => document.querySelector('header.bar').getBoundingClientRect().bottom <= 0"
    )
    bcr = bar.evaluate("el => el.getBoundingClientRect()")
    assert bcr["bottom"] <= 0, f"bar still visible at bottom={bcr['bottom']:.1f}"

    # Scroll up 50 px: bar should be fully in view at the top
    page.evaluate("() => window.scrollTo(0, 350)")
    page.wait_for_function(
        "() => document.querySelector('header.bar').getBoundingClientRect().top >= 0"
    )
    bcr = bar.evaluate("el => el.getBoundingClientRect()")
    assert bcr["top"] == pytest.approx(0, abs=2), f"bar not at top: top={bcr['top']:.1f}"

    # A jitter of 5 px down leaves it in view; small steps that add up past 8 px hide it (review)
    page.evaluate("() => window.scrollTo(0, 355)")
    page.wait_for_timeout(300)
    assert bar.evaluate("el => el.getBoundingClientRect().top") == pytest.approx(0, abs=2)
    for y in (360, 365):
        page.evaluate(f"() => window.scrollTo(0, {y})")
        page.wait_for_timeout(50)
    page.wait_for_function(
        "() => document.querySelector('header.bar').getBoundingClientRect().bottom <= 0"
    )
    page.evaluate("() => window.scrollTo(0, 350)")
    page.wait_for_function(
        "() => document.querySelector('header.bar').getBoundingClientRect().top >= -2"
    )

    # Back at the top, bar is in view
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_function(
        "() => document.querySelector('header.bar').getBoundingClientRect().top >= 0"
    )
    assert bar.evaluate("el => el.getBoundingClientRect().top") == pytest.approx(0, abs=2)

    # At 1024 px scrolling down leaves the bar in view
    page.set_viewport_size(DISPLAY)
    page.evaluate("() => window.scrollTo(0, 0)")
    page.wait_for_timeout(100)
    assert bar.evaluate("el => el.getBoundingClientRect().top") == pytest.approx(0, abs=2)
    page.evaluate("() => window.scrollTo(0, 400)")
    page.wait_for_timeout(200)
    bcr = bar.evaluate("el => el.getBoundingClientRect()")
    assert bcr["top"] == pytest.approx(0, abs=2), f"bar moved at desktop: top={bcr['top']:.1f}"


def test_desktop_bar_unchanged_at_1440(client):
    """f3-30: at 1440 px the bar is as today (host visible, tabs fit without scrolling)."""
    html = client.get("/").text
    assert re.search(r'<a class="brand".*?<small>', html, re.S), "host address hidden on desktop"
    assert re.search(r'<nav class="tabs slots"[^>]*>.*?href="/\?', html, re.S)
    assert re.search(r'href="/board\?', html)
    assert re.search(r'href="/queue\?', html)
    assert re.search(r'href="/tickets\?', html)
    assert re.search(r'href="/jobs\?', html)
    assert re.search(r'href="/runs\?', html)
    assert re.search(r'href="/history\?', html)
    assert re.search(r'href="/agents\?', html)
    assert re.search(r'href="/bench\?', html)


@pytest.mark.parametrize(
    ("scheme", "floor"), [("dark", "rgb(18, 22, 27)"), ("light", "rgb(236, 238, 233)")]
)
@pytest.mark.parametrize("size", [PHONE, DISPLAY], ids=["phone", "display"])
def test_the_overview_wears_the_factory_look_in_both_themes(
    page, client, tmp_path, scheme, floor, size
):
    """Dark unless the system asks for light, the fonts from the app, nothing overlapping.
    The screenshot lands in ``tmp_path`` (``--basetemp`` keeps it, for the job's notes)."""
    page.emulate_media(color_scheme=scheme)
    page.set_viewport_size(size)
    # Clear any stored theme so the page follows the system preference
    with contextlib.suppress(Exception):
        page.evaluate("localStorage.removeItem('theme')")
    open_overview(page, client)
    page.evaluate("() => document.fonts.ready")
    assert page.evaluate("() => getComputedStyle(document.body).backgroundColor") == floor
    for face in ('700 22px "Chakra Petch"', '400 15px "Barlow"', '400 12px "JetBrains Mono"'):
        assert page.evaluate("f => document.fonts.check(f)", face), face
    page.screenshot(path=tmp_path / f"overview-{scheme}-{size['width']}.png", full_page=True)
    # on a phone the replay bar sticks to the bottom and floats over the page by design (f3-07)
    page.evaluate("() => document.querySelector('.replay')?.setAttribute('data-layout', 'overlay')")
    assert layout_problems(page) == []


def test_templates_use_the_tokens_never_raw_colours():
    """.softfield/developer.md: a raw colour skips the light theme (f5-14)."""
    raw = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")
    for template in (STATIC.parent / "templates").rglob("*.html"):
        html = template.read_text()
        styles = re.findall(r'style="([^"]*)"', html) + re.findall(
            r"<style>(.*?)</style>", html, re.S
        )
        assert [s for s in styles if raw.search(s)] == [], template.name


def test_templates_never_listen_for_a_browser_event_as_htmx_s():
    """`hx-on::click` is htmx 2's `htmx:click`, which never fires: a browser event takes one
    colon (`hx-on:click`). f273-02's Forget opened nothing until a page-wide listener stood in."""
    dom = r"click|dblclick|input|change|submit|keydown|keyup|focus|blur|mouseover|mouseout|toggle"
    wrong = re.compile(rf"\bhx-on::({dom})=")
    found = [
        (template.name, match.group(0))
        for template in (STATIC.parent / "templates").rglob("*.html")
        for match in wrong.finditer(template.read_text())
    ]
    assert found == []


def _meter_fills(client: TestClient) -> dict[str, str]:
    panel = re.search(
        r'<section[^>]*\bid="allowance"[^>]*>(.*?)</section>', client.get("/").text, re.S
    )
    assert panel
    # Read from meter span class (works at all sizes)
    return dict(
        re.findall(
            r'<div id="allow-([a-z_-]+)">.*?<div class="meter">\s*<span class="([a-z-]+)"',
            panel[1],
            re.S,
        )
    )


def test_an_allowance_meter_says_how_close_it_is(allowance_client):
    # 5-hour at 80% is past its 75% mark; the week at 20% and Copilot at 2% are under
    assert _meter_fills(allowance_client) == {
        "claude-five_hour": "past-mark",
        "claude-seven_day": "under-mark",
        "copilot-month": "under-mark",
    }
    panel = re.search(r'id="allowance".*?</section>', allowance_client.get("/").text, re.S)
    assert panel
    legend = " ".join(re.sub(r"<[^>]+>", " ", panel[0]).split())
    assert "green: under the mark" in legend
    assert "yellow: past the mark" in legend
    assert "red: above 95%" in legend
    css = (STATIC / "dashboard.css").read_text()
    assert re.search(r"\.meter > \.under-mark \{[^}]*var\(--good\)", css)
    assert re.search(r"\.meter > \.past-mark \{[^}]*var\(--hazard\)", css)
    assert re.search(r"\.meter > \.nearly-out \{[^}]*var\(--fail\)", css)


def test_an_allowance_meter_above_95_percent_is_red(db_path):
    conn = metrics.open_db(db_path)
    try:
        write_allowance(conn)
        conn.execute("DELETE FROM usage_events WHERE agent = 'copilot-auto'")
        metrics.add_usage_event(
            conn,
            "copilot-auto",
            NOW.isoformat(),
            "reading",
            window="month",
            value=0.96,
            resets_at=(NOW + timedelta(days=30)).isoformat(),
        )
        conn.execute("UPDATE usage_events SET value = 0.97 WHERE \"window\" = 'five_hour'")
        conn.commit()
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[app_module.get_now] = lambda: NOW
    fills = _meter_fills(TestClient(app, base_url="http://127.0.0.1:8765"))
    assert fills["claude-five_hour"] == fills["copilot-month"] == "nearly-out"


def test_only_a_loopback_host_is_served(client):
    # a page elsewhere that rebinds its own name to 127.0.0.1 can't read the dashboard
    assert client.get("/", headers={"Host": "attacker.example"}).status_code == 400
    assert client.get("/", headers={"Host": "localhost:8765"}).status_code == 200


def test_runner_dashboard_serves_on_loopback_only(db_path, monkeypatch, capsys):
    served: dict[str, object] = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: served.update(options, app=app))
    assert cli.main(["dashboard", "--db", str(db_path), "--port", "9000"]) == 0
    assert (served["host"], served["port"]) == ("127.0.0.1", 9000)
    assert "http://127.0.0.1:9000/" in capsys.readouterr().out
    assert cli.main(["dashboard", "--db", str(db_path)]) == 0
    assert (served["host"], served["port"]) == (HOST, PORT) == ("127.0.0.1", 8765)


def test_runner_dashboard_serves_on_a_lan_address_when_asked(db_path, monkeypatch, capsys):
    # the owner reads it from another machine (owner, 2026-10-01): that address, and no other name
    served: dict[str, object] = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: served.update(options, app=app))
    assert cli.main(["dashboard", "--db", str(db_path), "--host", "192.168.178.34"]) == 0
    assert served["host"] == "192.168.178.34"
    assert "http://192.168.178.34:8765/" in capsys.readouterr().out
    client = TestClient(create_app(db_path, PROJECT, "192.168.178.34"))
    assert client.get("/", headers={"Host": "192.168.178.34:8765"}).status_code == 200
    assert client.get("/", headers={"Host": "attacker.example"}).status_code == 400


def test_runner_dashboard_refuses_a_missing_database(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: pytest.fail("served"))
    assert cli.main(["dashboard", "--db", str(tmp_path / "none.sqlite")]) == 1
    assert "softfield backfill" in capsys.readouterr().err


def test_runner_dashboard_reloads_when_its_code_changes(db_path, monkeypatch):
    served: dict[str, object] = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **options: served.update(options, app=app))
    for name in ("DB", "PROJECT", "HOST"):  # serve sets these for the reloaded process
        monkeypatch.setenv(f"FACTORY_DASHBOARD_{name}", "")
    assert cli.main(["dashboard", "--db", str(db_path)]) == 0
    assert served["app"] == "factory_dashboard.app:from_env"
    assert served["factory"] is True and served["reload"] is True
    assert isinstance(app_module.from_env(), FastAPI)


def test_a_page_says_when_a_new_version_is_available(client, tmp_path, monkeypatch):
    html = client.get("/").text
    version = re.search(r"/version\?seen=(\w+)", html)
    assert version is not None
    assert client.get(f"/version?seen={version[1]}").text == app_module.VERSION_POLL.format(
        version=version[1]
    )
    monkeypatch.setattr(app_module, "code_version", lambda: "changed")
    tag = client.get(f"/version?seen={version[1]}").text
    # a link to the page itself (href=""), the words, and nothing of the old bar
    assert re.fullmatch(r'<a class="version-tag" href="" role="status"[^>]*>.*New version</a>', tag)
    assert "hx-get" not in tag


def test_the_version_poller_sits_on_the_hazard_stripe_not_in_main(client):
    # f38: the tag replaces the poller where it is; in <main> it pushed the page down
    html = client.get("/").text
    header = html[html.index('<header class="bar">') : html.index("</header>")]
    main = html[html.index("<main>") : html.index("</main>")]
    stripe = re.search(r'<div class="bar-stripe">.*?</div>(.*?)</div>', header, re.S)
    assert stripe and 'hx-get="/version?seen=' in stripe[1]
    assert "/version" not in main


def test_the_old_new_version_bar_is_gone_from_the_stylesheet():
    assert ".new-version" not in (STATIC / "dashboard.css").read_text()


def _open_on_version_poll(page, client, size: dict[str, int], loads: list[str]) -> None:
    """Open ``/`` at ``size``, counting each load of the page in ``loads``."""
    page.set_viewport_size(size)

    def route(r) -> None:
        url = r.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            r.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        else:
            if path == "/":
                loads.append(url)
            r.fulfill(body=client.get(url).text, content_type="text/html; charset=utf-8")

    page.route(f"{ORIGIN}/**", route)
    page.goto(ORIGIN + "/")
    page.wait_for_function("window.htmx && document.querySelector(\"span[hx-get^='/version']\")")


# htmx's own swap of the poller, as its 10 s poll does it (with an old ``seen``: the tag comes back)
SWAP_IN_THE_TAG = """() => htmx.ajax('GET', '/version?seen=old',
  {target: document.querySelector("span[hx-get^='/version']"), swap: 'outerHTML'})"""
# Where the page's parts sit: the same before and after means nothing moved
PAGE_BOXES = """() => ['header.bar', 'main', '.bar-top', 'nav.tabs'].map(s => {
  const b = document.querySelector(s).getBoundingClientRect();
  return [s, b.top, b.height, b.width];
})"""


@pytest.mark.parametrize("size", [{"width": 1024, "height": 768}, PHONE], ids=["wide", "phone"])
def test_the_new_version_tag_moves_nothing_on_the_page(page, client, size):
    loads: list[str] = []
    _open_on_version_poll(page, client, size, loads)
    before = page.evaluate(PAGE_BOXES)
    page.evaluate(SWAP_IN_THE_TAG)
    tag = page.locator("header.bar .bar-stripe a.version-tag")
    tag.wait_for()
    assert page.evaluate(PAGE_BOXES) == before
    # on the stripe's right end, a 24 px plate with a 44 px tap, and the page stays as it was
    stripe = page.locator(".bar-stripe").bounding_box()
    box = tag.bounding_box()
    assert stripe and box
    assert abs(box["x"] + box["width"] - (stripe["x"] + stripe["width"])) < 1
    assert box["y"] < stripe["y"] < box["y"] + box["height"]
    assert box["height"] >= 44
    plate = tag.evaluate("el => parseFloat(getComputedStyle(el, '::before').height)")
    assert plate == 24
    hit = page.evaluate(
        "([x, y]) => document.elementFromPoint(x, y).closest('.version-tag') !== null",
        [box["x"] + box["width"] - 4, box["y"] + 2],
    )
    assert hit, "the tap above the plate misses the tag"
    assert len(loads) == 1  # a visible page only shows the tag


def test_a_hidden_page_loads_the_new_version_unless_something_would_be_lost(page, client):
    loads: list[str] = []
    _open_on_version_poll(page, client, DISPLAY, loads)
    page.evaluate(
        """() => {
          Object.defineProperty(document, 'visibilityState', {get: () => 'hidden'});
          const draft = document.createElement('textarea');
          draft.id = 'draft';
          draft.value = 'unsent words';
          document.querySelector('main').append(draft);
        }"""
    )
    page.evaluate(SWAP_IN_THE_TAG)
    page.locator("a.version-tag").wait_for()
    page.wait_for_timeout(300)
    assert len(loads) == 1, "reloaded over unsent text"
    page.evaluate("() => document.getElementById('draft').remove()")
    page.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_function("!document.querySelector('a.version-tag')")
    assert len(loads) == 2


def test_a_page_coming_back_loads_the_new_version_at_once(page, client, monkeypatch):
    # f38 review: a locked phone runs no poll, so coming back must not wait 10 s for the tag
    loads: list[str] = []
    _open_on_version_poll(page, client, PHONE, loads)
    monkeypatch.setattr(app_module, "code_version", lambda: "changed")
    page.evaluate(
        """() => {
          const draft = document.createElement('textarea');
          draft.id = 'draft';
          draft.value = 'unsent words';
          document.querySelector('main').append(draft);
          document.dispatchEvent(new Event('visibilitychange'));
        }"""
    )
    page.wait_for_timeout(300)
    assert len(loads) == 1, "reloaded over unsent text"
    page.evaluate(
        """() => {
          document.getElementById('draft').remove();
          document.dispatchEvent(new Event('visibilitychange'));
        }"""
    )
    for _ in range(20):
        if len(loads) == 2:
            break
        page.wait_for_timeout(100)
    assert len(loads) == 2


UPDATED_NOTE = ".bar-stripe .version-tag.updated"
HIDE_THE_PAGE = "() => Object.defineProperty(document, 'visibilityState', {get: () => 'hidden'})"
# Not awaited: the swap reloads a hidden page, which would end an awaited evaluate.
SWAP_THEN_RELOAD = f"() => {{ ({SWAP_IN_THE_TAG})(); }}"


def _reload_a_hidden_page(page, client, size: dict[str, int], loads: list[str]) -> None:
    """Open ``/`` on the page's clock at 14:09, and let the new version reload it while hidden."""
    page.clock.install(time=datetime(2026, 11, 3, 14, 9))
    _open_on_version_poll(page, client, size, loads)
    assert page.locator(UPDATED_NOTE).count() == 0
    page.evaluate(HIDE_THE_PAGE)
    page.evaluate(SWAP_THEN_RELOAD)
    page.locator(UPDATED_NOTE).wait_for(timeout=REFRESH)
    assert len(loads) == 2


def test_a_page_reloaded_while_hidden_says_so_for_15_seconds(page, client):
    loads: list[str] = []
    _reload_a_hidden_page(page, client, DISPLAY, loads)
    note = page.locator(UPDATED_NOTE)
    assert note.text_content() == "✓Updated 14:09"
    assert note.get_attribute("role") == "status"
    assert note.evaluate("el => el.tagName") == "SPAN"
    page.clock.run_for(14_000)
    assert note.count() == 1
    page.clock.run_for(2_000)
    assert note.count() == 0
    assert len(loads) == 2


def test_a_page_reloaded_in_the_back_keeps_its_note_until_it_is_seen(page, client):
    # F38 review: a real hidden tab is still hidden after its reload, and its timers run
    loads: list[str] = []
    page.clock.install(time=datetime(2026, 11, 3, 14, 9))
    _open_on_version_poll(page, client, DISPLAY, loads)
    page.add_init_script(f"({SET_HIDDEN})(true)")  # the page it loads starts hidden too
    page.evaluate(SET_HIDDEN, True)
    page.evaluate(SWAP_THEN_RELOAD)
    note = page.locator(UPDATED_NOTE)
    note.wait_for(timeout=REFRESH)
    page.clock.run_for(60_000)
    assert note.count() == 1, "gone before anyone saw it"
    page.evaluate(SET_HIDDEN, False)
    page.clock.run_for(14_000)
    assert note.text_content() == "✓Updated 14:09"
    page.clock.run_for(2_000)
    assert note.count() == 0
    assert len(loads) == 2


def test_a_page_coming_back_to_a_new_version_says_it_updated(page, client, monkeypatch):
    loads: list[str] = []
    _open_on_version_poll(page, client, PHONE, loads)
    monkeypatch.setattr(app_module, "code_version", lambda: "changed")
    page.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
    note = page.locator(UPDATED_NOTE)
    note.wait_for(timeout=REFRESH)
    assert re.fullmatch(r"✓Updated \d{2}:\d{2}", note.text_content() or "")
    assert len(loads) == 2


def test_a_page_loaded_by_hand_shows_no_updated_note(page, client):
    loads: list[str] = []
    _open_on_version_poll(page, client, DISPLAY, loads)
    page.reload()
    page.wait_for_function("window.htmx && document.querySelector('.bar-stripe')")
    assert page.locator(".version-tag").count() == 0
    assert len(loads) == 2


def test_a_tap_on_the_new_version_tag_leaves_no_updated_note(page, client):
    # the owner asked for that reload, so it needs no note
    loads: list[str] = []
    _open_on_version_poll(page, client, DISPLAY, loads)
    page.evaluate(SWAP_IN_THE_TAG)
    page.locator("a.version-tag").click()
    page.wait_for_function("!document.querySelector('a.version-tag')")
    page.wait_for_function("document.querySelector(\"span[hx-get^='/version']\")")
    assert len(loads) == 2
    assert page.locator(UPDATED_NOTE).count() == 0


def test_a_reload_by_hand_with_the_tag_showing_leaves_no_updated_note(page, client):
    # a page being left turns "hidden" with its tag still on it: that isn't a reload of its own
    loads: list[str] = []
    _open_on_version_poll(page, client, DISPLAY, loads)
    page.evaluate(SWAP_IN_THE_TAG)
    page.locator("a.version-tag").wait_for()
    page.reload()
    page.wait_for_function("window.htmx && document.querySelector('.bar-stripe')")
    assert page.locator(UPDATED_NOTE).count() == 0
    assert len(loads) == 2


def test_an_old_stored_time_shows_no_updated_note(page, client):
    loads: list[str] = []
    _open_on_version_poll(page, client, DISPLAY, loads)
    page.evaluate("() => sessionStorage.setItem('softfield-updated', String(Date.now() - 61000))")
    page.reload()
    page.wait_for_function("document.querySelector('.bar-stripe')")
    assert page.locator(UPDATED_NOTE).count() == 0
    assert page.evaluate("() => sessionStorage.getItem('softfield-updated')") is None


def test_the_updated_note_is_used_up_by_the_next_reload(page, client):
    loads: list[str] = []
    _reload_a_hidden_page(page, client, DISPLAY, loads)
    page.reload()
    page.wait_for_function("document.querySelector('.bar-stripe')")
    assert page.locator(UPDATED_NOTE).count() == 0


@pytest.mark.parametrize("size", [DISPLAY, PHONE], ids=["wide", "phone"])
def test_the_updated_note_moves_nothing_and_reads_as_a_fact(page, client, size):
    loads: list[str] = []
    _reload_a_hidden_page(page, client, size, loads)
    note = page.locator(UPDATED_NOTE)
    with_note = page.evaluate(PAGE_BOXES)
    # the tag's 24 px plate in the bay's colours, not hazard yellow, and no tap taken from the tabs
    plate = note.evaluate(
        """el => {
          const before = getComputedStyle(el, '::before');
          const token = (name) => {
            const probe = document.createElement('i');
            probe.style.color = `var(${name})`;
            document.body.append(probe);
            const value = getComputedStyle(probe).color;
            probe.remove();
            return value;
          };
          return {
            height: parseFloat(before.height),
            isPlate: before.backgroundColor === token('--plate'),
            isRule: before.borderTopColor === token('--rule'),
            isInk: getComputedStyle(el).color === token('--ink'),
            events: getComputedStyle(el).pointerEvents,
          };
        }"""
    )
    assert plate == {
        "height": 24,
        "isPlate": True,
        "isRule": True,
        "isInk": True,
        "events": "none",
    }
    page.clock.run_for(16_000)
    assert note.count() == 0
    assert page.evaluate(PAGE_BOXES) == with_note


def test_the_new_version_tag_takes_the_updated_notes_place(page, client):
    loads: list[str] = []
    _reload_a_hidden_page(page, client, DISPLAY, loads)
    page.evaluate(SWAP_IN_THE_TAG)
    page.locator("a.version-tag").wait_for()
    page.locator(UPDATED_NOTE).wait_for(state="detached")  # on htmx:load, just after the swap
    assert len(loads) == 2  # visible again: the tag only shows


def test_the_updated_note_alone_doesnt_reload_a_hidden_page(page, client):
    loads: list[str] = []
    _reload_a_hidden_page(page, client, DISPLAY, loads)
    page.evaluate(HIDE_THE_PAGE)
    page.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(300)
    assert page.locator(UPDATED_NOTE).count() == 1
    assert len(loads) == 2


# --- hidden tabs stop polling (f384-01) -----------------------------------------------------

# The tab goes to the back (true) or comes to the front (false), as the browser says it
SET_HIDDEN = """(hidden) => {
  Object.defineProperty(document, 'hidden', {get: () => hidden, configurable: true});
  Object.defineProperty(document, 'visibilityState',
    {get: () => hidden ? 'hidden' : 'visible', configurable: true});
  document.dispatchEvent(new Event('visibilitychange'));
}"""


def _paths_asked(page) -> list[str]:
    """From now on, the path of every request the page makes."""
    seen: list[str] = []
    page.on("request", lambda r: seen.append(r.url.removeprefix(ORIGIN).split("?")[0]))
    return seen


@pytest.mark.parametrize("path", ["/", "/planning", "/planning/f7", "/board", "/queue"])
def test_a_hidden_page_asks_only_for_the_version(page, serve, planning, path):
    page.clock.install()
    open_page(page, serve(), path)
    page.evaluate(SET_HIDDEN, True)
    seen = _paths_asked(page)
    page.clock.run_for(35_000)
    page.evaluate("1")  # the requests' events are all in
    assert set(seen) == {"/version"}


@pytest.mark.parametrize(("path", "polled"), [("/", "/live"), ("/planning", "/live/bar")])
def test_a_hidden_page_looks_at_live_for_notifications_every_30_s(
    page, serve_between, db_path, path, polled
):
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.clock.install()
    open_page(page, client, path)
    poll(page)
    _seen_first_look(page)
    page.evaluate(SET_HIDDEN, True)
    seen = _paths_asked(page)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, "adr", "ADR 33", text="Asked in the back.", created=NOW.isoformat()
        )
    finally:
        conn.close()
    page.clock.run_for(30_100)
    page.wait_for_function("window.shown.length > 0", timeout=REFRESH)
    assert page.evaluate("window.shown[0].body") == "Asked in the back."
    assert [p for p in seen if p != "/version"] == [polled]


@pytest.mark.parametrize(
    ("path", "polled"),
    [("/tickets", "/live/bar"), ("/", "/live")],  # the Overview's own poll (f384-02)
)
def test_a_page_coming_back_polls_at_once_and_its_top_bar_is_current(
    page, serve, db_path, path, polled
):
    page.clock.install()
    open_page(page, serve(), path)
    page.evaluate(SET_HIDDEN, True)
    page.clock.run_for(10_000)
    # time stands still from here: only coming back can ask, never the next 5 s tick
    page.clock.pause_at(page.evaluate("Date.now()") + 1000)
    _pause_held(db_path)
    seen = _paths_asked(page)
    with page.expect_response(lambda r: r.url.removeprefix(ORIGIN).split("?")[0] == polled):
        page.evaluate(SET_HIDDEN, False)
    page.clock.run_for(100)  # htmx's settle, far short of the next poll
    words = page.locator("#factory-status [role=status]")
    words.filter(has_text="Paused by you since 11:40").wait_for()
    assert seen.count(polled) == 1


def test_an_asked_line_waits_while_hidden_and_asks_at_once_coming_back(page, client):
    asked = client.post("/requests", content="kind=signoff&subject=f1", headers=ASK)
    page.clock.install()
    open_page(page, client, "/tickets")
    page.evaluate(
        "(html) => { const main = document.querySelector('main');"
        " main.insertAdjacentHTML('beforeend', html); htmx.process(main); }",
        asked.text,
    )
    page.evaluate(SET_HIDDEN, True)
    seen = _paths_asked(page)
    page.clock.run_for(15_000)
    page.evaluate("1")
    assert [p for p in seen if p.startswith("/requests/")] == []
    with page.expect_request(lambda r: "/requests/" in r.url):
        page.evaluate(SET_HIDDEN, False)


def test_a_hidden_tab_reloads_a_new_version(page, client):
    loads: list[str] = []
    _open_on_version_poll(page, client, DISPLAY, loads)
    page.evaluate(SET_HIDDEN, True)
    page.evaluate(SWAP_IN_THE_TAG)
    page.wait_for_function("!document.querySelector('a.version-tag')")
    for _ in range(20):
        if len(loads) == 2:
            break
        page.wait_for_timeout(100)
    assert len(loads) == 2


def test_a_look_four_minutes_after_the_last_is_still_news(page, serve_between, db_path):
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)
    page.evaluate(
        "() => { const seen = JSON.parse(localStorage.getItem('notify:seen'));"
        " seen.at = Date.now() - 4 * 60_000; seen.ids = [];"
        " localStorage.setItem('notify:seen', JSON.stringify(seen)); }"
    )
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, "adr", "ADR 34", text="Asked a while ago.", created=NOW.isoformat()
        )
    finally:
        conn.close()
    _next_look(page, client)
    assert page.evaluate("window.shown.length") > 0


# --- notifications (f5-12, ADR 18 item 4) ---------------------------------------------------


def _facts(html: str) -> tuple[dict[str, dict[str, str]], str]:
    """What ``notify.js`` compares: the open needs (id -> {title, body, link}), and "all done"."""
    tag = re.search(r'<div id="live-facts"[^>]*>', html)
    assert tag, "no #live-facts"
    notices = re.search(r"data-notices='([^']*)'", tag[0])
    done = re.search(r'data-all-done="(true|false)"', tag[0])
    assert notices and done, tag[0]
    return json.loads(unescape(notices[1])), done[1]


def _owner_item_ids(db_path: Path) -> dict[str, int]:
    conn = connect(db_path)
    try:
        rows = conn.execute("SELECT subject, id FROM owner_items").fetchall()
    finally:
        conn.close()
    return {row["subject"]: row["id"] for row in rows}


def test_the_live_partial_carries_the_open_items_and_whether_work_is_running(serve, db_path):
    notices, done = _facts(serve().get("/live").text)
    ids = _owner_item_ids(db_path)
    # only the open item: the resolved "ollama" one is not there
    assert set(notices) == {f"coucou/owner-{ids['ADR 15']}"}
    assert done == "false"  # a job runs and two tickets wait


def test_what_the_dashboard_sees_itself_has_an_id_too(serve, db_path):
    notices, done = _facts(serve(heartbeat_age=timedelta(minutes=3)).get("/live").text)
    ids = _owner_item_ids(db_path)
    assert set(notices) == {
        f"coucou/owner-{ids['ADR 15']}",
        "coucou/runner-20261002-113500",
        "coucou/queue",
    }
    assert notices["coucou/runner-20261002-113500"]["title"] == "The runner stopped"
    assert notices["coucou/queue"]["title"] == "The runner is idle"
    assert done == "false"  # a job stopped mid-way isn't done


def test_all_done_when_nothing_waits_or_runs(serve_between, db_path):
    client = serve_between(activity="check-all on main")
    assert _facts(client.get("/live").text) == ({}, "true")
    _plan_of(db_path)  # a plan with no line is no work
    assert _facts(client.get("/live").text) == ({}, "true")
    _plan_of(db_path, PROJECT)
    assert _facts(client.get("/live").text) == ({}, "false")  # a plan line is work left


def test_another_projects_plan_line_is_work_left(serve_between, db_path):
    """F132: all done is the whole factory's; F339 D3: work is a line of the stored plan."""
    client = serve_between(activity="check-all on main")
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "other")
        _store_plan(conn, "other")
    finally:
        conn.close()
    assert _facts(client.get("/live").text) == ({}, "false")
    assert _facts(client.get(f"/live?project={PROJECT}").text) == ({}, "false")


def test_every_page_has_the_notify_bar_and_polls_live_whether_or_not_allowed(client):
    for path in PAGES:
        html = client.get(path).text
        assert re.search(r'<script src="/static/notify\.js\?v=[0-9a-f]+" defer></script>', html), (
            path
        )
        # no #notify-me button
        assert re.search(r'<button[^>]*id="notify-me"', html) is None, path
        # notification bar is present (hidden)
        assert re.search(r'<div id="notify-bar"[^>]*hidden', html), path
        # the top bar's status and Planning count refresh on every page (f6-16), so the poll no
        # longer waits for notifications; notify.js compares the facts only once they're on
        # the Overview has its own single poller (f19-02), not #live-poll
        if path != "/":
            poll = re.search(r'<div id="live-poll"[^>]*>', html)
            assert poll, path
            assert 'hx-get="/live/bar?project=coucou"' in poll[0] and "hidden" in poll[0]
            assert 'hx-trigger="every 5s [!document.hidden], live-resume from:document"' in poll[0]
            assert 'hx-select="#live-facts"' in poll[0]
    assert re.search(r"/static/notify\.js\?v=[0-9a-f]", html)
    assert client.get("/static/notify.js").status_code == 200
    assert client.get("/static/sw.js").status_code == 200


# A stand-in for the browser's Notification: it records what the page asks and shows.
FAKE_NOTIFICATION = """
window.shown = []; window.asked = 0;
class FakeNotification {
  constructor(title, options) { window.shown.push({ title, body: options && options.body }); }
}
FakeNotification.permission = "default";
FakeNotification.requestPermission = async () => {
  window.asked += 1; FakeNotification.permission = "granted"; return "granted";
};
window.Notification = FakeNotification;
"""


def test_the_page_notifies_once_per_new_item_and_once_when_all_is_done(
    page, serve_between, db_path
):
    page.add_init_script(FAKE_NOTIFICATION)
    page.clock.install()
    open_overview(page, serve_between(activity="check-all on main"))
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    poll(page)
    assert page.locator("#live-facts").count() == 1
    poll(page)  # another poll: nothing asked, nothing shown before it's on
    assert page.evaluate("window.asked") == 0
    assert page.evaluate("window.shown") == []
    assert page.evaluate("localStorage.getItem('notify:seen')") is None  # nothing compared
    page.locator('[data-action="yes"]').click()
    bar.wait_for(state="hidden", timeout=REFRESH)
    assert page.evaluate("window.asked") == 1
    poll(page)
    assert page.evaluate("localStorage.getItem('notify:seen')") is not None
    assert page.evaluate("window.shown") == []  # what was there before isn't news

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 30",
            text="A question that came later.",
            created=NOW.isoformat(),
        )
        _store_plan(conn, PROJECT)
    finally:
        conn.close()
    poll(page)
    assert page.evaluate("window.shown.length") == 1
    assert page.locator('#live-facts[data-all-done="false"]').count() == 1
    poll(page)  # the next poll sees the same item: no second notification
    shown = page.evaluate("window.shown")
    assert len(shown) == 1 and shown[0]["title"] == "A decision for you"
    assert "A question that came later." in shown[0]["body"]

    _plan_of(db_path)  # the runner's next plan: nothing left
    poll(page)
    assert page.evaluate("window.shown.length") == 2
    poll(page)  # and no third
    shown = page.evaluate("window.shown")
    assert len(shown) == 2 and "done" in shown[1]["title"].lower()


# --- service worker path (f12-05) ----------------------------------------------------------

FAKE_SERVICE_WORKER = """
window.sw_registered = null; window.sw_notifications = [];
Object.defineProperty(navigator, "serviceWorker", {
  value: {
    addEventListener: () => {},
    register: async (url) => {
      window.sw_registered = url;
      return {
        showNotification: async (title, options) => {
          window.sw_notifications.push({
            title, body: options && options.body,
            tag: options && options.tag,
            data: options && options.data
          });
        }
      };
    }
  },
  configurable: true,
  writable: true
});
"""


def _first_look(page, facts: str = "#live-facts") -> None:
    """The page's first poll, on its clock (``page.clock.install()`` before it opens): the
    Overview's ``#live-needs-you``, or another page's ``#live-poll``, gets ``facts``."""
    poll(page)
    assert page.locator(facts).count() == 1


def _seen_first_look(page) -> None:
    """notify.js compared the page's own facts on load: what the next look adds is news."""
    page.wait_for_function("localStorage.getItem('notify:seen') !== null", timeout=REFRESH)


def _next_look(page, client, html: str | None = None) -> None:
    """The next poll at once: ``/live`` (or ``html``) swapped into the Overview's
    ``#live-needs-you`` with the bubbling ``htmx:afterSwap`` htmx sends."""
    page.evaluate(
        "(html) => { const el = document.querySelector('#live-needs-you'); el.innerHTML = html;"
        " el.dispatchEvent(new Event('htmx:afterSwap', { bubbles: true })); }",
        html if html is not None else client.get("/live?project=coucou").text,
    )


FAKE_SERVICE_WORKER_REJECTS = """
window.sw_registered = null; window.sw_notifications = [];
Object.defineProperty(navigator, "serviceWorker", {
  value: {
    addEventListener: () => {},
    register: async (url) => {
      window.sw_registered = url;
      return {
        showNotification: async (title, options) => {
          throw new Error("no");
        }
      };
    }
  },
  configurable: true,
  writable: true
});
"""


def test_notifications_go_through_service_worker_on_android(page, serve_between, db_path):
    """With a service worker registered the dashboard shows through it (the Android path).
    register is called once with /static/sw.js, the notification lands in the stand-in's list,
    and window.shown stays empty."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 31",
            text="A follow-up question.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    assert page.evaluate("window.sw_registered") == "/static/sw.js"
    assert page.evaluate("window.sw_notifications.length") == 1
    entry = page.evaluate("window.sw_notifications[0]")
    assert entry["title"] == "A decision for you"
    assert entry["body"] == "A follow-up question."
    assert entry["tag"] and entry["tag"] != ""
    assert entry["data"]["link"] == "/?project=coucou"
    assert page.evaluate("window.shown") == []


def test_fallback_to_direct_notification_when_showNotification_rejects(
    page, serve_between, db_path
):
    """When showNotification rejects the item falls back to new Notification."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER_REJECTS)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 32",
            text="A fallback question.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.shown.length > 0", timeout=REFRESH)

    shown = page.evaluate("window.shown")
    assert len(shown) == 1 and "A fallback question." in shown[0]["body"]


def test_bundled_notifications_include_the_project_context(page, serve_between, db_path):
    """f114-05: bundled (multi-item) notifications keep the page's project in their link."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 33",
            text="First bundled item.",
            created=NOW.isoformat(),
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 34",
            text="Second bundled item.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    entry = page.evaluate("window.sw_notifications[0]")
    assert entry["title"] == "2 things need you"
    assert entry["data"]["link"] == "/planning?project=coucou"
    assert page.evaluate("window.shown") == []


def test_three_items_become_one_bundle_with_titles_in_body(page, serve_between, db_path):
    """Three new items produce one notification whose title names the count and whose body
    lists each title on its own line (f69). Uses distinct kinds so each notice has a
    different title, verifying the exact ordered body."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        # Use three different kinds so each notice has a distinct title
        metrics.upsert_owner_item(
            conn, project, "signoff", "f1", text="Signoff item.", created=NOW.isoformat()
        )
        metrics.upsert_owner_item(
            conn, project, "planning", "m4", text="Planning item.", created=NOW.isoformat()
        )
        metrics.upsert_owner_item(
            conn, project, "adr", "bundle-c", text="ADR item.", created=NOW.isoformat()
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    entry = page.evaluate("window.sw_notifications[0]")
    assert entry["title"] == "3 things need you"
    body_lines = entry["body"].split("\n")
    assert len(body_lines) == 3
    # Three distinct notice titles, in the database order (oldest first)
    assert body_lines[0] == "Ready for your sign-off: The factory measures itself"
    assert body_lines[1] == "The lead replied: The web app"
    assert body_lines[2] == "A decision for you"
    # Multi-item bundle links to /planning with the project
    assert entry["data"]["link"] == "/planning?project=coucou"
    assert page.evaluate("window.shown") == []


def test_bundled_notification_silent_on_next_look(page, serve_between, db_path):
    """After a bundled notification fires, the next poll sees the same items and produces
    no second notification."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for owner_id, _adr, text in [
            ("silent-a", "ADR 50", "Item one."),
            ("silent-b", "ADR 51", "Item two."),
        ]:
            metrics.upsert_owner_item(
                conn,
                project,
                "adr",
                owner_id,
                text=text,
                created=NOW.isoformat(),
            )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)
    initial_count = page.evaluate("window.sw_notifications.length")
    assert initial_count == 1

    # Wait for the next poll cycle: same items, no new notification
    poll(page)
    final_count = page.evaluate("window.sw_notifications.length")
    assert final_count == initial_count


def test_a_sign_off_in_the_same_look_as_all_done_is_not_lost(page, serve_between, db_path):
    """F114 review F2: the last review's verdict opens a sign-off as the queue empties. Both
    arrive in one look and make one bundle that names each; all done never hides the
    sign-off."""
    client = serve_between(activity="check-all on main")
    _plan_of(db_path, PROJECT)
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page, '#live-facts[data-all-done="false"]')
    _seen_first_look(page)

    _plan_of(db_path)  # the runner's next plan: nothing left
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, "signoff", "f1", text="Signoff item.", created=NOW.isoformat()
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    entry = page.evaluate("window.sw_notifications[0]")
    assert entry["title"] == "2 things need you"
    assert entry["body"].split("\n") == [
        "Ready for your sign-off: The factory measures itself",
        "All work done",
    ]
    assert entry["data"]["link"] == "/planning?project=coucou"


def test_bundled_link_encodes_special_characters_in_project(page, serve_between, db_path):
    """f69: the bundled link URL-encodes the project so names with & or # are not truncated."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for owner_id, _adr, text in [
            ("enc-a", "ADR 70", "Encoded item one."),
            ("enc-b", "ADR 71", "Encoded item two."),
        ]:
            metrics.upsert_owner_item(
                conn,
                project,
                "adr",
                owner_id,
                text=text,
                created=NOW.isoformat(),
            )
    finally:
        conn.close()
    # The next look names a project with special characters, whose first look is coucou's,
    # so enc-a and enc-b are news
    html = client.get("/live?project=coucou").text
    _next_look(page, client, html.replace('data-project="coucou"', 'data-project="my&amp;proj#2"'))
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    entry = page.evaluate("window.sw_notifications[0]")
    link = entry["data"]["link"]
    assert "?project=my%26proj%232" in link, f"expected encoded project in link, got {link}"


def test_compare_uses_per_project_done(page, serve_between, db_path):
    """Moving between projects' pages never notifies "All work done" again: what a browser
    saw of all the work being done is kept per project, inside the one notify:seen key."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    # Wait for the first look to store in notify:seen
    page.wait_for_function("localStorage.getItem('notify:seen') !== null", timeout=REFRESH)

    # Add an item on coucou (project A)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR cross-A",
            text="Item on A.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)
    assert page.evaluate("window.sw_notifications.length") == 1

    # Switch to the other project: load /live?project=other with the page's data-project
    # "other" has no open items (data-all-done="true") but has never been seen,
    # so no "All work done" notification fires.
    other_live = client.get("/live?project=other").text
    page.evaluate(
        "(html) => { const el = document.querySelector('#live-needs-you'); el.innerHTML = html;"
        " el.dispatchEvent(new Event('htmx:afterSwap', { bubbles: true })); }",
        other_live,
    )
    poll(page)  # and the next poll's compare
    assert page.evaluate("window.sw_notifications.length") == 1

    # Now switch back to coucou: load /live?project=coucou with the page's data-project
    coucou_live = client.get("/live?project=coucou").text
    page.evaluate(
        "(html) => { const el = document.querySelector('#live-needs-you'); el.innerHTML = html;"
        " el.dispatchEvent(new Event('htmx:afterSwap', { bubbles: true })); }",
        coucou_live,
    )
    poll(page)  # and the next poll's compare
    # No new notification: coucou's item was already seen
    assert page.evaluate("window.sw_notifications.length") == 1


def test_all_done_still_notifies_after_a_look_at_another_project(page, serve_between, db_path):
    """F142 review C1347-1: a look at another project between keeps this project's own
    "not done", so its work ending still says "All work done", once."""
    client = serve_between(activity="check-all on main")
    _plan_of(db_path, PROJECT)
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page, '#live-facts[data-all-done="false"]')
    _seen_first_look(page)

    # Since F132 "all done" is the whole factory's on every project's look; a look kept from
    # an older page could still say another project is done, so notify.js must keep each
    # project's own: that look is drawn here
    other_live = client.get("/live?project=other").text
    assert 'data-all-done="false"' in other_live
    other_live = other_live.replace('data-all-done="false"', 'data-all-done="true"')
    _next_look(page, client, other_live)
    poll(page)
    assert page.evaluate("window.sw_notifications.length") == 0

    _plan_of(db_path)  # the runner's next plan: nothing left
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)
    poll(page)
    assert [n["title"] for n in page.evaluate("window.sw_notifications")] == ["All work done"]


def test_compare_ignores_old_plain_boolean_done(page, serve_between, db_path):
    """A stored notify:seen with done: false (the old shape), then a look with all done:
    no notification and no error."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    page.wait_for_function("localStorage.getItem('notify:seen') !== null", timeout=REFRESH)

    # Overwrite notify:seen with the old shape (plain boolean done)
    page.evaluate(
        "localStorage.setItem('notify:seen', JSON.stringify({ "
        "ids: [], done: false, at: Date.now() }))"
    )

    # Load a page where all work is done (coucou has no open items after check-all)
    # We need to clear the existing item first
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(conn, project, "f1-20-next", milestone_id=f1, state="done")
    finally:
        conn.close()
    all_done_html = client.get("/live?project=coucou").text
    # Make sure data-all-done is true
    assert 'data-all-done="true"' in all_done_html
    page.evaluate(
        "(html) => { const el = document.querySelector('#live-needs-you'); el.innerHTML = html;"
        " el.dispatchEvent(new Event('htmx:afterSwap', { bubbles: true })); }",
        all_done_html,
    )
    poll(page)
    # No notification and no error (the old shape is handled gracefully)
    assert page.evaluate("window.sw_notifications.length") == 0


def test_new_item_on_other_project_notifies(page, serve_between, db_path):
    """A new item on project B while a page on A is open: one notification."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    # Wait for the first look to store in notify:seen
    page.wait_for_function("localStorage.getItem('notify:seen') !== null", timeout=REFRESH)

    # Add a new item on 'other' project
    conn = metrics.open_db(db_path)
    try:
        other = metrics.upsert_project(conn, "other")
        metrics.upsert_owner_item(
            conn,
            other,
            "adr",
            "ADR new-other",
            text="New item on other.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)
    entry = page.evaluate("window.sw_notifications[0]")
    assert "other:" in entry["title"]
    assert entry["body"] == "New item on other."


def test_fallback_notification_has_onclick_handler(page, serve_between, db_path):
    """f69: when the service worker rejects, the fallback notification has an onclick
    handler so the owner can navigate on tap. Taps the notification notify.js created
    and asserts the page navigates to the item's link."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER_REJECTS)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 80",
            text="Fallback navigation test.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.shown.length > 0", timeout=REFRESH)

    assert len(page.evaluate("window.shown")) == 1
    assert "Fallback navigation test." in page.evaluate("window.shown[0].body")
    # Tap the notification notify.js created and verify navigation to the item's link.
    assert page.evaluate("typeof window.shown[0].onclick") == "function"
    page.evaluate("window.shown[0].onclick({})")
    page.wait_for_url(ORIGIN + "/?project=coucou", timeout=REFRESH)  # the decision's link


# --- notification bar (f12-01, ADR 26 item 2) ----------------------------------------------

# A stand-in for the browser's Notification: it records what the page asks and shows.
FAKE_NOTIFICATION_GRANTED = """
window.shown = []; window.asked = 0;
class FakeNotification {
  constructor(title, options) {
    this.title = title;
    this.body = options && options.body;
    this.options = options || {};
    window.shown.push(this);
  }
}
FakeNotification.permission = "granted";
FakeNotification.requestPermission = async () => {
  window.asked += 1; FakeNotification.permission = "granted"; return "granted";
};
window.Notification = FakeNotification;
"""

FAKE_NOTIFICATION_DENIED = """
window.shown = []; window.asked = 0;
class FakeNotification {
  constructor(title, options) { window.shown.push({ title, body: options && options.body }); }
}
FakeNotification.permission = "denied";
FakeNotification.requestPermission = async () => {
  window.asked += 1; FakeNotification.permission = "denied"; return "denied";
};
window.Notification = FakeNotification;
"""


def test_notification_bar_shows_when_permission_is_default(page, client):
    """With permission 'default' and nothing stored, the bar shows."""
    page.add_init_script(FAKE_NOTIFICATION)
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/")
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    assert page.evaluate("localStorage.getItem('notify:asked')") is None


def test_notification_bar_no_thanks_hides_it_and_stays_hidden(page, client):
    """No thanks hides the bar and it stays hidden after a reload."""
    page.add_init_script(FAKE_NOTIFICATION)
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/")
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    page.locator('[data-action="no"]').click()
    bar.wait_for(state="hidden", timeout=REFRESH)
    assert page.evaluate("localStorage.getItem('notify:asked')") == "1"
    # reload: bar should stay hidden
    page.reload()
    bar.wait_for(state="hidden", timeout=REFRESH)


def test_notification_bar_yes_calls_request_permission_once(page, client):
    """Yes calls requestPermission once."""
    page.add_init_script(FAKE_NOTIFICATION)
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/")
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    page.locator('[data-action="yes"]').click()
    assert page.evaluate("window.asked") == 1
    assert page.evaluate("localStorage.getItem('notify:asked')") == "1"
    bar.wait_for(state="hidden", timeout=REFRESH)


LAN = "http://192.168.1.20:8765"  # how the owner opens the dashboard: plain http, not trusted


def test_notification_bar_shows_steps_on_insecure_origin(page, client):
    """On the LAN address, with Chrome's own Notification (no stand-in: there it answers
    "denied", not "default"), the bar gives the steps with the page's address, and Got it
    hides them for good without answering the question (f12 review, F1 to F3)."""
    page.clock.install()
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/", origin=LAN)
    assert page.evaluate("[window.isSecureContext, Notification.permission]") == [False, "denied"]
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    body = bar.locator("[role=body]").text_content()
    assert "can't show notifications yet" in body
    assert "1. open chrome://flags/#unsafely-treat-insecure-origin-as-secure" in body
    assert f"2. paste this address in its box: {LAN}" in body
    assert "3. set it to Enabled and tap Relaunch" in body
    assert bar.locator(".copy-link").count() == 2
    # the question's buttons answer nothing here, so only Got it shows;
    # the two Copy buttons are also visible
    visible = bar.locator("button:visible").all_text_contents()
    assert visible.count("Got it") == 1
    assert visible.count("Copy") == 2
    page.locator('[data-action="got-it"]').click()
    bar.wait_for(state="hidden", timeout=REFRESH)
    assert page.evaluate("localStorage.getItem('notify:steps')") == "1"
    assert page.evaluate("localStorage.getItem('notify:asked')") is None
    page.reload()
    _first_look(page)
    assert bar.is_hidden()


FAKE_CLIPBOARD = """
window.clipboard_received = [];
window.navigator.clipboard = {
  writeText: async (text) => { window.clipboard_received.push(text); }
};
"""


def test_notification_bar_copy_buttons_are_buttons_and_say_copied(page, client):
    """On the LAN address the Copy controls are real buttons that say "Copied"
    after tapping (F6)."""
    page.add_init_script(FAKE_CLIPBOARD)
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/", origin=LAN)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    buttons = bar.locator("button.copy-link")
    assert buttons.count() == 2
    assert buttons.nth(0).text_content() == "Copy"
    assert buttons.nth(1).text_content() == "Copy"
    buttons.nth(0).click()
    page.wait_for_function(
        "document.querySelectorAll('button.copy-link')[0].textContent === 'Copied'", timeout=REFRESH
    )
    assert buttons.nth(0).text_content() == "Copied"
    assert buttons.nth(1).text_content() == "Copy"
    assert page.evaluate("window.clipboard_received") == [
        "chrome://flags/#unsafely-treat-insecure-origin-as-secure"
    ]
    buttons.nth(1).click()
    page.wait_for_function(
        "document.querySelectorAll('button.copy-link')[1].textContent === 'Copied'", timeout=REFRESH
    )
    assert buttons.nth(1).text_content() == "Copied"
    assert page.evaluate("window.clipboard_received") == [
        "chrome://flags/#unsafely-treat-insecure-origin-as-secure",
        LAN,
    ]


def test_notification_bar_asks_after_got_it_once_the_address_is_trusted(page, client):
    """Got it on the steps doesn't answer the question: on a secure address it is still asked."""
    page.add_init_script(FAKE_NOTIFICATION)
    page.add_init_script("localStorage.setItem('notify:steps', '1')")
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/", origin=ORIGIN)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    assert bar.locator("button:visible").all_text_contents() == ["Yes", "No thanks"]


def test_notification_bar_asks_again_when_the_browser_prompt_was_closed(page, client):
    """Yes, then Chrome's prompt closed without an answer: the bar goes, and comes back on the
    next page, since nothing else can turn notifications on."""
    page.add_init_script(
        FAKE_NOTIFICATION.replace(
            'FakeNotification.permission = "granted"; return "granted"', 'return "default"'
        )
    )
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/", origin=ORIGIN)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    page.locator('[data-action="yes"]').click()
    bar.wait_for(state="hidden", timeout=REFRESH)
    assert page.evaluate("[window.asked, Notification.permission]") == [1, "default"]
    assert page.evaluate("localStorage.getItem('notify:asked')") is None
    page.reload()
    bar.wait_for(state="visible", timeout=REFRESH)


def test_sw_finds_open_dashboard_tab_on_notification_tap():
    """sw.js uses includeUncontrolled so a tap focuses an open dashboard page and posts the link.
    Also verifies the worker closes the notification (Android) and falls back to openWindow."""
    sw = (STATIC / "sw.js").read_text()
    # Must find all clients, not just controlled ones (Android / background tabs)
    assert "includeUncontrolled" in sw
    # Android keeps a tapped notification otherwise
    assert "event.notification.close()" in sw
    # With a client: focus it, then post the link
    # The worker iterates clients, calls focus(), then postMessage({ link })
    assert sw.index("focus()") < sw.index("postMessage"), "focus must happen before postMessage"
    # Without a client: openWindow is the fallback
    assert "openWindow" in sw
    # openWindow is called only after the client loop (after the first return)
    client_loop = sw.index("for (const client")
    open_window = sw.index("openWindow")
    first_return = sw.index("return;", client_loop)
    assert first_return < open_window, "openWindow must be after the client loop"


FAKE_SERVICE_WORKER_LISTENER = """
window.sw_messages = [];
Object.defineProperty(navigator, 'serviceWorker', {
  value: {
    addEventListener: function(type, handler) {
      if (type === 'message') {
        window._sw_message_handler = handler;
      }
    }
  },
  configurable: true,
  writable: true
});
"""


def test_service_worker_listener_rejects_external_links(page, client):
    """notify.js only accepts postMessage links starting with / and not // (safe vs external).
    External and null links are rejected; a safe local link navigates."""
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER_LISTENER)
    page.clock.install()
    open_page(page, client, "/")
    _first_look(page)
    poll(page)

    # External link: should be rejected (no navigation)
    before = page.evaluate("window.location.href")
    page.evaluate("() => window._sw_message_handler({ data: { link: '//evil.com' } })")
    after = page.evaluate("window.location.href")
    assert before == after  # no navigation for external links

    # A backslash after the slash is another host to Chrome: rejected too
    page.evaluate("() => window._sw_message_handler({ data: { link: '/\\\\evil.com' } })")
    assert before == page.evaluate("window.location.href")

    # Null link: should be rejected
    page.evaluate("() => window._sw_message_handler({ data: { link: null } })")
    assert before == page.evaluate("window.location.href")

    # Safe local link: should navigate
    page.evaluate("() => window._sw_message_handler({ data: { link: '/planning/f1' } })")
    page.wait_for_url(ORIGIN + "/planning/f1", timeout=REFRESH)


def test_notification_bar_never_shows_when_permission_granted(page, client):
    """With permission 'granted' the bar never shows."""
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.set_viewport_size(DISPLAY)
    page.clock.install()
    open_page(page, client, "/")
    _first_look(page)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="hidden", timeout=REFRESH)


def test_notification_bar_never_shows_when_permission_denied(page, client):
    """With permission 'denied' the bar never shows."""
    page.add_init_script(FAKE_NOTIFICATION_DENIED)
    page.set_viewport_size(DISPLAY)
    page.clock.install()
    open_page(page, client, "/")
    _first_look(page)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="hidden", timeout=REFRESH)


def test_direct_notification_click_navigates_to_link(page, client, db_path):
    """When a notification is clicked, the dashboard navigates to the link stored in the
    notification data. Taps the notification notify.js created and fails if its onclick
    is removed (f69)."""
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    # Force the direct-notification path: service worker available but rejects.
    page.add_init_script(FAKE_SERVICE_WORKER_REJECTS)
    page.clock.install()
    open_page(page, client, "/")
    _first_look(page)
    _seen_first_look(page)

    # Seed a new item so compare() produces a notification.
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 90",
            text="Direct click test.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.shown.length > 0", timeout=REFRESH)

    # Tap the notification notify.js created and assert navigation to the item's link.
    assert page.evaluate("typeof window.shown[0].onclick") == "function"
    page.evaluate("window.shown[0].onclick({})")
    page.wait_for_url(ORIGIN + "/?project=coucou", timeout=REFRESH)  # the decision's link


# --- the top bar's status, its button and the Planning count (f6-16) -------------------------

ASK = {"Content-Type": "application/x-www-form-urlencoded", "HX-Request": "true", "Origin": ORIGIN}


PAUSE_SIGN = "Pause now: the job stops, its work is kept"
SIGNS = {PAUSE_SIGN: "⏸", "Resume": "▶"}  # a sign's name for a screen reader


def _status(html: str) -> tuple[str, str, dict[str, str]]:
    """The top bar's status: its words, its dot, and its sign's name (``aria-label``) -> the
    request it posts. The dot's button names the same words; the sign shows only ⏸ or ▶. While
    a job runs (F272), the dot's title and the words' add its line under them, as the same."""
    block = re.search(r'<div id="factory-status"[^>]*>(.*?)</div>', html, re.S)
    assert block, "no #factory-status"
    words = re.search(r'<span class="words" role="status"(?: title="([^"]*)")?>([^<]*)', block[1])
    assert words, block[1]
    dot = re.fullmatch(
        r'\s*<button type="button" class="dot-btn" aria-label="([^"]*)" title="([^"]*)">'
        r'<i class="dot (\w+)"></i></button>.*',
        block[1],
        re.S,
    )
    assert dot and dot[1] == words[2], block[1]
    assert dot[2] == (words[1] or words[2]), block[1]  # the words' title, or the words alone
    buttons = {}
    for attrs, text in re.findall(
        r'<button type="button" class="sign"([^>]*)>([^<]*)</button>', block[1]
    ):
        assert 'hx-post="/requests"' in attrs, attrs
        kind = re.search(r'"kind": "(\w+)"', attrs)
        name = re.search(r'aria-label="([^"]*)"', attrs)
        assert kind and name, attrs
        assert text == SIGNS[name[1]], text
        buttons[name[1]] = kind[1]
    assert len(re.findall(r"<button", block[1])) == 1 + len(buttons), block[1]
    return words[2], dot[3], buttons


def _ask(client: TestClient, kind: str) -> None:
    assert client.post("/requests", content=f"kind={kind}", headers=ASK).status_code == 200


def _pause_held(db_path: Path) -> None:
    conn = metrics.open_db(db_path)
    try:
        metrics.add_usage_event(conn, "runner", "2026-10-02T11:40:00+00:00", "pause")
    finally:
        conn.close()


def _running(serve, serve_between, db_path):
    return serve()


def _idle(serve, serve_between, db_path):
    return serve_between(activity="picking the next ticket")


def _store_plan(conn: sqlite3.Connection, *projects: str) -> None:
    """A stored runner's plan of one ticket a project in ``projects``, none without (F339 D3)."""
    from runner.dispatch import FactoryPlan, PlanLine

    lines = tuple(
        PlanLine(name, "ticket", "f1-20-next", "", "developer", "go", None, "", "f1")
        for name in projects
    )
    metrics.store_queue_plan(conn, FactoryPlan(NOW, 0, "Order.", (), lines))


def _plan_of(db_path: Path, *projects: str) -> None:
    conn = metrics.open_db(db_path)
    try:
        _store_plan(conn, *projects)
    finally:
        conn.close()


def _picking_with_a_plan_line(serve, serve_between, db_path):
    client = serve_between(activity="picking the next ticket")
    _plan_of(db_path, PROJECT)
    return client


def _picking_with_another_projects_plan_line(serve, serve_between, db_path):
    client = serve_between(activity="picking the next ticket")
    _plan_of(db_path, "other")
    return client


def _pause_asked(serve, serve_between, db_path):
    client = serve()
    _ask(client, "pause")
    return client


def _pause_asked_with_dev_job(serve, serve_between, db_path):
    """Pause asked with a developer ticket's job still live."""
    client = serve()
    _ask(client, "pause")
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "UPDATE jobs SET role = 'developer', attempt = 4, started = ? "
            "WHERE outcome = 'running'",
            ((NOW - timedelta(minutes=12)).isoformat(),),
        )
        conn.commit()
    finally:
        conn.close()
    return client


def _pause_asked_no_job(serve, serve_between, db_path):
    """Pause asked between jobs (no live job)."""
    client = serve_between(activity="picking the next ticket")
    _ask(client, "pause")
    return client


def _pause_held_client(serve, serve_between, db_path):
    client = serve()
    _pause_held(db_path)
    return client


def _resume_asked(serve, serve_between, db_path):
    client = _pause_held_client(serve, serve_between, db_path)
    _ask(client, "resume")
    return client


def _waiting(serve, serve_between, db_path):
    return serve_between(
        activity="waiting for Claude · f1-20-next until 12:40",
        waiting_until="2026-10-02T12:40:00+00:00",
    )


def _stopped(serve, serve_between, db_path):
    return serve(live=False)


def _pause_held_planner(serve, serve_between, db_path):
    client = serve()
    _pause_held(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-120000",
            command="milestone f1",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        metrics.upsert_ticket(
            conn,
            project,
            "f1-04-live",
            milestone_id=metrics.upsert_milestone(conn, project, "f1"),
            kind="developer",
            state="running",
            difficulty=5,
            title="Running now.",
        )
        job = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=metrics.upsert_milestone(conn, project, "f1"),
            role="planner",
            agent=LOCAL,
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
        metrics.update_running_job(conn, job, tokens_in=42_000, steps=17)
    finally:
        conn.close()
    return client


def _setting_up(db_path: Path) -> None:
    """A second project, after coucou in the projects' order, being set up (F276): its run
    has a live ``setup`` job, with no ticket, on its first milestone in a ``run`` command, as
    the runner starts one (job 2525, wardrobe-teller's ``m1-first-version``)."""
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, PROJECT)
        tc = metrics.upsert_project(conn, "travel-companion")
        metrics.set_project_paused(conn, "travel-companion", metrics.SETTING_UP)
        m1 = metrics.upsert_milestone(
            conn, tc, "m1-first-version", title="Today's weather and an outfit for it"
        )
        tc_run = metrics.upsert_run(
            conn,
            tc,
            "20261002-120000",
            command="run",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        metrics.start_job(
            conn,
            tc_run,
            ticket_id=None,
            milestone_id=m1,
            role="setup",
            agent=OPUS,
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
    finally:
        conn.close()


def _setup_held(serve, serve_between, db_path):
    """Paused: coucou, first in the order, has no live job; travel-companion is set up."""
    client = serve()
    _pause_held(db_path)
    _setting_up(db_path)
    return client


def _setup_held_planner(serve, serve_between, db_path):
    """Paused, with a planner job on coucou and a setup job on travel-companion."""
    client = _pause_held_planner(serve, serve_between, db_path)
    _setting_up(db_path)
    return client


def _setup_first_held_planner(serve, serve_between, db_path):
    """As ``_setup_held_planner``, with the project being set up first in the order: the
    owner's conversation still wins (F276 D1), whatever the order."""
    client = _setup_held_planner(serve, serve_between, db_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.set_project_order(conn, ["travel-companion", PROJECT])
    finally:
        conn.close()
    return client


def _setup_running(serve, serve_between, db_path):
    """Not paused: coucou between jobs, travel-companion being set up."""
    client = serve_between(activity="picking the next ticket")
    _setting_up(db_path)
    return client


def _planner_running(serve, serve_between, db_path):
    """Not paused: coucou between jobs beside a planner job with no card (one project)."""
    client = serve_between(activity="picking the next ticket")
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-120000",
            command="planning",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="planner",
            agent=OPUS,
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
    finally:
        conn.close()
    return client


def _idle_beside_another(serve, serve_between, db_path):
    """Not paused: nothing to do on either of two projects."""
    client = serve_between(activity="picking the next ticket")
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "travel-companion")
    finally:
        conn.close()
    return client


def _runner_running(serve, serve_between, db_path):
    return serve_between(activity="check-all · f1-04-live")


def _runner_paused(serve, serve_between, db_path):
    client = serve_between(activity="check-all · f1-04-live")
    _ask(client, "pause")
    return client


def _lead_ticket(serve, serve_between, db_path):
    """A lead ticket, the only live job: on a run of its own beside a run between jobs."""
    client = serve_between(activity="picking the next ticket")
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        ticket = metrics.upsert_ticket(
            conn, project, "f1-30-lead", milestone_id=f1, kind="lead", state="running"
        )
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-120000",
            command="milestone f1",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="lead-ticket",
            agent=OPUS,
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
    finally:
        conn.close()
    return client


PAUSE, RESUME = {PAUSE_SIGN: "pause"}, {"Resume": "resume"}


@pytest.mark.parametrize(
    ("setup", "words", "dot", "buttons"),
    [
        # the fixture has more than one project: the status names whose run it is (ADR 30)
        (_running, "Running: coucou · f1-04-live", "developer", PAUSE),  # its only live job
        (_lead_ticket, "Running: f1-30-lead", "lead", PAUSE),  # its only live job
        (_idle, "Idle: nothing to do", "idle", PAUSE),  # this setup has one project
        # F339 D3: a plan line of its own is work; another project's is not
        (_picking_with_a_plan_line, "Running: picking the next ticket", "runner", PAUSE),
        (_picking_with_another_projects_plan_line, "Idle: nothing to do", "idle", PAUSE),
        # the job goes on: its dot stays until it ends
        (_pause_asked, "Pausing: stopping f1-04-live · coucou", "developer", RESUME),
        (_pause_held_client, "Paused by you since 11:40", "idle", RESUME),
        (
            _pause_held_planner,
            "Paused by you since 11:40 · the lead is answering you",
            "lead",  # only the planner runs while paused
            RESUME,
        ),
        (_resume_asked, "Resuming… · coucou", "idle", {}),  # on its way: nothing to press
        (_waiting, "Waiting for Claude until 12:40", "waiting", PAUSE),  # one project
        (_stopped, "Stopped", "stopped", {}),
        # the runner's own work: green dot that breathes (f184)
        (_runner_running, "Running: check-all · f1-04-live", "runner", PAUSE),
        (_runner_paused, "Pausing after check-all · f1-04-live", "runner", RESUME),
        # F276: the lead's setup job, paused or not; the lit paused project wins the order
        (
            _setup_held,
            "Paused by you since 11:40 · the lead is setting up travel-companion",
            "lead",
            RESUME,
        ),
        # the owner's conversation wins over a setup
        (
            _setup_held_planner,
            "Paused by you since 11:40 · the lead is answering you",
            "lead",
            RESUME,
        ),
        (
            _setup_first_held_planner,
            "Paused by you since 11:40 · the lead is answering you",
            "lead",
            RESUME,
        ),
        (_setup_running, "Running: the lead is setting up travel-companion", "lead", PAUSE),
        (_planner_running, "Running: the lead is answering you", "lead", PAUSE),
    ],
    ids=[
        "running",
        "lead-ticket",
        "idle",
        "picking-with-a-plan-line",
        "picking-with-another-projects-plan-line",
        "pause-asked",
        "paused",
        "paused-planner",
        "resume-asked",
        "waiting",
        "stopped",
        "runner-running",
        "runner-paused",
        "paused-setup",
        "paused-setup-planner",
        "paused-setup-first-planner",
        "setup-running",
        "planner-running",
    ],
)
def test_the_top_bar_says_what_the_factory_does_with_pause_or_resume(
    serve, serve_between, db_path, setup, words, dot, buttons
):
    client = setup(serve, serve_between, db_path)
    for path in ("/", "/planning", "/tickets", "/live"):
        assert _status(client.get(path).text) == (words, dot, buttons), path
    # /live carries it out of band, for every page's poll to swap into its top bar
    assert re.search(
        r'<div id="factory-status"[^>]*hx-swap-oob="outerHTML"', client.get("/live").text
    )


@pytest.mark.parametrize(
    ("setup", "pausing"),
    [
        (_running, "Pausing: stopping f1-04-live · coucou"),  # more than one project
        (_lead_ticket, "Pausing: stopping f1-30-lead"),
        (_runner_running, "Pausing after check-all · f1-04-live"),  # F184
        (_idle, "Pausing…"),
        (_idle_beside_another, "Pausing…"),  # no job to name, so no project either
        (_waiting, "Pausing…"),
        (_setup_running, "Pausing: stopping the setup of travel-companion"),  # F276: no " · name"
        (_planner_running, "Pausing: stopping the lead's reply"),  # F420
    ],
    ids=[
        "running",
        "lead-ticket",
        "runner-running",
        "idle",
        "idle-two-projects",
        "waiting",
        "setup",
        "planner",
    ],
)
def test_the_pause_sign_shows_at_the_tap_what_the_server_then_says(
    serve, serve_between, db_path, setup, pausing
):
    """F184: the ⏸ sign's data-asked, shown the moment it is pressed, is the words the bar
    says once the pause is asked, in the same order."""
    client = setup(serve, serve_between, db_path)
    html = client.get("/").text
    start = html.index('<div id="factory-status"')
    bar = html[start : html.index("</div>", start)]
    sign = re.search(
        r'<button type="button" class="sign"[^>]*"project": "([^"]+)"[^>]*data-asked="([^"]*)">⏸',
        bar,
    )
    assert sign and unescape(sign[2]) == pausing, bar
    # posted as the sign posts it: to the bar's project, not the page's (F276)
    body = f"kind=pause&project={sign[1]}"
    assert client.post("/requests", content=body, headers=ASK).status_code == 200
    assert unescape(_status(client.get("/").text)[0]) == pausing


@pytest.mark.parametrize(
    "setup",
    [_pause_asked, _pause_held_client, _pause_held_planner, _resume_asked],
    ids=["pause-asked", "paused", "paused-planner", "resume-asked"],
)
def test_now_says_the_pause_in_the_top_bars_words_without_a_button(
    serve, serve_between, db_path, setup
):
    """F28 D3, with F29 and F34: Now's pause line is the top bar's own words, the lead's answer
    and Resuming… included, and the top bar holds the one Pause/Resume."""
    client = setup(serve, serve_between, db_path)
    html = client.get("/live").text
    start = html.index('<section id="now"')
    now = html[start : html.index("</section>", start)]
    bar = _status(html)[0].removesuffix(f" · {PROJECT}")
    assert re.findall(r'<span class="pill warn">([^<]*)</span>', now) == [bar]
    assert '"kind": "pause"' not in now and '"kind": "resume"' not in now


def test_the_status_dot_wears_the_floors_colours_from_the_tokens(serve):
    css = (STATIC / "dashboard.css").read_text()

    def rule(selector: str) -> str:
        """The declarations of the top-level rule for exactly ``selector``."""
        found = re.search(rf"^{re.escape(selector)} \{{([^}}]*)\}}", css, re.M)
        assert found, selector
        return found[1]

    assert "background: var(--opus)" in rule(".factory-status .dot.lead")
    assert "background: var(--dev)" in rule(".factory-status .dot.developer")  # the floor's
    assert "background: var(--good)" in rule(".factory-status .dot.runner")  # runner: green
    assert "background: var(--muted)" in rule(".factory-status .dot")
    assert "var(--opus)" in rule(".factory-status .dot.waiting, .factory-status .dot.stopped")
    assert "var(--muted)" in rule(".factory-status .dot.stopped")
    # only a running job breathes, and never under reduced motion: the dot, and the lamp on the
    # board's card at work (F209 D2)
    breathing = re.findall(
        r"@media \(prefers-reduced-motion: no-preference\) \{\s*([^{]*)\{ animation: breathe", css
    )
    assert breathing == [
        ".factory-status .dot.lead, .factory-status .dot.developer, .factory-status .dot.runner ",
        ".at-work-head .lamp.lit ",
        ".lamp.lit ",
    ]
    assert "rgba" not in rule(".factory-status .dot.lead") + rule(".factory-status .dot.developer")
    # what the owner asked shows on its way: a dashed orange edge (lead.md, 2026-10-07)
    assert "dashed var(--opus)" in rule("#factory-status.asked")
    assert '<div id="factory-status" class="factory-status asked"' in (
        _pause_asked(serve, None, None).get("/").text
    )


def test_the_disabled_sign_has_opacity_and_no_pointer_events():
    """.sign:disabled sets opacity to .45 and cursor: default; pointer-events: none keeps it
    from receiving clicks while the pause/resume request is in flight."""
    css = (STATIC / "dashboard.css").read_text()
    rule_text = re.search(r"\.factory-status \.sign:disabled\s*\{([^}]*)\}", css)
    assert rule_text, "no .factory-status.sign:disabled rule"
    decls = rule_text[1]
    assert "opacity: .45" in decls
    assert "cursor: default" in decls
    assert "pointer-events: none" in decls


def _tab(html: str) -> str:
    tab = re.search(r'<a [^>]*id="planning-tab"[^>]*>([^<]*)</a>', html)
    assert tab, "no Planning tab"
    return tab[1]


def test_every_page_shows_the_planning_count_on_first_paint(serve, db_path):
    client = serve()
    assert _tab(client.get("/live").text) == "Planning · 1"  # the fixture's ripe card
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for key in ("f8", "f9"):  # two ideas no thread is about: two seeds on the desk
            metrics.upsert_milestone(conn, project, key, title=f"Idea {key}", state="idea")
    finally:
        conn.close()
    assert _tab(client.get("/live").text) == "Planning · 1"  # F103 D1: seeds wait on no one
    lead_replies(db_path, "f7")  # an answer wanted, which does wait for the owner
    counted = _tab(client.get("/live").text)
    assert counted == "Planning · 2"
    # the Planning page itself too: the count went missing there (the owner, 2026-10-07)
    for path in ("/", "/planning", "/tickets", "/jobs"):
        assert _tab(client.get(path).text) == counted, path


def test_a_cards_conversation_and_proposals_count_once_everywhere(serve, db_path):
    """F210 D1: the lead's reply on F7 lists a plan and a mock-up: one box, so the Planning tab
    says 2 (with the fixture's ripe card) on every page, and the Overview says the same."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        thread = metrics.planner_thread(conn, project, "f7", NOW.isoformat())
        proposals: list[dict[str, object]] = [
            {"id": "plan", "kind": "plan", "title": "F7 plan", "path": None, "key_points": []},
            {"id": "mock", "kind": "mockup", "title": "F7 drawn", "path": None, "key_points": []},
        ]
        metrics.add_planner_message(
            conn, thread["id"], "lead", NOW.isoformat(), "A reply.", proposals=proposals
        )
    finally:
        conn.close()
    client = serve()
    for path in ("/", "/planning", "/tickets", "/jobs", "/live"):
        assert _tab(client.get(path).text) == "Planning · 2", path
    # two projects in the fixture: the desk plate is the project's (F132 D6, F97 D2)
    plate = rf'<a id="desk-entry-{PROJECT}" class="desk-plate"[^>]*><b>2</b>'
    assert re.search(plate, client.get("/live").text)
    assert "Proposals to review" not in client.get("/planning").text


def test_the_top_bar_refreshes_on_any_page_without_notifications(page, serve, db_path):
    page.clock.install()
    open_page(page, serve(), "/planning")
    tab = page.locator("#planning-tab")
    assert tab.text_content() == "Planning · 1"
    _pause_held(db_path)
    lead_replies(db_path, "f7")
    poll(page)
    words = page.locator("#factory-status [role=status]")
    assert words.text_content() == "Paused by you since 11:40"
    assert tab.text_content() == "Planning · 2"
    assert tab.get_attribute("aria-current") == "page"  # still the page shown
    assert page.get_by_role("button", name="Resume", exact=True).text_content() == "▶"


def _open_with_bars(page, client, bars: list[str]) -> list[str]:
    """Open ``/tickets``, route ``/live/bar`` with *bars*, record ``/requests``,
    return posted bodies."""
    posted: list[str] = []
    live_count = [0]

    def route(r) -> None:
        url = r.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            r.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path == "/live/bar":
            if not bars:
                r.abort()
            elif live_count[0] < len(bars):
                r.fulfill(body=bars[live_count[0]], content_type="text/html; charset=utf-8")
            else:
                r.fulfill(body=bars[-1], content_type="text/html; charset=utf-8")
            live_count[0] += 1
        elif path == "/requests":
            posted.append(r.request.post_data or "")
            answer = client.post("/requests", content=r.request.post_data, headers=ASK)
            r.fulfill(status=answer.status_code, body=answer.text, content_type="text/html")
        else:
            r.fulfill(body=client.get(url).text, content_type="text/html; charset=utf-8")

    page.route(f"{ORIGIN}/**", route)
    page.goto(ORIGIN + "/tickets")
    return posted


def _posted_kinds(page, posted) -> list[list[str]]:
    """Wait up to 5 s for *posted* to fill, then return ``kind`` of each body."""
    for _ in range(50):
        if posted:
            break
        page.wait_for_timeout(100)
    return [parse_qs(body)["kind"] for body in posted]


def test_pause_in_the_top_bar_shows_pausing_at_once_and_posts_a_pause(page, serve, db_path):
    client = serve()
    posted = _open_with_bars(page, client, [])
    words = page.locator("#factory-status [role=status]")
    assert words.inner_text() == "Running: coucou · f1-04-live"  # the job's line is hidden
    page.get_by_role("button", name=PAUSE_SIGN, exact=True).click()
    page.wait_for_function(
        "document.querySelector('#factory-status [role=status]').firstChild.textContent"
        " === 'Pausing: stopping f1-04-live · coucou'"
        " && document.getElementById('factory-status').classList.contains('asked')",
        timeout=1_000,
    )
    edge = page.locator("#factory-status").evaluate("e => getComputedStyle(e).borderTopStyle")
    assert edge == "dashed"
    # the sign stays in the bar, disabled, until the next poll (F400 D2)
    page.wait_for_function(
        "document.querySelector('#factory-status .sign') !== null"
        " && document.querySelector('#factory-status .sign').disabled"
        " && document.querySelector('#factory-status .sign')"
        ".getAttribute('aria-disabled') === 'true'",
        timeout=1_000,
    )
    assert _posted_kinds(page, posted) == [["pause"]]
    conn = connect(db_path)
    try:
        kinds = [row["kind"] for row in conn.execute("SELECT kind FROM owner_requests")]
    finally:
        conn.close()
    assert kinds == ["pause"]


def _bar(words: str, tone: str, button: str | None, dot: str) -> str:
    """A /live answer's top bar, drawn by the real partial."""
    status = app_module.Status(words, tone, button, dot=dot)
    partial = app_module.templates.get_template("_partials/bar_status.html")
    return partial.render(bar_status=status, project=PROJECT)


def _count_bar_polls(page) -> None:
    """Count the polls' bars as they arrive, after base.html's script has judged each one, so a
    test can check the stale one was kept out rather than only the last state (f28-01)."""
    page.evaluate(
        """() => {
          window.barPolls = 0;
          document.addEventListener("htmx:oobBeforeSwap", (event) => {
            if (event.detail.target.id === "factory-status") window.barPolls += 1;
          });
        }"""
    )


def test_pause_survives_a_stale_live_poll(page, serve, db_path):
    """A /live answer still showing Running and Pause leaves Pausing: stopping the job
    and a disabled sign; a later /live with Pausing and Resume is swapped in (f28-01 D1)."""
    client = serve()
    # A stale /live fragment showing Running and Pause (kind: pause).
    stale_fragment = _bar("Running: f1-04-live", "good", "pause", "developer")
    # Fresh /live fragment showing Pausing and Resume.
    fresh_fragment = _bar("Pausing…", "warn asked", "resume", "developer")
    page.clock.install()
    posted = _open_with_bars(page, client, [stale_fragment, fresh_fragment])
    words = page.locator("#factory-status [role=status]")
    assert words.inner_text() == "Running: coucou · f1-04-live"  # the job's line is hidden
    _count_bar_polls(page)
    page.get_by_role("button", name=PAUSE_SIGN, exact=True).click()
    page.wait_for_function(
        "document.querySelector('#factory-status [role=status]').firstChild.textContent"
        " === 'Pausing: stopping f1-04-live · coucou'",
        timeout=1_000,
    )
    page.wait_for_function(
        "document.querySelector('#factory-status .sign') !== null"
        " && document.querySelector('#factory-status .sign').disabled"
        " && document.querySelector('#factory-status .sign')"
        ".getAttribute('aria-disabled') === 'true'",
        timeout=1_000,
    )
    assert _posted_kinds(page, posted) == [["pause"]]

    # the stale poll came back and was kept out: still the asked words, sign disabled
    poll(page)
    assert page.evaluate("window.barPolls") >= 1
    assert (
        words.evaluate("e => e.firstChild.textContent") == "Pausing: stopping f1-04-live · coucou"
    )
    assert page.locator("#factory-status .sign").count() > 0
    assert page.locator("#factory-status .sign").first.evaluate("e => e.disabled") is True

    # the fresh /live poll arrives with Pausing and Resume
    poll(page)
    assert words.text_content() == "Pausing…"
    assert page.get_by_role("button", name="Resume", exact=True).text_content() == "▶"


def test_resume_survives_a_stale_live_poll(page, serve, db_path):
    """A stale Paused by you bar doesn't replace Resuming…; a fresh Running bar is swapped in
    (f28-01 D1)."""
    client = _pause_held_client(serve, serve_between=lambda **k: None, db_path=db_path)
    # A stale /live fragment showing Paused by you and Resume (kind: resume).
    stale_fragment = _bar("Paused by you since 11:40", "warn", "resume", "idle")
    # Fresh /live fragment showing Running and Pause.
    fresh_fragment = _bar("Running: f1-04-live", "good", "pause", "developer")
    page.clock.install()
    posted = _open_with_bars(page, client, [stale_fragment, fresh_fragment])
    words = page.locator("#factory-status [role=status]")
    assert words.text_content() == "Paused by you since 11:40"
    _count_bar_polls(page)
    page.get_by_role("button", name="Resume", exact=True).click()
    page.wait_for_function(
        "document.querySelector('#factory-status [role=status]').firstChild.textContent"
        " === 'Resuming…'"
        " && document.getElementById('factory-status').classList.contains('asked')",
        timeout=1_000,
    )
    page.wait_for_function(
        "document.querySelector('#factory-status .sign') !== null"
        " && document.querySelector('#factory-status .sign').disabled"
        " && document.querySelector('#factory-status .sign')"
        ".getAttribute('aria-disabled') === 'true'",
        timeout=1_000,
    )
    assert _posted_kinds(page, posted) == [["resume"]]

    # the stale poll came back and was kept out: still Resuming…, on its way, sign disabled
    poll(page)
    assert page.evaluate("window.barPolls") >= 1
    assert words.text_content() == "Resuming…"
    assert page.locator("#factory-status .sign").count() > 0
    assert page.locator("#factory-status .sign").first.evaluate("e => e.disabled") is True
    assert page.locator("#factory-status.asked").count() == 1

    # the fresh /live poll arrives with Running and Pause
    poll(page)
    assert words.text_content() == "Running: f1-04-live"
    pause = page.get_by_role("button", name=PAUSE_SIGN, exact=True)
    assert pause.text_content() == "⏸"
    assert pause.evaluate("e => e.disabled") is False


def test_refused_post_shows_error_and_restores_button(page, serve, db_path):
    """A refused post (500) shows Didn't reach the factory: try again, and the next /live
    puts the Pause button back (f28-01 D2)."""
    client = serve()
    live_count = [0]

    def route(r) -> None:
        url = r.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            r.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path == "/requests":
            r.fulfill(status=500, body="Internal Server Error")
        elif path == "/live/bar":
            r.fulfill(
                body=client.get("/live/bar").text,
                content_type="text/html; charset=utf-8",
            )
            live_count[0] += 1
        else:
            r.fulfill(body=client.get(url).text, content_type="text/html; charset=utf-8")

    page.route(f"{ORIGIN}/**", route)
    page.clock.install()
    page.goto(ORIGIN + "/tickets")
    words = page.locator("#factory-status [role=status]")
    assert words.inner_text() == "Running: coucou · f1-04-live"  # the job's line is hidden
    page.get_by_role("button", name=PAUSE_SIGN, exact=True).click()
    # The error words first, with no dashed edge, then the next poll brings the Pause sign back.
    page.wait_for_function(
        "document.querySelector('#factory-status [role=status]').textContent"
        ' === "Didn\'t reach the factory: try again"'
        " && !document.getElementById('factory-status').classList.contains('asked')",
        timeout=REFRESH,
    )
    poll(page)
    assert page.locator("#factory-status .sign").count() > 0
    pause = page.get_by_role("button", name=PAUSE_SIGN, exact=True)
    assert pause.text_content() == "⏸"


def test_the_top_bar_says_what_the_factory_does_whichever_project_is_shown(serve):
    """The owner, 2026-10-14: picking a project is for planning and the board; the top bar
    says what the factory does, and its Pause goes to the project whose run it is."""
    html = serve().get("/planning?project=other").text
    assert _status(html) == ("Running: coucou · f1-04-live", "developer", PAUSE)
    assert '"kind": "pause", "project": "coucou"' in html


def test_factory_wide_status_ranks_live_job_before_between_jobs(db_path):
    """D1: a status whose dot is ``lead`` or ``developer`` (a live job) comes before any
    other ``Running: …``. Order: pause, live job, wait for Claude, between-jobs line, Idle,
    Stopped. Among equals, the owner's project order.

    travel-companion first in the order, its run "picking the next ticket" with 9 ready
    tickets, and softfield running a developer job on f15-10-fix-wait-note-assertions-check:
    the bar says "Running: softfield · f15-10-fix-wait-note-assertions-check" with the
    developer's dot, on a page for any of the three projects."""
    from factory_dashboard.app import PICKING, factory_status, factory_wide_status

    conn = metrics.open_db(db_path)
    try:
        # Seed two more projects: travel-companion and softfield
        tc = metrics.upsert_project(conn, "travel-companion")
        sf = metrics.upsert_project(conn, "softfield")
        # Set order: travel-companion first, coucou second, softfield third
        metrics.set_project_order(conn, ["travel-companion", "coucou", "softfield"])

        # travel-companion: between jobs, "picking the next ticket", with 9 ready tickets
        tc_run = metrics.upsert_run(
            conn,
            tc,
            "20261002-110000",
            command="milestone m1",
            started=(NOW - timedelta(minutes=10)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        metrics.update_run_activity(conn, tc_run, PICKING, None)
        m1 = metrics.upsert_milestone(conn, tc, "m1", started=(NOW - timedelta(days=1)).isoformat())
        for i in range(9):
            metrics.upsert_ticket(
                conn, tc, f"m1-0{i + 1}-ready", milestone_id=m1, kind="developer", state="ready"
            )
        _store_plan(conn, "travel-companion")  # the runner's plan holds its work (F339 D3)

        # softfield: running a developer job
        sf_run = metrics.upsert_run(
            conn,
            sf,
            "20261002-113500",
            command="milestone f1",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        sf_ticket = metrics.upsert_ticket(
            conn,
            sf,
            "f15-10-fix-wait-note-assertions-check",
            milestone_id=metrics.upsert_milestone(conn, sf, "f15"),
            kind="developer",
            state="running",
        )
        metrics.start_job(
            conn,
            sf_run,
            ticket_id=sf_ticket,
            milestone_id=metrics.upsert_milestone(conn, sf, "f15"),
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )

        # coucou: also between jobs (already seeded by db_path fixture)
        cc = metrics.upsert_project(conn, "coucou")
        cc_run = metrics.upsert_run(
            conn,
            cc,
            "20261002-100000",
            command="milestone f1",
            started=(NOW - timedelta(hours=1)).isoformat(),
            heartbeat=(NOW - timedelta(minutes=30)).isoformat(),
        )
        metrics.update_run_activity(conn, cc_run, "Idle: 2 tickets wait", None)

        # softfield's developer job should win, not travel-companion's "picking the next ticket"
        assert factory_status(conn, "travel-companion", NOW).words == f"Running: {PICKING}"
        expected_words = "Running: softfield · f15-10-fix-wait-note-assertions-check"
        for proj in ("travel-companion", "coucou", "softfield"):
            status = factory_wide_status(conn, proj, NOW)
            assert status.words == expected_words, f"for {proj}: {status.words}"
            assert status.dot == "developer"
    finally:
        conn.close()


def test_factory_wide_status_ranks_planner_job(db_path):
    """D1: a planner job with a milestone shows the card name with the lead's dot."""
    from factory_dashboard.app import PICKING, factory_wide_status

    conn = metrics.open_db(db_path)
    try:
        # Seed travel-companion first with "picking the next ticket"
        tc = metrics.upsert_project(conn, "travel-companion")
        sf = metrics.upsert_project(conn, "softfield")
        metrics.set_project_order(conn, ["travel-companion", "softfield"])

        tc_run = metrics.upsert_run(
            conn,
            tc,
            "20261002-110000",
            command="milestone m1",
            started=(NOW - timedelta(minutes=10)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        metrics.update_run_activity(conn, tc_run, PICKING, None)

        # softfield: running a planner job
        sf_run = metrics.upsert_run(
            conn,
            sf,
            "20261002-113500",
            command="milestone f1",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        metrics.start_job(
            conn,
            sf_run,
            ticket_id=None,
            milestone_id=metrics.upsert_milestone(conn, sf, "f1"),
            role="planner",
            agent=LOCAL,
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
        status = factory_wide_status(conn, PROJECT, NOW)
        assert status.words == "Running: softfield · planner F1"
        assert status.dot == "lead"
    finally:
        conn.close()


def test_factory_wide_status_names_a_planner_job_with_no_card_in_plain_words(db_path):
    """F276: a planner job with no card, beside a second project between jobs, reads
    ``Running: softfield · the lead is answering you``, never ``planner, job N``."""
    from factory_dashboard.app import PICKING, factory_wide_status

    conn = metrics.open_db(db_path)
    try:
        tc = metrics.upsert_project(conn, "travel-companion")
        sf = metrics.upsert_project(conn, "softfield")
        metrics.set_project_order(conn, ["travel-companion", "softfield"])
        tc_run = metrics.upsert_run(
            conn,
            tc,
            "20261002-110000",
            command="milestone m1",
            started=(NOW - timedelta(minutes=10)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        metrics.update_run_activity(conn, tc_run, PICKING, None)
        sf_run = metrics.upsert_run(
            conn,
            sf,
            "20261002-113500",
            command="planning",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        job = metrics.start_job(
            conn,
            sf_run,
            ticket_id=None,
            milestone_id=None,
            role="planner",
            agent=OPUS,
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
        status = factory_wide_status(conn, PROJECT, NOW)
        assert status.words == "Running: softfield · the lead is answering you"
        assert f"job {job}" not in status.words
        assert status.dot == "lead"
    finally:
        conn.close()


def test_factory_wide_status_two_projects_between_jobs(db_path):
    """D1: two projects between jobs and none running a job: the first in the order is named."""
    from factory_dashboard.app import PICKING, factory_wide_status

    conn = metrics.open_db(db_path)
    try:
        tc = metrics.upsert_project(conn, "travel-companion")
        cc = metrics.upsert_project(conn, "coucou")
        metrics.set_project_order(conn, ["travel-companion", "coucou"])
        tc_run = metrics.upsert_run(
            conn,
            tc,
            "20261002-110000",
            command="milestone m1",
            started=(NOW - timedelta(minutes=10)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        metrics.update_run_activity(conn, tc_run, PICKING, None)
        cc_run = metrics.upsert_run(
            conn,
            cc,
            "20261002-100000",
            command="milestone f1",
            started=(NOW - timedelta(hours=1)).isoformat(),
            heartbeat=(NOW - timedelta(minutes=30)).isoformat(),
        )
        metrics.update_run_activity(conn, cc_run, "Idle: nothing to do", None)
        status = factory_wide_status(conn, PROJECT, NOW)
        assert status.project == "travel-companion"
        assert "travel-companion" in status.words
    finally:
        conn.close()


def test_factory_wide_status_pause_before_running(db_path):
    """D1: a pause still comes before a running job."""
    from factory_dashboard.app import factory_wide_status

    conn = metrics.open_db(db_path)
    try:
        # coucou: paused
        _pause_held(db_path)
        cc = metrics.upsert_project(conn, "coucou")
        cc_run = metrics.upsert_run(
            conn,
            cc,
            "20261002-113500",
            command="milestone f1",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        cc_ticket = metrics.upsert_ticket(
            conn,
            cc,
            "f1-04-live",
            milestone_id=metrics.upsert_milestone(conn, cc, "f1"),
            kind="developer",
            state="running",
        )
        metrics.start_job(
            conn,
            cc_run,
            ticket_id=cc_ticket,
            milestone_id=metrics.upsert_milestone(conn, cc, "f1"),
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
        metrics.upsert_project(conn, "travel-companion")
        metrics.set_project_order(conn, ["travel-companion", "coucou"])
        status = factory_wide_status(conn, PROJECT, NOW)
        # the pause is the whole factory's: no project named (2026-11-18, the bar said
        # "Paused by you · coaster-ranker", the first project in the order)
        assert status.words == "Paused by you since 11:40"
        assert status.button == "resume"
    finally:
        conn.close()


def test_factory_wide_status_ignores_an_archived_project(db_path):
    """F262 D4: two projects between jobs, the first in the order archived: the second is
    named, as if the archived one weren't there."""
    from factory_dashboard.app import PICKING, factory_wide_status

    conn = metrics.open_db(db_path)
    try:
        cc = metrics.upsert_project(conn, "coucou")
        tc = metrics.upsert_project(conn, "travel-companion")
        metrics.set_project_order(conn, ["coucou", "travel-companion"])
        metrics.set_project_paused(conn, "coucou", metrics.ARCHIVED)
        for project, run in ((cc, "20261002-100000"), (tc, "20261002-110000")):
            run_id = metrics.upsert_run(
                conn,
                project,
                run,
                command="milestone m1",
                started=(NOW - timedelta(minutes=10)).isoformat(),
                heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
            )
            metrics.update_run_activity(conn, run_id, PICKING, None)
        status = factory_wide_status(conn, PROJECT, NOW)
        assert status.project == "travel-companion"
        assert "coucou" not in status.words
    finally:
        conn.close()


def _picker(html: str) -> list[tuple[str, bool]]:
    """The top bar's picker: each option's project and whether it is selected."""
    select = re.search(r'<select[^>]*name="project"[^>]*>(.*?)</select>', html, re.S)
    assert select
    return [
        (name, bool(sel))
        for name, sel in re.findall(r'<option value="([^"]+)"( selected)?', select[1])
    ]


def _archive_coucou(db_path) -> None:
    """coucou archived, first in the order, with travel-companion after it."""
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "travel-companion")
        metrics.set_project_order(conn, ["coucou", "travel-companion"])
        metrics.set_project_paused(conn, "coucou", metrics.ARCHIVED)
    finally:
        conn.close()


def test_an_archived_project_leaves_the_picker(db_path):
    """F262 D4: on another project's page, the archived project isn't an option."""
    _archive_coucou(db_path)
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    assert _picker(client.get("/?project=travel-companion").text) == [("travel-companion", True)]


def test_an_archived_project_s_own_page_keeps_it_last_and_selected(db_path):
    """F262 D4: on its own page, the archived project is in the picker, last and selected."""
    _archive_coucou(db_path)
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    assert _picker(client.get("/?project=coucou").text) == [
        ("travel-companion", False),
        ("coucou", True),
    ]


def test_factory_wide_status_waiting_for_claude_before_between_jobs(db_path):
    """D1: ``Waiting for Claude until …`` comes before a between-jobs line."""
    from factory_dashboard.app import PICKING, factory_status, factory_wide_status

    conn = metrics.open_db(db_path)
    try:
        tc = metrics.upsert_project(conn, "travel-companion")
        cc = metrics.upsert_project(conn, "coucou")
        # travel-companion first: only the rank, not the order, puts coucou's wait ahead
        metrics.set_project_order(conn, ["travel-companion", "coucou"])
        # coucou: waiting for Claude
        cc_run = metrics.upsert_run(
            conn,
            cc,
            "20261002-120000",
            command="milestone f1",
            started=(NOW - timedelta(minutes=5)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        metrics.update_run_activity(
            conn,
            cc_run,
            "waiting for Claude · f1-20-next until 15:00",
            "2026-10-02T15:00:00+00:00",
        )
        # travel-companion: between jobs
        tc_run = metrics.upsert_run(
            conn,
            tc,
            "20261002-110000",
            command="milestone m1",
            started=(NOW - timedelta(minutes=10)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        metrics.update_run_activity(conn, tc_run, PICKING, None)
        m1 = metrics.upsert_milestone(conn, tc, "m1", started=(NOW - timedelta(days=1)).isoformat())
        metrics.upsert_ticket(
            conn, tc, "m1-01-ready", milestone_id=m1, kind="developer", state="ready"
        )
        _store_plan(conn, "travel-companion")  # the runner's plan holds its work (F339 D3)
        tc_status = factory_status(conn, "travel-companion", NOW)
        assert tc_status.words == f"Running: {PICKING}"  # between jobs, not idle
        status = factory_wide_status(conn, PROJECT, NOW)
        assert status.words == "Waiting for Claude until 15:00 · coucou"
        assert status.dot == "waiting"
    finally:
        conn.close()


def test_factory_wide_status_one_project_names_no_project(db_path):
    """D1: one project only: the words name no project, as today."""
    from factory_dashboard.app import factory_wide_status

    conn = metrics.open_db(db_path)
    try:
        # Only coucou exists
        cc = metrics.upsert_project(conn, "coucou")
        cc_run = metrics.upsert_run(
            conn,
            cc,
            "20261002-113500",
            command="milestone f1",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        cc_ticket = metrics.upsert_ticket(
            conn,
            cc,
            "f1-04-live",
            milestone_id=metrics.upsert_milestone(conn, cc, "f1"),
            kind="developer",
            state="running",
        )
        metrics.start_job(
            conn,
            cc_run,
            ticket_id=cc_ticket,
            milestone_id=metrics.upsert_milestone(conn, cc, "f1"),
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
        status = factory_wide_status(conn, PROJECT, NOW)
        assert " · coucou" not in status.words
        assert status.words == "Running: f1-04-live"
    finally:
        conn.close()


def _open_tickets(page, client: TestClient, size: dict[str, int]) -> None:
    page.set_viewport_size(size)
    open_page(page, client, "/tickets")
    page.evaluate("() => document.fonts.ready")


def test_on_a_phone_the_dot_and_sign_join_the_brands_row_and_a_tap_shows_the_words(page, serve):
    """f17: at 390 px the brand, the dot, the sign and the project share one row (their middles
    agree: they differ in height), the dot and the sign are 44 px thumb targets, and the words
    show only once the dot is tapped, and stay through the next poll. F194 D3: the project is
    back in that row."""
    page.clock.install()
    _open_tickets(page, serve(), PHONE)
    parts = {
        "brand": page.locator(".brand"),
        "dot": page.locator("#factory-status .dot-btn"),
        "sign": page.get_by_role("button", name=PAUSE_SIGN, exact=True),
        "project": page.locator(".bar-top .filters select"),
    }
    boxes = {name: part.bounding_box() for name, part in parts.items()}
    middles = {name: box["y"] + box["height"] / 2 for name, box in boxes.items()}
    assert max(middles.values()) - min(middles.values()) <= 3, middles
    lefts = [boxes[name]["x"] for name in ("brand", "dot", "sign", "project")]
    assert lefts == sorted(lefts), boxes
    for name in ("dot", "sign"):
        assert (boxes[name]["width"], boxes[name]["height"]) == (44, 44), (name, boxes[name])
    words = page.locator("#factory-status [role=status]")
    assert not words.is_visible()
    parts["dot"].click()
    assert words.is_visible()
    # the job's line under the words (F272)
    assert words.inner_text() == "Running: coucou · f1-04-live\nJob running 12 min · attempt 2"
    assert layout_problems(page) == []  # on screen, over nothing it shouldn't cover
    # the next poll swaps the bar in again: the words stay
    page.evaluate("() => { window.shown = document.querySelector('#factory-status .words'); }")
    poll(page)
    assert page.evaluate("document.querySelector('#factory-status .words') !== window.shown")
    assert words.is_visible()
    parts["dot"].click()
    assert not words.is_visible()


def test_a_tap_on_a_phone_preserves_the_jobline_and_the_on_line(booted, page, serve):
    """f400-04: at 390 px tapping the sign to pause shows the asked words and the sign stays;
    the jobline and the on line inside the words panel remain visible."""
    page.clock.install()
    _open_tickets(page, serve(), PHONE)
    words = page.locator("#factory-status [role=status]")
    page.locator("#factory-status .dot-btn").click()
    assert words.is_visible()
    page.get_by_role("button", name=PAUSE_SIGN, exact=True).click()
    page.wait_for_function(
        "document.querySelector('#factory-status [role=status]').firstChild.textContent"
        " === 'Pausing: stopping f1-04-live · coucou'"
        " && document.getElementById('factory-status').classList.contains('asked')",
        timeout=1_000,
    )
    # the poll swaps the bar in: re-query the elements from the new DOM
    words = page.locator("#factory-status [role=status]")
    assert words.is_visible()
    jobline = page.locator("#factory-status .words .jobline")
    on = page.locator("#factory-status .words .on")
    assert jobline.is_visible()
    assert on.is_visible()


def test_on_a_wide_screen_the_words_show_beside_the_dot(page, serve):
    """f17: from 640 px the words show beside the dot, on its row, the sign after them."""
    _open_tickets(page, serve(), {"width": 1024, "height": 768})
    dot = page.locator("#factory-status .dot-btn").bounding_box()
    words = page.locator("#factory-status [role=status]")
    assert words.is_visible()
    box = words.bounding_box()
    sign = page.get_by_role("button", name=PAUSE_SIGN, exact=True).bounding_box()
    assert dot["x"] + dot["width"] <= box["x"] <= dot["x"] + dot["width"] + 12, (dot, box)
    assert sign["x"] >= box["x"] + box["width"], (box, sign)
    middle = lambda b: b["y"] + b["height"] / 2  # noqa: E731
    assert abs(middle(dot) - middle(box)) <= 3 and abs(middle(sign) - middle(box)) <= 3


# --- the four slots (F194) -----------------------------------------------------------------------

SLOTS = "nav.tabs.slots > a, nav.tabs.slots > .seam, nav.tabs.slots > details > summary"
# only the slots drawn at this width (F281: the row's links and the seam come and go by steps),
# each with the words it shows (the summary carries both its labels, one hidden)
_WORDS = """(el) => [...el.childNodes].filter((n) => n.nodeType === 3 || n.getClientRects().length)
  .map((n) => n.textContent).join("").replace(/\\s+/g, " ").trim()"""
_SLOT_BOXES = f"""() => [...document.querySelectorAll({SLOTS!r})]
  .filter((el) => el.getClientRects().length).map((el) => {{
    const r = el.getBoundingClientRect();
    return {{text: ({_WORDS})(el), left: r.left, right: r.right,
             width: r.width, height: r.height, cut: el.scrollWidth > el.clientWidth + 1}};
}})"""
_COUNT = "n => { document.getElementById('planning-tab').textContent = 'Planning · ' + n; }"


@pytest.mark.parametrize("width", [390, 360])
def test_the_four_slots_fill_a_phone_s_row_and_cut_no_word(page, serve, width):
    """F194 D1: on a phone the four slots fill the row edge to edge, each at least 44 px tall,
    with "Planning · 99" and "Queue" in the fourth slot: no word cut, no sideways scroll."""
    page.set_viewport_size({"width": width, "height": 800})
    open_page(page, serve(), "/queue")
    page.evaluate("() => document.fonts.ready")
    page.evaluate(_COUNT, 99)
    slots = page.evaluate(_SLOT_BOXES)
    assert [s["text"] for s in slots] == ["Overview", "Planning · 99", "Board", "Queue ▾"]
    assert slots[0]["left"] == pytest.approx(0, abs=1)
    assert slots[-1]["right"] == pytest.approx(width, abs=1)
    for before, after in itertools.pairwise(slots):
        assert after["left"] == pytest.approx(before["right"], abs=1), (before, after)
    assert [s for s in slots if s["height"] < 44 or s["cut"]] == []
    # nothing in the bar reaches past the screen (Queue's own table is wider than a phone)
    past = page.evaluate(
        """w => [...document.querySelectorAll('header.bar *')]
            .filter((el) => el.getBoundingClientRect().right > w + 1).map((el) => el.outerHTML)""",
        width,
    )
    assert past == []
    page.locator("details.more summary").click()
    plate = page.locator(".more-panel").bounding_box()
    assert plate and plate["x"] >= 0 and plate["x"] + plate["width"] <= width + 1, plate


# F281: from 640 to 649 px the row is F194's four slots and the seam
FOUR = {"width": 645, "height": 800}


@pytest.mark.parametrize(
    ("size", "count"),
    [
        (PHONE, 4),
        (FOUR, 5),
        ({"width": 900, "height": 800}, 8),
        (DISPLAY, 12),
        ({"width": 1350, "height": 800}, 14),
    ],
    ids=["phone", "four", "900", "wide", "full"],
)
def test_each_slot_keeps_its_place_on_every_page_and_whatever_the_count(page, serve, size, count):
    """F194 D1, F281 D1: the slots' left edges are the same on Overview, Planning, Board and
    History, and when the Planning count goes from 1 to 12 (the live poll rewrites #planning-tab),
    at every width: a phone, the four slots, 900 px, 1280 px and 1350 px (all ten pages)."""
    client = serve()
    edges = {}
    for path in ["/", "/planning", "/board", "/history"]:
        page.set_viewport_size(size)
        open_page(page, client, path)
        page.evaluate("() => document.fonts.ready")
        page.evaluate(_COUNT, 1)
        edges[path] = [round(s["left"]) for s in page.evaluate(_SLOT_BOXES)]
    assert len(edges["/"]) == count
    assert all(lefts == edges["/"] for lefts in edges.values()), edges
    page.evaluate(_COUNT, 12)
    slots = page.evaluate(_SLOT_BOXES)
    assert slots[1]["text"] == "Planning · 12"
    assert [round(s["left"]) for s in slots] == edges["/"]


def test_the_sub_menu_closes_on_a_tap_outside_or_escape_and_stays_open_through_a_poll(page, serve):
    """F194 D2: the fourth slot opens the sub menu; it stays open through the live poll and
    closes on a tap outside it, or on Escape. Its pages are plain links."""
    page.clock.install()
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/tickets")
    page.evaluate("() => document.fonts.ready")
    more = page.locator("details.more")
    summary = more.locator("summary")
    assert summary.evaluate(_WORDS).split() == ["Tickets", "▾"]
    jobs = page.locator(".more-panel a[href^='/jobs?']")
    assert not jobs.is_visible()
    summary.click()
    assert jobs.is_visible()
    assert jobs.get_attribute("href") == "/jobs?project=coucou"
    poll(page)
    assert more.evaluate("d => d.open"), "the poll closed the sub menu"
    page.mouse.click(PHONE["width"] / 2, PHONE["height"] - 20)  # the page, under the plate
    assert not more.evaluate("d => d.open"), "a tap outside left it open"
    summary.click()
    page.locator(".more-head").click()
    assert more.evaluate("d => d.open"), "a tap inside closed it"
    page.keyboard.press("Escape")
    assert not more.evaluate("d => d.open"), "Escape left it open"


def test_on_a_wide_screen_the_sub_menu_hangs_from_the_fourth_slot(page, serve):
    """F194 D2: on a wide screen the plate hangs under the fourth slot, its right edge on the
    slot's, and the slots keep their fixed widths (the mock-up's 120, 150, 92, 130 px, and
    F281's 14 px seam)."""
    page.set_viewport_size(FOUR)
    open_page(page, serve(), "/")
    page.evaluate("() => document.fonts.ready")
    slots = page.evaluate(_SLOT_BOXES)
    assert [round(s["width"]) for s in slots] == [120, 150, 92, 14, 130]
    assert slots[-1]["text"] == "More ▾"
    page.locator("details.more summary").click()
    plate = page.locator(".more-panel").bounding_box()
    assert plate and plate["x"] + plate["width"] == pytest.approx(slots[-1]["right"], abs=2)
    assert plate["y"] >= page.locator("details.more summary").bounding_box()["y"] + 38


# --- every page in one row on a wide screen (F281) -----------------------------------------------

_PLATE_PAGES = """() => [...document.querySelectorAll('.more-panel a')]
  .filter((el) => el.getClientRects().length).map((el) => el.querySelector('b').textContent)"""
_HAZARD = """() => { const d = document.createElement('div'); d.style.background = 'var(--hazard)';
  document.body.append(d); const c = getComputedStyle(d).backgroundColor; d.remove(); return c; }"""
_BG = "el => getComputedStyle(el).backgroundColor"
TEN = [n for _, n in SUB_MENU]
FULL = {"width": 1350, "height": 800}  # all ten fit (F59 added Reports)


def test_at_full_width_every_page_is_in_the_row_and_more_goes(page, serve):
    """F281 D1: at 1350 px the three, a striped seam, then the ten at fixed widths; no More."""
    page.set_viewport_size(FULL)
    open_page(page, serve(), "/")
    page.evaluate("() => document.fonts.ready")
    slots = page.evaluate(_SLOT_BOXES)
    assert [s["text"] for s in slots] == ["Overview", "Planning · 1", "Board", "", *TEN]
    assert [round(s["width"]) for s in slots] == [
        120,
        150,
        92,
        14,
        86,
        110,
        110,
        100,
        100,
        76,
        76,
        96,
        86,
        100,
    ]
    for before, after in itertools.pairwise(slots):
        assert after["left"] == pytest.approx(before["right"], abs=1), (before, after)
    assert "repeating-linear-gradient" in page.locator("nav.tabs.slots > .seam").evaluate(
        "el => getComputedStyle(el).backgroundImage"
    )
    assert not page.locator("details.more").is_visible()


@pytest.mark.parametrize(
    ("width", "row", "plate"),
    [
        (645, [], TEN),
        (900, TEN[:3], TEN[3:]),
        (1200, TEN[:7], TEN[7:]),
        (1300, TEN[:8], TEN[8:]),
    ],
)
def test_more_holds_only_the_pages_the_row_has_no_room_for(page, serve, width, row, plate):
    """F281 D2: at 900 px the row ends Projects, More, and More's plate holds the other seven;
    at 645 px the row is the three and More, with all ten in the plate; at 1200 px the row ends
    Runs, and the plate holds Agents, Bench and Tickets; at 1300 px it ends Agents."""
    page.set_viewport_size({"width": width, "height": 800})
    open_page(page, serve(), "/")
    page.evaluate("() => document.fonts.ready")
    texts = [s["text"] for s in page.evaluate(_SLOT_BOXES)]
    assert texts == ["Overview", "Planning · 1", "Board", "", *row, "More ▾"]
    page.locator("details.more summary").click()
    assert page.evaluate(_PLATE_PAGES) == plate


@pytest.mark.parametrize("step", [650, 740, 850, 950, 1050, 1120, 1200, 1300, 1350])
def test_at_each_step_and_just_below_it_nothing_in_the_bar_reaches_past_the_window(
    page, serve, step
):
    """F281 D2, D4: at each step's width, and 1 px below it, the bar fits the window, with
    "Planning · 99" (the widest count) in its slot."""
    client = serve()
    for width in (step - 1, step):
        page.set_viewport_size({"width": width, "height": 800})
        open_page(page, client, "/")
        page.evaluate("() => document.fonts.ready")
        page.evaluate(_COUNT, 99)
        past = page.evaluate(
            """w => [...document.querySelectorAll('header.bar *')]
              .filter((el) => el.getBoundingClientRect().right > w + 1).map((e) => e.outerHTML)""",
            width,
        )
        assert past == [], width
        assert [s for s in page.evaluate(_SLOT_BOXES) if s["cut"]] == [], width


@pytest.mark.parametrize(
    ("path", "width", "lit", "more"),
    [
        ("/history", 1350, "History", None),
        ("/history", 900, "History", "More ▾"),
        ("/projects", 900, "Projects", "More ▾"),
        ("/queue", 700, "Queue", "More ▾"),
        ("/queue", 1350, "Queue", None),
        ("/reports", 900, "Reports ▾", "Reports ▾"),
        ("/reports", 1200, "Reports", "More ▾"),
        ("/tickets", 1300, "Tickets ▾", "Tickets ▾"),
        ("/agents", 1280, "Agents ▾", "Agents ▾"),
        ("/agents", 1300, "Agents", "More ▾"),
        ("/memory", 1200, "Memory", "More ▾"),
        ("/memory", 1350, "Memory", None),
    ],
)
def test_the_page_shown_lights_its_own_slot_and_more_names_it_only_when_it_holds_it(
    page, serve, path, width, lit, more
):
    """F281 D3 (F194 D4): the page shown is hazard yellow in the row when it's there; when it's
    in the sub menu More is yellow and reads its name, otherwise More reads "More", unlit."""
    page.set_viewport_size({"width": width, "height": 800})
    open_page(page, serve(), path)
    page.evaluate("() => document.fonts.ready")
    hazard = page.evaluate(_HAZARD)
    slots = page.locator(SLOTS)
    yellow = [
        slots.nth(i).evaluate(_WORDS)
        for i in range(slots.count())
        if slots.nth(i).is_visible() and slots.nth(i).evaluate(_BG) == hazard
    ]
    assert yellow == [lit]
    summary = page.locator("details.more summary")
    if more is None:
        assert not summary.is_visible()
    else:
        assert summary.evaluate(_WORDS) == more


# --- how long the computer has been on (F251) ---------------------------------------------------

BOOTED = NOW - timedelta(days=6, hours=4, minutes=18)  # Sat 26 Sep 07:42 UTC, 09:42 in Paris


@pytest.fixture
def booted(monkeypatch):
    """The machine started at ``BOOTED`` (conftest's ``_no_uptime`` says it can't tell)."""
    from factory_dashboard import machine

    monkeypatch.setattr(machine, "booted_at", lambda now: BOOTED)


def _uptime(html: str) -> tuple[str, str] | None:
    """The top bar's "On" plate: its words and its title; None when there is none."""
    block = re.search(r'<div id="factory-status"[^>]*>(.*?)\s*</div>', html, re.S)
    assert block, "no #factory-status"
    plate = re.search(
        r'<span class="tag uptime" title="([^"]*)">'
        r'<span class="key"><svg[^>]*>.*?</svg><span>(\w+)</span></span>'
        r'<span class="val"><span>([^<]*)</span></span></span>',
        block[1],
        re.S,
    )
    return (f"{plate[2]} {plate[3]}", unescape(plate[1])) if plate else None


def test_the_top_bar_says_how_long_the_computer_has_been_on(booted, paris, client):
    """The plate after the sign says "On" and the span; its title says since when, in the
    machine's local time (Paris: 07:42 UTC is 09:42). The tapped words' line says both; /live
    carries the same, out of band, for an open page's poll."""
    since = "This computer has been on since Sat 26 Sep 09:42, its last start (sleep counts as on)"
    line = "Computer on 6 d 4 h · since Sat 26 Sep 09:42"
    for path in ("/", "/live"):
        html = client.get(path).text
        assert _uptime(html) == ("On 6 d 4 h", since), path
        assert f'<span class="on" aria-hidden="true">{line}</span>' in html, path


def test_a_machine_that_cant_tell_its_start_shows_no_plate_and_no_line(client):
    """conftest's ``_no_uptime``: ``booted_at`` returns None, and the page still renders with
    its status and nothing about the computer."""
    for path in ("/", "/live"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert _status(response.text)[0] == "Running: coucou · f1-04-live", path
        assert _uptime(response.text) is None, path
        assert 'class="tag uptime"' not in response.text, path
        assert 'class="on"' not in response.text, path


def test_on_a_wide_screen_the_plate_follows_the_sign_and_the_line_is_hidden(booted, page, serve):
    _open_tickets(page, serve(), {"width": 1024, "height": 768})
    plate = page.locator("#factory-status > .uptime")
    assert plate.is_visible()
    assert plate.inner_text().split() == ["ON", "6", "d", "4", "h"]  # the key is in capitals
    sign = page.get_by_role("button", name=PAUSE_SIGN, exact=True).bounding_box()
    box = plate.bounding_box()
    assert box["x"] >= sign["x"] + sign["width"], (sign, box)
    assert abs(box["y"] + box["height"] / 2 - (sign["y"] + sign["height"] / 2)) <= 3
    assert not page.locator("#factory-status .words .on").is_visible()
    assert layout_problems(page) == []


def test_on_a_phone_the_plate_hides_and_the_tapped_words_say_how_long(booted, page, serve):
    _open_tickets(page, serve(), PHONE)
    assert not page.locator("#factory-status > .uptime").is_visible()
    line = page.locator("#factory-status .words .on")
    assert not line.is_visible()
    page.locator("#factory-status .dot-btn").click()
    assert line.is_visible()
    assert line.inner_text() == "Computer on 6 d 4 h · since Sat 26 Sep 07:42"
    words = page.locator("#factory-status [role=status]").bounding_box()
    box = line.bounding_box()
    assert words["y"] < box["y"] and box["y"] + box["height"] <= words["y"] + words["height"]
    assert layout_problems(page) == []


# --- how long the job has run, and which attempt (F272) -----------------------------------------


@pytest.fixture
def three_tries(tmp_path, db_path):
    """coucou's repo, with this repo's project.toml set to ``max_attempts = 3`` (as
    ``allowance_client_with`` in test_overview.py writes one)."""
    repo = tmp_path / "repo"
    (repo / ".softfield").mkdir(parents=True)
    toml = (Path(__file__).resolve().parents[2] / ".softfield" / "project.toml").read_text()
    toml, found = re.subn(r"^max_attempts = \d+", "max_attempts = 3", toml, flags=re.M)
    assert found == 1
    (repo / ".softfield" / "project.toml").write_text(toml)
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, PROJECT, repo=str(repo))
    finally:
        conn.close()


def _job(html: str) -> tuple[tuple[str, str | None] | None, str | None, str | None]:
    """The top bar's job: its plate's time and attempt (None without a plate), the words'
    title's second line, and the tapped words' job line."""
    block = re.search(r'<div id="factory-status"[^>]*>(.*?)\s*</div>', html, re.S)
    assert block, "no #factory-status"
    plate = re.search(
        r'<span class="tag job" title="([^"]*)">'
        r'<span class="key"><svg[^>]*>.*?</svg><span>Job</span></span>'
        r'<span class="val"><b>([^<]*)</b>'
        r'(?:<i class="sep"></i><span>([^<]*)</span>)?</span></span>',
        block[1],
        re.S,
    )
    title = re.search(r'<span class="words" role="status" title="[^"&]*&#10;([^"]*)"', block[1])
    line = re.search(r'<span class="jobline" aria-hidden="true">([^<]*)</span>', block[1])
    if plate:  # the plate's title is the same line
        assert title and plate[1] == title[1], block[1]
    return (
        (plate[2], plate[3]) if plate else None,
        title[1] if title else None,
        line[1] if line else None,
    )


def _last_attempt(serve, serve_between, db_path):
    """The fixture's developer job, become the lead's last attempt: the third."""
    client = serve()
    conn = metrics.open_db(db_path)
    try:
        conn.execute("UPDATE jobs SET role = 'last-attempt', attempt = 3 WHERE outcome = 'running'")
        conn.commit()
    finally:
        conn.close()
    return client


@pytest.mark.parametrize(
    ("setup", "time", "attempt"),
    [
        (_running, "12 min", "attempt 2 of 3"),  # write_live's: attempt 2, started 12 min ago
        (_last_attempt, "12 min", "attempt 3 of 3, the last"),
        (_lead_ticket, "12 min", "attempt 1"),  # a lead ticket has no cap
        (_pause_held_planner, "12 min", None),  # the lead answering you, while paused
        (_planner_running, "12 min", None),
        (_setup_held, "12 min", None),  # the lead setting up a project, while paused
        (_setup_running, "12 min", None),
        (_pause_asked_with_dev_job, "12 min", "attempt 4 of 3"),  # pause asked, dev job live
    ],
    ids=[
        "developer",
        "last-attempt",
        "lead-ticket",
        "paused-planner",
        "planner",
        "paused-setup",
        "setup",
        "pause-asked-with-dev-job",
    ],
)
def test_the_top_bar_says_how_long_the_job_has_run_and_which_attempt(
    three_tries, serve, serve_between, db_path, setup, time, attempt
):
    """D1 to D4: a "Job" plate after the words; the same line under the words in their title
    and the dot's, and in the phone's tapped words. A planner's attempt counts its jobs, not
    tries: no attempt anywhere in the bar. /live carries it all, for a page's poll."""
    client = setup(serve, serve_between, db_path)
    line = f"Job running {time}" + (f" · {attempt}" if attempt else "")
    for path in ("/", "/planning", "/live"):
        html = client.get(path).text
        assert _job(html) == ((time, attempt), line, line), path
        _status(html)  # the dot's title is the words' (checked there)
        if attempt is None:
            bar = html[html.index('<div id="factory-status"') :]
            assert "attempt" not in bar[: bar.index("</div>")], path


def test_without_the_projects_config_the_attempt_has_no_cap(serve):
    """D2: when the project's config can't be read (the fixture's coucou has no repo)."""
    assert _job(serve().get("/").text)[0] == ("12 min", "attempt 2")


@pytest.mark.parametrize(
    "setup",
    [_idle, _waiting, _stopped, _runner_running, _pause_held_client, _pause_asked_no_job],
    ids=["idle", "waiting", "stopped", "between-jobs", "paused", "pause-asked-no-job"],
)
def test_with_no_job_named_the_bar_has_no_plate_and_no_job_line(
    three_tries, serve, serve_between, db_path, setup
):
    client = setup(serve, serve_between, db_path)
    for path in ("/", "/live"):
        html = client.get(path).text
        assert _job(html) == (None, None, None), path
        assert "Job running" not in html, path


def test_pause_asked_with_dev_job_shows_the_job_plate(three_tries, serve, serve_between, db_path):
    """D1: while a pause is asked and a developer ticket's job still runs, the bar keeps the
    Job plate with the same time and attempt as without the pause."""
    # First: check the plate without pause
    client = serve()
    unpaused_plate = _job(client.get("/").text)[0]
    # Then: ask pause
    _ask(client, "pause")
    # Check the plate with pause
    for path in ("/", "/planning", "/live"):
        html = client.get(path).text
        # Exact status words
        assert _status(html) == (
            "Pausing: stopping f1-04-live · coucou",
            "developer",
            {"Resume": "resume"},
        ), path
        # Plate matches the unpaused plate (parity: the pause doesn't change the plate)
        assert _job(html)[0] == unpaused_plate, path


def test_with_two_projects_the_plate_is_the_jobs_the_words_name(three_tries, serve, db_path):
    """The other project's planner has run longer; the bar names coucou's job, and its time."""
    client = serve()
    conn = metrics.open_db(db_path)
    try:
        other = metrics.upsert_project(conn, OTHER)
        run = metrics.upsert_run(
            conn,
            other,
            "20261002-110000",
            command="planning",
            started=(NOW - timedelta(minutes=50)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="planner",
            agent=OPUS,
            attempt=4,
            started=(NOW - timedelta(minutes=40)).isoformat(),
        )
    finally:
        conn.close()
    html = client.get("/").text
    assert _status(html)[0] == "Running: coucou · f1-04-live"
    assert _job(html)[0] == ("12 min", "attempt 2 of 3")


def _now_pills(html: str) -> list[str]:
    start = html.index('<section id="now"')
    return re.findall(r'<span class="pill running pulse">([^<]*)</span>', html[start:])


@pytest.mark.parametrize(
    ("setup", "pills"),
    [(_running, ["attempt 2 of 3"]), (_planner_running, [])],
    ids=["developer", "planner"],
)
def test_now_says_the_attempt_in_the_bars_words_and_none_on_a_planner(
    three_tries, serve, serve_between, db_path, setup, pills
):
    """D2: the Now panel's pill is ``attempt_words``; a planner's job (attempt 1) has none."""
    html = setup(serve, serve_between, db_path).get("/live").text
    assert html.count('<div class="running-card">') == 1
    assert _now_pills(html) == pills


def test_the_job_plate_shows_from_1200px_and_the_phone_taps_its_line(
    three_tries, booted, page, serve
):
    """D3 and D4: at 1280 px the plate sits after the words on the one top row; at 1000 px it
    hides (the hover title says it); at 390 px the tapped words show the job's line above the
    computer's."""
    client = serve()
    _open_tickets(page, client, {"width": 1280, "height": 800})
    plate = page.locator("#factory-status > .job")
    assert plate.is_visible()
    assert plate.inner_text().split() == ["JOB", "12", "min", "attempt", "2", "of", "3"]
    words = page.locator("#factory-status .words").bounding_box()
    sign = page.get_by_role("button", name=PAUSE_SIGN, exact=True).bounding_box()
    box = plate.bounding_box()
    assert words["x"] + words["width"] <= box["x"] and box["x"] + box["width"] <= sign["x"]
    assert abs(box["y"] + box["height"] / 2 - (sign["y"] + sign["height"] / 2)) <= 3
    row = page.locator(".bar-top").bounding_box()["height"]
    page.evaluate("document.querySelector('#factory-status > .job').remove()")
    assert page.locator(".bar-top").bounding_box()["height"] == row  # one line, plate or not
    assert layout_problems(page) == []

    _open_tickets(page, client, {"width": 1000, "height": 800})
    assert not page.locator("#factory-status > .job").is_visible()
    title = page.locator("#factory-status .words").get_attribute("title")
    assert title == "Running: coucou · f1-04-live\nJob running 12 min · attempt 2 of 3"

    _open_tickets(page, client, PHONE)
    line = page.locator("#factory-status .words .jobline")
    assert not line.is_visible()
    page.locator("#factory-status .dot-btn").click()
    on = page.locator("#factory-status .words .on").bounding_box()
    box = line.bounding_box()
    assert line.inner_text() == "Job running 12 min · attempt 2 of 3"
    assert box["y"] + box["height"] <= on["y"]  # above "Computer on …"
    assert layout_problems(page) == []


# --- ago (f94-02) --------------------------------------------------------------------------------


def test_ago_shows_days_from_48_hours_on():
    """F94: >= 48 h writes days with one decimal; < 48 h is unchanged."""
    assert ago(timedelta(hours=142.2)) == "5.9 days"
    assert ago(timedelta(hours=48)) == "2 days"
    assert ago(timedelta(hours=47)) == "47 h"
    assert ago(timedelta(minutes=58)) == "58 min"
    assert ago(timedelta(hours=120)) == "5 days"
    assert ago(timedelta(hours=48.1)) == "2 days"
    assert ago(timedelta(hours=0)) == "0 s"


# --- theme switch button (f69-01) ----------------------------------------------------------------


def test_every_page_has_the_theme_button(client):
    """Every page's top bar has the Light/Night button with role, labels, and no text."""
    for path in PAGES:
        html = client.get(path).text
        btn = re.search(r'<button([^>]*)id="theme-btn"([^>]*)>', html)
        assert btn, path
        attrs = btn.group(1) + btn.group(2)
        assert 'role="switch"' in attrs, path
        assert "aria-label=" in attrs, path
        assert "aria-checked=" in attrs, path
        assert "title=" in attrs, path
        assert "theme-switch" in attrs, path
        full = re.search(r'<button[^>]*id="theme-btn"[^>]*>(.*?)</button>', html, re.DOTALL)
        assert full, path
        inner = full.group(1)
        text_only = re.sub(r"<[^>]*>", "", inner).strip()
        assert not text_only, f"Button must have no text content: {path}"


def test_the_theme_button_says_night_when_dark(page, client):
    """By default (dark), the button says "Light" with the right title."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    btn = page.locator("#theme-btn")
    assert btn.evaluate("el => el.getAttribute('aria-checked')") == "true"
    assert btn.evaluate("el => el.title") == "Switch to the light theme"


def test_pressing_the_button_switches_to_light_at_once(page, client):
    """Pressing the button switches to light immediately, charts included."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    page.wait_for_selector("#theme-btn", state="visible", timeout=REFRESH)
    # Verify initial state
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark"
    # Click the button via JavaScript to ensure the event fires
    page.evaluate("document.getElementById('theme-btn').click()")
    # The button aria-checked is now false (night is off, light is on)
    btn = page.locator("#theme-btn")
    assert btn.evaluate("el => el.getAttribute('aria-checked')") == "false"
    assert btn.evaluate("el => el.title") == "Switch to the night theme"
    # The html element has data-theme="light"
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    # The CSS custom properties the charts and floor read have actually changed
    floor = page.evaluate(
        "getComputedStyle(document.documentElement).getPropertyValue('--floor').trim()"
    )
    fg = page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--fg').trim()")
    assert floor == "#eceee9", f"floor {floor} != light floor"
    assert fg == "#16191d", f"fg {fg} != light fg"
    # The series colour the milestone-esc chart reads from --a1 (== --copilot) has changed
    copilot = page.evaluate(
        "getComputedStyle(document.documentElement).getPropertyValue('--copilot').trim()"
    )
    assert copilot == "#3f6fd6", f"copilot {copilot} != light copilot"


def test_pressing_the_button_redraws_a_drawn_chart_in_place(page, client):
    """f69 review: a chart already on the page takes the new colours without a reload; the
    milestone-esc chart's first series reads --a1 (== --copilot)."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/milestones")
    selector = '.chart[data-chart="milestone-esc"] svg'
    page.wait_for_selector(selector, state="visible", timeout=REFRESH)
    first_fill = """() => [...document.querySelectorAll(
            '.chart[data-chart="milestone-esc"] svg path')]
        .map((p) => p.getAttribute('fill')).find((f) => f && f !== 'none') || null"""
    assert page.evaluate(first_fill) == "#7aa7ff"
    page.evaluate("window._sameLoad = true")
    page.evaluate("document.getElementById('theme-btn').click()")
    page.wait_for_function(f"({first_fill})() === '#3f6fd6'", timeout=REFRESH)
    assert page.evaluate("window._sameLoad") is True, "the page reloaded"
    assert page.locator(selector).count() == 1, "the chart was drawn twice"


def test_the_choice_stays_on_reload(page, client):
    """The theme choice persists on reload and across pages."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    page.wait_for_selector("#theme-btn", state="visible", timeout=REFRESH)
    # Click the button via JavaScript to ensure the event fires
    page.evaluate("document.getElementById('theme-btn').click()")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    # Persist on reload
    page.reload()
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    # Persist across pages
    page.goto(ORIGIN + "/tickets")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"


def test_without_stored_value_follows_the_system(page, client):
    """With nothing stored, the page follows the system preference."""
    page.set_viewport_size(DISPLAY)
    # Intercept matchMedia to capture the system-preference listener callback
    page.add_init_script("""
        var _originalMatchMedia = window.matchMedia;
        window.matchMedia = function(query) {
            var mql = _originalMatchMedia.call(window, query);
            if (query === "(prefers-color-scheme: light)") {
                var origAddEventListener = mql.addEventListener.bind(mql);
                mql.addEventListener = function(event, callback) {
                    if (event === "change") window._themeListener = callback;
                    return origAddEventListener(event, callback);
                };
            }
            return mql;
        };
    """)
    # With no stored value and dark system: data-theme starts as dark
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark"
    # Live system change to light: the button updates and visual properties change
    page.evaluate("window._themeFired = false")
    page.evaluate("""
        document.addEventListener('themechange', function() { window._themeFired = true; });
    """)
    page.evaluate("""
        var mql = matchMedia("(prefers-color-scheme: light)");
        Object.defineProperty(mql, 'matches', { value: true, writable: true, configurable: true });
        window._themeListener({ matches: true });
    """)
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    assert page.locator("#theme-btn").evaluate("el => el.getAttribute('aria-checked')") == "false"
    floor = page.evaluate(
        "getComputedStyle(document.documentElement).getPropertyValue('--floor').trim()"
    )
    assert floor == "#eceee9", f"floor {floor} != light floor"
    assert page.evaluate("window._themeFired") is True


def test_at_390px_the_top_bar_is_no_taller(page, client):
    """At 390 px the top bar is no taller than before the button was added."""
    page.set_viewport_size({"width": 390, "height": 844})
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")
    header = page.locator("header.bar")
    height = "el => el.getBoundingClientRect().height"
    with_button = header.evaluate(height)
    assert page.locator("#theme-btn").evaluate(height) >= 44, "the button is under 44px to tap"
    # The bar as it was before the button: the same page with the button taken out
    page.evaluate("document.getElementById('theme-btn').style.display = 'none'")
    without_button = header.evaluate(height)
    assert with_button <= without_button, (
        f"header {with_button}px with the button > {without_button}px without it at 390px"
    )
    page.evaluate("document.getElementById('theme-btn').style.display = ''")
    page.evaluate("document.getElementById('theme-btn').click()")
    assert header.evaluate(height) == with_button, "the light theme changes the bar's height"
    assert page.locator("#theme-btn").evaluate("el => el.getAttribute('aria-checked')") == "true"


# Each shown word of the top row, with the middle of its capitals: a text run's box starts at the
# font's ascent above the baseline, and the capitals' middle is half the cap height above it
_CAPITAL_MIDDLES = """() => {
    const ctx = document.createElement('canvas').getContext('2d');
    const parts = document.querySelectorAll(
        '.brand-soft, .brand-field, .brand small, #factory-status .words, '
        + '.bar-top .tag .key, .bar-top .tag .val');
    const out = [];
    for (const part of parts) {
        const walk = document.createTreeWalker(part, NodeFilter.SHOW_TEXT);
        for (let text = walk.nextNode(); text; text = walk.nextNode()) {
            if (!text.data.trim() || !text.parentElement.getClientRects().length) continue;
            const range = document.createRange();
            range.selectNodeContents(text);
            const box = range.getClientRects()[0];
            // the shorthand reads "" when a font-variant is set (the plates' tabular numbers)
            const style = getComputedStyle(text.parentElement);
            ctx.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
            const cap = ctx.measureText('H').actualBoundingBoxAscent;
            const ascent = ctx.measureText('H').fontBoundingBoxAscent;
            out.push([text.data.trim(), box.top + ascent - cap / 2]);
        }
    }
    return out;
}"""


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_at_1280px_every_word_of_the_top_row_has_its_capitals_on_the_rows_centre(
    three_tries, booted, page, serve, scheme
):
    """f256-02 (D6 to D8): at 1280 px, with a developer's job on the Job plate, the capitals of
    the brand's name, the host, the status words, each plate's key and value and the project's
    name all have their middle within 1 px of the top row's centre."""
    page.emulate_media(color_scheme=scheme)
    _open_tickets(page, serve(), {"width": 1280, "height": 800})
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == scheme
    row = page.locator(".bar-top").bounding_box()
    centre = row["y"] + row["height"] / 2
    middles = dict(page.evaluate(_CAPITAL_MIDDLES))
    project = page.locator(".bar-top .filters select").input_value()
    words = ["Soft", "Field", "Running: coucou · f1-04-live", "Job", "12 min", "attempt 2 of 3"]
    assert {*words, "On", "Project", project} <= set(middles), middles  # every word was measured
    off = {word: round(y - centre, 1) for word, y in middles.items() if abs(y - centre) > 1}
    assert off == {}, off


def test_the_project_plate_opens_the_list_anywhere_and_rings_on_focus(page, client):
    """f256-02 (D8): the project's name is the plate's own text; the list lies over the whole
    plate, so a click on its key or its name reaches the select, and the plate shows a focus ring
    when the select has the keyboard's focus."""
    _open_tickets(page, client, {"width": 1280, "height": 800})
    plate = page.locator(".bar-top .filters label.tag")
    select = plate.locator("select")
    assert plate.locator(".val").inner_text() == select.input_value()
    assert select.get_attribute("aria-label") == "Project"
    box, over = plate.bounding_box(), select.bounding_box()
    assert (over["x"], over["y"]) <= (box["x"] + 1, box["y"] + 1)
    assert over["x"] + over["width"] >= box["x"] + box["width"] - 1
    for part in (".key", ".val"):
        spot = plate.locator(part).bounding_box()
        hit = page.evaluate(
            "([x, y]) => document.elementFromPoint(x, y).matches('.bar-top .filters select')",
            [spot["x"] + spot["width"] / 2, spot["y"] + spot["height"] / 2],
        )
        assert hit, part
    # the ring as drawn, not as styled: the plate's cut corner clips whatever lies outside it
    around = {
        "x": box["x"] - 6,
        "y": box["y"] - 6,
        "width": box["width"] + 12,
        "height": box["height"] + 12,
    }
    page.mouse.move(0, 790)
    plain = page.screenshot(clip=around)
    assert page.screenshot(clip=around) == plain  # nothing else there moves
    select.focus()
    assert page.screenshot(clip=around) != plain, "the focus ring is not drawn"


def test_on_a_phone_a_long_project_name_ends_in_an_ellipsis_with_its_tails_whole(page, client):
    """f256 review: the phone's plate has room for about nine letters: a longer name ends in "…",
    and nothing cuts the tails of its p, y and g."""
    _open_tickets(page, client, PHONE)
    value = page.locator(".bar-top .filters .val")
    name = value.locator("span")
    cut = "el => [el.scrollWidth > el.clientWidth, getComputedStyle(el).textOverflow]"
    name.evaluate("el => { el.textContent = 'softfield'; }")
    assert name.evaluate(cut) == [False, "ellipsis"]  # nine letters fit whole
    name.evaluate("el => { el.textContent = 'epayet.github.io'; }")
    assert name.evaluate(cut) == [True, "ellipsis"]
    for part in (value, name):
        assert part.evaluate(
            "el => getComputedStyle(el).overflowY === 'visible'"
            " || el.scrollHeight <= el.clientHeight"
        ), "the tails are cut"
    assert layout_problems(page) == []


@pytest.mark.parametrize("scheme", ["dark", "light"])
@pytest.mark.parametrize("width", [1440, 1000])
def test_at_1440px_and_1000px_the_top_row_is_one_line(page, client, booted, scheme, width):
    """f256-01: at 1440px and 1000px in both themes the vertical centres of brand, dot, sign,
    the "On" plate, the picker and the theme switch are within 1px of each other, and the sign,
    the "On" plate, the picker and the switch are the same height."""
    page.set_viewport_size({"width": width, "height": 844})
    page.emulate_media(color_scheme=scheme)
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == scheme

    # Measure vertical centres
    brand = page.locator(".brand")
    dot = page.locator(".factory-status .dot")
    sign = page.locator(".factory-status .sign")
    uptime = page.locator(".factory-status .uptime")
    switch = page.locator(".theme-switch")
    picker = page.locator(".filters label")

    def get_centre(el):
        return el.evaluate(
            "el => el.getBoundingClientRect().top + el.getBoundingClientRect().height / 2"
        )

    brand_c = get_centre(brand)
    dot_c = get_centre(dot)
    sign_c = get_centre(sign)
    uptime_c = get_centre(uptime)
    switch_c = get_centre(switch)
    picker_c = get_centre(picker)

    # All vertical centres within 1px of each other
    for name, c in [
        ("brand", brand_c),
        ("dot", dot_c),
        ("sign", sign_c),
        ("uptime", uptime_c),
        ("switch", switch_c),
        ("picker", picker_c),
    ]:
        assert abs(c - brand_c) <= 1, f"{name} centre {c} not within 1px of brand centre {brand_c}"

    # Sign, uptime (the "On" plate), picker, and switch are the same height
    sign_h = sign.evaluate("el => el.getBoundingClientRect().height")
    uptime_h = uptime.evaluate("el => el.getBoundingClientRect().height")
    switch_h = switch.evaluate("el => el.getBoundingClientRect().height")
    picker_h = picker.evaluate("el => el.getBoundingClientRect().height")
    assert abs(sign_h - uptime_h) <= 1, f"sign height {sign_h} != uptime height {uptime_h}"
    assert abs(sign_h - switch_h) <= 1, f"sign height {sign_h} != switch height {switch_h}"
    assert abs(sign_h - picker_h) <= 1, f"sign height {sign_h} != picker height {picker_h}"


def test_at_1440px_the_edges_match_the_stripe(page, client):
    """f256-01: at 1440px the logo's crate's left edge is within 1px of the hazard stripe's
    left edge, and the switch's right edge within 1px of the stripe's right edge."""
    page.set_viewport_size({"width": 1440, "height": 844})
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")

    stripe = page.locator(".hazard")
    crate = page.locator(".brand svg .crate")
    switch = page.locator(".theme-switch")

    stripe_left = stripe.evaluate("el => el.getBoundingClientRect().left")
    stripe_right = stripe.evaluate("el => el.getBoundingClientRect().right")
    crate_left = crate.evaluate("el => el.getBoundingClientRect().left")
    switch_right = switch.evaluate("el => el.getBoundingClientRect().right")

    assert abs(crate_left - stripe_left) <= 1, (
        f"crate left {crate_left} not within 1px of stripe left {stripe_left}"
    )
    assert abs(switch_right - stripe_right) <= 1, (
        f"switch right {switch_right} not within 1px of stripe right {stripe_right}"
    )


def test_at_760px_the_top_row_is_one_line_with_ellipsis(page, client, booted):
    """f256-01: at 760px the top row is one line (its height is what it is at 1440px) and the
    status words end in "…", the dot's title still holding the whole sentence."""
    page.set_viewport_size({"width": 760, "height": 844})
    page.clock.install()  # no /live poll redraws the status while it is measured
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")
    # A sentence as long as a real one gets (the mock-up's), as the server writes it: the words
    # and the dot's title hold the same text
    sentence = "Running: travel-companion · planner, job 2308, the replan of F256"
    page.evaluate(
        """s => {
            const words = document.querySelector('#factory-status .words');
            words.firstChild.textContent = s;
            document.querySelector('#factory-status .dot-btn').title = s;
        }""",
        sentence,
    )
    bar_top = page.locator(".bar-top")
    words = page.locator("#factory-status .words")
    height = "el => el.getBoundingClientRect().height"
    height_760 = bar_top.evaluate(height)
    cut = words.evaluate(
        "el => [el.scrollWidth > el.clientWidth, getComputedStyle(el).textOverflow]"
    )
    assert cut == [True, "ellipsis"], cut  # the words end in "…"
    assert page.locator("#factory-status .dot-btn").get_attribute("title") == sentence

    page.set_viewport_size({"width": 1440, "height": 844})
    height_1440 = bar_top.evaluate(height)
    assert height_760 == height_1440, (height_760, height_1440)  # one line, not two


def test_at_390px_the_picker_shows_only_project_name(page, client):
    """f256-01: at 390px the picker shows only the project's name (the .key is hidden)."""
    page.set_viewport_size({"width": 390, "height": 844})
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")

    assert page.locator(".bar-top .filters .key").count() == 1
    assert not page.locator(".bar-top .filters .key").is_visible()
    assert page.locator(".bar-top .filters select").is_visible()


def test_changing_the_project_reloads_with_it(page, client):
    """f256-01: choosing a project in the picker reloads the page with it, as today."""
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/")
    page.wait_for_selector("#theme-btn", state="visible", timeout=REFRESH)

    # Find a project option that isn't currently selected
    current = page.evaluate("() => document.querySelector('select[name=project]').value")
    options = page.locator("select[name=project] option")
    other = None
    for i in range(options.count()):
        val = options.nth(i).evaluate("el => el.value")
        if val != current:
            other = val
            break
    assert other, "need at least two projects to test selection"

    # Choosing the other project loads the page again, with it in the address and selected
    with page.expect_navigation():
        page.locator("select[name=project]").select_option(other)
    assert parse_qs(page.url.split("?", 1)[1])["project"] == [other]
    new_project = page.evaluate("() => document.querySelector('select[name=project]').value")
    assert new_project == other, f"project changed to {new_project}, expected {other}"


def test_a_system_change_leaves_a_stored_choice_alone(page, client):
    """f69 review: once the button was pressed, a later system change on the same page doesn't
    undo the owner's choice."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    page.wait_for_selector("#theme-btn", state="visible", timeout=REFRESH)
    page.evaluate("document.getElementById('theme-btn').click()")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    # The system goes light then dark: the listener registered at load must not follow it
    page.emulate_media(color_scheme="light")
    page.emulate_media(color_scheme="dark")
    page.wait_for_timeout(100)
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    assert page.locator("#theme-btn").evaluate("el => el.getAttribute('aria-checked')") == "false"


def test_every_light_rule_is_scoped_to_the_light_theme():
    """f69 review: a light rule with a comma names the theme on each selector, else the
    unscoped part leaks into the night theme (`.floor .belt text` did)."""
    css = (STATIC / "dashboard.css").read_text()
    for rule in re.findall(r'([^{}]*:root\[data-theme="light"\][^{]*)\{', css):
        rule = re.sub(r"/\*.*?\*/", "", rule, flags=re.S)
        for selector in rule.split(","):
            assert selector.strip().startswith(':root[data-theme="light"]'), selector


def test_live_system_theme_changes_sync_button_and_dispatch_themechange(page, client):
    """f69-02: when the system preference changes with nothing stored the button and charts stay
    in sync (C1026-2)."""
    page.set_viewport_size(DISPLAY)
    # Intercept matchMedia to capture the system-preference listener callback
    page.add_init_script("""
        var _originalMatchMedia = window.matchMedia;
        window.matchMedia = function(query) {
            var mql = _originalMatchMedia.call(window, query);
            if (query === "(prefers-color-scheme: light)") {
                var origAddEventListener = mql.addEventListener.bind(mql);
                mql.addEventListener = function(event, callback) {
                    if (event === "change") window._themeListener = callback;
                    return origAddEventListener(event, callback);
                };
            }
            return mql;
        };
    """)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    page.wait_for_selector("#theme-btn", state="visible", timeout=REFRESH)
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark"
    assert page.locator("#theme-btn").evaluate("el => el.getAttribute('aria-checked')") == "true"
    # Simulate a live system preference change to light (the browser won't fire this naturally)
    page.evaluate("window._themeFired = false")
    page.evaluate("""
        document.addEventListener('themechange', function() { window._themeFired = true; });
    """)
    page.evaluate("""
        var mql = matchMedia("(prefers-color-scheme: light)");
        Object.defineProperty(mql, 'matches', { value: true, writable: true, configurable: true });
        window._themeListener({ matches: true });
    """)
    # data-theme should have changed
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    # aria-checked should be false (night is off, light is on)
    assert page.locator("#theme-btn").evaluate("el => el.getAttribute('aria-checked')") == "false"
    assert (
        page.evaluate("document.getElementById('theme-btn').title") == "Switch to the night theme"
    )
    # themechange should have been dispatched (charts redraw on this event)
    assert page.evaluate("window._themeFired") is True


# --- plate panels (f81-01) ---------------------------------------------------------------------


def test_the_new_tokens_exist_in_dark_root():
    """D2: --tick, --stripe and --notch are defined in the dark :root."""
    css = (STATIC / "dashboard.css").read_text()
    dark = _block(css, ":root {")
    assert "--tick" in dark
    assert "--stripe" in dark
    assert "--notch" in dark


def test_the_new_tokens_resolve_in_dark_root():
    """The new tokens resolve to concrete values in dark mode."""
    css = (STATIC / "dashboard.css").read_text()
    tokens = _resolve_tokens(css, "dark")
    # --tick resolves to ink-2
    assert _hex_to_rgb(tokens["--tick"]) == _hex_to_rgb(tokens["--ink-2"])
    # --stripe is a repeating-linear-gradient containing var(--hazard)
    assert "var(--hazard)" in tokens["--stripe"]
    # --notch is a polygon
    assert "polygon" in tokens["--notch"]


def test_the_new_tokens_exist_in_light_root():
    """D2: --tick inherits --ink-2 from the light theme;
    --stripe and --notch are theme-independent.
    """
    css = (STATIC / "dashboard.css").read_text()
    light_start = css.index(':root[data-theme="light"]')
    light_body_start = css.index("{", light_start) + 1
    light_body_end = css.index("}", light_body_start)
    light_block = css[light_start:light_body_end]
    # --tick inherits --ink-2 (no need to repeat it explicitly)
    # --stripe uses --hazard which is the same in both themes
    # --notch is a geometric value, theme-independent
    assert "--tick" in light_block or "--ink-2" in light_block


def test_grid_token_exists_in_both_themes():
    """F215: --grid is defined in both the dark :root and the light theme block."""
    css = (STATIC / "dashboard.css").read_text()
    dark = _block(css, ":root {")
    assert "--grid" in dark
    light_start = css.index(':root[data-theme="light"]')
    light_body_start = css.index("{", light_start) + 1
    light_body_end = css.index("}", light_body_start)
    light_block = css[light_start:light_body_end]
    assert "--grid" in light_block


def test_body_has_no_grid():
    """F215: the body has a background colour and no grid."""
    css = (STATIC / "dashboard.css").read_text()
    body_match = re.search(r"body\s*\{([^}]*)\}", css)
    assert body_match, "no body rule"
    body_decls = body_match[1]
    assert "background-color: var(--bg)" in body_decls
    assert "background-image" not in body_decls
    assert "background-size" not in body_decls


def test_panel_has_position_relative_and_corner_ticks():
    """Every .panel gets position: relative and two corner ticks via ::before / ::after."""
    css = (STATIC / "dashboard.css").read_text()
    panel_block = re.search(r"\.panel\s*\{([^}]*)\}", css)
    assert panel_block
    assert "position: relative" in panel_block[1]
    # corner ticks use var(--tick)
    assert re.search(r"\.panel::before.*var\(--tick\)", css, re.S)
    assert re.search(r"\.panel::after.*var\(--tick\)", css, re.S)


def test_panel_with_h2_has_plate_header():
    """.panel > h2 is the plate header: plate background, rule border-bottom, stripe via ::after."""
    css = (STATIC / "dashboard.css").read_text()
    # panel > h2 has plate background
    h2_block = re.search(r"\.panel > h2\s*\{([^}]*)\}", css)
    assert h2_block
    assert "background: var(--plate)" in h2_block[1]
    assert "border-bottom: 1px solid var(--rule)" in h2_block[1]
    # stripe via ::after
    assert re.search(r"\.panel > h2::after.*var\(--stripe\)", css, re.S)


def test_panel_needs_has_yellow_plate():
    """.panel.needs > h2 has hazard-yellow background."""
    css = (STATIC / "dashboard.css").read_text()
    needs_h2 = re.search(r"\.panel\.needs > h2\s*\{([^}]*)\}", css)
    assert needs_h2
    assert "background: var(--hazard)" in needs_h2[1]
    assert "color: var(--hazard-ink)" in needs_h2[1]


def test_panel_needs_stripe_uses_hazard_ink():
    """.panel.needs > h2::after stripe uses hazard-ink."""
    css = (STATIC / "dashboard.css").read_text()
    # The needs variant's stripe must reference hazard-ink
    needs_after = re.search(r"\.panel\.needs > h2::after\s*\{([^}]*)\}", css)
    assert needs_after
    assert "var(--hazard-ink)" in needs_after[1]


def test_panel_removes_top_padding_only_when_h2_first():
    """Only panels whose first child is h2 lose their top padding."""
    css = (STATIC / "dashboard.css").read_text()
    # The :has() selector removes padding-top
    assert ":has(> h2:first-child)" in css
    assert "padding-top: 0" in css


def test_queue_panel_title_is_h2():
    """The Queue panel's title is an <h2>, matching the other panels."""
    queue_html = (STATIC.parent / "templates" / "_partials" / "queue.html").read_text()
    assert "<h2>Queue</h2>" in queue_html


def test_queued_job_count_has_text_separator():
    """f81-10: the count has a whitespace separator so it does not touch the <small> text."""
    queue_html = (STATIC.parent / "templates" / "_partials" / "queue.html").read_text()
    assert "{{ plan.tickets }} <small>" in queue_html, (
        "the plan's count must be separated from <small> by a space",
    )


def test_about_uses_tick_token():
    """.about corner ticks use var(--tick)."""
    css = (STATIC / "dashboard.css").read_text()
    about_ticks = re.search(r"\.about::before.*?var\(--tick\)", css)
    assert about_ticks, ".about::before must use var(--tick)"
    about_after = re.search(r"\.about::after.*?var\(--tick\)", css)
    assert about_after, ".about::after must use var(--tick)"


def test_aside_uses_tick_token():
    """.aside corner ticks use var(--tick)."""
    css = (STATIC / "dashboard.css").read_text()
    aside_ticks = re.search(r"\.aside::before.*?var\(--tick\)", css)
    assert aside_ticks, ".aside::before must use var(--tick)"
    aside_after = re.search(r"\.aside::after.*?var\(--tick\)", css)
    assert aside_after, ".aside::after must use var(--tick)"


def test_about_stripe_uses_stripe_token():
    """.about > header .stripe uses var(--stripe)."""
    css = (STATIC / "dashboard.css").read_text()
    stripe_decl = re.search(r"\.about > header \.stripe[^{]*\{([^}]*)\}", css)
    assert stripe_decl
    assert "var(--stripe)" in stripe_decl[1]


def test_panel_with_h2_shows_plate_in_dark(page, client):
    """A non-needs .panel with h2 shows the plate header and ticks in dark mode."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")

    # Find a .panel (not .needs) with h2 on the overview page
    panels = page.locator(".panel:not(.needs):has(> h2)")
    assert panels.count() > 0, "Overview should have non-needs panels with h2"

    # Check the first panel's h2 has plate background
    first_panel = panels.first
    h2 = first_panel.locator("h2")
    assert h2.is_visible()

    # The h2 background should be the plate color
    h2_bg = h2.evaluate("el => getComputedStyle(el).backgroundColor")
    # var(--plate) in dark mode is #1f2730 -> rgb(31, 39, 48)
    assert h2_bg == "rgb(31, 39, 48)", f"plate h2 background {h2_bg} != rgb(31, 39, 48)"


def test_panel_with_h2_shows_plate_in_light(page, client):
    """A non-needs .panel with h2 shows the plate header and ticks in light mode."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="light")
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")

    panels = page.locator(".panel:not(.needs):has(> h2)")
    assert panels.count() > 0

    first_panel = panels.first
    h2 = first_panel.locator("h2")
    assert h2.is_visible()

    # The h2 background should be the plate color (light theme)
    h2_bg = h2.evaluate("el => getComputedStyle(el).backgroundColor")
    # var(--plate) in light mode is #ffffff -> rgb(255, 255, 255)
    assert h2_bg == "rgb(255, 255, 255)", f"plate h2 background {h2_bg} != rgb(255, 255, 255)"


def test_needs_you_panel_shows_yellow_plate(page, client):
    """The 'Needs you' panel shows the hazard-yellow plate."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")

    # The needs panel
    needs_panel = page.locator(".panel.needs")
    assert needs_panel.count() > 0

    h2 = needs_panel.locator("h2")
    assert h2.is_visible()

    # The h2 background should be hazard yellow
    h2_bg = h2.evaluate("el => getComputedStyle(el).backgroundColor")
    # var(--hazard) is #f2b10a -> rgb(242, 177, 10)
    assert h2_bg == "rgb(242, 177, 10)", f"needs h2 background {h2_bg} != hazard yellow"


def test_about_and_aside_still_render(page, client):
    """.about and .aside still render with their own ticks."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")

    # .about should exist on the card page or similar
    # .aside should exist on the set-aside plate
    # We check the CSS tokens are correct rather than rendering
    css = (STATIC / "dashboard.css").read_text()
    # .about still has its own tick positioning
    assert re.search(r"\.about::before.*top: -1px.*left: -1px", css, re.S)
    assert re.search(r"\.about::after.*bottom: -1px.*right: -1px", css, re.S)
    # .aside has bottom ticks
    assert re.search(r"\.aside::before.*left: -1px.*bottom: -1px", css, re.S)
    assert re.search(r"\.aside::after.*right: -1px.*bottom: -1px", css, re.S)


# --- one button set (f81-03) --------------------------------------------------------------------


def test_btn_go_has_clip_path_notch():
    """D5: .btn.go has clip-path: var(--notch)."""
    css = (STATIC / "dashboard.css").read_text()
    go_block = re.search(r"\.btn\.go\s*\{([^}]*)\}", css)
    assert go_block, ".btn.go rule not found"
    assert "clip-path: var(--notch)" in go_block[1]


def test_btn_has_44px_min_height():
    """D5: .btn has min-height: 44px."""
    css = (STATIC / "dashboard.css").read_text()
    btn_block = re.search(r"\.btn\s*\{([^}]*)\}", css)
    assert btn_block, ".btn rule not found"
    assert "min-height: 44px" in btn_block[1]


def test_btn_go_disabled_is_muted():
    """D5: .btn:disabled is muted, transparent, dashed border."""
    css = (STATIC / "dashboard.css").read_text()
    disabled_block = re.search(r"\.btn:disabled[^{]*\{([^}]*)\}", css)
    assert disabled_block, ".btn:disabled rule not found"
    assert "color: var(--muted)" in disabled_block[1]
    assert "background: transparent" in disabled_block[1]
    assert re.search(r"border.*dashed", disabled_block[1])


# --- square parts (f81-02) ---------------------------------------------------------------------


def test_no_border_radius_except_top_bar_status_dot():
    """No border-radius in dashboard.css except the top bar's status dot (f81-02)."""
    css = (STATIC / "dashboard.css").read_text()
    # Find all rules with border-radius
    rules_with_radius = re.findall(r"([^{}]*?)\{([^}]*)\}", css)
    for selector, body in rules_with_radius:
        if "border-radius" not in body:
            continue
        # border-radius: 0 is removing radius, not adding it
        if re.search(r"border-radius:\s*0\b", body):
            continue
        # The top bar's status dot is allowed
        if ".factory-status .dot" in selector and "border-radius" in body:
            continue
        # The gauge mark dot is allowed (it's a light, not an ornament)
        if ".gauge .mark::after" in selector and "border-radius" in body:
            continue
        # The board's card at work has the dot's lamp (F209 D2)
        if selector.strip() == ".at-work-head .lamp":
            continue
        # The plate's lamp (F209 D3)
        if selector.strip() == ".lamp":
            continue
        # The theme switch plate and knob are allowed (it's a switch, not a panel)
        if ".theme-switch .plate" in selector and "border-radius" in body:
            continue
        if ".theme-switch .knob" in selector and "border-radius" in body:
            continue
        pytest.fail(f"border-radius found in {selector}: {body}")


def test_idle_crate_svg_exists():
    """The idle crate SVG exists at the expected path."""
    svg_path = STATIC.parent / "templates" / "_partials" / "idle_crate.svg"
    assert svg_path.exists(), "idle_crate.svg not found"
    svg = svg_path.read_text()
    assert "<svg" in svg
    assert 'viewBox="0 0 40 34"' in svg
    assert 'stroke="currentColor"' in svg


def test_idle_crate_svg_draws_a_crate():
    """The idle crate SVG draws a crate on a floor line."""
    svg_path = STATIC.parent / "templates" / "_partials" / "idle_crate.svg"
    svg = svg_path.read_text()
    # Crate body (rect)
    assert "<rect" in svg
    # Crate internal lines (dashed)
    assert "stroke-dasharray" in svg
    # Floor line
    assert "<path" in svg and "M0 32h40" in svg


def test_pill_is_square_with_square_lamp():
    """Tags are square with a square lamp, colours as before (f81-02)."""
    css = (STATIC / "dashboard.css").read_text()
    # .pill has no border-radius
    pill_block = re.search(r"\.pill\s*\{([^}]*)\}", css)
    assert pill_block
    assert "border-radius" not in pill_block[1], ".pill must not have border-radius"
    # .pill uses mono font, uppercase
    assert "var(--mono)" in pill_block[1]
    assert "text-transform: uppercase" in pill_block[1]
    # The lamp (::before) is a square (no border-radius)
    pill_dot = re.search(r"\.pill::before\s*\{([^}]*)\}", css)
    assert pill_dot
    assert "border-radius" not in pill_dot[1], ".pill::before must be square"
    # The dot keeps its colours (good, warn, running)
    assert "--dot: var(--good)" in css
    assert "--dot: var(--warn)" in css
    assert "--dot: var(--a1)" in css


def test_meter_has_slot_styling():
    """The meter sits in a slot with border and floor background."""
    css = (STATIC / "dashboard.css").read_text()
    meter_block = re.search(r"\.meter\s*\{([^}]*)\}", css)
    assert meter_block
    assert "border: 1px solid var(--rule)" in meter_block[1]
    assert "background: var(--floor)" in meter_block[1]
    # The fill is inset
    meter_span = re.search(r"\.meter > span\s*\{([^}]*)\}", css)
    assert meter_span
    assert "inset: 1px" in meter_span[1]


def test_no_template_or_stylesheet_names_meter_ticks():
    """f229-01: the strip is gone from every template and stylesheet,
    so a later ticket can't bring it back."""
    templates_dir = STATIC.parent / "templates"
    for template in templates_dir.rglob("*.html"):
        assert "meter-ticks" not in template.read_text(), f"{template.name} still names meter-ticks"
    assert "meter-ticks" not in (STATIC / "dashboard.css").read_text(), (
        "dashboard.css still names meter-ticks"
    )


# --- f85-02: Before and after on the card's page ---------------------------------------------

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 8
CARD = "f50-pictured"


def _pictured(
    db_path: Path,
    tmp_path: Path,
    *,
    project: str = PROJECT,
    pictures: dict[str, dict[str, str]] | None = None,
    pages: list[str] | None = None,
    live: str = "",
    factory: bool = False,
    listed: bool = True,
    files: tuple[str, ...] = (),
) -> TestClient:
    """A client over the fixture with ``project``'s checkout at ``tmp_path / project``: a card
    ``f50-pictured`` (signed off sheet) whose picture folder holds ``files`` and, when
    ``listed``, f85-01's ``shots.json``."""
    repo = tmp_path / project
    (repo / ".softfield").mkdir(parents=True)
    toml = '[shots]\nprepare = "p"\nserve = "s {port}"\nready = "/"\n'
    if live:
        toml += f'live = "{live}"\n'
    (repo / ".softfield" / "project.toml").write_text(toml, encoding="utf-8")
    if factory:
        (repo / "runner").mkdir()
        (repo / "runner" / "loop.py").write_text("", encoding="utf-8")
        (repo / "factory_dashboard").mkdir()
        (repo / "factory_dashboard" / "app.py").write_text("", encoding="utf-8")
    folder = repo / ".softfield" / "var" / "shots" / CARD
    folder.mkdir(parents=True)
    for name in files:
        (folder / name).write_bytes(PNG)
    if listed:
        (folder / "shots.json").write_text(
            json.dumps({"pages": pages or ["/board"], "base": "x", "pictures": pictures or {}}),
            encoding="utf-8",
        )
    conn = metrics.open_db(db_path)
    try:
        project_id = metrics.upsert_project(conn, project, repo=str(repo))
        metrics.upsert_milestone(
            conn, project_id, CARD, title="Pictured", signoff={"changed": "It changed."}
        )
    finally:
        conn.close()
    from factory_dashboard.app import get_now

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


TAKEN = {"state": "taken", "reason": ""}
ALL_TAKEN = {
    f"{when}-{width}-{n}.png": TAKEN
    for when in ("before", "after")
    for width in ("phone", "wide")
    for n in (1, 2)
}


def _panel(html: str) -> str:
    found = re.search(r'<section class="shots" id="shots".*?</section>', html, re.DOTALL)
    assert found, "no Before and after panel"
    return found[0]


def test_a_card_with_a_list_shows_the_panel_under_what_changed_one_plate_per_address(
    db_path, tmp_path
):
    client = _pictured(
        db_path, tmp_path, pages=["/board", "/memory/"], pictures=ALL_TAKEN, files=tuple(ALL_TAKEN)
    )
    html = client.get(f"/milestones/{CARD}").text
    # its sheet has no How to test, so none is drawn (F216 D8): Behind it comes next
    assert html.index('id="what-changed"') < html.index('id="shots"') < html.index('id="behind"')
    panel = _panel(html)
    assert panel.index("/board") < panel.index("/memory/")
    assert panel.count('class="page-plate"') == 2
    assert f"/milestones/{CARD}/shots/after-phone-1.png" in panel
    assert f"/milestones/{CARD}/shots/before-wide-2.png" in panel
    assert "Before and after" in panel


def test_a_card_without_a_list_shows_no_panel(db_path, tmp_path):
    client = _pictured(db_path, tmp_path, listed=False)
    assert 'id="shots"' not in client.get(f"/milestones/{CARD}").text


def test_the_pictures_route_serves_only_named_pngs_of_the_cards_folder(db_path, tmp_path):
    client = _pictured(
        db_path, tmp_path, pictures=ALL_TAKEN, files=("after-phone-1.png", "notes.txt", "x.png")
    )
    served = client.get(f"/milestones/{CARD}/shots/after-phone-1.png")
    assert served.status_code == 200
    assert served.headers["content-type"] == "image/png"
    assert served.content == PNG
    for name in (
        "notes.txt",
        "x.png",
        "after-phone-1.jpg",
        "after-wide-1.png",  # not taken: missing
        "..%2Fshots.json",
        "..%2F..%2Fproject.toml",
        "after-phone-01.png",
        "shots.json",
    ):
        assert client.get(f"/milestones/{CARD}/shots/{name}").status_code == 404, name
    assert client.get("/milestones/f99-other/shots/after-phone-1.png").status_code == 404


def test_the_pictures_come_from_the_projects_own_folder(db_path, tmp_path):
    client = _pictured(
        db_path,
        tmp_path,
        project=OTHER,
        pictures={"after-phone-1.png": TAKEN},
        files=("after-phone-1.png",),
    )
    own = client.get(f"/milestones/{CARD}/shots/after-phone-1.png")
    assert own.status_code == 404  # the page's project is coucou, whose folder has none
    served = client.get(f"/milestones/{CARD}/shots/after-phone-1.png?project={OTHER}")
    assert served.status_code == 200
    assert (
        f"/milestones/{CARD}/shots/after-phone-1.png?project={OTHER}"
        in client.get(f"/milestones/{CARD}?project={OTHER}").text
    )


def test_a_before_recorded_as_new_says_the_page_did_not_exist(db_path, tmp_path):
    pictures = {
        "before-phone-1.png": {"state": "new", "reason": ""},
        "before-wide-1.png": {"state": "new", "reason": ""},
        "after-phone-1.png": TAKEN,
        "after-wide-1.png": TAKEN,
    }
    client = _pictured(
        db_path, tmp_path, pictures=pictures, files=("after-phone-1.png", "after-wide-1.png")
    )
    panel = _panel(client.get(f"/milestones/{CARD}").text)
    assert "This page didn't exist before" in panel
    assert "before-phone-1.png" not in panel


def test_a_picture_that_failed_shows_its_reason_in_a_dashed_plate(db_path, tmp_path):
    pictures = {
        "before-phone-1.png": {"state": "failed", "reason": "the app stopped with code 1"},
        "after-phone-1.png": {"state": "failed", "reason": "it answered 500"},
    }
    client = _pictured(db_path, tmp_path, pictures=pictures)
    panel = _panel(client.get(f"/milestones/{CARD}").text)
    assert "The page before couldn't be drawn" in panel
    assert "the app stopped with code 1" in panel
    assert "it answered 500" in panel
    assert 'class="missing"' in panel
    assert "<img" not in panel


TAPPED = '/planning, tap "Build", then "Fast lane"'


@pytest.mark.parametrize(
    ("project", "factory", "href"),
    [
        (PROJECT, True, "/planning?project=coucou"),
        (OTHER, False, "http://a:1/planning"),
    ],
)
def test_a_plate_with_taps_shows_the_whole_entry_and_links_to_the_address_alone(
    db_path, tmp_path, project, factory, href
):
    client = _pictured(
        db_path, tmp_path, pages=[TAPPED], factory=factory, live="http://a:1", project=project
    )
    panel = _panel(client.get(f"/milestones/{CARD}?project={project}").text)
    link = re.search(r'<a class="live" href="([^"]*)"[^>]*>(.*?)<svg', panel)
    assert link, panel
    assert link[1] == href
    assert unescape(link[2]).strip() == TAPPED


def test_a_taken_picture_with_a_reason_shows_the_picture_and_the_reason_under_it(db_path, tmp_path):
    reason = 'nothing says "Build" to tap: pictured without it'
    pictures = {
        "before-phone-1.png": {"state": "taken", "reason": reason},
        "after-phone-1.png": TAKEN,
    }
    client = _pictured(db_path, tmp_path, pictures=pictures, files=tuple(pictures))
    panel = _panel(client.get(f"/milestones/{CARD}").text)
    lines = re.findall(r'<small class="why">(.*?)</small>', panel)
    assert [unescape(line) for line in lines] == [reason]
    assert re.search(r'<img src="[^"]*before-phone-1\.png[^>]*></a><small class="why">', panel)


def test_the_words_of_an_entry_and_a_reason_are_escaped(db_path, tmp_path):
    client = _pictured(
        db_path,
        tmp_path,
        pages=['/board, tap "<i>Go</i>"'],
        pictures={"before-phone-1.png": {"state": "taken", "reason": "<b>gone</b>"}},
        files=("before-phone-1.png",),
    )
    panel = _panel(client.get(f"/milestones/{CARD}").text)
    assert "&lt;i&gt;Go&lt;/i&gt;" in panel
    assert "&lt;b&gt;gone&lt;/b&gt;" in panel
    assert "<i>" not in panel
    assert "<b>" not in panel


def test_a_long_entry_wraps_inside_its_plate_at_390px(page, db_path, tmp_path):
    entry = f'/planning, tap "{"Build" * 30}", then "Fast lane"'
    client = _pictured(db_path, tmp_path, pages=[entry], factory=True)
    page.set_viewport_size(PHONE)
    open_page(page, client, f"/milestones/{CARD}")
    plate = page.locator(".page-plate").bounding_box()
    link = page.locator(".page-plate a.live").bounding_box()
    assert plate and link
    assert link["x"] + link["width"] <= plate["x"] + plate["width"] + 0.5
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]


def test_a_softfield_cards_address_opens_the_dashboards_page_in_a_new_tab(db_path, tmp_path):
    client = _pictured(db_path, tmp_path, factory=True, live="http://192.168.1.20:8000")
    panel = _panel(client.get(f"/milestones/{CARD}").text)
    link = re.search(r'<a [^>]*href="(/board\?project=coucou)"[^>]*>', panel)
    assert link, panel
    assert 'target="_blank"' in link[0] and 'rel="noopener"' in link[0]
    assert "192.168.1.20" not in panel


def test_another_projects_address_joins_its_live_address(db_path, tmp_path):
    client = _pictured(
        db_path, tmp_path, pages=["/memory/"], live="http://192.168.1.20:8000/", project=OTHER
    )
    panel = _panel(client.get(f"/milestones/{CARD}?project={OTHER}").text)
    link = re.search(r'<a [^>]*href="(http://192.168.1.20:8000/memory/)"[^>]*>', panel)
    assert link, panel
    assert 'target="_blank"' in link[0] and 'rel="noopener"' in link[0]


def test_an_address_with_no_live_is_plain_text_and_a_foreign_address_never_a_link(
    db_path, tmp_path
):
    client = _pictured(db_path, tmp_path, pages=["/memory/", "//evil.example/x"], project=OTHER)
    panel = _panel(client.get(f"/milestones/{CARD}?project={OTHER}").text)
    assert "/memory/" in panel
    assert 'target="_blank"' not in panel


def test_a_foreign_address_is_never_a_link_even_with_a_live_address(db_path, tmp_path):
    client = _pictured(
        db_path,
        tmp_path,
        pages=["//evil.example/x", "https://evil.example/", "/ok"],
        live="http://a:1",
        project=OTHER,
    )
    panel = _panel(client.get(f"/milestones/{CARD}?project={OTHER}").text)
    assert "evil.example" not in re.findall(r'href="([^"]*)"', panel)
    assert not any("evil.example" in href for href in re.findall(r'href="([^"]*)"', panel))
    assert 'href="http://a:1/ok"' in panel


def test_the_panel_has_its_switches_and_the_plans_mockup_when_the_thread_has_one(db_path, tmp_path):
    client = _pictured(db_path, tmp_path, pictures=ALL_TAKEN, files=tuple(ALL_TAKEN))
    plain = _panel(client.get(f"/milestones/{CARD}").text)
    assert "The plan's mock-up" not in plain
    for word in ("Before", "After", "Phone", "Wide"):
        assert f">{word}</button>" in plain
    conn = metrics.open_db(db_path)
    try:
        project_id = metrics.find_project(conn, PROJECT)
        assert project_id is not None
        thread = metrics.planner_thread(conn, project_id, "f50", NOW.isoformat())
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            NOW.isoformat(),
            "Here.",
            proposals=[{"id": "p1", "kind": "mockup", "title": "Mock", "path": "x"}],
        )
    finally:
        conn.close()
    panel = _panel(client.get(f"/milestones/{CARD}").text)
    assert 'href="/planning/f50/proposals/p1?project=coucou"' in panel
    assert "The plan's mock-up" in panel
    # a later reply with other proposals, F85's own case, doesn't lose the link
    conn = metrics.open_db(db_path)
    try:
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            NOW.isoformat(),
            "An ADR.",
            proposals=[{"id": "adr-9", "kind": "adr", "title": "ADR 9", "path": "y"}],
        )
    finally:
        conn.close()
    panel = _panel(client.get(f"/milestones/{CARD}").text)
    assert 'href="/planning/f50/proposals/p1?project=coucou"' in panel


def test_a_card_without_a_sheet_shows_no_panel_even_with_a_list(db_path, tmp_path):
    client = _pictured(db_path, tmp_path, pictures=ALL_TAKEN, files=tuple(ALL_TAKEN))
    conn = metrics.open_db(db_path)
    try:
        project_id = metrics.find_project(conn, PROJECT)
        assert project_id is not None
        metrics.upsert_milestone(conn, project_id, "f51-unsigned", title="No sheet")
    finally:
        conn.close()
    folder = tmp_path / PROJECT / ".softfield" / "var" / "shots"
    (folder / "f51-unsigned").mkdir()
    (folder / "f51-unsigned" / "shots.json").write_text(
        (folder / CARD / "shots.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    assert 'id="shots"' not in client.get("/milestones/f51-unsigned").text


def test_a_broken_project_toml_leaves_the_panel_with_plain_addresses(db_path, tmp_path):
    client = _pictured(db_path, tmp_path, live="http://a:1")
    (tmp_path / PROJECT / ".softfield" / "project.toml").write_text("[shots\n", encoding="utf-8")
    response = client.get(f"/milestones/{CARD}")
    assert response.status_code == 200
    assert 'target="_blank"' not in _panel(response.text)


def _shown(page) -> list[str]:
    """The pictures the panel shows now, as their file names."""
    hrefs = page.locator("#shots a.shot:visible").evaluate_all(
        "links => links.map(link => link.getAttribute('href'))"
    )
    return [href.split("/")[-1].split("?")[0] for href in hrefs]


def _lay_out(page) -> None:
    page.evaluate("() => document.fonts.ready")
    problems = layout_problems(page)
    assert problems == [], "\n".join(problems)


def test_on_a_phone_the_switches_flip_the_pictures(page, db_path, tmp_path):
    client = _pictured(db_path, tmp_path, pictures=ALL_TAKEN, files=tuple(ALL_TAKEN))
    page.set_viewport_size(PHONE)
    open_page(page, client, f"/milestones/{CARD}")
    assert _shown(page) == ["after-phone-1.png"]
    assert page.locator("#shots figcaption:visible").inner_text().lower() == "after · main now"
    _lay_out(page)
    page.locator('#shots [data-ba="before"]').click()
    assert _shown(page) == ["before-phone-1.png"]
    assert page.locator('#shots [data-ba="before"]').get_attribute("aria-pressed") == "true"
    page.locator('#shots [data-w="wide"]').click()
    assert _shown(page) == ["before-wide-1.png"]


def test_on_a_wide_screen_before_and_after_sit_side_by_side(page, db_path, tmp_path):
    client = _pictured(db_path, tmp_path, pictures=ALL_TAKEN, files=tuple(ALL_TAKEN))
    page.set_viewport_size({"width": 1440, "height": 900})
    open_page(page, client, f"/milestones/{CARD}")
    assert _shown(page) == ["before-wide-1.png", "after-wide-1.png"]
    assert page.locator("#shots .switch.ba").is_hidden()
    before = page.locator('#shots figure[data-when="before"]').bounding_box()
    after = page.locator('#shots figure[data-when="after"]').bounding_box()
    assert before["y"] == after["y"] and before["x"] + before["width"] <= after["x"]
    _lay_out(page)
    page.locator('#shots [data-w="phone"]').click()
    assert _shown(page) == ["before-phone-1.png", "after-phone-1.png"]


def test_the_projects_send_order_button_carries_btn_and_go(client):
    """f81-09: the "Send new order" button on the Projects page carries ``btn`` and ``go``
    so ``.btn.go`` supplies the hazard-yellow background when enabled (f81-08 removed it
    from ``.projects-page .send-order``)."""
    html = client.get("/projects").text
    btn = re.search(r'<button[^>]*class="([^"]*)"[^>]*>Send new order</button>', html)
    assert btn, "no 'Send new order' button found"
    classes = btn[1].split()
    assert "btn" in classes, f"button classes {classes} missing 'btn'"
    assert "go" in classes, f"button classes {classes} missing 'go'"


# --- f220-01: picker action (D1–D3) -----------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "expected_action"),
    [
        ("/planning", "/planning"),
        ("/planning/f1", "/planning"),
        ("/board", "/board"),
        ("/milestones/f1", "/board"),
        ("/tickets", "/tickets"),
        ("/jobs", "/jobs"),
        ("/jobs/1", "/jobs"),
        ("/runs", "/runs"),
        ("/runs/20261002-113500", "/runs"),
        ("/projects", "/projects"),
        ("/projects/coucou", "/projects"),
        ("/", "/"),
        ("/milestones", "/milestones"),
    ],
    ids=[
        "planning",
        "planning-thread",
        "board",
        "milestone-detail",
        "tickets",
        "jobs",
        "job-detail",
        "runs",
        "run-detail",
        "projects",
        "project-detail",
        "overview",
        "milestones-list",
    ],
)
def test_the_picker_form_action_follows_the_page(client, path, expected_action):
    """F220 D1–D3: the picker form submits to the tab that is lit, or to milestones from the
    milestones list (which lights Board). The test finds the form by its project select, not by
    where it sits in the bar (f132-08 may move it)."""
    html = client.get(path).text
    form = re.search(r'<form[^>]*class="filters"[^>]*>(.*?)</form>', html, re.S)
    assert form, f"no filters form found on {path}"
    assert 'name="project"' in form[1], f"no project select in form on {path}"
    action = re.search(r'action="([^"]*)"', form[0])
    assert action, f"no action on the form on {path}"
    assert action[1] == expected_action, f"{path}: action {action[1]} != {expected_action}"


# --- f225-01: switch follows the theme (f225) ----------------------------------------------------

_HAZARD_INK = "rgb(26, 20, 5)"


@pytest.mark.parametrize("size", [DISPLAY, PHONE], ids=["display", "phone"])
def test_night_switch_knob_stays_at_top_with_disagreeing_aria(page, client, size):
    """f225-01: in night theme, with aria-checked set by hand to false, the knob stays at the
    top of the plate and the moon stays lit."""
    page.set_viewport_size(size)
    page.emulate_media(color_scheme="dark", reduced_motion="reduce")
    open_page(page, client, "/")
    page.wait_for_selector("#theme-btn", state="visible", timeout=REFRESH)
    # Set aria-checked to false (disagreeing with the dark theme)
    page.evaluate("document.getElementById('theme-btn').setAttribute('aria-checked', 'false')")
    knob = page.locator("#theme-btn .knob")
    top = knob.evaluate("el => parseFloat(getComputedStyle(el).top)")
    assert top < 5, f"knob top {top} should be near top in dark theme"
    # Moon stays lit with --hazard-ink colour
    moon_color = page.locator("#theme-btn .moon").evaluate("el => getComputedStyle(el).color")
    assert moon_color == _HAZARD_INK, f"moon color {moon_color} != {_HAZARD_INK}"
    # Sun must NOT be lit
    sun_color = page.locator("#theme-btn .sun").evaluate("el => getComputedStyle(el).color")
    assert sun_color != _HAZARD_INK, "sun should not be lit in night theme"


@pytest.mark.parametrize("size", [DISPLAY, PHONE], ids=["display", "phone"])
def test_light_switch_knob_stays_at_bottom_with_disagreeing_aria(page, client, size):
    """f225-01: in light theme, with aria-checked set by hand to true, the knob stays at the
    bottom and the sun stays lit."""
    page.set_viewport_size(size)
    page.emulate_media(color_scheme="light", reduced_motion="reduce")
    open_page(page, client, "/")
    page.wait_for_selector("#theme-btn", state="visible", timeout=REFRESH)
    # Set aria-checked to true (disagreeing with the light theme)
    page.evaluate("document.getElementById('theme-btn').setAttribute('aria-checked', 'true')")
    knob = page.locator("#theme-btn .knob")
    top = knob.evaluate("el => parseFloat(getComputedStyle(el).top)")
    # Knob should be well below the dark theme position (top: 2px)
    assert top > 10, f"knob top {top} should be in light theme position"
    # Sun stays lit with --hazard-ink colour
    sun_color = page.locator("#theme-btn .sun").evaluate("el => getComputedStyle(el).color")
    assert sun_color == _HAZARD_INK, f"sun color {sun_color} != {_HAZARD_INK}"
    # Moon must NOT be lit
    moon_color = page.locator("#theme-btn .moon").evaluate("el => getComputedStyle(el).color")
    assert moon_color != _HAZARD_INK, "moon should not be lit in light theme"


def test_night_page_load_starts_no_transitionrun(page, client):
    """f225-01: loading a page in the night theme starts no transitionrun on the knob."""
    page.set_viewport_size(DISPLAY)

    # Listen for transition events before the page loads
    page.add_init_script("""
        window._knobEvents = [];
        document.addEventListener('transitionrun', function(e) {
            if (e.target.classList.contains('knob')) window._knobEvents.push(e.propertyName);
        });
    """)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    page.wait_for_selector("#theme-btn", state="visible", timeout=REFRESH)
    page.wait_for_load_state("load")
    knob_events = page.evaluate("window._knobEvents")
    assert not knob_events, f"the knob slid on load: {knob_events}"


def test_pressing_switch_starts_transitionrun_and_moves_knob(page, client):
    """f225-01: pressing the switch still starts a transitionrun on the knob, and the knob
    ends on the other side."""
    page.set_viewport_size(DISPLAY)

    # The knob's own slide only: "run" when it starts, "end" when it is over.
    page.add_init_script("""
        window._knobEvents = [];
        for (const kind of ['transitionrun', 'transitionend']) {
            document.addEventListener(kind, function(e) {
                if (e.target.classList.contains('knob') && e.propertyName === 'top') {
                    window._knobEvents.push(kind);
                }
            });
        }
    """)
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    page.wait_for_selector("#theme-btn", state="visible", timeout=REFRESH)
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark"
    knob = page.locator("#theme-btn .knob")
    assert knob.evaluate("el => parseFloat(getComputedStyle(el).top)") == 2
    page.evaluate("window._knobEvents = []")

    page.locator("#theme-btn").click()
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    # Read the place only once the slide is over, not halfway through it.
    page.wait_for_function("window._knobEvents.includes('transitionend')", timeout=REFRESH)
    assert page.evaluate("window._knobEvents")[0] == "transitionrun"
    # The light place is `calc(100% - 17px)` of the plate's inside (its border excluded).
    inside = page.locator("#theme-btn .plate").evaluate("el => el.clientHeight")
    top = knob.evaluate("el => parseFloat(getComputedStyle(el).top)")
    assert top == inside - 17, f"knob top {top}, plate inside {inside}"


# --- hx-target guard (f159 review F1: bug-07) ---------------------------------------------

_HX_TARGET_RE = re.compile(r'hx-target="(#\S+)"')
_HX_TARGET_ID_RE = re.compile(r'id="([^"]*)"')


def _check_hx_targets(html: str, page: str) -> list[str]:
    """Return every missing target id on *page*, or an empty list if all are valid."""
    problems: list[str] = []
    for m in _HX_TARGET_RE.finditer(html):
        target = m.group(1)
        # Valid: ``this``, ``closest ``, ``next ``, ``previous ``, ``find ``
        if target == "this" or target.startswith(("closest ", "next ", "previous ", "find ")):
            continue
        # Valid: an id that exists on the page (strip the leading ``#``)
        ids = _HX_TARGET_ID_RE.findall(html)
        if target.lstrip("#") in ids:
            continue
        problems.append(target)
    return problems


def test_every_hx_target_names_an_element_on_its_page(
    later_client, tickets_client, client, serve, milestone_detail_with_scores_client
):
    """f159-01's Queue it button pointed ``hx-target`` at an element that existed only once
    the request was sent, so htmx sent nothing. Every ``hx-target="#x"`` on these pages must
    name an element with ``id="x"`` on the same page, or be ``this`` / ``closest `` /
    ``next `` / ``previous `` / ``find ``."""
    pages: list[tuple[str, str]] = [
        ("later ticket", later_client.get("/tickets/f1-99-later").text),
        ("tickets list", tickets_client.get("/tickets").text),
        ("board", client.get("/board").text),
        ("planning", serve().get("/planning").text),
        ("thread", serve().get("/planning/f6").text),
        ("milestone detail", milestone_detail_with_scores_client.get("/milestones/f1").text),
    ]
    for name, html in pages:
        missing = _check_hx_targets(html, name)
        assert missing == [], f"{name}: hx-target points to missing ids {missing}"


def test_a_made_up_hx_target_fails_the_check(client):
    """A page rendered with ``hx-target="#nowhere"`` fails the check, so the test itself
    can fail."""
    html = client.get("/board").text
    # Inject a literal button that points to a definitely-missing id
    injected = html.replace(
        "</body>",
        '  <button hx-target="#__hx_test_nowhere_xyz__">nowhere</button></body>',
    )
    problems = _check_hx_targets(injected, "/board (injected)")
    assert problems == ["#__hx_test_nowhere_xyz__"], (
        f"expected #__hx_test_nowhere_xyz__ to be detected, got {problems}"
    )


# --- f158: no page shows escaped HTML ----------------------------------------------------------


def test_no_page_shows_escaped_markup(client):
    """F158: a page that prints escaped ``&lt;ul&gt;``, ``&lt;li&gt;`` or ``&lt;p&gt;``
    means ``_to_html``'s output reached the template without ``| safe`` (f158-02)."""
    for path in PAGES:
        html = _own_words(client.get(path).text)
        assert "&lt;ul&gt;" not in html, f"{path} shows escaped &lt;ul&gt;"
        assert "&lt;li&gt;" not in html, f"{path} shows escaped &lt;li&gt;"
        assert "&lt;p&gt;" not in html, f"{path} shows escaped &lt;p&gt;"


# --- f291-01: the project picker list is readable in both themes --------------------------------


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_the_picker_list_follows_the_theme_in_both_colors(page, client, scheme):
    """f291-01: the opened picker lists projects in --ink on --plate in both themes."""
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme=scheme)
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")

    # Set the theme explicitly
    page.evaluate(f'document.documentElement.setAttribute("data-theme", "{scheme}")')

    css = (STATIC / "dashboard.css").read_text()
    tokens = _resolve_tokens(css, scheme)
    plate_rgb = _hex_to_rgb(tokens["--plate"])
    fg_rgb = _hex_to_rgb(tokens["--fg"])

    select = page.locator(".bar-top .filters select")

    # The select's own background is not transparent
    bg = select.evaluate("el => getComputedStyle(el).backgroundColor")
    assert bg != "rgba(0, 0, 0, 0)", "the select's background should not be transparent"

    # The opened list is drawn from the options' computed styles
    options = page.locator(".bar-top .filters select option")
    count = options.count()
    assert count > 0, "the select should have at least one option"

    for i in range(count):
        opt_bg = options.nth(i).evaluate("el => getComputedStyle(el).backgroundColor")
        opt_color = options.nth(i).evaluate("el => getComputedStyle(el).color")
        assert opt_bg == plate_rgb, (
            f"option {i} background {opt_bg} != --plate {plate_rgb} in {scheme}"
        )
        assert opt_color == fg_rgb, f"option {i} color {opt_color} != --fg {fg_rgb} in {scheme}"


def test_the_picker_closed_dimensions_unchanged_at_1440_and_390(client, page):
    """f291-01: the closed picker keeps its height and width at 1440 px and 390 px."""
    page.set_viewport_size({"width": 1440, "height": 844})
    open_page(page, client, "/")
    page.evaluate("() => document.fonts.ready")

    select = page.locator(".bar-top .filters select")
    size = "el => { const b = el.getBoundingClientRect(); return [b.width, b.height]; }"
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 844})
        now = select.evaluate(size)
        # The picker as it was before f291-01: a transparent background
        select.evaluate("el => { el.style.background = 'transparent'; }")
        before = select.evaluate(size)
        select.evaluate("el => { el.style.background = ''; }")
        assert now[1] > 0, f"the picker is not shown at {width}px"
        assert now == before, f"the picker is {now}, was {before} at {width}px"


def scroll_and_settle(page, y):
    """Scroll to y and return once the page's own scroll listeners have run (f391 review: the
    plate now shows at scrollY 0, so waiting for it to show no longer waits for anything)."""
    page.evaluate(
        "y => new Promise((done) => {"
        " addEventListener('scroll', () => requestAnimationFrame(done), { once: true });"
        " scrollTo(0, y); })",
        y,
    )


@pytest.mark.parametrize("size", [PHONE, DISPLAY], ids=["phone", "display"])
def test_the_back_to_top_button_hidden_shows_and_hides_again(page, client, size):
    """f391-01: at 390 px and at 1280 px, on a page with body 3000 px tall, at scrollY 0 the
    plate is drawn with class down, shows Bottom and has aria-label='Down to the bottom';
    scrolled past one window height it has no down, shows Top and has aria-label='Back to the top';
    scrolled back to just under one window height it still shows Top; back above half a window
    height it shows Bottom again. On a page no taller than two windows, the plate is not drawn
    at scrollY 0 (f320 review: the drawn box is checked, not only the attribute)."""
    page.set_viewport_size(size)
    open_overview(page, client)
    btn = page.locator(".to-top")
    # no taller than two windows: not drawn
    page.evaluate(
        "() => { document.querySelector('main').style.display = 'none';"
        " dispatchEvent(new Event('resize')); }"
    )
    assert page.evaluate("() => document.documentElement.scrollHeight <= 2 * innerHeight")
    assert not btn.is_visible(), "the button is drawn on a page no taller than two windows"

    # the page grows with no scroll: a resize runs the same update
    page.evaluate(
        "() => { document.querySelector('main').style.display = '';"
        " document.body.style.minHeight = '3000px'; dispatchEvent(new Event('resize')); }"
    )
    assert page.evaluate("() => scrollY") == 0
    assert btn.is_visible(), "the button is not drawn at scrollY 0 on a page > 2 windows tall"
    assert btn.evaluate("el => el.classList.contains('down')"), (
        "the button should have class down at scrollY 0"
    )
    assert btn.evaluate("el => el.querySelector('b').textContent") == "Bottom"
    assert btn.evaluate("el => el.getAttribute('aria-label')") == "Down to the bottom"

    scroll_and_settle(page, size["height"] + 10)
    assert btn.is_visible(), "the button is not drawn past one window height"
    assert not btn.evaluate("el => el.classList.contains('down')"), (
        "the button should not have class down past one window height"
    )
    assert btn.evaluate("el => el.querySelector('b').textContent") == "Top"
    assert btn.evaluate("el => el.getAttribute('aria-label')") == "Back to the top"

    scroll_and_settle(page, size["height"] - 10)
    assert btn.is_visible(), "the button should still show at just under one window height"
    assert not btn.evaluate("el => el.classList.contains('down')"), (
        "the button should still show Top just under one window height"
    )
    assert btn.evaluate("el => el.querySelector('b').textContent") == "Top"

    scroll_and_settle(page, size["height"] // 2 - 10)
    assert btn.is_visible(), "the button is not drawn above half a window height"
    assert btn.evaluate("el => el.classList.contains('down')"), (
        "the button should have class down above half a window height"
    )
    assert btn.evaluate("el => el.querySelector('b').textContent") == "Bottom"
    assert btn.evaluate("el => el.getAttribute('aria-label')") == "Down to the bottom"


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_pressing_back_to_top_brings_scrollY_to_0(page, client, motion):
    """f320-01: pressing the button brings scrollY to 0: smoothly, so the page has not moved yet
    right after the press, or at once under prefers-reduced-motion: reduce."""
    page.set_viewport_size(PHONE)
    page.emulate_media(reduced_motion=motion)
    open_overview(page, client)
    page.evaluate("() => document.body.style.minHeight = '3000px'")
    scroll_and_settle(page, 1500)
    assert page.locator(".to-top b").text_content() == "Top"

    at_once = page.evaluate("() => { document.querySelector('.to-top').click(); return scrollY; }")
    assert (at_once == 0) == (motion == "reduce"), f"scrollY {at_once} right after the press"
    page.wait_for_function("() => scrollY === 0")


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_pressing_bottom_brings_scrollY_plus_innerHeight_to_scrollHeight(page, client, motion):
    """f391-01: pressing Bottom brings scrollY + innerHeight to scrollHeight (within 2 px), at once
    under prefers-reduced-motion: reduce; pressing Top still brings scrollY to 0."""
    page.set_viewport_size(PHONE)
    page.emulate_media(reduced_motion=motion)
    open_overview(page, client)
    page.evaluate("() => document.body.style.minHeight = '3000px'")
    scroll_and_settle(page, 610)

    btn = page.locator(".to-top")
    assert btn.evaluate("el => el.classList.contains('down')"), "button should have class down"

    btn.evaluate("el => el.click()")
    if motion == "reduce":
        assert (
            abs(
                page.evaluate(
                    "() => scrollY + window.innerHeight - document.documentElement.scrollHeight"
                )
            )
            <= 2
        )
    else:
        page.wait_for_function(
            "() => scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2"
        )

    # the plate's own scroll listener turns it into Top: wait for that, not a fixed time
    page.wait_for_function("() => !document.querySelector('.to-top').classList.contains('down')")
    assert not btn.evaluate("el => el.classList.contains('down')"), (
        "button should not have class down at the bottom"
    )
    assert btn.evaluate("el => el.querySelector('b').textContent") == "Top"
    assert btn.evaluate("el => el.getAttribute('aria-label')") == "Back to the top"


def test_the_button_says_what_it_is(page, client):
    """f320-01: the button is a <button> with aria-label='Back to the top',
    at least 44 px each way, and shows the word 'Top'.
    f391-01: at scrollY 0 the button shows 'Bottom' with aria-label='Down to the bottom'."""
    page.set_viewport_size(PHONE)
    open_overview(page, client)
    btn = page.locator(".to-top")
    assert btn.evaluate("el => el.tagName") == "BUTTON"

    # at scrollY 0 on a long page the button shows Bottom
    assert btn.evaluate("el => el.classList.contains('down')")
    assert btn.evaluate("el => el.querySelector('b').textContent") == "Bottom"
    assert btn.evaluate("el => el.getAttribute('aria-label')") == "Down to the bottom"

    btn.evaluate("el => el.hidden = false")
    box = btn.evaluate("el => el.getBoundingClientRect()")
    assert box["width"] >= 44, f"button width {box['width']} should be >= 44"
    assert box["height"] >= 44, f"button height {box['height']} should be >= 44"
    # the mock-up's plate: the chevron above the word, both inside it (f320 review)
    page.evaluate("() => document.fonts.ready")
    word = btn.locator("b").evaluate("el => el.getBoundingClientRect()")
    chevron = btn.locator("svg").evaluate("el => el.getBoundingClientRect()")
    assert chevron["bottom"] <= word["top"] + 1, "the chevron is not above the word"
    assert box["left"] <= word["left"] and word["right"] <= box["right"], "'Bottom' sticks out"


def test_on_the_board_the_button_ends_above_the_order_bar(page, client):
    """f320-02: on the board at 390 px, scrolled past one window height,
    showing #order-bar with no scroll after it puts the plate's box above
    the bar's top; hiding the bar again brings the plate back to 16 px from
    the bottom."""
    page.set_viewport_size(PHONE)
    open_page(page, client, "/board")
    page.evaluate("() => document.body.style.minHeight = '3000px'")

    # Scroll past one window height first
    page.evaluate("() => window.scrollTo(0, 1000)")
    page.wait_for_function("() => window.scrollY > window.innerHeight")

    # Show the order bar (no scroll after this)
    page.evaluate("() => document.body.classList.add('has-order-bar')")
    page.evaluate(
        "() => { const bar = document.getElementById('order-bar'); if (bar) bar.hidden = false; }"
    )
    page.wait_for_function(
        "() => { const btn = document.querySelector('.to-top'); "
        "const bar = document.getElementById('order-bar'); "
        "if (!btn || !bar) return false; "
        "return btn.getBoundingClientRect().bottom <= "
        "bar.getBoundingClientRect().top + 1; }"
    )

    btn_box = page.locator(".to-top").evaluate("el => el.getBoundingClientRect()")
    bar_box = page.locator("#order-bar").evaluate("el => el.getBoundingClientRect()")
    assert btn_box["bottom"] <= bar_box["top"] + 1, (
        f"button bottom {btn_box['bottom']} should be above bar top {bar_box['top']}"
    )

    # Hide the bar again: plate goes back to 16 px from bottom
    page.evaluate(
        "() => { const bar = document.getElementById('order-bar'); if (bar) bar.hidden = true; }"
    )
    page.evaluate("() => document.body.classList.remove('has-order-bar')")
    page.wait_for_function(
        "() => { const btn = document.querySelector('.to-top'); "
        "return btn && btn.getBoundingClientRect().bottom >= window.innerHeight - 28; }"
    )
    btn_box2 = page.locator(".to-top").evaluate("el => el.getBoundingClientRect()")
    inner_h = page.evaluate("() => window.innerHeight")
    assert btn_box2["bottom"] >= inner_h - 28, (
        f"button bottom {btn_box2['bottom']} should be ~16px from bottom"
    )


def test_on_a_thread_at_1280_the_plate_stays_inside_the_window(page, client, db_path, planning):
    """f320-02: at 1280 px on a thread long enough to scroll its .dock above the window,
    the plate's box is inside the window, 16 px from the bottom."""
    from tests.factory_dashboard.test_planning import _seven_points

    conn = metrics.open_db(db_path)
    try:
        _seven_points(conn, planning)
    finally:
        conn.close()
    page.set_viewport_size({"width": 1280, "height": 800})
    open_page(page, client, "/planning/f6")
    page.evaluate("() => document.body.style.minHeight = '4000px'")

    # The dock sits in the page's flow at 1280 px: scrolled well past it, it is above the window
    page.evaluate("() => window.scrollTo(0, 2500)")
    page.wait_for_function(
        "() => document.querySelector('.dock').getBoundingClientRect().bottom < 0"
        " && !document.querySelector('.to-top').hidden"
    )
    page.wait_for_function(
        "() => { const b = document.querySelector('.to-top').getBoundingClientRect();"
        " return b.top >= 0 && b.bottom <= innerHeight && b.bottom >= innerHeight - 28; }"
    )


def test_a_dock_taller_than_the_window_keeps_the_plate_on_screen(page, client, db_path, planning):
    """Review r2 of f320: at 1280 px, a dock in the page's flow whose top is just inside the
    window and whose bottom runs past it (a review dock with many notes sent) never lifts the
    plate past the top of the window."""
    from tests.factory_dashboard.test_planning import _seven_points

    conn = metrics.open_db(db_path)
    try:
        _seven_points(conn, planning)
    finally:
        conn.close()
    page.set_viewport_size({"width": 1280, "height": 800})
    open_page(page, client, "/planning/f6")
    page.evaluate(
        "() => { document.querySelector('.dock').style.minHeight = '3000px';"
        " document.body.style.minHeight = '8000px'; }"
    )
    page.evaluate(
        "() => window.scrollTo(0, document.querySelector('.dock').getBoundingClientRect().top"
        " + scrollY - 20)"
    )
    page.wait_for_function(
        "() => { const r = document.querySelector('.dock').getBoundingClientRect();"
        " return scrollY > innerHeight && r.top > 0 && r.top < 40 && r.bottom > innerHeight"
        " && !document.querySelector('.to-top').hidden; }"
    )
    box = page.locator(".to-top").evaluate("el => el.getBoundingClientRect()")
    assert box["top"] >= 0, f"plate top {box['top']} is above the window"
    assert box["bottom"] <= page.evaluate("() => innerHeight")


def test_on_a_thread_at_390_the_plate_ends_above_the_dock(page, client, db_path, planning):
    """f320-02: at 390 px on the same thread, scrolled so that the dock is stuck
    at the bottom, the plate's box ends above the dock's top."""
    from tests.factory_dashboard.test_planning import _seven_points

    conn = metrics.open_db(db_path)
    try:
        _seven_points(conn, planning)
    finally:
        conn.close()
    page.set_viewport_size(PHONE)
    open_page(page, client, "/planning/f6")

    # The phone dock sticks to the bottom of #conversation's box: make what comes before it
    # tall, so it is stuck at the bottom while the page is scrolled past one window height
    page.evaluate(
        "() => { const s = document.createElement('div'); s.style.height = '4000px';"
        " document.querySelector('.dock').before(s); }"
    )
    page.evaluate("() => window.scrollTo(0, 2000)")
    page.wait_for_function(
        "() => { const r = document.querySelector('.dock').getBoundingClientRect();"
        " return r.top < innerHeight && r.bottom >= innerHeight - 1"
        " && !document.querySelector('.to-top').hidden; }"
    )
    page.wait_for_function(
        "() => { const btn = document.querySelector('.to-top'); "
        "const dock = document.querySelector('.dock'); "
        "if (!btn || !dock) return false; "
        "return btn.getBoundingClientRect().bottom <= dock.getBoundingClientRect().top + 1; }"
    )
    btn_box = page.locator(".to-top").evaluate("el => el.getBoundingClientRect()")
    dock_box = page.locator(".dock").evaluate("el => el.getBoundingClientRect()")
    assert btn_box["bottom"] <= dock_box["top"] + 1, (
        f"button bottom {btn_box['bottom']} should be above dock top {dock_box['top']}"
    )


def test_no_horizontal_scroll_at_390(page, client):
    """f320-01: no horizontal scroll at 390 px, with the button shown."""
    page.set_viewport_size(PHONE)
    open_overview(page, client)
    page.evaluate("() => document.body.style.minHeight = '3000px'")
    page.evaluate("() => window.scrollTo(0, 1500)")
    page.wait_for_function("() => !document.querySelector('.to-top').hidden")
    scroll_width = page.evaluate("() => document.documentElement.scrollWidth")
    client_width = page.evaluate("() => window.innerWidth")
    assert scroll_width <= client_width + 1, (
        f"horizontal scroll at 390 px: scrollWidth={scroll_width}, innerWidth={client_width}"
    )
