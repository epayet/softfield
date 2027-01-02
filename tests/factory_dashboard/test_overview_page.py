"""Tests for ``factory_dashboard.overview_page``: what one request of the Overview builds
(F228), and the light poll of every other page (F324 D7)."""

import re
from datetime import timedelta
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.queue import NO_PLAN
from runner import metrics
from tests.factory_dashboard.conftest import NOW, OTHER, PROJECT, open_page
from tests.factory_dashboard.test_overview import (
    _live_facts,
    _plan,
    _status,
    planning_tab,
    section,
    section_raw,
)
from tests.layout import PHONE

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


class _ListItems(HTMLParser):
    """Each ``<li>``'s direct parent tag and its words, in the page's order."""

    VOID = frozenset({"br", "hr", "img", "input", "link", "meta", "source", "wbr"})

    def __init__(self) -> None:
        super().__init__()
        self.open: list[str] = []
        self.parents: list[str] = []
        self.words: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "li":
            self.parents.append(self.open[-1] if self.open else "")
            self.words.append("")
        if tag not in self.VOID:
            self.open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in self.open:
            del self.open[len(self.open) - 1 - self.open[::-1].index(tag) :]

    def handle_data(self, data: str) -> None:
        if "li" in self.open:
            self.words[-1] += data


def test_next_in_line_li_sits_directly_in_ol_and_no_empty_n_spans(client, db_path):
    """F81-12: every <li> of Next in line, a fast lane row's too, sits directly in an
    <ol>/<ul>, with no empty .n span, and neither it nor the running readouts hold an empty
    <small>."""
    from runner.dispatch import PlanLine

    lane = PlanLine(
        PROJECT, "ticket", "f1-99-lane", "", "lead", "lane", None, "fast lane", "f1"
    )  # fmt: skip
    _plan(db_path, (PROJECT, "f1-05-first"), (PROJECT, "f1-06-second"), extra=(lane,))
    html = client.get("/").text
    queue_section = section_raw(html, "queue")
    items = _ListItems()
    items.feed(queue_section)
    assert len(items.parents) == 3, items.words
    assert any("f1-99-lane" in words for words in items.words), items.words
    assert set(items.parents) <= {"ol", "ul"}, f"<li> outside a list: {items.parents}"
    # The running job's readouts are on the page, difficulty's among them
    now_section = section_raw(html, "now")
    assert "<span>Difficulty</span>" in now_section
    for part in (queue_section, now_section):
        empty_small = re.findall(r"<small\b[^>]*>\s*</small>|<small\b[^>]*/>", part)
        assert not empty_small, f"empty <small> tags found: {empty_small}"
    empty_n = re.findall(r'<span class="n">\s*</span>', queue_section)
    assert not empty_n, f"empty .n spans found: {empty_n}"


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
    # Ordered Next in line rows: number, id, who, card on the first line; goal on the second
    next_in_line = queue_section.split("Next in line", 1)[1]
    first = re.search(r"1 f1-01-alpha · the lead · F1", next_in_line)
    second = re.search(r"2 f1-02-beta · a developer · F1", next_in_line)
    assert first and second and first.start() < second.start()
    # The goal appears on its own line after the first line's content
    assert "Alpha title" in queue_section and "Beta title" in queue_section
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
    assert re.search(r"\b2 f1-99-lane", next_in_line)
    assert re.search(r"\b3 f1-98-go", next_in_line)
    assert re.search(r"after f199 merged", next_in_line)
    assert re.search(r"Lane ticket\.", next_in_line)
    assert re.search(r"Go ticket\.", next_in_line)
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
    from factory_dashboard.overview import ready_count

    conn = metrics.open_db(db_path)
    try:
        # The base fixture has no ready tickets; add two for this test
        project = metrics.upsert_project(conn, PROJECT)
        m1 = metrics.upsert_milestone(conn, project, "f1", verdict="ready")
        for name in ("f1-05-first", "f1-06-second"):
            metrics.upsert_ticket(
                conn, project, name, milestone_id=m1, kind="developer", state="ready"
            )
        assert ready_count(conn, PROJECT) == 2
    finally:
        conn.close()
    client = serve()
    for path in ("/", "/live"):
        html = client.get(path).text
        assert section(html, "queue") == f"Queue {NO_PLAN}", path
        raw = section_raw(html, "queue")
        assert "<li" not in raw and 'href="/queue"' not in raw, path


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


