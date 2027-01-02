"""Tests for the tickets list and ticket detail pages (f1-10, f1-36)."""

import json
import re
import sqlite3
from datetime import timedelta
from html import unescape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from runner import metrics
from runner.metrics import open_db
from runner.ticket_checks import blocked_text
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    OTHER,
    PROJECT,
    _at,
    open_page,
    write_tickets,
)


def section(html: str, name: str) -> str:
    """The text of the page's ``<section id="name">``, tags stripped."""
    match = re.search(rf'<section[^>]*\bid="{name}"[^>]*>(.*?)</section>', html, re.S)
    assert match, f"no section {name}"
    return " ".join(re.sub(r"<[^>]+>", " ", match.group(1)).split())


def section_raw(html: str, name: str) -> str:
    """The raw HTML of the page's element by id (section or details)."""
    match = re.search(
        rf'<(?:section[^>]*\bid="{name}"|details[^>]*\bid="{name}")[^>]*>(.*?)</(?:section|details)>',
        html,
        re.S,
    )
    assert match, f"no element {name}"
    return match.group(1)


def breadcrumbs(html: str) -> str:
    """The text of the nav.crumbs element, tags stripped."""
    match = re.search(r'<nav[^>]*class="crumbs"[^>]*>(.*?)</nav>', html, re.S)
    assert match, "no nav.crumbs"
    return " ".join(re.sub(r"<[^>]+>", " ", match.group(1)).split())


@pytest.fixture
def tickets_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_tickets``'s rows."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = open_db(db_path)
    try:
        write_tickets(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def listed(html: str) -> list[tuple[str, str]]:
    """Each listed ticket and its Last worked cell, in page order."""
    return re.findall(
        r'<tr>\s*<td class="id"><a href="/tickets/([^"?]+).*?'
        r'<td data-col="last-worked">(.*?)</td>',
        html,
        re.S,
    )


def test_list_shows_latest_work_first_whatever_the_milestone(db_path, tickets_client):
    conn = open_db(db_path)
    try:
        old, m4 = conn.execute(
            "SELECT id, milestone_id FROM tickets WHERE ticket = 'm4-01-old'"
        ).fetchone()
        run = conn.execute("SELECT id FROM runs LIMIT 1").fetchone()[0]
        metrics.start_job(
            conn, run, ticket_id=old, milestone_id=m4, role="developer", agent=LOCAL,
            attempt=9, started=(NOW - timedelta(minutes=3)).isoformat(),
        )  # fmt: skip
    finally:
        conn.close()
    html = tickets_client.get("/tickets").text
    assert "latest work first" in html
    rows = listed(html)
    # m4 started before f1, but its ticket was worked 3 min ago, f1-04-live 12 min ago.
    assert rows[:2] == [("m4-01-old", "3 min ago"), ("f1-04-live", "12 min ago")]


def test_list_puts_unworked_tickets_last_newest_row_first(tickets_client):
    rows = listed(tickets_client.get("/tickets").text)
    cells = [cell for _, cell in rows]
    unworked = cells.index("–")
    assert all(cell != "–" for cell in cells[:unworked])
    assert all(cell == "–" for cell in cells[unworked:])
    assert [ticket for ticket, _ in rows[unworked:]] == [
        "f1-05-first",
        "f1-06-second",
        "bug-01-test",
        "f314-04-says-why",
        "f1-12-escalated",
    ]


def test_filter_by_state_shows_only_matching(db_path, tickets_client):
    from runner.metrics import open_db

    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-99-later",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=3,
            title="A set-aside ticket.",
        )
    finally:
        conn.close()

    resp = tickets_client.get("/tickets?state=escalated")
    html = resp.text
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    tbody_rows = [r for r in rows if "<td" in r and "<th" not in r]
    # 1 main ticket + 1 later panel row
    assert len(tbody_rows) == 2
    # The later panel row comes first in the page; the main table row contains the escalated ticket
    main_rows = [r for r in tbody_rows if "f1-12-escalated" in r]
    assert len(main_rows) == 1
    assert "escalated" in main_rows[0]


def test_ticket_detail_shows_goal_and_done_when(tickets_client):
    html = tickets_client.get("/tickets/f1-10-ticket-a").text
    goal = section(html, "goal")
    assert "Goal: A ticket." in goal
    assert "Done when: it passes." in goal


def test_ticket_detail_shows_depends_on_as_links(tickets_client):
    html = tickets_client.get("/tickets/f1-11-ticket-b").text
    depends = section(html, "depends")
    assert "f1-10-ticket-a" in depends
    assert 'href="/tickets/f1-10-ticket-a' in html


def test_ticket_detail_shows_result(tickets_client):
    html = tickets_client.get("/tickets/f1-11-ticket-b").text
    result = section(html, "result")
    assert "done" in result
    assert "claude-opus" in result
    assert "ffffffffffffffffffffffffffffffffffffffff" in result
    assert "50" in result


def test_ticket_detail_shows_all_jobs_in_order(tickets_client):
    html = tickets_client.get("/tickets/f1-11-ticket-b").text
    jobs = section(html, "jobs")
    assert "attempt 1" in jobs
    assert "attempt 2" in jobs
    assert "attempt 3" in jobs
    assert "escalation" in jobs
    jobs_raw = section_raw(html, "jobs")
    job_links = re.findall(r'href="/jobs/(\d+)', jobs_raw)
    assert len(job_links) == 3


def test_findings_with_ticket_id_shows_only_on_that_ticket(tickets_client):
    html = tickets_client.get("/tickets/m4-02-ticket-c").text
    findings = section(html, "findings")
    assert "M4-F1" in findings
    assert "M4-F2" in findings
    assert "blocking" in findings
    assert "nit" in findings


def test_ticket_specific_finding_shows_only_on_that_ticket(tickets_client):
    html_b = tickets_client.get("/tickets/f1-11-ticket-b").text
    findings_b = section(html_b, "findings")
    assert "TICKET-F1" in findings_b
    assert "ticket specific" in findings_b

    html_a = tickets_client.get("/tickets/f1-10-ticket-a").text
    assert re.search(r'<section[^>]*\bid="findings"', html_a, re.S) is None


def test_milestone_wide_finding_absent_from_ticket_pages(tickets_client):
    html_a = tickets_client.get("/tickets/f1-10-ticket-a").text
    html_b = tickets_client.get("/tickets/f1-11-ticket-b").text
    html_c = tickets_client.get("/tickets/m4-02-ticket-c").text
    assert "MILESTONE-WIDE" not in html_a
    assert "MILESTONE-WIDE" not in html_b
    assert "MILESTONE-WIDE" not in html_c


def test_unknown_ticket_is_404(tickets_client):
    resp = tickets_client.get("/tickets/f999-unknown")
    assert resp.status_code == 404


def test_list_keeps_filter_values(tickets_client):
    resp = tickets_client.get("/tickets?state=done")
    html = resp.text
    assert 'name="state"' in html
    assert 'value="done"' in html
    assert 'name="milestone"' in html


def test_ticket_detail_shows_files(tickets_client):
    html = tickets_client.get("/tickets/f1-11-ticket-b").text
    files = section(html, "files")
    assert "b.py" in files
    assert "c.py" in files


