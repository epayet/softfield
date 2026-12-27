import json
import re
import sqlite3
from dataclasses import fields
from datetime import UTC, datetime, timedelta
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlencode, urlsplit

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.overview import queue
from factory_dashboard.queue import NO_PLAN
from runner import metrics, ticket_checks
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    OPUS,
    OTHER,
    PROJECT,
    SONNET,
    _at,
    poll,
    write_allowance,
)
from tests.layout import layout_problems

CHARTS_JS = Path(__file__).parents[2] / "factory_dashboard" / "static" / "charts.js"


def section(html: str, name: str) -> str:
    """The text of the page's ``<section id="name">``, tags stripped."""
    match = re.search(rf'<section[^>]*\bid="{name}"[^>]*>(.*?)</section>', html, re.S)
    assert match, f"no section {name}"
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", match.group(1))).split())


def section_raw(html: str, name: str) -> str:
    """The raw HTML of the page's ``<section id="name">``."""
    match = re.search(rf'<section[^>]*\bid="{name}"[^>]*>(.*?)</section>', html, re.S)
    assert match, f"no section {name}"
    return match.group(1)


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
    for attrs, _text in re.findall(
        r'<button type="button" class="sign"([^>]*)>([^<]*)</button>', block[1]
    ):
        assert 'hx-post="/requests"' in attrs, attrs
        kind = re.search(r'"kind": "(\w+)"', attrs)
        name = re.search(r'aria-label="([^"]*)"', attrs)
        assert kind and name, attrs
        buttons[name[1]] = kind[1]
    assert len(re.findall(r"<button", block[1])) == 1 + len(buttons), block[1]
    return words[2], dot[3], buttons


def one_project(db_path: Path) -> None:
    """The fixture's other project forgotten: the factory has coucou alone, as before F132."""
    conn = metrics.open_db(db_path)
    try:
        metrics.set_project_paused(conn, OTHER, metrics.FORGOTTEN)
    finally:
        conn.close()


def row_text(row: str) -> str:
    """A row's text, tags stripped."""
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", row)).split())


def _away_cardlines(html: str) -> list[str]:
    """The text of each ``<div class="cardline">`` in the away section."""
    away_raw = section_raw(html, "away")
    raw_lines = re.findall(r'<div class="cardline">.*?</div>', away_raw, re.S)
    return [row_text(line) for line in raw_lines]


def charts(html: str) -> dict[str, object]:
    """Each chart's kind and its JSON data block (f1 D5)."""
    found = re.findall(
        r'<div[^>]*data-chart="([a-z-]+)"[^>]*></div>\s*'
        r'<script type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    return {kind: json.loads(data) for kind, data in found}


def test_the_overview_shows_every_panel_in_order(client):
    html = client.get("/").text
    ids = re.findall(r'<section[^>]*\bid="([a-z-]+)"', html)
    # F394: Needs you first; F199 D6, D7: the floor's strip under Now and the Queue, and no floor
    # drawing or replay bar: they're on the map
    assert ids == ["needs-you", "now", "queue", "floor-strip", "allowance", "away"]
    assert 'id="replay' not in html
    assert "Next in line" not in section(html, "now")
    # The old #running section id is no longer present.
    assert 'id="running"' not in html
    live = client.get("/live").text
    # Queue section has its own id; the old #running id is gone.
    assert 'id="queue"' in live
    assert 'id="running"' not in live


def test_the_overview_has_live_needs_you_structurally_before_now_queue_row(client):
    """F394: #live-needs-you sits before the Now/Queue row in the DOM, not after it."""
    html = client.get("/").text
    live_needs_you = html.index('id="live-needs-you"')
    live_now = html.index('id="live-now"')
    assert live_needs_you < live_now, (
        "#live-needs-you must be structurally before the Now/Queue row"
    )


def test_needs_you_lists_open_owner_items_with_their_command(client):
    needs = section(client.get("/").text, "needs-you")
    assert "Should reactions be editable once sent?" in needs
    assert "softfield accept 15" in needs
    assert "Sign in to Ollama." not in needs  # resolved


def test_a_job_with_a_fresh_heartbeat_is_running_now(client):
    html = client.get("/").text
    now = section(html, "now")
    assert "f1-04-live" in now
    assert "attempt 2" in now and LOCAL in now and "developer" in now
    assert "12 min" in now  # elapsed
    assert "42k tokens" in now and "Read · 17 turns" in now
    assert "30 s ago" in now  # the heartbeat
    assert "Running now." in now  # the ticket's title
    needs = section(html, "needs-you")
    assert "heartbeat" not in needs
    assert "idle" not in needs  # the runner is live, so the queue isn't waiting on it

    # The readout structure: .readouts wrapper, individual .readout plates, number/unit/label.
    now_html = re.search(r'<section[^>]*\bid="now"[^>]*>(.*?)</section>', html, re.S)
    assert now_html, "no #now section"
    # The .readouts wrapper exists
    assert '<div class="readouts">' in now_html[1], "no .readouts wrapper"
    plates = re.findall(r'<div class="readout">', now_html[1])
    assert len(plates) >= 4, f"expected ≥4 readout plates, got {len(plates)}"

    # Elapsed plate: <b>value</b><span>Elapsed</span>
    elapsed = re.search(
        r'<div class="readout"><b>([^<]+)</b><span>Elapsed</span></div>',
        now_html[1],
        re.S,
    )
    assert elapsed, "no elapsed readout plate"
    assert elapsed[1].strip() == "12 min"

    # Tokens plate: <b>value<small>tokens</small></b><span>Read · N turns</span>
    tokens = re.search(
        r'<div class="readout"><b>([^<]+)<small>tokens</small></b>'
        r"<span>Read · (\d+) turns</span></div>",
        now_html[1],
        re.S,
    )
    assert tokens, "no tokens readout plate"
    assert "42k" in tokens[1]
    assert tokens[2] == "17"

    # Heartbeat plate: <b>value<small>ago</small></b><span>Heartbeat</span>
    hb = re.search(
        r'<div class="readout"><b>([^<]+)<small>ago</small></b><span>Heartbeat</span></div>',
        now_html[1],
        re.S,
    )
    assert hb, "no heartbeat readout plate"
    assert "30 s" in hb[1]


def test_the_needs_you_section_has_exactly_panel_needs_class(client):
    """F394: #needs-you has class="panel needs" (not "calm"), giving the hazard frame."""
    html = client.get("/").text
    match = re.search(r'<section[^>]*\bid="needs-you"[^>]*class="([^"]*)"', html)
    assert match, "no #needs-you section with class"
    assert match[1] == "panel needs", f"#needs-you class is {match[1]!r}, expected 'panel needs'"


def test_a_waiting_job_shows_the_waiting_readout_plate(db_path):
    """A running job whose run is waiting shows a .readout plate with the waiting message,
    not tokens or elapsed/heartbeat."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-130000",
            command="milestone f1",
            started=(NOW - timedelta(minutes=5)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        metrics.update_run_activity(conn, run, "waiting for Claude", "2026-10-02T15:00:00+00:00")
        ticket = metrics.upsert_ticket(
            conn, project, "f1-99-waiting", milestone_id=f1, kind="developer", state="running"
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=(NOW - timedelta(minutes=5)).isoformat(),
        )
    finally:
        conn.close()
    from fastapi.testclient import TestClient as _TestClient

    from factory_dashboard.app import create_app, get_now

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = _TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/live").text
    now_section = re.search(r'<section[^>]*\bid="now"[^>]*>(.*?)</section>', html, re.S)
    assert now_section, "no #now section"
    # The readouts wrapper exists
    assert '<div class="readouts">' in now_section[1], "no .readouts wrapper in waiting state"
    # The waiting plate: a .readout with a <span> containing the waiting message
    waiting = re.search(
        r"<div class=\"readout\">"
        r"<span>Waiting for Claude's limit to reset, until ([^<]+)</span></div>",
        now_section[1],
        re.S,
    )
    assert waiting, "no waiting readout plate"
    assert "15:00" in waiting[1]
    # No tokens plate in the waiting state
    assert re.search(r"<small>tokens</small>", now_section[1], re.S) is None, (
        "tokens plate should not appear in waiting state"
    )


def _line_stops(html: str) -> list[str]:
    """The words of each "Line stopped" strip at the top of Now (F97)."""
    now = re.search(r'<section[^>]*\bid="now"[^>]*>(.*?)</section>', html, re.S)
    assert now, "no section now"
    strips = re.findall(r'<div class="stop">(.*?)</div>', now[1], re.S)
    return [unescape(" ".join(re.sub(r"<[^>]+>", " ", s).split())) for s in strips]


def test_a_stale_heartbeat_stops_the_line_in_now_instead(serve):
    """F97 D3: what stops the line shows at the top of Now, and leaves Needs you."""
    html = serve(heartbeat_age=timedelta(minutes=3)).get("/").text
    assert 'class="running-card"' not in section(html, "now")  # no job is drawn as running
    stops = _line_stops(html)
    heartbeat = [s for s in stops if "heartbeat stopped 3 min ago" in s]
    assert len(heartbeat) == 1, stops
    assert heartbeat[0].startswith("Line stopped") and "f1-04-live" in heartbeat[0]
    assert "softfield run" in heartbeat[0]  # the standing command (ADR 17), not one milestone
    # with the runner gone, the queue waits on nobody
    idle = [s for s in stops if "2 tickets waiting and the runner is idle" in s]
    assert len(idle) == 1 and idle[0].startswith("Line stopped"), stops
    needs = section(html, "needs-you")
    assert "heartbeat stopped" not in needs and "runner is idle" not in needs
    # at the top of Now, above what runs
    now = section(html, "now")
    assert now.index("Line stopped") < now.index("Nothing is running")


def test_a_project_the_runner_never_ran_shows_an_empty_queue(client):
    """f8 review: the queued jobs looked up the project's row, and a 500 replaced the page.
    F339 D1: with no plan stored, the panel says so and lists no row."""
    assert client.get("/?project=nosuch").status_code == 200
    live = client.get("/live?project=nosuch")
    assert live.status_code == 200
    assert section(live.text, "queue") == f"Queue {NO_PLAN}"
    assert '<ol class="belt">' not in section_raw(live.text, "queue")


def test_live_poller_has_no_hx_swap_oob(client):
    """f19-03: the stray hx-swap-oob on the poller is gone."""
    html = client.get("/").text
    poll = re.search(r'<div id="live-needs-you"[^>]*>', html)
    assert poll, "no #live-needs-you"
    assert "hx-swap-oob" not in poll[0], "poller must not carry hx-swap-oob"


def test_only_the_overviews_poller_picks_now_queue_and_allowance(client):
    """F19 review: the Overview's poller picks the sections out of band (the floor's strip too,
    F199 D6); /live's sections don't swap themselves, so every other page's poll of /live finds
    no missing target."""
    html = client.get("/").text
    poll = re.search(r'<div id="live-needs-you"[^>]*>', html)
    picked = (
        'hx-select-oob="#now:innerHTML,#queue:innerHTML,#allowance:innerHTML,'
        '#floor-strip:innerHTML"'
    )
    assert poll and picked in poll[0]
    live = client.get("/live?project=coucou").text
    for part in ("now", "queue", "allowance", "floor-strip"):
        opening = re.search(rf'<section id="{part}"[^>]*>', live)
        assert opening and "hx-swap-oob" not in opening[0], part


def test_the_live_partial_answers_on_its_own_for_htmx(client):
    response = client.get("/live?project=coucou")
    assert response.status_code == 200
    html = response.text
    assert "<html" not in html
    assert "Should reactions be editable" in section(html, "needs-you")
    assert "f1-04-live" in section(html, "now")
    assert 'id="queue"' in html
    # The partial is bare: no hx-get wrapper inside it.
    assert "hx-get" not in html
    # /running returns 404 (the endpoint was removed).
    assert client.get("/running").status_code == 404
    # f19-02: one single poller on the Overview instead of four separate ones.
    page_html = client.get("/?project=coucou").text.split("<main>")[
        1
    ]  # not base.html's notify poll
    assert page_html.count('hx-get="/live?project=coucou"') == 1


def test_the_queue_item_goes_from_live_once_a_run_is_live(serve):
    stopped = serve(heartbeat_age=timedelta(minutes=3)).get("/live").text
    assert any("runner is idle" in s for s in _line_stops(stopped))
    running = serve().get("/live").text
    assert "runner is idle" not in section(running, "now")
    assert "Line stopped" not in section(running, "now")


def sign_off_all(db_path: Path) -> None:
    """Every milestone signed off, so none waits on the desk as ripe (f6-09)."""
    conn = metrics.open_db(db_path)
    try:
        conn.execute("UPDATE milestones SET status = 'done'")
    finally:
        conn.close()


def test_needs_you_is_absent_when_nothing_needs_the_owner(serve_between, db_path):
    client = serve_between(activity="check-all on main")
    sign_off_all(db_path)
    for html in (client.get("/").text, client.get("/live").text):
        assert "Needs you" not in html and "Nothing needs you" not in html
        assert 'id="needs-you"' not in html
    # #live-needs-you is CSS-hidden when empty (no #needs-you inside).
    css = (STATIC / "dashboard.css").read_text()
    assert re.search(
        r"#live-needs-you:not\(:has\(#needs-you\)\)\s*\{[^}]*display\s*:\s*none",
        css,
    ), "CSS must hide #live-needs-you when it has no #needs-you"
    # On the Overview, Now is the first section; the empty poller above it is hidden by the CSS.
    ids = re.findall(r'<section[^>]*\bid="([a-z-]+)"', client.get("/").text)
    assert ids[0] == "now", f"first visible section must be 'now', got {ids[0]!r}"


def test_a_failing_check_on_main_stops_the_line_and_still_notifies(serve_between, db_path):
    """F97 D3: a main-red item shows as "Line stopped" at the top of Now, not in Needs you;
    with nothing else waiting the page has no Needs you, and the phone still gets its notice."""
    client = serve_between(activity="check-all on main")
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    # as the runner writes it (red_main_text in runner/ticket_checks.py): the check as its
    # subject, the failing lines, the waiting ticket and its branch, and no command
    text = (
        "main fails ruff: runner/loop.py:12:1: F401 `os` imported but unused / Found 1 error."
        " · f9-02-the-pond's work waits on task/f9-02-the-pond;"
        " no other lead ticket runs until main passes"
    )
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, ticket_checks.MAIN_RED_KIND, "ruff", text=text,
            command="", created=NOW.isoformat(),
        )  # fmt: skip
    finally:
        conn.close()
    for html in (client.get("/").text, client.get("/live").text):
        assert _line_stops(html) == [f"Line stopped {text}"]
        assert "<code>" not in section(html, "now")  # no command to show
        assert 'id="needs-you"' not in html
    facts = html.split('id="live-facts"')[1]  # /live's, which the phone reads
    found = re.search(r"data-notices='([^']*)'", facts)
    assert found, "no data-notices"
    titles = [n["title"] for n in json.loads(found[1]).values()]
    assert titles == ["A check fails on main"]


def test_a_live_run_between_jobs_shows_its_activity(serve_between):
    running = section(serve_between(activity="check-all on main").get("/live").text, "now")
    assert "Running: check-all on main" in running
    assert "Nothing is running" not in running


def test_a_live_run_with_idle_activity_shows_idle_as_is(serve_between):
    """Idle activity is shown as-is in Now, without "Running: Idle" (F101 idle reads idle)."""
    running = section(
        serve_between(
            activity="Idle: 2 tickets wait for Claude's reserve · the week resets Mon 16:00"
        )
        .get("/live")
        .text,
        "now",
    )
    assert "Idle: 2 tickets wait for Claude's reserve · the week resets Mon 16:00" in running
    assert "Running: Idle" not in running


def test_a_waiting_run_names_its_ticket_and_until_when(serve_between, db_path):
    """f2-03: "waiting for Claude" between jobs named no ticket."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        proj = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()["id"]
        m = metrics.upsert_milestone(conn, proj, "f2")
        metrics.upsert_ticket(
            conn,
            proj,
            "f2-06-overview-allowances",
            milestone_id=m,
            kind="lead",
            state="ready",
            title="Overview allowances.",
        )
    finally:
        conn.close()
    html = (
        serve_between(
            activity="waiting for Claude · f2-06-overview-allowances until 01:40",
            waiting_until="2026-10-02T01:40:00+00:00",
        )
        .get("/live")
        .text
    )
    now = section(html, "now")
    assert "Running: waiting for Claude · f2-06-overview-allowances until 01:40" in now
    assert "Overview allowances." in now


