"""The queue page (F279 D6, f279-03): the whole factory's line from the runner's stored plan."""

import inspect
import json
import re
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from html import unescape
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Route

from factory_dashboard.queries import local
from factory_dashboard.queue import BUILT, NO_ROW, WAY, Pending, build, lit_plan, live_jobs, pending
from runner import metrics
from runner.dispatch import CHECKPOINT, PLANNER, REVIEW, WHY_HERE, FactoryPlan, PlanLine
from runner.requests import (
    ACCEPT_ADR,
    APPROVE_PLAN,
    ARCHIVE,
    CHANGE,
    DROP_SEED,
    NEW_PROJECT,
    PAUSE,
    PLAN_MESSAGE,
    PLANT,
    QUEUE,
    REJECT,
    RESERVE,
    RUN_NOW,
    SEND_BACK,
    SET_ASIDE,
    SIGNOFF,
)
from tests.factory_dashboard.conftest import NOW, OTHER, PROJECT, open_page, poll

AT = datetime(2026, 10, 2, 11, 40, tzinfo=UTC)
SENTENCE = "Over pace: developers first, the lead when nothing else can."
FACTS = ("Claude's week 82% used, today's pace 42%", "2 developer tickets can go now, about 35 min")

LINES = (
    PlanLine(
        PROJECT,
        "checkpoint",
        "f199-let-s-improve-the-factory-floor",
        "after f199-06-fix-map-taps and f199-07-fix-map-taps-tests merged",
        None,
        "jobs",
        None,
        WHY_HERE[CHECKPOINT],  # a job's reason is the rule that puts it there (F386 D1)
        "f199",
    ),
    PlanLine(
        PROJECT,
        "review",
        "f279-i-would-like-to-be-able",
        "F279's tickets are all done",
        None,
        "waits",  # a job that can't go keeps its place and is in Waits (F355 D1)
        "waits until Fri 2 Oct 17:00",
        WHY_HERE[REVIEW],
        "f279",
    ),
    PlanLine(
        OTHER,
        "ticket",
        "m8-08-trip-by-hand",
        "The owner adds a trip by hand.",
        "developer",
        "go",
        None,
        "place 1, developer ticket",
        "m8",
    ),
    PlanLine(
        PROJECT,
        "ticket",
        "f132-02-overview-live",
        "The Overview's live part.",
        "lead",
        "go",
        "goes when nothing else can (Claude's week over its pace)",
        "early for f199-01-the-map, lead ticket",
        "f132",
        "f199-01-the-map",
        ("files: factory_dashboard/gone.py doesn't exist",),
    ),
    PlanLine(
        PROJECT,
        "ticket",
        "f132-05-floor",
        "The floor is the whole factory's.",
        "lead",
        "waits",
        "waiting on f132-02-overview-live",
        "place 2, lead ticket",
        "f132",
    ),
    PlanLine(
        PROJECT,
        "ticket",
        "f199-01-the-map",
        "A map of the factory.",
        "lead",
        "waits",
        "waiting on f132-02-overview-live, f132-05-floor",
        "place 3, lead ticket",
        "f199",
    ),
    PlanLine(
        PROJECT,
        "ticket",
        "f9-01-held",
        "Something held.",
        "developer",
        "waits",
        "waits for f8's sign-off",
        "place 4, developer ticket",
        "f9",
    ),
)


def store(db_path: Path, lines: tuple[PlanLine, ...] = LINES) -> None:
    conn = metrics.open_db(db_path)
    try:
        metrics.store_queue_plan(conn, FactoryPlan(AT, 0, SENTENCE, FACTS, lines))
    finally:
        conn.close()