def test_an_early_ticket_shows_its_card_name_on_the_overview_queue(serve, db_path):
    """f440-27: a ticket with early_for shows its card name alongside the wait reason."""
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
                        early_for="f1-02-beta",
                    ),
                ),
            ),
        )
    finally:
        conn.close()
    html = serve().get("/").text
    queue_section = section(html, "queue")
    assert "early: f1-02-beta waits for it" in queue_section
    assert "F1" in queue_section


def open_queue(
    page,
    client: TestClient,
    db_path: Path,
    *rows: tuple[str, str, str | None, str | None],
    size: dict[str, int] = PHONE,
) -> None:
    """The Overview at ``size``, its plan one ticket per (ticket, goal, card, early_for)."""
    from runner.dispatch import FactoryPlan, PlanLine

    belt = tuple(
        PlanLine(PROJECT, "ticket", t, goal, "lead", "go", None, "goes", card, early_for=early)
        for t, goal, card, early in rows
    )
    conn = metrics.open_db(db_path)
    try:
        metrics.store_queue_plan(conn, FactoryPlan(NOW, 0, "Over pace.", (), belt))
    finally:
        conn.close()
    page.set_viewport_size(size)
    open_page(page, client, "/")


@pytest.mark.parametrize("size", [PHONE, {"width": 1200, "height": 800}], ids=["390", "1200"])
def test_a_queue_goal_is_one_cut_line_as_wide_as_its_first_line(
    page, serve, db_path, size: dict[str, int]
):
    """f440-39: measured on a waiting row and on the row at work."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(
            conn, project, "r1", command="milestone f1", heartbeat=NOW.isoformat()
        )
        f1 = metrics.upsert_milestone(conn, project, "f1")
        ticket = metrics.upsert_ticket(conn, project, "f1-01", milestone_id=f1, state="running")
        metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="lead-ticket",
            agent="claude-opus",
            attempt=1,
            started=NOW.isoformat(),
        )
    finally:
        conn.close()
    long = "g" * 300
    open_queue(
        page,
        serve(live=False),
        db_path,
        ("f1-01", long, "f1", None),
        ("f1-02", long, "f1", None),
        ("f1-03", "g" * 60, "f1", None),
        ("f1-04", "", "f1", None),
        size=size,
    )
    rows = page.locator("#queue .belt li")
    assert "at-work" in rows.nth(0).get_attribute("class")
    assert "at-work" not in rows.nth(1).get_attribute("class")
    for row in (rows.nth(0), rows.nth(1)):
        goal = row.locator(".goal")
        g, h = goal.bounding_box(), row.locator(".row-header").bounding_box()
        assert abs(g["x"] - h["x"]) < 1
        assert abs(g["width"] - h["width"]) < 1
        assert g["height"] < 24
        assert goal.evaluate("el => el.scrollWidth > el.clientWidth")
        assert goal.evaluate("el => getComputedStyle(el).textOverflow") == "ellipsis"
        assert goal.get_attribute("title") == long
    assert rows.nth(3).locator(".goal").count() == 0
    if size == PHONE:
        assert rows.nth(1).bounding_box()["height"] == rows.nth(2).bounding_box()["height"]
        assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]


def test_an_early_queue_row_names_its_card_only_when_it_has_one(page, serve, db_path):
    """f440-39: read from each row, not from the whole page."""
    open_queue(
        page,
        serve(live=False),
        db_path,
        ("f1-01", "A goal.", None, "f1-09"),
        ("f1-02", "A goal.", "f1", "f1-09"),
    )
    bare, carded = page.locator("#queue .belt li").all_inner_texts()
    assert "early: f1-09 waits for it" in bare and "NONE" not in bare
    assert "early: f1-09 waits for it · F1" in carded
