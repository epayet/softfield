import hashlib
import re
import sqlite3
from datetime import timedelta
from html import unescape
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient

from factory_dashboard import app as app_module
from factory_dashboard import web as web_module
from factory_dashboard.app import HOST, PORT, create_app
from factory_dashboard.queries import connect
from factory_dashboard.web import Db
from runner import cli, metrics
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    OPUS,
    ORIGIN,
    PROJECT,
    STATIC,
    write_allowance,
)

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
    ("/tickets", "Tickets"),
]

TABS = [
    "/",  # the three slots (F194 D1), then the sub menu, Queue first (D2)
    "/planning",
    "/board",
    *[p for p, _ in SUB_MENU],
]
# the pages with no tab that still answer: the list since the board (f5-17), Bench from Agents
PAGES = [*TABS, "/milestones", "/bench"]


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


THEMABLE = ["planning.html", "thread.html", "proposal.html"]

_STYLE_ATTR = re.compile(r"""(?<![\w-])style\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)


def _fixed_styles(name: str, source: str) -> list[str]:
    """``file:line: declaration`` for each inline declaration a stylesheet should hold (F81 D6).

    Only ``width``, ``left`` and custom properties may stay in a ``style=``: they are computed
    per item. A Jinja tag splits declarations, so each branch is checked on its own.
    """
    # Jinja expressions hold quotes and semicolons of their own; keep the line count.
    bare = re.sub(r"\{\{.*?\}\}", lambda m: "X" + "\n" * m[0].count("\n"), source, flags=re.S)
    bare = re.sub(r"\{%.*?%\}", lambda m: ";" + "\n" * m[0].count("\n"), bare, flags=re.S)
    problems = []
    for found in _STYLE_ATTR.finditer(bare):
        line = bare.count("\n", 0, found.start()) + 1
        value = found[1] if found[1] is not None else found[2] or found[3] or ""
        for declaration in filter(None, (part.strip() for part in value.split(";"))):
            prop, colon, _ = declaration.partition(":")
            prop = prop.strip()
            if not colon or not (prop in ("width", "left") or prop.startswith("--")):
                problems.append(f"{name}:{line}: {declaration}")
    return problems


@pytest.mark.parametrize("name", THEMABLE)
def test_a_themable_template_has_no_fixed_inline_style(name):
    source = (STATIC.parent / "templates" / name).read_text(encoding="utf-8")
    assert _fixed_styles(name, source) == []
    line = source.count("\n") + 1
    added = source + '\n<p style="color: red">x</p>'
    assert _fixed_styles(name, added) == [f"{name}:{line + 1}: color: red"]


def test_only_computed_inline_styles_pass():
    allowed = (
        '<i style="width: {{ [100, n] | min }}%; left:{{ x }}px"></i>\n'
        '<i style="--c: var({{ colors.get(word, \'--muted\') }})" data-style="a"></i>'
    )
    assert _fixed_styles("t.html", allowed) == []
    refused = (
        '<i style="{{ step }}"></i>\n'
        "<i style='--c: red; min-width: 0'></i>\n"
        '<i style="{% if a %}display: none{% endif %}"></i>\n'
        "<i style=color:red></i>"
    )
    assert _fixed_styles("t.html", refused) == [
        "t.html:1: X",
        "t.html:2: min-width: 0",
        "t.html:3: display: none",
        "t.html:4: color:red",
    ]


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
    app.dependency_overrides[web_module.get_now] = lambda: NOW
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


def test_the_top_bar_says_what_the_factory_does_whichever_project_is_shown(serve):
    """The owner, 2026-10-14: picking a project is for planning and the board; the top bar
    says what the factory does, and its Pause goes to the project whose run it is."""
    html = serve().get("/planning?project=other").text
    assert _status(html) == ("Running: coucou · f1-04-live", "developer", PAUSE)
    assert '"kind": "pause", "project": "coucou"' in html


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