def text(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def row(html: str, n: int) -> str:
    """Row ``n``'s whole list item, its details included."""
    found = re.search(rf'<li class="[^"]+" id="row-{n}">(.*?)</details></li>', html, re.S)
    assert found, f"no row {n}"
    return found.group(1)


def section(html: str, id: str) -> str:
    found = re.search(rf'<ol class="rows" id="{id}">(.*?)\n</ol>\n</div>', html, re.S)
    assert found, f"no {id}"
    return found.group(1)


def test_the_page_shows_the_plans_sentence_facts_and_time(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    html = serve().get("/queue").text
    mode = re.search(r'<div class="mode" id="q-mode">(.*?)</ul>', html, re.S)
    assert mode
    assert text(mode.group(1)) == f"What drives the order now {SENTENCE} {FACTS[0]} {FACTS[1]}"
    assert f"worked out at {local(AT).strftime('%H:%M')}, the runner's last pick" in html


def queue_plate(html: str) -> str:
    found = re.search(r'<div class="page-plate">(.*?)</p>\s*</div>', html, re.S)
    assert found, "no page plate with a note"
    return found.group(1)


def test_the_page_opens_with_the_plate_its_three_counts_and_its_note(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    html = serve().get("/queue").text
    at = local(AT).strftime("%H:%M")
    assert text(queue_plate(html)) == (
        f"The queue 5 tickets 2 can go 4 wait worked out at {at},"
        " the runner's last pick · refreshes every 30 s"
    )
    assert 'id="q-readouts"' not in html
    assert html.count("<h1") == 1


def test_the_refresh_updates_the_plates_counts(
    page, db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    open_queue(page, serve())
    counts = page.locator("#queue-live .page-plate > div b")
    before = counts.all_inner_texts()
    store(db_path, LINES[:3])
    refresh(page)
    assert counts.all_inner_texts() != before
    assert counts.all_inner_texts()[0] == "1"


@pytest.mark.parametrize("width", [390, 1200])
def test_the_plate_with_its_counts_is_low_and_fits(
    page, db_path: Path, serve: Callable[..., TestClient], width: int
) -> None:
    lines = tuple(
        PlanLine(PROJECT, "ticket", f"f9-{n}", "A.", "lead", "go", None, "place", "f9")
        for n in range(124)
    )
    store(db_path, lines)
    page.set_viewport_size({"width": width, "height": 800})
    open_page(page, serve(live=False), "/queue")
    assert page.locator(".page-plate").bounding_box()["height"] <= (72 if width == 390 else 90)
    assert page.evaluate("document.documentElement.scrollWidth") <= width


def test_the_rows_are_numbered_in_the_plans_order_with_plate_who_card_and_why(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    html = serve().get("/queue").text
    first = text(row(html, 1))
    assert first.startswith(f"1 {PROJECT} checkpoint · f199-let-s-improve-the-factory-floor")
    # a job's summary shows its title, then the rule that puts it there (F386 D1)
    assert text(row(html, 2)).startswith(
        f"2 {PROJECT} review · f279-i-would-like-to-be-able F279's tickets are all done a job ·"
        " F279 · queued jobs go before the tickets · waits until Fri 2 Oct 17:00"
    )
    trip = row(html, 3)
    assert text(trip).startswith(
        f"3 {OTHER} m8-08-trip-by-hand The owner adds a trip by hand. a developer · M8 · place 1"
    )
    assert re.search(r'<li class="developer" id="row-3">', html)
    lead = text(row(html, 4))
    assert lead.startswith(f"4 {PROJECT} f132-02-overview-live The Overview's live part. the lead")
    # the order: jobs before what can go, in the plan's numbering
    go = text(section(html, "q-go"))
    assert go.index("m8-08-trip-by-hand") < go.index("f132-02-overview-live")
    assert "f132-05-floor" not in go


def test_an_opened_ticket_row_adds_only_what_the_row_doesnt_say(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """F440 D4: the goal, the reason and the wait are on the row, once."""
    store(db_path)
    html = serve(live=False).get("/queue").text
    trip = row(html, 3)
    assert "Pre-flight no problem" in text(trip)
    assert f'href="/tickets/m8-08-trip-by-hand?project={OTHER}"' in trip
    assert f'href="/planning/m8?project={OTHER}"' in trip
    assert f"?project={PROJECT}" not in trip
    assert "Why early" not in text(trip)
    lead = text(row(html, 4))
    assert "Why early f199-01-the-map waits for it" in lead
    assert "Pre-flight files: factory_dashboard/gone.py doesn't exist" in lead
    for once in (
        "The Overview's live part.",
        "early for f199-01-the-map, lead ticket",
        "goes when nothing else can (Claude's week over its pace)",
    ):
        assert lead.count(once) == 1, once
    for label in ("Goal", "Why here", "Waits for"):
        assert label not in lead and label not in text(trip), label
    assert f'href="/tickets/f132-02-overview-live?project={PROJECT}"' in row(html, 4)
    assert f'href="/planning/f132?project={PROJECT}"' in row(html, 4)


def test_a_job_that_waits_is_in_waits_and_jobs_goes_when_none_can_go(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """F355 D1: the held review keeps its number, folded under what it waits for."""
    store(db_path)
    html = serve().get("/queue").text
    jobs = html.split('id="q-jobs"')[1].split('id="q-go"')[0]
    assert re.findall(r'id="row-(\d+)"', jobs) == ["1"]
    assert 'id="row-2"' in section(html, "q-waits")
    assert text(row(html, 2)).count("waits until Fri 2 Oct 17:00") == 1
    store(db_path, LINES[1:])
    html = serve().get("/queue").text
    assert 'id="q-jobs"' not in html
    assert "go before any ticket" not in html


def test_waiting_tickets_fold_by_the_first_ticket_they_wait_for_with_counts(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    html = serve().get("/queue").text
    waits = section(html, "q-waits")
    fold = r'<li class="group"><details id="[^"]*"><summary>(.*?)</summary>'
    folds = re.findall(fold, waits, re.S)
    assert [text(f) for f in folds] == [
        f"for f132-02-overview-live (4) {PROJECT} 2",
        f"waits until Fri 2 Oct 17:00 {PROJECT} 1",
        f"waits for f8's sign-off {PROJECT} 1",
    ]
    first = waits.split('<li class="group">')[1]
    assert "f132-05-floor" in first and "f199-01-the-map" in first and "f9-01-held" not in first
    # closed by default
    assert "<details open" not in waits


def test_the_waits_head_counts_jobs_and_tickets(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """D11: the Waits head counts jobs and tickets, not just tickets."""
    store(db_path)
    html = serve().get("/queue").text
    bay_head = re.search(r'<div class="bay-head">Waits <small>(.*?)</small></div>', html, re.S)
    assert bay_head
    # the held review and the three tickets
    assert bay_head.group(1) == "4, by what they wait for, jobs and tickets"


def test_a_pending_approve_plan_shows_on_its_way_and_goes_once_done(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        asked = metrics.add_request(conn, project, "approve_plan", "f279", None, AT.isoformat())
    finally:
        conn.close()
    html = serve().get("/queue").text
    # The old one-line strip is gone
    assert 'class="way"' not in html
    # The new bay shows the count and the request
    bay = re.search(r'<section class="way-bay">(.*?)</section>', html, re.S)
    assert bay
    assert 'class="count">1</span>' in bay.group(1)
    assert 'class="way-sub">Joins the line' in bay.group(1)
    assert "Approve plan" in bay.group(1) and "F279" in bay.group(1)
    assert "its tickets join the line" in bay.group(1)
    conn = metrics.open_db(db_path)
    try:
        metrics.finish_request(conn, asked, AT.isoformat(), "approved")
    finally:
        conn.close()
    html = serve().get("/queue").text
    assert 'class="way-bay"' not in html
    assert "Approve plan" not in html


def test_the_bay_shows_count_and_sub_heads_with_pending(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """D4: the bay headed "On its way" with its count, and the two sub-heads."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for _ in range(3):
            metrics.add_request(conn, project, "approve_plan", "f279", None, AT.isoformat())
    finally:
        conn.close()
    html = serve().get("/queue").text
    bay = re.search(r'<section class="way-bay">(.*?)</section>', html, re.S)
    assert bay
    group = bay.group(1)
    assert 'class="count">3</span>' in group
    assert 'class="way-sub">Joins the line' in group
    assert "Changes, nothing runs" not in group


def test_no_bay_when_pending_is_empty(db_path: Path, serve: Callable[..., TestClient]) -> None:
    """With no pending requests, there is no bay."""
    store(db_path)
    html = serve().get("/queue").text
    assert 'class="way-bay"' not in html


def test_beyond_four_rows_fold_under_q_more_way(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """Beyond 4 rows, the rest fold under details with id q-more-way."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for _ in range(5):
            metrics.add_request(conn, project, "approve_plan", "f279", None, AT.isoformat())
    finally:
        conn.close()
    html = serve().get("/queue").text
    bay = re.search(r'<section class="way-bay">(.*?)</section>', html, re.S)
    assert bay
    group = bay.group(1)
    assert 'id="q-more-way"' in group
    assert "1 more on its way" in group
    # 4 visible rows (before the fold)
    before_fold = group.split('id="q-more-way"')[0]
    way_rows = re.findall(r'<li class="way-row"', before_fold)
    assert len(way_rows) == 4


def test_joins_and_changes_sub_heads_show_correctly(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """Joins the line shows when there are joins;
    Changes, nothing runs shows when there are changes."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        # 2 joins (approve_plan has joins=True)
        for _ in range(2):
            metrics.add_request(conn, project, "approve_plan", "f279", None, AT.isoformat())
        # 2 changes (pause has joins=False)
        for _ in range(2):
            metrics.add_request(conn, project, "pause", None, None, AT.isoformat())
    finally:
        conn.close()
    html = serve().get("/queue").text
    bay = re.search(r'<section class="way-bay">(.*?)</section>', html, re.S)
    assert bay
    group = bay.group(1)
    assert 'class="way-sub">Joins the line' in group
    assert 'class="way-sub">Changes, nothing runs' in group


def test_with_no_plan_stored_the_page_says_so(serve: Callable[..., TestClient]) -> None:
    response = serve().get("/queue")
    assert response.status_code == 200
    found = re.search(r'<p id="no-plan" class="sub">(.*?)</p>', response.text)
    assert found
    words = "The runner hasn&#39;t worked out a plan yet: it does at its next pick."
    assert found.group(1) == words
    assert 'id="q-go"' not in response.text


def test_the_page_reads_the_same_whichever_project_is_picked(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    client = serve()
    mine = client.get(f"/queue?project={PROJECT}").text
    theirs = client.get(f"/queue?project={OTHER}").text
    for n in range(1, len(LINES) + 1):
        assert row(mine, n) == row(theirs, n)
    assert section(mine, "q-waits") == section(theirs, "q-waits")


def test_the_page_refreshes_every_30_s_held_by_live_idle(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    html = serve().get("/queue").text
    live = re.search(r'<div id="queue-live"([^>]*)>', html)
    assert live
    assert (
        'hx-trigger="every 30s [window.liveIdle()], live-resume[window.liveIdle()] from:document"'
        in live.group(1)
    )
    assert 'hx-select="#queue-live"' in live.group(1)


GROUP = f"#q-wait-{PROJECT}-f132-02-overview-live"  # the fold of the 2 waiting for f132-02
ROW = f"#q-{PROJECT}-ticket-f132-02-overview-live"  # row 4, a ticket that can go


def open_queue(page, client: TestClient) -> None:
    """/queue on the page's clock, liveIdle saying yes whatever the test's own scrolling did."""
    page.clock.install()
    open_page(page, client, "/queue")
    page.evaluate("() => { window.liveIdle = () => true; }")


def refresh(page) -> None:
    """The page's own 30 s refresh, once: the top bar's 5 s polls run beside it, as they do."""
    page.evaluate("() => document.getElementById('queue-live').dataset.before = 'yes'")
    for _ in range(6):  # 6 × 5.1 s passes 30 s
        poll(page)
    assert page.evaluate("() => document.getElementById('queue-live').dataset.before") is None


def is_open(page, selector: str) -> bool:
    opened: bool = page.evaluate("s => document.querySelector(s).open", selector)
    return opened


def test_a_fold_closed_after_a_refresh_stays_closed_across_the_top_bars_polls(
    page, db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """f279-14: the refresh noted the fold open; the owner closes it after; the top bar's 5 s
    polls must not open it again (they did, every 5 s, before)."""
    store(db_path)
    open_queue(page, serve())
    page.click(f"{GROUP} > summary")
    refresh(page)
    assert is_open(page, GROUP)
    page.click(f"{GROUP} > summary")
    assert not is_open(page, GROUP)
    poll(page)
    poll(page)
    assert not is_open(page, GROUP)
    refresh(page)
    assert not is_open(page, GROUP)


def test_a_row_opened_after_a_refresh_stays_open_across_the_next_and_the_page_keeps_its_place(
    page, db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """f279-14: a ticket row opened between two refreshes is still open after the next one,
    and the page's scroll position hasn't moved."""
    store(db_path)
    page.set_viewport_size({"width": 390, "height": 500})
    open_queue(page, serve())
    refresh(page)
    page.click(f"{ROW} > summary")
    page.evaluate("s => document.querySelector(s).scrollIntoView()", ROW)
    before = page.evaluate("() => window.scrollY")
    assert before > 0  # the page did scroll, so a jump would show
    refresh(page)
    assert is_open(page, ROW)
    assert not is_open(page, GROUP)
    assert page.evaluate("() => window.scrollY") == before


# --- The row at work (F343) ---------------------------------------------------------------

TICKET_AT_WORK = "f132-02-overview-live"  # row 4 of LINES


def planner_line(subject: str, card: str) -> PlanLine:
    words = f"your message on {card.upper()}"
    return PlanLine(PROJECT, PLANNER, subject, words, None, "jobs", None, WHY_HERE[PLANNER], card)


PLANNERS = (
    planner_line("f344#2049", "f344"),
    planner_line("f343#2050", "f343"),
    planner_line("f343#2051", "f343"),
)


def at_work(
    db_path: Path,
    role: str,
    *,
    ticket: str | None = None,
    card: str | None = None,
    attempt: int = 1,
    beat: timedelta = timedelta(seconds=30),
    waiting_until: str | None = None,
) -> None:
    """A job of ``PROJECT`` running for 4 min at ``NOW``, its run's heartbeat ``beat`` old."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(
            conn,
            project,
            "at-work",
            command="run",
            started=(NOW - timedelta(minutes=20)).isoformat(),
            heartbeat=(NOW - beat).isoformat(),
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=metrics.upsert_ticket(conn, project, ticket) if ticket else None,
            milestone_id=metrics.upsert_milestone(conn, project, card) if card else None,
            role=role,
            agent="claude-opus",
            attempt=attempt,
            started=(NOW - timedelta(minutes=4)).isoformat(),
        )
        if waiting_until:
            metrics.update_run_activity(conn, run, "waiting for Claude", waiting_until)
    finally:
        conn.close()


def classes(html: str, n: int) -> set[str]:
    found = re.search(rf'<li class="([^"]+)" id="row-{n}">', html)
    assert found, f"no row {n}"
    return set(found.group(1).split())


def lit(html: str) -> list[int]:
    return [int(n) for n in re.findall(r'<li class="[^"]*at-work[^"]*" id="row-(\d+)">', html)]


def test_a_developers_ticket_at_work_is_tagged_before_its_id_with_its_attempt(
    db_path: Path, serve: Callable[..., TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    config = SimpleNamespace(max_attempts=3)
    monkeypatch.setattr("factory_dashboard.queue._config", lambda conn, project: config)
    store(db_path)
    at_work(db_path, "developer", ticket=TICKET_AT_WORK)
    html = serve(live=False).get("/queue").text
    assert lit(html) == [4]
    assert classes(html, 4) == {"at-work", "developer"}
    words = f"4 Working now · 4 min · attempt 1 of 3 {TICKET_AT_WORK}"  # one project: no plate
    assert text(row(html, 4)).startswith(words)
    assert 'class="lamp lit"' in row(html, 4)
    assert classes(html, 3) == {"developer"}
    assert classes(html, 5) == {"lead"}


def test_the_leads_ticket_at_work_takes_the_leads_colour(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    at_work(db_path, "lead-ticket", ticket=TICKET_AT_WORK, attempt=2)
    html = serve(live=False).get("/queue").text
    assert classes(html, 4) == {"at-work", "lead"}
    assert text(row(html, 4)).startswith(f"4 Working now · 4 min · attempt 2 {TICKET_AT_WORK}")


def test_an_escalations_job_row_on_the_ticket_is_lit(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    line = PlanLine(
        PROJECT, "escalation", TICKET_AT_WORK, "Stuck.", None, "jobs", None, "stuck", "f132"
    )
    store(db_path, (line,))
    at_work(db_path, "escalation", ticket=TICKET_AT_WORK)
    html = serve(live=False).get("/queue").text
    assert classes(html, 1) == {"job", "at-work", "lead"}
    assert "the lead · F132" in text(row(html, 1))


def test_a_ticketless_job_lights_the_first_row_of_its_kind_and_card_and_says_the_lead(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, PLANNERS)
    at_work(db_path, "planner", card="f343")
    html = serve(live=False).get("/queue").text
    assert lit(html) == [2]
    assert classes(html, 2) == {"job", "at-work", "lead"}
    words = text(row(html, 2))
    assert words.startswith(
        "2 Working now · 4 min planner · f343#2050 your message on F343 the lead · F343"
    )
    assert "attempt" not in words
    assert 'class="who-lead"' in row(html, 2)
    assert "a job · F343" in text(row(html, 3))


def test_a_job_whose_what_is_its_reason_says_it_once(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """The pre-review's line keeps its reason as its title (F386 D1): the row says it once."""
    words = "Copilot reads it while Claude is out"
    line = PlanLine(PROJECT, "pre-review", "f5-x", words, None, "jobs", None, words, "f5")
    store(db_path, (line,))
    html = serve(live=False).get("/queue").text
    assert text(row(html, 1)).count(words) == 1


def test_a_ticketless_job_matches_a_card_by_its_whole_key(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    at_work(db_path, "review", card="f279-i-would-like-to-be-able")
    assert lit(serve(live=False).get("/queue").text) == [2]


def test_a_job_waiting_for_claude_shows_the_unlit_waits_tag(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    at_work(
        db_path, "lead-ticket", ticket=TICKET_AT_WORK, waiting_until="2026-10-02T14:00:00+00:00"
    )
    html = serve(live=False).get("/queue").text
    assert classes(html, 4) == {"at-work", "lead", "held"}
    assert text(row(html, 4)).startswith(f"4 Waits for Claude until 14:00 {TICKET_AT_WORK}")
    assert "lamp" not in row(html, 4)


@pytest.mark.parametrize(
    ("role", "ticket", "card", "beat"),
    [
        ("developer", TICKET_AT_WORK, None, timedelta(minutes=3)),  # not live
        ("developer", "f1-99-not-in-the-plan", None, timedelta(seconds=30)),
        ("planner", None, "f279", timedelta(seconds=30)),  # F279's row is a review
        ("review", None, "f2", timedelta(seconds=30)),
        ("setup", None, None, timedelta(seconds=30)),
    ],
)
def test_a_job_not_live_or_with_no_matching_row_lights_nothing(
    db_path: Path,
    serve: Callable[..., TestClient],
    role: str,
    ticket: str | None,
    card: str | None,
    beat: timedelta,
) -> None:
    store(db_path)
    at_work(db_path, role, ticket=ticket, card=card, beat=beat)
    html = serve(live=False).get("/queue").text
    assert lit(html) == []
    assert "now-tag" not in html


def test_live_jobs_gives_build_the_live_ones_of_the_named_projects(db_path: Path) -> None:
    conn = metrics.open_db(db_path)
    try:
        assert lit_plan(conn, NOW) is None  # no plan stored yet
    finally:
        conn.close()
    store(db_path)
    at_work(db_path, "developer", ticket=TICKET_AT_WORK)
    conn = metrics.open_db(db_path)
    try:
        plan = metrics.latest_queue_plan(conn)
        assert plan is not None
        assert live_jobs(conn, [OTHER], NOW) == []
        assert live_jobs(conn, [PROJECT], NOW + timedelta(minutes=5)) == []
        live = live_jobs(conn, [OTHER, PROJECT], NOW)
        lit_now = lit_plan(conn, NOW)
    finally:
        conn.close()
    marked = [r for r in build(plan, live).belt if r.at_work]
    assert [(r.n, r.now_words) for r in marked] == [(4, "Working now · 4 min · attempt 1")]
    assert not any(r.at_work for r in build(plan).belt)
    assert lit_now is not None
    assert [(r.n, r.now_words) for r in lit_now.belt if r.at_work] == [
        (4, "Working now · 4 min · attempt 1")
    ]


LOOK = """([selector, colour]) => {
    const li = document.querySelector(selector);
    const probe = li.appendChild(document.createElement("i"));
    probe.style.color = `var(${colour})`;
    const wanted = getComputedStyle(probe).color;
    probe.remove();
    const style = getComputedStyle(li);
    const plain = getComputedStyle(document.querySelector("#row-3"));
    return {
        edge: style.borderLeftWidth,
        coloured: style.borderLeftColor === wanted,
        washed: style.backgroundColor !== plain.backgroundColor,
        lamp: getComputedStyle(li.querySelector(".lamp")).animationName,
        wide: document.documentElement.scrollWidth > window.innerWidth,
    };
}"""


@pytest.mark.parametrize(
    ("role", "colour", "width", "motion", "lamp"),
    [
        ("developer", "--dev", 390, "no-preference", "breathe"),
        ("lead-ticket", "--opus", 1200, "reduce", "none"),
    ],
)
def test_the_row_at_work_has_its_edge_wash_and_a_lamp_that_minds_reduced_motion(
    page,
    db_path: Path,
    serve: Callable[..., TestClient],
    role: str,
    colour: str,
    width: int,
    motion: str,
    lamp: str,
) -> None:
    store(db_path)
    at_work(db_path, role, ticket=TICKET_AT_WORK)
    page.set_viewport_size({"width": width, "height": 800})
    page.emulate_media(reduced_motion=motion)
    open_page(page, serve(live=False), "/queue")
    look = page.evaluate(LOOK, ["#row-4", colour])
    assert look == {"edge": "6px", "coloured": True, "washed": True, "lamp": lamp, "wide": False}


# --- The Working now plate (F355 D2, D3)

SECOND_TICKET = "f9-01-held"  # row 7 of LINES, in "waits"


def plate(html: str) -> str | None:
    found = re.search(r'<section class="q-now" id="q-now">(.*?)</section>', html, re.S)
    return found.group(1) if found else None


def test_the_working_now_plate_shows_the_row_at_work(
    db_path: Path, serve: Callable[..., TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    config = SimpleNamespace(max_attempts=3)
    monkeypatch.setattr("factory_dashboard.queue._config", lambda conn, project: config)
    store(db_path)
    at_work(db_path, "developer", ticket=TICKET_AT_WORK)
    html = serve(live=True).get("/queue").text
    p = plate(html)
    assert p is not None
    words = f"Working now 4 Working now · 4 min · attempt 1 of 3 {PROJECT} {TICKET_AT_WORK}"
    assert text(p).startswith(words)
    assert '<li class="at-work developer">' in p
    # the one row at work, and its link down
    assert re.findall(r'<a class="to-row" href="(.*?)">(.*?)</a>', p) == [
        ("#row-4", "Row 4 in the queue ↓")
    ]
    # the copy's ids are its own, and the row below keeps its place and its light
    ids = re.findall(r'\bid="([^"]+)"', html)
    assert len(ids) == len(set(ids))
    assert lit(html) == [4]


def test_two_live_jobs_give_two_entries_in_plan_order(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    at_work(db_path, "developer", ticket=SECOND_TICKET)  # started first, later in the plan
    at_work(db_path, "lead-ticket", ticket=TICKET_AT_WORK)
    p = plate(serve(live=True).get("/queue").text)
    assert p is not None
    assert re.findall(r'href="#row-(\d+)"', p) == ["4", "7"]


def test_with_no_live_job_there_is_no_plate(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    html = serve(live=True).get("/queue").text
    assert plate(html) is None


def test_the_row_link_opens_its_fold_before_scrolling(
    page, db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """D3: clicking the link opens every details that holds #row-N before scrolling."""
    store(db_path)
    at_work(db_path, "developer", ticket="f132-05-floor")
    page.set_viewport_size({"width": 390, "height": 800})
    client = serve(live=True)
    open_queue(page, client)
    # The fold is closed before the click.
    fold_id = "#q-wait-" + PROJECT + "-f132-02-overview-live"
    assert not is_open(page, fold_id)
    # Click the link in the plate for row 5.
    page.click('a.to-row[href="#row-5"]')
    # The fold is now open.
    assert is_open(page, fold_id)
    # #row-5 is within the viewport, waited for (not a fixed sleep).
    page.wait_for_function(
        "() => { const el = document.getElementById('row-5'); "
        "if (!el) return false; const b = el.getBoundingClientRect(); "
        "return b.top >= 0 && b.bottom <= window.innerHeight "
        "&& b.left >= 0 && b.right <= window.innerWidth; }"
    )


@pytest.mark.parametrize("width", [390, 1200])
def test_the_row_link_lands_on_the_row_clear_of_the_top_bar(
    page, db_path: Path, serve: Callable[..., TestClient], width: int
) -> None:
    """D3, on a page long enough to scroll the row to the very top, where the bar covers it; the
    row is in the "more that can go" fold."""
    lines = tuple(
        PlanLine(PROJECT, "ticket", f"f9-{n:02}-x", "A goal.", "lead", "go", None, "place", "f9")
        for n in range(1, 41)
    )
    store(db_path, lines)
    at_work(db_path, "developer", ticket="f9-12-x")
    page.set_viewport_size({"width": width, "height": 700})
    open_queue(page, serve(live=False))
    assert not is_open(page, "#q-more-go")
    page.click("#q-now a.to-row")
    assert is_open(page, "#q-more-go")
    seen = """() => {
        const b = document.getElementById("row-12").getBoundingClientRect();
        const at = (y) => document.elementFromPoint(b.left + 60, y)?.closest("li")?.id;
        return at(b.top + 2) === "row-12" && at(b.bottom - 2) === "row-12";
    }"""
    page.wait_for_function(seen)


def test_a_row_opened_on_the_plate_stays_open_across_the_refresh(
    page, db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    at_work(db_path, "developer", ticket=TICKET_AT_WORK)
    open_queue(page, serve(live=False))
    page.click("#q-now summary")
    refresh(page)
    assert is_open(page, "#q-now details")
    assert not is_open(page, ROW)  # its row below is another fold


def test_the_plate_is_as_wide_as_the_page_on_a_wide_screen(
    page, db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """D2: above both columns, not in the left one."""
    store(db_path)
    at_work(db_path, "developer", ticket=TICKET_AT_WORK)
    page.set_viewport_size({"width": 1200, "height": 800})
    open_page(page, serve(live=False), "/queue")
    plate_box, columns = (page.locator(s).bounding_box() for s in ("#q-now", ".q-cols"))
    assert (plate_box["x"], plate_box["width"]) == (columns["x"], columns["width"])


def test_the_working_now_plate_comes_after_the_title_and_before_the_mode(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """#q-now sits under the title, before #q-mode ("What drives the order now")."""
    store(db_path)
    at_work(db_path, "developer", ticket=TICKET_AT_WORK)
    html = serve(live=True).get("/queue").text
    h1_idx = html.find("<h1>The queue</h1>")
    q_now_idx = html.find('id="q-now"')
    q_mode_idx = html.find('id="q-mode"')
    assert h1_idx >= 0
    assert q_now_idx >= 0
    assert q_mode_idx >= 0
    assert h1_idx < q_now_idx < q_mode_idx


def test_a_live_job_on_a_ticket_in_no_row_gives_no_plate(
    db_path: Path, serve: Callable[..., TestClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A live job on a ticket that is in no row of the plan gives no plate."""
    config = SimpleNamespace(max_attempts=3)
    monkeypatch.setattr("factory_dashboard.queue._config", lambda conn, project: config)
    store(db_path)
    at_work(db_path, "developer", ticket="f999-gone-ticket")
    html = serve(live=True).get("/queue").text
    assert plate(html) is None


# --- pending: every request kind has a row in WAY -------------------------------


def test_every_request_kind_the_runner_applies_has_a_row_in_way() -> None:
    """D2: every kind `requests._apply` takes has its words, but those that make no row."""
    import runner.requests as req

    names = re.findall(r"kind (?:==|in) \(?([A-Z_, ]+)\)?:", inspect.getsource(req._apply))
    kinds = {getattr(req, name.strip()) for group in names for name in group.split(",")}
    assert {"plant", "queue", "new_project", "review_again"} <= kinds  # the source was read
    assert kinds - set(WAY) == set(NO_ROW)


# The owner's requests as the dashboard stores them (owner_requests 2147 to 2189, 2026-12-05/07)
IDEA = '{"text":"I can only edit ideas i\'ve planted but the runner hasn\'t picked them up yet only once. ","ask":true}'  # noqa: E501
TO_BUILD = '{"text":"The buttons to plant stuff should be greyed out or something until I start typing something ","ask":true,"build":true}'  # noqa: E501
KEPT_IDEA = '{"text":"todo: thinking effort used and try new model","ask":false}'
MESSAGE = '{"text": "Plan this card.", "comments": {}}'
EDIT = '{"text":"I can only edit ideas once, then the Edit button goes.","ask":true}'


def _asked(
    db_path: Path, *requests: tuple[str, str | None, str | None], project: str = PROJECT
) -> list[int]:
    """Send the owner's requests as (kind, subject, value), one minute apart."""
    conn = metrics.open_db(db_path)
    try:
        project_id = metrics.upsert_project(conn, project)
        metrics.upsert_milestone(conn, project_id, "f358-the-queue-page-has-a-couple", title=CARD)
        return [
            metrics.add_request(
                conn, project_id, kind, subject, value, (AT + timedelta(minutes=n)).isoformat()
            )
            for n, (kind, subject, value) in enumerate(requests)
        ]
    finally:
        conn.close()


def _pending(db_path: Path) -> list[Pending]:
    conn = metrics.open_db(db_path)
    try:
        return pending(conn)
    finally:
        conn.close()


CARD = "The queue lists everything you sent that the runner's next pick will apply"


def test_each_row_says_the_request_in_the_owners_words_and_what_it_becomes(db_path: Path) -> None:
    """D2's words for each kind, on requests shaped as the dashboard sends them."""
    _asked(
        db_path,
        (PLANT, None, IDEA),
        (PLANT, None, TO_BUILD),
        (PLANT, None, KEPT_IDEA),
        (PLAN_MESSAGE, "f358", MESSAGE),
        (PLAN_MESSAGE, "general", MESSAGE),
        (APPROVE_PLAN, "f358", None),
        (SIGNOFF, "f358-the-queue-page-has-a-couple", None),
        (ACCEPT_ADR, "f358", "60"),
        (SEND_BACK, "f358/adr-60", MESSAGE),
        (REJECT, "f358/plan-f358", None),
        (ARCHIVE, "f358", "on"),
        (ARCHIVE, "f358", "off"),
        (NEW_PROJECT, None, '{"name": "coaster-ranker", "idea": "Rank the coasters I rode."}'),
        (RESERVE, "week", "on"),
        ("some_new_kind", None, None),
    )
    rows = [(p.what, p.becomes, p.joins) for p in _pending(db_path)]
    assert rows == [
        # a one-box note's title: its first words, as the desk shows it (`planner.heading`)
        (
            "Plant · I can only edit ideas i've planted but the runner hasn't…",
            "a new card; the lead answers it",
            True,
        ),
        ("Plant · The buttons to plant stuff should be greyed out or…", BUILT, True),
        (
            "Plant · todo: thinking effort used and try new model",
            "a new card, kept as an idea",
            False,
        ),
        (f"Your message on F358, {CARD}", "the lead answers it", True),
        ("Your message on the General thread", "the lead answers it", True),
        (f"Approve plan · F358, {CARD}", "its tickets join the line", True),
        (f"Sign off · F358, {CARD}", "signed off; nothing runs", False),
        ("Accept ADR 60 · F358", "accepted; nothing runs", False),
        ("Sent back on F358: adr-60", "the lead revises it", True),
        ("Won't do · plan-f358 on F358", "closed; nothing runs", False),
        ("Archive F358", "nothing runs", False),
        ("Bring back F358", "nothing runs", False),
        ("New project · coaster-ranker", "its setup runs first", True),
        ("Reserve · week on", "the line follows it", False),
        ("some_new_kind", "at the next pick", False),
    ]


def test_a_pause_on_its_way_says_it_stops_the_job(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """F420 (ADR 64): neither a pause's row nor the bay's head says it waits for the job."""
    store(db_path)
    _asked(db_path, ("pause", None, None))
    rows = [(p.what, p.becomes) for p in _pending(db_path)]
    assert rows == [("Pause", "the job in hand stops, then the line holds")]
    html = serve().get("/queue").text
    assert "the job in hand stops, then the line holds" in html
    assert "after the job it is on" not in html


def test_a_star_says_star_or_unstar_and_links_to_its_thread(db_path: Path) -> None:
    """F333 D3: a star on its way, in plain words, not by the request's name."""
    _asked(db_path, ("star", "f358", "on"), ("star", "f358", "off"))
    rows = [(p.what, p.becomes, p.joins, p.link) for p in _pending(db_path)]
    assert [row[:3] for row in rows] == [
        ("Star F358", "its replies go first", False),
        ("Unstar F358", "its replies take their place again", False),
    ]
    assert all(str(row[3]).startswith("/planning/f358?project=") for row in rows)


def test_only_a_starred_threads_reply_rows_wear_the_star_in_its_own_project(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """F333 D4: the star marks the reply rows of a starred thread, the rows it moved; the same
    card's checkpoint and ticket keep no star (a star moves replies, not work), and another
    project's thread with the same key keeps none. A reply row is stored as the runner stores
    it: subject ``<thread>#<message id>``, no card (`factory_plan._project_plan`)."""

    def reply(project: str, subject: str) -> PlanLine:
        return PlanLine(
            project, "planner", subject, "your message on F199", None, "jobs", None, "r", None
        )

    def checkpoint(project: str) -> PlanLine:
        return PlanLine(
            project, "checkpoint", "f199-a-card", "after it merged", None, "jobs", None, "r", "f199"
        )

    ticket = PlanLine(PROJECT, "ticket", "f199-01-a", "A", "developer", "go", None, "r", "f199")
    conn = metrics.open_db(db_path)
    try:
        here = metrics.upsert_project(conn, PROJECT)
        there = metrics.upsert_project(conn, OTHER)
        metrics.planner_thread(conn, there, "f199", NOW.isoformat())
        thread = metrics.planner_thread(conn, here, "f199", NOW.isoformat())
        metrics.set_thread_starred(conn, thread["id"], NOW.isoformat())
    finally:
        conn.close()
    lines = (
        reply(PROJECT, "f199#1602"),
        reply(OTHER, "f199#1603"),
        checkpoint(PROJECT),
        reply(PROJECT, "f200#1604"),
        ticket,
    )
    store(db_path, lines)
    html = serve().get("/queue").text
    stars = ['<span class="q-star">★</span>' in row(html, n) for n in range(1, 6)]
    assert "f199#1602" in row(html, 1) and "f199-01-a" in row(html, 5)
    assert stars == [True, False, False, False, False]


@pytest.mark.parametrize("width", [390, 1200])
def test_a_star_leaves_its_rows_as_wide_and_as_short_as_before(
    page, db_path: Path, serve: Callable[..., TestClient], width: int
) -> None:
    """F423: the same rows measured without and with the star: at work (on the plate and in the
    list), waiting its turn, and inside a fold."""
    lines = (
        *(planner_line(f"f343#{n}", "f343") for n in (2050, 2051)),
        replace(planner_line("f343#2052", "f343"), group="waits", waits="waits for Claude"),
    )
    store(db_path, lines)
    at_work(db_path, "planner", card="f343")
    page.set_viewport_size({"width": width, "height": 800})
    client = serve(live=False)

    def drawn() -> list[dict[str, float]]:
        open_page(page, client, "/queue")
        boxes: list[dict[str, float]] = page.evaluate(
            """() => {
                document.querySelectorAll("li.group > details").forEach((d) => { d.open = true; });
                return Array.from(document.querySelectorAll("li:not(.group) > details > summary"),
                    (s) => ({ height: s.offsetHeight, words: s.lastElementChild.offsetWidth }));
            }"""
        )
        return boxes

    before = drawn()
    assert len(before) == 4 and all(box["words"] > 200 for box in before)
    conn = metrics.open_db(db_path)
    try:
        thread = metrics.planner_thread(
            conn, metrics.upsert_project(conn, PROJECT), "f343", NOW.isoformat()
        )
        metrics.set_thread_starred(conn, thread["id"], NOW.isoformat())
    finally:
        conn.close()
    assert drawn() == before
    assert page.locator(".q-star:visible").count() == 4
    html = client.get("/queue").text
    assert text(row(html, 1)).startswith("1 Working now · 4 min ★ ")  # the tag, then the star
    assert text(row(html, 2)).startswith("2 ★ ")


def test_a_ticket_request_names_its_ticket_and_links_to_it_with_its_project(db_path: Path) -> None:
    """A Try again or a Set aside names a ticket, which is no card's key."""
    _asked(
        db_path,
        (QUEUE, "f355-04-fix-working-now-plate-tests-tests", None),
        (SET_ASIDE, "bug-12-x", None),
    )
    try_again, aside = _pending(db_path)
    assert try_again.what == "Try again · f355-04-fix-working-now-plate-tests-tests"
    assert try_again.link == f"/tickets/f355-04-fix-working-now-plate-tests-tests?project={PROJECT}"
    assert (aside.what, aside.joins) == ("Set aside · bug-12-x", False)


def test_a_run_now_names_its_row_and_joins_the_line(db_path: Path) -> None:
    """F415: a job's row is named as the page names it, a ticket's by its id."""
    _asked(db_path, (RUN_NOW, "planner · f10#1602", None), (RUN_NOW, "f355-04-fix-x", None))
    assert [(p.what, p.becomes, p.joins) for p in _pending(db_path)] == [
        ("Run now · planner · f10#1602", "it goes next, once", True),
        ("Run now · f355-04-fix-x", "it goes next, once", True),
    ]


def test_a_row_links_where_it_lives_in_its_own_project(db_path: Path) -> None:
    """The queue is factory-wide: a link opens the request's own project, not the picked one."""
    _asked(
        db_path,
        (PLAN_MESSAGE, "m24", MESSAGE),
        (PLANT, None, IDEA),
        (PAUSE, None, None),
        project=OTHER,
    )
    message, plant, pause = _pending(db_path)
    assert message.link == f"/planning/m24?project={OTHER}"
    assert plant.link == f"/planning?project={OTHER}"
    assert pause.link is None


def test_a_forgotten_projects_requests_never_show(db_path: Path) -> None:
    """No pick applies a forgotten project's requests: they would wait in the bay for ever."""
    _asked(db_path, (DROP_SEED, "m1", None), project=OTHER)
    conn = metrics.open_db(db_path)
    try:
        metrics.set_project_paused(conn, OTHER, metrics.FORGOTTEN)
    finally:
        conn.close()
    assert _pending(db_path) == []


def test_an_edit_and_a_cancel_mark_the_row_they_change_and_have_none_of_their_own(
    db_path: Path,
) -> None:
    edited, cancelled, _message = _asked(
        db_path, (PLANT, None, IDEA), (PLANT, None, KEPT_IDEA), (PLAN_MESSAGE, "f358", MESSAGE)
    )
    _asked(db_path, (CHANGE, str(edited), EDIT), (CHANGE, str(cancelled), '{"cancel": true}'))
    assert [(p.kind, p.change) for p in _pending(db_path)] == [
        (PLANT, "changed"),
        (PLANT, "cancelling"),
        (PLAN_MESSAGE, ""),
    ]


def test_a_change_to_a_request_already_applied_shows_nothing(db_path: Path) -> None:
    (planted,) = _asked(db_path, (PLANT, None, IDEA))
    conn = metrics.open_db(db_path)
    try:
        metrics.finish_request(conn, planted, AT.isoformat(), "planted f360")
    finally:
        conn.close()
    _asked(db_path, (CHANGE, str(planted), EDIT))
    assert _pending(db_path) == []


def test_the_page_draws_every_request_kind_without_failing(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """Tickets, `week` and the General thread name no card: the page still draws."""
    store(db_path)
    _asked(
        db_path,
        (QUEUE, "f355-04-fix-x", None),
        (RESERVE, "week", "on"),
        (PLAN_MESSAGE, "general", MESSAGE),
    )
    page = serve().get("/queue")
    assert page.status_code == 200
    assert "Try again · f355-04-fix-x" in text(page.text)


def test_four_rows_show_whichever_group_and_the_fold_counts_the_rest(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """D4: one join and five changes show the join and three changes; the fold holds two."""
    store(db_path)
    _asked(db_path, (APPROVE_PLAN, "f358", None), *[(SIGNOFF, f"f{n}", None) for n in range(1, 6)])
    bay = re.search(r'<section class="way-bay">(.*?)</section>', serve().get("/queue").text, re.S)
    assert bay
    shown, folded = bay.group(1).split('id="q-more-way"')
    assert shown.count('class="way-row"') == 4
    assert folded.count('class="way-row"') == 2
    assert "2 more on its way" in text(folded)
    assert "Changes, nothing runs" not in folded  # its head is above, with the three shown


# --- pending: done and dismissed requests never show ----------------------------


def test_done_and_dismissed_requests_never_show(db_path: Path) -> None:
    """Done or dismissed requests never show in pending."""
    (_, done_id, dismissed_id) = _asked(
        db_path,
        (PLANT, None, '{"title": "test", "thoughts": "x"}'),
        (PLANT, None, '{"title": "done", "thoughts": "x"}'),
        (PLANT, None, '{"title": "dismissed", "thoughts": "x"}'),
    )
    conn = metrics.open_db(db_path)
    try:
        metrics.finish_request(conn, done_id, AT.isoformat(), "planted")
        metrics.dismiss_request(conn, dismissed_id, AT.isoformat())
    finally:
        conn.close()

    assert [p.what for p in _pending(db_path)] == ["Plant · test"]


def test_cross_project_requests_show_their_own_project_names(db_path: Path) -> None:
    """Requests from different projects show their own project name in the Pending row."""
    _asked(db_path, (PLANT, None, '{"title": "a", "thoughts": "x"}'))
    _asked(db_path, (APPROVE_PLAN, "f99", None), project=OTHER)
    result = _pending(db_path)
    assert len(result) == 2
    # Oldest first: PROJECT's plant comes first
    assert result[0].project == PROJECT
    assert result[0].kind == "plant"
    # Then OTHER's approve_plan
    assert result[1].project == OTHER
    assert result[1].kind == "approve_plan"


# --- Skip on Working now (F381 D5) -----------------------------------------------


def at_work_skipped(db_path: Path, ticket: str) -> None:
    """``at_work`` on ``ticket``, its skip asked and not answered yet."""
    at_work(db_path, "developer", ticket=ticket)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "skip", ticket, None, NOW.isoformat())
    finally:
        conn.close()


def skip_bar(html: str) -> str | None:
    found = re.search(r'<div class="skip-bar"(?:\s+id="skip-bar")?>(.*?)</div>', html, re.S)
    return found.group(1) if found else None


def test_the_working_row_shows_a_skip_button_with_its_line(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """The running row on Working now has a Skip button and the line
    "Stops it, keeps its work, and takes row N: <next line's id>"."""
    store(db_path, (go_line("f132-02-overview-live"), go_line("f133-next-that-can-go")))
    at_work(db_path, "developer", ticket="f132-02-overview-live")
    html = serve(live=True).get("/queue").text
    bar = skip_bar(html)
    assert bar is not None
    assert "Stops it, keeps its work" in bar
    assert "and takes row" in bar
    assert "f133-next-that-can-go" in bar
    assert 'class="skip-btn"' in bar


def go_line(subject: str, kind: str = "ticket", group: str = "go") -> PlanLine:
    waits = "waits" if group == "waits" else None
    return PlanLine(PROJECT, kind, subject, "A goal.", "developer", group, waits, "r", "f1")


RUNNING = "f1-01-running"
SKIP_LINES = (go_line(RUNNING), go_line("f1-02-held", group="waits"), go_line("f1-03-next"))


def open_requests(db_path: Path) -> list[tuple[str, str, str | None]]:
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        rows = metrics.open_requests(conn, project)
        return [(r["kind"], r["subject"], r["value"]) for r in rows]
    finally:
        conn.close()


def test_the_line_names_the_next_row_that_can_go(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, SKIP_LINES)
    at_work(db_path, "developer", ticket=RUNNING)
    bar = skip_bar(serve(live=False).get("/queue").text)
    assert bar is not None
    assert "Stops it, keeps its work, and takes row 3: <b>f1-03-next</b>" in bar


def test_with_nothing_else_to_go_the_line_says_it_goes_on(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, SKIP_LINES[:2])
    at_work(db_path, "developer", ticket=RUNNING)
    bar = skip_bar(serve(live=False).get("/queue").text)
    assert bar is not None
    assert "Stops it, keeps its work; nothing else can go, so it goes on" in bar


def test_a_held_row_keeps_its_link_down_the_page(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, SKIP_LINES)
    at_work(db_path, "developer", ticket=RUNNING, waiting_until="2026-10-02T14:00:00+00:00")
    html = serve(live=False).get("/queue").text
    assert 'class="to-row" href="#row-1"' in html


@pytest.mark.parametrize(
    ("kind", "key"),
    [("ticket", RUNNING), ("escalation", RUNNING)],  # a ticket's own job goes by its id too
)
@pytest.mark.parametrize("width", [390, 1200])
def test_pressing_skip_asks_for_the_job_and_shows_it_without_a_reload(
    page, db_path: Path, serve: Callable[..., TestClient], width: int, kind: str, key: str
) -> None:
    store(db_path, (go_line(RUNNING, kind), go_line("f1-03-next")))
    at_work(db_path, kind if kind != "ticket" else "developer", ticket=RUNNING)
    page.set_viewport_size({"width": width, "height": 800})
    open_queue(page, serve(live=False))
    button = page.locator("#q-now .skip-btn")
    assert button.bounding_box()["height"] >= 44
    button.click()
    page.wait_for_selector("#q-now .skip-btn", state="hidden")
    running = page.locator("#q-now li")
    assert "skipping…" in running.inner_text().lower()
    assert "skip asked" in running.inner_text().lower()
    assert running.evaluate("el => getComputedStyle(el).borderTopStyle") == "dashed"
    page.wait_for_load_state("networkidle")
    assert open_requests(db_path) == [("skip", key, None)]


def test_a_skip_that_does_not_arrive_gives_the_button_back(
    page, db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, SKIP_LINES)
    at_work(db_path, "developer", ticket=RUNNING)
    open_queue(page, serve(live=False))
    page.route("**/requests", lambda route: route.fulfill(status=500))
    page.click("#q-now .skip-btn")
    page.wait_for_selector("#q-now .send-fail", state="visible")
    assert page.is_visible("#q-now .skip-btn")
    assert "skipping" not in (page.get_attribute("#q-now li", "class") or "")


def test_an_open_skip_shows_asked_after_reload(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """After a reload, an open ``skip`` for the job in flight shows the same."""
    store(db_path, (go_line("f132-02-overview-live"),))
    at_work_skipped(db_path, "f132-02-overview-live")
    html = serve(live=True).get("/queue").text
    bar = skip_bar(html)
    assert bar is not None
    assert "asked" in bar.lower()
    assert "Skip asked" in bar
    assert 'class="skip-btn"' not in bar


def test_no_skip_button_when_nothing_runs(db_path: Path, serve: Callable[..., TestClient]) -> None:
    """No Skip button when nothing runs."""
    store(db_path)
    html = serve(live=True).get("/queue").text
    assert skip_bar(html) is None


def test_no_skip_button_while_job_held(db_path: Path, serve: Callable[..., TestClient]) -> None:
    """No Skip button while the job waits for Claude (the held row)."""
    store(db_path, (go_line("f132-02-overview-live"),))
    at_work(
        db_path,
        "developer",
        ticket="f132-02-overview-live",
        waiting_until="2026-10-02T14:00:00+00:00",
    )
    html = serve(live=True).get("/queue").text
    assert skip_bar(html) is None


@pytest.mark.parametrize(
    ("kind", "key"),
    [
        ("checkpoint", "checkpoint · f381-i-want-the-ability-to-skip"),
        ("review", "review · f381-i-want-the-ability-to-skip"),  # F416
        ("pre-review", None),  # the runner refuses it: it runs outside the queue's turn
    ],
)
def test_a_job_rows_skip_names_the_job_as_its_row_does_and_a_pre_review_has_none(
    db_path: Path, serve: Callable[..., TestClient], kind: str, key: str | None
) -> None:
    card = "f381-i-want-the-ability-to-skip"  # a real row's subject: the whole key
    store(db_path, (go_line(card, kind, "jobs"), go_line("f1-03-next")))
    at_work(db_path, kind, card=card)
    html = serve(live=False).get("/queue").text
    assert 'class="to-row" href="#row-1"' in html  # it is on Working now
    asked = re.search(r"class=\"skip-btn\".*?hx-vals='([^']+)'", html, re.S)
    assert (json.loads(unescape(asked.group(1)))["subject"] if asked else None) == key
    assert (skip_bar(html) is None) == (key is None)


def test_an_open_skip_does_not_show_in_on_its_way(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """An open ``skip`` is not listed in On its way."""
    store(db_path, (go_line("f132-02-overview-live"),))
    at_work_skipped(db_path, "f132-02-overview-live")
    html = serve(live=True).get("/queue").text
    bay = re.search(r'<section class="way-bay">(.*?)</section>', html, re.S)
    if bay:
        assert "skip" not in bay.group(1).lower()
    else:
        assert 'class="way-bay"' not in html


# --- Run this now on a row (F415 D6, D7) -----------------------------------------


def run_bar(html: str, n: int) -> str | None:
    found = re.search(r'<div class="skip-bar run-bar">(.*?)</div>', row(html, n), re.S)
    return found.group(1) if found else None


def ask_run(db_path: Path, key: str, project: str = PROJECT) -> int:
    conn = metrics.open_db(db_path)
    try:
        project_id = metrics.upsert_project(conn, project)
        return metrics.add_request(conn, project_id, RUN_NOW, key, None, NOW.isoformat())
    finally:
        conn.close()


def test_every_row_that_can_go_has_run_this_now_and_no_other(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    pre = PlanLine(PROJECT, "pre-review", "f5-x", "Copilot.", None, "jobs", None, "r", "f5")
    lines = (*LINES, pre, *(go_line(f"f1-{n:02}-x") for n in range(10)))
    store(db_path, lines)
    html = serve(live=False).get("/queue").text
    # a job, a developer's ticket, a lead ticket that goes when nothing else can, one folded away
    for n in (1, 3, 4, len(lines)):
        bar = run_bar(html, n)
        assert bar is not None, n
        assert "Run this now" in bar
    for n in (2, 5, 6, 7, 8):  # rows that wait, and Copilot's pre-review
        assert run_bar(html, n) is None, n
    asked = re.search(r"hx-vals='([^']+)'", run_bar(html, 1) or "")
    assert asked
    assert json.loads(unescape(asked.group(1))) == {
        "kind": "run_now",
        "subject": "checkpoint · f199-let-s-improve-the-factory-floor",
        "project": PROJECT,
    }


def test_the_row_at_work_has_no_run_this_now(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, SKIP_LINES)
    at_work(db_path, "developer", ticket=RUNNING)
    html = serve(live=False).get("/queue").text
    assert run_bar(html, 1) is None
    assert "run-bar" not in (plate(html) or "")


@pytest.mark.parametrize(
    ("job", "words"),
    [
        (
            "developer",
            f"Stops {RUNNING} , keeps its work, and this goes next, once. The board's order stays.",
        ),
        (
            "review",
            "Stops review · f1-x , keeps its work, and this goes next, once."
            " The board's order stays.",
        ),
        ("review held", "Goes next, once, when review · f1-x ends: it can't be stopped."),
        ("pre-review", "Goes next, once, when pre-review · f1-x ends: it can't be stopped."),
        ("held", f"Goes next, once, when {RUNNING} ends: it can't be stopped."),
        (None, "Goes next, once. The board's order stays."),
    ],
)
def test_the_line_beside_the_button_says_what_the_press_does(
    db_path: Path, serve: Callable[..., TestClient], job: str | None, words: str
) -> None:
    review = go_line("f1-x", "pre-review" if job == "pre-review" else "review", "jobs")
    store(db_path, (review, go_line(RUNNING), go_line("f1-03-next")))
    if job == "developer":
        at_work(db_path, "developer", ticket=RUNNING)
    elif job == "held":
        until = "2026-10-02T14:00:00+00:00"
        at_work(db_path, "developer", ticket=RUNNING, waiting_until=until)
    elif job == "review held":
        until = "2026-10-02T14:00:00+00:00"
        at_work(db_path, "review", card="f1-x", waiting_until=until)
    elif job is not None:
        at_work(db_path, job, card="f1-x")
    html = serve(live=False).get("/queue").text
    before = re.search(r'<span class="says before">(.*?)</span>', run_bar(html, 3) or "", re.S)
    assert before
    said = " ".join(unescape(re.sub(r"</?b>", "", before.group(1))).split())
    assert said == words.replace(" ,", ",")


def test_an_open_run_now_shows_on_its_row_the_plate_and_on_its_way(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, SKIP_LINES)
    at_work(db_path, "developer", ticket=RUNNING)
    ask_run(db_path, "f1-03-next")
    html = serve(live=False).get("/queue").text
    assert "run-next" in classes(html, 3)
    assert "Runs next…" in text(row(html, 3))
    assert "run-btn" not in row(html, 3)
    p = plate(html) or ""
    assert "Skipping…" in p
    assert "then <b>f1-03-next</b> goes" in p
    assert 'class="skip-btn"' not in p
    assert "Run now · f1-03-next" in text(html)


def test_an_open_run_now_shows_a_review_as_skipping(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, (go_line("f1-x", "review", "jobs"), go_line("f1-03-next")))
    at_work(db_path, "review", card="f1-x")
    ask_run(db_path, "f1-03-next")
    html = serve(live=False).get("/queue").text
    assert "run-next" in classes(html, 2)
    assert "Skipping…" in text(plate(html) or "")
    bar = skip_bar(html)
    assert bar is not None and 'class="skip-btn"' not in bar
    assert "then <b>f1-03-next</b> goes" in bar


def test_a_review_waiting_for_claude_has_no_skip(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, (go_line("f1-x", "review", "jobs"), go_line("f1-03-next")))
    at_work(db_path, "review", card="f1-x", waiting_until="2026-10-02T14:00:00+00:00")
    assert skip_bar(serve(live=False).get("/queue").text) is None


def test_only_the_newest_run_now_marks_its_row_and_only_in_its_own_project(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    there = PlanLine(OTHER, "ticket", "f1-03-next", "A.", "developer", "go", None, "r", "f1")
    store(db_path, (go_line(RUNNING), go_line("f1-03-next"), there))
    ask_run(db_path, RUNNING)
    ask_run(db_path, "f1-03-next", OTHER)
    html = serve(live=False).get("/queue").text
    assert [n for n in (1, 2, 3) if "run-next" in classes(html, n)] == [3]


def test_an_answered_run_now_marks_nothing(db_path: Path, serve: Callable[..., TestClient]) -> None:
    store(db_path, SKIP_LINES)
    asked = ask_run(db_path, "f1-03-next")
    conn = metrics.open_db(db_path)
    try:
        metrics.finish_request(conn, asked, NOW.isoformat(), "it went next")
    finally:
        conn.close()
    html = serve(live=False).get("/queue").text
    assert "run-next" not in classes(html, 3)
    assert run_bar(html, 3) is not None


@pytest.mark.parametrize("scheme", ["dark", "light"])
@pytest.mark.parametrize("width", [390, 1200])
def test_pressing_run_this_now_asks_and_shows_it_without_a_reload(
    page, db_path: Path, serve: Callable[..., TestClient], width: int, scheme: str
) -> None:
    store(db_path, SKIP_LINES)
    at_work(db_path, "developer", ticket=RUNNING)
    page.set_viewport_size({"width": width, "height": 800})
    page.emulate_media(color_scheme=scheme)
    open_queue(page, serve(live=False))
    button = page.locator("#row-3 .run-btn")
    assert not button.is_visible()  # the closed row shows none
    page.click("#row-3 summary")
    assert button.bounding_box()["height"] >= 44
    button.click()
    page.wait_for_selector("#row-3 .run-btn", state="detached")
    page.wait_for_selector(".way-bay")
    page.wait_for_selector("#row-3 details[open]")
    asked = page.locator("#row-3")
    assert "runs next…" in asked.inner_text().lower()
    assert asked.evaluate("el => getComputedStyle(el).borderTopStyle") == "dashed"
    page.wait_for_selector("#q-now li.skipping")
    page.wait_for_selector(".way-bay")
    page.wait_for_selector("#row-3 details[open]")  # reopened once the swap settles
    assert page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")
    assert open_requests(db_path) == [("run_now", "f1-03-next", None)]


def test_a_run_now_shows_before_the_answer_and_a_lost_one_gives_the_button_back(
    page, db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path, SKIP_LINES)
    at_work(db_path, "developer", ticket=RUNNING)
    open_queue(page, serve(live=False))
    held: list[Route] = []
    page.route("**/requests", lambda route: held.append(route))
    page.click("#row-3 summary")
    page.click("#row-3 .run-btn")
    page.wait_for_selector("#row-3.run-next .run-tag")
    assert not page.is_visible("#row-3 .run-btn")
    held[0].fulfill(status=500)
    page.wait_for_selector("#row-3 .send-fail", state="visible")
    assert page.is_visible("#row-3 .run-btn")
    assert page.locator("#row-3 .run-tag").count() == 0
    assert "run-next" not in (page.get_attribute("#row-3", "class") or "")
    assert page.inner_text("#row-3 .send-fail") == "Didn't reach the factory: press again."


def test_a_send_back_with_approve_true_shows_approved_with_a_note_on_queue(db_path: Path) -> None:
    """An approve-with-note send_back has its own row; a plain one shows as before."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for subject, approve in (("f279/plan", True), ("f280/plan", False)):
            said = json.dumps({"text": "Look at the limits.", "comments": {}, "approve": approve})
            metrics.add_request(conn, project, "send_back", subject, said, AT.isoformat())
        noted, plain = pending(conn)
    finally:
        conn.close()
    assert noted.what.startswith("Approved with a note · F279, ")
    assert noted.becomes == "the lead works it in, then its tickets join the line"
    assert plain.what == "Sent back on F280: plan"
    assert plain.becomes == "the lead revises it"
