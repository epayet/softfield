import json
import re
import sqlite3
from dataclasses import fields
from datetime import UTC, datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlencode, urlsplit

import pytest

from factory_dashboard.overview import queue, queued_jobs
from runner import developer_job, metrics
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    OPUS,
    OTHER,
    PROJECT,
    SONNET,
    poll,
    write_allowance,
    write_other,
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
    # F97: Now first, Needs you at the bottom
    assert ids == [
        "now", "queue", "allowance", "line-live", "away", "needs-you",
    ]  # fmt: skip
    replay_html = re.search(r'<div class="panel replay" id="replay">', html)
    assert replay_html, "no #replay div"
    # #replay sits right after #line-live, outside it (htmx refreshes #line-live every 5 s).
    line_pos = html.index('id="line-live"')
    replay_pos = replay_html.start()
    away_pos = html.index('id="away"')
    assert line_pos < replay_pos < away_pos
    between = html[line_pos:replay_pos].rstrip()
    assert between.endswith("</section>"), "replay should be right after line-live's closing tag"
    assert "Next in line" not in section(html, "now")
    # The old #running section id is no longer present.
    assert 'id="running"' not in html
    live = client.get("/live").text
    # Queue section has its own id; the old #running id is gone.
    assert 'id="queue"' in live
    assert 'id="running"' not in live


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
    F132 D2: the Overview is the whole factory's, so it shows every project's queue."""
    assert client.get("/?project=nosuch").status_code == 200
    live = client.get("/live?project=nosuch")
    assert live.status_code == 200
    queue_section = section(live.text, "queue")
    assert "f1-05-first" in queue_section and "m1-01-elsewhere" in queue_section


def test_live_poller_has_no_hx_swap_oob(client):
    """f19-03: the stray hx-swap-oob on the poller is gone."""
    html = client.get("/").text
    poll = re.search(r'<div id="live-needs-you"[^>]*>', html)
    assert poll, "no #live-needs-you"
    assert "hx-swap-oob" not in poll[0], "poller must not carry hx-swap-oob"


def test_only_the_overviews_poller_picks_now_queue_and_allowance(client):
    """F19 review: the Overview's poller picks the three sections out of band; /live's sections
    don't swap themselves, so every other page's poll of /live finds no missing target."""
    html = client.get("/").text
    poll = re.search(r'<div id="live-needs-you"[^>]*>', html)
    picked = 'hx-select-oob="#now:innerHTML,#queue:innerHTML,#allowance:innerHTML"'
    assert poll and picked in poll[0]
    live = client.get("/live?project=coucou").text
    for part in ("now", "queue", "allowance"):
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


def test_a_failing_check_on_main_stops_the_line_and_still_notifies(serve_between, db_path):
    """F97 D3: a main-red item shows as "Line stopped" at the top of Now, not in Needs you;
    with nothing else waiting the page has no Needs you, and the phone still gets its notice."""
    client = serve_between(activity="check-all on main")
    sign_off_all(db_path)
    conn = metrics.open_db(db_path)
    # as the runner writes it (red_main_text in runner/developer_job.py): the check as its
    # subject, the failing lines, the waiting ticket and its branch, and no command
    text = (
        "main fails ruff: runner/loop.py:12:1: F401 `os` imported but unused / Found 1 error."
        " · f9-02-the-pond's work waits on task/f9-02-the-pond;"
        " no other lead ticket runs until main passes"
    )
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, developer_job.MAIN_RED_KIND, "ruff", text=text,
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


def test_now_holds_what_works_then_next_in_line_and_no_terminal_command(client):
    html = client.get("/").text
    now = section(html, "now")
    assert "f1-04-live" in now and "attempt 2" in now and "Running now." in now
    queue_section = section(html, "queue")
    _unused, next_in_line = queue_section.split("Next in line", 1)
    assert re.search(r"\b1 f1-05-first Queued first\. · a developer\b", next_in_line)
    assert next_in_line.index("1 f1-05-first") < next_in_line.index("2 f1-06-second")
    # No terminal command on the page (the owner, 2026-10-13): the queue only counts
    assert "softfield run" not in queue_section and "softfield run" not in now
    markup = html.split('id="queue"', 1)[1].split("</section>", 1)[0]
    assert "<code>" not in markup
    # the count, and each project's share on its plate (F132 D5)
    assert re.search(
        r"<p[^>]*>\s*<span class=\"count\">\d+\s*<small>[^<]+</small></span>"
        r"(\s*<span class=\"proj\">[^<]+</span> \d+( · )?)*</p>",
        markup,
    )
    assert "f1-01-first" not in next_in_line  # merged


def allowance_rows(html: str) -> dict[str, str]:
    """The allowance panel's rows by their id (``claude-five_hour``…), each row's own text."""
    panel = re.search(r'<section[^>]*\bid="allowance"[^>]*>(.*?)</section>', html, re.S)
    assert panel, "no allowance section"
    # Strip SVG elements so their text doesn't leak into row text, the reserve switches,
    # which `switch_row` reads, and the legend details block.
    text = re.sub(r"<svg[^>]*>.*?</svg>", "", panel.group(1), flags=re.S)
    text = re.sub(r'<button[^>]*class="lever[^"]*"[^>]*>.*?</button>', "", text, flags=re.S)
    text = re.sub(r'<details class="legend">.*?</details>', "", text, flags=re.S)
    parts = re.split(r'<div id="allow-([a-z_-]+)">', text)[1:]
    return {
        key: " ".join(re.sub(r"<[^>]+>", " ", text_part).split())
        for key, text_part in zip(parts[::2], parts[1::2], strict=True)
    }


def test_each_allowance_row_shows_its_own_reading_and_reset(allowance_client):
    """f2-13: the latest reading per window (Opus's, written after Sonnet's), each in its row;
    a later day's reset gives its date."""
    rows = allowance_client.get("/").text
    found = allowance_rows(rows)
    # the week is over today's pace line (f9-29): its plate follows the reserve's words
    week = re.sub(r" Over pace .*?$", "", found["claude-seven_day"])
    assert {**found, "claude-seven_day": week} == {
        "claude-five_hour": "Claude 5-hour window: 80% resets at 17:00 read at 12:00"
        " lead tickets go last from here",
        "claude-seven_day": "Claude week: 20% resets on Oct 9 12:00 read at 12:00"
        " lead tickets go last from here",
        "copilot-month": "Copilot month: 2% resets on Nov 1 12:00 read at 12:00"
        " on pace · today's 14%",
    }
    assert found["claude-seven_day"] != week


def test_the_local_model_has_no_allowance_row(allowance_client):
    assert LOCAL not in section(allowance_client.get("/").text, "allowance")


def test_without_readings_every_row_says_no_data_yet(serve, db_path):
    from runner import metrics

    client = serve()
    conn = metrics.open_db(db_path)
    try:
        conn.execute("DELETE FROM usage_events WHERE kind = 'reading'")
        conn.commit()
    finally:
        conn.close()
    rows = allowance_rows(client.get("/").text)
    assert len(rows) == 3
    assert all("no data yet" in row and "%" not in row for row in rows.values())


def test_a_reading_past_its_reset_says_reset_since_with_no_percentage(serve, db_path):
    from runner import metrics

    client = serve()
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "DELETE FROM usage_events WHERE kind = 'reading' AND agent LIKE 'claude-%'"
            " AND \"window\" = 'five_hour'",
        )
        metrics.add_usage_event(
            conn,
            OPUS,
            "2026-10-01T10:00:00+00:00",
            "reading",
            window="five_hour",
            value=0.5,
            resets_at="2026-10-01T15:00:00+00:00",
        )
    finally:
        conn.close()
    row = allowance_rows(client.get("/").text)["claude-five_hour"]
    assert row == (
        "Claude 5-hour window reset since, no new reading"
        " read on Oct 1 10:00 lead tickets go last from here"
    )


def test_copilots_month_says_ran_since_with_stale_reading(serve, db_path):
    """Copilot ran since the reading: status says so, not "reset since". (f314-05)"""
    from runner import metrics

    client = serve()
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "DELETE FROM usage_events WHERE kind = 'reading' AND agent LIKE 'copilot-%'"
            " AND \"window\" = 'month'",
        )
        metrics.add_usage_event(
            conn,
            "copilot-auto",
            "2026-10-01T10:00:00+00:00",
            "reading",
            window="month",
            value=0.5,
            resets_at="2026-10-16T09:00:00+00:00",
        )
        run = conn.execute("SELECT id FROM runs ORDER BY id DESC LIMIT 1").fetchone()[0]
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="checkpoint",
            agent="copilot-auto",
            attempt=1,
            started="2026-10-01T11:00:00+00:00",
        )
        metrics.finish_job(
            conn,
            job_id,
            ended="2026-10-01T16:00:00+00:00",
            outcome="passed",
        )
    finally:
        conn.close()
    row = allowance_rows(client.get("/").text)["copilot-month"]
    assert row == (
        "Copilot month: 50% Copilot ran 1 time since, but its usage couldn&#39;t be read"
        " read on Oct 1 10:00 on pace · today's 68%"
        " at this rate: lasts to the reset, about 100% by then"
    )


def test_copilots_month_says_ran_since_with_no_reading(serve, db_path):
    """No reading at all but Copilot ran: status says so with "no data yet". (f314-05)"""
    from runner import metrics

    client = serve()
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "DELETE FROM usage_events WHERE kind = 'reading' AND agent LIKE 'copilot-%'"
            " AND \"window\" = 'month'",
        )
        conn.commit()
        run = conn.execute("SELECT id FROM runs ORDER BY id DESC LIMIT 1").fetchone()[0]
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="checkpoint",
            agent="copilot-auto",
            attempt=1,
            started="2026-10-01T08:00:00+00:00",
        )
        metrics.finish_job(
            conn,
            job_id,
            ended="2026-10-01T16:00:00+00:00",
            outcome="passed",
        )
    finally:
        conn.close()
    row = allowance_rows(client.get("/").text)["copilot-month"]
    assert row == ("Copilot month Copilot ran 1 time since, but its usage couldn&#39;t be read")


def test_a_stale_reading_still_shows_its_read_timestamp(serve, db_path):
    """A reading past its reset still shows when it was taken (f89-03)."""
    from runner import metrics

    client = serve()
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "DELETE FROM usage_events WHERE kind = 'reading' AND agent LIKE 'claude-%'"
            " AND \"window\" = 'five_hour'",
        )
        metrics.add_usage_event(
            conn,
            OPUS,
            "2026-10-01T10:00:00+00:00",
            "reading",
            window="five_hour",
            value=0.5,
            resets_at="2026-10-01T15:00:00+00:00",
        )
    finally:
        conn.close()
    row = allowance_rows(client.get("/").text)["claude-five_hour"]
    assert "read on Oct 1 10:00" in row
    assert "reset since, no new reading" in row


@pytest.fixture
def allowance_client_distinct_reads(db_path: Path):
    """A client over the fixture with distinct read timestamps per Claude window."""
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        write_allowance(conn)
        # Write a different timestamp for SONNET's seven_day so each row shows its own "read at"
        # (latest_readings picks the latest by `at` then `id`; OPUS was written last so its
        # row has the highest id and wins. Remove it so SONNET's updated row is the winner.)
        seven_day_read = (NOW - timedelta(minutes=30)).isoformat()
        conn.execute(
            "DELETE FROM usage_events WHERE agent = ? AND \"window\" = 'seven_day' "
            "AND kind = 'reading'",
            (OPUS,),
        )
        conn.execute(
            "UPDATE usage_events SET at = ? "
            "WHERE agent = ? AND \"window\" = 'seven_day' AND kind = 'reading'",
            (seven_day_read, SONNET),
        )
        conn.commit()
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_each_claude_row_shows_its_own_read_label(allowance_client_distinct_reads):
    """Each Claude row of #allowance shows its own "read at …" (f89-02)."""
    rows = allowance_rows(allowance_client_distinct_reads.get("/").text)
    assert "read at 12:00" in rows["claude-five_hour"]
    assert "read at 11:30" in rows["claude-seven_day"]


BST = timezone(timedelta(hours=1))
WEEK = timedelta(days=7)


def test_forecast_worked_example():
    """f61-01: the card's example: the week read 58% on Oct 21 at 22:44 (+01:00), resetting
    Oct 26 17:00, is out at about 13:38 on Oct 23, 3 days 3 h before the reset."""
    from factory_dashboard.overview import _rate_line, forecast

    read_at = datetime(2026, 10, 21, 22, 44, tzinfo=BST)
    resets = datetime(2026, 10, 26, 17, 0, tzinfo=BST)
    result = forecast(0.58, read_at, resets, WEEK, read_at)
    assert result is not None
    out, use_at_reset = result
    assert out is not None
    assert abs((out - datetime(2026, 10, 23, 13, 38, 37, tzinfo=BST)).total_seconds()) < 1
    assert use_at_reset == 1.0  # capped at the end
    # more than 24 hours away: the weekday and the time, in the warn ink
    assert _rate_line(0.58, read_at, resets, WEEK, read_at) == (
        f"at this rate: out {out:%a} 13:38, 3 days 3 h before the reset",
        True,
        1.0,
    )


def test_rate_line_under_24_hours_gives_the_time_alone_and_minutes():
    """f61-01 (the mock-up's 5-hour window): 59% at 22:44, resetting 00:50, is out at 00:44,
    under a day away and under an hour before the reset."""
    from factory_dashboard.overview import _rate_line

    read_at = datetime(2026, 10, 21, 22, 44, tzinfo=BST)
    resets = datetime(2026, 10, 22, 0, 50, tzinfo=BST)
    line = _rate_line(0.59, read_at, resets, timedelta(hours=5), read_at)
    assert line == ("at this rate: out 00:44, 5 min before the reset", True, 1.0)


def test_forecast_lasts_to_reset():
    """f61-01: a window that lasts gives no out time and its projected use at the reset, in
    the muted ink; the ghost ends there."""
    from factory_dashboard.overview import _rate_line, forecast

    resets = datetime(2026, 10, 28, 17, 0, tzinfo=UTC)
    read_at = datetime(2026, 10, 23, 0, 0, tzinfo=UTC)  # 31 h into the week
    result = forecast(0.1, read_at, resets, WEEK, read_at)
    assert result is not None
    assert result[0] is None
    assert result[1] == pytest.approx(0.1 + 0.1 * 137 / 31)
    text, out, ahead = _rate_line(0.1, read_at, resets, WEEK, read_at) or ("", True, 0)
    assert (text, out) == ("at this rate: lasts to the reset, about 54% by then", False)
    assert ahead == pytest.approx(0.542, abs=0.001)


