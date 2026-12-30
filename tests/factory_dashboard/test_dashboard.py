"""The style sheet, ``factory_dashboard/static/dashboard.css``: its tokens and their contrast,
the plate panels, the button set, the square parts, and templates that use the tokens."""

import contextlib
import re

import pytest

from tests.factory_dashboard.conftest import PROJECT, STATIC, open_page, token_colour
from tests.factory_dashboard.test_app import _pause_asked
from tests.factory_dashboard.test_overview import _plan, open_overview
from tests.layout import DISPLAY, PHONE, layout_problems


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


def test_every_light_rule_is_scoped_to_the_light_theme():
    """f69 review: a light rule with a comma names the theme on each selector, else the
    unscoped part leaks into the night theme (`.floor .belt text` did)."""
    css = (STATIC / "dashboard.css").read_text()
    for rule in re.findall(r'([^{}]*:root\[data-theme="light"\][^{]*)\{', css):
        rule = re.sub(r"/\*.*?\*/", "", rule, flags=re.S)
        for selector in rule.split(","):
            assert selector.strip().startswith(':root[data-theme="light"]'), selector


# --- plate panels (f81-01) ---------------------------------------------------------------------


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


def test_queue_panel_title_is_h2():
    """The Queue panel's title is an <h2>, matching the other panels."""
    queue_html = (STATIC.parent / "templates" / "_partials" / "queue.html").read_text()
    assert "<h2>Queue</h2>" in queue_html


@pytest.mark.parametrize(
    ("tickets", "words"),
    [
        (("f1-05-first",), "1 ticket waiting"),
        (("f1-05-first", "f1-06-second"), "2 tickets waiting"),
    ],
)
def test_queued_job_count_has_text_separator(serve, db_path, tickets, words):
    """f81-10: the count has a whitespace separator so it does not touch the <small> text."""
    _plan(db_path, *((PROJECT, ticket) for ticket in tickets))
    html = serve().get("/").text
    count = re.search(r'<span class="count">(.*?)</span>\s*</p>', html, re.S)
    assert count, "no queue count"
    # As a browser's textContent: tags go and add nothing, so only the page's own spaces remain.
    text = " ".join(re.sub(r"<[^>]+>", "", count[1]).split())
    assert text.startswith(f"{words}: "), text


def _corners(el) -> dict[str, list[str]]:
    """An element's two ticks as drawn: the corner each sits on ("" when it isn't drawn), its four
    border widths (top, right, bottom, left) and its colour."""
    corners: dict[str, list[str]] = el.evaluate(
        """(el) => {
        const read = (p) => { const s = getComputedStyle(el, p);
            const at = (a, b) => s[a] === "-1px" ? a : s[b] === "-1px" ? b : "elsewhere";
            const drawn = s.content !== "none" && s.display !== "none";
            return [drawn ? `${at("top", "bottom")} ${at("left", "right")}` : "",
                    s.borderWidth, ...new Set([s.borderTopColor, s.borderRightColor,
                    s.borderBottomColor, s.borderLeftColor])]; };
        return { before: read("::before"), after: read("::after") };
    }"""
    )
    return corners


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_a_panel_with_h2_draws_its_plate_header_in_both_themes(page, client, scheme):
    """D2: a plain panel's h2 header is filled with --plate, has a 1 px solid --rule line under
    it and a striped ::after with a height, and starts at the panel's top edge; the panel's two
    ticks are in --tick, at its top left and bottom right."""
    page.emulate_media(color_scheme=scheme)
    open_page(page, client, "/")
    panel = page.locator(".panel:has(> h2:first-child):not(.needs)").first
    h2 = panel.locator("> h2")
    assert h2.is_visible()
    header = h2.evaluate(
        """(el) => { const s = getComputedStyle(el); const a = getComputedStyle(el, '::after');
        return { ground: s.backgroundColor,
                 line: `${s.borderBottomWidth} ${s.borderBottomStyle} ${s.borderBottomColor}`,
                 stripe: a.backgroundImage, stripe_height: a.height }; }"""
    )
    assert header["ground"] == token_colour(page, "--plate")
    assert header["line"] == f"1px solid {token_colour(page, '--rule')}"
    assert "linear-gradient" in header["stripe"]
    assert float(header["stripe_height"].removesuffix("px")) > 0
    # the header starts at the panel's top edge: only the panel's 1 px border between them
    assert h2.bounding_box()["y"] - panel.bounding_box()["y"] == 1
    tick = token_colour(page, "--tick")
    corners = _corners(panel)
    assert corners["before"] == ["top left", "2px 0px 0px 2px", tick]
    assert corners["after"] == ["bottom right", "0px 2px 2px 0px", tick]