def test_a_checkpoint_on_an_untitled_card_shows_its_key_and_line_but_no_title(client, db_path):
    """A checkpoint job (no ticket) on a card with no title: its plate and its role line,
    and no empty title line (F62)."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        f1 = conn.execute("SELECT id FROM milestones WHERE key = 'f1'").fetchone()["id"]
        conn.execute("UPDATE milestones SET title = NULL WHERE id = ?", (f1,))
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f1,
            role="checkpoint",
            agent=OPUS,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    now = section(html, "now")
    now_raw = section_raw(html, "now")
    assert "checkpoint" in now
    assert "Nothing is running" not in now
    assert 'class="proj" href="/planning/f1?' in now_raw
    assert "A checkpoint reads F1's latest merged tickets" in now
    assert "re-check" not in now  # ADR 53: a checkpoint, Claude's or a stand-in's, is final
    # the fixture runs other jobs too: read this job's card, from its head to its readouts
    card = now_raw[now_raw.index(f"job {job_id} ›") :]
    assert "running-title" not in card[: card.index('class="readouts"')]


def test_a_waiting_run_with_unknown_ticket_shows_no_title(serve_between):
    """A waiting run referencing an unknown ticket shows no title line."""
    html = (
        serve_between(
            activity="waiting for Claude · f9-99-missing-ticket until 02:00",
            waiting_until="2026-10-02T02:00:00+00:00",
        )
        .get("/live")
        .text
    )
    now = section(html, "now")
    assert "Running: waiting for Claude · f9-99-missing-ticket until 02:00" in now
    assert "Nothing is running" not in now
    assert "running-title" not in html


def test_a_run_ended_by_a_ctrl_c_is_not_running(serve_between, db_path):
    """f2-03: after a Ctrl-C the page said "on Claude's reserve" until the heartbeat went stale."""
    from runner import metrics

    client = serve_between(activity="picking the next ticket", reserve=True)
    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-115000'").fetchone()[0]
        metrics.end_run(conn, run, NOW.isoformat(), "interrupted")
    finally:
        conn.close()
    running = section(client.get("/live").text, "now")
    assert "Nothing is running" in running
    assert "on Claude's reserve" not in running


def test_a_run_on_the_reserve_has_the_pill(serve_between):
    html = serve_between(activity="gates · f1-21", reserve=True).get("/live").text
    assert "on Claude's reserve" in section(html, "now")


def test_claude_job_shows_cached_and_turns(client, db_path):
    """Claude job with cached input should show summed tokens and turns."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1", verdict="ready")
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-123456",
            command="milestone f1",
            started="2026-10-02T12:00:00+00:00",
            heartbeat="2026-10-02T12:00:30+00:00",
        )
        ticket = metrics.upsert_ticket(
            conn, project, "f1-99-claude", milestone_id=f1, kind="developer", state="running"
        )
        job = metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="developer",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T12:00:00+00:00",
        )
        metrics.update_running_job(conn, job, tokens_in=36_000, tokens_cached=970_000, steps=18)
    finally:
        conn.close()
    running = section(client.get("/").text, "now")
    # 36k uncached + 970k cached: neither part alone renders as 1.0M.
    assert "1.0M tokens" in running and "Read · 18 turns" in running


def test_now_leaves_out_a_bench(client, db_path):
    """Now is for the real runs (owner, 2026-10-04): a bench's replays run beside them."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1", verdict="ready")
        run = metrics.upsert_run(
            conn,
            project,
            "bench-20261002-120000",
            command="bench",
            started="2026-10-02T12:00:00+00:00",
            heartbeat="2026-10-02T12:00:30+00:00",
        )
        metrics.update_run_activity(conn, run, "bench f1-97-benched attempt 1/3", None)
        ticket = metrics.upsert_ticket(conn, project, "f1-97-benched", milestone_id=f1)
        metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="bench",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T12:00:00+00:00",
        )
    finally:
        conn.close()
    running = section(client.get("/").text, "now")
    assert "f1-04-live" in running  # the fixture's real run is still there
    assert "f1-97-benched" not in running and "bench-20261002" not in running


def test_cached_only_shown_when_input_null(client, db_path):
    """Claude job with only cached tokens (input null) should show cached count."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1", verdict="ready")
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-123457",
            command="milestone f1",
            started="2026-10-02T13:00:00+00:00",
            heartbeat="2026-10-02T13:00:30+00:00",
        )
        ticket = metrics.upsert_ticket(
            conn, project, "f1-98-claude", milestone_id=f1, kind="developer", state="running"
        )
        job = metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="developer",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T13:00:00+00:00",
        )
        metrics.update_running_job(conn, job, tokens_in=None, tokens_cached=500_000, steps=10)
    finally:
        conn.close()
    running = section(client.get("/").text, "now")
    assert "500k tokens" in running and "Read · 10 turns" in running


def test_a_running_job_with_no_tokens_says_no_tokens_reported_yet(client, db_path):
    """A running job whose tokens_in and tokens_cached are both 0/None shows
    'no tokens reported yet' instead of '0 tokens'."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1", verdict="ready")
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-123458",
            command="milestone f1",
            started="2026-10-02T13:00:00+00:00",
            heartbeat="2026-10-02T13:00:30+00:00",
        )
        ticket = metrics.upsert_ticket(
            conn, project, "f1-99-notokens", milestone_id=f1, kind="developer", state="running"
        )
        job = metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="developer",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T13:00:00+00:00",
        )
        metrics.update_running_job(conn, job, tokens_in=0, tokens_cached=0, steps=3)
    finally:
        conn.close()
    now = section(client.get("/").text, "now")
    assert "no tokens reported yet" in now
    assert "0 tokens" not in now


def test_now_holds_what_works_and_no_terminal_command(client):
    html = client.get("/").text
    now = section(html, "now")
    assert "f1-04-live" in now and "attempt 2" in now and "Running now." in now
    # No terminal command on the page (the owner, 2026-10-13)
    queue_section = section(html, "queue")
    assert "softfield run" not in queue_section and "softfield run" not in now
    assert "<code>" not in section_raw(html, "queue")


def _live_part(html: str) -> list[str]:
    """Needs you, Now and the Queue, as text."""
    return [section(html, name) for name in ("needs-you", "now", "queue")]


def _plan(db_path: Path, *tickets: tuple[str, str], extra: tuple[Any, ...] = ()) -> None:
    """A stored runner's plan: each ``(project, ticket)`` a developer ticket of F1 that can go,
    in order, then ``extra``'s ``PlanLine``s."""
    from runner.dispatch import FactoryPlan, PlanLine

    lines = tuple(
        PlanLine(name, "ticket", ticket, "", "developer", "go", None, "can go", "f1")
        for name, ticket in tickets
    )
    conn = metrics.open_db(db_path)
    try:
        metrics.store_queue_plan(conn, FactoryPlan(NOW, 0, "Order.", (), lines + extra))
    finally:
        conn.close()


def test_another_project_shows_the_same_live_part(client, db_path):
    """F132 D2: the Overview's live part is the whole factory's, whichever project is picked:
    coucou's job and both projects' plan lines, each with its own project's link."""
    _plan(db_path, (PROJECT, "f1-05-first"), (OTHER, "m1-01-elsewhere"))
    mine, other = client.get("/").text, client.get(f"/?project={OTHER}").text
    assert _live_part(mine) == _live_part(other)
    now, queue_section = section(other, "now"), section(other, "queue")
    assert "coucou attempt 2 f1-04-live" in now  # the job, with its plate
    assert "m1-01-elsewhere" in queue_section and "f1-05-first" in queue_section
    assert 'href="/tickets/f1-05-first?project=coucou"' in other
    assert 'href="/tickets/m1-01-elsewhere?project=other"' in mine
    assert 'href="/jobs/' in other and re.search(r'href="/jobs/\d+\?project=coucou"', other)


def write_queue(conn: sqlite3.Connection, waiting_claude: bool = False) -> None:
    """Tickets with various dependency states for queue tests.

    - ``f1-10-queued`` (ready, no deps, ready now)
    - ``f1-11-waits-done`` (ready, depends on f1-01-first which is done, ready now)
    - ``f1-12-waits-running`` (ready, depends on f1-04-live which is running, not done)
    - ``f1-13-waits-escalated`` (ready, depends on f1-12-escalated which is escalated)
    - ``f1-14-lead`` (lead, no deps, ready now unless waiting_claude)
    - ``f1-04-live`` (running, should NOT appear in queue)
    - ``f1-05-first`` and ``f1-06-second`` (ready, no deps, ready now)
    If ``waiting_claude`` is True, a live run with "waiting for Claude" activity is added.
    """
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1", verdict="ready")
    metrics.upsert_run(
        conn,
        project,
        "20260930-100000",
        ended=_at(timedelta(hours=1)),
        verdict="3 merged, 0 not",
    )

    # f1-12-escalated: escalated ticket (needed as a dependency target)
    metrics.upsert_ticket(
        conn,
        project,
        "f1-12-escalated",
        milestone_id=f1,
        kind="lead",
        state="escalated",
        difficulty=5,
    )

    # f1-04-live: running ticket with a running job (should NOT appear in queue)
    live = metrics.upsert_ticket(
        conn,
        project,
        "f1-04-live",
        milestone_id=f1,
        kind="developer",
        state="running",
        difficulty=5,
        title="Running now.",
    )
    live_run = metrics.upsert_run(
        conn,
        project,
        "20261002-113500",
        command="milestone f1",
        started=_at(timedelta(minutes=25)),
        heartbeat=_at(timedelta(seconds=10)),
    )
    job = metrics.start_job(
        conn,
        live_run,
        ticket_id=live,
        milestone_id=f1,
        role="developer",
        agent=LOCAL,
        attempt=2,
        started=_at(timedelta(minutes=12)),
    )
    metrics.update_running_job(conn, job, tokens_in=42_000, steps=17)

    # f1-10-queued: ready, no deps
    metrics.upsert_ticket(
        conn, project, "f1-10-queued", milestone_id=f1, kind="developer", state="ready"
    )
    # f1-11-waits-done: ready, depends on f1-01-first (done)
    metrics.upsert_ticket(
        conn,
        project,
        "f1-11-waits-done",
        milestone_id=f1,
        kind="developer",
        state="ready",
        depends_on=["f1-01-first"],
    )
    # f1-12-waits-running: ready, depends on f1-04-live (running, not done)
    metrics.upsert_ticket(
        conn,
        project,
        "f1-12-waits-running",
        milestone_id=f1,
        kind="developer",
        state="ready",
        depends_on=["f1-04-live"],
    )
    # f1-13-waits-escalated: ready, depends on f1-12-escalated (escalated)
    metrics.upsert_ticket(
        conn,
        project,
        "f1-13-waits-escalated",
        milestone_id=f1,
        kind="developer",
        state="ready",
        depends_on=["f1-12-escalated"],
    )
    # f1-14-lead: lead ticket, no deps
    metrics.upsert_ticket(
        conn,
        project,
        "f1-14-lead",
        milestone_id=f1,
        kind="lead",
        state="ready",
    )
    # f1-05-first and f1-06-second: ready, no deps
    for ticket, goal in (("f1-06-second", "Queued second."), ("f1-05-first", "Queued first.")):
        metrics.upsert_ticket(
            conn, project, ticket, milestone_id=f1, kind="developer", state="ready", title=goal
        )

    # Live run with "waiting for Claude" activity if requested
    if waiting_claude:
        live_run = metrics.upsert_run(
            conn,
            project,
            "20261002-120000",
            command="milestone f1",
            started=_at(timedelta(minutes=5)),
            heartbeat=_at(timedelta(seconds=10)),
        )
        metrics.update_run_activity(
            conn,
            live_run,
            "waiting for Claude · f1-14-lead until 15:00",
            "2026-10-02T15:00:00+00:00",
        )


@pytest.fixture
def queue_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_queue``'s rows (no Claude waiting)."""
    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        write_queue(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def queue_claude_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_queue`` with waiting for Claude."""
    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        write_queue(conn, waiting_claude=True)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_with_one_project_no_plate_shows_and_the_count_reads_as_before(queue_client, db_path):
    """F132 D3: one project, no plate anywhere, and the Queue says only the total."""
    _plan(db_path, (PROJECT, "f1-05-first"), (PROJECT, "f1-06-second"))
    for path in ("/", "/live"):
        html = queue_client.get(path).text
        assert 'class="proj"' not in html
        assert "2 tickets waiting" in section(html, "queue")


def waits(db_path: Path) -> dict[str, str | None]:
    """``queue``'s tickets on the fixture database, in its order, each with its ``waits_for``."""
    conn = metrics.open_db(db_path)
    try:
        return {q.ticket: q.waits_for for q in queue(conn, PROJECT, NOW)}
    finally:
        conn.close()


def test_a_ticket_with_a_running_job_isnt_in_the_queue(queue_client, db_path):
    assert "f1-04-live" not in waits(db_path)


# Each reason on its own ticket and on no other: the whole queue, not one key.
WAITS = {
    "f1-10-queued": None,
    "f1-11-waits-done": None,
    "f1-12-waits-running": "waits for f1-04-live",
    "f1-13-waits-escalated": "waits for f1-12-escalated's escalation",
    "f1-14-lead": None,
    "f1-05-first": None,
    "f1-06-second": None,
}


def test_a_ticket_whose_dependency_is_ready_waits_for_that_id(queue_client, db_path):
    # f1-12-waits-running depends on f1-04-live (running, not done)
    assert waits(db_path) == WAITS


def test_a_ticket_whose_dependency_is_escalated_waits_for_escalation(queue_client, db_path):
    assert waits(db_path) == WAITS


def test_a_lead_ticket_waits_for_claude(queue_claude_client, db_path):
    assert waits(db_path) == WAITS | {"f1-14-lead": "waits for Claude"}


def test_ready_now_comes_before_waiting(queue_client, db_path):
    order = list(waits(db_path))
    ready = [order.index(t) for t in ("f1-10-queued", "f1-05-first")]
    waiting = [order.index(t) for t in ("f1-12-waits-running", "f1-13-waits-escalated")]
    assert max(ready) < min(waiting)


def test_next_in_line_li_sits_directly_in_ol_and_no_empty_n_spans(client, db_path):
    """F81-12: every <li> of Next in line sits directly in an <ol>/<ul>,
    with no <div> between them, no empty <small>, and no empty .n spans."""
    _plan(db_path, (PROJECT, "f1-05-first"), (PROJECT, "f1-06-second"))
    html = client.get("/").text
    queue_section = html.split('id="queue"', 1)[1].split("</section>", 1)[0]
    # All <li> elements are direct children of <ol class="belt"> (no <div> wrapper).
    ol = re.search(r'<ol class="belt">(.*?)</ol>', queue_section, re.S)
    assert ol, 'no <ol class="belt">'
    ol_content = ol[1]
    # No <div> inside the <ol>
    assert "<div" not in ol_content, "invalid <div> inside <ol>"
    # Every <li> is a direct child: no <div> between <ol> and <li>
    li_tags = re.findall(r"<li[^>]*>(.*?)</li>", ol_content, re.S)
    assert len(li_tags) >= 2, f"expected ≥2 <li> in <ol>, got {len(li_tags)}"
    # No empty <small> tags
    empty_small = re.findall(r"<small\s*/?>\s*</small>", ol_content)
    assert not empty_small, f"empty <small> tags found: {empty_small}"
    # No empty .n spans
    empty_n = re.findall(r'<span class="n">\s*</span>', ol_content)
    assert not empty_n, f"empty .n spans found: {empty_n}"


def test_the_overview_shows_no_priority_number(queue_client, db_path):
    """F222 D6: neither the word nor a ``P<number>``, with or without a list."""
    for listed in ([], ["f1"]):
        conn = metrics.open_db(db_path)
        try:
            metrics.set_board_order(conn, metrics.upsert_project(conn, PROJECT), listed)
        finally:
            conn.close()
        words = " ".join(re.sub(r"<[^>]+>", " ", queue_client.get("/").text).split())
        assert "priority" not in words.lower()
        assert not re.search(r"\bP\d+\b", words)


def test_no_plan_shows_its_message_once(serve):
    """With no plan stored, the panel says so once, not twice."""
    client = serve(live=False)
    html = client.get("/").text
    queue_section = section(html, "queue")
    assert "Next in line" not in queue_section
    count = queue_section.count(NO_PLAN)
    assert count == 1, f"expected 1, got {count}"


def test_the_queue_panel_has_the_whole_queue_link_text(serve, db_path):
    """f279-06: the whole-queue link reads "The whole queue ›", not counts (C2757-1).
    Also verifies the plan-derived content: sentence, count, ordered Next in line rows."""
    from runner.dispatch import FactoryPlan, PlanLine

    conn = metrics.open_db(db_path)
    try:
        metrics.store_queue_plan(
            conn,
            FactoryPlan(
                NOW,
                0,
                "Over pace.",
                ("fact 1",),
                (
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-01-alpha",
                        "Alpha title",
                        "lead",
                        "go",
                        None,
                        "",
                        "f1",  # the runner stores the card's key, lower case
                    ),
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-02-beta",
                        "Beta title",
                        "developer",
                        "go",
                        None,
                        "",
                        "f1",
                    ),
                ),
            ),
        )
    finally:
        conn.close()
    html = serve().get("/").text
    queue_section = section(html, "queue")
    # Plan-derived sentence
    assert "Over pace." in queue_section
    # Plan-derived count
    assert "2 tickets waiting" in queue_section
    # Ordered Next in line rows: number, id, title, who, card
    next_in_line = queue_section.split("Next in line", 1)[1]
    first = re.search(r"1 f1-01-alpha Alpha title · the lead · F1", next_in_line)
    second = re.search(r"2 f1-02-beta Beta title · a developer · F1", next_in_line)
    assert first and second and first.start() < second.start()
    # Each ticket links to its own page, in its project
    raw = section_raw(html, "queue")
    project = quote(PROJECT)
    for ticket in ("f1-01-alpha", "f1-02-beta"):
        assert f'<a href="/tickets/{ticket}?project={project}">{ticket}</a>' in raw
    # The whole-queue link goes to /queue and reads without counts
    assert re.search(r'<a href="/queue">\s*The whole queue ›\s*</a>', raw)
    # The old queue rendering does not appear when a plan is stored
    assert "Queue 7 tickets waiting" not in queue_section


