import html
import json
import re
import sqlite3
from datetime import timedelta
from html import unescape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.app import create_app
from runner import metrics
from runner.dispatch import FactoryPlan, PlanLine
from tests.factory_dashboard.conftest import (
    LOCAL,
    MACHINE,
    NOW,
    OPUS,
    OTHER,
    PROJECT,
    _at,
    _job,
    dropped_looks,
    open_page,
)
from tests.factory_dashboard.test_milestones import _list, _say_planted_to_build
from tests.factory_dashboard.test_sheet import _make_milestone_with_what_next, _make_plant_request
from tests.layout import DISPLAY, PHONE, layout_problems


def _say_hand_approved(conn, project, card: str = "f1"):
    """Add a lead approval to a card's thread without a runner BUILT line."""
    thread = metrics.planner_thread(conn, project, card, NOW.isoformat())
    metrics.add_planner_message(conn, thread["id"], "lead", NOW.isoformat(), "Approved.")
    conn.commit()


def section(html_content: str, name: str) -> str:
    """The text of the page's ``<section id="name">``, or its fold (``<details>``, F216 D8),
    tags stripped and unescaped."""
    match = re.search(rf'<(section|details)[^>]*\bid="{name}"[^>]*>(.*?)</\1>', html_content, re.S)
    assert match, f"no section {name}"
    return html.unescape(" ".join(re.sub(r"<[^>]+>", " ", match.group(2)).split()))


def write_milestone_detail(conn: sqlite3.Connection) -> None:
    """On top of ``write_fixture``: F1 with a sign-off (outcome, done_when,
    signoff sections) for the milestone detail page tests."""
    project = metrics.upsert_project(conn, PROJECT)
    metrics.upsert_milestone(
        conn,
        project,
        "f1",
        status="done",
        outcome="The factory now measures itself end-to-end.",
        done_when=(
            "- All tickets in `.softfield/tasks/done/`, `check-all` passes on `main`,\n"
            "- `backfill` run twice gives identical row counts."
        ),
        signoff={
            "changed": "- A metrics database that every run writes.\n"
            "- The local dashboard at `127.0.0.1`.",
            "how_to_test": "- Run `softfield milestone f1`.\n"
            "- Open `127.0.0.1` and check every page.",
            "what_next": "- Close the factory review.\n- Replan the agents section.",
            "later": "- Full diffs and before/after screenshots.\n- ADRs view on the dashboard.",
            "lessons": "- Run the loop before the replan.",
            "decisions": "- ADR 16, waiting for the owner.",
            "clogged": "- 11 h waiting for Claude's 5-hour window.",
        },
    )
    metrics.upsert_milestone(
        conn,
        project,
        "f10",
        title="F10 milestone",
        status="in progress",
        started=_at(timedelta(days=2)),
    )
    metrics.upsert_milestone(
        conn,
        project,
        "f2",
        title="The factory reviews itself",
        status="in progress",
        started=_at(timedelta(days=1)),
    )