def test_filter_by_milestone_shows_only_matching(tickets_client):
    resp = tickets_client.get("/tickets?milestone=f1")
    html = resp.text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    tbody_rows = [r for r in rows if "<td" in r and "<th" not in r]
    ticket_ids = []
    for r in tbody_rows:
        m = re.search(r'href="/tickets/([^"?]+)', r)
        if m:
            ticket_ids.append(m.group(1))
    assert len(ticket_ids) == 9
    for tid in ticket_ids:
        assert tid.startswith("f1-")
    assert "m4" not in html
    # The Card column shows "F1" (upper case short key) for f1 tickets
    assert re.search(r">F1<", html), "Card column should show 'F1' for f1 milestone"
    # The link goes to the exact milestone key (with project param)
    assert re.search(r'href="/tickets\?project=coucou&amp;milestone=f1"', html)
    # The form keeps the project the page is on
    assert '<input type="hidden" name="project" value="coucou">' in html
    # Long-key milestone: filtering by short key prefix "f314" matches "f314-..."
    resp = tickets_client.get("/tickets?milestone=f314")
    html = resp.text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    tbody_rows = [r for r in rows if "<td" in r and "<th" not in r]
    ticket_ids = []
    for r in tbody_rows:
        m = re.search(r'href="/tickets/([^"?]+)', r)
        if m:
            ticket_ids.append(m.group(1))
    assert "f314-04-says-why" in ticket_ids
    assert len(ticket_ids) == 1


def test_ticket_breadcrumbs(tickets_client):
    html = tickets_client.get("/tickets/f1-11-ticket-b").text
    crumbs = breadcrumbs(html)
    assert "coucou" in crumbs
    assert "f1" in crumbs
    assert "f1-11-ticket-b" in crumbs


def agent_row(raw: str, agent: str) -> dict[str, str]:
    """The ``data-col`` cells of the ``<tr data-agent="agent">`` row in ``raw``."""
    match = re.search(rf'<tr[^>]*\bdata-agent="{re.escape(agent)}"[^>]*>(.*?)</tr>', raw, re.S)
    assert match, f"no row for {agent}"
    cells = re.findall(r'<td[^>]*\bdata-col="([^"]+)"[^>]*>(.*?)</td>', match.group(1), re.S)
    return {col: text.strip() for col, text in cells}


def test_ticket_agent_work_shows_two_agents(tickets_client):
    html = tickets_client.get("/tickets/f1-11-ticket-b").text
    raw = section_raw(html, "agent-work")
    assert agent_row(raw, "claude-opus") == {
        "agent": "claude-opus",
        "roles": "escalation",
        "jobs": "1",
        "minutes": "10",
        "tokens-in": "10000",
        "cost": "2.00",
        "merged": "merged",
    }
    assert agent_row(raw, "local-qwen3.6-35b-a3b") == {
        "agent": "local-qwen3.6-35b-a3b",
        "roles": "developer ×2",
        "jobs": "2",
        "minutes": "20",
        "tokens-in": "200000",
        "cost": "–",
        "merged": "",
    }


def test_ticket_agent_work_order_merger_first_then_minutes(
    tickets_client,
):
    html = tickets_client.get("/tickets/f1-11-ticket-b").text
    raw = section_raw(html, "agent-work")
    agents = re.findall(r'<tr[^>]*\bdata-agent="([^"]+)"', raw)
    assert agents == ["claude-opus", "local-qwen3.6-35b-a3b"]


def test_ticket_agent_work_absent_when_no_jobs(tickets_client):
    html = tickets_client.get("/tickets/f1-12-escalated").text
    assert re.search(r'<section[^>]*\bid="agent-work"', html, re.S) is None


def later_row(raw: str, ticket: str) -> dict[str, str]:
    """The ``data-col`` cells of the ``<tr data-ticket="ticket">`` row in ``raw``."""
    match = re.search(rf'<tr[^>]*\bdata-ticket="{re.escape(ticket)}"[^>]*>(.*?)</tr>', raw, re.S)
    assert match, f"no row for {ticket}"
    cells = re.findall(r'<td[^>]*\bdata-col="([^"]+)"[^>]*>(.*?)</td>', match.group(1), re.S)
    return {col: text.strip() for col, text in cells}


def test_later_tickets_panel_shows_kind(later_client):
    html = later_client.get("/tickets").text
    later_section = section_raw(html, "later")
    dev_row = later_row(later_section, "f1-99-later")
    id_cell = dev_row["id"]
    assert f'href="/tickets/f1-99-later?project={PROJECT}"' in id_cell
    assert "f1-99-later" in id_cell
    assert dev_row["goal"] == "A set-aside ticket."
    assert dev_row["kind"] == "developer"
    lead_row = later_row(later_section, "f1-97-later")
    assert lead_row["goal"] == "A lead set-aside ticket."
    assert lead_row["kind"] == "lead"
    # No row shows the old queue command text
    assert "softfield queue" not in later_section
    # Queue button's request (hx-vals parsed as JSON) is queue with that ticket's id as subject
    btn = re.search(
        r'<button[^>]*hx-post="/requests"[^>]*>Queue</button>',
        dev_row["queue"],
        re.S,
    )
    assert btn is not None, "Queue button not found"
    vals = re.search(r'hx-vals=[\'"]\{([^}]*)\}[\'"]', btn.group(0), re.S)
    assert vals is not None
    parsed = json.loads("{" + vals.group(1) + "}")
    assert parsed["kind"] == "queue"
    assert parsed["subject"] == "f1-99-later"


def test_each_queue_button_answers_in_its_own_row(db_path, later_client):
    """With two set-aside tickets, each button's answer goes to a place in its own row."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-98-later",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=2,
            title="Another set-aside ticket.",
        )
    finally:
        conn.close()

    html = later_client.get("/tickets").text
    later_section = section_raw(html, "later")

    for ticket in ("f1-99-later", "f1-98-later"):
        row = later_row(later_section, ticket)
        btn = re.search(
            r'<button[^>]*hx-post="/requests"[^>]*>Queue</button>',
            row["queue"],
            re.S,
        )
        assert btn is not None, f"Queue button for {ticket} not found"
        vals = re.search(r'hx-vals=[\'"]\{([^}]*)\}[\'"]', btn.group(0), re.S)
        assert vals is not None
        parsed = json.loads("{" + vals.group(1) + "}")
        assert parsed["kind"] == "queue"
        assert parsed["subject"] == ticket
        # the answer's place is in this row's own Queue cell, where the button points
        assert f'hx-target="#answer-{ticket}"' in btn.group(0)
        assert f'id="answer-{ticket}"' in row["queue"], f"answer div for {ticket} not in its row"

    # The answer divs are not shared between rows
    answer_ids = re.findall(r'id="answer-([^"]+)"', later_section)
    assert len(answer_ids) == len(set(answer_ids))


def test_later_tickets_panel_absent_when_no_later_tickets(tickets_client):
    html = tickets_client.get("/tickets").text
    assert re.search(r'<details[^>]*\bid="later"', html, re.S) is None


def test_later_tickets_respects_milestone_filter(db_path, later_client):
    from runner.metrics import open_db

    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        # A long milestone key whose short form is "m5"
        m5_long = metrics.upsert_milestone(conn, project, "m5-extra-long-name", title="M5 extra")
        metrics.upsert_ticket(
            conn,
            project,
            "m5-extra-01-later",
            milestone_id=m5_long,
            kind="developer",
            state="later",
            difficulty=2,
            title="An m5 set-aside ticket.",
        )
    finally:
        conn.close()

    # Filter by short key "m5" should match "m5-extra-01-later" (prefix match)
    html = later_client.get("/tickets?milestone=m5").text
    later_section = section_raw(html, "later")
    assert "m5-extra-01-later" in later_section
    assert "f1-99-later" not in later_section


def test_later_tickets_ignore_the_state_filter(later_client):
    html = later_client.get("/tickets?state=done").text
    later_section = section_raw(html, "later")
    assert "f1-99-later" in later_section


def test_non_later_state_filter_does_not_leak_to_later_section(db_path, tickets_client):
    from runner.metrics import open_db

    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-99-later",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=3,
            title="A set-aside ticket.",
        )
    finally:
        conn.close()

    resp = tickets_client.get("/tickets?state=escalated")
    html = resp.text
    later_section = section_raw(html, "later")
    assert "f1-12-escalated" not in later_section


def later_ids(html: str) -> list[str]:
    """Each set-aside ticket's id, in page order."""
    return re.findall(r'<tr[^>]*\bdata-ticket="([^"]+)"', section_raw(html, "later"))