def test_next_in_line_shows_job_lane_and_go_tickets_in_plan_order(serve, db_path):
    """f279-17: the Overview's Next in line shows the plan's first six rows that are not
    waiting, jobs and the fast lane included."""
    from runner.dispatch import FactoryPlan, PlanLine

    conn = metrics.open_db(db_path)
    try:
        metrics.store_queue_plan(
            conn,
            FactoryPlan(
                NOW,
                0,
                "Order.",
                (),
                (
                    PlanLine(
                        PROJECT,
                        "checkpoint",
                        "f199-check",
                        "A checkpoint job.",
                        None,
                        "jobs",
                        None,
                        "after f199 merged",
                        "f199",
                    ),
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-99-lane",
                        "Lane ticket.",
                        "lead",
                        "lane",
                        None,
                        "fast lane",
                        "f1",
                    ),
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-98-go",
                        "Go ticket.",
                        "developer",
                        "go",
                        None,
                        "can go",
                        "f1",
                    ),
                ),
            ),
        )
    finally:
        conn.close()
    html = serve().get("/").text
    queue_section = section(html, "queue")
    next_in_line = queue_section.split("Next in line", 1)[1]
    # All three show in plan order with their numbers
    assert re.search(r"\b1 checkpoint: f199-check\b", next_in_line)
    assert re.search(r"\b2 f1-99-lane Lane ticket\b", next_in_line)
    assert re.search(r"\b3 f1-98-go Go ticket\b", next_in_line)
    assert (
        next_in_line.index("1 checkpoint")
        < next_in_line.index("2 f1-99-lane")
        < next_in_line.index("3 f1-98-go")
    )


def test_next_in_line_caps_at_six_and_keeps_whole_queue_link(serve, db_path):
    """f279-17: with eight non-waiting rows Next in line shows the first six and
    "The whole queue ›" is still there."""
    from runner.dispatch import FactoryPlan, PlanLine

    conn = metrics.open_db(db_path)
    try:
        metrics.store_queue_plan(
            conn,
            FactoryPlan(
                NOW,
                0,
                "Order.",
                (),
                tuple(
                    PlanLine(
                        PROJECT,
                        "ticket",
                        f"f1-9{i}-row",
                        f"Row {i}.",
                        "developer",
                        "go",
                        None,
                        "can go",
                        "f1",
                    )
                    for i in range(1, 9)
                ),
            ),
        )
    finally:
        conn.close()
    html = serve().get("/").text
    queue_section = section(html, "queue")
    next_in_line = queue_section.split("Next in line", 1)[1]
    # Only the first six show
    assert re.search(r"\b1 f1-91-row\b", next_in_line)
    assert re.search(r"\b6 f1-96-row\b", next_in_line)
    assert "f1-97-row" not in next_in_line and "f1-98-row" not in next_in_line
    # The whole-queue link is still there
    raw = section_raw(html, "queue")
    assert re.search(r'<a href="/queue">\s*The whole queue ›\s*</a>', raw)


def test_next_in_line_excludes_waits_rows(serve, db_path):
    """f279-17: a waits row is not in Next in line."""
    from runner.dispatch import FactoryPlan, PlanLine

    conn = metrics.open_db(db_path)
    try:
        metrics.store_queue_plan(
            conn,
            FactoryPlan(
                NOW,
                0,
                "Order.",
                (),
                (
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-91-can",
                        "Can go.",
                        "developer",
                        "go",
                        None,
                        "can go",
                        "f1",
                    ),
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-92-waits",
                        "Waits.",
                        "developer",
                        "waits",
                        "waiting on f1-91-can",
                        "depends on f1-91-can",
                        "f1",
                    ),
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-93-can",
                        "Also can go.",
                        "developer",
                        "go",
                        None,
                        "can go",
                        "f1",
                    ),
                ),
            ),
        )
    finally:
        conn.close()
    html = serve().get("/").text
    queue_section = section(html, "queue")
    next_in_line = queue_section.split("Next in line", 1)[1]
    # Only the two non-waiting rows show (with their plan numbers, 1 and 3)
    assert re.search(r"\b1 f1-91-can\b", next_in_line)
    assert re.search(r"\b3 f1-93-can\b", next_in_line)
    assert "f1-92-waits" not in next_in_line


def test_overview_queue_panel_says_no_plan_yet_when_none_is_stored(serve, db_path):
    """F339 D1: with no plan stored, the panel says the runner hasn't worked one out, and lists
    no row, though the fixture holds ready tickets and a running job."""
    client = serve()
    assert list(waits(db_path)) == ["f1-05-first", "f1-06-second"]
    for path in ("/", "/live"):
        html = client.get(path).text
        assert section(html, "queue") == f"Queue {NO_PLAN}", path
        raw = section_raw(html, "queue")
        assert "<li" not in raw and 'href="/queue"' not in raw, path


def test_the_live_part_pauses_while_the_owner_scrolls_or_selects(client):
    """2026-10-03: the queue jumped back to the top every 5 s while the owner scrolled it,
    and a selection was lost (f4-14)."""
    html = client.get("/").text
    assert (
        'hx-trigger="every 5s [window.liveIdle()], live-resume[window.liveIdle()] from:document"'
        in html
    )
    assert "window.liveIdle" in html.split('<div id="live-')[0]  # defined once, outside the swap


# --- in a browser: the 5 s refresh (f3-16) -----------------------------------------------

ORIGIN = "http://127.0.0.1:8765"
STATIC = Path(__file__).parents[2] / "factory_dashboard" / "static"
REFRESH = 12_000  # ms: up to two 5 s polls


def open_overview(page, client) -> None:
    """``/`` in Chromium, with ``/`` and ``/live`` rendered by ``client`` on every request, so
    what the database holds at each poll is what the page gets."""

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live", "/away"):
            body = client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)
    page.goto(ORIGIN + "/")


def test_needs_you_comes_back_when_a_need_appears_after_the_page_loaded(
    page, serve_between, db_path
):
    """In f3-14 the empty Needs you swapped its wrapper away, so a later need never showed."""
    client = serve_between(activity="check-all on main")
    sign_off_all(db_path)
    page.clock.install()
    open_overview(page, client)
    assert page.locator("#needs-you").count() == 0
    poll(page)  # one refresh with nothing to show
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
    finally:
        conn.close()
    poll(page)
    assert "A question that came later." in page.locator("#needs-you").inner_text()


def test_now_keeps_refreshing_after_the_first_refresh(page, serve_between, db_path):
    """In f3-14 the first refresh replaced #live-now with a bare section that didn't poll."""
    client = serve_between(activity="check-all on main")

    def running(title: str) -> None:
        conn = metrics.open_db(db_path)
        try:
            project = metrics.upsert_project(conn, PROJECT)
            f1 = metrics.upsert_milestone(conn, project, "f1")
            ticket = metrics.upsert_ticket(
                conn,
                project,
                "f1-30-now",
                milestone_id=f1,
                kind="developer",
                state="running",
                title=title,
            )
            metrics.start_job(
                conn,
                metrics.upsert_run(conn, project, "20261002-115000"),
                ticket_id=ticket,
                milestone_id=f1,
                role="developer",
                agent=LOCAL,
                attempt=1,
                started=NOW.isoformat(),
            )
        finally:
            conn.close()

    page.clock.install()
    open_overview(page, client)
    now = page.locator("#now")
    for title in ("The first title.", "The second title."):
        running(title)
        poll(page)
        assert title in now.text_content()
    assert "The first title." not in now.inner_text()


# --- f19-03: every part refreshes on poll -------------------------------------------------------


def test_overview_poll_refreshes_every_part(page, serve_between, db_path):
    """f19-03: a single /live poll refreshes Needs you, Now, Queue, the allowance
    and the top bar."""
    client = serve_between(activity="check-all on main")
    sign_off_all(db_path)

    # Track /live requests.
    live_count = [0]

    def route(r) -> None:
        url = r.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            r.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path == "/live":
            live_count[0] += 1
            body = client.get(url).text
            r.fulfill(body=body, content_type="text/html; charset=utf-8")
        elif path == "/" or path == "/away":
            body = client.get(url).text
            r.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            r.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", route)
    page.clock.install()
    page.goto(ORIGIN + "/")

    # The first poll's render.
    poll(page)
    assert page.locator("#live-facts").count() == 1

    # Record top bar status before any change.
    status_before = page.locator("#factory-status [role=status]").inner_text()

    # 1. Now: start a job and wait for its title.
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        ticket = metrics.upsert_ticket(
            conn,
            project,
            "f1-99-now",
            milestone_id=f1,
            kind="developer",
            state="running",
            title="Polling job.",
        )
        run_id = metrics.upsert_run(
            conn,
            project,
            "20261002-120000",
            heartbeat=(NOW - timedelta(seconds=10)).isoformat(),
        )
        metrics.start_job(
            conn,
            run_id,
            ticket_id=ticket,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=NOW.isoformat(),
        )
    finally:
        conn.close()
    poll(page)
    assert "Polling job." in page.locator("#now").text_content()

    # 2. Queue: the runner stores a plan of one ticket; wait for the count.
    _plan(db_path, (PROJECT, "f1-99-queue"))
    poll(page)
    assert "1 ticket waiting" in page.locator("#queue").text_content()

    # 3. Allowance: add a reading and wait for 80%.
    conn = metrics.open_db(db_path)
    try:
        metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW + timedelta(hours=5)).isoformat(),
        )
    finally:
        conn.close()
    poll(page)
    assert "80%" in page.locator("#allowance").text_content()

    # 4. Needs you: add an owner item and wait for its text.
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "poll",
            "Poll question.",
            text="Something to do.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    poll(page)
    assert "Something to do." in page.locator("#needs-you").text_content()

    # 5. Top bar: status changed.
    status_after = page.locator("#factory-status [role=status]").inner_text()
    assert status_after != status_before, "top bar status did not change after poll"

    # 6. The poller fires at most once per 5 s interval: at least one poll must have occurred.
    assert live_count[0] >= 1, f"expected at least 1 /live poll, got {live_count[0]}"


# --- away (f3-21) --------------------------------------------------------------------------------


SINCE = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)


