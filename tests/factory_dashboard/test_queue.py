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
from factory_dashboard.queue import build, lit_plan, live_jobs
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
    ways = [text(w) for w in re.findall(r'<div class="way">(.*?)</div>', html, re.S)]
    assert f"On its way · {PROJECT} Approve plan: f279 · applied at the next pick" in ways
    conn = metrics.open_db(db_path)
    try:
        metrics.finish_request(conn, asked, AT.isoformat(), "approved")
    finally:
        conn.close()
    html = serve().get("/queue").text
    ways = [text(w) for w in re.findall(r'<div class="way">(.*?)</div>', html, re.S)]
    assert not any("Approve plan: f279" in w for w in ways)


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
    # f132-05-floor (row 5) is in Waits, waiting for f132-02-overview-live.
    # Put the live job on row 5 so it appears in a Waits fold.
    at_work(db_path, "developer", ticket="f132-05-floor")
    # Debug: check if lit_plan finds the working row
    conn = metrics.open_db(db_path)
    try:
        plan = lit_plan(conn, NOW)
        assert plan is not None, "lit_plan returned None"
        working_nos = [r.n for r in plan.working]
        live = live_jobs(conn, [PROJECT], NOW)
    finally:
        conn.close()
    assert 5 in working_nos, f"row-5 not in working. Working: {working_nos}"
    assert len(live) > 0, f"No live jobs. live_jobs returned: {[(j.job, j.ticket) for j in live]}"
    page.set_viewport_size({"width": 390, "height": 800})
    client = serve(live=True)
    # Debug: check what the route returns
    resp = client.get("/queue")
    q_now = re.search(r'<section class="q-now" id="q-now">(.*?)</section>', resp.text, re.S)
    open_queue(page, client)
    assert q_now, f"No q-now in response. Response: {resp.text[:2000]}"
    # Debug: check plate content in response
    plate_html = q_now.group(0)
    # The plate should have the link between </details> and </li>
    assert "to-row" in plate_html, f"No to-row link in plate. Plate HTML: {plate_html}"
    # Check if the link is in the full HTML
    full_text = resp.text
    link_idx = full_text.find("to-row")
    context = full_text[max(0, link_idx - 50) : link_idx + 100] if link_idx >= 0 else "NOT FOUND"
    # Verify the plate has the link.
    plate_links = page.evaluate(
        "() => Array.from(document.querySelectorAll('#q-now a.to-row')).map(a => a.href).join(', ')"
    )
    assert "row-5" in plate_links, (
        f"No link for row-5 in plate. Context: {context}. Links: {plate_links}"
    )
    # Verify the fold is closed.
    fold_id = "#q-wait-" + PROJECT + "-f132-02-overview-live"
    assert not is_open(page, fold_id)
    # Click the link in the plate for row 5.
    page.click('a.to-row[href="#row-5"]')
    # Debug: check if the fold exists and what's in it
    fold_exists = page.evaluate(f"() => document.querySelector('{fold_id}') !== null")
    q_waits_exists = page.evaluate("() => document.getElementById('q-waits') !== null")
    fold_open = page.evaluate(
        f"() => {{ const d = document.querySelector('{fold_id}'); return d ? d.open : false; }}"
    )
    q_waits_children = page.evaluate(
        "() => { const w = document.getElementById('q-waits');"
        " return w ? w.innerHTML.substring(0, 500) : 'NOT FOUND'; }"
    )
    assert fold_exists, f"Fold {fold_id} not found"
    assert q_waits_exists, "q-waits not found"
    # The fold should now be open.
    assert fold_open, f"Fold not open. q-waits children: {q_waits_children}"
