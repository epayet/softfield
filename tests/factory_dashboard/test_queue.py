"""The queue page (F279 D6, f279-03): the whole factory's line from the runner's stored plan."""

import re
from collections.abc import Callable
from datetime import UTC, datetime
from html import unescape
from pathlib import Path

from fastapi.testclient import TestClient

from factory_dashboard.queries import local
from runner import metrics
from runner.dispatch import FactoryPlan, PlanLine
from tests.factory_dashboard.conftest import OTHER, PROJECT, open_page, poll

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
    found = re.search(rf'<li class="[a-z]+" id="row-{n}">(.*?)</details></li>', html, re.S)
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


def test_the_belts_key_is_text_under_the_picture_so_a_phone_never_clips_it(
    db_path: Path, serve: Callable[..., TestClient]
) -> None:
    """Review: inside the 360-wide picture the key was cut at "the lea"."""
    store(db_path)
    html = serve().get("/queue").text
    svg = re.search(r'<svg class="conveyor".*?</svg>', html, re.S)
    assert svg and "orange: the lead" not in svg.group(0)
    key = re.search(r'</svg>\s*<p class="belt-key" id="q-belt-key">(.*?)</p>', html, re.S)
    assert key
    assert text(key.group(1)) == (
        "dashed: a job · blue: a developer · orange: the lead · tap a crate for its row"
    )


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