def test_the_needs_you_panel_wears_the_hazard_plate(page, client):
    """D2: the "Needs you" panel's header is filled with --hazard, its words are --hazard-ink,
    and its stripe is not the other panels' stripe."""
    page.emulate_media(color_scheme="dark")
    open_page(page, client, "/")
    h2 = page.locator(".panel.needs > h2").first
    assert h2.is_visible()
    look = h2.evaluate(
        """(el) => { const s = getComputedStyle(el); const a = getComputedStyle(el, '::after');
        return { ground: s.backgroundColor, words: s.color, stripe: a.backgroundImage }; }"""
    )
    assert look["ground"] == token_colour(page, "--hazard")
    assert look["words"] == token_colour(page, "--hazard-ink")
    plain = page.locator(".panel:has(> h2:first-child):not(.needs) > h2").first
    assert look["stripe"] != plain.evaluate("el => getComputedStyle(el, '::after').backgroundImage")


def test_the_about_plate_places_its_ticks_at_the_top_left_and_bottom_right(
    page, milestone_detail_with_scores_client
):
    """D2: #about's two ticks are in --tick, at its top left and bottom right, and its header
    carries the stripe."""
    open_page(page, milestone_detail_with_scores_client, "/milestones/f10")
    tick = token_colour(page, "--tick")
    corners = _corners(page.locator("#about"))
    assert corners["before"] == ["top left", "2px 0px 0px 2px", tick]
    assert corners["after"] == ["bottom right", "0px 2px 2px 0px", tick]
    stripe = page.locator("#about > header .stripe")
    assert "linear-gradient" in stripe.evaluate("el => getComputedStyle(el).backgroundImage")
    assert stripe.bounding_box()["height"] > 0


def test_the_set_aside_panel_places_its_ticks_at_the_bottom(page, later_client):
    """D2: #aside keeps its own corners for the ticks, both at the bottom, in --tick."""
    open_page(page, later_client, "/tickets/f1-99-later")
    tick = token_colour(page, "--tick")
    corners = _corners(page.locator("#aside"))
    assert corners["before"] == ["bottom left", "0px 0px 2px 2px", tick]
    assert corners["after"] == ["bottom right", "0px 2px 2px 0px", tick]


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


@pytest.mark.parametrize(
    ("address", "panel", "words"),
    [
        ("/", "#now", "Nothing is running."),
        ("/projects", "#projects-now", "Nothing runs now."),
        ("/jobs?milestone=none", "#jobs", "No jobs match"),
        ("/tickets?milestone=none", "#tickets", "No tickets match"),
        ("/bench", "#bench", "Nothing benched yet."),
    ],
)
def test_an_empty_panel_draws_the_idle_crate_beside_its_words(page, serve, address, panel, words):
    """F81: the crate is drawn at its size, left of the words, in the muted ink."""
    open_page(page, serve(live=False), address)
    empty = page.locator(f"{panel} .empty")
    assert empty.inner_text().startswith(words)
    crate, said = empty.locator("svg"), empty.locator("span")
    box, beside = crate.bounding_box(), said.bounding_box()
    assert (box["width"], box["height"]) == (40, 34)
    assert box["x"] + box["width"] <= beside["x"]
    assert crate.evaluate("e => getComputedStyle(e).color") == token_colour(page, "--muted")


def test_no_panel_says_it_is_empty_without_the_crate():
    """F81: an empty panel's words go through ``_partials/empty.html``, never a bare line."""
    bare = re.compile(r'<(?:p|div) class="(?:sub|muted)">(?:No|Nothing) ')
    for template in (STATIC.parent / "templates").rglob("*.html"):
        for section in re.findall(
            r'<section[^>]*class="panel\b[^>]*>.*?</section>', template.read_text(), re.S
        ):
            assert not bare.search(section), f"{template.name}: {bare.search(section)}"


def test_next_in_line_is_a_small_muted_heading(page, serve, db_path):
    """F81: the queue's own heading keeps its look, not the browser's."""
    _plan(db_path, (PROJECT, "f1-05-first"))
    open_page(page, serve(), "/")
    look = page.get_by_role("heading", name="Next in line").evaluate(
        "e => { const s = getComputedStyle(e); return [s.fontSize, s.textTransform, s.color]; }"
    )
    assert look == ["12px", "uppercase", token_colour(page, "--muted")]