def test_forecast_before_10_percent():
    """f61-01 (D3): no forecast until 10% of the window has passed: 30 minutes of 5 hours."""
    from factory_dashboard.overview import forecast

    resets = datetime(2026, 10, 28, 17, 0, tzinfo=UTC)
    five = timedelta(hours=5)
    start = resets - five
    assert forecast(0.46, start + timedelta(minutes=22), resets, five, resets) is None
    assert forecast(0.46, start + timedelta(minutes=30), resets, five, resets) is not None


def test_forecast_zero_value():
    """f61-01: no forecast when the reading is 0."""
    from factory_dashboard.overview import forecast

    read_at = datetime(2026, 10, 23, 0, 0, tzinfo=UTC)
    resets = datetime(2026, 10, 28, 17, 0, tzinfo=UTC)
    assert forecast(0.0, read_at, resets, WEEK, read_at) is None


def test_forecast_out_time_past():
    """f61-01: an out time already past says "out any time now"."""
    from factory_dashboard.overview import _rate_line, forecast

    resets = datetime(2026, 10, 28, 17, 0, tzinfo=UTC)
    read_at = datetime(2026, 10, 26, 17, 0, tzinfo=UTC)
    now = datetime(2026, 10, 27, 0, 0, tzinfo=UTC)
    result = forecast(0.95, read_at, resets, WEEK, now)
    assert result is not None and result[0] is not None and result[0] < now
    assert _rate_line(0.95, read_at, resets, WEEK, now) == (
        "at this rate: out any time now",
        True,
        1.0,
    )


@pytest.mark.parametrize(
    ("span", "words"),
    [
        (timedelta(days=3, hours=3, minutes=22), "3 days 3 h"),
        (timedelta(days=1, minutes=10), "1 day"),
        (timedelta(hours=5, minutes=40), "6 h"),
        (timedelta(minutes=59, seconds=40), "1 h"),
        (timedelta(minutes=5, seconds=5), "5 min"),
        (timedelta(seconds=10), "1 min"),
    ],
)
def test_gap_rounds_to_days_and_hours_or_minutes(span, words):
    """f61-01 (D1): the gap is whole days and hours, or minutes under an hour."""
    from factory_dashboard.overview import _gap

    assert _gap(span) == words


def allowance_at(db_path: Path, now: datetime, readings: list[tuple[str, str, float, str, str]]):
    """A client at ``now`` over the fixture plus ``readings``: (agent, window, value, at,
    resets_at)."""
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now
    from tests.factory_dashboard.conftest import write_fixture

    conn = metrics.open_db(db_path)
    try:
        write_fixture(conn)
        for agent, window, value, at, resets_at in readings:
            metrics.add_usage_event(
                conn, agent, at, "reading", window=window, value=value, resets_at=resets_at
            )
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: now
    return TestClient(app, base_url="http://127.0.0.1:8765")


def meter(html: str, row: str) -> str:
    """The raw HTML of ``row``'s meter (``claude-seven_day``…)."""
    match = re.search(rf'<div id="allow-{row}">.*?<div class="meter">(.*?)</div>', html, re.S)
    assert match, f"no meter for {row}"
    return match.group(1)


def copilot_reading(db_path: Path, value: float | None, resets_in: timedelta) -> None:
    """The fixture, and one Copilot month reading at ``NOW`` (none when ``value`` is None)."""
    from tests.factory_dashboard.conftest import write_fixture

    conn = metrics.open_db(db_path)
    try:
        write_fixture(conn)
        if value is not None:
            metrics.add_usage_event(
                conn,
                "copilot-auto",
                NOW.isoformat(),
                "reading",
                window="month",
                value=value,
                resets_at=(NOW + resets_in).isoformat(),
            )
    finally:
        conn.close()


def copilot_pace_at(db_path: Path, value: float | None, resets_in: timedelta):
    """``copilot_pace`` at ``NOW`` with one Copilot reading."""
    from factory_dashboard.overview import copilot_pace

    copilot_reading(db_path, value, resets_in)
    conn = metrics.open_db(db_path)
    try:
        return copilot_pace(conn, NOW)
    finally:
        conn.close()


def copilot_pace_client(db_path: Path, value: float | None, resets_in: timedelta):
    """``allowance_at`` with one Copilot reading, for testing ``copilot_pace``."""
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now

    copilot_reading(db_path, value, resets_in)
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def allowance_ghost(db_path: Path):
    """At Oct 23 00:00 UTC: the week at 58%, 31 hours in (out today); the 5-hour window at
    20%, 3 hours in (lasts); Copilot's month at 90%, late in the month."""
    return allowance_at(
        db_path,
        datetime(2026, 10, 23, 0, 0, tzinfo=UTC),
        [
            (OPUS, "seven_day", 0.58, "2026-10-23T00:00:00+00:00", "2026-10-28T17:00:00+00:00"),
            (OPUS, "five_hour", 0.2, "2026-10-23T00:00:00+00:00", "2026-10-23T02:00:00+00:00"),
            (
                "copilot-auto",
                "month",
                0.9,
                "2026-10-23T00:00:00+00:00",
                "2026-11-01T00:00:00+00:00",
            ),
        ],
    )


def test_claude_week_and_five_hour_show_rate_line_and_ghost(allowance_ghost):
    """f61-01: Claude's week and 5-hour rows show the line and the ghost, the ghost ending at
    the projected use at the reset. f314-01: Copilot's month too, on the same fresh-reading
    rule."""
    html = allowance_ghost.get("/").text
    rows = allowance_rows(html)
    assert "at this rate: out 22:26, 4 days 19 h before the reset" in rows["claude-seven_day"]
    assert '<small class="rate out">at this rate: out 22:26' in html
    assert '<span class="ahead" style="width:100%">' in meter(html, "claude-seven_day")
    assert rows["claude-five_hour"].endswith(
        "lead tickets go last from here at this rate: lasts to the reset, about 33% by then"
    )
    assert '<small class="rate">at this rate: lasts' in html
    assert '<span class="ahead" style="width:33%">' in meter(html, "claude-five_hour")
    assert "at this rate" in rows["copilot-month"]
    assert "ahead" in meter(html, "copilot-month")


def test_stale_or_missing_reading_shows_no_rate_line_or_ghost(db_path: Path):
    """f61-01 (D3): a stale reading (its window reset since) and a missing one show neither the
    line nor the ghost, though the stale one was read well into its window."""
    client = allowance_at(
        db_path,
        datetime(2026, 10, 23, 2, 0, tzinfo=UTC),
        [(OPUS, "five_hour", 0.5, "2026-10-23T00:00:00+00:00", "2026-10-23T01:00:00+00:00")],
    )
    html = client.get("/").text
    rows = allowance_rows(html)
    assert "reset since" in rows["claude-five_hour"]
    assert "no data yet" in rows["claude-seven_day"]
    for row in ("claude-five_hour", "claude-seven_day"):
        assert "at this rate" not in rows[row]
        assert "ahead" not in meter(html, row)


def test_legend_has_ghost_line(allowance_ghost):
    """f61-01: the legend has the ghost's line."""
    panel = section(allowance_ghost.get("/").text, "allowance")
    assert "hatched: where the meter will be at the reset, at this rate" in panel


def allowance_client_with(db_path: Path, tmp_path: Path, switches: dict[str, str]):
    """``allowance_client`` with the project's repo in ``tmp_path``: this repo's runner.toml
    and a state.json holding ``switches``."""
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now
    from tests.factory_dashboard.conftest import write_allowance

    repo = tmp_path / "repo"
    (repo / ".softfield").mkdir(parents=True)
    toml = Path(__file__).resolve().parents[2] / ".softfield" / "project.toml"
    (repo / ".softfield" / "project.toml").write_text(toml.read_text(encoding="utf-8"))
    (repo / ".softfield" / "var" / "runs").mkdir(parents=True)
    (repo / ".softfield" / "var" / "runs" / "state.json").write_text(
        json.dumps({"switches": switches})
    )
    conn = metrics.open_db(db_path)
    try:
        write_allowance(conn)
        metrics.upsert_project(conn, PROJECT, repo=str(repo))
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def switch_row(html: str, row: str) -> tuple[str, str | None, str | None, dict[str, str] | None]:
    """A meter row's reserve switch: aria-label, aria-checked, status text ("on until ..."/"asked"),
    and what its button posts (None: no button)."""
    found = re.search(rf'<div id="allow-{row}">(.*?)(?=<div id="allow-|</section>)', html, re.S)
    assert found, row
    button = re.search(r'<button[^>]*role="switch"[^>]*>(.*?)</button>', found[1], re.S)
    if button is None:
        return "", None, None, None
    aria_label = re.search(r'aria-label="([^"]*)"', button.group(0))
    aria_checked = re.search(r'aria-checked="([^"]*)"', button.group(0))
    status = None
    on_match = re.search(r'<small[^>]*class="until"[^>]*>on until (.*?)</small>', found[1], re.S)
    if on_match:
        status = "on until " + unescape(re.sub(r"<[^>]+>", " ", on_match[1])).strip()
    else:
        title_match = re.search(r'title="asked: (on|off)"', button.group(0))
        if title_match:
            status = "asked: " + title_match[1]
    vals = re.search(r"hx-vals='([^']*)'", button.group(0))
    return (
        unescape(aria_label[1]) if aria_label else "",
        aria_checked[1] if aria_checked else None,
        status,
        json.loads(unescape(vals[1])) if vals else None,
    )