def _list(db_path: Path, keys: list[str]) -> None:
    """The queue's list, as the runner copies it to ``board_order`` (F222 D5)."""
    conn = open_db(db_path)
    try:
        metrics.set_board_order(conn, metrics.upsert_project(conn, PROJECT), keys)
    finally:
        conn.close()


def write_later_priority(conn: sqlite3.Connection) -> None:
    """On top of ``write_fixture``: set-aside tickets with various priorities for priority
    ordering tests.

    - ``f1-99-later`` (developer, f1 milestone, no explicit priority → uses milestone's default 100)
    - ``f1-95-low-priority`` (developer, bugs, explicit ``priority: 5`` in body: only a bug's
      is read, F173)
    - ``f1-97-bug`` (developer, bugs milestone, no explicit priority → bug priority 50)
    - ``f1-98-milestone`` (developer, f2 milestone with priority 10 → uses milestone's priority 10)
    """
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    f2 = metrics.upsert_milestone(conn, project, "f2", title="F2 milestone")
    bugs = metrics.upsert_milestone(conn, project, "bugs", state="building")
    # the queue's list (ADR 45), in the order the old numbers gave: F3 (2), f1-95 (5), F2 and
    # F5 (10), f1-97 (a bug's 50), F1 (100)
    metrics.set_board_order(
        conn, project, ["f3", "f1-95-low-priority", "f2", "f5", "f1-97-bug", "f1"]
    )
    # f1-95-low-priority: explicit priority 5 (goes first)
    metrics.upsert_ticket(
        conn,
        project,
        "f1-95-low-priority",
        milestone_id=bugs,
        kind="developer",
        state="later",
        difficulty=2,
        title="Low priority ticket.",
        body="---\npriority: 5\n---\nGoal: Low priority ticket.",
    )
    # f1-98-milestone: no explicit priority, milestone priority is 10
    metrics.upsert_ticket(
        conn,
        project,
        "f1-98-milestone",
        milestone_id=f2,
        kind="developer",
        state="later",
        difficulty=2,
        title="Milestone priority ticket.",
    )
    # f1-97-bug: bug ticket, no explicit priority → 50
    metrics.upsert_ticket(
        conn,
        project,
        "f1-97-bug",
        milestone_id=bugs,
        kind="developer",
        state="later",
        difficulty=1,
        title="A bug ticket.",
    )
    # f1-99-later: no explicit priority, f1 milestone has no priority → 100
    metrics.upsert_ticket(
        conn,
        project,
        "f1-99-later",
        milestone_id=f1,
        kind="developer",
        state="later",
        difficulty=3,
        title="A set-aside ticket.",
    )


@pytest.fixture
def later_priority_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_later_priority``'s rows."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_later_priority(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_later_tickets_keep_today_s_order_before_the_list(later_priority_client):
    """With no list yet, the order the priorities gave: a bug's own 5, F2's 10, a bug's 50,
    F1's 100 (F222: today's order doesn't change when the list is made)."""
    html = later_priority_client.get("/tickets").text
    assert later_ids(html) == [
        "f1-95-low-priority",
        "f1-98-milestone",
        "f1-97-bug",
        "f1-99-later",
    ]


def test_later_tickets_follow_the_queue_s_list_with_no_priority_column(
    later_priority_client, db_path
):
    """F222 D5, D6: by the list's places, a ticket by its card's, a bug by its own; one it
    doesn't name after; and the Priority column is gone."""
    _list(db_path, ["f1", "f1-97-bug", "f2"])
    html = later_priority_client.get("/tickets").text
    assert later_ids(html) == [
        "f1-99-later",
        "f1-97-bug",
        "f1-98-milestone",
        "f1-95-low-priority",  # unlisted
    ]
    later = section_raw(html, "later")
    assert "Priority" not in later and 'data-col="priority"' not in later


def test_the_tickets_page_shows_no_priority_number(later_client):
    """F222 D6: neither the word nor a ``P<number>`` on ``/tickets``."""
    words = " ".join(re.sub(r"<[^>]+>", " ", later_client.get("/tickets").text).split())
    assert "f1-99-later" in words
    assert "priority" not in words.lower()
    assert not re.search(r"\bP\d+\b", words)


def _board_client(db_path: Path) -> TestClient:
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from tests.factory_dashboard.conftest import write_board

    conn = open_db(db_path)
    try:
        write_board(conn)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def _in_line(html: str) -> str | None:
    found = re.search(r'<p id="in-line"[^>]*>(.*?)</p>', html, re.S)
    return " ".join(found[1].split()) if found else None


def test_a_ready_ticket_says_its_card_s_place_in_line(db_path):
    """F222 D6: above its goal, the card's place in its stage, as the board has it; a bug's
    by its own card. None for a done, running, escalated or set-aside ticket."""
    client = _board_client(db_path)
    _list(db_path, ["bug-02-stale", "f23", "f24"])
    html = client.get("/tickets/f24-03-next").text
    assert _in_line(html) == "In line with F24, #3 in Planted"
    assert html.index('id="in-line"') < html.index('id="result"')
    assert _in_line(client.get("/tickets/f23-01-first").text) == "In line with F23, #2 in Planted"
    assert _in_line(client.get("/tickets/bug-02-stale").text) == "In line, #1 in Planted"
    for other in ("f24-01-merged", "f24-02-working", "bug-04-stuck", "f24-04-later"):
        assert _in_line(client.get(f"/tickets/{other}").text) is None, other


def test_a_ready_ticket_s_place_follows_a_drag(db_path):
    """F222 D6: worked out from the list when the page opens, nothing stored on the ticket."""
    client = _board_client(db_path)
    _list(db_path, ["f23", "f24"])
    assert _in_line(client.get("/tickets/f24-03-next").text) == "In line with F24, #2 in Planted"
    _list(db_path, ["f24", "f23"])
    assert _in_line(client.get("/tickets/f24-03-next").text) == "In line with F24, #1 in Planted"


def test_a_set_aside_ticket_says_it_goes_to_the_end_of_the_line(db_path):
    """F222 D6: no number on a set-aside ticket's page, nor on a queued one's."""
    client = _board_client(db_path)
    _list(db_path, ["f23", "f24"])
    aside = client.get("/tickets/bug-01-duck-count").text
    assert (
        "Queued, it goes to the end of the line; move it on the board once it is there."
        in unescape(section(aside, "aside"))
    )
    for html in (aside, client.get("/tickets/f24-03-next").text):
        text = re.sub(r"<[^>]+>", " ", html)
        assert "priority" not in text.lower()
        assert not re.search(r"\bP\d+\b", text)