@pytest.fixture
def milestone_detail_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_milestone_detail``'s rows."""
    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        write_milestone_detail(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_milestone_detail_answers_200(milestone_detail_client):
    resp = milestone_detail_client.get("/milestones/f1")
    assert resp.status_code == 200


def test_milestone_detail_sections_in_d8_order(milestone_detail_client):
    html = milestone_detail_client.get("/milestones/f1").text
    ids = re.findall(r'<(?:section|details)[^>]*\bid="([a-z-]+)"', html)
    # F216 D8: Needs your answer under the head, the reading part, What next, then the folds
    # With a sheet, #about is gone; #meant is the first fold in #behind
    expected = [
        "decisions",
        "what-changed",
        "how-to-test",
        "what-next",
        "behind",
        "meant",
        "later",
        "findings",
        "lessons",
        "clogged",
        "results",
        "grew",
        "tickets",
        "runs",
    ]
    # Check that all expected sections appear in order.
    last_pos = -1
    for eid in expected:
        pos = ids.index(eid)
        assert pos > last_pos, f"{eid} not after previous section"
        last_pos = pos


def test_milestone_detail_shows_savings_with_parts_and_net(milestone_detail_client):
    html = milestone_detail_client.get("/milestones/f1").text
    savings = section(html, "results")  # What it cost holds them (F216 D10)
    # Should show doing_itself, supporting, and net
    assert "what Claude would have spent" in savings
    assert "what it spent supporting" in savings
    assert "net" in savings
    # Dollar figures from fixture: doing_itself, supporting, net
    assert "$1.50" in savings
    assert "$4.20" in savings
    assert "-$2.70" in savings


def test_milestone_detail_shows_outcome_and_done_when(milestone_detail_client):
    html = milestone_detail_client.get("/milestones/f1").text
    # With a sheet, #about is gone; the content moved to #meant
    meant = section(html, "meant")
    assert "The factory now measures itself end-to-end." in meant
    assert "All tickets in" in meant


def test_milestone_detail_shows_signoff_parts_by_text(milestone_detail_client):
    html = milestone_detail_client.get("/milestones/f1").text
    for section_name, expected_text in (
        ("what-changed", "A metrics database"),
        ("how-to-test", "Run softfield milestone f1"),
        ("what-next", "Close the factory review"),
        ("later", "Full diffs"),
        ("lessons", "Run the loop before the replan"),
        ("decisions", "ADR 16, waiting for the owner"),
        ("clogged", "11 h waiting for Claude"),
    ):
        sec_text = section(html, section_name)
        assert expected_text in sec_text, f"{section_name} missing expected text"


def test_milestone_detail_follows_the_sheets_order(milestone_detail_client):
    html = milestone_detail_client.get("/milestones/f1").text
    ids = [
        "decisions",
        "what-changed",
        "how-to-test",
        "what-next",
        "later",
        "lessons",
        "clogged",
    ]
    assert [html.index(f'id="{i}"') for i in ids] == sorted(html.index(f'id="{i}"') for i in ids)


def test_milestone_detail_tickets_section_lists_exactly_milestone_tickets(milestone_detail_client):
    html = milestone_detail_client.get("/milestones/f1").text
    tickets_sec = section(html, "tickets")
    # Should list exactly the 3 milestone tickets
    assert "f1-01-first" in tickets_sec
    assert "f1-02-escalated" in tickets_sec
    assert "f1-03-lead" in tickets_sec
    # Count ticket links
    ticket_links = re.findall(r'href="/tickets/([^?]+)', html)
    f1_tickets = [t for t in ticket_links if t.startswith("f1-")]
    assert len(f1_tickets) == 3


def test_milestone_detail_unknown_key_is_404(milestone_detail_client):
    resp = milestone_detail_client.get("/milestones/nonexistent")
    assert resp.status_code == 404


def test_milestone_detail_tickets_link_to_ticket_pages(milestone_detail_client):
    html = milestone_detail_client.get("/milestones/f1").text
    assert 'href="/tickets/f1-01-first?project=' in html
    assert 'href="/tickets/f1-02-escalated?project=' in html
    assert 'href="/tickets/f1-03-lead?project=' in html


def test_milestone_detail_runs_link_to_run_pages(milestone_detail_client):
    html = milestone_detail_client.get("/milestones/f1").text
    assert 'href="/runs/20260930-100000?project=' in html


def test_milestone_detail_without_signoff_shows_not_written_yet(milestone_detail_client):
    """A milestone without a sign-off shows 'Not written yet' for those parts."""
    resp = milestone_detail_client.get("/milestones/f10")
    assert resp.status_code == 200
    html = resp.text
    # f10 has no signoff, so #review-wait replaces the seven signoff sections
    assert 'id="review-wait"' in html
    for section_name in (
        "what-changed",
        "how-to-test",
        "decisions",
        "what-next",
        "later",
        "lessons",
        "clogged",
    ):
        assert f'id="{section_name}"' not in html, f"section {section_name} should not exist"


def test_milestone_scores_detail(milestone_detail_with_scores_client):
    """A milestone with both scores set shows them; one with none shows dashes."""
    resp = milestone_detail_with_scores_client.get("/milestones/f1")
    assert resp.status_code == 200
    html = resp.text
    results = section(html, "results")
    assert "Review score" in results
    assert "7.0/10" in results
    assert "Owner score" in results
    assert "8.5/10" in results
    # With a sheet, Done when items are in #meant, not #about
    meant = section(html, "meant")
    assert "All tickets in" in meant
    assert "<li>" in html
    # F10 has no scores, so the dash is shown
    resp10 = milestone_detail_with_scores_client.get("/milestones/f10")
    assert resp10.status_code == 200
    html10 = resp10.text
    results10 = section(html10, "results")
    assert "–" in results10


# --- the card's page (f5-17) ---------------------------------------------------------------


@pytest.fixture
def card_client(board_db):
    """A client over ``write_board``'s rows, plus on ``f24-growing``: a lead ticket whose
    ``priority: 0`` its card's place overrides (F173) and a developer one that waits for
    ``f24-03-next``."""
    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(board_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        growing = metrics.upsert_milestone(conn, project, "f24-growing")
        metrics.upsert_ticket(
            conn,
            project,
            "f24-06-lead",
            milestone_id=growing,
            kind="lead",
            state="ready",
            title="Goal of f24-06-lead.",
            body="---\npriority: 0\n---\n",
        )
        metrics.upsert_ticket(
            conn,
            project,
            "f24-07-waits",
            milestone_id=growing,
            kind="developer",
            state="ready",
            title="Goal of f24-07-waits.",
            depends_on=["f24-03-next"],
        )
    finally:
        conn.close()
    app = create_app(board_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def _words(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def _card_head(page: str) -> str:
    """The words of the card's header."""
    match = re.search(r'<header id="card-head"[^>]*>(.*?)</header>', page, re.S)
    assert match, "no card header"
    return _words(match.group(1))


def _grew(page: str) -> list[tuple[str, bool, bool, str]]:
    """How it grew: each stage's name, whether it's the current one, whether it's dimmed as
    a later one, and its words after the name."""
    match = re.search(r'<(section|details)[^>]*\bid="grew"[^>]*>(.*?)</\1>', page, re.S)
    assert match, "no How it grew"
    found = []
    for attrs, inner in re.findall(r"<li([^>]*)>(.*?)</li>", match.group(2), re.S):
        name, _, rest = _words(inner).partition(" ")
        classes = re.search(r'class="([^"]*)"', attrs)
        later = "not-yet" in (classes.group(1).split() if classes else [])
        found.append((name, 'aria-current="step"' in attrs, later, rest))
    return found


def _ticket_rows(page: str) -> list[list[str]]:
    """The Tickets section's rows: each one's cells, as words."""
    match = re.search(r'<(section|details)[^>]*\bid="tickets"[^>]*>(.*?)</\1>', page, re.S)
    assert match, "no Tickets"
    rows = re.findall(r"<tr>(.*?)</tr>", match.group(2), re.S)
    cells = [[_words(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for r in rows]
    return [c for c in cells if c]


def test_the_header_shows_the_card_s_stage_place_and_area(card_client, board_db):
    """F222 D6: the place the board gives it in its stage, from the list, never a priority."""
    _list(board_db, ["bug-02-stale", "f23", "f24", "f20"])
    head = _card_head(card_client.get("/milestones/f24-growing").text)
    assert head.startswith("F24 · f24-growing Growing")  # its keys, then its title
    # a ticket started (F154 D1): Planted, growing, and no ``started`` stored to date it
    assert "Stage Planted: in line for the factory · growing Place" in head
    assert "Place #3 in Planted" in head
    assert "Area" not in head
    assert "Tickets 1 of 5 done · 1 set aside" in head

    planted = _card_head(card_client.get("/milestones/f23-planted").text)
    assert "Stage Planted: in line for the factory Place #2 in Planted" in planted

    seed = _card_head(card_client.get("/milestones/f20-duck-pond").text)
    assert "Stage Seed: an idea, or a ticket set aside" in seed
    assert "Place #1 in Seed" in seed
    assert "Area" not in seed
    assert "Tickets none yet" in seed

    sprouting = _card_head(card_client.get("/milestones/f22-research").text)
    assert re.search(r"Place #\d in Sprouting", sprouting)


def test_a_built_milestone_page_shows_the_stripe_and_tag(milestone_detail_client, db_path):
    """F368 D2: a milestone approved on its own has the hazard stripe across the head's
    top and "planted to build" after its keys; a hand-approved one has neither."""

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        _say_planted_to_build(conn, project)
    finally:
        conn.close()

    page = milestone_detail_client.get("/milestones/f1").text
    head_match = re.search(r'<header id="card-head"[^>]*>(.*?)</header>', page, re.S)
    assert head_match, "no card header"
    head_raw = head_match.group(0)
    assert 'class="card-built"' in head_raw
    assert "planted to build" in _words(head_raw)


def test_a_built_milestone_page_has_the_built_class_on_card_head(milestone_detail_client, db_path):
    """F368 D2: #card-head.built on a built milestone's page, absent on a hand-approved one."""

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        _say_planted_to_build(conn, project)
    finally:
        conn.close()

    page = milestone_detail_client.get("/milestones/f1").text
    head_match = re.search(r'<header id="card-head"[^>]*>', page)
    assert head_match
    attrs = head_match.group(0)
    assert "built" in attrs


def test_a_hand_approved_milestone_page_has_no_built_class(milestone_detail_client, db_path):
    """F368 D2: a hand-approved milestone has neither the built class nor the tag."""

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        _say_hand_approved(conn, project)
    finally:
        conn.close()

    page = milestone_detail_client.get("/milestones/f1").text
    head_match = re.search(r'<header id="card-head"[^>]*>', page)
    assert head_match
    attrs = head_match.group(0)
    assert "built" not in attrs
    assert "planted to build" not in _words(head_match.group(0))


def test_the_stripe_spans_the_card_head_width(milestone_detail_client, db_path):
    """F368 D2: the 6 px var(--stripe) band spans the card head."""
    import pathlib

    css_path = (
        pathlib.Path(__file__).resolve().parents[2]
        / "factory_dashboard"
        / "static"
        / "dashboard.css"
    )
    css = css_path.read_text()
    m = re.search(
        r"#card-head\.built::before\s*\{([^}]*)\}",
        css,
    )
    assert m, "no #card-head.built::before rule"
    props = m.group(1)
    assert "left: -6px" in props
    assert "right: -1px" in props


def test_a_ripe_or_harvested_card_has_no_place(card_client):
    for key in ("f1", "m3"):
        head = _card_head(card_client.get(f"/milestones/{key}").text)
        assert "Place" not in head, key


def test_a_card_s_place_follows_a_drag_and_no_number_shows(card_client, board_db):
    """F222 D6: worked out from the list as the page opens; no priority anywhere."""
    _list(board_db, ["f23", "f24"])
    assert "Place #2 in Planted" in _card_head(card_client.get("/milestones/f24-growing").text)
    _list(board_db, ["f24", "f23"])
    page = card_client.get("/milestones/f24-growing").text
    assert "Place #1 in Planted" in _card_head(page)
    words = _words(page)
    assert "priority" not in words.lower()
    assert not re.search(r"\bP\d+\b", words)


def test_the_header_s_stage_is_the_board_s_not_the_doc_s_status(card_client, board_db):
    """``f25-unreviewed`` has every ticket done: planted until the review's sheet is stored,
    then ripe, whatever its ``status`` says."""
    assert "Stage Planted" in _card_head(card_client.get("/milestones/f25-unreviewed").text)
    conn = metrics.open_db(board_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(
            conn, project, "f25-unreviewed", status="in progress", signoff={"changed": "It."}
        )
    finally:
        conn.close()
    head = _card_head(card_client.get("/milestones/f25-unreviewed").text)
    assert "Stage Ripe: needs your sign-off" in head
    assert "in progress" not in head


def test_how_it_grew_marks_the_current_stage_and_dims_the_later_ones(card_client):
    grew = _grew(card_client.get("/milestones/f24-growing").text)
    assert [name for name, *_ in grew] == ["Seed", "Sprouting", "Planted", "Ripe", "Harvested"]
    assert [name for name, current, _, _ in grew if current] == ["Planted"]
    assert [name for name, _, later, _ in grew if later] == ["Ripe", "Harvested"]

    seed = _grew(card_client.get("/milestones/f20-duck-pond").text)
    assert [name for name, current, _, _ in seed if current] == ["Seed"]
    assert [name for name, _, later, _ in seed if later] == [
        "Sprouting",
        "Planted",
        "Ripe",
        "Harvested",
    ]

    harvested = _grew(card_client.get("/milestones/m3").text)
    assert [name for name, current, _, _ in harvested if current] == ["Harvested"]
    assert not any(later for _, _, later, _ in harvested)


def test_how_it_grew_dates_planted_and_harvested_where_the_database_has_them(
    paris, card_client, board_db
):
    words = {name: rest for name, _, _, rest in _grew(card_client.get("/milestones/m3").text)}
    assert words["Harvested"] == "15 Sep 12:00"  # ``milestones.ended``
    assert words["Planted"] == ""  # no ``started`` stored: no date made up
    assert words["Seed"] == words["Sprouting"] == ""

    # f1 started on 2026-09-30 and is ripe: planted has its date, harvested none yet
    words = {name: rest for name, _, _, rest in _grew(card_client.get("/milestones/f1").text)}
    assert words["Planted"] == "30 Sep 09:00"
    assert words["Harvested"] == ""

    conn = metrics.open_db(board_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for key in ("f23-planted", "f24-growing"):
            metrics.upsert_milestone(conn, project, key, started="2026-10-01T08:30:00+02:00")
    finally:
        conn.close()
    page = card_client.get("/milestones/f24-growing").text
    assert [(name, rest) for name, current, _, rest in _grew(page) if current] == [
        ("Planted", "growing since 1 Oct 08:30")
    ]
    # its header says so too (F154 D4)
    assert "Stage Planted: in line for the factory · growing since 1 Oct 08:30" in _card_head(page)
    # a card not started yet shows no growing date, even with one stored
    page = card_client.get("/milestones/f23-planted").text
    planted = _grew(page)
    assert [(name, rest) for name, current, _, rest in planted if current] == [("Planted", "")]
    assert all(rest == "" for *_, rest in planted)
    assert "growing" not in _card_head(page)


def test_the_tickets_come_in_groups_with_who_works_on_each(card_client):
    """Done, then what's being worked on, then the ready ones (with no plan stored, by ticket
    number, whatever a ticket's own ``priority:`` says, F173), then the set-aside ones. A
    removed ticket (``f24-05-gone``) is left out."""
    rows = _ticket_rows(card_client.get("/milestones/f24-growing").text)
    assert rows == [
        ["f24-01-merged", "Goal of f24-01-merged.", LOCAL, "done"],
        ["f24-02-working", "Goal of f24-02-working.", LOCAL, "running"],
        ["f24-03-next", "Goal of f24-03-next.", "a developer", "ready"],
        ["f24-06-lead", "Goal of f24-06-lead.", "the lead", "ready"],
        ["f24-07-waits", "Goal of f24-07-waits.", "a developer", "waits for f24-03-next"],
        ["f24-04-later", "Goal of f24-04-later.", "a developer", "set aside"],
    ]


def test_the_ready_tickets_come_in_the_stored_plan_s_order_with_its_waits(card_client, board_db):
    """F339 D5: one the plan doesn't list yet (``f24-03-next``) goes after those it does."""
    lines = tuple(
        PlanLine(PROJECT, "ticket", ticket, "", None, "go", waits, "", "f24")
        for ticket, waits in (
            ("f24-07-waits", "waiting on f24-03-next"),
            ("f24-06-lead", "goes when nothing else can"),
        )
    )
    conn = metrics.open_db(board_db)
    try:
        metrics.store_queue_plan(conn, FactoryPlan(NOW, None, "Order.", (), lines))
    finally:
        conn.close()
    rows = _ticket_rows(card_client.get("/milestones/f24-growing").text)
    assert [(r[0], r[3]) for r in rows] == [
        ("f24-01-merged", "done"),
        ("f24-02-working", "running"),
        ("f24-07-waits", "waits for f24-03-next"),
        ("f24-06-lead", "goes when nothing else can"),
        ("f24-03-next", "ready"),
        ("f24-04-later", "set aside"),
    ]


def test_a_ticket_s_who_is_its_last_job_s_agent(milestone_detail_client):
    """``f1-02-escalated`` went from the local model to Opus: its last job's agent shows."""
    from tests.factory_dashboard.conftest import OPUS

    rows = {r[0]: r for r in _ticket_rows(milestone_detail_client.get("/milestones/f1").text)}
    assert rows["f1-01-first"][2:] == [LOCAL, "done"]
    assert rows["f1-02-escalated"][2:] == [OPUS, "done"]


def test_the_page_links_to_the_card_s_planning_thread(card_client):
    page = card_client.get("/milestones/f24-growing").text
    assert re.search(r'<a[^>]*href="/planning/f24\?project=coucou"', page)
    assert card_client.get("/planning/f24").status_code == 200


def test_a_milestone_s_page_lights_the_board_tab_and_leads_back_to_the_board(card_client):
    page = card_client.get("/milestones/f24-growing").text
    tabs = re.findall(r'<nav class="tabs slots"[^>]*>(.*?)</nav>', page, re.S)[0]
    assert re.findall(r'<a href="([^"?]*)\?[^"]*" aria-current="page"', tabs) == ["/board"]
    crumbs = re.findall(r'<nav class="crumbs"[^>]*>(.*?)</nav>', page, re.S)[0]
    assert re.search(r'<a href="/board\?project=coucou">Board</a>', crumbs)


@pytest.mark.parametrize("size", [PHONE, DISPLAY], ids=["phone", "display"])
def test_the_card_s_page_lays_out_at_phone_and_display_sizes(page, card_client, size):
    page.set_viewport_size(size)
    open_page(page, card_client, "/milestones/f24-growing")
    page.evaluate("() => document.fonts.ready")
    problems = layout_problems(page)
    assert problems == [], "\n".join(problems)
    if size is PHONE:
        # the header, with the card's stage, is what the phone shows first
        assert page.locator("#card-head .stage-name").bounding_box()["y"] < size["height"]
        link = page.locator("#card-head .card-thread").bounding_box()
        assert link["height"] >= 44


def test_a_removed_card_s_page_still_answers_without_a_stage(card_client):
    """``f26-gone`` left the repo, so the board has no card for it; an old link still opens."""
    response = card_client.get("/milestones/f26-gone")
    assert response.status_code == 200
    assert "Stage" not in _card_head(response.text)
    assert not any(current for _, current, _, _ in _grew(response.text))


def write_signoff_button(conn: sqlite3.Connection) -> None:
    """On top of ``write_fixture``: a ripe milestone with a signoff sheet but no
    signoff request, one with its ticket done and no sheet, and one already signed
    off (a sheet, a done ticket, status ``done`` and an ``ended`` date before ``NOW``)."""
    project = metrics.upsert_project(conn, PROJECT)
    bare = metrics.upsert_milestone(
        conn,
        project,
        "bare1",
        title="Review not written",
        status="review",
        started=_at(timedelta(days=2)),
    )
    metrics.upsert_ticket(
        conn,
        project,
        "bare1-01",
        milestone_id=bare,
        kind="developer",
        state="done",
        merged_by=LOCAL,
        commit="b" * 40,
        lines_changed=10,
    )
    # Ripe milestone: all tickets done, has signoff sheet, status not "done"
    ripe_m = metrics.upsert_milestone(
        conn,
        project,
        "ripe1",
        title="Ripe milestone",
        status="review",
        signoff={"changed": "Ripe milestone."},
        started=_at(timedelta(days=2)),
    )
    metrics.upsert_ticket(
        conn,
        project,
        "ripe1-01",
        milestone_id=ripe_m,
        kind="developer",
        state="done",
        merged_by=LOCAL,
        commit="r" * 40,
        lines_changed=10,
    )
    # Signed off milestone
    signed = metrics.upsert_milestone(
        conn,
        project,
        "signed1",
        title="Already signed off",
        status="done",
        signoff={"changed": "Done."},
        ended="2026-09-21T12:00:00+02:00",
    )
    metrics.upsert_ticket(
        conn,
        project,
        "signed1-01",
        milestone_id=signed,
        kind="developer",
        state="done",
        merged_by=LOCAL,
        commit="s" * 40,
        lines_changed=10,
    )


@pytest.fixture
def signoff_button_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_signoff_button``'s rows."""
    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        write_signoff_button(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_a_ripe_milestone_shows_its_signoff_button(signoff_button_client):
    """A ripe milestone's page has the button, and the request it posts (its ``hx-vals``,
    parsed as JSON) is ``signoff`` with the milestone's full key as subject."""
    page = signoff_button_client.get("/milestones/ripe1").text
    match = re.search(r'id="signoff-button"[^>]*hx-vals=\'([^\']*)\'', page)
    assert match, "no Sign off button"
    assert json.loads(html.unescape(match.group(1))) == {
        "kind": "signoff",
        "project": PROJECT,
        "subject": "ripe1",
    }


def test_a_set_aside_ticket_does_not_hide_the_signoff_button(db_path):
    """A milestone whose non-later tickets are all done still shows the button
    even with a later ticket."""
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        write_signoff_button(conn)
        rows = conn.execute(
            "SELECT m.id FROM milestones m JOIN projects p ON p.id = m.project_id"
            " WHERE p.name = ? AND m.key = ?",
            (PROJECT, "ripe1"),
        ).fetchall()
        [ripe1] = [r["id"] for r in rows]
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_ticket(conn, project, "ripe1-later", milestone_id=ripe1, state="later")
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    page = client.get("/milestones/ripe1").text
    assert 'id="signoff-button"' in page


def test_a_milestone_with_a_ready_ticket_shows_no_button(serve):
    """A milestone with a ready ticket (f1) shows no button."""
    html = serve().get("/milestones/f1").text
    assert 'id="signoff-button"' not in html


def test_a_milestone_with_no_review_shows_no_button(signoff_button_client):
    """Every ticket done but the review's sheet not written (bare1): no button."""
    html = signoff_button_client.get("/milestones/bare1").text
    assert 'id="signoff-button"' not in html


def test_a_signed_off_milestone_shows_no_button(signoff_button_client):
    """A milestone already signed off shows no button."""
    html = signoff_button_client.get("/milestones/signed1").text
    assert 'id="signoff-button"' not in html


def _ask_signoff(db_path, subject: str) -> int:
    """A ``signoff`` request for the milestone, not done yet; its id."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        return metrics.add_request(conn, project, "signoff", subject, None, NOW.isoformat())
    finally:
        conn.close()


def test_a_milestone_with_a_signoff_request_underway_shows_status_line(serve, db_path):
    """With a ``signoff`` request not done yet, the page says
    \"Signing off at the runner's next pick\" and shows no button."""
    _ask_signoff(db_path, "m4")
    html = serve().get("/milestones/m4").text
    assert "Signing off at the runner's next pick" in section(html, "review")
    assert 'id="signoff-button"' not in html


def test_a_refused_sign_off_keeps_its_word_under_the_milestones_button(serve, db_path):
    """A done request on a milestone still ripe was refused: the button is back, with the
    runner's words under it."""
    asked = _ask_signoff(db_path, "m4")
    conn = metrics.open_db(db_path)
    try:
        metrics.finish_request(conn, asked, NOW.isoformat(), "main has uncommitted changes")
    finally:
        conn.close()
    html = serve().get("/milestones/m4").text
    assert 'id="signoff-button"' in html
    assert "The runner said: main has uncommitted changes" in section(html, "review")


# --- the card's page "What it's about" (f158-01) -------------------------------------------------


@pytest.fixture
def card_doc_client(db_path, tmp_path):
    """A project whose repo points to a temp dir with a card doc that has Outcome and Notes."""
    from factory_dashboard.app import create_app, get_now

    cards_dir = tmp_path / ".softfield" / "cards"
    cards_dir.mkdir(parents=True)
    cards_dir.joinpath("f1-test.md").write_text(
        "---\n"
        "id: f1-test\n"
        "milestone: f1\n"
        "agent: developer\n"
        "files: []\n"
        "tests: []\n"
        "priority: 1\n"
        "area: factory\n"
        "---\n"
        "# Milestone F1: Test card\n"
        "\n"
        "> **State:** planted · **Priority:** 1 · **Area:** factory\n"
        "\n"
        "## Outcome\n"
        "- The page shows this outcome\n"
        "- And the folded note\n"
        "\n"
        "## Done when\n"
        "- The outcome shows\n"
        "- The note is folded\n"
        "\n"
        "## Notes\n"
        "This is the owner's note.\n"
        "It has two lines, <b>not bold</b>.\n",
        encoding="utf-8",
    )
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_project(conn, PROJECT, repo=str(tmp_path))
        metrics.upsert_milestone(
            conn,
            pid,
            "f1",
            status="done",
            outcome="The factory now measures itself end-to-end.",
            done_when="- All tickets in",
            signoff={"changed": "A metrics database."},
        )
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def _unreviewed(conn, pid: int) -> None:
    """f1 without the review sheet the fixture gives it: a card not reviewed yet."""
    with conn:
        conn.execute(
            "UPDATE milestones SET signoff = NULL WHERE project_id = ? AND key = 'f1'", (pid,)
        )


@pytest.fixture
def card_note_only_client(db_path, tmp_path):
    """A project whose repo points to a temp dir with a card doc
    that has only Notes (no Outcome)."""
    from factory_dashboard.app import create_app, get_now

    cards_dir = tmp_path / ".softfield" / "cards"
    cards_dir.mkdir(parents=True)
    note_text = (
        "milestones don't show me their descriptions, "
        "so when i click on a milestone on the board "
        "to see what it's about, i have no idea"
    )
    cards_dir.joinpath("f1-test.md").write_text(
        "---\n"
        "id: f1-test\n"
        "milestone: f1\n"
        "agent: developer\n"
        "files: []\n"
        "tests: []\n"
        "priority: 1\n"
        "area: factory\n"
        "---\n"
        "# Milestone F1: Test card\n"
        "\n"
        "> **State:** planted · **Priority:** 1 · **Area:** factory\n"
        "\n"
        "## Notes\n"
        f"{note_text}\n",
        encoding="utf-8",
    )
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_project(conn, PROJECT, repo=str(tmp_path))
        metrics.upsert_milestone(conn, pid, "f1", status="in progress")
        _unreviewed(conn, pid)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def card_nothing_client(db_path, tmp_path):
    """A project whose repo points to a temp dir with a card doc
    that has neither Outcome nor Notes."""
    from factory_dashboard.app import create_app, get_now

    cards_dir = tmp_path / ".softfield" / "cards"
    cards_dir.mkdir(parents=True)
    cards_dir.joinpath("f1-test.md").write_text(
        "---\n"
        "id: f1-test\n"
        "milestone: f1\n"
        "agent: developer\n"
        "files: []\n"
        "tests: []\n"
        "priority: 1\n"
        "area: factory\n"
        "---\n"
        "# Milestone F1: Test card\n"
        "\n"
        "> **State:** planted · **Priority:** 1 · **Area:** factory\n",
        encoding="utf-8",
    )
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_project(conn, PROJECT, repo=str(tmp_path))
        metrics.upsert_milestone(conn, pid, "f1", status="in progress")
        _unreviewed(conn, pid)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def no_repo_client(db_path):
    """A project whose repo is a URL (not a local folder):
    should fall back to stored outcome."""
    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_project(conn, PROJECT, repo="https://github.com/example/coucou")
        metrics.upsert_milestone(
            conn,
            pid,
            "f1",
            status="done",
            outcome="The factory now measures itself end-to-end.",
            done_when="- All tickets in `.softfield/tasks/done/`, `check-all` passes on `main`.",
        )
        _unreviewed(conn, pid)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def no_signoff_client(db_path):
    """A milestone without a signoff sheet:
    should show #review-wait."""
    from factory_dashboard.app import create_app, get_now

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_milestone(
            conn,
            pid,
            "f10",
            title="F10 milestone",
            status="in progress",
        )
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_a_card_with_outcome_shows_it_in_about_and_folds_the_note(card_doc_client):
    """A card whose doc has Outcome shows it in #meant (with a sheet), before #grew,
    and its note in Behind it's "Your note and how it grew" (F216 D8)."""
    html = card_doc_client.get("/milestones/f1").text
    # With a sheet, #about is gone; the content moved to #meant
    meant = section(html, "meant")
    assert "What it will do" in meant
    assert "The page shows this outcome" in meant
    assert "And the folded note" in meant
    assert "This is the owner" not in meant
    grew = section(html, "grew")
    assert grew.startswith("Your note and how it grew")
    assert "This is the owner" in grew
    assert "It has two lines" in grew
    assert "Done when" in meant
    assert "The outcome shows" in meant
    assert "The note is folded" in meant
    # the Outcome is a real list, not its tags as text (section() unescapes, so check the HTML)
    assert "<li>The page shows this outcome</li>" in html
    assert "&lt;li&gt;" not in html
    # the note stays the owner's text, escaped
    assert "&lt;b&gt;not bold&lt;/b&gt;" in html
    # The old #outcome section should not exist
    assert 'id="outcome"' not in html


def test_a_card_note_renders_backticks_as_code_and_preserves_line_breaks(db_path, tmp_path):
    """A card note with backticks renders <code> tags, and line breaks are preserved
    so two paragraphs show as two blocks."""
    from factory_dashboard.app import create_app, get_now

    cards_dir = tmp_path / ".softfield" / "cards"
    cards_dir.mkdir(parents=True)
    cards_dir.joinpath("f1-test.md").write_text(
        "---\n"
        "id: f1-test\n"
        "milestone: f1\n"
        "agent: developer\n"
        "files: []\n"
        "tests: []\n"
        "priority: 1\n"
        "area: factory\n"
        "---\n"
        "# Milestone F1: Test card\n"
        "\n"
        "## Notes\n"
        "Use `run_order` for the brief.\n"
        "\n"
        "Check [the docs](https://example.com) for more.\n",
        encoding="utf-8",
    )
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_project(conn, PROJECT, repo=str(tmp_path))
        metrics.upsert_milestone(conn, pid, "f1", status="in progress")
        _unreviewed(conn, pid)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/milestones/f1").text
    about = section(html, "about")
    assert "Your note" in about
    # backticks render as <code>
    assert "<code>run_order</code>" in html
    # links render as <a> tags
    assert 'href="https://example.com"' in html
    # line breaks preserved: two separate paragraphs
    assert "for the brief" in about
    assert "Check" in about


def test_a_card_with_only_notes_shows_the_note_open(card_note_only_client):
    """A card whose doc has only Notes (no Outcome) shows the note open and the later text."""
    html = card_note_only_client.get("/milestones/f1").text
    about = section(html, "about")
    assert "Your note" in about
    assert "milestones don't show me their descriptions" in about
    assert "The lead writes what it will do when it plans the card." in about


def _suggested_client(db_path, tmp_path, fields: str, *, reviewed: bool) -> TestClient:
    """f1, with or without its review sheet, its doc's header carrying ``fields``; the checkout
    also has the doc of F286, the card a review suggestion comes from."""
    from factory_dashboard.app import create_app, get_now

    cards_dir = tmp_path / ".softfield" / "cards"
    cards_dir.mkdir(parents=True)
    cards_dir.joinpath("f1-test.md").write_text(
        f"# Milestone F1: Test card\n\n> **State:** idea · **Area:** factory{fields}\n"
        "> Planted by the owner on 2026-11-05.\n\n## Notes\nShow the net lines.\n",
        encoding="utf-8",
    )
    cards_dir.joinpath("f286-net-code.md").write_text("# Milestone F286: x\n", encoding="utf-8")
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_project(conn, PROJECT, repo=str(tmp_path))
        sheet = {"changed": "A metrics database."} if reviewed else None
        metrics.upsert_milestone(conn, pid, "f1", status="in progress", signoff=sheet)
        if not reviewed:
            _unreviewed(conn, pid)
        metrics.upsert_milestone(
            conn, pid, "f286-net-code", status="done", signoff={"changed": "Net lines."}
        )
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.mark.parametrize(("reviewed", "part"), [(False, "about"), (True, "grew")])
def test_a_review_s_card_says_who_suggested_it_with_a_link(db_path, tmp_path, reviewed, part):
    """F299 D4: in place of "Your note", with the day, "edited by you" and F286's review."""
    fields = " · **Origin:** review · **From:** F286 · **Edited:** yes"
    client = _suggested_client(db_path, tmp_path, fields, reviewed=reviewed)
    html = client.get("/milestones/f1").text
    words = section(html, part)
    assert "F286's review suggested" in words
    assert "a factory suggestion · you planted it on 5 Nov, edited by you" in words
    assert "Your note" not in words
    link = re.search(r'href="(/milestones/f286-net-code[^"]*#review)"', html)
    assert link
    assert client.get(link[1]).status_code == 200


def test_another_project_s_review_is_named_with_no_link(db_path, tmp_path):
    """Travel-companion's M19 suggested softfield's F336: its page isn't in this project."""
    fields = " · **Origin:** review · **From:** M19 · **Edited:** no"
    client = _suggested_client(db_path, tmp_path, fields, reviewed=False)
    html = client.get("/milestones/f1").text
    assert "M19's review suggested" in section(html, "about")
    assert "/milestones/m19" not in html


def test_a_lead_s_card_says_the_lead_suggested_it_with_no_review_link(db_path, tmp_path):
    fields = " · **Origin:** lead · **Edited:** no"
    client = _suggested_client(db_path, tmp_path, fields, reviewed=False)
    html = client.get("/milestones/f1").text
    about = section(html, "about")
    assert "The lead suggested" in about and "you planted it on 5 Nov" in about
    assert "edited by you" not in about and "#review" not in html


def test_an_owner_s_card_still_says_your_note(db_path, tmp_path):
    client = _suggested_client(db_path, tmp_path, " · **Origin:** owner", reviewed=False)
    about = section(client.get("/milestones/f1").text, "about")
    assert "Your note" in about and "suggest" not in about


def test_a_card_with_neither_outcome_nor_note_says_nothing_written(card_nothing_client):
    """A card with neither Outcome nor note shows
    'Nothing written about it yet.' and its thread link."""
    html = card_nothing_client.get("/milestones/f1").text
    about = section(html, "about")
    assert "Nothing written about it yet." in about
    assert "Its planning thread" in about
    # The href is inside a tag, so check the raw HTML
    assert 'href="/planning/f1' in html


@pytest.fixture
def card_stored_outcome_client(db_path, tmp_path):
    """A project whose repo points to a temp dir with a card doc
    that has neither Outcome nor Notes, but the milestone has a stored outcome."""
    from factory_dashboard.app import create_app, get_now

    cards_dir = tmp_path / ".softfield" / "cards"
    cards_dir.mkdir(parents=True)
    cards_dir.joinpath("f1-test.md").write_text(
        "---\n"
        "id: f1-test\n"
        "milestone: f1\n"
        "agent: developer\n"
        "files: []\n"
        "tests: []\n"
        "priority: 1\n"
        "area: factory\n"
        "---\n"
        "# Milestone F1: Test card\n"
        "\n"
        "> **State:** planted · **Priority:** 1 · **Area:** factory\n",
        encoding="utf-8",
    )
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_project(conn, PROJECT, repo=str(tmp_path))
        metrics.upsert_milestone(
            conn,
            pid,
            "f1",
            status="in progress",
            outcome="The factory now measures itself end-to-end.",
            done_when="- All tickets in `.softfield/tasks/done/`, `check-all` passes on `main`.",
        )
        _unreviewed(conn, pid)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def card_done_when_only_client(db_path, tmp_path):
    """A project whose repo points to a temp dir with a card doc
    that has only Done when (no Outcome, no Notes)."""
    from factory_dashboard.app import create_app, get_now

    cards_dir = tmp_path / ".softfield" / "cards"
    cards_dir.mkdir(parents=True)
    cards_dir.joinpath("f1-test.md").write_text(
        "---\n"
        "id: f1-test\n"
        "milestone: f1\n"
        "agent: developer\n"
        "files: []\n"
        "tests: []\n"
        "priority: 1\n"
        "area: factory\n"
        "---\n"
        "# Milestone F1: Test card\n"
        "\n"
        "> **State:** planted · **Priority:** 1 · **Area:** factory\n"
        "\n"
        "## Done when\n"
        "- The card doc has no Outcome or Notes\n"
        "- But the done when shows\n",
        encoding="utf-8",
    )
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_project(conn, PROJECT, repo=str(tmp_path))
        metrics.upsert_milestone(conn, pid, "f1", status="in progress")
        _unreviewed(conn, pid)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def card_done_when_with_markdown_client(db_path, tmp_path):
    """A project whose repo points to a temp dir with a card doc
    that has Done when with inline code and links."""
    from factory_dashboard.app import create_app, get_now

    cards_dir = tmp_path / ".softfield" / "cards"
    cards_dir.mkdir(parents=True)
    cards_dir.joinpath("f1-test.md").write_text(
        "---\n"
        "id: f1-test\n"
        "milestone: f1\n"
        "agent: developer\n"
        "files: []\n"
        "tests: []\n"
        "priority: 1\n"
        "area: factory\n"
        "---\n"
        "# Milestone F1: Test card\n"
        "\n"
        "## Done when\n"
        "- Run `check-all` and open [the dashboard](http://127.0.0.1) to verify.\n",
        encoding="utf-8",
    )
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_project(conn, PROJECT, repo=str(tmp_path))
        metrics.upsert_milestone(conn, pid, "f1", status="in progress")
        _unreviewed(conn, pid)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_a_card_doc_with_only_done_when_shows_it(card_done_when_only_client):
    """A card doc with only ## Done when (no Outcome, no Notes)
    shows 'Done when' and its items in #about."""
    html = card_done_when_only_client.get("/milestones/f1").text
    about = section(html, "about")
    assert "Done when" in about
    assert "The card doc has no Outcome or Notes" in about
    assert "But the done when shows" in about
    # the done_when items are real <li>, not escaped
    assert "<li>The card doc has no Outcome or Notes</li>" in html
    assert "&lt;li&gt;" not in html


def test_a_card_done_when_with_markdown_renders_inline_code_and_links(
    card_done_when_with_markdown_client,
):
    """A card doc's ## Done when with backticks and links renders them as HTML."""
    html = card_done_when_with_markdown_client.get("/milestones/f1").text
    about = section(html, "about")
    assert "Done when" in about
    # backticks render as <code>
    assert "<code>check-all</code>" in html
    # http links render as <a> tags (check raw HTML since section() strips tags)
    assert 'href="http://127.0.0.1"' in html


def test_a_card_doc_with_neither_outcome_nor_notes_shows_stored_outcome(card_stored_outcome_client):
    """A card doc with neither Outcome nor Notes, and a stored outcome,
    shows the stored outcome in #about."""
    html = card_stored_outcome_client.get("/milestones/f1").text
    about = section(html, "about")
    assert "What it will do" in about
    assert "The factory now measures itself end-to-end." in about
    assert "Done when" in about
    assert "All tickets in" in about
    # the outcome is a real list, not its tags as text (section() unescapes, so check the HTML)
    assert "<p>The factory now measures itself end-to-end.</p>" in html
    assert "&lt;p&gt;" not in html


def test_a_project_with_no_local_repo_shows_stored_outcome(no_repo_client):
    """A project whose repo isn't a local folder shows the stored outcome, and the page renders."""
    resp = no_repo_client.get("/milestones/f1")
    assert resp.status_code == 200
    html = resp.text
    about = section(html, "about")
    assert "The factory now measures itself end-to-end." in about


def test_no_signoff_sheet_shows_review_wait(no_signoff_client):
    """With no sign-off sheet: #review-wait, and none of the individual signoff sections."""
    html = no_signoff_client.get("/milestones/f10").text
    assert 'id="review-wait"' in html
    assert "The review" in section(html, "review-wait")
    for sid in (
        "what-changed",
        "how-to-test",
        "decisions",
        "what-next",
        "later",
        "lessons",
        "clogged",
    ):
        assert f'id="{sid}"' not in html, f"section {sid} should not exist without signoff"


def test_with_signoff_sheet_shows_individual_sections(milestone_detail_client):
    """With a signoff sheet: the individual sections, no #review-wait."""
    html = milestone_detail_client.get("/milestones/f1").text
    for sid in (
        "what-changed",
        "how-to-test",
        "decisions",
        "what-next",
        "later",
        "lessons",
        "clogged",
    ):
        assert f'id="{sid}"' in html, f"section {sid} should exist with signoff"
    assert 'id="review-wait"' not in html


# --- the card's fast lane lever (F172 D6, D8) ---------------------------------------------


def _lane_client(board_db) -> TestClient:
    """``board_db``, its checkout marking F23 (planted) and F20 (a seed); F24 and F25 are
    growing and unmarked, F1 is ripe."""
    from factory_dashboard.app import create_app, get_now
    from tests.factory_dashboard.conftest import mark_reserve

    mark_reserve(board_db, board_db.parent / "repo", "f23-planted", "f20-duck-pond")
    app = create_app(board_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def _lever(client: TestClient, key: str) -> dict[str, object] | None:
    """The Fast lane row of ``key``'s header: the lever's aria-checked, classes, disabled,
    what it posts and the row's words; None when the header has no such row."""
    response = client.get(f"/milestones/{key}")
    assert response.status_code == 200
    head = re.search(r'<header id="card-head"[^>]*>(.*?)</header>', response.text, re.S)
    assert head, "no card header"
    row = re.search(r'<dt>Fast lane</dt>\s*<dd id="fast-lane"[^>]*>(.*?)</dd>', head[1], re.S)
    if row is None:
        assert 'role="switch"' not in head[1] and "Fast lane" not in head[1]
        return None
    tag = re.search(r"<button[^>]*>", row[1])
    assert tag, "no lever"
    vals = re.search(r"hx-vals='([^']*)'", tag[0])
    assert vals, tag[0]
    return {
        "checked": re.search(r'aria-checked="([^"]*)"', tag[0])[1],  # type: ignore[index]
        "classes": re.search(r'class="([^"]*)"', tag[0])[1].split(),  # type: ignore[index]
        "disabled": " disabled" in tag[0],
        "posts": json.loads(html.unescape(vals[1])),
        "words": _words(row[1]),
    }


def test_a_planted_card_s_fast_lane_row_is_on_when_marked_and_off_when_not(board_db):
    """F23's doc is marked: on, posting ``off``; F24's isn't: off, posting ``on``. Each posts
    the card's short key; the words say it goes first and uses both reserves."""
    client = _lane_client(board_db)
    marked = _lever(client, "f23-planted")
    assert marked is not None
    assert (marked["checked"], marked["disabled"]) == ("true", False)
    assert "on-its-way" not in marked["classes"]  # type: ignore[operator]
    reserve = {"kind": "reserve", "project": PROJECT}
    assert marked["posts"] == {**reserve, "subject": "f23", "value": "off"}
    assert marked["words"] == (
        "fast lane Goes before everything, planning and reviews too, and uses both of"
        " Claude's reserves. Leaves the lane when its tickets are done."
    )
    unmarked = _lever(client, "f24-growing")
    assert unmarked is not None
    assert unmarked["checked"] == "false"
    assert unmarked["posts"] == {**reserve, "subject": "f24", "value": "on"}
    # after Tickets, the header's last row
    head = _card_head(client.get("/milestones/f24-growing").text)
    assert head.index(" Tickets ") < head.index(" Fast lane fast lane Goes before"), head


@pytest.mark.parametrize("key", ["f20-duck-pond", "f1", "m3", "f25-unreviewed"])
def test_an_idea_ripe_or_done_card_has_no_fast_lane_row(board_db, key):
    """F20 is a seed (its doc marked all the same), F1 ripe, M3 signed off, and F25 growing
    with its one ticket done, waiting for its review: nothing left to run (F172 D6)."""
    assert _lever(_lane_client(board_db), key) is None


def test_a_lever_pulled_shows_on_its_way_until_the_runner_applies_it(board_db):
    """An open ``reserve`` request for F24 (and a done one for F23, and the week's switch,
    which name other subjects): F24's lever is on its way and can't be pulled again; F23's
    isn't. Done, the request leaves F24's lever as its doc says."""
    client = _lane_client(board_db)
    conn = metrics.open_db(board_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "reserve", "f24", "on", NOW.isoformat())
        metrics.add_request(conn, project, "reserve", "week", "on", NOW.isoformat())
        done = metrics.add_request(conn, project, "reserve", "f23", "off", NOW.isoformat())
        conn.execute("UPDATE owner_requests SET done = ? WHERE id = ?", (NOW.isoformat(), done))
        conn.commit()
    finally:
        conn.close()
    pulled = _lever(client, "f24-growing")
    assert pulled is not None
    assert "on-its-way" in pulled["classes"] and pulled["disabled"]  # type: ignore[operator]
    assert pulled["checked"] == "false"  # the doc isn't marked yet
    still = _lever(client, "f23-planted")
    assert still is not None
    assert "on-its-way" not in still["classes"] and not still["disabled"]  # type: ignore[operator]
    conn = metrics.open_db(board_db)
    try:
        conn.execute("UPDATE owner_requests SET done = ? WHERE done IS NULL", (NOW.isoformat(),))
        conn.commit()
    finally:
        conn.close()
    taken = _lever(client, "f24-growing")
    assert taken is not None
    assert "on-its-way" not in taken["classes"] and not taken["disabled"]  # type: ignore[operator]


def test_pulling_the_lever_posts_its_request_and_shows_it_on_its_way(page, board_db):
    """In Chromium: the lever on F24's card page posts ``reserve`` for ``f24``, ``on``; at
    once it has the dashed edge and is disabled; the request is stored, open."""
    client = _lane_client(board_db)
    open_page(page, client, "/milestones/f24-growing")
    lever = page.locator("#fast-lane .lever")
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        lever.click()
    assert "on-its-way" in (lever.get_attribute("class") or "")
    assert lever.is_disabled()
    conn = metrics.open_db(board_db)
    try:
        rows = conn.execute(
            "SELECT subject, value, done FROM owner_requests WHERE kind = 'reserve'"
        ).fetchall()
    finally:
        conn.close()
    assert [tuple(r) for r in rows] == [("f24", "on", None)]


# --- a review's ideas are plates in place on the milestone page (f164-03) ---------------------


def test_the_milestone_page_draws_each_quoted_line_as_a_plate_where_it_stood(db_path, serve):
    what_next = "- **Factory:** first\n> Idea one text.\n- between the two\n> Idea two text.\n"
    _make_milestone_with_what_next(db_path, PROJECT, "f28", what_next)
    page = serve().get("/milestones/f28").text
    assert "&gt;" not in page
    assert page.count('class="idea factory"') == 2
    assert (
        page.index("Idea one text.") < page.index("between the two") < page.index("Idea two text.")
    )
    assert f"for {PROJECT}" in page
    assert page.count("Plant and ask the lead") == 2


def test_a_planted_idea_on_the_milestone_page_links_to_its_card(db_path, serve):
    _make_milestone_with_what_next(db_path, PROJECT, "f28", "- **Factory:**\n> Idea one text.\n")
    _make_plant_request(
        db_path,
        PROJECT,
        {"text": "Idea one text. From F28's review.", "from": "f28/1"},
        done="x",
        result="planted .softfield/cards/f166-plans.md",
    )
    page = serve().get("/milestones/f28").text
    assert 'href="/planning/f166?project=' in page
    assert "Plant and ask the lead" not in page


# --- f216-03: the page once its review is written: plates, Sign off, then folds -------------

_F187_SHEET = {
    "changed": (
        "- **Nothing should look different.** Every page shows the same clock times.\n"
        "- **The factory now writes every new time in UTC.**"
    ),
    "how_to_test": (
        "1. Open the Overview on your phone.\n2. Open the Timeline, Runs and Jobs pages."
    ),
    "done_check": (
        "- **Not yet:** the stored times at 0 not in UTC.\n"
        "- **Met:** with the zone set to Paris, `08:00+00:00` shows as 09:00."
    ),
    "decisions": "None. ADR 31 was already accepted.",
    "along_the_way": (
        "- **Also changed how a limit's reset time is read.** It returns UTC. *The review.*\n"
        "- **The dashboard's tests now run in UTC.** *The lead, on f187-02.*"
    ),
    "what_next": "- **Factory:** make the suite fit a review's 10-minute limit.",
    "later": "- A conversion that keeps failing writes a copy.\n- The old JSON state lapses.",
    "lessons": (
        "- **UK winter hides this whole class of bug.**\n"
        "- **A clock's readers change too.**\n"
        "- **A sweep by column name misses renamed values.**"
    ),
    "clogged": "- **The local model's three attempts: 34 minutes.** Fixed: a worked example.",
}

_F175_ASKS = (
    "**ADR 39: bound the run logs.** The job logs take about 800 MB. I recommend compressing"
    " logs older than 90 days."
)

_FOLDS = ["later", "findings", "lessons", "clogged", "results", "grew", "tickets", "runs"]


def _ripe_card(db_path, key: str, sheet: dict[str, str], *, costs: bool = True) -> None:
    """A ripe card ``key`` (its one ticket done, its sheet stored), with a review and the lead's
    ticket's jobs in one run, and three findings: two fixed, one left (F187's shape)."""
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(
            conn,
            pid,
            key,
            title=f"Card {key}",
            status="review",
            review_score=7,
            review_rounds=1,
            outcome="Every time the factory stores is UTC.",
            done_when="- the plan's own Done when line",
            signoff=sheet,
            started="2026-09-29T09:00:00+02:00",
        )
        ticket = metrics.upsert_ticket(
            conn,
            pid,
            f"{key}-01-clocks",
            milestone_id=m,
            kind="lead",
            state="done",
            merged_by=OPUS,
            commit="e" * 40,
            lines_changed=40,
        )
        if costs:
            run = metrics.upsert_run(conn, pid, "20260930-110000")
            _job(conn, run, m, ticket, "lead-ticket", OPUS, 1, "passed", cost_usd=1.3)
            review = _job(conn, run, m, None, "review", OPUS, 1, "passed", cost_usd=2.85)
            for n, (severity, route, resolved) in enumerate(
                (
                    ("should-fix", "local", True),
                    ("nit", "report", None),
                    ("blocking", "local", True),
                ),
                start=1,
            ):
                metrics.add_finding(
                    conn,
                    m,
                    f"F{n}",
                    job_id=review,
                    severity=severity,
                    route=route,
                    resolved=resolved,
                    summary=f"Finding {n}",
                )
    finally:
        conn.close()


def _part(page: str, name: str) -> str:
    """The raw HTML of the page's ``<section>`` or ``<details>`` with ``id="name"``."""
    match = re.search(rf'<(section|details)[^>]*\bid="{name}"[^>]*>(.*?)</\1>', page, re.S)
    assert match, f"no part {name}"
    return match.group(2)


def _gist(page: str, name: str) -> str:
    """A fold's summary line, as words."""
    match = re.search(r"<summary>(.*?)</summary>", _part(page, name), re.S)
    assert match, f"{name} has no summary"
    return _words(match.group(1))


def test_a_sheet_page_comes_in_d8_order_with_sign_off_before_what_next(db_path, serve):
    _ripe_card(db_path, "f187-utc", {**_F187_SHEET, "decisions": _F175_ASKS})
    page = serve().get("/milestones/f187-utc").text
    order = [
        'id="card-head"',
        'id="decisions"',
        'id="what-changed"',
        'id="how-to-test"',
        'id="along-the-way"',
        'id="review"',
        'id="what-next"',
        'id="behind"',
        'id="meant"',
        *(f'id="{f}"' for f in _FOLDS),
    ]
    places = [page.index(mark) for mark in order]
    assert places == sorted(places), order
    assert 'id="signoff-button"' in _part(page, "review")
    assert "Needs your answer" in _words(_part(page, "decisions"))
    assert "ADR 39: bound the run logs." in _words(_part(page, "decisions"))
    # every part is the one plate, and nothing is styled in place
    for part in ("decisions", "what-changed", "how-to-test", "along-the-way", "what-next"):
        assert re.search(rf'<section class="card-plate[^"]*" id="{part}"', page), part
    # #about is gone with a sheet; #meant replaces it
    assert 'id="about"' not in page
    assert 'id="meant"' in page
    assert "style=" not in _part(page, "review")


def test_the_nine_folds_are_closed_with_their_gists(db_path, serve):
    _ripe_card(db_path, "f187-utc", _F187_SHEET)
    page = serve().get("/milestones/f187-utc").text
    behind = re.search(r'<section[^>]*id="behind"[^>]*>(.*?)</section>', page, re.S)
    assert behind and "Behind it" in behind.group(1)
    folds = re.findall(r'<details([^>]*)\bid="([a-z-]+)"', behind.group(1))
    assert [name for _, name in folds] == ["meant", *_FOLDS]
    assert all("open" not in attrs for attrs, _ in folds)
    assert _gist(page, "meant") == "What it was meant to do Done when: 1 met · 1 not yet"
    assert _gist(page, "later") == "Left for later 2 points"
    assert _gist(page, "findings") == "What the review caught 3: 2 fixed, 1 left as it is"
    assert _gist(page, "lessons") == "Lessons and memory 3"
    assert _gist(page, "clogged") == "What clogged the line 1, with its fix"
    assert _gist(page, "results") == "What it cost $4.15, of which the review $2.85"
    assert _gist(page, "tickets") == "Tickets 1 of 1 done"
    assert _gist(page, "runs") == "Runs 1"
    assert _gist(page, "grew").startswith("Your note and how it grew Ripe")
    words = _words(page)
    for empty in ("Not written yet", "No runs.", "No savings data.", "No results yet."):
        assert empty not in words


def _count_code(db_path: Path, key: str, added: int, removed: int) -> None:
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "UPDATE tickets SET code_added = ?, code_removed = ?"
            " WHERE milestone_id = (SELECT id FROM milestones WHERE key = ?)",
            (added, removed, key),
        )
        conn.commit()
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("added", "removed", "net", "inside"),
    [
        (92, 13, "+79 lines", "+92 −13, net +79"),
        (10, 50, "−40 lines", "+10 −50, net −40"),
        (1, 0, "+1 line", "+1 −0, net +1"),
        (0, 0, "+0 lines", "+0 −0, net +0"),
    ],
)
def test_what_it_cost_says_the_code_its_merged_tickets_added(
    db_path, serve, added, removed, net, inside
):
    _ripe_card(db_path, "f187-utc", _F187_SHEET)
    _count_code(db_path, "f187-utc", added, removed)
    page = serve().get("/milestones/f187-utc").text
    assert _gist(page, "results") == f"What it cost $4.15, of which the review $2.85 · code {net}"
    assert f"Code lines {inside}" in _words(_part(page, "results"))


def test_code_lines_without_a_cost_still_draw_what_it_cost(db_path, serve):
    _ripe_card(db_path, "f188-bare", _F187_SHEET, costs=False)
    _count_code(db_path, "f188-bare", 92, 13)
    page = serve().get("/milestones/f188-bare").text
    assert _gist(page, "results") == "What it cost code +79 lines"


def test_a_card_with_no_sheet_yet_says_its_code_lines_in_its_results(db_path, serve):
    _ripe_card(db_path, "f189-growing", {})
    assert "Code lines" not in _words(serve().get("/milestones/f189-growing").text)
    _count_code(db_path, "f189-growing", 92, 13)
    page = serve().get("/milestones/f189-growing").text
    assert 'id="review-wait"' in page
    assert "Code lines +92 −13, net +79" in _words(_part(page, "results"))


def test_nothing_counted_says_no_code_lines(db_path, serve):
    _ripe_card(db_path, "f187-utc", _F187_SHEET)
    page = serve().get("/milestones/f187-utc").text
    assert _gist(page, "results") == "What it cost $4.15, of which the review $2.85"
    assert "Code lines" not in _words(page)


def test_a_fold_with_nothing_in_it_is_not_drawn(db_path, serve):
    sheet = {k: v for k, v in _F187_SHEET.items() if k not in ("later", "lessons", "clogged")}
    _ripe_card(db_path, "f188-bare", sheet, costs=False)
    page = serve().get("/milestones/f188-bare").text
    for gone in ("later", "lessons", "clogged", "findings", "runs"):
        assert f'id="{gone}"' not in page, gone
    assert 'id="grew"' in page and 'id="tickets"' in page
    assert "Not written yet" not in _words(page)


def test_a_card_that_promised_nothing_has_no_meant_fold(db_path, serve):
    """F266's shape: no Outcome, no Done when, and a sheet from before ``done_check``."""
    sheet = {k: v for k, v in _F187_SHEET.items() if k != "done_check"}
    _ripe_card(db_path, "f266-green-dot", sheet)
    _ripe_card(db_path, "f267-checked", _F187_SHEET)
    conn = metrics.open_db(db_path)
    try:
        with conn:
            conn.execute("UPDATE milestones SET outcome = NULL, done_when = NULL")
    finally:
        conn.close()
    client = serve()
    page = client.get("/milestones/f266-green-dot").text
    assert 'id="meant"' not in page
    assert 'id="behind"' in page and 'id="grew"' in page
    # its Done when as of now is enough to draw the fold
    assert "as of now" in _part(client.get("/milestones/f267-checked").text, "meant")


def test_a_fold_whose_text_is_not_in_bullets_shows_its_name_alone(db_path, serve):
    _ripe_card(db_path, "f189-prose", {**_F187_SHEET, "later": "Nothing much, all in one line."})
    page = serve().get("/milestones/f189-prose").text
    assert _gist(page, "later") == "Left for later"


def test_done_when_as_of_now_replaces_the_plan_s_and_falls_back_to_it(db_path, serve):
    _ripe_card(db_path, "f187-utc", _F187_SHEET)
    _ripe_card(db_path, "f190-old", {k: v for k, v in _F187_SHEET.items() if k != "done_check"})
    # With a sheet, #about is gone; the content moved to #meant
    meant = _words(_part(serve().get("/milestones/f187-utc").text, "meant"))
    assert "Done when, as of now" in meant
    assert "Not yet: the stored times at 0 not in UTC." in meant
    assert "the plan's own Done when line" not in meant
    # a sheet without done_check: the plan's Done when, and no gist
    page = serve().get("/milestones/f190-old").text
    old = _words(_part(page, "meant"))
    assert "as of now" not in old
    assert "the plan's own Done when line" in old
    assert _gist(page, "meant") == "What it was meant to do"
    assert "Not yet · from Done when" not in page


def test_not_yet_lines_head_what_changed(db_path, serve):
    check = (
        "- **Not yet:** the `<b>` times\n  in UTC.\n"
        "- **Your check:** the page.\n"
        "- **Not yet:** the second."
    )
    _ripe_card(db_path, "f187-utc", {**_F187_SHEET, "done_check": check})
    changed = _part(serve().get("/milestones/f187-utc").text, "what-changed")
    words = _words(changed)
    assert words.index("Not yet · from Done when") < words.index("Nothing should look different")
    assert "the <b> times in UTC." in words
    assert "the second." in words
    assert "the page." not in words
    assert "<b> times" not in changed  # escaped


def test_not_yet_lines_show_without_changed_and_no_block_without_them(db_path, serve):
    only = {k: v for k, v in _F187_SHEET.items() if k != "changed"}
    _ripe_card(db_path, "f187-utc", only)
    _ripe_card(db_path, "f190-met", {**_F187_SHEET, "done_check": "- **Met:** all of it."})
    client = serve()
    assert "the stored times at 0" in _words(
        _part(client.get("/milestones/f187-utc").text, "what-changed")
    )
    met = client.get("/milestones/f190-met").text
    assert "Not yet · from Done when" not in met
    assert _gist(met, "meant") == "What it was meant to do Done when: 1 met"


def test_a_decisions_starting_none_shows_no_plate(db_path, serve):
    """F187's "None. …" draws nothing, whatever its case; F175's question shows."""
    _ripe_card(db_path, "f187-utc", _F187_SHEET)
    _ripe_card(db_path, "f191-lower", {**_F187_SHEET, "decisions": "none waiting."})
    client = serve()
    for key in ("f187-utc", "f191-lower"):
        page = client.get(f"/milestones/{key}").text
        assert 'id="decisions"' not in page, key
        assert "Needs your answer" not in page, key


def test_what_the_review_caught_and_what_it_cost_draw_the_database_rows(db_path, serve):
    _ripe_card(db_path, "f187-utc", _F187_SHEET)
    page = serve().get("/milestones/f187-utc").text
    caught = re.findall(r"<tr>(.*?)</tr>", _part(page, "findings"), re.S)
    rows = [[_words(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for r in caught]
    assert rows == [
        ["blocking", "Finding 3", "fixed"],
        ["should-fix", "Finding 1", "fixed"],
        ["nit", "Finding 2", "left"],
    ]
    cost = _words(_part(page, "results"))
    assert "The review $2.85" in cost and "The lead's tickets $1.30" in cost
    assert "Review score 7.0/10" in cost and "Review rounds 1" in cost
    # no developer lines: no savings; no separate Findings, Results or Savings parts
    assert 'id="savings"' not in page
    assert "Findings by severity" not in page
    assert page.count('id="results"') == 1 and page.count('id="findings"') == 1


def test_savings_show_in_what_it_cost_only_with_developer_lines(milestone_detail_client):
    """f1's developer merged 100 lines: its savings are in What it cost."""
    page = milestone_detail_client.get("/milestones/f1").text
    cost = _part(page, "results")
    assert 'id="savings"' in cost
    assert "$1.50" in _words(cost) and "-$2.70" in _words(cost)
    assert "Developers, first time 1 of 2" in _words(cost)


def test_a_card_with_no_sheet_draws_as_before(milestone_detail_client):
    page = milestone_detail_client.get("/milestones/f10").text
    ids = re.findall(r'<section[^>]*\bid="([a-z-]+)"', page)
    assert ids == [
        "about",
        "grew",
        "review-wait",
        "results",
        "savings",
        "tickets",
        "runs",
        "findings",
    ]
    assert "<details" not in page.split('id="grew"')[1]


def test_the_sheet_page_has_no_sideways_scroll_on_a_phone_and_folds_open_without_script(
    page, db_path, serve
):
    _ripe_card(db_path, "f187-utc", {**_F187_SHEET, "decisions": _F175_ASKS})
    page.set_viewport_size(PHONE)
    client = serve()
    # tapping a fold needs no script: plain <details>, nothing listening on them
    behind = _part(client.get("/milestones/f187-utc").text, "behind")
    assert "<script" not in behind and "hx-" not in behind
    assert not re.search(r"\son[a-z]+=", behind)
    open_page(page, client, "/milestones/f187-utc")
    page.evaluate("() => document.fonts.ready")
    problems = layout_problems(page)
    assert problems == [], "\n".join(problems)
    fold = page.locator("#findings")
    assert fold.get_attribute("open") is None
    fold.locator("summary").click()
    assert fold.get_attribute("open") == ""
    assert page.locator("#findings table").is_visible()
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]


def _make_milestone_with_lessons(db_path, project_name, key, lessons):
    """Create a milestone with a signoff sheet containing a lessons section."""
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, project_name)
        if pid is None:
            pid = metrics.upsert_project(conn, project_name)
        metrics.upsert_milestone(
            conn,
            pid,
            key,
            title=f"Milestone {key}",
            status="in progress",
            signoff={"lessons": lessons},
        )
    finally:
        conn.close()
    return db_path


def test_a_sheet_whose_lessons_hold_a_remember_shows_one_memory_plate(db_path):
    """A sheet whose lessons hold \"> Remember (you): Keep a replan ticket
    after any chain of moves.\" shows one memory plate with Keep and Drop, and no
    Plant idea for it."""
    from factory_dashboard.markup import _to_html
    from factory_dashboard.sheet import review_ideas, sheet_memories

    lessons = (
        "- The replan after the first two moves corrected five of the later tickets.\n"
        "> Remember (you): Keep a replan ticket after any chain of moves.\n"
    )
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        ideas = review_ideas(conn, PROJECT, "f1")
        assert len(ideas) == 0, "memory lines should not appear as ideas"

        memories = sheet_memories({"lessons": lessons}, "f1")
        assert len(memories) == 1
        mem = memories[0]
        assert mem.verb == "remember"
        assert mem.scope == "you"
        assert "Keep a replan ticket" in mem.text

        html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        assert 'class="idea memory"' in html, "memory plate not rendered"
        assert 'class="verb"' in html, "verb not in tag"
        assert _button_labels(html) == [
            "Remember",
            "Edit",
            "Cancel",
            "Ask the lead",
            "Send",
            "Cancel",
            "Drop it",
        ]
        # No idea plate for the memory line
        assert 'class="idea factory"' not in html
        assert 'class="idea product"' not in html
        # On a review the "from …" is plain words, not a link
        from_span = re.search(r'<span class="from">(.*?)</span>', html, re.S)
        assert from_span, "from span not found"
        assert "<a href=" not in from_span[1], "from should not be a link on a review"
        assert "from F1&#39;s review" in from_span[1]
    finally:
        conn.close()


def _button_labels(plate: str) -> list[str]:
    """Every button's whole text, in the order drawn."""
    return [" ".join(t.split()) for t in re.findall(r"<button\b[^>]*>(.*?)</button>", plate, re.S)]


@pytest.fixture
def owned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """This machine's folder, with an owner.md of the test's own; the file."""
    folder = tmp_path / "machine"
    folder.mkdir()
    (folder / "factory.toml").write_text(MACHINE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(folder / "factory.toml"))
    path = folder / "owner.md"
    path.write_text(
        "- **CPU temperature:** about 90 °C is accepted.\n"
        "- the old words, and more after them\n"
        "- **Planning sessions:** start by hand\n",
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize("refused", [False, True], ids=["waiting", "refused"])
@pytest.mark.parametrize(
    ("line", "label", "editable"),
    [
        ("> Remember (you): answer from the code", "Remember", True),
        ("> Forget (you): CPU temperature", "Forget", False),
        ("> Change (you): the old words → the new words", "Use the new line", True),
    ],
    ids=["remember", "forget", "change"],
)
def test_a_memory_plates_buttons_read_its_verb_or_use_the_new_line(
    db_path, owned, line, label, editable, refused
):
    """F180-18, F436 D5: the main button reads the verb, a Change's "Use the new line",
    ``… again`` once refused, never Keep."""
    from factory_dashboard.card import memory_plate
    from runner import memory

    [s] = memory.suggestions(line, "backfill")
    state = memory.REFUSED + "old text" if refused else memory.WAITING
    conn = metrics.open_db(db_path)
    try:
        plate = memory_plate(s, state, PROJECT, conn)
    finally:
        conn.close()
    main = f"{label} again" if refused else label
    edit = ["Edit", "Cancel"] if editable else []
    assert _button_labels(plate) == [main, *edit, "Ask the lead", "Send", "Cancel", "Drop it"]
    # F435 D5: "Drop…" is last, a fold holding the box and "Drop it"
    fold = re.search(r'<details class="no" data-view>(.*?)</details>\s*</div>', plate, re.S)
    assert fold, "no Drop… fold at the end of the buttons"
    assert "<summary>Drop…</summary>" in fold[1]
    assert 'placeholder="Why not? (optional)"' in fold[1]


def _plate(db_path, line: str, state: str) -> str:
    """The plate of one suggestion line, in ``state``."""
    from factory_dashboard.card import memory_plate
    from runner import memory

    [s] = memory.suggestions(line, "backfill")
    conn = metrics.open_db(db_path)
    try:
        return memory_plate(s, state, PROJECT, conn)
    finally:
        conn.close()


def _boxes(plate: str) -> dict[str, str]:
    """The words of the "Now" and "Would become" boxes, as HTML, by their caption."""
    found = re.findall(
        r'<span class="cap">([^<]*)</span>\s*<(span|q) class="words[^"]*">(.*?)</\2>', plate, re.S
    )
    return {caption: words for caption, _, words in found}


@pytest.mark.parametrize("state", ["waiting", "refused: a hook said no", "on its way"])
def test_a_change_shows_the_whole_line_now_and_the_one_it_would_become(db_path, owned, state):
    plate = _plate(
        db_path, "> Change (you): the old words → the old words, and less after them", state
    )
    assert _boxes(plate) == {
        "Now": "the old words, and <del>more</del> after them",
        "Would become": "the old words, and <ins>less</ins> after them",
    }
    assert 'class="words old"' in plate


@pytest.mark.parametrize("found", [True, False], ids=["found", "lost"])
def test_a_bullet_in_the_suggestion_is_not_a_new_word(db_path, owned, found):
    """As the report of 2026-12-14 wrote its Change: the runner drops the bullets (F436's
    review)."""
    if not found:
        owned.write_text("", encoding="utf-8")
    line = "> Change (you): - the old words → - the old words, and less after them"
    assert _boxes(_plate(db_path, line, "waiting")) == (
        {
            "Now": "the old words, and <del>more</del> after them",
            "Would become": "the old words, and <ins>less</ins> after them",
        }
        if found
        else {
            "Now": "<del>the old words …</del>",
            "Would become": "the old words, and less after them",
        }
    )


def test_a_forget_strikes_the_whole_line_that_goes(db_path, owned):
    plate = _plate(db_path, "> Forget (you): the old words", "waiting")
    assert _boxes(plate) == {"Now": "<del>the old words, and more after them</del>"}
    assert "<q>" not in plate and "<ins>" not in plate


@pytest.mark.parametrize("verb", ["Change", "Forget"])
@pytest.mark.parametrize("refused", [False, True], ids=["waiting", "refused"])
def test_a_line_that_cant_be_found_says_so_and_offers_nothing_that_would_fail(
    db_path, owned, verb, refused
):
    """F436 D6."""
    words = "Gone **since** → the new words" if verb == "Change" else "Gone **since**"
    reason = 'no line starts with "Gone **since**"'
    state = f"refused: {reason}" if refused else "waiting"
    plate = _plate(db_path, f"> {verb} (you): {words}", state)
    boxes = _boxes(plate)
    assert boxes.pop("Now") == "<del>Gone <strong>since</strong> …</del>"
    assert boxes == ({"Would become": "the new words"} if verb == "Change" else {})
    said = html.unescape(plate)
    assert said.count(reason) == 1 and f"Can't be done: {reason}" in said
    assert "refused:" not in said
    assert _button_labels(plate) == ["Ask the lead", "Send", "Cancel", "Drop it"]
    assert "data-editing" not in plate


@pytest.mark.parametrize("state", ["kept", "dropped"])
@pytest.mark.parametrize("verb", ["Change", "Forget"])
def test_a_kept_or_dropped_plate_shows_the_old_lines_start(db_path, owned, verb, state):
    """The file has moved on: no boxes, and nothing is looked up."""
    words = "Gone since → the new words" if verb == "Change" else "Gone since"
    plate = _plate(db_path, f"> {verb} (you): {words}", state)
    assert '<del class="old">Gone since …</del>' in plate
    assert _boxes(plate) == {} and "Can&#39;t be done" not in plate
    assert ("<q>the new words</q>" in plate) == (verb == "Change")


@pytest.mark.parametrize("found", [True, False], ids=["found", "lost"])
def test_a_lines_html_is_text_on_the_plate(db_path, owned, found):
    """The file's line and the suggestion's words are never tags."""
    owned.write_text("- <img src=x> stays\n" if found else "", encoding="utf-8")
    plate = _plate(db_path, "> Change (you): <img src=x> → <script>alert(1)</script>", "waiting")
    assert "<img" not in plate and "<script" not in plate
    assert "&lt;img" in plate and "&lt;script&gt;" in plate


def test_a_refused_plate_says_why_and_can_be_kept_again_or_dropped(db_path, owned):
    """The review of F180: a refused line vanished from the Memory page without its reason.
    Its words render as the sheet's do, not as raw ``**``."""
    from factory_dashboard.card import memory_plate
    from runner import memory

    line = "> Change (you): **Planning sessions:** → **Planning sessions** start from `/planning`"
    [s] = memory.suggestions(line, "backfill")
    conn = metrics.open_db(db_path)
    try:
        plate = memory_plate(s, memory.REFUSED + 'no line starts with "**Planning"', PROJECT, conn)
        assert "refused: no line starts with" in plate
        assert ">Use the new line again</button>" in plate and ">Drop it</button>" in plate
        # the two lines are compared as plain words (F436 D3)
        assert "**" not in "".join(_boxes(plate).values()) and len(_boxes(plate)) == 2
        kept = memory_plate(s, memory.KEPT, PROJECT, conn)
        assert "<button" not in kept and ">kept<" in kept
    finally:
        conn.close()


def test_keep_hx_vals_parses_as_remember_with_factory_project(db_path):
    """Keep's ``hx-vals`` parse as JSON with kind ``remember``, the line's id,
    ``keep: true`` and the factory's project."""
    from factory_dashboard.markup import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (you): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        memories = sheet_memories({"lessons": lessons}, "f1")
        page_html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        # Extract the main button's hx-vals
        go_match = re.search(
            r'<button[^>]*class="btn go"[^>]*hx-vals=\'(.*?)\'[^>]*>[^<]*</button>',
            page_html,
            re.S,
        )
        assert go_match, "go button not found"
        vals = json.loads(html.unescape(go_match.group(1)))
        assert vals["kind"] == "remember"
        assert vals["subject"] == "f1/r1"
        inner = json.loads(vals["value"])
        assert inner["keep"] is True
        assert inner["verb"] == "remember"
        assert inner["scope"] == "you"
        assert vals["project"] == PROJECT
    finally:
        conn.close()


def test_drop_hx_vals_parses_as_remember_with_keep_false(db_path):
    """Drop's ``hx-vals`` parse as JSON with kind ``remember``, the line's id
    and ``keep: false``."""
    from factory_dashboard.markup import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (engineering): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        memories = sheet_memories({"lessons": lessons}, "f1")
        page_html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        # Extract the Drop button's hx-vals
        drop_match = re.search(
            r'<button[^>]*class="btn plain"[^>]*hx-vals=\'(.*?)\'[^>]*>Drop it</button>',
            page_html,
            re.S,
        )
        assert drop_match, "Drop button not found"
        vals = json.loads(html.unescape(drop_match.group(1)))
        assert vals["kind"] == "remember"
        assert json.loads(vals["value"])["keep"] is False
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("result", "done", "shown"),
    [
        (None, None, "On its way"),
        ("kept in ~/owner.md", "2026-01-01", "kept"),
        ("dropped", "2026-01-01", "Dropped"),
    ],
)
def test_a_memory_plate_shows_its_state_without_buttons(db_path, result, done, shown):
    """An open request shows the plate on its way (dashed); a kept or dropped one shows its
    state, without buttons. A refused one keeps them: the review of F180's test above."""
    from factory_dashboard.markup import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (you): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        rid = metrics.add_request(conn, pid, "remember", "f1/r1", "{}", "2026-01-01")
        if done:
            metrics.finish_request(conn, rid, done, result or "")
        conn.commit()
        page = _to_html(
            lessons,
            memories=iter(sheet_memories({"lessons": lessons}, "f1")),
            conn=conn,
            factory_project=PROJECT,
        )
        assert shown in page
        assert _button_labels(page) == []
        assert ("on-its-way" in page) == (done is None)
    finally:
        conn.close()


@pytest.mark.parametrize("why", ['only <b>one</b> "case"', ""], ids=["reason", "none"])
def test_a_dropped_plate_on_the_review_is_grey_and_says_why(page, db_path, why):
    client = _memory_client(db_path)
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        value = {"keep": False, "verb": "remember", "scope": "you", "text": "x", "why": why}
        rid = metrics.add_request(conn, pid, "remember", "f180/r1", json.dumps(value), "2026-01-01")
        metrics.finish_request(conn, rid, "2026-01-01", "dropped")
    finally:
        conn.close()
    open_page(page, client, "/milestones/f180-mem")
    page.locator("#lessons > summary").click()
    plate = page.locator("#memory-f180-r1")
    assert "declined" in (plate.get_attribute("class") or "")
    said = plate.locator(".verdict").inner_text()
    assert said.lower().split("\n")[0] == "dropped"
    assert plate.locator(".verdict q").all_inner_texts() == ([f"“{why}”"] if why else [])
    assert plate.locator(".verdict b").count() == 0
    assert plate.locator("button, summary, .done-note").count() == 0
    assert dropped_looks(plate) == {
        "grey": True,
        "sunk": True,
        "muted": True,
        "struck": True,
        "words": 1,
    }


def test_an_engineering_remember_tag_names_engineering_md(db_path):
    """A ``> Remember (engineering): …`` plate's tag reads ``engineering.md``."""
    from factory_dashboard.markup import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (engineering): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        memories = sheet_memories({"lessons": lessons}, "f1")
        page_html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        assert "engineering.md" in page_html
        assert 'class="idea memory"' in page_html
    finally:
        conn.close()


def test_a_project_scope_remember_posts_to_that_project(db_path):
    """A ``> Remember (travel-companion): …`` plate posts to ``travel-companion``
    and its tag names ``project.md``."""
    from factory_dashboard.markup import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (travel-companion): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        memories = sheet_memories({"lessons": lessons}, "f1")
        assert len(memories) == 1
        assert memories[0].scope == "travel-companion"

        page_html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        # Extract the main button's hx-vals
        go_match = re.search(
            r'<button[^>]*class="btn go"[^>]*hx-vals=\'(.*?)\'[^>]*>[^<]*</button>',
            page_html,
            re.S,
        )
        assert go_match, "go button not found"
        vals = json.loads(html.unescape(go_match.group(1)))
        assert vals["kind"] == "remember"
        assert vals["project"] == "travel-companion"
        assert "project.md" in page_html
    finally:
        conn.close()


REMEMBER_LESSON = "> Remember (you): Keep a replan ticket after any chain of moves.\n"


def _memory_client(db_path) -> TestClient:
    """``db_path`` with ``f180-mem``, whose sheet's lessons hold one Remember line for you."""
    from factory_dashboard.app import create_app, get_now

    _make_milestone_with_lessons(db_path, PROJECT, "f180-mem", REMEMBER_LESSON)
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_a_remember_plate_on_the_review_page_shows_its_tag(db_path):
    """F180-17: the review page itself, ``/milestones/<key>``, draws the plate in its
    lessons; the tag reads exactly ``Remember · you · owner.md`` and Keep posts ``remember``
    to the factory's project."""
    response = _memory_client(db_path).get("/milestones/f180-mem")
    assert response.status_code == 200
    # the plate holds a fold of its own ("Drop…"), so the lessons' fold ends after it
    lessons = re.search(r'<details id="lessons">(.*)</details>', response.text, re.S)
    assert lessons, "no lessons fold on the page"
    plates = re.findall(
        r'<div class="idea memory"[^>]*>.*?<span class="done-note"', lessons[1], re.S
    )
    assert len(plates) == 1
    tag = re.search(r'<span class="tag">(.*?)</span>\s*<q>', plates[0], re.S)
    assert tag
    assert " ".join(re.sub(r"<[^>]+>", "", tag[1]).split()) == "Remember · you · owner.md"
    keep = re.search(r"hx-vals='([^']*)'[^>]*>[^<]*</button>", plates[0], re.S)
    assert keep
    vals = json.loads(html.unescape(keep[1]))
    assert (vals["kind"], vals["subject"], vals["project"]) == ("remember", "f180/r1", PROJECT)


def test_pressing_keep_on_a_memory_plate_stores_it_and_shows_it_on_its_way(page, db_path):
    """F180-17, in Chromium on the review page: Keep stores one open ``remember`` request
    whose value keeps it; the plate turns on its way, its buttons gone, its line shown."""
    client = _memory_client(db_path)
    open_page(page, client, "/milestones/f180-mem")
    page.locator("#lessons > summary").click()
    plate = page.locator("#memory-f180-r1")
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        plate.locator(".actions .btn.go[data-press]").click()
    assert "on-its-way" in (plate.get_attribute("class") or "")
    assert plate.locator(".actions").count() == 0
    assert plate.locator(".way").is_visible()
    assert plate.locator(".way").inner_text().startswith("On its way")
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute(
            "SELECT p.name, r.subject, r.value, r.done FROM owner_requests r"
            " JOIN projects p ON p.id = r.project_id WHERE r.kind = 'remember'"
        ).fetchall()
    finally:
        conn.close()
    assert [(r[0], r[1], r[3]) for r in rows] == [(PROJECT, "f180/r1", None)]
    assert json.loads(rows[0][2])["keep"] is True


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