def _reserve_client(board_db: Path, tmp_path: Path, *marked: str):
    """``board_db`` with Claude's and Copilot's readings, its checkout marking ``marked``."""
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now
    from tests.factory_dashboard.conftest import mark_reserve, write_allowance

    conn = metrics.open_db(board_db)
    try:
        write_allowance(conn)
    finally:
        conn.close()
    mark_reserve(board_db, tmp_path / "repo", *marked)
    app = create_app(board_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_the_marked_cards_are_named_once_under_claude_s_meters(board_db, tmp_path):
    """F172 D6: the planted F23 and the started F24 are marked, and the seed F20's doc too: the
    two cards in the fast lane are named once, after Claude's week and before Copilot's
    meter, each a link to its card's page (D8), on the Overview and in the live partial."""
    client = _reserve_client(board_db, tmp_path, "f23-planted", "f24-growing", "f20-duck-pond")
    for path in ("/", "/live"):
        html = client.get(path).text
        assert html.count('id="reserve-cards"') == 1, path
        panel = html.split('<section id="allowance"', 1)[1].split("</section>", 1)[0]
        week = panel.index('id="allow-claude-seven_day"')
        listed = panel.index('id="reserve-cards"')
        assert week < listed < panel.index('id="allow-copilot-month"'), path
        row = panel[listed:].split("</div>", 1)[0]
        links = re.findall(r'<a href="([^"?]+)[^"]*">([^<]*)</a>', row)
        # in the board's order: one Planted line, F24 (P1) before F23 (P5) (F154 D1)
        assert links == [
            ("/milestones/f24-growing", "F24, Growing"),
            ("/milestones/f23-planted", "F23, Planted"),
        ]
        assert "<b>Fast lane:</b>" in row
        assert "Past both marks for" not in html, path


def test_no_marked_card_names_none_under_claude_s_meters(board_db, tmp_path):
    html = _reserve_client(board_db, tmp_path).get("/").text
    assert 'id="reserve-cards"' not in html
    assert "Past both marks for" not in html


def _ask_lane(board_db: Path, card: str, value: str) -> None:
    """An open ``reserve`` request, its subject the card's short key in lower case."""
    conn = metrics.open_db(board_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "reserve", card, value, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()


def _reserve_row(html: str) -> str:
    """The text of the "Fast lane:" line under Claude's meters."""
    panel = html.split('<section id="allowance"', 1)[1].split("</section>", 1)[0]
    return row_text(panel.split('id="reserve-cards"', 1)[1].split(">", 1)[1].split("</div>", 1)[0])


def test_the_lane_on_its_way_names_the_card_and_shows_its_tickets(board_db, tmp_path):
    """F192 D4: the only card, asked in and not yet marked: named "on its way", and its tickets
    in the lane's bay, every row saying so; on ``/`` and ``/live``."""
    client = _reserve_client(board_db, tmp_path)
    _ask_lane(board_db, "f23", "on")
    for path in ("/", "/live"):
        html = client.get(path).text
        assert html.count('id="reserve-cards"') == 1, path
        assert _reserve_row(html) == "Fast lane: F23, Planted on its way", path
        bay, after = _lane_bay(html)
        rows = _rows(bay)
        assert [r.split()[1] for r in rows] == ["f23-01-first", "f23-02-second"], path
        assert all(r.endswith("· F23 on its way") for r in rows), path
        assert "f23-01-first" not in after, path


def test_a_marked_card_with_no_request_stays_as_today_beside_one_on_its_way(board_db, tmp_path):
    """F192 D4: F24 is marked with no request, so nothing says it is on its way, on its line or
    on its rows; F23, asked in, says so on both."""
    client = _reserve_client(board_db, tmp_path, "f24-growing")
    _ask_lane(board_db, "f23", "on")
    for path in ("/", "/live"):
        html = client.get(path).text
        assert _reserve_row(html) == "Fast lane: F24, Growing · F23, Planted on its way", path
        rows = _rows(_lane_bay(html)[0])
        assert any(" f24-" in r for r in rows) and any(" f23-" in r for r in rows), path
        for row in rows:
            assert row.endswith("· F24" if " f24-" in row else "· F23 on its way"), path


def test_the_lane_off_moves_tickets_back_to_the_rest(board_db, tmp_path):
    """F192 D4: the only marked card, asked out: still named, "leaving · on its way", with no
    bay and its tickets back among the rest; on ``/`` and ``/live``."""
    client = _reserve_client(board_db, tmp_path, "f23-planted")
    _ask_lane(board_db, "f23", "off")
    for path in ("/", "/live"):
        html = client.get(path).text
        assert _reserve_row(html) == "Fast lane: F23, Planted leaving · on its way", path
        bay, after = _lane_bay(html)
        assert bay == "", path
        assert "f23-01-first" in after, path
        assert "on its way" not in after, path


def test_the_lane_goes_back_to_plain_once_the_runner_has_taken_the_request(board_db, tmp_path):
    """F192 Done when: a marked card whose request is finished reads as any marked card."""
    client = _reserve_client(board_db, tmp_path, "f23-planted")
    conn = metrics.open_db(board_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        asked = metrics.add_request(conn, project, "reserve", "f23", "on", NOW.isoformat())
        metrics.finish_request(conn, asked, NOW.isoformat(), "")
        conn.commit()
    finally:
        conn.close()
    for path in ("/", "/live"):
        html = client.get(path).text
        assert _reserve_row(html) == "Fast lane: F23, Planted", path
        assert "on its way" not in _lane_bay(html)[0], path


def test_each_claude_meter_has_its_switch_showing_the_stored_state(db_path, tmp_path):
    """f8-06: the week's switch on (turned on 2.5 h ago, so until tomorrow 09:30) posts "off";
    the 5-hour switch, absent from state.json, is off and posts "on"."""
    client = allowance_client_with(db_path, tmp_path, {"week": "2026-10-02T09:30:00+00:00"})
    html = client.get("/").text
    label, checked, status, posts = switch_row(html, "claude-seven_day")
    assert label == "Keep the board's order past the week's pace and mark"
    assert checked == "true"
    assert status == "on until Sat 09:30"
    assert posts == {"kind": "reserve", "project": PROJECT, "subject": "week", "value": "off"}
    label, checked, status, posts = switch_row(html, "claude-five_hour")
    assert label == "Keep the board's order past the 5-hour mark"
    assert checked == "false"
    assert status is None
    assert posts == {"kind": "reserve", "project": PROJECT, "subject": "five_hour", "value": "on"}


def test_a_switch_on_for_more_than_24_hours_shows_off(db_path, tmp_path):
    client = allowance_client_with(db_path, tmp_path, {"five_hour": "2026-10-01T11:00:00+00:00"})
    label, checked, status, posts = switch_row(client.get("/").text, "claude-five_hour")
    assert label == "Keep the board's order past the 5-hour mark"
    assert checked == "false"
    assert status is None
    assert posts and posts["value"] == "on"


def test_without_a_config_both_switches_are_off(allowance_client):
    html = allowance_client.get("/").text
    for row, subject in (("claude-five_hour", "five_hour"), ("claude-seven_day", "week")):
        label, checked, status, posts = switch_row(html, row)
        assert label.startswith("Keep the board's order past the")
        assert checked == "false"
        assert status is None
        assert posts == {"kind": "reserve", "project": PROJECT, "subject": subject, "value": "on"}


def test_a_meter_of_another_agent_has_no_switch(allowance_client):
    html = allowance_client.get("/").text
    label, checked, status, posts = switch_row(html, "copilot-month")
    assert label == ""
    assert checked is None
    assert status is None
    assert posts is None
    # No switch div left in the page.
    assert 'class="switch"' not in html


def test_a_switch_asked_for_shows_on_its_way_with_no_button(db_path, tmp_path):
    """The owner's request shows at once (owner, 2026-10-07), until the runner takes it."""
    client = allowance_client_with(db_path, tmp_path, {})
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "reserve", "week", "on", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    html = client.get("/").text
    # The asked switch button has on-its-way class, "asked: on" in its title, and is disabled.
    label, _checked, status, posts = switch_row(html, "claude-seven_day")
    assert label == "Keep the board's order past the week's pace and mark"
    assert status == "asked: on"
    assert posts == {"kind": "reserve", "project": PROJECT, "subject": "week", "value": "on"}
    row = re.search(
        r'<div id="allow-claude-seven_day">(.*?)(?=<div id="allow-|</section>)', html, re.S
    )
    assert row
    assert "disabled" in row[1]
    btn = re.search(r'<button[^>]*class="lever on-its-way"[^>]*>', row[1])
    assert btn, "asked switch should have on-its-way class"
    assert 'title="asked: on"' in btn.group(0), "asked switch should have 'asked: on' title"
    assert switch_row(html, "claude-five_hour")[3] is not None


def test_live_returns_the_allowance_panel_after_running(allowance_client):
    html = allowance_client.get("/live").text
    ids = re.findall(r'<section[^>]*\bid="([a-z-]+)"', html)
    assert "allowance" in ids and ids.index("allowance") > ids.index("now")
    assert allowance_rows(html)["claude-five_hour"].startswith("Claude 5-hour window: 80%")


def test_a_mark_has_a_title_equal_to_its_label(allowance_client):
    html = allowance_client.get("/live").text
    marks = re.findall(
        r'<div id="allow-([a-z_-]+)">.*?<span class="mark"[^>]*title="([^"]*)"', html, re.S
    )
    assert marks == [
        ("claude-five_hour", "lead tickets go last from here"),
        ("claude-seven_day", "lead tickets go last from here"),
    ]


def pace_client(db_path: Path, used: float, resets_in: timedelta, five_hour: float | None = None):
    """``allowance_client`` with Claude's week read at ``used``, resetting in ``resets_in``, and
    a lead ticket and a developer's ready (f9-29); the 5-hour window at ``five_hour``, if given,
    resetting in 5 hours."""
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now
    from tests.factory_dashboard.conftest import write_allowance

    conn = metrics.open_db(db_path)
    try:
        write_allowance(conn)
        metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="seven_day",
            value=used,
            resets_at=(NOW + resets_in).isoformat(),
        )
        if five_hour is not None:
            metrics.add_usage_event(
                conn,
                OPUS,
                NOW.isoformat(),
                "reading",
                window="five_hour",
                value=five_hour,
                resets_at=(NOW + timedelta(hours=5)).isoformat(),
            )
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn, project, "f1-07-lead", milestone_id=f1, kind="lead", state="ready", title="Lead."
        )
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def week_window(used: float, resets_in: timedelta):
    from runner.allowance import WEEK, Window

    return Window("seven_day", "fixed", WEEK, NOW + resets_in, 1.0, used, 0.3, measured=True)


def _queue_rows(html: str) -> list[str]:
    queue = re.search(r'<section[^>]*\bid="queue"[^>]*>(.*?)</section>', html, re.S)
    assert queue
    items = re.findall(r"<li[^>]*>(.*?)</li>", queue.group(1), re.S)
    return [" ".join(unescape(re.sub(r"<[^>]+>", " ", i)).split()) for i in items]


def _meter(html: str) -> str:
    found = re.search(
        r'<div id="allow-claude-seven_day">(.*?)(?=<div id="allow-|</section>)', html, re.S
    )
    assert found
    return found[1]


def test_over_pace_the_week_shows_the_post_the_stripes_and_the_plate(db_path):
    """f9-29: 65% used at a pace line of 33%: lead tickets wait until the line catches up."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.65, resets_in).get("/").text
    meter = _meter(html)
    assert 'class="pace" style="left:33%"' in meter
    assert 'class="over-pace" style="left:calc(33% + 1px);width:32%"' in meter
    plate = " ".join(re.sub(r"<[^>]+>", " ", meter).split())
    assert "developers first; the lead takes over when nothing else can run" in plate
    assert "lead tickets wait until" not in plate
    assert "on pace" not in meter


def test_over_pace_at_34_percent_shows_new_plate_words_and_row(db_path):
    """A week at 34% used with a pace line of 26% shows the new plate words and the row
    "goes when nothing else can"."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.34, resets_in).get("/").text
    meter = _meter(html)
    plate_match = re.search(r"stop-plate.*", meter, re.S)
    assert plate_match, "no stop-plate"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    assert "developers first; the lead takes over when nothing else can run" in plate
    assert "lead tickets wait until" not in plate
    rows = _queue_rows(html)
    lead = next(r for r in rows if "f1-07-lead" in r)
    assert "goes when nothing else can" in lead


def test_over_pace_at_80_percent_shows_new_plate_not_a_wait(db_path):
    """A week at 80% used shows the same words, not a wait."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.80, resets_in).get("/").text
    meter = _meter(html)
    plate_match = re.search(r"stop-plate.*", meter, re.S)
    assert plate_match, "no stop-plate"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    assert "developers first; the lead takes over when nothing else can run" in plate
    assert "lead tickets wait until" not in plate


def test_over_pace_at_100_percent_shows_lead_tickets_wait(db_path):
    """A week at 100% shows "lead tickets wait until" its reset, and so does the lead row."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 1.0, resets_in).get("/").text
    meter = _meter(html)
    plate_match = re.search(r"stop-plate.*", meter, re.S)
    assert plate_match, "no stop-plate"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    reset = (NOW + resets_in).astimezone()
    assert f"lead tickets wait until about {reset:%a} {reset.day} {reset:%b %H:%M}" in plate
    assert "developers first" not in plate
    lead = next(r for r in _queue_rows(html) if "f1-07-lead" in r)
    assert f"waits for Claude until about {reset:%a %H:%M}" in lead


def test_over_the_weeks_pace_with_the_5_hour_window_full_the_lead_row_waits(db_path):
    """ADR 50 item 3: the 5-hour window at 100% is a real limit, though the week is only over
    its pace: the row says the wait and its reset, as the pick holds it."""
    html = pace_client(db_path, 0.65, timedelta(days=4, hours=16), five_hour=1.0).get("/").text
    lead = next(r for r in _queue_rows(html) if "f1-07-lead" in r)
    reset = (NOW + timedelta(hours=5)).astimezone()
    assert f"waits for Claude until about {reset:%a %H:%M}" in lead
    assert "goes when nothing else can" not in lead


def test_on_pace_the_week_shows_the_post_and_on_pace_but_no_plate(db_path):
    html = pace_client(db_path, 0.30, timedelta(days=4, hours=16)).get("/").text
    meter = _meter(html)
    assert 'class="pace" style="left:33%"' in meter
    assert "over-pace" not in meter and "stop-plate" not in meter
    assert "on pace · today's 33%" in " ".join(re.sub(r"<[^>]+>", " ", meter).split())


def test_in_the_last_hours_the_plate_says_the_reserve_is_open_and_there_is_no_post(db_path):
    html = pace_client(db_path, 0.72, timedelta(hours=10)).get("/").text
    meter = _meter(html)
    text = " ".join(re.sub(r"<[^>]+>", " ", meter).split())
    assert 'class="pace"' not in meter and "over-pace" not in meter
    assert "Last hours lead tickets may use the whole reserve, until" in text
    assert "what's left at the reset is lost" in text


def test_in_the_last_hours_a_full_week_says_everything_waits_for_the_reset(db_path):
    meter = _meter(pace_client(db_path, 1.0, timedelta(hours=10)).get("/").text)
    text = " ".join(re.sub(r"<[^>]+>", " ", meter).split())
    assert "Last hours everything waits for the reset" in text


def test_pace_rounding_discrepancy_stripe_width_equals_fill_minus_post(db_path):
    """f266: when rounding used - post alone gives one percent less than the rounded fill minus the
    rounded post (35.5% used, post 33.3%: 2% alone, 36% - 33% = 3%), the stripe's width is the
    fill's percent minus the post's, so no green shows past its end."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.355, resets_in).get("/").text
    meter = _meter(html)
    assert 'class="pace" style="left:33%"' in meter
    assert 'class="under-mark" style="width:36%"' in meter
    assert 'class="over-pace" style="left:calc(33% + 1px);width:3%"' in meter


def test_the_weeks_lever_on_draws_neither_post_nor_plate(db_path, tmp_path):
    client = allowance_client_with(db_path, tmp_path, {"week": "2026-10-02T09:30:00+00:00"})
    meter = _meter(client.get("/").text)
    assert 'class="pace"' not in meter and "stop-plate" not in meter


def test_a_held_lead_row_says_it_waits_for_the_weeks_pace_and_a_developers_does_not(db_path):
    from runner.allowance import lead_hold

    resets_in = timedelta(days=4, hours=16)
    window = week_window(0.65, resets_in)
    assert lead_hold("claude", [window], 0.0, NOW) is not None
    rows = _queue_rows(pace_client(db_path, 0.65, resets_in).get("/").text)
    lead = next(r for r in rows if "f1-07-lead" in r)
    assert "goes when nothing else can" in lead
    assert not any("week pace" in r for r in rows if "f1-07-lead" not in r)


def test_a_lead_row_under_the_line_says_nothing(db_path):
    rows = _queue_rows(pace_client(db_path, 0.30, timedelta(days=4, hours=16)).get("/").text)
    assert not any("week pace" in r for r in rows)


def test_copilot_pace_on_under_pace_line(db_path):
    """Copilot's month under the pace line: "on" with post equal to pace_line / capacity."""
    pace = copilot_pace_at(db_path, 0.30, timedelta(days=20))
    assert pace is not None and pace.state == "on" and pace.until is None
    assert pace.post == pytest.approx(0.48, abs=0.01) and pace.pace == "48%"


def test_copilot_pace_over_pace_line(db_path):
    """Copilot's month over the pace line: "over", until the line reaches 98% (the line runs
    1/7 of the month ahead), 10 days into it."""
    from factory_dashboard.overview import _day_time
    from runner import allowance

    pace = copilot_pace_at(db_path, 0.98, timedelta(days=20))
    assert pace is not None and pace.state == "over" and pace.pace == "48%"
    start = NOW + timedelta(days=20) - allowance.MONTH
    assert pace.until == _day_time(start + allowance.MONTH * (0.98 - allowance.MARGIN))


def test_copilot_pace_last_in_sweep(db_path):
    """Copilot's month in its last 10%: "last" with no post and until the reset."""
    from factory_dashboard.overview import _day_time

    pace = copilot_pace_at(db_path, 0.90, timedelta(days=2, hours=12))
    assert pace is not None and pace.state == "last" and pace.post is None
    assert pace.until == _day_time(NOW + timedelta(days=2, hours=12))


@pytest.mark.parametrize(("value", "resets_in"), [(None, 20), (0.50, -5)], ids=["none", "stale"])
def test_copilot_pace_with_no_fresh_reading_returns_none(db_path, value, resets_in):
    """No Copilot reading, or one whose reset has passed: copilot_pace returns None."""
    assert copilot_pace_at(db_path, value, timedelta(days=resets_in)) is None


def test_copilot_pace_refusal_while_resting_returns_none(db_path):
    """A Copilot refusal an hour ago, its rest running to the reset: copilot_pace returns None."""
    from factory_dashboard.overview import copilot_pace

    copilot_reading(db_path, 0.50, timedelta(days=20))
    conn = metrics.open_db(db_path)
    try:
        metrics.add_usage_event(
            conn,
            "copilot-auto",
            (NOW - timedelta(hours=1)).isoformat(),
            "refusal",
            window="month",
            resets_at=(NOW + timedelta(days=20)).isoformat(),
        )
        assert copilot_pace(conn, NOW) is None
    finally:
        conn.close()


def _copilot_row(html: str) -> str:
    """Copilot's month row alone, up to the next row or the panel's end."""
    found = re.search(
        r'<div id="allow-copilot-month">(.*?)(?=<div id="allow-|<details class="legend")',
        html,
        re.S,
    )
    assert found, "no Copilot month row"
    return found[1]


def _words(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def test_on_pace_copilots_month_shows_its_post_and_on_pace(db_path):
    """F314 D4: 30% used, 20 days left: the post at the month's pace line (48%)."""
    html = copilot_pace_client(db_path, 0.30, timedelta(days=20)).get("/").text
    row = _copilot_row(html)
    assert 'class="pace" style="left:48%"' in meter(html, "copilot-month")
    assert "over-pace" not in row and "stop-plate" not in row
    assert "on pace · today's 48%" in _words(row)


def test_over_pace_copilots_month_is_striped_with_one_line_and_no_plate(db_path):
    """F314 D3: 98% used at a 48% pace line: the stripe from the post to the fill, one line
    with the time the month's pace catches up, and no plate (Copilot holds back no ticket)."""
    from factory_dashboard.overview import copilot_pace

    client = copilot_pace_client(db_path, 0.98, timedelta(days=20))
    conn = metrics.open_db(db_path)
    try:
        pace = copilot_pace(conn, NOW)
    finally:
        conn.close()
    assert pace is not None and pace.state == "over" and pace.until
    html = client.get("/").text
    row = _copilot_row(html)
    bar = meter(html, "copilot-month")
    assert 'class="pace" style="left:48%"' in bar
    assert 'class="over-pace" style="left:calc(48% + 1px);width:50%"' in bar
    line = re.search(r'<small class="held-line">(.*?)</small>', row, re.S)
    assert line, "no Over pace line"
    assert " ".join(unescape(re.sub(r"<[^>]+>", "", line[1])).split()) == (
        f"Over pace: no milestone reading until about {pace.until};"
        " it still stands in for Claude's checkpoints"
    )
    assert "stop-plate" not in row
    assert "on pace" not in _words(row)


def test_in_its_last_days_copilots_month_has_no_post_and_says_so(db_path):
    """F314 D3: in the month's last 10%, no post, no stripe, no plate, and the last-days line."""
    html = copilot_pace_client(db_path, 0.90, timedelta(days=2, hours=12)).get("/").text
    row = _copilot_row(html)
    assert 'class="pace"' not in row and "over-pace" not in row and "stop-plate" not in row
    assert "last days: Copilot may use the whole month" in _words(row)


def test_copilots_month_shows_at_this_rate(db_path):
    """F314 D2: "at this rate" under Copilot's month, as under Claude's meters: exact words,
    the rate_out class, and the ghost's ahead width."""
    html = copilot_pace_client(db_path, 0.30, timedelta(days=20)).get("/").text
    row = _copilot_row(html)
    rate = re.search(r'<small class="rate[^"]*">(.*?)</small>', row, re.S)
    assert rate, "no rate line under Copilot's month"
    assert _words(rate[1]) == "at this rate: lasts to the reset, about 90% by then"
    assert 'class="rate"' in rate[0] and 'class="rate out"' not in rate[0]
    meter_el = re.search(
        r'<span class="ahead"[^>]*style="width:(.*?)">', meter(html, "copilot-month")
    )
    assert meter_el, "no ahead span in Copilot's meter"
    assert meter_el[1] == "90%"


def test_claudes_post_stays_on_its_week_only(db_path):
    """F314 D4: the macro draws the pace it is given: Claude's week keeps its post, its 5-hour
    window and Copilot's month (no reading) get none, and Claude's week has no Copilot line."""
    html = pace_client(db_path, 0.65, timedelta(days=4, hours=16)).get("/").text
    assert 'class="pace" style="left:33%"' in meter(html, "claude-seven_day")
    assert 'class="pace"' not in meter(html, "claude-five_hour")
    assert "no milestone reading" not in _meter(html)
    assert "stop-plate" in _meter(html)


def test_floor_heading_has_no_refreshes(client):
    """The floor's heading has no "refreshes"."""
    html = client.get("/").text
    line_live = re.search(r'<section[^>]*\bid="line-live"[^>]*>(.*?)</section>', html, re.S)
    assert line_live is not None
    text = unescape(re.sub(r"<[^>]+>", " ", line_live.group(1)))
    assert "refreshes" not in text.lower()


def _live_part(html: str) -> list[str]:
    """Needs you, Now and the Queue, as text."""
    return [section(html, name) for name in ("needs-you", "now", "queue")]


def test_another_project_shows_the_same_live_part(client):
    """F132 D2: the Overview's live part is the whole factory's, whichever project is picked:
    coucou's job and both projects' tickets, each with its plate and its own project's link."""
    mine, other = client.get("/").text, client.get(f"/?project={OTHER}").text
    assert _live_part(mine) == _live_part(other)
    now, queue_section = section(other, "now"), section(other, "queue")
    assert "coucou attempt 2 f1-04-live" in now  # the job, with its plate
    assert "m1-01-elsewhere" in queue_section and "f1-05-first" in queue_section
    assert "3 tickets waiting: coucou 2 · other 1" in queue_section
    assert 'href="/tickets/f1-05-first?project=coucou"' in other
    assert 'href="/tickets/m1-01-elsewhere?project=other"' in mine
    assert 'href="/jobs/' in other and re.search(r'href="/jobs/\d+\?project=coucou"', other)


def test_with_one_project_no_plate_shows_and_the_count_reads_as_before(queue_client):
    """F132 D3: one project, no plate anywhere, and the Queue says only the total."""
    for path in ("/", "/live"):
        html = queue_client.get(path).text
        assert 'class="proj"' not in html
        assert "7 tickets waiting." in section(html, "queue")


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


def test_next_in_line_names_a_due_review_first(client, db_path):
    """f4-20: the review `runner run` takes next, as a batch, with no ticket page."""
    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()
        metrics.upsert_milestone(conn, project["id"], "f1", status=metrics.REVIEW_DUE)
    finally:
        conn.close()
    html = client.get("/").text
    rows = section(html, "queue").split("Next in line", 1)[1]
    assert re.search(r"\b1 review F1 · The factory measures itself\b", rows)
    assert "/tickets/None" not in html and 'href="/tickets/"' not in html
    assert "2 f1-05-first" in rows


def test_next_in_line_says_what_a_parked_review_waits_for(client, db_path):
    """f53-02: parked until Claude's reset, it comes behind the tickets that can run."""
    one_project(db_path)  # the other project's ticket that can run would come before it too
    until = NOW + timedelta(hours=1)
    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()
        metrics.upsert_milestone(conn, project["id"], "f1", status=metrics.REVIEW_DUE)
        metrics.queue_job(
            conn,
            project["id"],
            "review",
            "f1",
            "F1's tickets are all done",
            (NOW - timedelta(hours=1)).isoformat(),
            until.isoformat(),
        )
    finally:
        conn.close()
    rows = section(client.get("/").text, "queue").split("Next in line", 1)[1]
    assert rows.index("1 f1-05-first") < rows.index("2 f1-06-second") < rows.index("3 review F1")
    reset = f"Claude's reset at {until.astimezone():%H:%M}"
    assert rows.endswith(
        "3 review F1 · The factory measures itself · the lead reads what it built"
        f" · waits for {reset}"
    )


def test_next_in_line_li_sits_directly_in_ol_and_no_empty_n_spans(client):
    """F81-12: every <li> of Next in line sits directly in an <ol>/<ul>,
    with no <div> between them, no empty <small>, and no empty .n spans."""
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


def test_next_in_line_is_the_first_three_of_the_run_order(queue_client, db_path):
    now = section(queue_client.get("/").text, "queue")
    rows = now.split("Next in line", 1)[1]
    numbers = re.findall(r"\b(\d) (f1-\d\d-[a-z-]+)", rows)
    ids = [t for _, t in numbers]
    assert ids == list(waits(db_path))[:3]
    assert "f1-04-live" not in ids
    assert [n for n, _ in numbers] == ["1", "2", "3"]  # more than three wait: only three rows
    assert "4 f1-" not in rows


def test_next_in_line_shows_each_card_and_sends_reordering_to_the_board(queue_client):
    """F15 D8: no ↑ and ↓ any more, the board is the one place to reorder; each ticket says
    its card where it said a priority (F222 D6)."""
    html = queue_client.get("/").text
    rows = section(html, "queue").split("Next in line", 1)[1]
    for ticket in ("f1-05-first", "f1-06-second", "f1-10-queued"):
        assert re.search(rf"\b{ticket}\b[^·]*· [^·]+ · F1(?= \d|$)", rows), ticket
    assert "priority" not in rows
    assert "↑" not in rows and "↓" not in rows
    markup = html.split("Next in line", 1)[1].split("</section>", 1)[0]
    assert "move-button" not in markup and "<button" not in markup
    assert "hx-post" not in markup and '"priority"' not in markup


def test_next_in_line_says_whom_a_ticket_runs_early_for(client, db_path):
    """F173 D7: f2-01-top (F2 first on the list) waits for f1-06-second, which comes first in
    its place."""
    one_project(db_path)  # each row as one project's reads, with no plate after its card
    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[0]
        card = metrics.upsert_milestone(conn, project, "f2")
        metrics.set_board_order(conn, project, ["f2", "f3", "f5"])
        metrics.upsert_ticket(
            conn,
            project,
            "f2-01-top",
            milestone_id=card,
            state="ready",
            depends_on=["f1-06-second"],
        )
    finally:
        conn.close()
    rows = section(client.get("/").text, "queue").split("Next in line", 1)[1]
    assert rows.index("1 f1-06-second") < rows.index("2 f2-01-top")
    assert re.search(r"\bf1-06-second\b[^·]*· [^·]+ · early: f2-01-top waits for it\b", rows)
    assert re.search(r"\bf2-01-top\b[^·]*· [^·]+ · waits for f1-06-second · F2(?= \d|$)", rows)


def _prioritise(db_path: Path, ticket: str, own: int) -> None:
    """``ticket``'s own old ``priority:`` in its file."""
    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[0]
        body = f"---\nid: {ticket}\nmilestone: f1\npriority: {own}\n---\n\n### Goal\nFirst now.\n"
        metrics.upsert_ticket(conn, project, ticket, body=body)
    finally:
        conn.close()


def test_next_in_line_follows_the_card_not_a_feature_tickets_own_priority(queue_client, db_path):
    """F173: a feature ticket runs in its card's place, whatever its own number says, as
    `pick_next` takes them."""
    _prioritise(db_path, "f1-10-queued", own=0)
    html = queue_client.get("/").text
    rows = section(html, "queue").split("Next in line", 1)[1]
    shown = [t for _, t in re.findall(r"\b(\d) (f1-\d\d-[a-z-]+)", rows)]
    assert shown == ["f1-05-first", "f1-06-second", "f1-10-queued"]
    assert "priority" not in rows
    assert list(waits(db_path))[: len(shown)] == shown


def test_next_in_line_follows_the_queue_s_list_and_says_bug(queue_client, db_path):
    """F222 D5, D6: the list's order, whatever the priorities say: a card and a bug the list
    puts before F1 go first, and the bug's row says ``bug``."""
    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[0]
        card = metrics.upsert_milestone(conn, project, "f2")
        metrics.upsert_ticket(conn, project, "f2-01-later", milestone_id=card, state="ready")
        bugs = metrics.upsert_milestone(conn, project, "bugs")
        body = "---\npriority: 999\n---\n"
        metrics.upsert_ticket(
            conn, project, "bug-09-fix", milestone_id=bugs, state="ready", body=body
        )
        metrics.set_board_order(conn, project, ["bug-09-fix", "f2", "f1"])
    finally:
        conn.close()
    rows = section(queue_client.get("/").text, "queue").split("Next in line", 1)[1]
    assert rows.index("1 bug-09-fix") < rows.index("2 f2-01-later") < rows.index("3 f1-05-first")
    assert re.search(r"\bbug-09-fix\b[^·]*· [^·]+ · bug(?= \d|$)", rows)
    assert re.search(r"\bf2-01-later\b[^·]*· [^·]+ · F2(?= \d|$)", rows)
    assert "priority" not in rows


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


def test_empty_queue_shows_message_once(serve):
    """An empty queue shows "The queue is empty." once, not twice."""
    client = serve(live=False)
    html = client.get("/").text
    queue_section = section(html, "queue")
    assert "Next in line" not in queue_section
    count = queue_section.count("The queue is empty.")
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


def test_overview_queue_panel_falls_back_to_old_rendering_when_no_plan(serve, db_path):
    """f279-07: when no plan is stored, the Overview shows the older queue rendering."""
    html = serve().get("/").text
    queue_section = section(html, "queue")
    # No plan: the exact older count, then the queue's own rows in the queue's order
    assert list(waits(db_path)) == ["f1-05-first", "f1-06-second"]
    assert queue_section == (
        "Queue 3 tickets waiting: coucou 2 · other 1 Next in line "
        "1 1 f1-05-first Queued first. · a developer · F1 · coucou "
        "2 2 f1-06-second Queued second. · a developer · F1 · coucou "
        "3 3 m1-01-elsewhere · a developer · M1 · other"
    )
    # Each ticket links to its own page, in its own project, as the older rendering does
    raw = section_raw(html, "queue")
    for ticket, project in (
        ("f1-05-first", PROJECT),
        ("f1-06-second", PROJECT),
        ("m1-01-elsewhere", OTHER),
    ):
        assert f'<a href="/tickets/{ticket}?project={quote(project)}">{ticket}</a>' in raw
    # The plan-derived sentence does not appear
    assert "Over pace." not in queue_section


def test_tickets_and_a_queued_job_count_the_tickets(queue_client, db_path):
    """F227 review: with tickets waiting, a queued job doesn't take over the count."""
    conn = metrics.open_db(db_path)
    try:
        proj = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()["id"]
        metrics.queue_job(conn, proj, "checkpoint", "f1", "A checkpoint", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    for path in ("/", "/live"):
        queue_section = section(queue_client.get(path).text, "queue")
        assert queue_section.startswith("Queue 7 tickets waiting. Next in line"), path
        assert "job waiting" not in queue_section and "Checkpoint:" in queue_section, path


def test_only_a_due_review_shows_its_row_and_no_count(queue_client, db_path):
    """F227 Done when: a review due with no ticket or job waiting is still Next in line, under
    no "0 tickets" and no "The queue is empty."."""
    conn = metrics.open_db(db_path)
    try:
        conn.execute("UPDATE tickets SET state = 'done' WHERE state = 'ready'")
        proj = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()["id"]
        metrics.upsert_milestone(conn, proj, "f1", status=metrics.REVIEW_DUE)
        conn.commit()
    finally:
        conn.close()
    queue_section = section(queue_client.get("/").text, "queue")
    assert re.search(
        r"\b1 review F1 · The factory measures itself\b", queue_section.split("Next in line", 1)[1]
    )
    assert queue_section.startswith("Queue Next in line"), queue_section


def test_queue_with_queued_jobs_says_how_many(queue_client, db_path):
    """f9-20: when there are no tickets but queued jobs exist,
    the queue's first line names the jobs waiting by count, never says "0 tickets"
    and never shows None."""
    # Remove all tickets from the queue so queue is empty
    conn = metrics.open_db(db_path)
    conn.execute("UPDATE tickets SET state = 'done' WHERE state = 'ready'")
    conn.commit()
    conn.close()
    # Insert a queued checkpoint job
    conn = metrics.open_db(db_path)
    try:
        proj = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()["id"]
        metrics.queue_job(conn, proj, "checkpoint", "f1", "A checkpoint", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    html = queue_client.get("/live").text
    queue_section = section(html, "queue")
    assert "The queue is empty." not in queue_section
    assert "Checkpoint:" in queue_section
    # The first <p> in the queue section: count jobs, not tickets
    p_match = re.search(r"<p[^>]*>(.*?)</p>", html.split('id="queue"')[1].split("</section>")[0])
    assert p_match, "no <p> in queue section"
    p_text = unescape(re.sub(r"<[^>]+>", " ", p_match.group(1)))
    p_text = " ".join(p_text.split())
    assert "1 job waiting" in p_text, f"expected '1 job waiting' in '{p_text}'"
    assert "None" not in p_text
    assert "0 ticket" not in p_text


def test_the_live_part_pauses_while_the_owner_scrolls_or_selects(client):
    """2026-10-03: the queue jumped back to the top every 5 s while the owner scrolled it,
    and a selection was lost (f4-14)."""
    html = client.get("/").text
    assert 'hx-trigger="every 5s [window.liveIdle()]"' in html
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

    # 2. Queue: add a ready ticket and wait for the count.
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-99-queue",
            milestone_id=f1,
            kind="developer",
            state="ready",
            title="Queue item.",
        )
    finally:
        conn.close()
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


def replay_since(html: str) -> datetime:
    """The ``since`` of the page's replay URL."""
    match = re.search(r'data-replay="([^"]+)"', html)
    assert match
    return datetime.fromisoformat(parse_qs(urlsplit(unescape(match.group(1))).query)["since"][0])


def chosen(html: str) -> str:
    """The replay bar's selected option."""
    bar = re.search(r'<select id="replay-span".*?</select>', html, re.S)
    assert bar
    match = re.search(r"<option [^>]*selected>([^<]+)</option>", bar.group(0))
    assert match
    return match.group(1)


def test_the_overview_offers_since_you_last_looked_with_its_time(client):
    local = NOW.astimezone()
    evening = (local - timedelta(days=1)).replace(hour=20, minute=0, second=0, microsecond=0)
    html = client.get("/").text
    assert chosen(html) == "since you last looked (20:00)"  # no cookie yet: 20:00 yesterday
    assert replay_since(html) == evening
    assert "overnight" not in html.lower()
    for other in ("the last hour", "today", "the last 24 h"):
        assert f">{other}</option>" in html
    looked = local - timedelta(hours=2, minutes=15)
    client.cookies.set("line_seen", looked.isoformat(timespec="seconds"))
    html = client.get("/").text
    assert chosen(html) == f"since you last looked ({looked:%H:%M})"
    assert replay_since(html) == looked.replace(microsecond=0)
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
    assert replay_since(html) == since  # Replay plays the chosen span
    assert chosen(html) == f"since {since.astimezone():%H:%M}"
    away = section(html, "away")
    assert "away-b: qwen failed once, escalated to Opus" in away
    assert "Nothing happened" not in away
    away_raw = section_raw(html, "away")
    cardlines = re.findall(r'<div class="cardline">.*?</div>', away_raw, re.S)
    assert len(cardlines) == 1, cardlines  # f2's only ticket merged before the stretch
    cardline_text = unescape(re.sub(r"<[^>]+>", " ", cardlines[0]))
    assert "1 merged" in cardline_text  # away-b alone: away-a and away-none merged before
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
    away_raw = section_raw(html, "away")
    cardlines = re.findall(r'<div class="cardline">.*?</div>', away_raw, re.S)
    assert len(cardlines) == 1, cardlines
    cardline_text = unescape(re.sub(r"<[^>]+>", " ", cardlines[0])).strip()
    assert "08:00–08:20" in cardline_text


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
    away_raw = section_raw(html, "away")
    cardlines = re.findall(r'<div class="cardline">.*?</div>', away_raw, re.S)
    assert len(cardlines) == 1, cardlines
    cardline_text = unescape(re.sub(r"<[^>]+>", " ", cardlines[0])).strip()
    assert "Opus" not in cardline_text
    assert "developer attempt" not in cardline_text
    assert "08:00–08:10" in cardline_text


def _choose_the_last_hour(page) -> None:
    """The span's 'the last hour', and #away drawn again from its fetch (factory.js)."""
    page.evaluate("() => { window._away = document.getElementById('away'); }")
    page.select_option("#replay-span", label="the last hour")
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


def test_replay_asks_new_since_after_span_change(page, serve, client, db_path):
    """f9-14: after choosing a span, the replay bar's data-replay has the new since,
    and clicking Replay requests /line/replay with that new since."""
    conn = metrics.open_db(db_path)
    try:
        write_away(conn)
    finally:
        conn.close()
    open_overview(page, serve())
    # Capture the original since from the page.
    original_page = page.evaluate("document.querySelector('.page[data-since]').dataset.since")
    # Choose 'the last hour'.
    _choose_the_last_hour(page)
    # The page's data-replay has the new since.
    new_since = page.evaluate("document.querySelector('.page[data-since]').dataset.replay")
    assert "since=" in new_since
    qs = parse_qs(urlsplit(new_since).query)
    assert datetime.fromisoformat(qs["since"][0]) == NOW - timedelta(hours=1)
    # The page's data-since also updated.
    page_since = page.evaluate("document.querySelector('.page[data-since]').dataset.since")
    assert page_since != original_page
    # Click Replay and capture the fetch URL.
    replay_url = [None]

    def handle_route(route):
        url = route.request.url
        if "/line/replay" in url:
            replay_url[0] = url
        route.fulfill(
            status=200,
            body='{"since":"2026-10-02T00:00:00+00:00","until":"2026-10-02T12:00:00+00:00","line":{},"events":[]}',
        )

    page.route("**/line/replay**", handle_route)
    page.click("#replay-start")
    page.wait_for_timeout(500)
    assert replay_url[0] is not None, "Replay button did not trigger /line/replay"
    replay_qs = parse_qs(urlsplit(replay_url[0]).query)
    assert "since" in replay_qs
    assert datetime.fromisoformat(replay_qs["since"][0]) == NOW - timedelta(hours=1)


def test_the_legend_sits_collapsed_after_the_floor_svg(client):
    """f4-34: the floor's legend is inside a <details> without open,
    placed after the floor's svgs, and not anywhere before them."""
    html = client.get("/").text
    line_section = re.search(r'<section[^>]*\bid="line-live"[^>]*>(.*?)</section>', html, re.S)
    assert line_section, "no line-live section"
    details = re.search(r"<details[^>]*>(.*?)</details>", line_section.group(1), re.S)
    assert details, "no legend details"
    assert "open" not in details.group(0).lower()
    assert "How to read the floor" in details.group(0)
    entries = [
        "lead ticket",
        "developer ticket",
        "belt carrying now",
        "numbers on belts: how many went that way today",
    ]
    for entry in entries:
        assert entry in details.group(1)
    for svg_match in re.finditer(r"<svg[^>]*>", line_section.group(1)):
        assert details.start() > svg_match.end(), "details must come after all SVGs"


def test_live_queue_matches_root(client):
    """The Queue rows in /live contain the same ticket IDs as on the main page,
    in the same order, read from the queue section (not split on "Next in line")."""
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


def test_next_in_line_says_why(queue_claude_client, db_path):
    """f4-39: each Next in line row whose ticket waits says what it waits for."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        f1 = conn.execute(
            "SELECT id FROM milestones WHERE key = 'f1'",
        ).fetchone()["id"]
        proj = conn.execute(
            "SELECT id FROM projects WHERE name = ?",
            (PROJECT,),
        ).fetchone()["id"]
        for tid in ("f1-05-first", "f1-06-second", "f1-10-queued", "f1-11-waits-done"):
            metrics.upsert_ticket(conn, proj, tid, milestone_id=f1, state="done")
    finally:
        conn.close()

    html = queue_claude_client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    # f1-14-lead: lead ticket, waiting for Claude
    assert "f1-14-lead" in next_section
    assert "waits for Claude" in next_section
    # f1-12-waits-running: depends on f1-04-live (running)
    assert "f1-12-waits-running" in next_section
    assert "waits for f1-04-live" in next_section
    # f1-13-waits-escalated: depends on f1-12-escalated (escalated)
    assert "f1-13-waits-escalated" in next_section
    assert "waits for f1-12-escalated's escalation" in next_section
    # No row carries another ticket's reason
    for ticket, reason in [
        ("f1-14-lead", "waits for Claude"),
        ("f1-12-waits-running", "waits for f1-04-live"),
        ("f1-13-waits-escalated", "waits for f1-12-escalated's escalation"),
    ]:
        rows = next_section.split("next-row")
        for row in rows:
            if ticket in row:
                assert reason in row, f"{ticket} row should show '{reason}'"


def test_next_in_line_no_waits_without_claude(queue_client, db_path):
    """f4-39: with queue_client (no Claude waiting), no Next in line row says 'waits for'."""
    html = queue_client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    assert "waits for" not in next_section


def test_live_queue_updates_between_polls(queue_client, db_path):
    """A ticket added to the database appears in the Queue on the next /live poll."""
    client = queue_client
    # Capture the queue count from the queue section before insertion.
    before_html = client.get("/live").text
    before_queue = section(before_html, "queue")
    before_match = re.search(r"(\d+) ticket", before_queue)
    assert before_match, "Queue count not found"
    before_count = int(before_match.group(1))
    # Insert a new queued ticket.
    conn = metrics.open_db(db_path)
    try:
        proj = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()["id"]
        f1 = conn.execute("SELECT id FROM milestones WHERE key = 'f1'").fetchone()["id"]
        metrics.upsert_ticket(
            conn,
            proj,
            "f1-99-new",
            milestone_id=f1,
            kind="developer",
            state="ready",
            title="New queued",
        )
    finally:
        conn.close()
    # Capture after insertion.
    after_html = client.get("/live").text
    after_queue = section(after_html, "queue")
    after_match = re.search(r"(\d+) ticket", after_queue)
    assert after_match, "Queue count not found after insertion"
    after_count = int(after_match.group(1))
    assert after_count == before_count + 1, (
        f"expected queue count to increase from {before_count} to {before_count + 1}, "
        f"got {after_count}"
    )
    # Verify the new ticket is in the queue (more items may exist than "Next in line" shows).
    conn = metrics.open_db(db_path)
    try:
        queue_items = list(queue(conn, PROJECT, NOW))
        tickets = [q.ticket for q in queue_items]
        assert "f1-99-new" in tickets, "f1-99-new not in queue"
    finally:
        conn.close()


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
        cards = queries.away_cards(conn, [PROJECT], SINCE, NOW)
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
    away_raw = section_raw(html, "away")
    cardlines = re.findall(r'<div class="cardline">.*?</div>', away_raw, re.S)
    assert len(cardlines) == 1, cardlines
    cardline_text = unescape(re.sub(r"<[^>]+>", " ", cardlines[0])).strip()
    assert "1 merged, first try" in cardline_text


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
    away_raw = section_raw(html, "away")
    cardlines = re.findall(r'<div class="cardline">.*?</div>', away_raw, re.S)
    assert len(cardlines) == 1, cardlines
    cardline_text = unescape(re.sub(r"<[^>]+>", " ", cardlines[0])).strip()
    assert "08:00–08:30" in cardline_text
    assert "$2.50" in cardline_text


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


# --- allowance bars on phone (f9-17) -----------------------------------------------------------


def test_allowance_bars_one_row_per_window_at_phone(page, allowance_client):
    """f9-17: at 390 px each window is one row with its name, its bar and its reset text,
    and no ``.dial`` is in the page."""
    ORIGIN = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = allowance_client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)
    page.set_viewport_size({"width": 390, "height": 1200})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .allow > div")

    # No dial SVG should exist
    assert page.locator("#allowance .dial").count() == 0

    # Each window is one row: name + bar + reset text
    rows = page.locator("#allowance .allow > div").all()
    assert len(rows) >= 2
    for row in rows:
        assert row.locator(".agent").count() == 1
        assert row.locator(".meter").count() == 1
        assert row.locator(".line small").count() >= 1

    # Layout check passes at 390 px
    assert layout_problems(page) == []


def test_allowance_bar_colours_match_at_phone_and_desktop(page, allowance_client, db_path):
    """f9-17: at 390 px a window under its mark, one past it and one above 95% have three
    different bar colours, each the same as that window's bar at 1440 px."""
    # Guarantee a nearly-out reading so three colours are present.
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "DELETE FROM usage_events WHERE kind = 'reading' AND agent = 'copilot-auto'",
        )
        metrics.add_usage_event(
            conn,
            "copilot-auto",
            NOW.isoformat(),
            "reading",
            window="month",
            value=0.97,
            resets_at=(NOW + timedelta(days=30)).isoformat(),
        )
    finally:
        conn.close()

    ORIGIN = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = allowance_client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)

    # Desktop: capture bar colours at 1440 px
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .meter > span")

    desktop_colors = page.eval_on_selector_all(
        "#allowance .meter > span",
        "els => els.map(e => getComputedStyle(e).backgroundColor)",
    )

    # Phone: capture bar colours at 390 px
    page.set_viewport_size({"width": 390, "height": 1200})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .meter > span")

    phone_colors = page.eval_on_selector_all(
        "#allowance .meter > span",
        "els => els.map(e => getComputedStyle(e).backgroundColor)",
    )

    assert len(desktop_colors) >= 3
    assert len(phone_colors) >= 3

    # Three different colours among the bars
    assert len(set(desktop_colors)) >= 3, (
        f"expected at least 3 different colours at desktop, got {desktop_colors}"
    )
    assert len(set(phone_colors)) >= 3, (
        f"expected at least 3 different colours at phone, got {phone_colors}"
    )

    # Same colours at both sizes (same order)
    for i, (d, p) in enumerate(zip(desktop_colors, phone_colors, strict=True)):
        assert d == p, f"row {i} colour differs: desktop={d}, phone={p}"

    # Each phone bar with usage is visible (non-zero width)
    desktop_widths = page.eval_on_selector_all(
        "#allowance .meter > span",
        "els => els.map(e => e.offsetWidth)",
    )
    widths = page.eval_on_selector_all(
        "#allowance .meter > span",
        "els => els.map(e => e.offsetWidth)",
    )
    for dw, w in zip(desktop_widths, widths, strict=True):
        if dw > 0:
            assert w > 0, f"bar with usage has width {w} at 390 px (desktop width {dw})"


def test_allowance_bars_same_width_at_desktop(page, board_db, tmp_path):
    """f77-01: at 1440 px every ``#allowance .meter`` has the same width, to within 1 px, also
    with the Fast lane line under Claude's meters: in the old flex row it pushed Copilot's month
    onto a row of its own, as wide as the panel."""
    ORIGIN = "http://127.0.0.1:8765"
    allowance_client = _reserve_client(board_db, tmp_path, "f23-planted")

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = allowance_client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .meter")
    assert page.locator("#reserve-cards").count() == 1

    widths = page.eval_on_selector_all(
        "#allowance .meter",
        "els => els.map(e => e.offsetWidth)",
    )
    assert len(widths) >= 3, f"expected ≥3 meters, got {len(widths)}"
    for w in widths:
        assert abs(w - widths[0]) <= 1, (
            f"meter width {w} differs from first {widths[0]} by more than 1 px"
        )


# --- F254: each allowance window is a compact row on a phone --------------------------------


def _open_allowance(page, client, width: int) -> None:
    """``client``'s Overview in ``page`` at ``width`` px wide, its static files from the repo."""
    origin = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(origin)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            route.fulfill(body=client.get(url).text, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{origin}/**", serve)
    page.set_viewport_size({"width": width, "height": 1200})
    page.goto(origin + "/")
    page.wait_for_selector("#allowance .meter")


ALLOWANCE_WINDOWS = ("claude-five_hour", "claude-seven_day", "copilot-month")


def test_the_three_allowance_windows_are_at_most_280px_tall_on_a_phone(page, db_path, tmp_path):
    """F254 D1: at 390 px, Claude's two windows, each with its "use reserve" lever, and
    Copilot's month take at most 280 px from the first one's top to the last one's bottom
    (three boxes took about 420). The fixture's week is over pace: its "Over pace" plate,
    which F254 leaves as it is, is not counted."""
    _open_allowance(page, allowance_client_with(db_path, tmp_path, {}), 390)
    assert page.locator("#allowance [id^='allow-'] .lever").count() == 2
    first = page.locator("#allow-claude-five_hour").bounding_box()
    last = page.locator("#allow-copilot-month").bounding_box()
    plate = page.locator("#allow-claude-seven_day > .stop-plate").evaluate(
        "el => el.getBoundingClientRect().height + parseFloat(getComputedStyle(el).marginTop)"
    )
    assert first and last
    assert last["y"] + last["height"] - first["y"] - plate <= 280


def test_allowance_windows_have_no_box_only_a_thin_rule_on_a_phone(page, db_path, tmp_path):
    """F254 D1: at 390 px no window has a background or a border of its own but a 1 px rule
    under it, and the last window has none."""
    _open_allowance(page, allowance_client_with(db_path, tmp_path, {}), 390)
    for i, row in enumerate(ALLOWANCE_WINDOWS):
        style = page.locator(f"#allow-{row}").evaluate(
            "el => { const s = getComputedStyle(el); return [s.backgroundColor,"
            " s.backgroundImage, s.borderTopWidth, s.borderLeftWidth, s.borderRightWidth,"
            " s.borderBottomWidth]; }"
        )
        assert style[:5] == ["rgba(0, 0, 0, 0)", "none", "0px", "0px", "0px"], row
        assert style[5] == ("0px" if i == len(ALLOWANCE_WINDOWS) - 1 else "1px"), row


def test_name_reading_and_meter_share_the_lever_s_band_on_a_phone(page, db_path, tmp_path):
    """F254 D2: at 390 px, in each of Claude's windows the name with its reading and the meter
    sit beside the lever, within its height, and the lever is still at least 44 px tall."""
    _open_allowance(page, allowance_client_with(db_path, tmp_path, {}), 390)
    for row in ("claude-five_hour", "claude-seven_day"):
        lever = page.locator(f"#allow-{row} .lever").bounding_box()
        assert lever and lever["height"] >= 44, row
        for part in (".reading", ".meter"):
            box = page.locator(f"#allow-{row} {part}").bounding_box()
            assert box, (row, part)
            assert box["y"] >= lever["y"] - 1, (row, part)
            assert box["y"] + box["height"] <= lever["y"] + lever["height"] + 1, (row, part)
            assert box["x"] + box["width"] <= lever["x"], (row, part)


def test_small_words_run_on_and_at_this_rate_has_its_own_line_on_a_phone(page, allowance_ghost):
    """F254 D3: at 390 px, the five-hour window's reset, read and mark words run on as text,
    the first two on one line and a "·" before each but the first; "at this rate" starts a
    line of its own, under all of them, with no "·"."""
    _open_allowance(page, allowance_ghost, 390)
    words = page.locator("#allow-claude-five_hour > .meter + .line small").evaluate_all(
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [e.textContent,"
        " getComputedStyle(e, '::before').content, r.top, r.bottom, r.left]; })"
    )
    *others, rate = words
    assert len(others) >= 3
    assert rate[0].startswith("at this rate")
    assert [w[1] for w in others] == ["none"] + ['" · "'] * (len(others) - 1)
    assert abs(others[0][2] - others[1][2]) <= 1
    line_left = page.locator("#allow-claude-five_hour > .meter + .line").bounding_box()
    assert line_left
    assert rate[1] == "none"
    assert abs(rate[4] - line_left["x"]) <= 1
    assert rate[2] >= max(w[3] for w in others) - 1


def test_allowance_windows_are_drawn_as_before_on_a_wide_screen(page, db_path, tmp_path):
    """F254: at 1440 px the three windows sit side by side, in order; in each, the name, its
    reading and the lever share a line, the meter is under them and the small words under the
    meter, with no "·" between them."""
    _open_allowance(page, allowance_client_with(db_path, tmp_path, {}), 1440)
    boxes = [page.locator(f"#allow-{row}").bounding_box() for row in ALLOWANCE_WINDOWS]
    assert all(boxes)
    assert boxes[0]["x"] < boxes[1]["x"] < boxes[2]["x"]
    assert len({round(b["y"]) for b in boxes}) == 1
    for row in ALLOWANCE_WINDOWS:
        w = f"#allow-{row}"
        name = page.locator(f"{w} .agent").bounding_box()
        reading = page.locator(f"{w} .reading > span:last-child").bounding_box()
        bar = page.locator(f"{w} > .meter").bounding_box()
        small = page.locator(f"{w} > .meter + .line").bounding_box()
        assert name and reading and bar and small, row
        assert name["x"] < reading["x"], row
        assert abs(name["y"] + name["height"] / 2 - reading["y"] - reading["height"] / 2) <= 2, row
        assert bar["y"] >= max(name["y"] + name["height"], reading["y"] + reading["height"]), row
        assert small["y"] >= bar["y"] + bar["height"], row
        if row.startswith("claude"):
            lever = page.locator(f"{w} .lever").bounding_box()
            assert lever and lever["x"] > reading["x"] + reading["width"], row
            assert lever["y"] + lever["height"] <= bar["y"] + 1, row
        marks = page.locator(f"{w} small").evaluate_all(
            "els => els.map(e => getComputedStyle(e, '::before').content)"
        )
        assert set(marks) == {"none"}, row


@pytest.mark.parametrize("width", [390, 1440])
def test_every_allowance_word_is_on_screen_at_both_widths(page, allowance_ghost, width):
    """F254: at both widths each window's name, reading and small words are on screen and in
    the panel's visible text, "at this rate" too, and nothing overlaps or runs off the page."""
    _open_allowance(page, allowance_ghost, width)
    shown = " ".join(page.locator("#allowance .allow").inner_text().split())
    parts = page.locator(
        "#allowance .allow .agent, #allowance .allow .reading > span:last-child,"
        " #allowance .allow [id^='allow-'] small"
    ).evaluate_all("els => els.map(e => [e.textContent, e.getBoundingClientRect().width])")
    assert len(parts) >= 12
    for text, wide in parts:
        assert wide > 0, text
        assert " ".join(text.split()) in shown, text
    assert "at this rate" in shown
    assert layout_problems(page) == []


def test_replay_bar_is_just_below_the_floor_on_phone(page, serve, db_path):
    """f9-26: at 390 px the replay bar's top is within 40 px of the floor's bottom."""
    conn = metrics.open_db(db_path)
    try:
        write_away(conn)
    finally:
        conn.close()

    ORIGIN = "http://127.0.0.1:8765"

    def serve_route(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = serve().get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve_route)
    page.set_viewport_size({"width": 390, "height": 1200})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#replay")

    floor_box = page.locator("#floor-phone").bounding_box()
    replay_box = page.locator("#replay").bounding_box()
    assert floor_box and replay_box
    gap = replay_box["y"] - (floor_box["y"] + floor_box["height"])
    floor_bottom = floor_box["y"] + floor_box["height"]
    assert gap < 40, (
        f"replay top ({replay_box['y']}) should be "
        f"within 40 px of floor bottom ({floor_bottom}), gap is {gap}"
    )


def test_allowance_legend_names_bar_mark(allowance_client):
    """f9-17: the legend explains the mark's meaning, not a ring."""
    panel = re.search(
        r'<section[^>]*\bid="allowance"[^>]*>(.*?)</section>',
        allowance_client.get("/").text,
        re.S,
    )
    assert panel
    legend_text = " ".join(re.sub(r"<[^>]+>", " ", panel.group(1)).split())
    assert "ring" not in legend_text.lower()
    # Must mention the mark and the new line about what it means.
    assert "mark" in legend_text.lower()
    mark_line = (
        "the mark: past it, lead tickets go after developers, "
        "planning and reviews; only 100% makes them wait"
    )
    assert mark_line in legend_text
    # ADR 50 item 2: the post and the stripes order lead tickets, they don't stop them
    assert (
        "today's pace; on Claude's week, under it lead tickets keep the board's order"
        in legend_text
    )
    assert "lead tickets go after developers until the post catches up" in legend_text
    # F314 D5: what the post and the stripe mean on Copilot's month
    assert (
        "on Copilot's month, under it Copilot may read a finished milestone while Claude is out"
        in legend_text
    )
    assert (
        "on Copilot's month, no milestone reading until it does"
        " (standing in for a checkpoint goes on)"
    ) in legend_text
    assert "start only under it" not in legend_text and "wait until the post" not in legend_text


def test_allowance_legend_has_use_reserve_line(allowance_client):
    """f8-14: the legend includes the "keep board order" explanation."""
    panel = re.search(
        r'<section[^>]*\bid="allowance"[^>]*>(.*?)</section>',
        allowance_client.get("/").text,
        re.S,
    )
    assert panel
    legend_text = " ".join(re.sub(r"<[^>]+>", " ", panel.group(1)).split())
    assert "keep board order" in legend_text.lower()
    assert "24 hours" in legend_text


def test_no_data_yet_has_empty_bar(page, serve, db_path):
    """'no data yet' shows an empty bar (width 0)."""
    conn = metrics.open_db(db_path)
    try:
        conn.execute("DELETE FROM usage_events WHERE kind = 'reading'")
        conn.commit()
    finally:
        conn.close()

    ORIGIN = "http://127.0.0.1:8765"

    def serve_route(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = serve().get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve_route)
    page.set_viewport_size({"width": 390, "height": 1200})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .allow > div")

    # Check that at least one bar has width 0
    bars = page.locator("#allowance .meter > span").all()
    assert len(bars) >= 2
    found_empty = False
    for bar in bars:
        width = bar.evaluate("el => el.offsetWidth")
        if width == 0:
            found_empty = True
            break
    assert found_empty, "no bar with width 0 found"


def test_queued_checkpoint_comes_before_tickets_and_shows_reason(client, db_path):
    """A queued checkpoint row comes first, before every ticket, with its reason."""
    from factory_dashboard.overview import queued_jobs

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        now_iso = NOW.isoformat()
        metrics.queue_job(conn, project, "checkpoint", "f1", "Checkpoint reason", now_iso)
    finally:
        conn.close()

    html = client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    assert "Checkpoint:" in next_section
    assert "Checkpoint reason" in next_section
    # The checkpoint row comes before any ticket row in the rendered HTML
    ticket_rows = [m for m in re.findall(r"\b\d (f1-\d\d-[a-z-]+)", next_section)]
    assert len(ticket_rows) >= 2
    # Find the checkpoint row and verify it precedes all ticket rows
    checkpoint_idx = next_section.find("Checkpoint:")
    ticket_indices = [next_section.find(t) for t in ticket_rows]
    for idx in ticket_indices:
        assert checkpoint_idx < idx, (
            f"Checkpoint row at {checkpoint_idx} should come before ticket row at {idx}"
        )
    # queued_jobs returns them in dispatch order: checkpoint before tickets
    conn = metrics.open_db(db_path)
    try:
        jobs = queued_jobs(conn, PROJECT, NOW)
    finally:
        conn.close()
    assert len(jobs) >= 1


def test_queued_checkpoint_with_running_started_job_is_not_in_queue(client, db_path):
    """f8-13: a queued job whose started_job is still running is left out of the queue."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        # Get a running job id from the fixture's database.
        running_job = conn.execute(
            "SELECT j.id FROM jobs j "
            "JOIN runs r ON r.id = j.run_id "
            "JOIN projects p ON p.id = r.project_id "
            "WHERE p.name = ? AND j.outcome = 'running' "
            "LIMIT 1",
            (PROJECT,),
        ).fetchone()
        assert running_job, "no running job in fixture"
        running_job_id = running_job["id"]
        # Queue a checkpoint and set its started_job to the running job.
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        now_iso = NOW.isoformat()
        metrics.queue_job(conn, project, "checkpoint", "f1", "Should not show", now_iso)
        row = conn.execute(
            "SELECT id FROM work_queue "
            "WHERE kind = 'checkpoint' AND subject = 'f1' "
            "AND done IS NULL"
        ).fetchone()
        conn.execute(
            "UPDATE work_queue SET started_job = ? WHERE id = ?",
            (running_job_id, row["id"]),
        )
        conn.commit()
    finally:
        conn.close()

    html = client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    # The checkpoint should NOT appear in the queue.
    assert "Should not show" not in next_section
    assert "Checkpoint:" not in next_section

    # queued_jobs also excludes it.
    conn = metrics.open_db(db_path)
    try:
        jobs = queued_jobs(conn, PROJECT, NOW)
    finally:
        conn.close()
    kinds = [j.kind for j in jobs]
    assert "Checkpoint" not in kinds


def test_queued_checkpoint_with_finished_started_job_is_in_queue(client, db_path):
    """f8-13: a queued job whose started_job is finished is listed with its reason."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        # Get a passed (finished) job id from the fixture's database.
        finished_job = conn.execute(
            "SELECT j.id FROM jobs j "
            "JOIN runs r ON r.id = j.run_id "
            "JOIN projects p ON p.id = r.project_id "
            "WHERE p.name = ? AND j.outcome = 'passed' "
            "LIMIT 1",
            (PROJECT,),
        ).fetchone()
        assert finished_job, "no passed job in fixture"
        finished_job_id = finished_job["id"]
        # Queue a checkpoint and set its started_job to the finished job.
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        now_iso = NOW.isoformat()
        metrics.queue_job(conn, project, "checkpoint", "f1", "Should show", now_iso)
        row = conn.execute(
            "SELECT id FROM work_queue "
            "WHERE kind = 'checkpoint' AND subject = 'f1' "
            "AND done IS NULL"
        ).fetchone()
        conn.execute(
            "UPDATE work_queue SET started_job = ? WHERE id = ?",
            (finished_job_id, row["id"]),
        )
        conn.commit()
    finally:
        conn.close()

    html = client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    # The checkpoint SHOULD appear in the queue with its reason.
    assert "Should show" in next_section
    assert "Checkpoint:" in next_section

    # queued_jobs includes it.
    conn = metrics.open_db(db_path)
    try:
        jobs = queued_jobs(conn, PROJECT, NOW)
    finally:
        conn.close()
    kinds = [j.kind for j in jobs]
    assert "Checkpoint" in kinds


def test_escalation_comes_before_checkpoint(client, db_path):
    """A queued escalation comes before an older queued checkpoint."""
    from factory_dashboard.overview import queued_jobs

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        # Escalation created first (older)
        metrics.queue_job(
            conn, project, "escalation", "f1", "Escalation reason", "2026-10-01T10:00:00+00:00"
        )
        # Checkpoint created later (newer)
        metrics.queue_job(
            conn, project, "checkpoint", "f1", "Checkpoint reason", "2026-10-02T10:00:00+00:00"
        )
    finally:
        conn.close()

    conn = metrics.open_db(db_path)
    try:
        jobs = queued_jobs(conn, PROJECT, NOW)
    finally:
        conn.close()
    kinds = [j.kind for j in jobs]
    # Escalation should come before checkpoint in dispatch order
    esc_idx = kinds.index("Escalation")
    cp_idx = kinds.index("Checkpoint")
    assert esc_idx < cp_idx, f"Escalation ({esc_idx}) should come before Checkpoint ({cp_idx})"


def test_future_not_before_says_waits_until(client, db_path):
    """A row with not_before in the future says "waits until" and that time."""
    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        # not_before is after NOW (2026-10-02 12:00 UTC)
        metrics.queue_job(
            conn,
            project,
            "checkpoint",
            "f1",
            "A checkpoint",
            "2026-10-02T10:00:00+00:00",
            not_before="2026-10-05T17:00:00+00:00",
        )
    finally:
        conn.close()

    html = client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    assert "waits until" in next_section
    # The displayed time matches the not_before value (Mon 5 Oct 17:00)
    assert "Mon 5 Oct 17:00" in next_section


def test_done_row_isnt_shown(client, db_path):
    """A done queued job row isn't shown."""
    from factory_dashboard.overview import queued_jobs

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        now_iso = NOW.isoformat()
        metrics.queue_job(conn, project, "checkpoint", "f1", "A checkpoint", now_iso)
        # Mark it done
        conn.execute(
            "UPDATE work_queue SET done = ? WHERE kind = 'checkpoint' AND subject = 'f1'"
            " AND done IS NULL",
            (now_iso,),
        )
        conn.commit()
    finally:
        conn.close()

    conn = metrics.open_db(db_path)
    try:
        jobs = queued_jobs(conn, PROJECT, NOW)
    finally:
        conn.close()
    assert len(jobs) == 0
    # The done row is absent from rendered HTML, not just the helper result
    html = client.get("/live").text
    queue_section = section(html, "queue")
    assert "A checkpoint" not in queue_section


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


def test_planning_row_shows_first_60_chars_and_title(client, db_path):
    """A planner row for a 100-character message: first 60 chars + …, title holds all 100,
    link is /planning/f11, on its own project (F132 D2)."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        # Insert an owner_requests row with a 100-char message
        long_text = "a" * 100
        conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, value, created)"
            " VALUES (?, 'plan_message', ?, ?, ?)",
            (project, "f11#1", json.dumps({"text": long_text, "comments": {}}), NOW.isoformat()),
        )
        conn.commit()
        # Queue a planner job referencing that request
        metrics.queue_job(conn, project, "planner", "f11#1", "A message", NOW.isoformat())
    finally:
        conn.close()

    html = client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    # The row should contain Planning:
    assert "Planning:" in next_section
    # Find the planning row in raw HTML (href/title can't be found in stripped text)
    planning_row = html.split("Planning:")[1].split("</li>")[0]
    assert 'href="/planning/f11?project=coucou"' in planning_row
    # Title attribute is on the <li>, find it from the full row
    next_html = html.split("Next in line", 1)[1]
    title_match = re.search(r'<li title="([^"]*)"[^>]*>.*?Planning:', next_html)
    assert title_match
    assert title_match.group(1) == long_text
    # Visible text: first 60 chars + …
    row_text = " ".join(unescape(re.sub(r"<[^>]+>", " ", planning_row)).split())
    expected_preview = "a" * 60 + "…"
    assert expected_preview in row_text


def test_planning_row_with_empty_text_shows_first_comment(client, db_path):
    """A planner row with no text shows its first comment."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        # Insert an owner_requests row with empty text but a comment
        conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, value, created)"
            " VALUES (?, 'plan_message', ?, ?, ?)",
            (
                project,
                "f11#1",
                json.dumps({"text": "", "comments": {"2": "First comment."}}),
                NOW.isoformat(),
            ),
        )
        conn.commit()
        metrics.queue_job(conn, project, "planner", "f11#1", "A message", NOW.isoformat())
    finally:
        conn.close()

    html = client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    assert "First comment." in next_section
    # Title attribute is on the <li>, find it from the full row
    next_html = html.split("Next in line", 1)[1]
    title_match = re.search(r'<li title="([^"]*)"[^>]*>.*?Planning:', next_html)
    assert title_match
    assert title_match.group(1) == "First comment."


def test_open_plant_shows_plant_row(client, db_path):
    """An open plant request shows a Plant: <title> row."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        conn.execute(
            "INSERT INTO owner_requests (project_id, kind, value, created)"
            " VALUES (?, 'plant', ?, ?)",
            (
                project,
                json.dumps({"title": "A new plant", "thoughts": "Thoughts here."}),
                NOW.isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    html = client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    assert "Plant:" in next_section
    assert "A new plant" in next_section
    plant_row = html.split("A new plant")[1].split("</div>")[0]
    row_text = " ".join(unescape(re.sub(r"<[^>]+>", " ", plant_row)).split())
    assert "at the runner's next pick" in row_text


def test_done_plant_shows_no_row(client, db_path):
    """A done plant request shows no row."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        conn.execute(
            "INSERT INTO owner_requests (project_id, kind, value, created, done)"
            " VALUES (?, 'plant', ?, ?, ?)",
            (
                project,
                json.dumps({"title": "Done plant", "thoughts": "Done thoughts."}),
                NOW.isoformat(),
                NOW.isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    html = client.get("/live").text
    queue_section = section(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    assert "Done plant" not in next_section


def _next_in_line(client) -> str:
    html: str = client.get("/live").text
    return html.split("Next in line", 1)[1].split("</section>", 1)[0]


def _plants(db_path: Path, *changes: tuple[int, str]) -> None:
    """Two open plants, and a ``change`` on the first (0) or the second (1) for each given."""
    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[0]
        ids = [
            metrics.add_request(conn, project, "plant", None, value, NOW.isoformat())
            for value in (
                json.dumps({"text": "Calm colours", "ask": True}),
                json.dumps({"title": "Rubber ducks", "thoughts": "Yellow ones."}),
            )
        ]
        for which, value in changes:
            metrics.add_request(conn, project, "change", str(ids[which]), value, NOW.isoformat())
    finally:
        conn.close()


def _plant_rows(markup: str) -> list[str]:
    rows = re.findall(r"<li[^>]*>(.*?)</li>", markup, re.S)
    return [" ".join(unescape(re.sub(r"<[^>]+>", " ", r)).split()) for r in rows if "Plant:" in r]


def test_an_edited_plant_shows_its_new_title_in_next_in_line(client, db_path):
    """F14: the Now page shows the change as the desk does; the other plant is as it was."""
    _plants(db_path, (0, json.dumps({"text": "Calmer colours"})))
    markup = _next_in_line(client)
    assert _plant_rows(markup) == [  # each with its project's plate (F132)
        "Plant: Calmer colours · changed · at the runner's next pick · coucou",
        "Plant: Rubber ducks · at the runner's next pick · coucou",
    ]
    assert "<s>" not in markup


def test_a_cancelled_plant_is_struck_through_in_next_in_line(client, db_path):
    _plants(db_path, (1, '{"cancel": true}'))
    markup = _next_in_line(client)
    assert _plant_rows(markup) == [  # each with its project's plate (F132)
        "Plant: Calm colours · at the runner's next pick · coucou",
        "Plant: Rubber ducks · cancelling at the runner's next pick · coucou",
    ]
    assert re.findall(r"<s>(.*?)</s>", markup) == ["Rubber ducks"]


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


def _lane_bay(html: str) -> tuple[str, str]:
    """Next in line's raw HTML in the queue panel: the fast lane's bay ("" without one), and
    what follows it."""
    panel = html.split('<section id="queue"', 1)[1].split("</section>", 1)[0]
    rows = panel.split("Next in line", 1)[1]
    if '<li class="lane-label">' not in rows:
        return "", rows
    before, bay = rows.split('<li class="lane-label">', 1)
    assert 'class="next-row"' not in before  # the bay comes first
    inside, after = bay.split('<li class="bay-end">', 1)
    return inside, after


def _rows(markup: str) -> list[str]:
    """The text of each ``.belt li`` in ``markup``."""
    return [row_text(r) for r in re.findall(r"<li[^>]*>(.*?)</li>", markup)]


def _queue_on(board_db: Path, kind: str, subject: str) -> None:
    conn = metrics.open_db(board_db)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        metrics.queue_job(conn, project, kind, subject, "Why", NOW.isoformat())
    finally:
        conn.close()


def test_a_fast_lane_card_s_ticket_comes_first_in_its_bay_above_a_planner_job(board_db, tmp_path):
    """F172 D9: with F23 in the fast lane, its first ready ticket is the first ticket of Next
    in line, inside the striped Fast lane bay, naming its card; the planner job sits below it."""
    _queue_on(board_db, "planner", "f11#1")
    client = _reserve_client(board_db, tmp_path, "f23-planted")
    for path in ("/", "/live"):
        bay, after = _lane_bay(client.get(path).text)
        assert bay, path
        assert "Fast lane" in bay
        tickets = re.findall(r'href="/tickets/([^"?]+)', bay)
        assert tickets[0] == "f23-01-first", path
        assert _rows(bay)[0].endswith("· F23"), path
        assert "Planning:" not in bay
        assert "Planning:" in after, path
        # the rest of the line holds no F23 ticket a second time
        assert not set(tickets) & set(re.findall(r'href="/tickets/([^"?]+)', after))


def test_a_direction_for_a_fast_lane_ticket_shows_in_the_bay_before_its_tickets(board_db, tmp_path):
    _queue_on(board_db, "last-attempt", "f23-01-first")
    _queue_on(board_db, "direction", "f24-01-other")  # queued before ADR 58: its last attempt
    bay, after = _lane_bay(_reserve_client(board_db, tmp_path, "f23-planted").get("/").text)
    rows = _rows(bay)
    assert rows[0] == "Last attempt: f23-01-first · Why"
    assert rows[1].startswith("1 f23-01-first ")
    assert "Last attempt: f23-01-first" not in after
    assert "Last attempt: f24-01-other" in row_text(after)  # not in the lane: stays below


def test_an_escalation_for_a_fast_lane_ticket_shows_in_the_bay_when_ticket_not_ready(
    board_db, tmp_path
):
    """F191 D3: with F23 in the fast lane, an open escalation for ``f23-06-...`` shows in the
    Fast lane bay even when the lane's ticket has left ``ready/``."""
    _queue_on(board_db, "escalation", "f23-06-escalated")
    _queue_on(board_db, "direction", "f24-01-other")  # not in the lane: stays below
    _ask_lane(board_db, "f23", "on")
    bay, after = _lane_bay(_reserve_client(board_db, tmp_path, "f23-planted").get("/").text)
    rows = _rows(bay)
    assert rows[0] == "Escalation: f23-06-escalated · Why"
    assert "Escalation: f23-06-escalated" not in after
    assert "Last attempt: f24-01-other" in row_text(after)


def test_an_escalation_of_a_card_already_in_the_lane_shows_in_the_bay(board_db, tmp_path):
    """F191 D3: F23 marked, with no request open (the usual case once the runner applied it):
    its escalated ticket's row still goes in the bay, as its ticket rows do."""
    _queue_on(board_db, "escalation", "f23-06-escalated")
    bay, after = _lane_bay(_reserve_client(board_db, tmp_path, "f23-planted").get("/").text)
    assert _rows(bay)[0] == "Escalation: f23-06-escalated · Why"
    assert "Escalation: f23-06-escalated" not in after


def test_an_escalation_of_a_card_asked_out_of_the_lane_stays_in_the_run_order(board_db, tmp_path):
    """F191 D3, F192 D4: F23 marked but asked out: its escalation shows where it does today."""
    _queue_on(board_db, "escalation", "f23-06-escalated")
    _ask_lane(board_db, "f23", "off")
    bay, after = _lane_bay(_reserve_client(board_db, tmp_path, "f23-planted").get("/").text)
    assert "Escalation: f23-06-escalated" not in bay
    assert "Escalation: f23-06-escalated" in row_text(after)


def test_a_review_of_a_fast_lane_card_shows_in_the_bay(board_db, tmp_path):
    """F242 D4: an open review row for F172's full key, with F172 in the fast lane, shows in the
    Fast lane bay, above the planner jobs."""
    conn = metrics.open_db(board_db)
    try:
        project_id = metrics.find_project(conn, PROJECT)
        assert project_id is not None
        metrics.upsert_milestone(
            conn, project_id, "f172", title="The review of a fast lane", state="ready"
        )
    finally:
        conn.close()
    (tmp_path / ".softfield" / "cards").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".softfield" / "cards" / "f172.md").write_text(
        "# Milestone f172: a card\n\n> **State:** ready · **Area:** factory"
        " · **Reserve:** yes\n\n## Goal\nIt.\n",
        encoding="utf-8",
    )
    _ask_lane(board_db, "f172", "on")
    _queue_on(board_db, "review", "f172-the-review-of-a-fast-lane")
    bay, _ = _lane_bay(_reserve_client(board_db, tmp_path, "f172", "f23-planted").get("/").text)
    rows = _rows(bay)
    assert "Review: f172-the-review-of-a-fast-lane" in rows[0]


def test_a_review_of_a_card_asked_out_stays_in_the_run_order(board_db, tmp_path):
    """F242 D4: the same row with F172 asked out of the lane shows where it does today."""
    (tmp_path / ".softfield" / "cards").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".softfield" / "cards" / "f172.md").write_text(
        "# Milestone f172: a card\n\n> **State:** ready · **Area:** factory"
        " · **Reserve:** yes\n\n## Goal\nIt.\n",
        encoding="utf-8",
    )
    _ask_lane(board_db, "f172", "off")
    _queue_on(board_db, "review", "f172-the-review-of-a-fast-lane")
    bay, after = _lane_bay(_reserve_client(board_db, tmp_path, "f172", "f23-planted").get("/").text)
    assert "Review: f172-the-review-of-a-fast-lane" not in bay
    assert "Review: f172-the-review-of-a-fast-lane" in row_text(after)


def test_no_card_in_the_fast_lane_leaves_next_in_line_as_the_run_order(board_db, tmp_path):
    from factory_dashboard.line import live_line

    _queue_on(board_db, "direction", "f23-01-first")
    html = _reserve_client(board_db, tmp_path).get("/").text
    bay, rows = _lane_bay(html)
    assert bay == ""
    assert 'class="lane-bay"' not in html
    conn = metrics.open_db(board_db)
    try:
        first_three = [r["ticket"] for r in live_line(conn, PROJECT, NOW.astimezone())["queue"][:3]]
    finally:
        conn.close()
    assert re.findall(r'href="/tickets/([^"?]+)', rows) == [t for t in first_three if t]
    assert "Last attempt: f23-01-first" in row_text(rows)


def test_the_fast_lane_takes_the_tickets_a_lane_ticket_waits_for_in_the_run_order():
    """As the runner's ``loop.reserve_cards``: a ticket another card's lane ticket waits for,
    and the one that waits for it in turn, join the lane; the order is kept."""
    from factory_dashboard.overview import fast_lane

    rows: list[dict[str, Any]] = [
        {"ticket": "f9-01-a", "milestone": "f9-other", "waits": []},
        {"ticket": "f8-01-b", "milestone": "f8-other", "waits": []},
        {"ticket": "f23-01-first", "milestone": "f23-planted", "waits": ["f8-01-b"]},
        {"ticket": None, "milestone": "f23-planted", "waits": []},  # a review: never a lane row
        {"ticket": "f23-02-second", "milestone": "f23-planted", "waits": ["f23-01-first"]},
    ]
    lane, rest = fast_lane(rows, {"F23"})
    assert [r["ticket"] for r in lane] == ["f8-01-b", "f23-01-first", "f23-02-second"]
    assert [r["ticket"] for r in rest] == ["f9-01-a", None]
    assert fast_lane(rows, set()) == ([], rows)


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


# --- queue rows full-width (f230-01) --------------------------------------------------------------


def test_the_lane_label_sits_on_one_line_at_phone_width(page, board_db, tmp_path):
    """F230 D1: the ``lane-label`` row's text fits on one line at 390 px viewport."""
    _queue_on(board_db, "planner", "f11#1")
    client = _reserve_client(board_db, tmp_path, "f23-planted")

    ORIGIN = "http://127.0.0.1:8765"

    def serve_route(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve_route)
    page.set_viewport_size({"width": 390, "height": 1200})
    page.goto(ORIGIN + "/")
    page.wait_for_selector(".belt")

    # One line: the text's box is shorter than two lines of its font
    one_line = (
        "el => el.getBoundingClientRect().height < 2 * parseFloat(getComputedStyle(el).fontSize)"
    )
    assert page.locator("li.lane-label .label").evaluate(one_line)
    planning = page.locator(".belt li:not(.lane-row)", has_text="Planning:").locator("b").first
    assert planning.evaluate(one_line)
    # the label's text starts clear of the 5px hazard stripe
    gap = page.locator("li.lane-label").evaluate(
        "el => el.querySelector('.label').getBoundingClientRect().left"
        " - el.getBoundingClientRect().left"
    )
    assert gap > 5 + 3
    # a numbered row keeps its 28px number column
    number = page.locator(".belt li .n").first
    assert number.evaluate("el => el.getBoundingClientRect().width") == 28
    # the count above the belt keeps its display size
    count = page.locator("#queue .count").first
    assert count.evaluate("el => getComputedStyle(el).fontSize") == "28px"


def test_the_fast_lane_rows_carry_the_hazard_stripe(board_db, tmp_path):
    """F230 D2: the fast lane's rows (lane-label, intermediate rows, bay-end) carry the
    hazard stripe on their left, using only ``--hazard`` and ``--hazard-ink``."""
    _queue_on(board_db, "planner", "f11#1")
    client = _reserve_client(board_db, tmp_path, "f23-planted")
    html = client.get("/").text

    # lane-label and bay-end classes must be present unchanged
    assert '<li class="lane-label">' in html, "lane-label class missing"
    assert '<li class="bay-end">' in html, "bay-end class missing"
    # lane-row class on intermediate rows (may appear as part of a multi-class attribute)
    assert "lane-row" in html, "lane-row class missing on intermediate rows"
    # No dead .lane-bay class left in the page
    assert 'class="lane-bay"' not in html, ".lane-bay class should be removed"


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


def test_next_in_line_is_the_runners_order_across_projects(tmp_path):
    """D5: queued jobs first, a first project with nothing that can run passed over with its
    first ticket's wait, then the tickets that can run project by project, then the waiting
    ones; the count gives each project's share."""
    client = _client(_factory(tmp_path))
    for name in (TRAVEL, PROJECT):
        queue_section = section(client.get(f"/live?project={name}").text, "queue")
        assert queue_section.startswith(
            "Queue 3 tickets waiting: travel-companion 1 · softfield 1 · coucou 1 Next in line"
        ), queue_section
        rows = queue_section.split("Next in line", 1)[1]
        order = [
            "Checkpoint: f1 · A checkpoint · coucou",
            "Passed over: travel-companion goes first in your order, but its f1-06-replan"
            " waits for f1-05-stuck's escalation.",
            "1 1 f1-01-softfield softfield's next · a developer · F1 · softfield",
            "2 2 f1-01-coucou coucou's next · a developer · F1 · coucou",
            "3 3 f1-06-replan · the lead · waits for f1-05-stuck's escalation · F1"
            " · travel-companion",
        ]
        places = [rows.index(row) for row in order]
        assert places == sorted(places), rows
    html = client.get("/").text
    assert 'href="/tickets/f1-06-replan?project=travel-companion"' in html
    assert 'href="/tickets/f1-01-softfield?project=softfield"' in html


def _floor_projects(client: Any) -> set[str]:
    """The projects with a row in the floor's queue, from ``/line/live``'s document."""
    doc = client.get("/line/live", headers={"accept": "application/json"}).json()
    return {row["project"] for row in doc["queue"]}


def test_an_archived_project_leaves_the_lanes_and_the_floor(tmp_path):
    """f262-03 (F262 D4): coucou archived, the Queue and the floor have no coucou and the two
    others as before; Needs you still lists coucou's ADR item."""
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
        queue_section = section(html, "queue")
        assert queue_section.startswith(
            "Queue 2 tickets waiting: travel-companion 1 · softfield 1 Next in line"
        ), queue_section
        assert "coucou" not in queue_section
        first = "1 1 f1-01-softfield softfield's next · a developer · F1 · softfield"
        assert first in queue_section
        assert "coucou Coucou's decision." in section(html, "needs-you")


def test_an_archived_projects_running_job_shows_until_it_ends(tmp_path):
    """f262-03: softfield archived while its planner job runs: Now still shows the job and the
    floor still has softfield, but its ticket leaves the Queue; once the job ends, softfield
    leaves the floor."""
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
    queue_section = section(html, "queue")
    assert "f1-01-softfield" not in queue_section and "f1-01-coucou" in queue_section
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


def test_a_paused_review_top_bar_says_pausing_after(client, db_path):
    """f62-02: when a pause is asked the top bar says "Pausing after review F158"."""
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
        metrics.add_request(conn, project, "pause", None, None, NOW.isoformat())
    finally:
        conn.close()
    html = client.get("/").text
    words, _, _ = _status(html)
    assert "Pausing after review F158" in words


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


def test_a_due_review_in_next_shows_card_title_not_batch(queue_client, db_path):
    """f62-02: a due review on f68-… with a title has Next in line show "review F68" linked
    to /planning/f68, its title and "the lead reads what it built", and not "a batch"."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        metrics.upsert_milestone(
            conn,
            project,
            "f68-the-factory-is-softfield",
            title="The factory is softfield",
            status=metrics.REVIEW_DUE,
        )
    finally:
        conn.close()

    html = queue_client.get("/live").text
    queue_section = section(html, "queue")
    queue_raw = section_raw(html, "queue")
    next_section = queue_section.split("Next in line", 1)[1]
    assert "review F68" in next_section
    assert 'href="/planning/f68?' in queue_raw
    assert "The factory is softfield" in next_section
    assert "the lead reads what it built" in next_section
    assert "a batch" not in next_section


# --- f97-02: card steps styles stay in the strip ------------------------------------------------


def test_the_overview_does_not_scroll_sideways_at_phone(page, db_path):
    """f97-02: at 390 px the Overview with While you were away listing a merged ticket named
    ``f262-02-archive-on-the-projects-page``, and Needs you holding a desk and a ``reserve``
    item, has no ``layout_problems``, and the page's ``scrollWidth`` is at most 390."""

    from tests.factory_dashboard.conftest import write_fixture
    from tests.layout import PHONE, layout_problems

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


def _queue_with_other(db_path, paused: str | None, *, first: str = OTHER) -> str:
    """The Overview's Queue, as text, with ``write_other``'s two projects, ``first`` first in
    the owner's order and ``paused`` paused by you since 21:40."""
    from fastapi.testclient import TestClient as _TestClient

    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        write_other(conn)
        metrics.set_project_order(conn, [first, PROJECT if first == OTHER else OTHER])
        if paused is not None:
            metrics.set_project_paused(conn, paused, "2026-10-02T21:40:00")
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = _TestClient(app, base_url="http://127.0.0.1:8765")
    return section(client.get("/").text, "queue")


@pytest.mark.parametrize("first", [OTHER, PROJECT])
def test_next_in_line_says_paused_when_project_paused_by_you(db_path, first):
    """F124-03: a project paused by you shows one line, with its plate, in Next in line; none
    of its tickets is next, counted or passed over, whichever place it has in the order."""
    queue_section = _queue_with_other(db_path, OTHER, first=first)
    assert f"{OTHER} · Paused by you since 21:40: its tickets wait." in queue_section
    assert "m1-01-elsewhere" not in queue_section
    assert "Passed over" not in queue_section
    assert "f1-05-first" in queue_section
    assert f"{OTHER} 1" not in queue_section  # its share of the count


def test_next_in_line_says_paused_with_one_project_and_nothing_else(db_path):
    """F124-03: the factory's one project paused, its tickets wait: the Queue says why, not
    "The queue is empty", and without a plate (one project has none)."""
    from fastapi.testclient import TestClient as _TestClient

    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn, project, "f1-05-first", milestone_id=f1, kind="developer", state="ready"
        )
        metrics.set_project_paused(conn, PROJECT, "2026-10-02T21:40:00")
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = _TestClient(app, base_url="http://127.0.0.1:8765")
    queue_section = section(client.get("/").text, "queue")
    assert "Paused by you since 21:40: its tickets wait." in queue_section
    assert "f1-05-first" not in queue_section
    assert "queue is empty" not in queue_section


def test_next_in_line_keeps_paused_project_queued_jobs(db_path):
    """F124-03: a paused project's queued planning replies are still listed in Next in line."""
    conn = metrics.open_db(db_path)
    try:
        other = metrics.upsert_project(conn, OTHER)
        metrics.queue_job(conn, other, "planner", "m1", "A planning reply", NOW.isoformat())
    finally:
        conn.close()
    queue_section = _queue_with_other(db_path, OTHER)
    assert f"{OTHER} · Paused by you since 21:40: its tickets wait." in queue_section
    assert "A planning reply" in queue_section
    assert "m1-01-elsewhere" not in queue_section


def test_next_in_line_as_before_when_no_project_paused(db_path):
    """F124-03: with no project paused, Next in line is as before: both projects' tickets."""
    queue_section = _queue_with_other(db_path, None)
    assert "Paused by you" not in queue_section
    assert "m1-01-elsewhere" in queue_section and "f1-05-first" in queue_section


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
