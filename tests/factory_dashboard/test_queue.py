"""The queue page (F279 D6, f279-03): the whole factory's line from the runner's stored plan."""

import inspect
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from html import unescape
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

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
        "jobs",
        "would park or go to a stand-in (claude: 5-hour window 89% used, over its cap of 75%)",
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


def test_the_rows_are_numbered_in_the_plans_order_with_plate_who_card_and_why(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    html = serve().get("/queue").text
    first = text(row(html, 1)).split(" Why here")[0]
    assert first.startswith(f"1 {PROJECT} checkpoint · f199-let-s-improve-the-factory-floor")
    # a job's summary shows its What, then the rule that puts it there (F386 D1)
    review = text(row(html, 2)).split(" What ")[0]
    assert review == (
        f"2 {PROJECT} review · f279-i-would-like-to-be-able F279's tickets are all done a job ·"
        " F279 · queued jobs go before the tickets · would park or go to a stand-in (claude:"
        " 5-hour window 89% used, over its cap of 75%)"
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


def test_a_ticket_row_opens_its_goal_waits_reason_and_preflight_with_its_projects_links(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    html = serve(live=False).get("/queue").text
    trip = row(html, 3)
    assert "Pre-flight no problem" in text(trip)
    assert f'href="/tickets/m8-08-trip-by-hand?project={OTHER}"' in trip
    assert f'href="/planning/m8?project={OTHER}"' in trip
    assert f"?project={PROJECT}" not in trip
    lead = text(row(html, 4))
    assert "Goal The Overview's live part." in lead
    why = "early for f199-01-the-map, lead ticket; it goes early because f199-01-the-map waits"
    assert f"Why here {why} for it" in lead
    assert "Waits for goes when nothing else can (Claude's week over its pace)" in lead
    assert "Pre-flight files: factory_dashboard/gone.py doesn't exist" in lead
    assert f'href="/tickets/f132-02-overview-live?project={PROJECT}"' in row(html, 4)
    assert f'href="/planning/f132?project={PROJECT}"' in row(html, 4)


def test_the_review_job_says_why_it_is_held(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    html = serve().get("/queue").text
    review = text(row(html, 2))
    assert "would park or go to a stand-in" in review
    assert "5-hour window 89% used" in review
    assert "over its cap of 75%" in review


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
    assert "jobs and tickets" in bay_head.group(1)
    # N counts both jobs and tickets waiting
    assert "3" in bay_head.group(1)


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
    assert text(row(html, 1)).split(" What ")[0].count(words) == 1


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

SECOND_TICKET = "f9-01-held"  # row 6 of LINES, in "waits"


def at_work_two(
    db_path: Path,
    role1: str,
    ticket1: str,
    role2: str,
    ticket2: str,
) -> None:
    """Two live jobs, each on a different row."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(
            conn,
            project,
            "at-work",
            command="run",
            started=(NOW - timedelta(minutes=20)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=metrics.upsert_ticket(conn, project, ticket1),
            milestone_id=None,
            role=role1,
            agent="claude-opus",
            attempt=1,
            started=(NOW - timedelta(minutes=4)).isoformat(),
        )
        run2 = metrics.upsert_run(
            conn,
            project,
            "at-work-2",
            command="run",
            started=(NOW - timedelta(minutes=19)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=29)).isoformat(),
        )
        metrics.start_job(
            conn,
            run2,
            ticket_id=metrics.upsert_ticket(conn, project, ticket2),
            milestone_id=None,
            role=role2,
            agent="claude-opus",
            attempt=1,
            started=(NOW - timedelta(minutes=3)).isoformat(),
        )
    finally:
        conn.close()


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
    assert "at-work" in p
    assert "developer" in p
    assert 'href="#row-4"' in p
    assert "Row 4 in the queue" in p
    # rows without live job are not in the plate
    assert "row-3" not in p
    assert "row-5" not in p


def test_two_live_jobs_give_two_entries_in_plan_order(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    store(db_path)
    at_work_two(db_path, "lead-ticket", TICKET_AT_WORK, "developer", SECOND_TICKET)
    html = serve(live=True).get("/queue").text
    p = plate(html)
    assert p is not None
    # both rows present (rows 4 and 7 of LINES)
    assert "row-4" in p
    assert "row-7" in p
    # in plan order: row 4 (n=4) before row 7 (n=7)
    assert p.index("row-4") < p.index("row-7")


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
        "return b.top >= 0 && b.bottom <= window.innerHeight; }"
    )


def test_the_working_now_plate_comes_after_the_title_and_before_the_mode(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """#q-now sits in .q-top before #q-mode (\"What drives the order now\")."""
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


def test_a_star_says_star_or_unstar_and_links_to_its_thread(db_path: Path) -> None:
    """F333 D3: a star on its way, in plain words, not by the request's name."""
    _asked(db_path, ("star", "f358", "on"), ("star", "f358", "off"))
    rows = [(p.what, p.becomes, p.joins, p.link) for p in _pending(db_path)]
    assert [row[:3] for row in rows] == [
        ("Star F358", "its replies go first", False),
        ("Unstar F358", "its replies take their place again", False),
    ]
    assert all(str(row[3]).startswith("/planning/f358?project=") for row in rows)


def test_a_stored_star_in_the_queue_page_renders_the_star_symbol(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """F333 D2: a stored-star planning row in ``/queue`` renders ``★``."""
    store(db_path)
    # Star f199 (the first line's card) in the project
    conn = metrics.open_db(db_path)
    try:
        project_id = metrics.find_project(conn, PROJECT)
        assert project_id is not None
        metrics.planner_thread(conn, project_id, "f199", NOW.isoformat())
        conn.execute(
            "UPDATE planner_threads SET starred = 1 WHERE project_id = ? AND card = ?",
            (project_id, "f199"),
        )
        conn.commit()
    finally:
        conn.close()
    html = serve().get("/queue").text
    row1 = row(html, 1)
    assert '<span class="q-star">★</span>' in row1


def test_identically_keyed_cards_in_separate_projects_are_starred_independently(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """D2: identically keyed cards in separate projects are starred independently."""

    def checkpoint(project: str, ticket: str) -> PlanLine:
        return PlanLine(
            project, "checkpoint", ticket, "after it merged", None, "jobs", None, "r", "f199"
        )

    # Two projects, each with a card "f199" and a row for it; only PROJECT's is starred
    conn = metrics.open_db(db_path)
    try:
        proj_a = metrics.upsert_project(conn, PROJECT)
        proj_b = metrics.upsert_project(conn, OTHER)
        metrics.planner_thread(conn, proj_b, "f199", NOW.isoformat())
        metrics.planner_thread(conn, proj_a, "f199", NOW.isoformat())
        conn.execute(
            "UPDATE planner_threads SET starred = 1 WHERE project_id = ? AND card = ?",
            (proj_a, "f199"),
        )
        conn.commit()
    finally:
        conn.close()
    store(db_path, (checkpoint(PROJECT, "f199-a-here"), checkpoint(OTHER, "f199-b-there")))
    html = serve().get("/queue").text
    here = next(row(html, n) for n in (1, 2) if "f199-a-here" in row(html, n))
    there = next(row(html, n) for n in (1, 2) if "f199-b-there" in row(html, n))
    assert '<span class="q-star">★</span>' in here
    assert '<span class="q-star">★</span>' not in there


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


def test_done_and_dismissed_requests_never_show(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """Done or dismissed requests never show in pending."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        now_str = AT.isoformat()
        # Add an open request
        metrics.add_request(
            conn, project, "plant", None, '{"title": "test", "thoughts": "x"}', now_str
        )
        # Add a done request
        done_id = metrics.add_request(
            conn, project, "plant", None, '{"title": "done", "thoughts": "x"}', now_str
        )
        metrics.finish_request(conn, done_id, now_str, "planted")
        # Add a dismissed request
        dismissed_id = metrics.add_request(
            conn, project, "plant", None, '{"title": "dismissed", "thoughts": "x"}', now_str
        )
        metrics.dismiss_request(conn, dismissed_id, now_str)
    finally:
        conn.close()

    assert [p.what for p in _pending(db_path)] == ["Plant · test"]


def test_cross_project_requests_show_their_own_project_names(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """Requests from different projects show their own project name in the Pending row."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project_a = metrics.upsert_project(conn, PROJECT)
        project_b = metrics.upsert_project(conn, OTHER)
        # First request (older) from PROJECT
        metrics.add_request(
            conn, project_a, "plant", None, '{"title": "a", "thoughts": "x"}', AT.isoformat()
        )
        # Second request (newer) from OTHER
        later = AT + timedelta(minutes=1)
        metrics.add_request(conn, project_b, "approve_plan", "f99", None, later.isoformat())
    finally:
        conn.close()
    result = pending(metrics.open_db(db_path))
    assert len(result) == 2
    # Oldest first: PROJECT's plant comes first
    assert result[0].project == PROJECT
    assert result[0].kind == "plant"
    # Then OTHER's approve_plan
    assert result[1].project == OTHER
    assert result[1].kind == "approve_plan"


def test_change_tag_marks_target_and_disappears(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """A change request marks its target with 'changed'/'cancelling';
    the change itself has no row."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        # A plant request (id=1)
        plant_id = metrics.add_request(
            conn, project, "plant", None, '{"title": "x", "thoughts": "y"}', AT.isoformat()
        )
        # A change request targeting the plant
        later = AT + timedelta(minutes=1)
        metrics.add_request(
            conn, project, "change", str(plant_id), '{"cancel": true}', later.isoformat()
        )
    finally:
        conn.close()
    result = pending(metrics.open_db(db_path))
    assert len(result) == 1
    row = result[0]
    assert row.kind == "plant"
    assert row.change == "cancelling"


def test_queue_stars_are_project_scoped(db_path: Path) -> None:
    """F333-04: a card starred in one project does not show starred in another project's line."""
    # Two projects, both with a card "f99"
    conn = metrics.open_db(db_path)
    try:
        p1 = metrics.upsert_project(conn, "proj-a")
        p2 = metrics.upsert_project(conn, "proj-b")
        # Star f99 in project A only (also create thread for B so it has one but unstarred)
        metrics.planner_thread(conn, p2, "f99", AT.isoformat())
        thread = metrics.planner_thread(conn, p1, "f99", AT.isoformat())
        metrics.set_thread_starred(conn, thread["id"], AT.isoformat())
        # Store a plan with f99 from both projects
        lines_a = PlanLine("proj-a", "ticket", "f99-01", "A", None, "go", None, "place", "f99")
        lines_b = PlanLine("proj-b", "ticket", "f99-01", "B", None, "go", None, "place", "f99")
        metrics.store_queue_plan(conn, FactoryPlan(AT, 0, SENTENCE, FACTS, (lines_a, lines_b)))
    finally:
        conn.close()
    conn = metrics.open_db(db_path)
    try:
        plan = metrics.latest_queue_plan(conn)
        assert plan is not None
        q = lit_plan(conn, AT)
        assert q is not None
    finally:
        conn.close()
    # Only proj-a's row should be starred
    for row in q.belt:
        if row.project == "proj-a":
            assert row.starred is True, f"proj-a f99 should be starred, got {row.starred}"
        elif row.project == "proj-b":
            assert row.starred is False, f"proj-b f99 should not be starred, got {row.starred}"