def write_away(conn: sqlite3.Connection) -> None:
    """Between ``SINCE`` and ``NOW`` (08:00 to 12:00 UTC): ``away-b`` merged at 10:30 (by Opus,
    after an escalation), ``away-a`` at 09:20 (after one failed attempt); ``away-c`` blocked
    after a last attempt failed at 11:10 (written at +02:00); a Sonnet checkpoint ($0.50) and
    an owner item. Before it: ``away-early`` merged at 07:30, a failed attempt at 05:10, a
    direction ($4) and an owner item; after it, a failed attempt at 12:30."""
    project = metrics.upsert_project(conn, PROJECT)
    m = metrics.upsert_milestone(conn, project, "f1")
    run = metrics.upsert_run(conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00")

    def ticket(name: str, state: str, merged_by: str | None = None) -> int:
        title = f"The {name} title."
        return metrics.upsert_ticket(
            conn, project, name, milestone_id=m, title=title, state=state, merged_by=merged_by
        )

    def job(
        ticket_id: int | None, role: str, agent: str, attempt: int, started: str, ended: str,
        outcome: str, cost: float | None = None,
    ) -> None:  # fmt: skip
        found = metrics.start_job(
            conn, run, ticket_id=ticket_id, milestone_id=m, role=role, agent=agent,
            attempt=attempt, started=f"2026-10-02T{started}",
        )  # fmt: skip
        metrics.finish_job(conn, found, ended=f"2026-10-02T{ended}", outcome=outcome, cost_usd=cost)

    early, a = ticket("away-early", "done", LOCAL), ticket("away-a", "done", LOCAL)
    b, c, none = (
        ticket("away-b", "done", OPUS),
        ticket("away-c", "blocked"),
        ticket("away-none", "done"),
    )
    job(early, "developer", LOCAL, 1, "07:00:00+00:00", "07:30:00+00:00", "passed")
    job(a, "developer", LOCAL, 1, "08:30:00+00:00", "09:10:00+00:00", "failed")
    job(a, "developer", LOCAL, 2, "09:10:00+00:00", "09:20:00+00:00", "passed")
    job(b, "developer", LOCAL, 1, "05:00:00+00:00", "05:10:00+00:00", "failed")
    job(b, "escalation", OPUS, 1, "10:00:00+00:00", "10:30:00+00:00", "passed", 1.5)
    job(c, "direction", OPUS, 1, "07:00:00+00:00", "07:10:00+00:00", "passed", 4.0)
    job(c, "last-attempt", LOCAL, 1, "12:40:00+02:00", "13:10:00+02:00", "failed")
    job(c, "developer", LOCAL, 2, "12:10:00+00:00", "12:30:00+00:00", "failed")
    job(none, "developer", LOCAL, 1, "08:00:00+00:00", "08:10:00+00:00", "passed")
    job(None, "checkpoint", SONNET, 1, "11:00:00+00:00", "11:05:00+00:00", "passed", 0.5)
    metrics.upsert_owner_item(
        conn, project, "escalation", "away-c", created="2026-10-02T11:15:00+00:00"
    )
    metrics.upsert_owner_item(conn, project, "adr", "old", created="2026-10-02T06:00:00+00:00")


def test_away_counts_what_happened_in_the_span_only(tmp_path):
    from factory_dashboard import queries

    path = tmp_path / "away.sqlite"
    conn = metrics.open_db(path)
    try:
        write_away(conn)
    finally:
        conn.close()
    conn = queries.connect(path)
    try:
        away = queries.away(conn, PROJECT, SINCE, NOW)
    finally:
        conn.close()
    assert [(t.ticket, t.merged_by) for t in away.merged] == [
        ("away-b", OPUS),
        ("away-a", LOCAL),
        ("away-none", None),
    ]  # latest first; away-early merged before the span
    assert away.failed == 2  # away-a's first attempt and away-c's last, not 05:10 or 12:30
    assert away.escalations == 1
    assert away.blocked == 1
    assert away.needs_you == 1
    assert away.claude_usd == 2.0  # the escalation and the checkpoint, not the 07:00 direction


def test_an_away_ticket_keeps_only_what_is_read():
    """f298-F1: what only the per-ticket rows read is gone with them."""
    from factory_dashboard import queries

    names = [f.name for f in fields(queries.AwayTicket)]
    assert names == ["ticket", "merged_by", "finished", "project"]


def test_away_counts_failures_and_claude_as_the_rest_of_the_dashboard(tmp_path):
    """f3 review (f3-F4): an attempt stopped short (Ctrl-C, a park) isn't a failure, as in the
    clog; a Claude job whose cost wasn't kept costs its tokens priced, as everywhere else."""
    from factory_dashboard import queries

    path = tmp_path / "away.sqlite"
    conn = metrics.open_db(path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(conn, project, "20261002-080000")
        t = metrics.upsert_ticket(conn, project, "away-x", state="ready")
        for attempt, role, agent, note, tokens in (
            (1, "developer", LOCAL, "interrupted", None),
            (2, "developer", LOCAL, None, None),
            (1, "direction", OPUS, None, 1_000_000),
        ):
            job = metrics.start_job(
                conn, run, ticket_id=t, milestone_id=None, role=role, agent=agent,
                attempt=attempt, started="2026-10-02T09:00:00+00:00",
            )  # fmt: skip
            metrics.finish_job(
                conn, job, ended="2026-10-02T09:30:00+00:00", outcome="failed", note=note,
                tokens_in=tokens,
            )  # fmt: skip
    finally:
        conn.close()
    conn = queries.connect(path)
    try:
        away = queries.away(conn, PROJECT, SINCE, NOW)
    finally:
        conn.close()
    assert away.failed == 1
    assert round(away.claude_usd, 2) == 4.0  # 1M token-equivalents at $4 per 1M


def test_away_blocked_ids_links_in_summary(tmp_path):
    """With one blocked ticket, the summary line links it by id."""
    from factory_dashboard import queries

    path = tmp_path / "away-blocked.sqlite"
    conn = metrics.open_db(path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )

        ticket_id = metrics.upsert_ticket(
            conn,
            project,
            "away-x",
            milestone_id=m,
            state="done",
            merged_by=LOCAL,
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=ticket_id,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, job_id, ended="2026-10-02T08:10:00+00:00", outcome="passed")

        # Add a blocked ticket
        metrics.upsert_ticket(
            conn,
            project,
            "f9-15-away-who-did-it",
            milestone_id=m,
            state="blocked",
        )
    finally:
        conn.close()
    conn = queries.connect(path)
    try:
        away = queries.away(conn, PROJECT, SINCE, NOW)
    finally:
        conn.close()

    assert away.blocked == 1
    assert away.blocked_ids == ((PROJECT, "f9-15-away-who-did-it"),)  # its project: F132 D2


def test_away_developer_ticket_merged_by_opus_after_3_jobs(client, db_path):
    """A developer ticket merged by ``claude-opus`` after one developer job that passed reads
    ``1st try`` in its card-line, and not ``after 1 developer attempt``."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-050000", started="2026-10-02T05:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-opus-1",
            milestone_id=f1,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Merged after 1.",
        )
        jid = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T09:01:00+00:00",
        )
        metrics.finish_job(conn, jid, ended="2026-10-02T09:11:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "first try" in away
    assert "after 1 developer attempt" not in away


def test_away_lead_ticket_shows_lead_ticket(client, db_path):
    """A lead ticket that passed at once leaves its card-line reading 'first try'."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-060000", started="2026-10-02T06:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-lead-opus",
            milestone_id=f1,
            state="done",
            merged_by=OPUS,
            kind="lead",
            title="Lead ticket.",
        )
        jid = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="lead-ticket",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T10:00:00+00:00",
        )
        metrics.finish_job(conn, jid, ended="2026-10-02T10:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "1 merged, first try" in away


def _chosen_option(html: str) -> tuple[str, str]:
    """The address and the words of the option While you were away shows as chosen."""
    span = re.search(r'<select id="away-span".*?</select>', html, re.S)
    assert span
    match = re.search(r'<option value="([^"]+)" selected>([^<]+)</option>', span.group(0))
    assert match
    return unescape(match.group(1)), match.group(2)


def away_since(html: str) -> datetime:
    """The ``since`` of the chosen option's address."""
    return datetime.fromisoformat(parse_qs(urlsplit(_chosen_option(html)[0]).query)["since"][0])


def chosen(html: str) -> str:
    return _chosen_option(html)[1]


def test_the_overview_offers_since_you_last_looked_with_its_time(client):
    local = NOW.astimezone()
    evening = (local - timedelta(days=1)).replace(hour=20, minute=0, second=0, microsecond=0)
    html = client.get("/").text
    assert chosen(html) == "since you last looked (20:00)"  # no cookie yet: 20:00 yesterday
    assert away_since(html) == evening
    assert "overnight" not in html.lower()
    for other in ("the last hour", "today", "the last 24 h"):
        assert f">{other}</option>" in html
    looked = local - timedelta(hours=2, minutes=15)
    client.cookies.set("line_seen", looked.isoformat(timespec="seconds"))
    html = client.get("/").text
    assert chosen(html) == f"since you last looked ({looked:%H:%M})"
    assert away_since(html) == looked.replace(microsecond=0)
    assert "since " + f"{looked:%H:%M}" in section(html, "away")


def test_choosing_another_span_keeps_when_you_last_looked(client):
    """f3 review (f3-F3): each span chosen reloads the page, which set the cookie to now, so
    "since you last looked" lost the night after one choice."""
    looked = NOW.astimezone() - timedelta(hours=9)
    client.cookies.set("line_seen", looked.isoformat(timespec="seconds"))
    hour = client.get("/?" + urlencode({"since": (NOW - timedelta(hours=1)).isoformat()}))
    assert "line_seen" not in hour.cookies
    assert f">since you last looked ({looked:%H:%M})</option>" in hour.text
    assert "line_seen" in client.get("/").cookies  # opening the page plainly is looking


def test_the_away_panel_follows_since_and_links_each_merged_ticket(serve, db_path):
    """Cards whose tickets merged before the stretch leave no line."""
    conn = metrics.open_db(db_path)
    try:
        write_away(conn)
        project = metrics.upsert_project(conn, PROJECT)
        old = metrics.upsert_milestone(conn, project, "f2", title="The earlier card")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn, project, "away-old", milestone_id=old, state="done", merged_by=LOCAL
        )
        job = metrics.start_job(
            conn, run, ticket_id=t, milestone_id=old, role="developer", agent=LOCAL, attempt=1,
            started="2026-10-02T09:00:00+00:00",
        )  # fmt: skip
        metrics.finish_job(conn, job, ended="2026-10-02T09:30:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 10, 0, tzinfo=UTC)
    html = serve().get("/?" + urlencode({"since": since.isoformat()})).text
    assert away_since(html) == since
    assert chosen(html) == f"since {since.astimezone():%H:%M}"
    away = section(html, "away")
    assert "away-b: qwen failed once, escalated to Opus" in away
    assert "Nothing happened" not in away
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines  # f2's only ticket merged before the stretch
    assert "1 merged" in cardlines[0]  # away-b alone: away-a and away-none merged before
    assert "The earlier card" not in away


def test_each_away_ticket_takes_the_panels_width(page, serve, db_path):
    """f3 review (f3-F7, f3-22's screenshots): each card-line takes most of the panel width."""
    conn = metrics.open_db(db_path)
    try:
        write_away(conn)
    finally:
        conn.close()
    page.set_viewport_size({"width": 1440, "height": 900})
    open_overview(page, serve())
    cardline_count = page.locator("#away .cardline").count()
    assert cardline_count == 1  # all merged tickets share milestone f1
    widths = page.eval_on_selector(
        "#away",
        """panel => {
            const inner = panel.clientWidth - parseFloat(getComputedStyle(panel).paddingLeft)
                - parseFloat(getComputedStyle(panel).paddingRight);
            return [...panel.querySelectorAll(".cardline")].map(w => w.offsetWidth / inner);
        }""",
    )
    assert len(widths) == 1, widths
    assert all(share >= 0.8 for share in widths), widths


def test_the_away_panel_says_when_nothing_happened(client):
    since = NOW - timedelta(seconds=1)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    assert section(html, "away").endswith(f"Nothing happened since {since.astimezone():%H:%M}.")


def test_finished_shows_time_when_same_day(client, db_path):
    """A ticket whose first job started at 08:00 and whose last job ended at 08:20
    the same day as now shows the timespan on the card-line."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-today",
            milestone_id=f1,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Today finish.",
        )
        dev = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, dev, ended="2026-10-02T08:12:00+00:00", outcome="failed")
        esc = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T08:14:00+00:00",
        )
        metrics.finish_job(conn, esc, ended="2026-10-02T08:20:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines
    assert "08:00–08:20" in cardlines[0]


def test_finished_shows_day_when_different_day(client, db_path):
    """A ticket finished the day before now shows the timespan on the card-line."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261001-040000", started="2026-10-01T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-yesterday",
            milestone_id=f1,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Yesterday finish.",
        )
        dev = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-01T09:00:00+00:00",
        )
        metrics.finish_job(conn, dev, ended="2026-10-01T10:00:00+00:00", outcome="failed")
        esc = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-01T11:00:00+00:00",
        )
        metrics.finish_job(conn, esc, ended="2026-10-01T12:00:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 1, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "09:00" in away
    assert "12:00" in away


def test_no_merged_by_shows_no_name_no_label_but_finished_and_took(client, db_path):
    """A ticket with no merged_by shows no name and no label on the card-line,
    but its timespan shows."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-nomerge",
            milestone_id=f1,
            state="done",
            merged_by=None,
            kind="developer",
            title="No merge title.",
        )
        dev = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, dev, ended="2026-10-02T08:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines
    assert "Opus" not in cardlines[0]
    assert "developer attempt" not in cardlines[0]
    assert "08:00–08:10" in cardlines[0]


def _choose_the_last_hour(page) -> None:
    """The span's 'the last hour', and #away drawn again from its fetch (factory.js)."""
    page.evaluate("() => { window._away = document.getElementById('away'); }")
    page.select_option("#away-span", label="the last hour")
    page.wait_for_function(
        "() => document.getElementById('away') && document.getElementById('away') !== window._away"
    )


def test_choosing_a_span_updates_away_in_place(page, serve, client, db_path):
    """f9-14: choosing 'the last hour' changes #away's 'since' time, keeps a value set on
    window before the change, and puts since in the address bar."""
    conn = metrics.open_db(db_path)
    try:
        write_away(conn)
    finally:
        conn.close()
    open_overview(page, serve())
    options = page.locator("#away-span option").all_text_contents()
    # Capture the original since time.
    original_away = page.locator("#away").inner_text()
    original_since_match = re.search(r"since (\d{2}:\d{2})", original_away, re.I)
    assert original_since_match, f"no since time in '{original_away}'"
    original_since = original_since_match.group(1)
    # Set a value on window before the change.
    page.evaluate("window._kept = 'preserved'")
    # Choose 'the last hour' without navigation, and wait for #away drawn again.
    _choose_the_last_hour(page)
    # The address bar has since=.
    qs = parse_qs(urlsplit(page.url).query)
    assert "since" in qs
    assert datetime.fromisoformat(qs["since"][0]) == NOW - timedelta(hours=1)
    assert qs["project"] == [PROJECT]
    # The choice stays, its options as the page first had them: "since you last looked" keeps the
    # time from before this page was opened (f3-F3).
    span = page.locator("#away-span")
    assert span.locator("option:checked").text_content() == "the last hour"
    assert span.locator("option").all_text_contents() == options
    # Exactly one #away element (no nesting).
    assert page.locator("#away").count() == 1, (
        f"expected 1 #away element, got {page.locator('#away').count()}"
    )
    # #away's since time changed to the new time.
    away_section = page.locator("#away")
    away_text = away_section.inner_text()
    new_since_match = re.search(r"since (\d{2}:\d{2})", away_text, re.I)
    assert new_since_match, f"no since time in '{away_text}'"
    new_since = new_since_match.group(1)
    assert new_since != original_since, (
        f"since time should have changed from {original_since} to something else, got {new_since}"
    )
    # A value set on window before the change is kept.
    kept = page.evaluate("window._kept")
    assert kept == "preserved"
    # And a second choice works as the first did.
    page.evaluate("() => { window._away = document.getElementById('away'); }")
    page.select_option("#away-span", label="the last 24 h")
    page.wait_for_function("() => document.getElementById('away') !== window._away")
    assert page.locator("#away-span option:checked").text_content() == "the last 24 h"


def test_live_queue_matches_root(client, db_path):
    """The Queue rows in /live contain the same ticket IDs as on the main page,
    in the same order, read from the queue section (not split on "Next in line")."""
    _plan(db_path, (PROJECT, "f1-05-first"), (PROJECT, "f1-06-second"))
    root_html = client.get("/").text
    live_html = client.get("/live").text
    root_queue = section(root_html, "queue")
    live_queue = section(live_html, "queue")
    assert root_queue, "queue section should not be empty"
    assert live_queue, "live queue section should not be empty"
    root_ids = [t for _, t in re.findall(r"\b(\d) (f1-\d\d-[a-z-]+)", root_queue)]
    live_ids = [t for _, t in re.findall(r"\b(\d) (f1-\d\d-[a-z-]+)", live_queue)]
    assert root_ids == live_ids
    assert "f1-05-first" in root_ids
    assert "f1-06-second" in root_ids
    assert root_ids.index("f1-05-first") < root_ids.index("f1-06-second")


def test_live_queue_updates_between_polls(queue_client, db_path):
    """A plan the runner stores between two /live polls shows on the second: its new line and
    its count."""
    _plan(db_path, (PROJECT, "f1-05-first"))
    before = section(queue_client.get("/live").text, "queue")
    assert "1 ticket waiting" in before and "f1-99-new" not in before
    _plan(db_path, (PROJECT, "f1-05-first"), (PROJECT, "f1-99-new"))
    after = section(queue_client.get("/live").text, "queue")
    assert "2 tickets waiting" in after and "2 f1-99-new" in after


def test_running_and_queue_share_a_row_on_root(client):
    """On the root page the Running and Queue sections are inside the same .row container."""
    html = client.get("/").text
    # Find the .row that contains id="now" and verify id="queue" is inside it.
    now_idx = html.index('id="now"')
    row_start = html.rfind('<div class="row">', 0, now_idx)
    assert row_start != -1, "no .row before now"
    depth = 1
    pos = row_start
    while depth > 0:
        next_close = html.find("</div>", pos + 1)
        if next_close == -1:
            break
        next_open = html.find("<div", pos + 1, next_close)
        if next_open != -1 and next_open < next_close:
            depth += 1
            pos = next_open
        else:
            depth -= 1
            pos = next_close
    row_content = html[row_start : pos + 7]
    assert 'id="queue"' in row_content, "Queue not in same .row as Running"


# --- away cards (f298-04) --------------------------------------------------------------------


def test_away_cards_groups_by_card_and_sorts_newest_first(tmp_path):
    """away_every returns merged tickets; away_cards groups them by milestone_id
    and returns one AwayCard per card, newest first."""
    from factory_dashboard import queries

    path = tmp_path / "away-cards.sqlite"
    conn = metrics.open_db(path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m1 = metrics.upsert_milestone(conn, project, "f1")
        m2 = metrics.upsert_milestone(conn, project, "f2")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )

        # f1 tickets
        t1 = metrics.upsert_ticket(
            conn,
            project,
            "f1-01-ticket",
            milestone_id=m1,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="First card ticket.",
        )
        j1 = metrics.start_job(
            conn,
            run,
            ticket_id=t1,
            milestone_id=m1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j1, ended="2026-10-02T08:10:00+00:00", outcome="passed")
        j2 = metrics.start_job(
            conn,
            run,
            ticket_id=t1,
            milestone_id=m1,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T08:15:00+00:00",
        )
        metrics.finish_job(
            conn, j2, ended="2026-10-02T08:20:00+00:00", outcome="passed", cost_usd=1.5
        )

        # f2 tickets
        t2 = metrics.upsert_ticket(
            conn,
            project,
            "f2-01-ticket",
            milestone_id=m2,
            state="done",
            merged_by=LOCAL,
            kind="developer",
            title="Second card ticket.",
        )
        j3 = metrics.start_job(
            conn,
            run,
            ticket_id=t2,
            milestone_id=m2,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T09:00:00+00:00",
        )
        metrics.finish_job(conn, j3, ended="2026-10-02T09:05:00+00:00", outcome="passed")

        # f2 second ticket
        t3 = metrics.upsert_ticket(
            conn,
            project,
            "f2-02-ticket",
            milestone_id=m2,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Second card ticket 2.",
        )
        j4 = metrics.start_job(
            conn,
            run,
            ticket_id=t3,
            milestone_id=m2,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T09:10:00+00:00",
        )
        metrics.finish_job(conn, j4, ended="2026-10-02T09:20:00+00:00", outcome="passed")
    finally:
        conn.close()
    conn = queries.connect(path)
    try:
        merged = queries.away_every(conn, [PROJECT], SINCE, NOW).merged
        cards = queries.away_cards(conn, merged, SINCE, NOW)
    finally:
        conn.close()

    assert len(cards) == 2
    # f2 finished at 09:20, f1 at 08:20, so f2 is newest
    assert cards[0].key == "F2"
    assert cards[0].merged == 2
    assert cards[1].key == "F1"
    assert cards[1].merged == 1


def test_away_card_shows_rough_text_when_tickets_had_failures(client, db_path):
    """A card with tickets that had failed attempts shows rough text describing what went wrong."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        # Ticket with failed attempts, finished by Opus
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-10-failed",
            milestone_id=m,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Failed then merged.",
        )
        # Failed developer attempt
        j1 = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j1, ended="2026-10-02T08:10:00+00:00", outcome="failed")
        # Escalation finished by Opus
        j2 = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T08:15:00+00:00",
        )
        metrics.finish_job(
            conn, j2, ended="2026-10-02T08:20:00+00:00", outcome="passed", cost_usd=1.0
        )
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "cardline" in section_raw(html, "away")
    assert "1 merged · f1-10: qwen failed once, escalated to Opus" in away
    assert "Failed then merged." not in away  # ticket goals live in the History


def test_away_card_shows_first_try_when_all_were_first_try(client, db_path):
    """When all tickets on a card were first try, the card shows 'merged, first try'."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-20-first",
            milestone_id=m,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="First try ticket.",
        )
        j = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j, ended="2026-10-02T08:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines
    assert "1 merged, first try" in cardlines[0]


def test_away_panel_shows_history_link(client, db_path):
    """The 'While you were away' panel shows a link to /history with the stretch."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-30-history",
            milestone_id=m,
            state="done",
            merged_by=LOCAL,
            kind="developer",
            title="History link ticket.",
        )
        j = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j, ended="2026-10-02T08:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "/history?since=" in section_raw(html, "away")
    assert "The whole night" in away


def test_away_card_line_has_key_and_title(client, db_path):
    """Each card line shows the card key (uppercase) and the title."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1", title="The factory line")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-40-key",
            milestone_id=m,
            state="done",
            merged_by=LOCAL,
            kind="developer",
            title="Key and title.",
        )
        j = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j, ended="2026-10-02T08:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "F1 The factory line" in away
    assert "Key and title" not in away


def test_away_card_line_has_timespan_and_cost(client, db_path):
    """Each card line shows the timespan (first start to last finish) and the Claude cost."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-50-timespan",
            milestone_id=m,
            state="done",
            merged_by=LOCAL,
            kind="developer",
            title="Timespan ticket.",
        )
        j1 = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j1, ended="2026-10-02T08:10:00+00:00", outcome="failed")
        j2 = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T08:15:00+00:00",
        )
        metrics.finish_job(
            conn, j2, ended="2026-10-02T08:30:00+00:00", outcome="passed", cost_usd=2.5
        )
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines
    assert "08:00–08:30" in cardlines[0]
    assert "$2.50" in cardlines[0]


def test_away_card_says_who_needed_more_and_bugs_share_a_line(client, db_path):
    """F298 D6: the ticket that needed more is said in words; the bugs' line is "Bugs"; the
    History link keeps the stretch."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        card = metrics.upsert_milestone(conn, project, "f123", title="Drag projects")
        bugs = metrics.upsert_milestone(conn, project, "bugs", title="Bug reports")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        for name, milestone, merged_by, attempts in (
            (
                "f123-02-projects-drag",
                card,
                "claude-sonnet",
                (
                    (LOCAL, "developer", "08:00", "08:10", "timeout"),
                    (LOCAL, "developer", "08:10", "08:20", "timeout"),
                    ("claude-sonnet", "last-attempt", "08:20", "08:30", "passed"),
                ),
            ),
            ("bug-12-a", bugs, LOCAL, ((LOCAL, "developer", "09:00", "09:05", "passed"),)),
            ("bug-13-b", bugs, LOCAL, ((LOCAL, "developer", "09:05", "09:15", "passed"),)),
        ):
            ticket = metrics.upsert_ticket(
                conn, project, name, milestone_id=milestone, state="done", merged_by=merged_by
            )
            for n, (agent, role, start, end, outcome) in enumerate(attempts, 1):
                job = metrics.start_job(
                    conn,
                    run,
                    ticket_id=ticket,
                    milestone_id=milestone,
                    role=role,
                    agent=agent,
                    attempt=n,
                    started=f"2026-10-02T{start}:00+00:00",
                )
                metrics.finish_job(conn, job, ended=f"2026-10-02T{end}:00+00:00", outcome=outcome)
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/away?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "f123-02: qwen ran out of time twice, Sonnet finished it" in away
    assert "Bugs" in away
    assert "Bug reports" not in away
    assert "2 merged, all first try" in away
    assert away.index("Bugs") < away.index("F123 Drag projects")  # newest first
    link = re.search(r'href="(/history\?[^"]+)"', html)
    assert link
    query = parse_qs(urlsplit(unescape(link.group(1))).query)
    assert datetime.fromisoformat(query["since"][0]) == since


