"""The queue page (F279 D6, f279-03): the whole factory's line from the runner's stored plan."""

import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from html import unescape
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.queries import local
from factory_dashboard.queue import WAY, build, lit_plan, live_jobs, pending
from runner import metrics
from runner.dispatch import FactoryPlan, PlanLine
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
        "after f199-06-fix-map-taps and f199-07-fix-map-taps-tests merged",
        "f199",
    ),
    PlanLine(
        PROJECT,
        "review",
        "f279-i-would-like-to-be-able",
        "would park or go to a stand-in (claude: 5-hour window 89% used, over its cap of 75%)",
        None,
        "jobs",
        "would park or go to a stand-in (claude: 5-hour window 89% used, over its cap of 75%)",
        "would park or go to a stand-in (claude: 5-hour window 89% used, over its cap of 75%)",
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
    review = text(row(html, 2))
    assert review.startswith(f"2 {PROJECT} review · f279-i-would-like-to-be-able a job · F279")
    assert "would park or go to a stand-in" in review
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
    assert 'hx-trigger="every 30s [window.liveIdle()]"' in live.group(1)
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
    return PlanLine(PROJECT, "planner", subject, words, None, "jobs", None, words, card)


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
    assert words.startswith("2 Working now · 4 min planner · f343#2050 the lead · F343")
    assert "attempt" not in words
    assert 'class="who-lead"' in row(html, 2)
    assert "a job · F343" in text(row(html, 3))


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


def test_every_request_kind_in_runner_has_a_row_in_way(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A test checks that every request kind constant in runner/requests.py
    (except dismiss and the retired priority) has a row in WAY."""
    import runner.requests as req

    # Request kind constants from runner/requests.py (uppercase names with string values)
    request_kind_names = [
        "PLANT",
        "PLAN_MESSAGE",
        "SEND_BACK",
        "APPROVE_PLAN",
        "REORDER",
        "PROJECT_ORDER",
        "QUEUE",
        "SET_ASIDE",
        "PAUSE",
        "RESUME",
        "RESERVE",
        "SIGNOFF",
        "ACCEPT_ADR",
        "REJECT",
        "ARCHIVE",
        "DROP_SEED",
        "PAUSE_PROJECT",
        "RESUME_PROJECT",
        "ARCHIVE_PROJECT",
        "UNARCHIVE_PROJECT",
        "FORGET_PROJECT",
        "NEW_PROJECT",
        "REVIEW_AGAIN",
    ]

    # Get the actual kind values
    kinds = set()
    for name in request_kind_names:
        val = getattr(req, name, None)
        if isinstance(val, str):
            kinds.add(val)

    # Also check from module for any we might have missed
    for name in dir(req):
        if name.startswith("_"):
            continue
        val = getattr(req, name)
        # Only check attributes defined in runner.requests (not imported from other modules)
        if getattr(val, "__module__", None) != req.__name__:
            continue
        if isinstance(val, str) and val.islower() and " " not in val and val not in kinds:
            kinds.add(val)

    # Excluded: dismiss and priority (request kinds that make no row)
    # Also "first" (approval value, not a request kind)
    excluded = {"dismiss", "priority", "first"}

    way_kinds = set(WAY.keys())
    for kind in kinds - excluded:
        assert kind in way_kinds, f"{kind!r} is missing from WAY"

    # Verify exact content for every kind in WAY
    expected: dict[str, dict[str, str | bool | None]] = {
        "plant": {
            "what": "Plant · {title}",
            "becomes": "a new card; the lead answers it",
            "joins": True,
            "link": "/planning",
        },
        "plan_message": {
            "what": "Your message on {key}, {title}",
            "becomes": "the lead answers it",
            "joins": True,
            "link": "/planning/{card}",
        },
        "send_back": {
            "what": "Sent back on {key}: {proposal}",
            "becomes": "the lead revises it",
            "joins": True,
            "link": "/planning/{card}",
        },
        "approve_plan": {
            "what": "Approve plan · {key}, {title}",
            "becomes": "its tickets join the line",
            "joins": True,
            "link": "/planning/{card}",
        },
        "review_again": {
            "what": "Review {key} again",
            "becomes": "its review runs again",
            "joins": True,
            "link": "/planning/{card}",
        },
        "queue": {
            "what": "Try again · {ticket}",
            "becomes": "the ticket joins the line",
            "joins": True,
            "link": "/tickets/{ticket}",
        },
        "new_project": {
            "what": "New project · {name}",
            "becomes": "its setup runs first",
            "joins": True,
            "link": "/projects",
        },
        "reorder": {
            "what": "The board's new order",
            "becomes": "the line follows it",
            "joins": False,
            "link": "/board",
        },
        "project_order": {
            "what": "The projects' new order",
            "becomes": "the line follows it",
            "joins": False,
            "link": "/projects",
        },
        "pause": {
            "what": "Pause",
            "becomes": "the line holds",
            "joins": False,
            "link": None,
        },
        "resume": {
            "what": "Resume",
            "becomes": "the line goes on",
            "joins": False,
            "link": None,
        },
        "reserve": {
            "what": "Reserve · {subject} {value}",
            "becomes": "the line follows it",
            "joins": False,
            "link": None,
        },
        "set_aside": {
            "what": "Set aside · {ticket}",
            "becomes": "it leaves the line",
            "joins": False,
            "link": "/tickets/{ticket}",
        },
        "accept_adr": {
            "what": "Accept ADR {value} · {key}",
            "becomes": "accepted; nothing runs",
            "joins": False,
            "link": "/planning/{card}",
        },
        "signoff": {
            "what": "Sign off · {key}, {title}",
            "becomes": "signed off; nothing runs",
            "joins": False,
            "link": "/planning/{card}",
        },
        "reject": {
            "what": "Won't do · {proposal} on {key}",
            "becomes": "closed; nothing runs",
            "joins": False,
            "link": "/planning/{card}",
        },
        "archive": {
            "what": "Archive {key}",
            "becomes": "nothing runs",
            "joins": False,
            "link": "/planning/{card}",
        },
        "drop_seed": {
            "what": "Remove seed · {key}",
            "becomes": "nothing runs",
            "joins": False,
            "link": "/board",
        },
        "pause_project": {
            "what": "Pause {name}",
            "becomes": "its tickets wait",
            "joins": False,
            "link": "/projects",
        },
        "resume_project": {
            "what": "Resume {name}",
            "becomes": "its tickets go on",
            "joins": False,
            "link": "/projects",
        },
        "archive_project": {
            "what": "Archive {name}",
            "becomes": "it leaves the line",
            "joins": False,
            "link": "/projects",
        },
        "unarchive_project": {
            "what": "Bring back {name}",
            "becomes": "it comes back",
            "joins": False,
            "link": "/projects",
        },
        "forget_project": {
            "what": "Forget {name}",
            "becomes": "it leaves every list",
            "joins": False,
            "link": "/projects",
        },
    }
    for kind, exp in expected.items():
        way = WAY.get(kind)
        assert way is not None, f"{kind!r} missing from WAY"
        for field in ("what", "becomes", "joins", "link"):
            assert way[field] == exp[field], (
                f"{kind}.{field}: expected {exp[field]!r}, got {way[field]!r}"
            )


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

    result = pending(metrics.open_db(db_path))
    kinds = [p.kind for p in result]
    # The open request shows with correct content
    assert "plant" in kinds
    assert len(result) == 1
    row = result[0]
    assert row.what == "Plant · "
    assert row.becomes == "a new card; the lead answers it"
    assert row.joins is True
    assert row.link == "/planning"
    # But done and dismissed don't
    assert len(result) == 1


# --- f358-03: pending implements all D2 request words, flags, and subject formats ---


def test_a_pending_plant_with_ask_false_sets_joins_false(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """A plant with ask: false sets joins=False and the right becomes text."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn,
            project,
            "plant",
            None,
            '{"title": "test", "thoughts": "x", "ask": false}',
            AT.isoformat(),
        )
    finally:
        conn.close()
    result = pending(metrics.open_db(db_path))
    assert len(result) == 1
    row = result[0]
    assert row.kind == "plant"
    assert row.what == "Plant · "
    assert row.joins is False
    assert row.becomes == "a new card, kept as an idea"
    assert row.link == "/planning"


def test_send_back_with_thread_slash_proposal_subject_does_not_crash(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """send_back and reject subjects are <thread>/<proposal>; short_key must not crash on them."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn, project, "send_back", "f7/adr-23", '{"text": "Not yet."}', AT.isoformat()
        )
        metrics.add_request(conn, project, "reject", "f9/plan-f9", None, AT.isoformat())
    finally:
        conn.close()
    result = pending(metrics.open_db(db_path))
    kinds = [r.kind for r in result]
    assert "send_back" in kinds
    assert "reject" in kinds
    send_back = next(r for r in result if r.kind == "send_back")
    assert send_back.what == "Sent back on F7: adr-23"
    assert send_back.becomes == "the lead revises it"
    assert send_back.joins is True
    assert send_back.link == "/planning/f7"
    reject = next(r for r in result if r.kind == "reject")
    assert reject.what == "Won't do · plan-f9 on F9"
    assert reject.becomes == "closed; nothing runs"
    assert reject.joins is False
    assert reject.link == "/planning/f9"


def test_new_project_labels_the_new_project_name_not_the_existing_one(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """new_project uses the new project name from value, not the existing project."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn,
            project,
            "new_project",
            None,
            '{"name": "Alpha", "idea": "New project."}',
            AT.isoformat(),
        )
    finally:
        conn.close()
    result = pending(metrics.open_db(db_path))
    assert len(result) == 1
    row = result[0]
    assert row.kind == "new_project"
    assert row.what == "New project · Alpha"
    assert row.becomes == "its setup runs first"
    assert row.joins is True
    assert row.link == "/projects"


def test_archive_with_value_off_says_bring_back(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """archive with value='off' says 'Bring back' instead of 'Archive'."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "archive", "f21", "off", AT.isoformat())
    finally:
        conn.close()
    result = pending(metrics.open_db(db_path))
    assert len(result) == 1
    row = result[0]
    assert row.kind == "archive"
    assert row.what == "Bring back f21"
    assert row.link == "/planning/f21"


def test_a_pending_plant_with_build_sets_becomes_and_joins(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """A plant with build: true sets becomes to the build text and joins=True."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn,
            project,
            "plant",
            None,
            '{"title": "test", "thoughts": "x", "build": true}',
            AT.isoformat(),
        )
    finally:
        conn.close()
    result = pending(metrics.open_db(db_path))
    assert len(result) == 1
    row = result[0]
    assert row.kind == "plant"
    assert row.joins is True
    assert row.becomes == "a new card the lead plans; approved on its own"


def test_unknown_kind_defaults_to_kind_name_and_joins_false(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """A request kind not in WAY defaults to 'kind at the next pick' with joins=False."""
    store(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "some_unknown_kind", "f1", None, AT.isoformat())
    finally:
        conn.close()
    result = pending(metrics.open_db(db_path))
    assert len(result) == 1
    row = result[0]
    assert row.kind == "some_unknown_kind"
    assert row.what == "some_unknown_kind at the next pick"
    assert row.becomes == "at the next pick"
    assert row.joins is False
    assert row.link is None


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