def test_parse_ticket_body_extracts_goal_done_when_context():
    from factory_dashboard.tickets import Paragraph, parse_ticket_body

    body = (
        "---\nid: f1-01\npriority: 50\n---\n\n"
        "### Goal\nA goal paragraph.\n\n"
        "### Context\nThe lead's notes.\n\n"
        "### Done when\n- item one\n- item two\n"
    )
    parsed = parse_ticket_body(body)
    assert parsed.goal == [Paragraph(text="A goal paragraph.")]
    assert parsed.context == [Paragraph(text="The lead's notes.")]
    assert parsed.done_when == ["item one", "item two"]


def test_parse_ticket_body_without_front_matter():
    from factory_dashboard.tickets import Paragraph, parse_ticket_body

    body = "### Goal\nA goal.\n\n### Done when\n- done\n"
    parsed = parse_ticket_body(body)
    assert parsed.goal == [Paragraph(text="A goal.")]
    assert parsed.done_when == ["done"]


def test_parse_ticket_body_without_known_headings():
    from factory_dashboard.tickets import Paragraph, parse_ticket_body

    body = "### Context\nJust context.\n"
    parsed = parse_ticket_body(body)
    assert parsed.goal is None
    assert parsed.done_when is None
    assert parsed.context == [Paragraph(text="Just context.")]


def test_context_with_intro_bullets_and_paragraph_becomes_three_blocks():
    """Context of "Intro line.\n- first\n- second\n\nLast paragraph."
    shows as a paragraph, a list of two items and a paragraph."""
    from factory_dashboard.tickets import ListBlock, Paragraph, parse_ticket_body

    body = (
        "### Goal\nA goal.\n\n"
        "### Context\nIntro line.\n- first\n- second\n\nLast paragraph.\n\n"
        "### Done when\n- done\n"
    )
    parsed = parse_ticket_body(body)
    assert parsed.context == [
        Paragraph(text="Intro line."),
        ListBlock(items=["first", "second"]),
        Paragraph(text="Last paragraph."),
    ]


def test_goal_with_two_paragraphs_shows_as_two_blocks():
    """A Goal of two paragraphs shows as two paragraph blocks."""
    from factory_dashboard.tickets import Paragraph, parse_ticket_body

    body = "### Goal\nFirst paragraph.\n\nSecond paragraph.\n\n### Done when\n- done\n"
    parsed = parse_ticket_body(body)
    assert parsed.goal == [
        Paragraph(text="First paragraph."),
        Paragraph(text="Second paragraph."),
    ]


def test_bullet_wrapped_over_two_lines_is_one_list_item():
    """A bullet wrapped over two lines is one list item holding both lines."""
    from factory_dashboard.tickets import ListBlock, parse_ticket_body

    body = (
        "### Goal\nA goal.\n\n"
        "### Context\n- a bullet that wraps\n  over two lines\n\n"
        "### Done when\n- done\n"
    )
    parsed = parse_ticket_body(body)
    assert parsed.context == [
        ListBlock(items=["a bullet that wraps over two lines"]),
    ]


def test_a_later_ticket_page_shows_set_aside_panel(later_client):
    """D2: a ticket in state `later` starts with a Set aside panel and a Queue it button."""
    html = later_client.get("/tickets/f1-99-later").text
    assert re.search(r'<section[^>]*\bid="aside"', html, re.S)
    assert "This ticket won't run until you queue it, or you remove it." in html
    assert re.search(r'<button[^>]*class="[^"]*go[^"]*"[^>]*>Queue it</button>', html, re.S)


def test_the_queue_it_button_targets_a_place_on_the_page(later_client):
    """htmx sends nothing when hx-target matches no element (review f159 F1)."""
    html = later_client.get("/tickets/f1-99-later").text
    button = re.search(r'<button[^>]*id="queue"[^>]*>', html, re.S)
    assert button
    target = re.search(r'hx-target="#([^"]+)"', button.group(0))
    assert target
    assert f'id="{target.group(1)}"' in html
    assert "classList.add('sent')" in unescape(button.group(0))  # on its way at once


def test_a_later_ticket_page_state_pill_says_set_aside(later_client):
    """`later` reads "set aside" in the Result section's State pill."""
    html = later_client.get("/tickets/f1-99-later").text
    result = section(html, "result")
    assert "set aside" in result


def test_a_set_aside_ticket_page_shows_parsed_body_as_text(db_path, later_client):
    """D3: Goal as a paragraph, Done when as a list, Context folded; no front-matter line."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-96-parsed",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=2,
            title="Parsed body ticket.",
            body=(
                "---\nid: f1-96-parsed\n---\n\n"
                "### Goal\nA parsed goal.\n\n"
                "### Done when\n- item one\n- item two\n"
            ),
        )
    finally:
        conn.close()

    html = later_client.get("/tickets/f1-96-parsed").text
    # Check the goal section exists and has parsed content
    goal_section = section_raw(html, "goal")
    assert "A parsed goal." in goal_section
    assert "item one" in goal_section
    assert "item two" in goal_section
    # No front matter
    assert "id: f1-96-parsed" not in goal_section
    assert "---" not in goal_section
    # Should use readable panel (parsed body), not raw pre
    assert "<ul>" in goal_section
    assert "<li>" in goal_section


def test_done_when_with_wrapped_bullet_shows_full_text_on_page(db_path, later_client):
    """A bullet in "Done when" that wraps over two lines shows the full text on the ticket page."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-93-wrap",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=2,
            title="Wrapped bullet ticket.",
            body=(
                "---\nid: f1-93-wrap\n---\n\n"
                "### Goal\nA goal.\n\n"
                "### Done when\n- a bullet that wraps\n  over two lines\n- second\n"
            ),
        )
    finally:
        conn.close()

    html = later_client.get("/tickets/f1-93-wrap").text
    goal_section = section_raw(html, "goal")
    assert "a bullet that wraps over two lines" in goal_section
    assert "second" in goal_section


def test_a_non_later_ticket_has_no_set_aside_panel(tickets_client):
    """A ticket in any other state has no set-aside panel."""
    html = tickets_client.get("/tickets/f1-10-ticket-a").text
    assert re.search(r'<section[^>]*\bid="aside"', html, re.S) is None


def test_a_ticket_with_parsed_body_folds_context(db_path, later_client):
    """Context shows inside a closed <details> element."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-95-context",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=2,
            title="Context ticket.",
            body=(
                "---\nid: f1-95-context\n---\n\n"
                "### Goal\nA goal.\n\n"
                "### Context\nThe lead's notes for the agent.\n\n"
                "### Done when\n- done\n"
            ),
        )
    finally:
        conn.close()

    html = later_client.get("/tickets/f1-95-context").text
    goal_section = section_raw(html, "goal")
    assert "<details>" in goal_section
    assert "<summary>" in goal_section
    assert "The lead's notes for the agent." in goal_section


def test_later_ticket_page_on_its_way_message(db_path, later_client):
    """With an open queue request for the ticket, the panel shows on its way and no button."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-94-later",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=2,
            title="On its way ticket.",
        )
        # Add an open queue request for this ticket
        from tests.factory_dashboard.conftest import _at

        metrics.add_request(conn, project, "queue", "f1-94-later", "", _at(timedelta(minutes=5)))
    finally:
        conn.close()

    html = later_client.get("/tickets/f1-94-later").text
    # The panel should be marked as "sent"
    aside_match = re.search(r'<section[^>]*\bid="aside"[^>]*class="([^"]*)"', html, re.S)
    assert aside_match, "no aside section"
    assert "sent" in aside_match.group(1)
    # No Queue it button
    assert re.search(r'<button[^>]*class="go"', html, re.S) is None
    # On its way message
    assert "on its way" in html.lower()