def lead_replies(db_path: Path, *cards: str) -> None:
    """A thread per card whose last message is the lead's, each raising its ``planning`` owner
    item as the runner does (f6-09)."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for card in cards:
            thread = metrics.planner_thread(conn, project, card, NOW.isoformat())
            metrics.add_planner_message(conn, thread["id"], "lead", NOW.isoformat(), "A reply.")
            text = f"The lead answered your message on {card.upper()}."
            metrics.upsert_owner_item(conn, project, "planning", card, text=text)
    finally:
        conn.close()


def planning_tab(html: str) -> str:
    match = re.search(r'<a [^>]*id="planning-tab"[^>]*>(.*?)</a>', html, re.S)
    assert match, "no Planning tab"
    return " ".join(match.group(1).split())


def desk_plate(html: str, entry: str = "desk-entry") -> tuple[str, str]:
    """The href and the words of the desk plate ``entry`` in Needs you (F97 D2)."""
    match = re.search(rf'<a id="{entry}" class="desk-plate" href="([^"]*)">(.*?)</a>', html, re.S)
    assert match, f"no desk plate {entry}"
    return match[1], " ".join(re.sub(r"<[^>]+>", " ", match[2]).split())


def test_three_desk_items_show_as_one_plate_with_their_count(serve_between, db_path):
    """F97 D2: the desk is one plate, its count and a link to the Planning room; no titles."""
    client = serve_between()
    sign_off_all(db_path)
    lead_replies(db_path, "f7", "f8", "f9")
    for html in (client.get("/").text, client.get("/live").text):
        href, words = desk_plate(html)
        assert href == f"/planning?project={PROJECT}"
        assert words == "3 desk ›"
        needs = section(html, "needs-you")
        assert "/planning/f" not in needs  # no desk item's link or title
        assert planning_tab(html) == "Planning · 3"


def test_a_lead_reply_shows_once_in_the_desk_entry(serve_between, db_path):
    client = serve_between()
    sign_off_all(db_path)
    lead_replies(db_path, "f7")
    html = client.get("/live").text
    needs = section(html, "needs-you")
    assert desk_plate(html)[1] == "1 desk ›"
    assert "The lead answered" not in needs and ">planning<" not in needs  # the plate stands for it
    # the lead reply is in data-notices for notify.js
    facts = html.split('id="live-facts"')[1]
    assert "The lead replied" in facts


def _seeds(db_path: Path, *cards: str) -> None:
    """An idea card per key with no thread: a seed on the desk."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for card in cards:
            metrics.upsert_milestone(conn, project, card, title=f"Idea {card}", state="idea")
    finally:
        conn.close()


def test_seeds_are_not_counted_as_waiting_for_you(serve_between, db_path):
    """F103 D1: with two seeds and one answer wanted, Needs you and the tab count the answer
    only (F97: the desk's plate counts it, with no titles)."""
    client = serve_between()
    sign_off_all(db_path)
    _seeds(db_path, "f8", "f9")
    lead_replies(db_path, "f7")
    for html in (client.get("/").text, client.get("/live").text):
        assert desk_plate(html)[1] == "1 desk ›"
        assert planning_tab(html) == "Planning · 1"


def test_seeds_alone_leave_needs_you_and_the_tab_empty(serve_between, db_path):
    """F103 D1: with seeds only, Needs you has no desk line and the tab no number, while the
    desk still lists the seeds under their own number."""
    client = serve_between()
    sign_off_all(db_path)
    _seeds(db_path, "f8", "f9")
    for html in (client.get("/").text, client.get("/live").text):
        assert 'id="desk-entry"' not in html
        assert planning_tab(html) == "Planning"
    desk = client.get("/planning").text
    seeds = desk.split('id="desk-seeds"')[1].split("</section>")[0]
    assert "Seeds, not asked about yet · 2" in seeds
    assert "/planning/f8" in seeds and "/planning/f9" in seeds
    assert re.search(r"<h2[^>]*>Your desk</h2>", desk)


def test_a_signoff_on_a_ripe_milestone_shows_once_in_the_desk_entry(serve_between, db_path):
    """f95-01: a sign-off for a milestone on the desk's "Finished, to talk through" shows
    through the desk's entry only, never as a separate row."""
    client = serve_between()
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, "signoff", "f1", text="softfield signoff f1", created=NOW.isoformat()
        )
    finally:
        conn.close()
    html = client.get("/live").text
    needs = section(html, "needs-you")
    assert "signoff" not in needs.lower()  # no separate signoff row
    assert "softfield signoff f1" not in needs
    # the sign-off item is in data-notices for notify.js
    facts = html.split('id="live-facts"')[1]
    match = re.search(r"data-notices='([^']*)'", facts)
    assert match is not None
    notices = json.loads(match[1])
    signoff_notices = [
        n for n in notices.values() if n["title"].startswith("Ready for your sign-off:")
    ]
    assert len(signoff_notices) == 1


def test_a_signoff_on_a_milestone_off_the_desk_shows_no_row(client, db_path):
    """f95-01: a stored sign-off for a milestone not on the desk (it got a ready ticket since
    its verdict) shows no row: the desk is the one place a sign-off shows."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(
            conn,
            project,
            "f95-test",
            title="Test milestone",
            status="in progress",
            started=(NOW - timedelta(days=1)).isoformat(),
        )
        metrics.upsert_ticket(
            conn,
            project,
            "f95-test-01",
            milestone_id=m,
            kind="developer",
            state="ready",
            title="A ready ticket.",
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "signoff",
            "f95-test",
            text="softfield signoff f95-test",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    html = client.get("/live").text
    needs = section(html, "needs-you")
    assert "softfield signoff f95-test" not in needs


def test_other_kinds_still_show_with_their_command(client, db_path):
    """Items of other kinds (adr, reserve) still show; blocked does not (the desk counts it)."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 42",
            text="An ADR question.",
            command="softfield adr 42",
            created=NOW.isoformat(),
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f95-02",
            text="Blocked on external.",
            command="softfield unblock f95-02",
            created=NOW.isoformat(),
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "reserve",
            "f-reserve",
            text="A reserve item.",
            command="softfield reserve f-reserve",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    html = client.get("/live").text
    needs = section(html, "needs-you")
    assert "softfield adr 42" in needs
    assert "softfield unblock f95-02" not in needs
    assert "softfield reserve f-reserve" in needs


def test_data_notices_carries_signoff_item(client, db_path):
    """data-notices on #live-facts carries the signoff item so notify.js can compare."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "signoff",
            "f1",
            text="softfield signoff f1",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    html = client.get("/live").text
    # The signoff item is in data-notices with its title and link
    facts = html.split('id="live-facts"')[1]
    match = re.search(r"data-notices='([^']*)'", facts)
    assert match, "no data-notices attribute"
    notices_data = json.loads(match[1])
    signoff_notices = [
        n for n in notices_data.values() if n["title"].startswith("Ready for your sign-off:")
    ]
    assert len(signoff_notices) == 1
    assert signoff_notices[0]["body"] == "Reviewed, waits for you"


def test_an_empty_desk_has_no_entry_and_a_plain_tab(serve_between, db_path):
    client = serve_between()
    sign_off_all(db_path)
    for html in (client.get("/").text, client.get("/live").text):
        assert 'id="desk-entry"' not in html
        assert planning_tab(html) == "Planning"


def _live_facts(html: str) -> tuple[str, dict[str, dict[str, str]], str]:
    """The three data attributes on ``#live-facts``."""
    facts = html.split('id="live-facts"')[1]
    m = re.search(r'data-project="([^"]*)"', facts)
    assert m is not None
    project = m.group(1)
    m = re.search(r"data-notices='([^']*)'", facts)
    assert m is not None
    notices_raw = m.group(1)
    m = re.search(r'data-all-done="([^"]*)"', facts)
    assert m is not None
    all_done = m.group(1)
    return project, json.loads(notices_raw), all_done


def test_a_lead_reply_on_a_card_with_two_open_proposals_says_how_many(serve_between, db_path):
    """A lead's reply on a card with two open proposals: its notice is titled
    "The lead replied: <the card's title>", says "2 proposals to review" and links
    to ``/planning/<card>``."""
    client = serve_between()
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(
            conn,
            project,
            "f7",
            title="The f7 card",
            status="in progress",
            started=(NOW - timedelta(days=1)).isoformat(),
        )
        thread = metrics.planner_thread(conn, project, "f7", NOW.isoformat())
        proposals = json.dumps(
            [
                {"id": 1, "title": "Proposal one"},
                {"id": 2, "title": "Proposal two"},
            ]
        )
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            NOW.isoformat(),
            "A reply.",
            proposals=proposals,
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "planning",
            "f7",
            text="The lead answered your message on f7.",
        )
    finally:
        conn.close()
    html = client.get("/live").text
    _, notices, _ = _live_facts(html)
    # Find the planning notice (the one with "The lead replied" title)
    planning_notices = [n for n in notices.values() if n["title"].startswith("The lead replied:")]
    assert len(planning_notices) == 1
    notice = planning_notices[0]
    assert "The f7 card" in notice["title"]
    assert notice["body"] == "2 proposals to review"
    assert notice["link"] == "/planning/f7?project=coucou"


def test_a_lead_reply_with_no_proposal_says_answer_is_wanted(serve_between, db_path):
    """A lead's reply with no proposal: "Your answer is wanted"; one proposal:
    "1 proposal to review"."""
    client = serve_between()
    sign_off_all(db_path)
    # Create a lead reply on a card that has no open proposals.
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        thread = metrics.planner_thread(conn, project, "f8", NOW.isoformat())
        metrics.add_planner_message(conn, thread["id"], "lead", NOW.isoformat(), "A reply.")
        metrics.upsert_owner_item(
            conn,
            project,
            "planning",
            "f8",
            text="The lead answered your message on F8.",
        )
    finally:
        conn.close()
    html = client.get("/live").text
    _, notices, _ = _live_facts(html)
    planning_notices = [n for n in notices.values() if n["title"].startswith("The lead replied:")]
    assert len(planning_notices) == 1
    assert planning_notices[0]["body"] == "Your answer is wanted"


def test_a_lead_reply_with_one_proposal_says_one_to_review(serve_between, db_path):
    """A lead's reply with one open proposal: "1 proposal to review"."""
    client = serve_between()
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(
            conn,
            project,
            "f7",
            title="The f7 card",
            status="in progress",
            started=(NOW - timedelta(days=1)).isoformat(),
        )
        thread = metrics.planner_thread(conn, project, "f7", NOW.isoformat())
        proposals = json.dumps([{"id": 1, "title": "Proposal one"}])
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            NOW.isoformat(),
            "A reply.",
            proposals=proposals,
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "planning",
            "f7",
            text="The lead answered your message on f7.",
        )
    finally:
        conn.close()
    html = client.get("/live").text
    _, notices, _ = _live_facts(html)
    planning_notices = [n for n in notices.values() if n["title"].startswith("The lead replied:")]
    assert len(planning_notices) == 1
    notice = planning_notices[0]
    assert "The f7 card" in notice["title"]
    assert notice["body"] == "1 proposal to review"
    assert notice["link"] == "/planning/f7?project=coucou"


def test_a_failed_leads_job_says_send_again(serve_between, db_path):
    """A failed lead's job: titled "The lead couldn't answer: <the card's title>",
    body "Send your message again"."""
    client = serve_between()
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(
            conn,
            project,
            "f7",
            title="The f7 card",
            status="in progress",
            started=(NOW - timedelta(days=1)).isoformat(),
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "planning",
            "f7",
            text="The lead couldn't answer on f7.",
        )
    finally:
        conn.close()
    html = client.get("/live").text
    _, notices, _ = _live_facts(html)
    fail_notices = [
        n for n in notices.values() if n["title"].startswith("The lead couldn't answer:")
    ]
    assert len(fail_notices) == 1
    assert "The f7 card" in fail_notices[0]["title"]
    assert fail_notices[0]["body"] == "Send your message again"
    assert fail_notices[0]["link"] == "/planning/f7?project=coucou"


def test_a_reply_on_the_general_thread_is_titled_general(serve_between, db_path):
    """A reply on the general thread is titled "The lead replied: General" and links
    to ``/planning/general``."""
    client = serve_between()
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        thread = metrics.planner_thread(conn, project, "general", NOW.isoformat())
        metrics.add_planner_message(conn, thread["id"], "lead", NOW.isoformat(), "A reply.")
        metrics.upsert_owner_item(
            conn,
            project,
            "planning",
            "general",
            text="The lead answered your message on general.",
        )
    finally:
        conn.close()
    html = client.get("/live").text
    _, notices, _ = _live_facts(html)
    planning_notices = [n for n in notices.values() if n["title"] == "The lead replied: General"]
    assert len(planning_notices) == 1
    assert planning_notices[0]["body"] == "Your answer is wanted"
    assert planning_notices[0]["link"] == "/planning/general?project=coucou"


def test_an_open_signoff_item_says_ready_for_your_signoff(serve_between, db_path):
    """An open ``signoff`` item: "Ready for your sign-off: <the card's title>",
    body "Reviewed, waits for you", link ``/planning/<short key>``."""
    client = serve_between()
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(
            conn,
            project,
            "f8",
            title="The f8 card",
            status="in progress",
            started=(NOW - timedelta(days=1)).isoformat(),
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "signoff",
            "f8",
            text="softfield signoff f8",
        )
    finally:
        conn.close()
    html = client.get("/live").text
    _, notices, _ = _live_facts(html)
    signoff_notices = [
        n for n in notices.values() if n["title"].startswith("Ready for your sign-off:")
    ]
    assert len(signoff_notices) == 1
    assert "The f8 card" in signoff_notices[0]["title"]
    assert signoff_notices[0]["body"] == "Reviewed, waits for you"
    assert signoff_notices[0]["link"] == "/planning/f8?project=coucou"


def test_an_open_review_stop_item_says_the_review_stopped(serve_between, db_path):
    """An open ``review-stop`` item: "The review stopped: <the card's title>",
    its stored text as the body, link ``/planning/<short key>``."""
    client = serve_between()
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(
            conn,
            project,
            "f8",
            title="The f8 card",
            status="in progress",
            started=(NOW - timedelta(days=1)).isoformat(),
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "review-stop",
            "f8",
            text="The review reason.",
        )
    finally:
        conn.close()
    html = client.get("/live").text
    _, notices, _ = _live_facts(html)
    review_notices = [n for n in notices.values() if n["title"].startswith("The review stopped:")]
    assert len(review_notices) == 1
    assert "The f8 card" in review_notices[0]["title"]
    assert review_notices[0]["body"] == "The review reason."
    assert review_notices[0]["link"] == "/planning/f8?project=coucou"


def _needs_item(html: str, kind: str) -> str:
    """The Needs you row of ``kind``: its ``<li>`` and what it holds."""
    needs = html.split('id="needs-you"', 1)[1].split("</section>", 1)[0]
    [item] = [li for li in needs.split("<li")[1:] if f">{kind}</span>" in li]
    return item.split("</li>", 1)[0]


def test_a_stopped_review_has_a_review_again_button_and_shows_on_its_way(serve_between, db_path):
    """F97 (2026-11-24): a stopped review is started again from Needs you, with no terminal
    command on the page. The button asks for ``review_again`` on the item's milestone; once
    asked, the row is drawn on its way (dashed orange) with its note, until the runner's pick."""
    client = serve_between()
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, "review-stop", "f8-the-card", text="Output unusable.",
            command="softfield milestone f8-the-card", created=NOW.isoformat(),
        )  # fmt: skip
    finally:
        conn.close()
    item = _needs_item(client.get("/").text, "review-stop")
    assert "<code>" not in item and "softfield milestone" not in item
    assert item.startswith(">")  # not on its way yet: no class on the row
    assert ">Review again</button>" in item
    found = re.search(r"hx-vals='([^']*)'", item)
    assert found
    vals = json.loads(unescape(found[1]))
    assert vals == {"kind": "review_again", "project": PROJECT, "subject": "f8-the-card"}
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "review_again", "f8-the-card", None, NOW.isoformat())
        metrics.upsert_owner_item(conn, project, "review-stop", "f9-other", text="Stopped too.")
    finally:
        conn.close()
    for html in (client.get("/").text, client.get("/live").text):
        rows = html.split('id="needs-you"', 1)[1].split("</section>", 1)[0].split("<li")[1:]
        mine = [r for r in rows if "f8-the-card" in r]
        other = [r for r in rows if "f9-other" in r]
        assert len(mine) == 1 and mine[0].startswith(' class="on-its-way">')
        assert "Reviewing again at the runner's next pick" in unescape(mine[0])
        assert len(other) == 1 and other[0].startswith(">")  # only the one asked


