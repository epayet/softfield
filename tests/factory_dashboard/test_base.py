"""The frame every page shares, ``factory_dashboard/templates/base.html``: the top bar, the
project picker, the menus, the new-version tag, the pause sign, the theme switch and Back to top."""

import itertools
import re
from datetime import datetime, timedelta
from html import unescape
from urllib.parse import parse_qs

import pytest
from fastapi.testclient import TestClient

from factory_dashboard import app as app_module
from factory_dashboard.app import create_app, get_now
from factory_dashboard.queries import connect
from runner import metrics
from tests.factory_dashboard.conftest import (
    NOW,
    OPUS,
    ORIGIN,
    OTHER,
    PROJECT,
    STATIC,
    open_page,
    poll,
)
from tests.factory_dashboard.test_app import (
    ASK,
    PAGES,
    PAUSE_SIGN,
    SUB_MENU,
    TABS,
    _ask,
    _idle,
    _lead_ticket,
    _pause_asked_no_job,
    _pause_asked_with_dev_job,
    _pause_held,
    _pause_held_client,
    _pause_held_planner,
    _planner_running,
    _runner_running,
    _running,
    _setup_held,
    _setup_running,
    _status,
    _stopped,
    _waiting,
)
from tests.factory_dashboard.test_dashboard import _hex_to_rgb, _resolve_tokens
from tests.factory_dashboard.test_overview import REFRESH, lead_replies, open_overview
from tests.layout import DISPLAY, PHONE, layout_problems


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