# --- Blocked ticket page (f170-04) -------------------------------------------


def test_blocked_ticket_page_shows_blocked_panel_with_approve(db_path, serve):
    """A blocked ticket page with a lead reply and replan: shows a Blocked panel with
    the runner's reason, first point, replan title, an Approve button posting approve_plan
    with the card's key, and links to /planning/f21 and /milestones/f21-lead-briefs."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(
            conn,
            project,
            "f21-lead-briefs",
            title="The lead's briefs",
            status="ripe",
            started=_at(timedelta(days=-10)),
            ended=_at(timedelta(days=-2)),
        )
        metrics.upsert_ticket(conn, project, "f21-03-trim-owner", milestone_id=m_id, state="ripe")
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f21-03-trim-owner",
            text="f21-03-trim-owner blocked: the lead ticket changed nothing",
            created=_at(timedelta(hours=4)),
        )
        thread = metrics.planner_thread(conn, project, "f21", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(
            conn,
            thread,
            "runner",
            _at(timedelta(minutes=5)),
            "f21-03-trim-owner blocked: the lead ticket changed nothing."
            " Its work is on task/f21-01.",
        )
        # Lead reply must be after the runner's message
        metrics.add_planner_message(
            conn,
            thread,
            "lead",
            _at(timedelta(minutes=1)),
            "Looking at it.",
            points=[
                {
                    "n": 1,
                    "title": "What went wrong: owner.md has grown past the ticket's target",
                    "text": "The file grew.",
                }
            ],
            proposals=[
                {
                    "id": "replan",
                    "kind": "replan",
                    "title": "Set aside f21-03, trim owner.md",
                    "key_points": [{"n": 1, "title": "A"}, {"n": 2, "title": "B"}],
                }
            ],
        )
    finally:
        conn.close()

    client = serve()
    html = client.get("/tickets/f21-03-trim-owner").text
    text = unescape(section(html, "blocked"))
    raw = unescape(section_raw(html, "blocked"))
    assert text.startswith("Blocked .softfield/tasks/blocked/ The lead ticket changed nothing. It")
    assert "waits on" not in text.split("It won't run", 1)[0]
    assert "What went wrong: owner.md has grown past the ticket's target" in text
    assert "Set aside f21-03, trim owner.md" in text
    assert "Nothing waits behind it" not in text
    assert "the lead's fix then still waits on F21's thread" in text
    approve_btn = re.search(
        r'<button[^>]*id="approve-f21-03-trim-owner"[^>]*hx-vals=\'([^\']*)\'[^>]*>([^<]*)<',
        section_raw(html, "blocked"),
    )
    assert approve_btn
    assert unescape(approve_btn[2]) == "Approve the lead's fix"
    vals = json.loads(approve_btn[1])
    assert vals["kind"] == "approve_plan"
    assert vals["subject"] == "f21"
    assert '<a href="/planning/f21?' in raw
    assert "Read the fix on F21's thread ›" in text
    assert '<a href="/milestones/f21-lead-briefs?' in raw
    assert "F21's card ›" in text
    # a press shows the panel on its way at once
    assert raw.count("classList.add('sent')") == 3
    assert "On its way · at the runner's next pick" in text


def test_blocked_ticket_page_shows_on_its_way_with_an_open_answer(db_path, serve):
    """An answer the runner hasn't picked up yet: the page drawn again still shows it sent."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(conn, project, "f21-lead-briefs", title="The lead's briefs")
        metrics.upsert_ticket(conn, project, "f21-03-trim-owner", milestone_id=m_id, state="ripe")
        metrics.upsert_ticket(conn, project, "f21-04-other", milestone_id=m_id, state="ripe")
        for ticket in ("f21-03-trim-owner", "f21-04-other"):
            metrics.upsert_owner_item(
                conn,
                project,
                "blocked",
                ticket,
                text=f"{ticket} blocked: the lead ticket changed nothing",
                created=_at(timedelta(hours=4)),
            )
        metrics.add_request(
            conn, project, "set_aside", "f21-03-trim-owner", "", _at(timedelta(minutes=5))
        )
    finally:
        conn.close()

    client = serve()

    def panel_class(ticket: str) -> str:
        page = client.get(f"/tickets/{ticket}").text
        match = re.search(r'<section id="blocked" class="([^"]*)"', page)
        assert match
        return match[1]

    assert "sent" in panel_class("f21-03-trim-owner").split()
    assert "sent" not in panel_class("f21-04-other").split()


def test_blocked_ticket_page_no_lead_reply_shows_reading(db_path, serve):
    """A blocked ticket page with no lead reply yet: the panel says the lead is reading
    the work and its logs, with Try again as it is and Set aside only."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(
            conn,
            project,
            "f21-lead-briefs",
            title="The lead's briefs",
            status="ripe",
            started=_at(timedelta(days=-10)),
            ended=_at(timedelta(days=-2)),
        )
        metrics.upsert_ticket(conn, project, "f21-03-trim-owner", milestone_id=m_id, state="ripe")
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f21-03-trim-owner",
            text="f21-03-trim-owner blocked: the lead ticket changed nothing",
            created=_at(timedelta(hours=4)),
        )
        thread = metrics.planner_thread(conn, project, "f21", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(
            conn,
            thread,
            "runner",
            _at(timedelta(minutes=5)),
            "f21-03-trim-owner blocked: the lead ticket changed nothing."
            " Its work is on task/f21-01.",
        )
    finally:
        conn.close()

    client = serve()
    html = client.get("/tickets/f21-03-trim-owner").text
    text = unescape(section(html, "blocked"))
    assert "The lead ticket changed nothing." in text
    assert "The lead is reading the work and its logs" in text
    assert "Try again as it is" in text
    assert "Set aside" in text
    assert "Approve the lead's fix" not in text
    assert "the lead's fix then still waits" not in text
    assert "Read the fix" not in text
    assert 'id="approve-' not in section_raw(html, "blocked")


def test_blocked_ticket_page_lead_reply_with_no_points_says_the_fix_waits(db_path, serve):
    """A lead reply with no points or replan isn't "still reading": the panel says where it is."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(conn, project, "f21-lead-briefs", title="The lead's briefs")
        metrics.upsert_ticket(conn, project, "f21-03-trim-owner", milestone_id=m_id, state="ripe")
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f21-03-trim-owner",
            text="f21-03-trim-owner blocked: the lead ticket changed nothing",
            created=_at(timedelta(hours=4)),
        )
        thread = metrics.planner_thread(conn, project, "f21", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(
            conn,
            thread,
            "runner",
            _at(timedelta(minutes=5)),
            "f21-03-trim-owner blocked: the lead ticket changed nothing.",
        )
        metrics.add_planner_message(conn, thread, "lead", _at(timedelta(minutes=1)), "Looking.")
    finally:
        conn.close()

    text = unescape(section(serve().get("/tickets/f21-03-trim-owner").text, "blocked"))
    assert "The lead's fix waits on F21's thread." in text
    assert "Read the fix on F21's thread ›" in text
    assert "The lead is reading" not in text


def test_resolved_blocked_ticket_has_no_blocked_panel(db_path, serve):
    """Once the blocked item is resolved, the page has no Blocked panel."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(
            conn,
            project,
            "f21-lead-briefs",
            title="The lead's briefs",
            status="ripe",
            started=_at(timedelta(days=-10)),
            ended=_at(timedelta(days=-2)),
        )
        metrics.upsert_ticket(conn, project, "f21-03-trim-owner", milestone_id=m_id, state="ripe")
        item_id = metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f21-03-trim-owner",
            text="f21-03-trim-owner blocked: the lead ticket changed nothing",
            created=_at(timedelta(hours=4)),
        )
        metrics.resolve_owner_item(conn, item_id, _at(timedelta(hours=1)))
    finally:
        conn.close()

    client = serve()
    html = client.get("/tickets/f21-03-trim-owner").text
    assert 'id="blocked"' not in html
    assert "changed nothing" not in html


@pytest.mark.parametrize("in_bugs", [True, False])
def test_blocked_bug_ticket_page_has_no_card_links(db_path, serve, in_bugs):
    """A blocked bug ticket's page: Try again and Set aside, no card links, with its milestone
    the ``bugs`` row or none."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(conn, project, "bugs") if in_bugs else None
        metrics.upsert_ticket(conn, project, "bug-90-broken", milestone_id=m_id, state="blocked")
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "bug-90-broken",
            text="bug-90-broken blocked: waiting on f12-03",
            created=_at(timedelta(hours=4)),
        )
    finally:
        conn.close()

    client = serve()
    html = client.get("/tickets/bug-90-broken").text
    text = unescape(section(html, "blocked"))
    raw = section_raw(html, "blocked")
    assert "Waiting on f12-03." in text
    assert re.search(r'id="try-again-bug-90-broken"[^>]*>Try again<', raw, re.S)
    assert re.search(r'id="set-aside-bug-90-broken"[^>]*>Set aside<', raw, re.S)
    assert 'id="approve-' not in raw
    assert "as it is" not in text
    assert "The lead's fix" not in text
    assert "/planning/" not in raw
    assert "/milestones/" not in raw
    crumbs = re.search(r'<nav[^>]*class="crumbs".*?</nav>', html, re.S)
    assert crumbs
    assert "/milestones/" not in crumbs[0]


