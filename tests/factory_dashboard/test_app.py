import hashlib
import os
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
from factory_dashboard.app import HOST, PORT, Db, ago, create_app
from factory_dashboard.queries import connect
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