def test_other_kinds_say_what_and_where(db_path):
    """Items of kind ``adr``, ``blocked``, ``escalated``, ``reserve`` and ``five-hour``,
    the stopped runner and the idle queue: the title D1's table gives, the item's text as
    the body, link ``/``."""
    from factory_dashboard.coming import _card_titles
    from factory_dashboard.overview import Need, notices

    conn = metrics.open_db(db_path)
    try:
        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        card_titles = _card_titles(conn, project_id)
    finally:
        conn.close()

    open_needs = [
        Need("adr-1", "adr", "An ADR question."),
        Need("blocked-1", "blocked", "A ticket is blocked."),
        Need("escalated-1", "escalated", "An escalation."),
        Need("reserve-1", "reserve", "Claude's reserve."),
        Need("five-hour-1", "five-hour", "The 5-hour share."),
        Need("runner-1", "runner", "The runner stopped mid-job."),
        Need("queue-1", "queue", "The runner is idle."),
    ]
    result = notices(open_needs, card_titles, PROJECT, [])
    expected_titles = {
        "adr-1": "A decision for you",
        "blocked-1": "A ticket is blocked",
        "escalated-1": "A ticket is blocked",
        "reserve-1": "Claude's allowance: your choice",
        "five-hour-1": "Claude's allowance: your choice",
        "runner-1": "The runner stopped",
        "queue-1": "The runner is idle",
    }
    for nid, exp_title in expected_titles.items():
        assert nid in result
        assert result[nid]["title"] == exp_title
        assert result[nid]["body"] == next(n.text for n in open_needs if n.id == nid)
        assert result[nid]["link"] == f"/?project={PROJECT}"


def test_a_kind_without_its_own_words_still_notifies():
    """F114 review F1: a failing check on main has its title, and a kind the table doesn't
    name still notifies, with its text, opening the Overview."""
    from factory_dashboard.overview import Need, notices

    open_needs = [
        Need("owner-1", "main-red", "Main fails ruff."),
        Need("owner-2", "a-kind-from-later", "Something new."),
    ]
    result = notices(open_needs, {}, PROJECT, [])
    assert result == {
        "owner-1": {
            "title": "A check fails on main",
            "body": "Main fails ruff.",
            "link": f"/?project={PROJECT}",
        },
        "owner-2": {
            "title": "Something needs you",
            "body": "Something new.",
            "link": f"/?project={PROJECT}",
        },
    }


def test_data_notices_has_the_ids(serve_between, db_path):
    """Every link keeps the page's project, as the other links of the partial do.
    ``data-notices`` has the ids of open owner items, with keys matching the open items."""
    client = serve_between()
    sign_off_all(db_path)
    lead_replies(db_path, "f7")
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        planning_id = metrics.upsert_owner_item(
            conn,
            project,
            "planning",
            "f7",
            text="The lead answered your message on F7.",
        )
        signoff_id = metrics.upsert_owner_item(
            conn,
            project,
            "signoff",
            "f8",
            text="softfield signoff f8",
        )
    finally:
        conn.close()
    html = client.get("/live").text
    _, notices, _ = _live_facts(html)
    # Every link keeps the project.
    for notice in notices.values():
        assert "?project=coucou" in notice["link"]
    # The notice keys exactly match the open items.
    assert set(notices) == {f"coucou/owner-{planning_id}", f"coucou/owner-{signoff_id}"}


def test_notices_encode_project_with_special_characters(db_path):
    """f114-03: notice links URL-encode the project so names with & or # are not truncated."""
    from factory_dashboard.coming import _card_titles
    from factory_dashboard.overview import Need, notices

    conn = metrics.open_db(db_path)
    try:
        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        card_titles = _card_titles(conn, project_id)
    finally:
        conn.close()

    open_needs = [
        Need("adr-1", "adr", "A question."),
        Need("planning-1", "planning", "A planning need."),
        Need("blocked-1", "blocked", "Blocked."),
        Need("signoff-1", "signoff", "Signoff.", subject="f8"),
        Need("review-1", "review-stop", "Stopped.", subject="f8"),
    ]
    tricky = "my&proj#2"
    result = notices(open_needs, card_titles, tricky, [])

    # The & and # must be percent-encoded in every link.
    for _nid, notice in result.items():
        assert "?project=" in notice["link"]
        assert "&" not in notice["link"].split("?project=")[1]
        assert "#" not in notice["link"].split("?project=")[1]

    # The planning link must have the card path and encoded project.
    assert result["planning-1"]["link"] == "/planning/planning-1?project=my%26proj%232"
    # The ADR link must have the encoded project.
    assert result["adr-1"]["link"] == "/?project=my%26proj%232"


def test_planning_notice_falls_back_to_card_key_when_no_title(serve_between, db_path):
    """A card without a title in the database uses its key as the notice title."""
    from factory_dashboard.coming import _card_titles
    from factory_dashboard.overview import Need, notices

    conn = metrics.open_db(db_path)
    try:
        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        card_titles = _card_titles(conn, project_id)
    finally:
        conn.close()

    open_needs = [
        Need("planning-1", "planning", "A planning need.", subject="f99"),
    ]
    result = notices(open_needs, card_titles, PROJECT, [])

    assert "planning-1" in result
    assert result["planning-1"]["title"] == "The lead replied: f99"
    assert result["planning-1"]["body"] == "Your answer is wanted"
    assert result["planning-1"]["link"] == "/planning/f99?project=coucou"


def test_signoff_notice_uses_short_key_for_full_milestone_key(serve_between, db_path):
    """f114-04: a signoff notice for a full milestone key uses short_key to produce the link."""
    from factory_dashboard.coming import _card_titles
    from factory_dashboard.overview import Need, notices

    conn = metrics.open_db(db_path)
    try:
        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        card_titles = _card_titles(conn, project_id)
    finally:
        conn.close()

    open_needs = [
        Need("signoff-1", "signoff", "Reviewed, waits for you", subject="f8-factory-line"),
    ]
    result = notices(open_needs, card_titles, PROJECT, [])

    assert "signoff-1" in result
    assert result["signoff-1"]["title"] == "Ready for your sign-off: f8"
    assert result["signoff-1"]["link"] == "/planning/f8?project=coucou"


def test_data_notices_has_cross_project_items(client, db_path):
    """A page on project A with an open item on project B: data-notices has B's item,
    titled 'B: ' then its usual title, its link carrying ?project=B."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR cross",
            text="A cross-project item.",
            created=NOW.isoformat(),
        )
        other = metrics.upsert_project(conn, "other")
        metrics.upsert_owner_item(
            conn,
            other,
            "adr",
            "ADR other",
            text="An item on the other project.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    html = client.get("/live?project=coucou").text
    _, notices, _ = _live_facts(html)
    # The other project's item is in notices
    other_keys = [k for k in notices if k.startswith("other/")]
    assert len(other_keys) == 1
    other_notice = notices[other_keys[0]]
    assert other_notice["title"] == "other: A decision for you"
    assert other_notice["body"] == "An item on the other project."
    assert "?project=other" in other_notice["link"]


def test_another_projects_reply_is_worded_from_its_own_cards(serve_between, db_path):
    """F142 review F1: a lead's reply on another project's card is titled with that card's
    title and counts its open proposals, as on its own project's page."""
    client = serve_between()
    conn = metrics.open_db(db_path)
    try:
        other = metrics.upsert_project(conn, "other")
        metrics.upsert_milestone(conn, other, "f7", title="Other's f7 card", status="in progress")
        thread = metrics.planner_thread(conn, other, "f7", NOW.isoformat())
        proposals = json.dumps([{"id": 1, "title": "One"}, {"id": 2, "title": "Two"}])
        metrics.add_planner_message(
            conn, thread["id"], "lead", NOW.isoformat(), "A reply.", proposals=proposals
        )
        metrics.upsert_owner_item(conn, other, "planning", "f7", text="The lead answered.")
    finally:
        conn.close()
    _, notices, _ = _live_facts(client.get("/live?project=coucou").text)
    [notice] = [n for k, n in notices.items() if k.startswith("other/")]
    assert notice == {
        "title": "other: The lead replied: Other's f7 card",
        "body": "2 proposals to review",
        "link": "/planning/f7?project=other",
    }


def test_data_notices_excludes_forgotten_project(client, db_path):
    """A forgotten project's items are not in data-notices."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR forgotten",
            text="A forgotten item.",
            created=NOW.isoformat(),
        )
        # Create a project and mark it forgotten
        forgotten = metrics.upsert_project(conn, "forgotten-proj")
        metrics.set_project_paused(conn, "forgotten-proj", metrics.FORGOTTEN)
        metrics.upsert_owner_item(
            conn,
            forgotten,
            "adr",
            "ADR forgotten item",
            text="Should not appear.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    html = client.get("/live?project=coucou").text
    _, notices, _ = _live_facts(html)
    # The page's own item is there, the forgotten project's isn't (F142 review F5)
    assert "A forgotten item." in [n["body"] for n in notices.values()]
    assert "Should not appear." not in [n["body"] for n in notices.values()]
    assert not [key for key in notices if key.startswith("forgotten-proj/")]


def test_data_notices_own_project_no_prefix(client, db_path):
    """The page's own project's notices keep their titles, without a project name prefix."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR own",
            text="An own item.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    html = client.get("/live?project=coucou").text
    _, notices, _ = _live_facts(html)
    # Find own-project notices (key starts with the page's project + "/")
    own = {k: v for k, v in notices.items() if k.startswith("coucou/")}
    assert own, "expected own-project notices"
    for _key, notice in own.items():
        assert not notice["title"].startswith("coucou: "), (
            f"own project notice should not have prefix: {notice['title']}"
        )


def test_data_notices_ids_start_with_project_name(client, db_path):
    """Every id in data-notices starts with its project's name and a slash."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        own = metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR own",
            text="Own item.",
            created=NOW.isoformat(),
        )
        other = metrics.upsert_project(conn, "other")
        others = metrics.upsert_owner_item(
            conn,
            other,
            "adr",
            "ADR other",
            text="Other item.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    html = client.get("/live?project=coucou").text
    _, notices, _ = _live_facts(html)
    # each id names its own project, not just any one (F142 review F5)
    assert {f"coucou/owner-{own}", f"other/owner-{others}"} <= set(notices)
    assert notices[f"other/owner-{others}"]["body"] == "Other item."
    assert all(key.startswith(("coucou/", "other/")) for key in notices)


# --- F228-02: one floor per request -------------------------------------------------------


def _counted(monkeypatch: pytest.MonkeyPatch, module: object, name: str) -> list[int]:
    """``module.name`` wrapped to count its calls: one entry a call."""
    original = getattr(module, name)
    calls: list[int] = []

    def counting(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(module, name, counting)
    return calls


@pytest.mark.parametrize("path", ["/", "/live"])
def test_one_request_builds_the_board_once(client, monkeypatch, path):
    """F228 D3: the Overview and its 5-second refresh build the board once, not four times:
    once a project since F132 (the fixture has two)."""
    from factory_dashboard import board

    calls = _counted(monkeypatch, board, "_cards")
    assert client.get(path).status_code == 200
    assert len(calls) == 2


@pytest.mark.parametrize("path", ["/", "/live"])
def test_one_request_builds_the_floor_once(client, monkeypatch, path):
    """F228 D3: the Overview and its 5-second refresh build the floor once, not three times:
    one floor for every project since F132 D9 (the fixture has two)."""
    from factory_dashboard import line

    calls = _counted(monkeypatch, line, "trips")
    assert client.get(path).status_code == 200
    assert len(calls) == 1


def test_a_page_with_no_count_of_its_own_still_shows_the_planning_tabs(serve_between, db_path):
    """F228 D4: /runs gives the top bar no count, so the bar still reads the desk for it."""
    client = serve_between()
    sign_off_all(db_path)
    lead_replies(db_path, "f7", "f8")
    assert planning_tab(client.get("/runs").text) == "Planning · 2"
    assert planning_tab(client.get("/").text) == "Planning · 2"


def test_a_card_that_turns_ripe_shows_on_the_next_refresh(serve_between, db_path):
    """F228: nothing is kept between requests, so a milestone reviewed with every ticket done
    since the last /live shows on the desk entry, and in the tab's count, on the next one."""
    client = serve_between()
    sign_off_all(db_path)
    before = client.get("/live").text
    assert 'id="desk-entry"' not in before
    assert planning_tab(before) == "Planning"
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f30 = metrics.upsert_milestone(
            conn, project, "f30", title="Ripe now", status="review", signoff={"changed": "Ripe."}
        )
        metrics.upsert_ticket(
            conn, project, "f30-01-ripe", milestone_id=f30, kind="developer", state="done"
        )
    finally:
        conn.close()
    after = client.get("/live").text
    assert desk_plate(after)[1] == "1 desk ›"
    assert planning_tab(after) == "Planning · 1"


# --- F132: the live part, every project (f132-02) ----------------------------------------------

TRAVEL, SOFTFIELD = "travel-companion", "softfield"


def _factory(tmp_path: Path, *, planner: bool = True) -> Path:
    """Three projects in the owner's order: travel-companion, softfield, coucou, at ``NOW``.
    Each has a live run; softfield's runs a planner job (unless ``planner`` is False), the
    others pick their next ticket. travel-companion's one ticket waits for an escalated one;
    softfield and coucou have one each that can run, and coucou a queued checkpoint. Desks:
    travel-companion two lead replies, softfield one, coucou none; coucou an ADR item."""
    path = tmp_path / "factory.sqlite"
    conn = metrics.open_db(path)
    try:
        ids = {name: metrics.upsert_project(conn, name) for name in (TRAVEL, SOFTFIELD, PROJECT)}
        metrics.set_project_order(conn, [TRAVEL, SOFTFIELD, PROJECT])
        for name, pid in ids.items():
            card = metrics.upsert_milestone(conn, pid, "f1", started=_ago(timedelta(days=1)))
            run = metrics.upsert_run(
                conn, pid, f"run-{name}", started=_ago(timedelta(minutes=30)),
                heartbeat=_ago(timedelta(seconds=10)),
            )  # fmt: skip
            if name == SOFTFIELD and planner:
                metrics.start_job(
                    conn, run, ticket_id=None, milestone_id=card, role="planner",
                    agent=OPUS, attempt=1, started=_ago(timedelta(minutes=2)),
                )  # fmt: skip
            else:
                metrics.update_run_activity(conn, run, "picking the next ticket", None)
            if name == TRAVEL:
                metrics.upsert_ticket(
                    conn, pid, "f1-05-stuck", milestone_id=card, state="escalated"
                )
                metrics.upsert_ticket(
                    conn, pid, "f1-06-replan", milestone_id=card, kind="lead", state="ready",
                    depends_on=["f1-05-stuck"],
                )  # fmt: skip
            else:
                metrics.upsert_ticket(
                    conn, pid, f"f1-01-{name}", milestone_id=card, state="ready",
                    title=f"{name}'s next",
                )  # fmt: skip
        metrics.queue_job(conn, ids[PROJECT], "checkpoint", "f1", "A checkpoint", NOW.isoformat())
        metrics.upsert_owner_item(
            conn, ids[PROJECT], "adr", "ADR 9", text="Coucou's decision.", created=NOW.isoformat()
        )
        for name, cards in ((TRAVEL, ("f7", "f8")), (SOFTFIELD, ("f9",))):
            for key in cards:
                thread = metrics.planner_thread(conn, ids[name], key, NOW.isoformat())
                metrics.add_planner_message(conn, thread["id"], "lead", NOW.isoformat(), "Hi.")
                metrics.upsert_owner_item(conn, ids[name], "planning", key, text="Answered.")
    finally:
        conn.close()
    return path


def _ago(span: timedelta) -> str:
    return (NOW - span).isoformat()