def test_ticket_page_first_crumb_names_card_and_links_to_milestones(db_path, serve):
    """Every ticket page's first crumb names its card and links to /milestones/<full key>."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(
            conn,
            project,
            "f21-lead-briefs",
            title="the lead's briefs",  # as the card's heading has it: its first letter is raised
            status="ripe",
            started=_at(timedelta(days=-10)),
            ended=_at(timedelta(days=-2)),
        )
        metrics.upsert_ticket(conn, project, "f21-03-trim-owner", milestone_id=m_id, state="ripe")
    finally:
        conn.close()

    client = serve()
    html = client.get("/tickets/f21-03-trim-owner").text
    assert re.search(
        r'<a href="/milestones/f21-lead-briefs\?[^"]*">F21, The lead&#39;s briefs</a>', html
    )
    assert 'id="blocked"' not in html


def test_ticket_page_first_crumb_of_a_card_with_no_title(db_path, serve):
    """A card with no title in the database: the crumb is its short key, still to its page."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(conn, project, "f99-untitled")
        metrics.upsert_ticket(conn, project, "f99-01-a", milestone_id=m_id, state="ready")
    finally:
        conn.close()

    html = serve().get("/tickets/f99-01-a").text
    assert re.search(r'<a href="/milestones/f99-untitled\?[^"]*">F99</a>', html)


def test_ticket_page_goal_with_inline_code_shows_code_tag(db_path, later_client):
    """A ticket page whose Goal holds `` `inline_html` `` shows <code>inline_html</code>."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-97-code",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=2,
            title="Inline code ticket.",
            body=(
                "---\nid: f1-97-code\n---\n\n"
                "### Goal\nUse `run_order` and **bold** for the brief.\n\n"
                "### Done when\n- `inline_html` shows `<code>inline_html</code>`\n"
                "- **bold** renders as strong\n"
            ),
        )
    finally:
        conn.close()

    html = later_client.get("/tickets/f1-97-code").text
    goal_section = section_raw(html, "goal")
    assert "<code>run_order</code>" in goal_section
    assert "<strong>bold</strong>" in goal_section
    assert "<code>inline_html</code>" in goal_section


def test_ticket_page_goal_with_link_shows_anchor_tag(db_path, later_client):
    """A ticket page whose Goal holds a http link renders it as an <a> tag."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-98-link",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=2,
            title="Link ticket.",
            body=(
                "---\nid: f1-98-link\n---\n\n"
                "### Goal\nSee [the spec](https://example.com/spec) for details.\n\n"
                "### Done when\n- It works\n"
            ),
        )
    finally:
        conn.close()

    html = later_client.get("/tickets/f1-98-link").text
    goal_section = section_raw(html, "goal")
    assert 'href="https://example.com/spec"' in goal_section
    assert "the spec" in goal_section


def test_ticket_page_context_renders_markdown(db_path, later_client):
    """A ticket page's Context section renders inline Markdown: backticks and bold."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-99-context-md",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=2,
            title="Context markdown ticket.",
            body=(
                "---\nid: f1-99-context-md\n---\n\n"
                "### Goal\nA goal.\n\n"
                "### Context\nUse `run_order` and **bold** text.\n\n"
                "### Done when\n- done\n"
            ),
        )
    finally:
        conn.close()

    html = later_client.get("/tickets/f1-99-context-md").text
    goal_section = section_raw(html, "goal")
    # Context is inside a <details> element
    assert "<details>" in goal_section
    assert "<summary>" in goal_section
    # Markdown in Context renders
    assert "<code>run_order</code>" in goal_section
    assert "<strong>bold</strong>" in goal_section


def test_ticket_body_fallback_shows_raw_when_no_parsed_body(tickets_client):
    """A ticket with no ### headings falls back to the raw body in a <pre> block."""
    html = tickets_client.get("/tickets/f1-10-ticket-a").text
    # No parsed body: the raw body shows in a <pre>
    goal_section = section_raw(html, "goal")
    assert "<pre" in goal_section
    # The raw body text is present
    assert "Goal: A ticket." in goal_section
    assert "Done when: it passes." in goal_section
    # No parsed structure in the goal section
    assert "<ul>" not in goal_section
    assert "<li>" not in goal_section