def test_tags_are_square_with_a_square_lamp(page, client):
    """D2: a tag (.pill) is square, in capitals and the mono font, with a square lamp of equal
    width and height; the lamp is --good on a passed job, --a1 on a running ticket and --warn on
    a "Needs you" tag."""
    page.set_viewport_size(DISPLAY)

    def drawn(address: str, selector: str, lamp: str) -> None:
        open_page(page, client, address)
        tag = page.locator(selector).first
        assert tag.is_visible()
        look = tag.evaluate(
            """(el) => { const s = getComputedStyle(el); const l = getComputedStyle(el, '::before');
            return { lamp_drawn: l.content !== "none" && l.display !== "none",
                     corner: s.borderRadius, words: s.textTransform, font: s.fontFamily,
                     lamp_width: l.width, lamp_height: l.height, lamp_corner: l.borderRadius,
                     lamp: l.backgroundColor }; }"""
        )
        assert look["lamp_drawn"]
        assert look["corner"] == "0px"
        assert look["words"] == "uppercase"
        assert look["font"].startswith('"JetBrains Mono"')
        assert look["lamp_width"] == look["lamp_height"]
        assert look["lamp_corner"] == "0px"
        assert look["lamp"] == token_colour(page, lamp)

    drawn("/jobs", ".pill.good", "--good")
    drawn("/tickets/f1-04-live", ".pill.running", "--a1")
    drawn("/", "#needs-you .pill.warn", "--warn")


def test_a_meter_sits_its_fill_one_pixel_inside(page, allowance_client):
    """D2: a meter has a 1 px solid --rule edge and a --floor ground, and its fill sits 1 px
    inside it."""
    open_page(page, allowance_client, "/")
    meter = page.locator("#allowance .meter").first
    edge = meter.evaluate(
        """(el) => { const s = getComputedStyle(el);
        return [s.borderTopWidth, s.borderTopStyle, s.borderTopColor, s.backgroundColor]; }"""
    )
    assert edge == ["1px", "solid", token_colour(page, "--rule"), token_colour(page, "--floor")]
    fill = meter.locator("span").first
    m_box, f_box = meter.bounding_box(), fill.bounding_box()
    # the fill sits 1 px inside the edge: the border, then the inset
    assert f_box["x"] - m_box["x"] == 2
    assert f_box["y"] - m_box["y"] == 2
    assert m_box["y"] + m_box["height"] - f_box["y"] - f_box["height"] == 2


def test_no_template_or_stylesheet_names_meter_ticks():
    """f229-01: the strip is gone from every template and stylesheet,
    so a later ticket can't bring it back."""
    templates_dir = STATIC.parent / "templates"
    for template in templates_dir.rglob("*.html"):
        assert "meter-ticks" not in template.read_text(), f"{template.name} still names meter-ticks"
    assert "meter-ticks" not in (STATIC / "dashboard.css").read_text(), (
        "dashboard.css still names meter-ticks"
    )


def test_the_projects_send_order_button_carries_btn_and_go(page, client):
    """f81-09: the "Send new order" button on the Projects page carries ``btn`` and ``go``
    so ``.btn.go`` supplies the hazard-yellow background when enabled (f81-08 removed it
    from ``.projects-page .send-order``). Switched off, it takes the one look of every
    ``.btn`` (F364 D3): no fill, muted words, a dashed muted edge."""
    open_page(page, client, "/projects")
    # the bar is hidden until a project is moved
    page.evaluate("() => { document.querySelector('#order-bar').hidden = false; }")
    button = page.get_by_role("button", name="Send new order")
    assert {"btn", "go"} <= set((button.get_attribute("class") or "").split())

    def drawn() -> dict[str, str]:
        look: dict[str, str] = button.evaluate(
            "(el) => { const s = getComputedStyle(el); return { ground: s.backgroundColor,"
            " words: s.color, edge: s.borderTopColor, line: s.borderTopStyle }; }"
        )
        return look

    enabled = drawn()
    assert enabled["ground"] == token_colour(page, "--hazard")
    assert enabled["words"] == token_colour(page, "--hazard-ink")
    # D5: the cut corner (--notch, a polygon) and a height of at least 44 px for a thumb
    assert button.evaluate("el => getComputedStyle(el).clipPath").startswith("polygon(")
    assert button.evaluate("el => el.getBoundingClientRect().height") >= 44

    button.evaluate("(el) => { el.disabled = true; }")
    muted = token_colour(page, "--muted")
    assert drawn() == {
        "ground": "rgba(0, 0, 0, 0)",
        "words": muted,
        "edge": muted,
        "line": "dashed",
    }
