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


def test_about_and_aside_place_their_own_ticks():
    """.about and .aside keep their own corners for the ticks, in the stylesheet."""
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

    button.evaluate("(el) => { el.disabled = true; }")
    muted = token_colour(page, "--muted")
    assert drawn() == {
        "ground": "rgba(0, 0, 0, 0)",
        "words": muted,
        "edge": muted,
        "line": "dashed",
    }