def _changed_nothing(
    db_path: Path, words: str, ticket: str = "f9-01-x", card: str | None = "f9-lead-briefs"
) -> None:
    """``ticket`` of ``card`` blocked because its job changed nothing, with the job's last
    ``words`` as the runner stores them: the item's second line, or none."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(conn, project, card) if card else None
        metrics.upsert_ticket(conn, project, ticket, milestone_id=m_id, state="blocked")
        text = blocked_text(ticket, "the lead ticket changed nothing", 0, words)
        created = _at(timedelta(hours=4))
        metrics.upsert_owner_item(conn, project, "blocked", ticket, text=text, created=created)
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("ticket", "card"),
    [("f9-01-x", "f9-lead-briefs"), ("bug-90-broken", "bugs"), ("bug-90-broken", None)],
)
def test_a_blocked_tickets_page_shows_what_the_job_said(db_path, serve, ticket, card):
    """Under the reason, once and as typed; a bug ticket, which has no card, shows it too."""
    _changed_nothing(db_path, "No <b>hook</b> to call.", ticket, card)
    raw = section_raw(serve().get(f"/tickets/{ticket}").text, "blocked")
    reason, plate = raw.split('class="job-said"')
    assert "The lead ticket changed nothing." in reason
    assert "The job said" in plate
    assert raw.count("No &lt;b&gt;hook&lt;/b&gt; to call.") == 1


def test_a_blocked_ticket_whose_job_said_nothing_has_no_plate(db_path, serve):
    _changed_nothing(db_path, "")
    raw = section_raw(serve().get("/tickets/f9-01-x").text, "blocked")
    assert "The lead ticket changed nothing." in raw
    assert "job-said" not in raw


def test_a_long_word_of_the_job_wraps_on_a_phone(page, db_path, serve):
    _changed_nothing(db_path, "x" * 200)
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, serve(), "/tickets/f9-01-x")
    assert page.locator(".job-said p").evaluate("p => p.scrollWidth <= p.clientWidth")
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390


def test_the_tickets_page_has_a_page_plate(tickets_client):
    """The Tickets page opens with a page plate carrying the ticket count."""
    html = tickets_client.get("/tickets").text
    assert 'class="page-plate"' in html
    assert "<h1>Tickets</h1>" in html


def test_the_page_plate_shows_later_count_when_there_are_any(later_client):
    """The page plate carries the set-aside count when there are set-aside tickets."""
    html = later_client.get("/tickets").text
    plate_match = re.search(r'<div class="page-plate">(.*?)</div>', html, re.S)
    assert plate_match
    plate_text = re.sub(r"<[^>]+>", " ", plate_match.group(1))
    assert "2" in plate_text
    assert "set aside" in plate_text


def test_the_tickets_page_has_state_as_select(tickets_client):
    """State is a select list with "any" first, options from the project's tickets, and the
    chosen state remains selected."""
    html = tickets_client.get("/tickets").text
    assert '<select name="state">' in html
    # "any" is the first option
    select_match = re.search(r'<select[^>]*name="state"[^>]*>(.*?)</select>', html, re.S)
    assert select_match
    options = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>(.*?)</option>', select_match.group(1))
    # "any" is first
    assert options[0] == ("", "any")
    # All states from the project's tickets are present
    states = [o[0] for o in options if o[0]]
    assert "done" in states
    assert "escalated" in states
    assert "running" in states
    assert "ready" in states
    # When no filter, no option has selected (implicit "any")
    assert "selected" not in select_match.group(1)
    # When a state filter is applied, that state is selected
    resp = tickets_client.get("/tickets?state=done")
    html = resp.text
    assert 'value="done" selected' in html
    # The chosen state remains in the options
    assert 'value="done"' in html


def test_the_tickets_page_has_card_column_with_milestone_links(tickets_client):
    """The Card column shows the milestone short key (upper case) linked to the filtered list,
    or "–" for tickets with no card, or "bug" for bug tickets."""
    html = tickets_client.get("/tickets").text
    # The Card cell for f1 milestones shows "F1" (upper case short key) with the exact link
    f1_card = re.search(
        r'<td[^>]*>\s*<a href="/tickets\?project=coucou&amp;milestone=f1"[^>]*>F1</a>\s*</td>',
        html,
        re.S,
    )
    assert f1_card, "Card cell for f1 milestones not found"
    # A bug ticket shows "bug" in the Card column
    bug_cell = re.search(
        r"<td[^>]*>\s*bug\s*</td>",
        html,
        re.S,
    )
    assert bug_cell, '"bug" not found in Card column for bug ticket'
    # A ticket without a milestone shows "–" in the Card column
    assert re.search(r"<td[^>]*>\s*–\s*</td>", html, re.S), '"–" not found in Card column'


def test_the_later_fold_is_closed_when_opened(later_client):
    """The Set aside fold is closed by default: the <details> element has no open attribute."""
    html = later_client.get("/tickets").text
    details_match = re.search(r'<details[^>]*\bid="later"[^>]*>', html, re.S)
    assert details_match, "no details element with id='later'"
    assert "open" not in details_match.group(0).lower()


def test_the_later_fold_shows_when_there_are_set_aside(later_client):
    """The Set aside fold is present when there are set-aside tickets."""
    html = later_client.get("/tickets").text
    assert re.search(r'<details[^>]*\bid="later"', html, re.S)
    later_content = section_raw(html, "later")
    assert "f1-99-later" in later_content
    assert "f1-97-later" in later_content


def test_later_tickets_milestone_filter_matches_short_key(db_path, later_client):
    """list_later_tickets milestone filtering matches short keys like m4,
    not just exact long keys. Uses a long milestone key to distinguish."""
    from runner.metrics import open_db

    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        # A long milestone key whose short form is "m4"
        m4_long = metrics.upsert_milestone(conn, project, "m4-extra-long-name", title="M4 extra")
        metrics.upsert_ticket(
            conn,
            project,
            "m4-extra-01-later",
            milestone_id=m4_long,
            kind="developer",
            state="later",
            difficulty=2,
            title="An m4 set-aside ticket.",
        )
    finally:
        conn.close()

    # Filter by short key "m4" should match "m4-extra-01-later" (prefix match)
    html = later_client.get("/tickets?milestone=m4").text
    later_section = section_raw(html, "later")
    assert "m4-extra-01-later" in later_section


def test_ticket_states_filters_by_project(db_path, tickets_client):
    """ticket_states returns states only for the page's project, not globally."""
    from runner.metrics import open_db

    conn = open_db(db_path)
    try:
        # Add a ticket with a unique state in a different project
        other = metrics.upsert_project(conn, OTHER)
        m1 = metrics.upsert_milestone(conn, other, "m1")
        metrics.upsert_ticket(
            conn,
            other,
            "m1-01-frozen",
            milestone_id=m1,
            kind="developer",
            state="frozen",
            difficulty=1,
            title="A frozen ticket.",
        )
        # Add a ticket with state "later" to the current project
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(
            conn,
            project,
            "f1-99-later-test",
            milestone_id=f1,
            kind="developer",
            state="later",
            difficulty=1,
            title="A later ticket.",
        )
    finally:
        conn.close()

    html = tickets_client.get("/tickets").text
    # "frozen" is a state from another project; it should not appear in the state filter
    assert "frozen" not in html
    # The state filter should include "later" from this project
    assert "later" in html


def test_tickets_page_header_says_difficulty_not_diff(tickets_client):
    """The tickets table header says 'Difficulty', not 'Diff'."""
    html = tickets_client.get("/tickets").text
    assert "Difficulty" in html
    assert '<th class="num">Diff</th>' not in html
    assert "<th>Diff</th>" not in html


def test_main_table_has_the_expected_headings(tickets_client):
    """The main table header has exactly: Ticket, Card, Kind, Difficulty, State, Attempts,
    Last worked, Merged by, Lines."""
    html = tickets_client.get("/tickets").text
    thead = re.search(r"<thead><tr>(.*?)</tr></thead>", html, re.S)
    assert thead, "no <thead> in the tickets table"
    ths = re.findall(r"<th[^>]*>(.*?)</th>", thead.group(1), re.S)
    ths = [t.strip() for t in ths]
    assert ths == [
        "Ticket",
        "Card",
        "Kind",
        "Difficulty",
        "State",
        "Attempts",
        "Last worked",
        "Merged by",
        "Lines",
    ]


def list_cells(html: str, ticket: str) -> tuple[str, str]:
    """The Card and Kind cells of ``ticket``'s row in the main list, as raw HTML."""
    for row in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        if f'href="/tickets/{ticket}?' in row:
            cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
            return cells[1].strip(), cells[2].strip()
    raise AssertionError(f"no row for {ticket}")