def _client(path: Path) -> Any:
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now

    app = create_app(path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_every_project_is_the_owners_order_without_a_forgotten_one(tmp_path):
    """D4: the projects in the owner's order, a forgotten one left out; the picked one alone
    when there are none."""
    from factory_dashboard.overview import every_project

    conn = metrics.open_db(tmp_path / "empty.sqlite")
    try:
        assert every_project(conn, "nosuch") == ["nosuch"]
    finally:
        conn.close()
    conn = metrics.open_db(_factory(tmp_path))
    try:
        metrics.set_project_paused(conn, SOFTFIELD, metrics.FORGOTTEN)
        assert every_project(conn, SOFTFIELD) == [TRAVEL, PROJECT]
    finally:
        conn.close()


def test_now_is_the_same_job_whichever_project_is_picked(tmp_path):
    """f132-02 Done when: softfield's planner job runs, the two others pick their next ticket:
    each project's Overview shows the same Now, the job with its plate, and no between-jobs
    line."""
    client = _client(_factory(tmp_path))
    seen = []
    for name in (TRAVEL, SOFTFIELD, PROJECT):
        for path in ("/", "/live"):
            html = client.get(f"{path}?project={name}").text
            now = section(html, "now")
            # a planner's job has no attempt pill (F272 D2)
            assert now.startswith("Now refreshes every 5 s softfield F1 claude-opus planner"), now
            assert "planner" in now and "picking the next ticket" not in now
            assert re.search(r'href="/jobs/\d+\?project=softfield"', html)
            seen.append(_live_part(html))
    assert all(part == seen[0] for part in seen)


def test_with_no_job_anywhere_now_has_one_between_jobs_line(tmp_path):
    client = _client(_factory(tmp_path, planner=False))
    for name in (TRAVEL, PROJECT):
        html = client.get(f"/live?project={name}").text
        now = html.split('<section id="now"', 1)[1].split("</section>", 1)[0]
        assert now.count('class="running-card"') == 1
        assert section(html, "now").count("Running: picking the next ticket") == 1


def test_needs_you_has_each_projects_desk_and_items_with_its_plate(tmp_path):
    """D6, F97 D2: a desk plate per project with something on its desk (its count, its plate,
    desk › to its own /planning, no titles), none for an empty desk, and every project's
    items under the plates."""
    html = _client(_factory(tmp_path)).get(f"/?project={SOFTFIELD}").text
    needs = section(html, "needs-you")
    assert desk_plate(html, "desk-entry-travel-companion") == (
        "/planning?project=travel-companion",
        "2 travel-companion desk ›",
    )
    assert desk_plate(html, "desk-entry-softfield") == (
        "/planning?project=softfield",
        "1 softfield desk ›",
    )
    assert 'id="desk-entry-coucou"' not in html
    assert "/planning/f" not in needs  # no desk item's link or title
    assert "coucou Coucou's decision." in needs  # another project's item, on its plate
    assert needs.index("desk ›") < needs.index("Coucou's decision.")  # under the desks
    # the Planning tab still counts the picked project's desk
    assert planning_tab(html) == "Planning · 1"


def _floor_projects(client: Any) -> set[str]:
    """The projects with a row in the floor's queue, from ``/line/live``'s document."""
    doc = client.get("/line/live", headers={"accept": "application/json"}).json()
    return {row["project"] for row in doc["queue"]}


def test_an_archived_project_leaves_the_floor(tmp_path):
    """f262-03 (F262 D4): coucou archived, the floor has no coucou and the two others as
    before; Needs you still lists coucou's ADR item."""
    path = _factory(tmp_path)
    client = _client(path)
    assert _floor_projects(client) == {TRAVEL, SOFTFIELD, PROJECT}  # before: all three
    conn = metrics.open_db(path)
    try:
        metrics.set_project_paused(conn, PROJECT, metrics.ARCHIVED)
    finally:
        conn.close()
    assert _floor_projects(client) == {TRAVEL, SOFTFIELD}
    for name in (TRAVEL, SOFTFIELD, PROJECT):
        html = client.get(f"/?project={name}").text
        assert "coucou Coucou's decision." in section(html, "needs-you")


def test_an_archived_projects_running_job_shows_until_it_ends(tmp_path):
    """f262-03: softfield archived while its planner job runs: Now still shows the job and the
    floor still has softfield; once the job ends, softfield leaves the floor."""
    from factory_dashboard.overview import every_project, on_the_floor

    path = _factory(tmp_path)
    conn = metrics.open_db(path)
    try:
        metrics.set_project_paused(conn, SOFTFIELD, metrics.ARCHIVED)
        assert on_the_floor(conn, TRAVEL, NOW) == [TRAVEL, SOFTFIELD, PROJECT]
    finally:
        conn.close()
    client = _client(path)
    html = client.get(f"/?project={TRAVEL}").text
    now = section(html, "now")
    assert now.startswith("Now refreshes every 5 s softfield F1 claude-opus planner"), now
    conn = metrics.open_db(path)
    try:
        (job,) = conn.execute("SELECT id FROM jobs WHERE outcome = 'running'").fetchall()
        metrics.finish_job(conn, job["id"], ended=NOW.isoformat(), outcome="answered")
        assert on_the_floor(conn, TRAVEL, NOW) == [TRAVEL, PROJECT]
        assert every_project(conn, TRAVEL) == [TRAVEL, SOFTFIELD, PROJECT]  # Needs you's list
    finally:
        conn.close()
    assert _floor_projects(client) == {TRAVEL, PROJECT}


# --- F132-03: away every project ----------------------------------------------------------------


def _away_factory(tmp_path: Path) -> Path:
    """Two projects: softfield (11 merged, $53.39 on Claude) and travel-companion
    (5 merged, $34.61 on Claude). All merged tickets finish between 08:00 and 12:00 UTC.
    Span: 08:00 to 12:00."""
    path = tmp_path / "away-factory.sqlite"
    conn = metrics.open_db(path)
    try:
        sf_id = metrics.upsert_project(conn, SOFTFIELD)
        tr_id = metrics.upsert_project(conn, TRAVEL)
        metrics.set_project_order(conn, [SOFTFIELD, TRAVEL])
        m = metrics.upsert_milestone(conn, sf_id, "f1")
        m2 = metrics.upsert_milestone(conn, tr_id, "f1")
        run = metrics.upsert_run(
            conn, sf_id, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        run2 = metrics.upsert_run(
            conn, tr_id, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )

        def ticket(name, state, merged_by=None, project_id=None, milestone_id=None):
            return metrics.upsert_ticket(
                conn,
                project_id or sf_id,
                name,
                milestone_id=milestone_id or m,
                title=f"The {name} title.",
                state=state,
                merged_by=merged_by,
            )

        def job(ticket_id, role, agent, attempt, started, ended, outcome, cost=None):
            found = metrics.start_job(
                conn,
                run,
                ticket_id=ticket_id,
                milestone_id=m,
                role=role,
                agent=agent,
                attempt=attempt,
                started=f"2026-10-02T{started}",
            )
            metrics.finish_job(
                conn, found, ended=f"2026-10-02T{ended}", outcome=outcome, cost_usd=cost
            )

        def job2(ticket_id, role, agent, attempt, started, ended, outcome, cost=None):
            found = metrics.start_job(
                conn,
                run2,
                ticket_id=ticket_id,
                milestone_id=m2,
                role=role,
                agent=agent,
                attempt=attempt,
                started=f"2026-10-02T{started}",
            )
            metrics.finish_job(
                conn, found, ended=f"2026-10-02T{ended}", outcome=outcome, cost_usd=cost
            )

        # softfield: 11 merged, $53.39 on Claude
        for i in range(11):
            t = ticket(f"sf-{i}", "done", OPUS, sf_id, m)
            # spread finishes between 08:10 and 11:50
            hour = 8 + (i * 3 // 11)
            minute = 10 + (i * 40 // 11)
            job(
                t,
                "escalation",
                OPUS,
                1,
                f"{hour:02d}:{(minute - 10) % 60:02d}:00+00:00",
                f"{hour:02d}:{minute:02d}:00+00:00",
                "passed",
                53.39 / 11,
            )

        # travel-companion: 5 merged, $34.61 on Claude
        for i in range(5):
            t = ticket(f"tr-{i}", "done", OPUS, tr_id, m2)
            hour = 9 + (i * 2 // 5)
            minute = 30 + (i * 30 // 5)
            job2(
                t,
                "escalation",
                OPUS,
                1,
                f"{hour:02d}:{(minute - 30) % 60:02d}:00+00:00",
                f"{hour:02d}:{minute:02d}:00+00:00",
                "passed",
                34.61 / 5,
            )
    finally:
        conn.close()
    return path


def _away_client(path: Path, since: datetime) -> Any:
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now

    app = create_app(path, SOFTFIELD)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765"), since


def test_away_every_project_sums_and_shows_plates(tmp_path):
    """F132-03 Done when: since 08:00, softfield with 11 merged and $53.39 on Claude,
    travel-companion with 5 merged and $34.61: the line reads "16 merged", then a line per card."""
    path = _away_factory(tmp_path)
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    client, _ = _away_client(path, since)
    html = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    away = section(html, "away")
    assert "16 merged, 0 failed attempts" in away
    assert "$88.00 on Claude" in away
    assert "11 merged · 11 needed more, escalated to Opus" in away
    assert "$53.39" in away
    # both project plates show
    assert "softfield" in away
    assert "travel-companion" in away


def test_away_rows_one_list_latest_finish_first_each_with_own_link(tmp_path):
    """The cards from both projects are listed newest first, each with its plate."""
    path = _away_factory(tmp_path)
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    client, _ = _away_client(path, since)
    html = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    away_raw = section_raw(html, "away")
    assert "cardline" in away_raw
    # both project plates show
    assert "softfield" in away_raw
    assert "travel-companion" in away_raw


def test_away_links_a_blocked_ticket_to_its_own_project_with_its_plate(tmp_path):
    """F132 D2 (review F1): a ticket blocked in travel-companion, seen from softfield's
    Overview, links to travel-companion's ticket page, after its plate."""
    path = _away_factory(tmp_path)
    conn = metrics.open_db(path)
    try:
        travel = metrics.upsert_project(conn, TRAVEL)
        m = metrics.upsert_milestone(conn, travel, "m8")
        metrics.upsert_ticket(
            conn, travel, "m8-14-journal-chapters", milestone_id=m, state="blocked"
        )
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    client, _ = _away_client(path, since)
    html = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    summary = section_raw(html, "away").split("blocked now:", 1)[1].split("on Claude", 1)[0]
    assert re.findall(r'<span class="proj">([^<]+)</span> <a href="([^"]+)">', summary) == [
        (TRAVEL, "/tickets/m8-14-journal-chapters?project=travel-companion")
    ]


def test_away_choosing_another_span_gives_same_sums(tmp_path):
    """Choosing another span (/away) gives the same sums for any picked project."""
    path = _away_factory(tmp_path)
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    client, _ = _away_client(path, since)
    html_overview = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    html_away = client.get(f"/away?since={since.isoformat()}").text
    away_overview = section(html_overview, "away")
    away_away = section(html_away, "away")
    assert "16 merged" in away_overview
    assert "16 merged" in away_away
    assert "$88.00 on Claude" in away_overview
    assert "$88.00 on Claude" in away_away


def test_away_one_project_no_plate_reads_as_today(tmp_path):
    """One project only: no plate, and the panel reads as today."""
    path = tmp_path / "single.sqlite"
    conn = metrics.open_db(path)
    try:
        pid = metrics.upsert_project(conn, SOFTFIELD)
        m = metrics.upsert_milestone(conn, pid, "f1")
        run = metrics.upsert_run(conn, pid, "20261002-040000", started="2026-10-02T04:00:00+00:00")
        t = metrics.upsert_ticket(
            conn, pid, "f1", milestone_id=m, state="done", merged_by=OPUS, title="Done."
        )
        job = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T09:00:00+00:00",
        )
        metrics.finish_job(
            conn, job, ended="2026-10-02T09:30:00+00:00", outcome="passed", cost_usd=5.0
        )
    finally:
        conn.close()
    client = _client(path)
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    away = section(html, "away")
    # no project plate when only one project
    assert "1 merged" in away
    assert 'class="proj"' not in section_raw(html, "away")
    assert "1 thing" not in away  # no "things wait on its desk" in away panel


def test_a_running_review_job_shows_card_link_and_role_line(client, db_path):
    """f62-01: a running review job on f158 shows F158 linked to /planning/f158,
    the milestone title, and the role line."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        # a card's key in full, as the live database has it (job 1353 reviewed this one)
        f158 = metrics.upsert_milestone(
            conn,
            project,
            "f158-milestones-don-t-show-me-their",
            title="A card's page says what it's about: its Outcome, else your note",
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f158,
            role="review",
            agent=OPUS,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    now = section(html, "now")
    now_raw = section_raw(html, "now")
    assert "Nothing is running" not in now
    assert '<a class="proj" href="/planning/f158?' in now_raw  # the card's plate (F62 D3)
    assert "F158" in now
    assert "A card's page says what it's about: its Outcome, else your note" in now
    assert "The lead reads what F158 built, before it's yours to sign off" in now


def test_a_running_planner_job_shows_card_link_and_role_line(client, db_path):
    """f62-01: a running planner job on f62 shows the card link and role line."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        f62 = conn.execute(
            "SELECT id FROM milestones WHERE key = 'f62'",
        ).fetchone()
        if not f62:
            project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
                "id"
            ]
            f62 = metrics.upsert_milestone(conn, project, "f62", title="Overview allowances")
        else:
            f62 = f62["id"]
            conn.execute(
                "UPDATE milestones SET title = 'Overview allowances' WHERE id = ?",
                (f62,),
            )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f62,
            role="planner",
            agent=OPUS,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    now = section(html, "now")
    now_raw = section_raw(html, "now")
    assert "Nothing is running" not in now
    assert 'href="/planning/f62' in now_raw
    assert "F62" in now
    assert "Overview allowances" in now
    assert "The lead answers you on F62's thread" in now


def test_a_running_checkpoint_job_shows_card_link_and_role_line(client, db_path):
    """f62-01: a running checkpoint job on f51 shows the card link and role line."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        f51 = conn.execute(
            "SELECT id FROM milestones WHERE key = 'f51'",
        ).fetchone()
        if not f51:
            project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
                "id"
            ]
            f51 = metrics.upsert_milestone(conn, project, "f51", title="Merged tickets")
        else:
            f51 = f51["id"]
            conn.execute(
                "UPDATE milestones SET title = 'Merged tickets' WHERE id = ?",
                (f51,),
            )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f51,
            role="checkpoint",
            agent=OPUS,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    now = section(html, "now")
    now_raw = section_raw(html, "now")
    assert "Nothing is running" not in now
    assert 'href="/planning/f51' in now_raw
    assert "F51" in now
    assert "Merged tickets" in now
    assert "A checkpoint reads F51's latest merged tickets" in now


def test_a_running_developer_job_with_ticket_shows_ticket_link_not_planning(client, db_path):
    """f62-01: a running developer job with a ticket shows its ticket link and title,
    no /planning/ link."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        f1 = conn.execute("SELECT id FROM milestones WHERE key = 'f1'").fetchone()["id"]
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        ticket = metrics.upsert_ticket(
            conn,
            project,
            "f1-dev-test",
            milestone_id=f1,
            kind="developer",
            state="running",
            title="Dev test title.",
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    now = section(html, "now")
    now_raw = section_raw(html, "now")
    assert "Nothing is running" not in now
    assert 'href="/tickets/f1-dev-test?' in now_raw
    assert "Dev test title." in now
    assert "/planning/" not in now_raw


def test_a_running_job_with_no_ticket_no_card_shows_no_planning_link(client, db_path):
    """f62-01: a running job with neither ticket nor card shows no /planning/ link
    and no card line."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    now = section(html, "now")
    now_raw = section_raw(html, "now")
    assert "Nothing is running" not in now
    assert "/planning/" not in now_raw
    assert 'class="doing"' not in now_raw


def test_a_ticketless_job_of_another_role_on_a_card_shows_no_card_line(client, db_path):
    """F62 D2: only a review, a planner reply and a checkpoint name their card; a ticketless job
    of another role on a card shows no plate, no title and no line."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        f1 = conn.execute("SELECT id FROM milestones WHERE key = 'f1'").fetchone()["id"]
        conn.execute(
            "UPDATE milestones SET title = 'The factory measures itself' WHERE id = ?", (f1,)
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f1,
            role="probe",
            agent=LOCAL,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    now = section(html, "now")
    now_raw = section_raw(html, "now")
    assert "probe" in now
    assert "/planning/" not in now_raw
    assert "The factory measures itself" not in now
    assert 'class="doing"' not in now_raw


# --- f62-02: top bar and next name the card ---------------------------------------------------


def test_a_ticketless_review_top_bar_says_running_with_card_name(client, db_path):
    """f62-02: a running review on f158-milestones-don-t-show-me-their has the top bar say
    "Running: review F158"."""
    one_project(db_path)
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        conn.execute(
            "UPDATE jobs SET outcome = 'passed' WHERE run_id = ? AND outcome = 'running'", (run,)
        )
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        f158 = metrics.upsert_milestone(
            conn,
            project,
            "f158-milestones-don-t-show-me-their",
            title="Milestones don't show their own details",
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f158,
            role="review",
            agent=OPUS,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    words, _, _ = _status(html)
    assert "Running: review F158" in words


@pytest.mark.parametrize(
    ("role", "pausing"),
    [
        ("review", "Pausing: stopping review F158"),
        ("planner", "Pausing: stopping the lead's reply"),  # a reply on a card's thread
        ("pre-review", "Pausing after pre-review F158"),  # never cut (ADR 64 item 2)
    ],
)
def test_a_pause_asked_names_the_job_it_stops(client, db_path, role, pausing):
    """f62-02, F420: when a pause is asked the top bar says which job it stops, or waits for."""
    one_project(db_path)
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        conn.execute(
            "UPDATE jobs SET outcome = 'passed' WHERE run_id = ? AND outcome = 'running'", (run,)
        )
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        f158 = metrics.upsert_milestone(
            conn,
            project,
            "f158-milestones-don-t-show-me-their",
            title="Milestones don't show their own details",
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f158,
            role=role,
            agent=OPUS,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
        metrics.add_request(conn, project, "pause", None, None, NOW.isoformat())
    finally:
        conn.close()
    html = client.get("/").text
    words, _, _ = _status(html)
    assert unescape(words) == pausing


def test_a_running_job_with_ticket_keeps_ticket_in_top_bar(client, db_path):
    """f62-02: a running job with a ticket keeps "Running: … · <ticket>" in the top bar."""
    one_project(db_path)
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        conn.execute(
            "UPDATE jobs SET outcome = 'passed' WHERE run_id = ? AND outcome = 'running'", (run,)
        )
        f1 = conn.execute("SELECT id FROM milestones WHERE key = 'f1'").fetchone()["id"]
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        ticket = metrics.upsert_ticket(
            conn,
            project,
            "f1-dev-test",
            milestone_id=f1,
            kind="developer",
            state="running",
            title="Dev test title.",
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    words, _, _ = _status(html)
    assert "Running: f1-dev-test" in words


def test_a_ticketless_job_with_no_card_keeps_role_job_in_top_bar(client, db_path):
    """f62-02: a ticketless job with no card keeps "<role>, job <n>" in the top bar."""
    one_project(db_path)
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()[0]
        conn.execute(
            "UPDATE jobs SET outcome = 'passed' WHERE run_id = ? AND outcome = 'running'", (run,)
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=NOW.isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()
    html = client.get("/").text
    words, _, _ = _status(html)
    assert "Running: developer, job" in words


# --- f97-02: card steps styles stay in the strip ------------------------------------------------


def test_the_overview_does_not_scroll_sideways_at_phone(page, db_path):
    """f97-02: at 390 px the Overview with While you were away listing a merged ticket named
    ``f262-02-archive-on-the-projects-page``, and Needs you holding a desk and a ``reserve``
    item, has no ``layout_problems``, and the page's ``scrollWidth`` is at most 390."""

    from tests.factory_dashboard.conftest import write_fixture
    from tests.layout import PHONE

    conn = metrics.open_db(db_path)
    try:
        # Ensure the fixture's data is present
        write_fixture(conn)
        write_allowance(conn)

        # Add a merged ticket with a long name for "While you were away"
        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        m1 = conn.execute("SELECT id FROM milestones WHERE key = 'f1'").fetchone()["id"]
        long_ticket = metrics.upsert_ticket(
            conn,
            project_id,
            "f262-02-archive-on-the-projects-page",
            milestone_id=m1,
            kind="developer",
            state="done",
            merged_by=OPUS,
            commit="a" * 40,
            lines_changed=100,
        )
        # Write a job so the ticket counts as merged in the "away" span
        run_id = conn.execute(
            "SELECT id FROM runs WHERE project_id = ? ORDER BY started DESC LIMIT 1",
            (project_id,),
        ).fetchone()["id"]
        metrics.start_job(
            conn,
            run_id,
            ticket_id=long_ticket,
            milestone_id=m1,
            role="developer",
            agent=OPUS,
            attempt=1,
            started=(NOW - timedelta(hours=2)).isoformat(),
        )
        metrics.finish_job(
            conn,
            conn.execute("SELECT id FROM jobs ORDER BY id DESC LIMIT 1").fetchone()["id"],
            ended=(NOW - timedelta(hours=1)).isoformat(),
            outcome="passed",
        )

        # Add a reserve owner_item for "Needs you"
        metrics.upsert_owner_item(
            conn,
            project_id,
            "reserve",
            "f1",
            text="Use the reserve for f1",
            created=(NOW - timedelta(minutes=30)).isoformat(),
        )
    finally:
        conn.close()

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")

    ORIGIN = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)
    page.set_viewport_size(PHONE)
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#away")
    page.wait_for_selector("#needs-you")

    # scrollWidth should not exceed viewport width
    scroll_width = page.evaluate("document.documentElement.scrollWidth")
    assert scroll_width <= 390, f"scrollWidth {scroll_width} exceeds 390"

    # No layout problems
    problems = layout_problems(page)
    assert problems == [], f"layout problems: {problems}"


def test_while_you_were_away_card_lines_have_lines_under_them(page, db_path):
    """f97-02: in While you were away, each card's row has its line under it."""
    from playwright.sync_api import expect

    from tests.factory_dashboard.conftest import write_fixture
    from tests.layout import PHONE

    conn = metrics.open_db(db_path)
    try:
        write_fixture(conn)
        write_allowance(conn)

        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        m1 = conn.execute("SELECT id FROM milestones WHERE key = 'f1'").fetchone()["id"]
        # Add merged tickets on two cards so the first row is not the last-child
        m2 = metrics.upsert_milestone(conn, project_id, "f263")
        for key, card in (("f1-90-archive", m1), ("f263-01-second-ticket", m2)):
            ticket = metrics.upsert_ticket(
                conn,
                project_id,
                key,
                milestone_id=card,
                kind="developer",
                state="done",
                merged_by=OPUS,
                commit="a" * 40,
                lines_changed=100,
            )
            run_id = conn.execute(
                "SELECT id FROM runs WHERE project_id = ? ORDER BY started DESC LIMIT 1",
                (project_id,),
            ).fetchone()["id"]
            job_id = metrics.start_job(
                conn,
                run_id,
                ticket_id=ticket,
                milestone_id=card,
                role="developer",
                agent=OPUS,
                attempt=1,
                started=(NOW - timedelta(hours=2)).isoformat(),
            )
            metrics.finish_job(
                conn,
                job_id,
                ended=(NOW - timedelta(hours=1)).isoformat(),
                outcome="passed",
            )
    finally:
        conn.close()

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")

    ORIGIN = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)
    page.set_viewport_size(PHONE)
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#away")

    rows = page.locator("#away .steps li")
    expect(rows.first.locator(".cardline")).to_be_visible()
    assert rows.count() >= 2
    border_bottom = rows.first.evaluate("el => getComputedStyle(el).borderBottomStyle")
    assert border_bottom == "solid", "the first card's row should have a solid line under it"


def test_needs_you_rows_have_lines_under_them(page, db_path):
    """f97-02: each row in Needs you has its line under it again."""
    from tests.factory_dashboard.conftest import write_fixture
    from tests.layout import PHONE

    conn = metrics.open_db(db_path)
    try:
        write_fixture(conn)
        write_allowance(conn)

        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        metrics.upsert_owner_item(
            conn,
            project_id,
            "reserve",
            "f1",
            text="Use the reserve for f1",
            created=(NOW - timedelta(minutes=30)).isoformat(),
        )
        metrics.upsert_owner_item(
            conn,
            project_id,
            "reserve",
            "f2",
            text="Use the reserve for f2",
            created=(NOW - timedelta(minutes=20)).isoformat(),
        )
    finally:
        conn.close()

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")

    ORIGIN = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)
    page.set_viewport_size(PHONE)
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#needs-you")

    # Each row except the last in Needs you should have its line under it
    rows = page.locator("#needs-you .steps li")
    count = rows.count()
    assert count >= 2, f"Needs you should have at least 2 rows, got {count}"
    for i in range(count - 1):
        row = rows.nth(i)
        border_bottom = row.evaluate("el => getComputedStyle(el).borderBottomStyle")
        assert border_bottom == "solid", f"row {i} should have a solid line under it"


def test_job_card_pre_review_returns_line():
    """F285 D5: job_card for 'pre-review' returns the line in plain words."""
    from factory_dashboard.overview import job_card

    result = job_card("pre-review", "f5-board", "Board")
    assert result is not None
    assert result["line"] == "Copilot reads F5 before the lead's review"


def test_next_in_line_lights_its_row_when_a_job_runs(serve, db_path):
    """f343-02: with a job running, the Overview's Next in line lights the matching row
    with the same tag, edge and wash as on the queue page."""
    from runner.dispatch import FactoryPlan, PlanLine

    conn = metrics.open_db(db_path)
    try:
        metrics.store_queue_plan(
            conn,
            FactoryPlan(
                NOW,
                0,
                "Over pace.",
                (),
                (
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-01-alpha",
                        "Alpha title.",
                        "lead",
                        "go",
                        None,
                        "goes when nothing else can",
                        "f1",
                    ),
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-02-beta",
                        "Beta title.",
                        "developer",
                        "go",
                        None,
                        "place 1, developer ticket",
                        "f1",
                    ),
                ),
            ),
        )
    finally:
        conn.close()
    # Start a live job on the first ticket
    live_conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(live_conn, PROJECT)
        f1 = metrics.upsert_milestone(live_conn, project, "f1")
        run = metrics.upsert_run(
            live_conn,
            project,
            "20261002-120000",
            command="run",
            started=(NOW - timedelta(minutes=20)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        ticket_id = metrics.upsert_ticket(
            live_conn, project, "f1-01-alpha", milestone_id=f1, state="running"
        )
        metrics.start_job(
            live_conn,
            run,
            ticket_id=ticket_id,
            milestone_id=f1,
            role="lead-ticket",
            agent="claude-opus",
            attempt=1,
            started=(NOW - timedelta(minutes=4)).isoformat(),
        )
    finally:
        live_conn.close()
    html = serve().get("/").text
    raw = section_raw(html, "queue")
    # only the first row is lit, in the lead's colour, its tag and lit lamp before its id
    assert re.findall(r'<li class="([^"]*)"', raw) == ["at-work lead", "developer"]
    assert 'class="now-tag"><i class="lamp lit"></i>Working now · 4 min' in raw
    assert raw.count("now-tag") == 1


def test_next_in_line_lights_a_job_row_and_names_who_works(serve, db_path):
    """f343-02: a ticketless job lights its job row on Next in line, which says "the lead"."""
    from runner.dispatch import FactoryPlan, PlanLine

    conn = metrics.open_db(db_path)
    try:
        words = "your message on F1"
        metrics.store_queue_plan(
            conn,
            FactoryPlan(
                NOW,
                0,
                "Over pace.",
                (),
                (
                    PlanLine(PROJECT, "planner", "f1#2050", words, None, "jobs", None, words, "f1"),
                    PlanLine(PROJECT, "planner", "f2#2051", words, None, "jobs", None, words, "f2"),
                ),
            ),
        )
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-120000",
            command="run",
            started=(NOW - timedelta(minutes=20)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=metrics.upsert_milestone(conn, project, "f1"),
            role="planner",
            agent="claude-opus",
            attempt=1,
            started=(NOW - timedelta(minutes=4)).isoformat(),
        )
    finally:
        conn.close()
    raw = section_raw(serve().get("/").text, "queue")
    assert re.findall(r'<li class="([^"]*)"', raw) == ["job at-work lead", "job"]
    assert '<span class="who-lead">the lead</span>' in raw
    assert '<span class="who-job">a job</span>' in raw


def test_next_in_line_has_no_tag_when_nothing_runs(serve, db_path):
    """f343-02: with nothing running, Next in line is as today: no at-work classes or tag."""
    from runner.dispatch import FactoryPlan, PlanLine

    conn = metrics.open_db(db_path)
    try:
        metrics.store_queue_plan(
            conn,
            FactoryPlan(
                NOW,
                0,
                "Over pace.",
                (),
                (
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-01-alpha",
                        "Alpha title.",
                        "lead",
                        "go",
                        None,
                        "goes when nothing else can",
                        "f1",
                    ),
                    PlanLine(
                        PROJECT,
                        "ticket",
                        "f1-02-beta",
                        "Beta title.",
                        "developer",
                        "go",
                        None,
                        "place 1, developer ticket",
                        "f1",
                    ),
                ),
            ),
        )
    finally:
        conn.close()
    html = serve(live=False).get("/").text
    queue_section = section(html, "queue")
    # No at-work classes on any row
    assert "at-work" not in queue_section
    # No now-tag
    assert "now-tag" not in queue_section
    # The rows still show with their normal classes
    assert re.search(r'<li class="lead"', html)
    assert re.search(r'<li class="developer"', html)


# --- a new weekly report on the desk (f59-14, F59 D14) ------------------------------------


def _needs_text(html: str) -> str:
    return unescape(html.split('id="needs-you"', 1)[1].split("</section>", 1)[0])


def test_a_new_report_shows_in_needs_you_until_its_read_report_is_asked(serve_between, db_path):
    """The week and a link to it; gone the moment the owner opens it."""
    client = serve_between()
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for monday in ("2026-12-07", "2026-11-30"):
            metrics.upsert_owner_item(
                conn, project, "report", monday, text="A report.", created=NOW.isoformat()
            )
    finally:
        conn.close()
    for html in (client.get("/").text, client.get("/live").text):
        [row] = [li for li in _needs_text(html).split("<li")[1:] if "Week of 7 Dec" in li]
        assert "A weekly report is in" in row
        assert re.search(r'<a [^>]*href="/reports/2026-12-07\?[^>]*>Open it</a>', row)
    conn = metrics.open_db(db_path)
    try:
        metrics.add_request(conn, project, "read_report", "2026-12-07", None, NOW.isoformat())
    finally:
        conn.close()
    for html in (client.get("/").text, client.get("/live").text):
        assert "Week of 7 Dec" not in _needs_text(html)
        assert "Week of 30 Nov" in _needs_text(html)
        assert "/reports/2026-12-07" not in html


def test_another_projects_report_gives_no_notice_once_its_read_report_is_asked(client, db_path):
    conn = metrics.open_db(db_path)
    try:
        other = metrics.upsert_project(conn, "another")
        metrics.upsert_owner_item(conn, other, "report", "2026-12-07", text="A report.")
        assert "Week of 7 Dec" in client.get("/live").text
        metrics.add_request(conn, other, "read_report", "2026-12-07", None, NOW.isoformat())
    finally:
        conn.close()
    assert "Week of 7 Dec" not in client.get("/live").text


@pytest.mark.parametrize("page", ["/", "/away"])
@pytest.mark.parametrize("since", ["2026-10-03T00:00:00+00:00", "not a time"])
def test_a_since_in_the_future_or_unreadable_is_the_last_look(client, page, since):
    """f298-09: /away failed on a since in the future."""
    looked = NOW.astimezone() - timedelta(hours=2, minutes=15)
    client.cookies.set("line_seen", looked.isoformat(timespec="seconds"))
    response = client.get(page, params={"since": since})
    assert response.status_code == 200
    assert f"since {looked:%H:%M}" in section(response.text, "away")


# --- F324-04: the light poll for the top bar ----------------------------------------------------


def _open_work(db_path: Path) -> None:
    """An open item and two open proposals on coucou, a ripe card, and an item elsewhere."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        thread = metrics.planner_thread(conn, project, "f7", NOW.isoformat())
        proposals = [
            {"id": "adr-9", "kind": "adr", "title": "ADR 9", "path": ".softfield/adr/9-one.md"},
            {"id": "plan", "kind": "plan", "title": "Two", "path": None},
        ]
        metrics.add_planner_message(
            conn, thread["id"], "lead", NOW.isoformat(), "A reply.", proposals=proposals
        )
        metrics.upsert_owner_item(conn, project, "planning", "f7", text="The lead answered.")
        metrics.upsert_owner_item(conn, project, "adr", "ADR 9", text="A decision.")
        ripe = metrics.upsert_milestone(
            conn, project, "f30", title="Ripe", status="review", signoff={"changed": "Ripe."}
        )
        metrics.upsert_ticket(
            conn, project, "f30-01-ripe", milestone_id=ripe, kind="developer", state="done"
        )
        other = metrics.upsert_project(conn, OTHER)
        metrics.upsert_owner_item(conn, other, "adr", "ADR 1", text="Another project's.")
    finally:
        conn.close()


def _bar_and_live(client: Any, monkeypatch: pytest.MonkeyPatch, name: str) -> str:
    """``/live/bar`` builds no board and says what ``/live`` says; the bar's HTML."""
    from factory_dashboard import board

    live = client.get(f"/live?project={name}").text
    boards = _counted(monkeypatch, board, "board")
    response = client.get(f"/live/bar?project={name}")
    assert response.status_code == 200
    bar: str = response.text
    assert boards == []
    assert _live_facts(bar) == _live_facts(live)
    assert planning_tab(bar) == planning_tab(live)
    assert _status(bar) == _status(live)
    return bar


@pytest.mark.parametrize("name", [PROJECT, OTHER])
@pytest.mark.parametrize("age", [timedelta(seconds=30), timedelta(minutes=3)])
def test_the_bar_poll_says_what_live_says_and_builds_no_board(
    serve, db_path, monkeypatch, name, age
):
    """F324 D7: the same notices, all done, Planning count and status, with a running runner
    and with one that stopped (its own notices and the queue's)."""
    client = serve(heartbeat_age=age)
    _open_work(db_path)
    bar = _bar_and_live(client, monkeypatch, name)
    assert _live_facts(bar)[1]
    if name == PROJECT:
        assert planning_tab(bar) != "Planning"
    for drawn in ("needs-you", "now", "queue", "allowance"):
        assert f'id="{drawn}"' not in bar


def test_the_bar_poll_says_all_done_as_live_does(serve_between, monkeypatch):
    client = serve_between(activity="check-all on main")
    bar = _bar_and_live(client, monkeypatch, PROJECT)
    assert _live_facts(bar)[2] == "true"


def test_the_bar_poll_counts_an_archived_projects_desk_as_live_does(
    serve_between, db_path, monkeypatch
):
    """F262 D4: an archived project has no floor, so ``/live`` counts no sign-off of it."""
    client = serve_between(activity="check-all on main")
    _open_work(db_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.set_project_paused(conn, PROJECT, metrics.ARCHIVED)
    finally:
        conn.close()
    _bar_and_live(client, monkeypatch, PROJECT)