def test_card_column_names_a_card_by_its_short_key(db_path, tickets_client):
    key = "f314-if-copilot-has-pacing-logic-it"
    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        card = metrics.upsert_milestone(conn, project, key)
        metrics.upsert_ticket(conn, project, "f314-04-says-why", milestone_id=card, state="ready")
        metrics.upsert_ticket(conn, project, "loose-01-no-card", state="ready")
    finally:
        conn.close()

    html = tickets_client.get("/tickets").text
    cell, _ = list_cells(html, "f314-04-says-why")
    link = re.fullmatch(r'<a href="([^"]*)">([^<]*)</a>', cell)
    assert link, cell
    assert unescape(link[1]) == f"/tickets?project={PROJECT}&milestone={key}"
    assert link[2] == "F314"
    followed = tickets_client.get(unescape(link[1])).text  # only that card's tickets
    assert set(re.findall(r'href="/tickets/([^"?]+)', followed)) == {"f314-04-says-why"}
    assert list_cells(html, "loose-01-no-card")[0] == "–"


@pytest.mark.parametrize(("kind", "shown"), [(None, "–"), ("lead", "lead")])
def test_a_bug_row_says_bug_in_the_card_column(db_path, tickets_client, kind, shown):
    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        bugs = metrics.upsert_milestone(conn, project, "bugs")
        metrics.upsert_ticket(
            conn, project, "bug-99-test", milestone_id=bugs, kind=kind, state="ready"
        )
    finally:
        conn.close()

    html = tickets_client.get("/tickets").text
    assert list_cells(html, "bug-99-test") == ("bug", shown)


# --- F231 D3: Remove beside Queue it on a set-aside ticket's page -------------


def _posted(button: str) -> dict[str, str]:
    """The request a button posts, its ``hx-vals`` parsed as JSON."""
    vals = re.search(r'hx-vals=[\'"]\{([^}]*)\}[\'"]', button, re.S)
    assert vals, "no hx-vals on the button"
    posted: dict[str, str] = json.loads("{" + vals.group(1) + "}")
    return posted


def test_a_set_aside_ticket_page_has_remove_beside_queue_it(later_client):
    """F231 D3: Remove sits beside Queue it, folded behind one more press; the fold asks
    once more, and its second Remove posts drop_ticket for the ticket."""
    html = later_client.get("/tickets/f1-99-later").text
    # Queue it is still there, and Remove beside it
    assert re.search(r'<button[^>]*id="queue"[^>]*>Queue it</button>', html, re.S)
    # the fold: closed by default, its summary the first Remove
    fold = re.search(r'<details[^>]*class="remove"[^>]*>', html)
    assert fold, "no Remove fold"
    assert "open" not in fold.group(0)
    assert re.search(r"<summary[^>]*>Remove</summary>", html)
    # the question, as the mock-up asks it
    assert "Remove f1-99? It leaves the board and won't run." in section(html, "aside")
    # the second Remove posts drop_ticket with the ticket's id as subject
    btn = re.search(r'<button[^>]*id="remove-ticket"[^>]*>', html)
    assert btn, "no second Remove button"
    assert _posted(btn.group(0)) == {
        "kind": "drop_ticket",
        "project": PROJECT,
        "subject": "f1-99-later",
    }


def test_an_open_drop_ticket_shows_removing_on_its_way_and_no_buttons(db_path, later_client):
    """With an open drop_ticket for the ticket, the page shows Removing · on its way and
    neither button."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn, project, "drop_ticket", "f1-99-later", "", _at(timedelta(minutes=5))
        )
    finally:
        conn.close()

    html = later_client.get("/tickets/f1-99-later").text
    aside_match = re.search(r'<section[^>]*\bid="aside"[^>]*class="([^"]*)"', html, re.S)
    assert aside_match, "no aside section"
    assert "sent" in aside_match.group(1)
    raw = section_raw(html, "aside")
    # the plate says Removing, and neither button is there
    assert "Removing · on its way · at the runner's next pick" in section(html, "aside")
    assert re.search(r">Queue it</button>", raw) is None
    assert re.search(r">Remove</button>", raw) is None
    assert '<details class="remove"' not in raw


def test_ready_blocked_done_ticket_pages_have_no_remove(db_path, serve):
    """A ready, blocked or done ticket's page has no Remove: only a set-aside ticket's."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(conn, project, "f1-90-ready", milestone_id=f1, state="ready")
        metrics.upsert_ticket(conn, project, "f1-91-blocked", milestone_id=f1, state="blocked")
        metrics.upsert_ticket(conn, project, "f1-92-done", milestone_id=f1, state="done")
    finally:
        conn.close()

    client = serve()
    for ticket in ("f1-90-ready", "f1-91-blocked", "f1-92-done"):
        html = client.get(f"/tickets/{ticket}").text
        assert re.search(r'<details[^>]*class="remove"', html) is None, ticket
        assert re.search(r">Remove</button>", html) is None, ticket


def test_remove_fold_asks_once_then_shows_removing_at_once(page, later_client):
    """F231 D3: the fold asks once more; the press turns the plate to Removing at once."""
    from playwright.sync_api import expect

    open_page(page, later_client, "/tickets/f1-99-later")
    # the fold is closed: the question is not drawn
    expect(page.locator("#aside .confirm")).to_be_hidden()
    # the first press opens it
    page.locator("#aside details.remove > summary").click()
    expect(page.locator("#aside .confirm")).to_be_visible()
    expect(page.locator("#aside .confirm span")).to_have_text(
        "Remove f1-99? It leaves the board and won't run."
    )
    # the second press: the plate shows Removing at once, the buttons go
    page.locator("#remove-ticket").click()
    expect(page.locator("#aside .way")).to_have_text(
        "Removing · on its way · at the runner's next pick"
    )
    expect(page.locator("#aside .buttons")).to_be_hidden()


@pytest.mark.parametrize("width", [390, 1440])
def test_the_remove_fold_opens_under_both_buttons(page, later_client, width):
    """The first press moves neither button; its question takes a row of its own, as the
    mock-up draws it."""
    page.set_viewport_size({"width": width, "height": 844})
    open_page(page, later_client, "/tickets/f1-99-later")
    queue, remove = page.locator("#queue"), page.locator("#aside details.remove > summary")
    before = (queue.bounding_box(), remove.bounding_box())
    assert before[0]["y"] == before[1]["y"]
    remove.click()
    assert (queue.bounding_box(), remove.bounding_box()) == before
    asks, row = (page.locator(f"#aside {at}").bounding_box() for at in (".confirm", ".buttons"))
    assert (asks["x"], asks["width"]) == (row["x"], row["width"])
    assert asks["y"] >= before[0]["y"] + before[0]["height"]


@pytest.mark.parametrize(
    ("button", "way"),
    [
        ("#queue", "Queue it · on its way · at the runner's next pick"),
        ("#remove-ticket", "Removing · on its way · at the runner's next pick"),
    ],
)
def test_a_press_that_never_arrives_gives_the_buttons_back(page, later_client, button, way):
    """A Remove or a Queue it the dashboard never answered isn't on its way: the plate goes,
    the page says so, and either button can be pressed again."""
    from playwright.sync_api import expect

    open_page(page, later_client, "/tickets/f1-99-later")
    page.route("**/requests", lambda route: route.abort())
    page.locator("#aside details.remove > summary").click()
    page.locator("#remove-ticket").click()
    expect(page.locator("#ticket-aside-status")).to_have_text(
        "Didn't hear back from the factory: press again."
    )
    expect(page.locator("#aside .way")).to_be_hidden()
    expect(page.locator("#remove-ticket")).to_be_enabled()
    page.unroute("**/requests")
    page.locator(button).click()
    expect(page.locator("#aside .way")).to_have_text(way)
    expect(page.locator("#aside .way")).to_be_visible()
    expect(page.locator("#ticket-aside-status")).not_to_contain_text("press again")
