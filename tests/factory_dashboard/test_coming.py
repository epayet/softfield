"""The desk's Coming side (f6-20, F14, F31 D9): the Plant box, what is on its way, a waiting
plant's edit and cancel, and Didn't go through. Shared helpers stay in ``test_planning``."""

import base64
import json
import re
import sqlite3
from collections.abc import Callable
from datetime import timedelta
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.coming import reading_order, refused_press, reviewed_at
from factory_dashboard.planning import desk
from factory_dashboard.requests import MAX_FILE_BYTES, MAX_FILES
from runner import metrics
from runner.planner import MERGE
from runner.requests import CANCELLED_BY_YOU, PLANT
from tests.factory_dashboard.conftest import (
    NOW,
    OPUS,
    ORIGIN,
    PROJECT,
    _at,
    open_page,
    poll,
    press_and_hold,
    requests_until,
    watch_requests,
)
from tests.factory_dashboard.test_planning import (
    _REVIEW_ADR,
    DUCKS,
    MESSAGE,
    TAKEN,
    _archive,
    _finished,
    _groups,
    _items,
    _page,
    _refused_items,
    _review,
    _seven_points,
    _text,
    _thread,
    _tile,
    _values,
    _write,
)
from tests.layout import DISPLAY, PHONE

# --- Coming group (f6-20) --------------------------------------------------------------------


def _coming(html: str) -> str:
    """The Coming section's markup, from the page's HTML."""
    found = re.search(r'<section id="desk-coming"(.*?)</section>', html, re.S)
    assert found, "no Coming section"
    return found[1]


def _coming_items(html: str) -> list[tuple[str, str]]:
    """Coming's items: (link, title) from the section."""
    section = _coming(html)
    items: list[tuple[str, str]] = []
    seen: set[str] = set()
    # Extract links and their titles
    for link, title in re.findall(
        r'<a href="([^"?]+)[^"]*"[^>]*>\s*<span[^>]*>([^<]*)</span>', section
    ):
        if title not in seen:
            items.append((link, unescape(title)))
            seen.add(title)
    # Extract non-link items (plant requests use <div> wrapping a <span>)
    for title in re.findall(r"<div[^>]*>\s*<span[^>]*>([^<]*)</span>", section):
        if title not in seen:
            items.append(("", unescape(title)))
            seen.add(title)
    return items


def _coming_text(html: str) -> str:
    """Coming's text: tags stripped and entities unescaped."""
    section = _coming(html)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", section)).split())


def _needs_you_count(html: str) -> int:
    """The number of items in the Overview's Needs you section."""
    found = re.search(r'<section id="needs-you"[^>]*>(.*?)</section>', html, re.S)
    assert found, "no Needs you section"
    return len(re.findall(r"<li[^>]*>", found[1]))


NOTE = json.dumps({"text": "Calm colours", "ask": True})
PICK = "planting at the runner's next pick"
ASKED = "Asked: the runner will do it."


def _asked_changes(db_path: Path) -> list[tuple[str | None, dict[str, Any]]]:
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE kind = 'change' ORDER BY id")
        return [(r["subject"], json.loads(r["value"])) for r in rows]
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("way", "lane", "keys"),
    [
        ("ask", False, {"ask": True}),
        ("build", False, {"ask": True, "build": True}),
        ("plant", False, {"ask": False}),
        ("ask", True, {"ask": True, "lane": True}),
        ("build", True, {"ask": True, "build": True, "lane": True}),
    ],
)
def test_the_plant_form_posts_a_plant_request(page, planning, db_path, serve, way, lane, keys):
    """Planting asks the runner: a ``plant`` request, no subject, the note's one box (F31 D7);
    "Ask the lead" and "Build" send it to the lead, "Just plant" doesn't (the owner, 2026-10-08),
    and the fast lane adds ``lane`` (F380 D5)."""
    open_page(page, serve(), "/planning")
    # the textarea and the hidden again
    assert page.locator("#plant textarea[name='text']").count() == 1
    assert page.locator("#plant input[name='again']").count() == 1
    page.fill('#plant textarea[name="text"]', 'Memory "drift" on the frame\nIt forgets.')
    # Select the way
    page.click(f'[data-way="{way}"]')
    if lane:
        page.click('[data-opt="lane"]')
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming")
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE project_id = ?", (planning,))
        asked = [(r["kind"], r["subject"], json.loads(r["value"])) for r in rows]
    finally:
        conn.close()
    words = {"text": 'Memory "drift" on the frame\nIt forgets.'}
    assert asked == [("plant", None, {**words, **keys})]


def test_a_plant_shows_the_idea_in_coming_at_once(page, planning, db_path, serve):
    """With nothing in Coming (#desk-coming absent), typing a note and pressing
    the send button shows #desk-coming holding that note as its title and
    "planting at the runner's next pick", without a reload and before
    Coming's 5 s poll; the textarea is empty afterwards."""
    open_page(page, serve(), "/planning")
    assert page.locator("#desk-coming").count() == 0
    page.fill('#plant textarea[name="text"]', "A note about the frame")
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming", timeout=2000)  # F63: the poll would take ~5 s
    pick = "planting at the runner's next pick"
    assert _coming_lines(page) == ["COMING SEEDS · 1", "A note about the frame", pick]
    assert page.input_value('#plant textarea[name="text"]') == ""
    assert page.locator("#plant-row").count() == 1
    assert page.locator("#plant").count() == 1
    assert page.locator("#desk-coming").count() == 1


def _coming_lines(page) -> list[str]:
    """Coming as the browser shows it, line by line (its heading is drawn in capitals)."""
    return [line for line in page.inner_text("#desk-coming").splitlines() if line.strip()]


def test_a_second_plant_adds_a_second_row(page, planning, db_path, serve):
    """Two plants from the same page, no reload: the form drawn again after the first still
    posts, and Coming holds the two notes in order under "Coming seeds · 2", once each."""
    open_page(page, serve(), "/planning")
    page.fill('#plant textarea[name="text"]', "First note")
    page.click('[data-way="plant"]')
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming >> text=First note")
    page.fill('#plant textarea[name="text"]', "Second note")
    page.click('[data-way="ask"]')
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming >> text=Second note")
    pick = "planting at the runner's next pick"
    assert _coming_lines(page) == ["COMING SEEDS · 2", "First note", pick, "Second note", pick]
    assert page.url.endswith("/planning")  # still the same page: no form went out as a GET
    assert _values(db_path, "plant") == [
        {"text": "First note", "ask": False},
        {"text": "Second note", "ask": True},
    ]
    assert page.locator("#plant-row").count() == 1
    assert page.locator("#plant").count() == 1
    assert page.locator("#desk-coming").count() == 1


def test_a_failed_post_leaves_textarea_and_coming_as_they_were(page, planning, db_path, serve):
    """Start with one idea already planted, so "as it was" is one row; type a note, press Plant;
    the request is refused: the test waits for the refused answer, then the textarea is as typed
    and Coming is as it was."""
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, value, created)"
            " VALUES (?, 'plant', ?, ?)",
            (
                planning,
                json.dumps({"title": "Existing note", "thoughts": "Before."}),
                _at(timedelta(minutes=10)),
            ),
        ),
    )
    open_page(page, serve(), "/planning")
    before = _coming_lines(page)
    assert before == ["COMING SEEDS · 1", "Existing note", "planting at the runner's next pick"]
    fetched: list[str] = []

    def refuse(route) -> None:
        route.fulfill(status=400, body="Bad request")

    page.route("**/requests", refuse)
    page.on("request", lambda request: fetched.append(request.url))
    page.fill('#plant textarea[name="text"]', "The new note")
    watch_requests(page)

    with page.expect_response("**/requests") as response_info:
        page.click("[data-send]")
    response = response_info.value
    assert response.status == 400
    # a re-fetch, if one wrongly followed, starts as the post's answer is handled
    sent = requests_until(page, "afterRequest post /requests")
    assert sent == ["beforeRequest post /requests", "afterRequest post /requests"]

    assert not [url for url in fetched if "/planning" in url]
    assert page.input_value('#plant textarea[name="text"]') == "The new note"
    assert _coming_lines(page) == before


def test_a_stored_plant_empties_the_box_even_when_the_new_form_never_comes(
    page, planning, db_path, serve
):
    """The post is stored and the re-fetch of the page fails (the Wi-Fi dropped): the box is
    empty all the same, so a second press can't plant the same note twice."""
    open_page(page, serve(), "/planning")
    page.route("**/planning", lambda route: route.abort())
    page.fill('#plant textarea[name="text"]', "Stored once")
    watch_requests(page)
    page.click('[data-way="plant"]')
    page.click("[data-send]")
    page.wait_for_selector("#plant-status >> text=Asked")
    requests_until(page, "afterRequest post /requests")
    # the two re-fetches (the form, Coming) have failed by now
    refetched = f"afterRequest get {ORIGIN}/planning"
    assert requests_until(page, refetched, 2).count(refetched) == 2
    assert page.input_value('#plant textarea[name="text"]') == ""
    assert page.locator("#desk-coming").count() == 0
    page.click("[data-send]")  # the empty box is required: nothing is sent
    assert page.evaluate("() => window.requests").count("beforeRequest post /requests") == 1
    assert _values(db_path, "plant") == [{"text": "Stored once", "ask": False}]


def test_an_open_plant_request_shows_in_coming_with_its_title(planning, db_path, serve):
    """A pending plant: its title and the words "planting at the runner's next pick", no link."""
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, value, created)"
            " VALUES (?, 'plant', ?, ?)",
            (
                planning,
                json.dumps({"title": "Memory drift on the frame", "thoughts": "It forgets."}),
                _at(timedelta(minutes=5)),
            ),
        ),
    )
    client = serve()
    html = _page(client)
    assert "desk-coming" in html
    assert _coming_items(html) == [("", "Memory drift on the frame")]
    assert "planting at the runner's next pick" in _coming_text(html)


def test_a_done_plant_does_not_show_in_coming(planning, db_path, serve):
    """Once the plant is done, the Coming section disappears."""
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, value, created, done, result)"
            " VALUES (?, 'plant', ?, ?, ?, ?)",
            (
                planning,
                json.dumps({"title": "Done plant"}),
                _at(timedelta(minutes=5)),
                NOW.isoformat(),
                "planted ",
            ),
        ),
    )
    client = serve()
    html = _page(client)
    assert '<section id="desk-coming"' not in html


@pytest.mark.parametrize("value", ["not JSON", '["a list"]'])
def test_a_plant_the_runner_will_refuse_still_shows(planning, db_path, serve, value):
    """``POST /requests`` stores any value: until the runner refuses it, the plant shows on
    its way on the desk, and neither the desk nor the Overview fails (f6-planning-room-F2;
    since F339 the Overview's Queue is the runner's plan, which holds no plant)."""
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, "plant", None, value, NOW.isoformat()),
    )
    client = serve()
    assert _coming_items(_page(client)) == [("", "Your idea")]
    assert client.get("/").status_code == 200


def _answers(html: str) -> str:
    """The "Your answers wanted" group's markup."""
    return _groups(html).get("answers", "")


def _dashed(html: str, link: str) -> int:
    """How many dashed (on its way) items in "Your answers wanted" link to ``link``."""
    found = re.findall(r'<a href="([^"?]+)[^"]*"[^>]*class="[^"]*on-its-way-item', _answers(html))
    return found.count(link)


def test_a_thread_with_open_plan_message_request_shows_in_answers_wanted(planning, db_path, serve):
    """A thread whose last stored message is the lead's: an open plan_message request makes its
    one box dashed, "waiting for the lead", and nothing shows in Coming seeds."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, created)"
            " VALUES (?, 'plan_message', 'f6', ?)",
            (planning, _at(timedelta(minutes=5))),
        ),
    )
    html = _page(serve())
    assert '<section id="desk-coming"' not in html
    assert [i for i in _items(_answers(html)) if i[0] == "/planning/f6"] == [
        ("/planning/f6", "The planning room")
    ]
    assert _dashed(html, "/planning/f6") == 1
    assert "waiting for the lead" in _text(_answers(html))


def test_a_general_message_request_is_a_dashed_answers_item(planning, db_path, serve):
    """The general thread has no stored message: an open request still makes its dashed box."""
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, created)"
            " VALUES (?, 'plan_message', ?, ?)",
            (
                planning,
                "general",
                _at(timedelta(minutes=5)),
            ),
        ),
    )
    html = _page(serve())
    assert '<section id="desk-coming"' not in html
    assert _dashed(html, "/planning/general") == 1
    assert "waiting for the lead" in _text(_answers(html))


def test_a_thread_with_open_planner_row_shows_in_answers_wanted(planning, db_path, serve):
    """F6's last message is the owner's; an open planner row about F6 keeps its dashed box."""
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "f6#2", "a message", _at(timedelta(minutes=5))
        ),
    )
    client = serve()
    html = _page(client)
    assert '<section id="desk-coming"' not in html
    assert _dashed(html, "/planning/f6") == 1
    assert "next, after f1-04-live" in _text(_answers(html))


def test_a_starred_threads_reply_is_first_in_the_line_the_desk_shows(planning, db_path, serve):
    """F333 D2: `reply_line` passes the project's starred threads to `dispatch.plan`, so the
    places it says are the runner's: f86, starred, is next; unstarred, it is third again."""
    client = _line(serve, db_path, planning, writing=False)

    def star(at: str | None):
        def write(conn: sqlite3.Connection) -> None:
            thread = metrics.planner_thread(conn, planning, "f86", _at(timedelta(hours=1)))
            metrics.set_thread_starred(conn, thread["id"], at)

        return write

    _write(db_path, star(_at(timedelta(minutes=1))))
    assert sorted(_boxes(_page(client))) == [
        ("f84", "f84 2nd in line", False),
        ("f85", "f85 3rd in line", False),
        ("f86", "★ Starred f86 next, after f1-04-live", False),
    ]
    _write(db_path, star(None))
    assert [text for _, text, _ in _boxes(_page(client))][2] == "f86 3rd in line"


@pytest.mark.parametrize(
    ("ahead", "which"), [(timedelta(days=2), "weekly"), (timedelta(hours=2), "5-hour")]
)
def test_a_reply_parked_for_a_limit_says_which_and_until_when(
    planning, db_path, serve, ahead, which
):
    """The owner (2026-10-08): with Claude's week used up, the thread said "at the factory's
    next pick" while its planner job was parked until the reset. A wait past 5 hours is the
    week's."""
    until = NOW + ahead
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn,
            planning,
            "planner",
            "f6#2",
            "a message",
            _at(timedelta(minutes=5)),
            until.isoformat(),
        ),
    )
    words = f"waits for Claude's {which} limit, until {until.astimezone():%a %H:%M}"
    client = serve()
    assert f"waiting for the lead · {words}" in _text(_answers(_page(client)))
    assert f"Next for the lead · {words}" in _text(_thread(client, "f6"))
    assert f"Your next reply: {words}." in _text(_page(client))


def test_coming_skips_a_job_whose_run_has_stopped_beating(planning, db_path, serve):
    """A run that died leaves its job ``running``: Coming says what the tile says, the next
    pick, not "after" a job nothing runs (f6-planning-room-F1)."""
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "f6#2", "a message", _at(timedelta(minutes=5))
        ),
    )
    html = _page(serve(heartbeat_age=timedelta(hours=2)))
    assert "Your next reply: at the factory's next pick." in _tile(html, "factory-now")
    assert "waiting for the lead · at the factory's next pick" in _text(_answers(html))


def test_a_thread_with_both_open_request_and_planner_row_shows_once(planning, db_path, serve):
    """A thread with both an open request and an open planner row shows once, dashed."""
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, created)"
            " VALUES (?, 'plan_message', ?, ?)",
            (
                planning,
                "general",
                _at(timedelta(minutes=5)),
            ),
        ),
    )
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "general#1", "a message", _at(timedelta(minutes=4))
        ),
    )
    client = serve()
    html = _page(client)
    assert '<section id="desk-coming"' not in html
    assert _dashed(html, "/planning/general") == 1
    assert [i for i in _items(_answers(html)) if i[0] == "/planning/general"] == [
        ("/planning/general", "General")
    ]


def test_after_the_request_is_done_and_the_lead_replies_the_box_goes_solid(
    planning, db_path, serve
):
    """The owner's open message makes the general thread's box dashed; once the runner has
    stored it, an open planner job keeps it dashed; once the lead's reply is stored, it is solid
    and counts."""
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "plan_message", "general", "{}", _at(timedelta(minutes=5))
        ),
    )
    client = serve()
    before = _count(_page(client))
    assert _dashed(_page(client), "/planning/general") == 1

    def picked(conn: sqlite3.Connection) -> None:
        conn.execute(
            "UPDATE owner_requests SET done = ? WHERE kind = 'plan_message'",
            (_at(timedelta(minutes=4)),),
        )
        thread = metrics.planner_thread(conn, planning, "general", _at(timedelta(minutes=4)))["id"]
        metrics.add_planner_message(conn, thread, "owner", _at(timedelta(minutes=4)), "And test 1?")
        metrics.queue_job(
            conn, planning, "planner", "general#1", "a message", _at(timedelta(minutes=4))
        )

    _write(db_path, picked)
    html = _page(client)
    assert _dashed(html, "/planning/general") == 1
    assert _count(html) == before

    def replied(conn: sqlite3.Connection) -> None:
        thread = metrics.planner_thread(conn, planning, "general", _at(timedelta(minutes=4)))["id"]
        metrics.add_planner_message(conn, thread, "lead", _at(timedelta(minutes=1)), "It passes.")

    _write(db_path, replied)
    html = _page(client)
    assert '<section id="desk-coming"' not in html
    assert _dashed(html, "/planning/general") == 0
    assert ("/planning/general", "General") in _items(_answers(html))
    assert _count(html) == before + 1


def test_a_first_message_on_a_card_with_no_thread_is_a_dashed_answers_item(
    planning, db_path, serve
):
    """F9 is an idea card nobody has talked about: the runner makes its thread at its next pick,
    but the owner's message shows at once as a dashed box, and F9 leaves the seeds."""
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "plan_message", "f9", "{}", _at(timedelta(minutes=5))
        ),
    )
    html = _page(serve())
    assert '<section id="desk-coming"' not in html
    assert _dashed(html, "/planning/f9") == 1
    assert ("/planning/f9", "Parallel developers") in _items(_answers(html))
    assert "waiting for the lead" in _text(_answers(html))
    assert "/planning/f9" not in _groups(html).get("seeds", "")


def test_an_open_plant_request_is_all_coming_seeds_holds(planning, db_path, serve):
    """Coming's heading reads "Coming seeds" and holds the plant, nothing about a thread."""
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, value, created)"
            " VALUES (?, 'plant', ?, ?)",
            (planning, json.dumps({"text": "A new idea"}), _at(timedelta(minutes=10))),
        ),
    )
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "f6#2", "a message", _at(timedelta(minutes=5))
        ),
    )
    html = _page(serve())
    assert "Coming seeds · 1" in _coming(html)
    assert "A new idea" in _coming(html)
    assert "/planning/f6" not in _coming(html)


def test_after_the_leads_reply_the_box_goes_solid(planning, db_path, serve):
    """Once the lead's reply is stored, the thread's box in "Your answers wanted" is solid."""
    # First verify the box is dashed with an open planner row
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "f6#2", "a message", _at(timedelta(minutes=5))
        ),
    )
    client = serve()
    html = _page(client)
    assert _dashed(html, "/planning/f6") == 1

    # Now the lead replies: add a lead message to f6
    _write(db_path, lambda conn: _seven_points(conn, planning))

    html = _page(client)
    assert '<section id="desk-coming"' not in html
    assert _dashed(html, "/planning/f6") == 0
    assert ("/planning/f6", "The planning room") in _items(_groups(html)["answers"])


def test_a_waiting_message_adds_nothing_to_the_counts_and_takes_its_proposals_off(
    planning, db_path, serve
):
    """A message waits for the lead: its dashed box adds nothing to the Planning tab's count or
    the Overview's Needs you, and its thread's proposals leave the count (F100)."""
    # First check the count without Coming
    client = serve()
    html = _page(client)
    planning_tab = re.search(
        r'<a href="/planning\?project=coucou"[^>]*id="planning-tab">Planning · (\d+)</a>', html
    )
    base_count = int(planning_tab[1]) if planning_tab else 0
    # The Overview's "Needs you" is on the home page, not /planning
    overview = client.get("/").text
    base_needs = _needs_you_count(overview)

    # Now add Coming items
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "f6#2", "a message", _at(timedelta(minutes=5))
        ),
    )
    html = _page(client)
    # F6's proposals join its conversation's box (F210 D1), dashed, and it doesn't count
    groups = _groups(html)
    assert list(groups) == ["ripe", "answers", "seeds"]
    assert _dashed(html, "/planning/f6") == 1
    # The Planning tab count drops by f6's box only: with the owner's message waiting for the
    # lead its plan and ADR are being revised, not waiting for the owner (F100)
    planning_tab = re.search(
        r'<a href="/planning\?project=coucou"[^>]*id="planning-tab">Planning · (\d+)</a>', html
    )
    assert planning_tab and planning_tab[1] == str(base_count - 1)
    # The Overview's Needs you is unchanged: the desk is one line whatever its count
    assert _needs_you_count(client.get("/").text) == base_needs


def test_coming_heading_shows_the_item_count(planning, db_path, serve):
    """With a plant and a thread on its way, the heading counts the plant only."""
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, value, created)"
            " VALUES (?, 'plant', ?, ?)",
            (
                planning,
                json.dumps({"title": "First idea", "thoughts": "One."}),
                _at(timedelta(minutes=10)),
            ),
        ),
    )
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "f6#2", "a message", _at(timedelta(minutes=5))
        ),
    )
    html = _page(serve())
    assert "Coming seeds · 1" in _coming(html)


def _count(html: str) -> int:
    tab = re.search(r'id="planning-tab">Planning · (\d+)</a>', html)
    assert tab, "no Planning tab"
    return int(tab[1])


def _waits_on_the_desk(html: str) -> int:
    # the project's own desk plate in Needs you, alone or among several (F132 D6, F97 D2)
    plate = rf'<a id="desk-entry(?:-{re.escape(PROJECT)})?" class="desk-plate"[^>]*><b>(\d+)</b>'
    said = re.search(plate, html)
    return int(said[1]) if said else 0


def test_a_refused_plant_waits_first_on_the_desk_with_its_words_and_counts(
    planning, db_path, db, serve
):
    client = serve()
    before = _count(_page(client)), _waits_on_the_desk(client.get("/").text)
    asked = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    html = _page(client)
    assert next(iter(_groups(html))) == "refused"
    assert "Didn't go through" in _text(html.split('id="desk-refused"', 1)[1])
    item = _refused_items(html)[str(asked)]
    for words in ("Rubber ducks", "Yellow ones. For Mum.", TAKEN, "Try again", "Dismiss"):
        assert words in item
    assert _count(html) == before[0] + 1
    assert _waits_on_the_desk(client.get("/").text) == before[1] + 1
    [refused, *_] = desk(db, PROJECT, NOW)
    assert (refused.key, refused.name, refused.color) == (
        "refused",
        "Didn't go through",
        "--hazard",
    )
    assert [i.title for i in refused.items] == ["Rubber ducks"]


def test_a_new_project_the_runner_couldnt_make_keeps_its_idea_on_the_desk(planning, db_path, serve):
    """F122 review: the Projects page's waiting plate goes once the request is done, so a
    refusal's words wait here, with no Try again (sending again would make another folder)."""
    value = json.dumps(
        {"name": "Bird log", "idea": "Birds I <see>.", "built_with": "", "app": True}
    )
    asked = _finished(db_path, planning, "new_project", None, value, "GitError: no git")
    _finished(db_path, planning, "new_project", None, value, "set up in ~/code/bird-log; …")
    html = _page(serve())
    items = _refused_items(html)
    assert list(items) == [str(asked)]
    for words in ("Your new project Bird log", "Birds I <see>.", "GitError: no git"):
        assert words in items[str(asked)]
    assert "Try again" not in items[str(asked)] and "Dismiss" in items[str(asked)]


def test_a_refused_save_of_a_memory_file_keeps_its_text_on_the_desk(planning, db_path, serve):
    """F401 D5: the file's name, the text and why, with no Try again: the Memory page has it."""
    value = json.dumps({"text": "# Mine\n\n- Phone <first>\n", "base": "0a1b"})
    why = "not saved: owner.md changed after you opened it"
    asked = _finished(db_path, planning, "save_memory", "you", value, why)
    _finished(db_path, planning, "save_memory", "engineering", value, "saved in ~/.config/x/e.md")
    items = _refused_items(_page(serve()))
    assert list(items) == [str(asked)]
    for words in ("Your edit of owner.md", "Phone <first>", why, "Dismiss"):
        assert words in items[str(asked)]
    assert "Try again" not in items[str(asked)]
    # saved again from the Memory page: the refused one leaves the desk
    _finished(db_path, planning, "save_memory", "you", value, "saved in ~/.config/x/owner.md")
    assert not _refused_items(_page(serve()))


def test_a_refused_message_shows_and_try_again_opens_its_thread_with_it(planning, db_path, serve):
    message = json.dumps({"text": "Make it <calm>.", "comments": {"2": "Shorter."}})
    asked = _finished(db_path, planning, "plan_message", "f6", message, "the thread is gone")
    client = serve()
    html = _page(client)
    item = _refused_items(html)[str(asked)]
    assert "Your message on The planning room" in item
    assert "Make it <calm>. On point 2: Shorter." in item and "the thread is gone" in item
    again = re.search(rf'<a id="again-{asked}" href="([^"]+)"', html)
    assert again and unescape(again[1]) == f"/planning/f6?project={PROJECT}&again={asked}#reply"
    thread = client.get(unescape(again[1]).split("#")[0]).text
    box = re.search(r'<textarea name="text"[^>]*>(.*?)</textarea>', thread, re.S)
    assert box and unescape(box[1]) == "Make it <calm>.\n\nOn point 2: Shorter."
    # nothing is posted until the owner presses Send
    rows = sqlite3.connect(db_path).execute("SELECT count(*) FROM owner_requests").fetchone()
    assert rows[0] == 1


@pytest.mark.parametrize(
    ("project_of", "result"),
    [("ours", "queued for the lead"), ("ours", None), ("elsewhere", "refused")],
)
def test_try_again_fills_the_box_only_with_a_refused_message_of_ours(
    planning, db_path, serve, project_of, result
):
    """A message that worked, one on its way (the box then takes notes, F267), or another
    project's: the box stays empty."""
    found: list[int] = [planning]
    if project_of == "elsewhere":
        _write(db_path, lambda conn: found.append(metrics.upsert_project(conn, "elsewhere")))
    asked = _finished(db_path, found[-1], "plan_message", "f6", '{"text": "Hi."}', result)
    thread = serve().get(f"/planning/f6?again={asked}").text
    reply = re.search(r'<form id="reply".*?</form>', thread, re.S)
    assert reply
    assert ("plated" in reply[0].split(">", 1)[0]) == (result is None)
    box = re.search(r'<textarea name="text"[^>]*>(.*?)</textarea>', reply[0], re.S)
    assert box and box[1] == ""


def test_a_refused_send_back_tries_again_on_its_thread(planning, db_path, serve):
    asked = _finished(
        db_path, planning, "send_back", "f6/plan", '{"text": "", "comments": {"1": "No."}}', "x"
    )
    html = _page(serve())
    assert "On point 1: No." in _refused_items(html)[str(asked)]
    again = re.search(rf'<a id="again-{asked}" href="([^"]+)"', html)
    assert again and unescape(again[1]).startswith("/planning/f6?")


@pytest.mark.parametrize(
    ("kind", "subject", "value", "result"),
    [
        ("plant", None, DUCKS, "planted .softfield/cards/f12-rubber-ducks.md, queued for the lead"),
        ("plant", None, DUCKS, None),
        ("approve_plan", "f6", None, "there is no plan/f6 to approve"),
        ("pause", None, None, "already paused, since 12:00"),
        ("plant", "general/seed-1", None, "the general thread has no proposal seed-1"),
        ("plan_message", "f6", '{"text": "Go."}', "queued for the lead"),
    ],
)
def test_a_worked_or_wordless_request_never_shows_and_the_group_isnt_drawn(
    planning, db_path, db, serve, kind, subject, value, result
):
    _finished(db_path, planning, kind, subject, value, result)
    assert desk(db, PROJECT, NOW)[0].items == []
    html = _page(serve())
    assert "desk-refused" not in html and "Didn't go through" not in html


def test_a_dismissed_or_dismissing_request_leaves_the_desk(planning, db_path, db, serve):
    """Dismissed by the runner, or a dismiss on its way: gone, a reload doesn't bring it back."""
    gone = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    going = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    kept = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    _write(db_path, lambda conn: metrics.dismiss_request(conn, gone, NOW.isoformat()))
    _finished(db_path, planning, "dismiss", str(going), None, None)
    # a dismiss the runner refused leaves its item
    _finished(db_path, planning, "dismiss", str(kept), None, "there is no request")
    assert list(_refused_items(_page(serve()))) == [str(kept)]
    assert len(desk(db, PROJECT, NOW)[0].items) == 1


def test_try_again_on_a_plant_fills_the_plant_form_and_posts_nothing(
    page, planning, db_path, serve
):
    asked = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    open_page(page, serve(), "/planning")
    page.click(f"#again-{asked}")
    assert (
        page.input_value('#plant textarea[name="text"]') == "Rubber ducks\n\nYellow ones.\nFor Mum."
    )
    rows = sqlite3.connect(db_path).execute("SELECT count(*) FROM owner_requests").fetchone()
    assert rows[0] == 1


def test_dismiss_takes_the_item_off_at_once_and_a_reload_keeps_it_off(
    page, planning, db_path, serve
):
    asked = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    client = serve()
    open_page(page, client, "/planning")
    page.click(f"#dismiss-{asked}")
    page.wait_for_selector(f"#refused-{asked}.dismissing >> text=Asked")
    assert not page.locator(f"#refused-{asked} .refused-body").is_visible()
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE kind = 'dismiss'").fetchall()
        assert [(r["subject"], r["value"]) for r in rows] == [(str(asked), None)]
    finally:
        conn.close()
    page.reload()
    assert page.locator(f"#refused-{asked}").count() == 0


# --- Try again carries what it retries: one card per note (F48 D2) ---------------------------


def _retry(value: str, again: object) -> str:
    return json.dumps({**json.loads(value), "again": again})


@pytest.mark.parametrize(
    ("kind", "subject", "value", "why", "retried_as"),
    [
        ("plant", None, DUCKS, TAKEN, "plant"),
        ("plan_message", "f6", MESSAGE, "the thread is gone", "plan_message"),
        ("send_back", "f6/plan", MESSAGE, "F6 has no proposal plan", "plan_message"),
        ("send_back", "f6/plan", MESSAGE, "F6 has no proposal plan", "send_back"),
    ],
)
@pytest.mark.parametrize("again", [str, int], ids=["as the form sends it", "a number"])
def test_a_retried_request_leaves_the_desk_and_a_retry_refused_shows_alone(
    planning, db_path, serve, kind, subject, value, why, retried_as, again
):
    """Pending, the retry stands for the refused request it names; refused too, it shows as
    the one card for the note; worked, neither shows."""
    other = _finished(db_path, planning, "plant", None, DUCKS, "an idea has a title, on one line")
    asked = _finished(db_path, planning, kind, subject, value, why)
    assert list(_refused_items(_page(serve()))) == [str(other), str(asked)]
    to = subject if retried_as == "send_back" else subject and "f6"
    retry = _finished(db_path, planning, retried_as, to, _retry(value, again(asked)), None)
    assert list(_refused_items(_page(serve()))) == [str(other)]
    _write(db_path, lambda conn: metrics.finish_request(conn, retry, NOW.isoformat(), why))
    assert list(_refused_items(_page(serve()))) == [str(other), str(retry)]
    # the retry dismissed: the note it stood for stays off the desk
    _write(db_path, lambda conn: metrics.dismiss_request(conn, retry, NOW.isoformat()))
    assert list(_refused_items(_page(serve()))) == [str(other)]


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        ("plant", lambda asked: _retry(DUCKS, asked + 1)),  # another request's retry
        ("plant", lambda asked: _retry(DUCKS, f"{asked} ")),
        ("plant", lambda asked: _retry(DUCKS, [asked])),
        ("plant", lambda asked: _retry(DUCKS, True)),
        ("plant", lambda asked: f"again {asked}"),
        ("plant", lambda asked: json.dumps([{"again": asked}])),
        ("dismiss", lambda asked: json.dumps({"again": asked})),  # not a kind with words
    ],
)
def test_only_a_request_naming_it_as_again_takes_a_refused_one_off(
    planning, db_path, serve, kind, value
):
    asked = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    _finished(db_path, planning, kind, None, value(asked), "x" if kind == "dismiss" else None)
    assert str(asked) in _refused_items(_page(serve()))


def test_an_earlier_or_another_projects_request_takes_nothing_off(planning, db_path, serve):
    """``again`` names a request made before it, in its own project: a value can't hide a
    refusal that comes later, or another project's."""
    found: list[int] = []
    _write(db_path, lambda conn: found.append(metrics.upsert_project(conn, "elsewhere")))
    early = _finished(db_path, planning, "plant", None, _retry(DUCKS, "3"), None)
    theirs = _finished(db_path, found[0], "plant", None, _retry(DUCKS, "3"), None)
    asked = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    assert (early, theirs, asked) == (1, 2, 3)
    assert list(_refused_items(_page(serve()))) == [str(asked)]


def _reply_box(html: str) -> tuple[str, str]:
    """The reply form's hidden ``again`` and the words waiting in its box."""
    form = html.split('<form id="reply"', 1)[1].split("</form>", 1)[0]
    again = re.search(r'<input type="hidden" name="again" value="([^"]*)">', form)
    box = re.search(r'<textarea name="text"[^>]*>(.*?)</textarea>', form, re.S)
    assert again and box
    return again[1], unescape(box[1])


def test_the_reply_form_carries_the_refused_message_it_retries_until_it_is_retried(
    planning, db_path, serve
):
    asked = _finished(db_path, planning, "plan_message", "f6", MESSAGE, "the thread is gone")
    client = serve()
    assert _reply_box(_thread(client, "f6")) == ("", "")
    assert _reply_box(_thread(client, f"f6?again={asked}")) == (str(asked), "Make it calm.")
    # one that isn't a refused message of this thread's names nothing
    assert _reply_box(_thread(client, f"f6?again={asked + 5}")) == ("", "")
    assert _reply_box(_thread(client, f"general?again={asked}")) == ("", "")
    # retried, and that retry refused: the old link's words are no longer waiting
    _finished(db_path, planning, "plan_message", "f6", _retry(MESSAGE, str(asked)), "still gone")
    assert _reply_box(_thread(client, f"f6?again={asked}")) == ("", "")


def test_try_again_then_plant_sends_one_retry_and_its_card_leaves_at_once(
    page, planning, db_path, serve
):
    """The retry names the request it retries; its card goes with the send, the other stays;
    the next plant from the same form is a note of its own."""
    asked = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    kept = _finished(db_path, planning, "plant", None, DUCKS, "an idea has a title, on one line")
    open_page(page, serve(), "/planning")
    page.click(f"#again-{asked}")
    assert page.input_value('#plant input[name="again"]') == str(asked)
    page.click('[data-way="plant"]')
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming")
    page.wait_for_selector(f"#refused-{asked}", state="detached")
    assert page.locator(f"#refused-{kept}").is_visible()
    assert page.input_value('#plant input[name="again"]') == ""
    words = {"text": "Rubber ducks\n\nYellow ones.\nFor Mum.", "ask": False}
    assert _values(db_path, "plant")[2:] == [{**words, "again": str(asked)}]
    page.fill('#plant textarea[name="text"]', "Another thought")
    page.click('[data-way="plant"]')
    page.click("[data-send]")
    for _ in range(50):  # until the second plant is written
        if len(_values(db_path, "plant")) == 4:
            break
        page.wait_for_timeout(100)
    assert _values(db_path, "plant")[3:] == [{"text": "Another thought", "ask": False}]
    page.reload()
    assert page.locator(f"#refused-{asked}").count() == 0
    assert page.locator(f"#refused-{kept}").is_visible()


def test_the_last_retried_card_takes_its_group_with_it(page, planning, db_path, serve):
    asked = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    open_page(page, serve(), "/planning")
    page.click(f"#again-{asked}")
    page.click("[data-send]")
    page.wait_for_selector("#desk-refused", state="detached")
    page.wait_for_selector("#desk-coming")
    assert page.locator("#desk-seeds").is_visible()


def test_a_message_retried_from_its_reply_box_names_what_it_retries(page, planning, db_path, serve):
    asked = _finished(db_path, planning, "plan_message", "f6", MESSAGE, "the thread is gone")
    client = serve()
    open_page(page, client, f"/planning/f6?again={asked}")
    assert page.input_value('#reply textarea[name="text"]') == "Make it calm."
    page.click('#reply button[type="submit"]')
    page.wait_for_selector("#reply.plated")  # F267: sent, the box takes notes
    assert _values(db_path, "plan_message")[1:] == [
        {"text": "Make it calm.", "comments": {}, "again": str(asked)}
    ]
    assert _refused_items(_page(client)) == {}


def _waiting(html: str, request_id: int) -> tuple[str, str]:
    """A plant's row in Coming: its tag (``details`` while it opens, ``div`` once a change is
    on its way) and its markup."""
    found = re.search(
        rf'<(details|div) class="[^"]*" id="waiting-{request_id}".*?</\1>', _coming(html), re.S
    )
    assert found, f"no row for request {request_id}"
    return found[1], found[0]


def test_a_waiting_plant_opens_with_its_words_save_and_cancel_it(planning, db_path, serve):
    """A one-box note opens as its one text, an older plant as its title and thoughts; each
    row holds its own words only."""
    note = _finished(db_path, planning, "plant", None, NOTE, None)
    ducks = _finished(db_path, planning, "plant", None, DUCKS, None)
    html = _page(serve())
    tag, row = _waiting(html, note)
    assert tag == "details" and "on-its-way-item" not in row
    assert re.search(r'<textarea name="text"[^>]*>Calm colours</textarea>', row)
    assert 'name="title"' not in row and "Rubber ducks" not in row
    assert f'id="save-{note}"' in row and f'id="cancel-{note}"' in row
    tag, row = _waiting(html, ducks)
    assert tag == "details"
    assert re.search(r'<input name="title" required value="Rubber ducks"', row)
    assert re.search(r'<textarea name="thoughts"[^>]*>Yellow ones.\nFor Mum.</textarea>', row)
    assert 'name="text"' not in row and "Calm colours" not in row


def test_an_edit_on_its_way_shows_the_new_title_and_the_row_opens_no_more(planning, db_path, serve):
    """The plant with an open change shows it, dashed, its status polling; the other plant's
    row is as it was: it still opens, with its own title."""
    note = _finished(db_path, planning, "plant", None, NOTE, None)
    ducks = _finished(db_path, planning, "plant", None, DUCKS, None)
    edit = json.dumps({"text": "Calmer colours\nNothing bright."})
    change = _finished(db_path, planning, "change", str(note), edit, None)
    html = _page(serve())
    tag, row = _waiting(html, note)
    assert tag == "details" and "on-its-way-plant" in row
    assert "on-its-way-item" not in row
    assert "Tap to edit again" in row
    assert re.search(r'<textarea name="text"[^>]*>Calmer colours\nNothing bright\.</textarea>', row)
    assert f'id="save-{note}"' in row and f'id="cancel-{note}"' in row
    assert f'hx-get="/requests/{change}"' in row
    tag, row = _waiting(html, ducks)
    assert tag == "details" and _text(row).startswith(f"Rubber ducks {PICK} ")
    assert _coming_items(html) == [("", "Calmer colours Nothing bright."), ("", "Rubber ducks")]


def test_a_plant_with_two_edits_on_its_way_shows_the_later_edit(planning, db_path, serve):
    """Two edits on the same plant: the later one's title and words show, the editor holds
    them, Save and Cancel it still appear."""
    note = _finished(db_path, planning, "plant", None, NOTE, None)
    first = json.dumps({"text": "First edit"})
    second = json.dumps({"text": "Second edit"})
    _finished(db_path, planning, "change", str(note), first, None)
    change = _finished(db_path, planning, "change", str(note), second, None)
    html = _page(serve())
    tag, row = _waiting(html, note)
    assert tag == "details" and "on-its-way-plant" in row
    assert re.search(r'<textarea name="text"[^>]*>Second edit</textarea>', row)
    assert f'id="save-{note}"' in row and f'id="cancel-{note}"' in row
    assert f'hx-get="/requests/{change}"' in row
    assert _coming_items(html) == [("", "Second edit")]


def test_a_titled_plant_with_two_edits_shows_the_later_edit(planning, db_path, serve):
    """A titled plant with two edits on its way shows the later edit's title and thoughts
    in the editor, and the summary holds the later title."""
    plant = _finished(db_path, planning, "plant", None, DUCKS, None)
    first = json.dumps({"title": "First title", "thoughts": "First thoughts"})
    second = json.dumps({"title": "Second title", "thoughts": "Second thoughts"})
    _finished(db_path, planning, "change", str(plant), first, None)
    change = _finished(db_path, planning, "change", str(plant), second, None)
    html = _page(serve())
    tag, row = _waiting(html, plant)
    assert tag == "details" and "on-its-way-plant" in row
    assert re.search(r'<input name="title" required value="Second title"', row)
    assert re.search(r'<textarea name="thoughts"[^>]*>Second thoughts</textarea>', row)
    assert 'name="text"' not in row
    assert f'id="save-{plant}"' in row and f'id="cancel-{plant}"' in row
    assert f'hx-get="/requests/{change}"' in row
    assert _coming_items(html) == [("", "Second title")]


def test_a_cancel_on_its_way_strikes_the_plant_through(planning, db_path, serve):
    """A cancel wins over an edit made before or after it, as the runner applies them."""
    ducks = _finished(db_path, planning, "plant", None, DUCKS, None)
    _finished(db_path, planning, "change", str(ducks), json.dumps({"title": "Geese"}), None)
    cancel = _finished(db_path, planning, "change", str(ducks), '{"cancel": true}', None)
    _finished(db_path, planning, "change", str(ducks), json.dumps({"title": "Swans"}), None)
    tag, row = _waiting(_page(serve()), ducks)
    assert tag == "div" and "on-its-way-item" in row
    assert re.search(r'<span class="desk-title strikethrough">Rubber ducks</span>', row)
    assert _text(row) == f"Rubber ducks cancelling at the runner's next pick {ASKED}"
    assert f'hx-get="/requests/{cancel}"' in row and "<button" not in row


def test_a_change_the_runner_finished_shows_no_more(planning, db_path, serve):
    """Only an open change counts: once the runner has applied or refused it, the plant
    (still waiting, say the change was refused) opens again."""
    ducks = _finished(db_path, planning, "plant", None, DUCKS, None)
    _finished(db_path, planning, "change", str(ducks), '{"cancel": true}', "a change is JSON")
    tag, row = _waiting(_page(serve()), ducks)
    assert tag == "details" and "strikethrough" not in row


def test_a_seeds_plant_offers_cancel_it_only(planning, db_path, serve):
    """The runner refuses an edit of a seed's words (they are the lead's)."""
    seed = _finished(db_path, planning, "plant", "general/seed-1", None, None)
    tag, row = _waiting(_page(serve()), seed)
    assert tag == "details" and f'id="cancel-{seed}"' in row
    assert "<form" not in row and f'id="save-{seed}"' not in row


def test_a_change_that_came_too_late_keeps_a_row_for_the_runners_word(planning, db_path, serve):
    """The page was drawn before the runner took the plant, and the owner saved from it: the
    plant has left Coming, and the change's row stays with its status, where "too late:
    already planted" shows. A change on a message isn't the desk's."""
    ducks = _finished(db_path, planning, "plant", None, DUCKS, "planted f9-rubber-ducks")
    said = _finished(db_path, planning, "plan_message", "general", MESSAGE, "sent")
    change = _finished(db_path, planning, "change", str(ducks), '{"cancel": true}', None)
    _finished(db_path, planning, "change", str(said), '{"cancel": true}', None)
    _finished(db_path, planning, "change", "no such request", '{"cancel": true}', None)
    client = serve()
    html = _page(client)
    assert "Coming seeds · 1" in _coming(html)
    tag, row = _waiting(html, ducks)
    assert tag == "div" and "strikethrough" not in row and "<button" not in row
    assert _text(row) == f"Rubber ducks your change came too late: the runner had taken it {ASKED}"
    assert f'hx-get="/requests/{change}"' in row
    _write(
        db_path,
        lambda conn: metrics.finish_request(
            conn, change, NOW.isoformat(), "too late: already planted"
        ),
    )
    assert _text(client.get(f"/requests/{change}").text) == "too late: already planted"


def test_save_posts_a_change_and_the_row_shows_it_at_once(page, planning, db_path, serve):
    """On a phone: the row opens in place, Save and Cancel it 44 px high; Save posts one
    change naming the plant, with the new words; Coming alone is drawn again, so the other
    plant still opens and a note half typed in the Plant box stays."""
    note = _finished(db_path, planning, "plant", None, NOTE, None)
    ducks = _finished(db_path, planning, "plant", None, DUCKS, None)
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning")
    assert _coming_lines(page) == ["COMING SEEDS · 2", "Calm colours", PICK, "Rubber ducks", PICK]
    assert not page.locator(f"#save-{note}").is_visible()
    page.click(f"#waiting-{note} summary")
    assert page.url.endswith("/planning")
    assert page.input_value(f'#edit-{note} textarea[name="text"]') == "Calm colours"
    for button in (f"#save-{note}", f"#cancel-{note}"):
        assert page.locator(button).is_visible()
        assert page.locator(button).evaluate("e => e.offsetHeight") >= 44
    page.fill('#plant textarea[name="text"]', "Half a new note")
    page.fill(f'#edit-{note} textarea[name="text"]', "Calmer colours")
    page.click(f"#save-{note}")
    page.wait_for_selector(f"details#waiting-{note}.on-its-way-plant")
    row = f"details#waiting-{note}"
    folded = ["COMING SEEDS · 2", "Calmer colours", f"changed · {PICK}", "TAP TO EDIT AGAIN"]
    assert _coming_lines(page) == [*folded, ASKED, "Rubber ducks", PICK]
    assert page.locator(row).evaluate("e => e.open") is False  # drawn folded after Save
    dashed = "e => getComputedStyle(e).borderTopStyle"
    assert page.locator(f"{row} .desk-item").evaluate(dashed) == "dashed"
    assert page.input_value('#plant textarea[name="text"]') == "Half a new note"
    # the owner taps it again: the box holds the latest words, and a second Save goes out
    page.click(f"{row} summary")
    assert page.input_value(f'#edit-{note} textarea[name="text"]') == "Calmer colours"
    assert page.locator(f"#save-{note}").is_visible()
    assert page.locator(f"#cancel-{note}").is_visible()
    page.fill(f'#edit-{note} textarea[name="text"]', "Even calmer")
    page.click(f"#save-{note}")
    # the row is already on its way: wait for the redraw that carries the second text
    page.wait_for_selector(f"{row} .desk-title:text-is('Even calmer')")
    assert _asked_changes(db_path) == [
        (str(note), {"text": "Calmer colours"}),
        (str(note), {"text": "Even calmer"}),
    ]
    again = ["COMING SEEDS · 2", "Even calmer", f"changed · {PICK}", "TAP TO EDIT AGAIN", ASKED]
    assert _coming_lines(page) == [*again, "Rubber ducks", PICK]
    assert page.locator(row).evaluate("e => e.open") is False
    assert page.locator(f"#desk-coming form#edit-{note}").count() == 1
    assert page.locator(f"details#waiting-{ducks}").count() == 1
    assert page.input_value('#plant textarea[name="text"]') == "Half a new note"
    assert _values(db_path, "plant") == [json.loads(NOTE), json.loads(DUCKS)]  # never edited
    page.reload()
    assert _coming_lines(page) == [*again, "Rubber ducks", PICK]


def test_an_edited_row_stays_open_with_the_typed_words_while_its_status_polls(
    page, planning, db_path, serve
):
    """An edit is on its way and the owner opens the row again to type: the 5 s status poll
    redraws its own line only, never Coming, which would fold the row and lose the words."""
    note = _finished(db_path, planning, "plant", None, NOTE, None)
    edit = json.dumps({"text": "Calmer colours"})
    change = _finished(db_path, planning, "change", str(note), edit, None)
    page.set_viewport_size(PHONE)
    page.clock.install()
    open_page(page, serve(), "/planning")
    row = f"details#waiting-{note}"
    box = f'#edit-{note} textarea[name="text"]'
    page.click(f"{row} summary")
    page.fill(box, "Even calmer")
    watch_requests(page)
    for _ in range(3):
        poll(page)
    sent = page.evaluate("() => window.requests")
    assert sent.count(f"afterRequest get /requests/{change}") >= 3  # the status kept polling
    assert page.locator(row).evaluate("e => e.open") is True
    assert page.input_value(box) == "Even calmer"


def test_save_on_an_older_plant_posts_its_title_and_thoughts(page, planning, db_path, serve):
    ducks = _finished(db_path, planning, "plant", None, DUCKS, None)
    open_page(page, serve(), "/planning")
    page.click(f"#waiting-{ducks} summary")
    assert page.input_value(f'#edit-{ducks} input[name="title"]') == "Rubber ducks"
    thoughts = "Yellow ones.\nFor Mum."
    assert page.input_value(f'#edit-{ducks} textarea[name="thoughts"]') == thoughts
    page.fill(f'#edit-{ducks} input[name="title"]', 'Rubber "duck" keys')
    page.click(f"#save-{ducks}")
    page.wait_for_selector(f"details#waiting-{ducks}.on-its-way-plant")
    changed = f"changed · {PICK}"
    lines = ["COMING SEEDS · 1", 'Rubber "duck" keys', changed, "TAP TO EDIT AGAIN", ASKED]
    assert _coming_lines(page) == lines
    first = {"title": 'Rubber "duck" keys', "thoughts": thoughts}
    assert _asked_changes(db_path) == [(str(ducks), first)]
    page.click(f"#waiting-{ducks} summary")
    assert page.input_value(f'#edit-{ducks} input[name="title"]') == 'Rubber "duck" keys'
    assert page.input_value(f'#edit-{ducks} textarea[name="thoughts"]') == thoughts
    page.fill(f'#edit-{ducks} input[name="title"]', "Rubber geese")
    page.click(f"#save-{ducks}")
    page.wait_for_selector(f"#waiting-{ducks} .desk-title:text-is('Rubber geese')")
    second = {"title": "Rubber geese", "thoughts": thoughts}
    assert _asked_changes(db_path) == [(str(ducks), first), (str(ducks), second)]
    lines = ["COMING SEEDS · 1", "Rubber geese", changed, "TAP TO EDIT AGAIN", ASKED]
    assert _coming_lines(page) == lines


def test_cancel_it_posts_a_cancel_and_the_row_is_struck_through_at_once(
    page, planning, db_path, serve
):
    ducks = _finished(db_path, planning, "plant", None, DUCKS, None)
    open_page(page, serve(), "/planning")
    page.click(f"#waiting-{ducks} summary")
    page.click(f"#cancel-{ducks}")
    page.wait_for_selector(f"div#waiting-{ducks}")
    cancelling = "cancelling at the runner's next pick"
    assert _coming_lines(page) == ["COMING SEEDS · 1", "Rubber ducks", cancelling, ASKED]
    struck = page.locator(f"#waiting-{ducks} span").first
    assert struck.inner_text() == "Rubber ducks"
    assert "line-through" in struck.evaluate("e => getComputedStyle(e).textDecorationLine")
    edge = "e => getComputedStyle(e).borderLeftStyle"
    assert page.locator(f"#waiting-{ducks}").evaluate(edge) == "dashed"
    assert page.locator(f"#waiting-{ducks} summary, #cancel-{ducks}").count() == 0
    assert _asked_changes(db_path) == [(str(ducks), {"cancel": True})]


def test_a_change_that_isnt_stored_leaves_the_row_open(page, planning, db_path, serve):
    """The post is refused: nothing is drawn again, and the editor keeps what was typed."""
    ducks = _finished(db_path, planning, "plant", None, DUCKS, None)
    open_page(page, serve(), "/planning")
    page.route("**/requests", lambda route: route.fulfill(status=400, body="Bad request"))
    page.click(f"#waiting-{ducks} summary")
    page.fill(f'#edit-{ducks} input[name="title"]', "Geese")
    watch_requests(page)
    with page.expect_response("**/requests"):
        page.click(f"#save-{ducks}")
    sent = requests_until(page, "afterRequest post /requests")
    assert sent == ["beforeRequest post /requests", "afterRequest post /requests"]
    assert page.input_value(f'#edit-{ducks} input[name="title"]') == "Geese"
    assert page.locator(f"details#waiting-{ducks}[open]").count() == 1
    assert _asked_changes(db_path) == []


# --- an edit that didn't go through shows under "Didn't go through" (f14-04) ------------------

GEESE = json.dumps({"title": "Rubber geese", "thoughts": "Grey ones."})
BRIGHT = json.dumps({"text": "Make it <bright>.", "comments": {"2": "Shorter."}})
LATE_PLANT = "too late: already planted"
LATE_MESSAGE = "too late: already sent"


def test_a_plants_edit_that_came_too_late_shows_with_its_new_words_and_dismiss_only(
    planning, db_path, db, serve
):
    ducks = _finished(db_path, planning, "plant", None, DUCKS, "planted f9-rubber-ducks")
    change = _finished(db_path, planning, "change", str(ducks), GEESE, LATE_PLANT)
    client = serve()
    html = _page(client)
    assert "Didn't go through" in _text(html.split('id="desk-refused"', 1)[1])
    assert _refused_items(html) == {
        str(change): "Your edit of Rubber ducks Rubber geese Grey ones."
        f" The runner said: {LATE_PLANT} Dismiss"
        " Dismissed Your edit of Rubber ducks:"
    }
    # planting the words again would make a second card: no Try again
    assert f'id="again-{change}"' not in html
    assert f'"subject": "{change}"' in unescape(html.split(f'id="dismiss-{change}"', 1)[1])
    assert [i.title for i in desk(db, PROJECT, NOW)[0].items] == ["Your edit of Rubber ducks"]


def test_a_one_box_notes_edit_shows_its_text_once(planning, db_path, serve):
    note = _finished(db_path, planning, "plant", None, NOTE, "planted f9-calm-colours")
    edit = json.dumps({"text": "Calmer colours\nNothing bright."})
    change = _finished(db_path, planning, "change", str(note), edit, LATE_PLANT)
    assert _refused_items(_page(serve()))[str(change)].startswith(
        "Your edit of Calm colours Calmer colours Nothing bright. The runner said:"
    )


def test_a_messages_edit_that_came_too_late_shows_and_try_again_opens_its_thread_with_it(
    planning, db_path, serve
):
    said = _finished(db_path, planning, "plan_message", "f6", MESSAGE, "queued for the lead")
    change = _finished(db_path, planning, "change", str(said), BRIGHT, LATE_MESSAGE)
    client = serve()
    html = _page(client)
    item = _refused_items(html)[str(change)]
    assert item.startswith(
        "Your edit on The planning room Make it <bright>. On point 2: Shorter."
        f" The runner said: {LATE_MESSAGE} Try again Dismiss"
    )
    again = re.search(rf'<a id="again-{change}" href="([^"]+)"', html)
    assert again and unescape(again[1]) == f"/planning/f6?project={PROJECT}&again={change}#reply"
    thread = _thread(client, f"f6?again={change}")
    assert _reply_box(thread) == (str(change), "Make it <bright>.\n\nOn point 2: Shorter.")
    # another thread's reply box doesn't take it
    assert _reply_box(_thread(client, f"general?again={change}")) == ("", "")
    # sent again from the reply box, that retry stands for it: one card per note (F48 D2)
    retry = _retry(BRIGHT, str(change))
    _finished(db_path, planning, "plan_message", "f6", retry, "queued for the lead")
    assert _refused_items(_page(client)) == {}
    assert _reply_box(_thread(client, f"f6?again={change}")) == ("", "")


@pytest.mark.parametrize(
    ("kind", "subject", "value", "edit", "shown"),
    [
        ("plant", None, DUCKS, json.dumps({"title": "Rubber\ngeese"}), "Rubber geese"),
        ("plant", None, DUCKS, "not json", "not json"),
        (
            "plan_message",
            "f6",
            MESSAGE,
            '{"text": "x", "comments": 3}',
            '{"text": "x", "comments": 3}',
        ),
    ],
)
def test_an_edit_refused_for_its_words_shows_them_with_the_runners_reason(
    planning, db_path, serve, kind, subject, value, edit, shown
):
    """The plant or message still waits, as it was; the words that didn't replace its own are
    on the desk."""
    target = _finished(db_path, planning, kind, subject, value, None)
    change = _finished(db_path, planning, "change", str(target), edit, "a change is JSON")
    item = _refused_items(_page(serve()))[str(change)]
    assert f"{shown} The runner said: a change is JSON" in item
    assert ("Try again" in item) == (kind == "plan_message")


@pytest.mark.parametrize(
    ("value", "result"),
    [
        ('{"cancel": true}', "cancelled"),
        ('{"cancel": true}', LATE_PLANT),
        ('{"cancel": true}', "there is no request 99"),
        (GEESE, "changed"),
        (GEESE, None),  # on its way: Coming shows it
    ],
)
def test_a_cancel_or_an_edit_that_worked_never_shows_there(
    planning, db_path, db, serve, value, result
):
    ducks = _finished(db_path, planning, "plant", None, DUCKS, "planted f9-rubber-ducks")
    _finished(db_path, planning, "change", str(ducks), value, result)
    assert desk(db, PROJECT, NOW)[0].items == []
    html = _page(serve())
    assert "desk-refused" not in html and "Didn't go through" not in html


def test_an_edit_naming_no_plant_or_message_of_ours_still_shows_its_words(planning, db_path, serve):
    """Whatever it named (nothing, another kind of request, another project's): the words are
    the owner's, with Dismiss; nothing of the other project's is read."""
    found: list[int] = []
    _write(db_path, lambda conn: found.append(metrics.upsert_project(conn, "elsewhere")))
    theirs = _finished(db_path, found[0], "plan_message", "f6", '{"text": "Secret."}', "sent")
    back = _finished(db_path, planning, "send_back", "f6/plan", MESSAGE, "queued for the lead")
    client = serve()
    for subject in ("99", "x", str(back), str(theirs)):
        change = _finished(db_path, planning, "change", subject, GEESE, "there is no request")
        html = _page(client)
        item = _refused_items(html)[str(change)]
        assert item.startswith("Your edit Rubber geese Grey ones. The runner said:")
        assert "Try again" not in item and "Secret" not in html
        assert _reply_box(_thread(client, f"f6?again={change}")) == ("", "")
        _write(db_path, lambda conn, c=change: metrics.dismiss_request(conn, c, NOW.isoformat()))


def test_a_dismissed_or_dismissing_edit_leaves_the_desk(planning, db_path, serve):
    ducks = _finished(db_path, planning, "plant", None, DUCKS, "planted f9-rubber-ducks")
    gone = _finished(db_path, planning, "change", str(ducks), GEESE, LATE_PLANT)
    going = _finished(db_path, planning, "change", str(ducks), GEESE, LATE_PLANT)
    kept = _finished(db_path, planning, "change", str(ducks), GEESE, LATE_PLANT)
    _write(db_path, lambda conn: metrics.dismiss_request(conn, gone, NOW.isoformat()))
    _finished(db_path, planning, "dismiss", str(going), None, None)
    assert list(_refused_items(_page(serve()))) == [str(kept)]


def test_dismiss_on_an_edit_posts_a_dismiss_naming_the_change(page, planning, db_path, serve):
    said = _finished(db_path, planning, "plan_message", "f6", MESSAGE, "queued for the lead")
    change = _finished(db_path, planning, "change", str(said), BRIGHT, LATE_MESSAGE)
    open_page(page, serve(), "/planning")
    assert page.locator(f"#refused-{change} .refused-body").is_visible()
    page.click(f"#dismiss-{change}")
    page.wait_for_selector(f"#refused-{change}.dismissing >> text=Asked")
    assert not page.locator(f"#refused-{change} .refused-body").is_visible()
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE kind = 'dismiss'").fetchall()
        assert [(r["subject"], r["value"]) for r in rows] == [(str(change), None)]
    finally:
        conn.close()
    page.reload()
    assert page.locator(f"#refused-{change}").count() == 0


# --- liveIdle with a waiting plant (f19-01) ----------------------------


def test_liveIdle_holds_for_2_s_after_the_last_scroll(page, planning, serve):
    """F265 D5: false within 2 s of a scroll, true again 2 s after the last one; each scroll
    starts the 2 s again."""
    page.clock.install()
    open_page(page, serve(), "/planning")
    scroll = "() => document.dispatchEvent(new Event('scroll'))"
    idle = "() => window.liveIdle()"
    page.evaluate(scroll)
    page.clock.run_for(1_500)
    assert page.evaluate(idle) is False
    page.evaluate(scroll)
    page.clock.run_for(1_500)
    assert page.evaluate(idle) is False
    page.clock.run_for(600)
    assert page.evaluate(idle) is True


def test_liveIdle_is_true_when_page_loads_with_a_waiting_plant(page, planning, db_path, serve):
    """With one waiting plant in Coming, liveIdle is true on page load: the editor's own
    text doesn't count as user-typed."""
    _finished(db_path, planning, "plant", None, NOTE, None)
    open_page(page, serve(), "/planning")
    page.wait_for_selector("#desk-coming")
    assert page.evaluate("() => window.liveIdle()") is True


def test_liveIdle_is_false_once_text_is_typed_in_the_plant_box(page, planning, db_path, serve):
    """With one waiting plant in Coming, liveIdle becomes false once text is typed in the
    Plant box."""
    _finished(db_path, planning, "plant", None, NOTE, None)
    open_page(page, serve(), "/planning")
    page.wait_for_selector("#desk-coming")
    assert page.evaluate("() => window.liveIdle()") is True
    page.fill('#plant textarea[name="text"]', "A new note")
    assert page.evaluate("() => window.liveIdle()") is False


def test_liveIdle_is_true_again_once_plant_box_is_emptied_and_focus_left(
    page, planning, db_path, serve
):
    """With one waiting plant in Coming, liveIdle is true again once the Plant box is
    emptied and focus has left it."""
    _finished(db_path, planning, "plant", None, NOTE, None)
    open_page(page, serve(), "/planning")
    page.wait_for_selector("#desk-coming")
    page.fill('#plant textarea[name="text"]', "A new note")
    assert page.evaluate("() => window.liveIdle()") is False
    page.fill('#plant textarea[name="text"]', "")
    page.evaluate("() => document.querySelector('#plant textarea[name=text]').blur()")
    page.evaluate("() => window.getSelection().removeAllRanges()")
    assert page.evaluate("() => window.liveIdle()") is True


def test_liveIdle_is_false_while_waiting_plant_is_open(page, planning, db_path, serve):
    """With one waiting plant in Coming, liveIdle is false while the waiting plant is
    open (details is open with input/textarea)."""
    note = _finished(db_path, planning, "plant", None, NOTE, None)
    page.set_viewport_size({"width": 1280, "height": 1600})
    open_page(page, serve(), "/planning")
    page.wait_for_selector("#desk-coming")
    assert page.evaluate("() => window.liveIdle()") is True
    page.click(f"#waiting-{note} summary")
    assert page.evaluate("() => window.liveIdle()") is False


def test_liveIdle_is_true_again_when_waiting_plant_is_closed(page, planning, db_path, serve):
    """With one waiting plant in Coming, liveIdle is true again once the waiting plant
    is closed (details is no longer open)."""
    note = _finished(db_path, planning, "plant", None, NOTE, None)
    page.set_viewport_size({"width": 1280, "height": 1600})
    open_page(page, serve(), "/planning")
    page.wait_for_selector("#desk-coming")
    page.click(f"#waiting-{note} summary")
    assert page.evaluate("() => window.liveIdle()") is False
    page.click(f"#waiting-{note} summary")
    page.evaluate("() => window.getSelection().removeAllRanges()")
    assert page.evaluate("() => window.liveIdle()") is True


def test_a_pending_message_after_a_ticketless_review_says_after_review_f158(
    planning, db_path, serve
):
    """A message waiting behind a ticketless review reads "after review F158" (F62 D1)."""
    import sqlite3

    from runner import metrics

    # Add a pending plant message
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "general#1", "a message", _at(timedelta(minutes=5))
        ),
    )

    # Add a running ticketless review job on a new run
    conn = metrics.open_db(db_path)
    try:
        conn.row_factory = sqlite3.Row
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-113500",
            command="milestone f158",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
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
            started=(NOW - timedelta(minutes=25)).isoformat(),
        )
        metrics.update_running_job(conn, job_id, tokens_in=10_000, steps=5)
    finally:
        conn.close()

    client = serve()
    html = _page(client)
    assert "after review F158" in _tile(html, "factory-now")


def test_a_message_waiting_behind_a_planner_reply_on_a_card_names_the_card(
    planning, db_path, serve
):
    """f62-04: a running ticketless planner job on f158, whose thread is not placed, reads
    "after F158's reply", not "after the lead's reply"."""
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "general#1", "a message", _at(timedelta(minutes=5))
        ),
    )

    def running(conn):
        run = metrics.upsert_run(
            conn,
            planning,
            "20261002-113600",
            command="milestone f158",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        card = metrics.upsert_milestone(conn, planning, "f158-milestones-show", title="Milestones")
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=card,
            role="planner",
            agent=OPUS,
            attempt=1,
            started=(NOW - timedelta(minutes=5)).isoformat(),
        )

    _write(db_path, running)
    tile = _tile(_page(serve()), "factory-now")
    assert "after F158's reply" in tile
    assert "after the lead's reply" not in tile


def test_the_send_button_is_disabled_on_an_empty_box(page, planning, serve):
    """On /planning with an empty box, the send button is disabled."""
    open_page(page, serve(), "/planning")
    assert page.locator("[data-send]").is_disabled()
    # Drawn dashed: .btn.go's own fill must not win (review of F364)
    style = "b => getComputedStyle(b).borderTopStyle"
    assert page.locator("[data-send]").evaluate(style) == "dashed"
    page.fill('#plant textarea[name="text"]', "   ")
    assert page.locator("[data-send]").is_disabled()


def test_filling_the_box_with_a_word_enables_the_send_button(page, planning, serve):
    """Filling the box with a word enables the send button; clearing it disables it again."""
    open_page(page, serve(), "/planning")
    assert page.locator("[data-send]").is_disabled()
    page.fill('#plant textarea[name="text"]', "hello")
    assert not page.locator("[data-send]").is_disabled()
    page.fill('#plant textarea[name="text"]', "")
    assert page.locator("[data-send]").is_disabled()


def test_the_redrawn_form_send_button_is_disabled_after_a_plant(page, planning, db_path, serve):
    """After a plant, the redrawn form's send button is disabled."""
    open_page(page, serve(), "/planning")
    page.fill('#plant textarea[name="text"]', "A note")
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming", timeout=2000)
    assert page.locator("[data-send]").is_disabled()


def test_try_again_on_a_refused_note_leaves_the_send_button_enabled(page, planning, db_path, serve):
    """Pressing Try again on a refused note leaves the send button enabled."""
    asked = _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    open_page(page, serve(), "/planning")
    page.click(f"#again-{asked}")
    assert (
        page.input_value('#plant textarea[name="text"]') == "Rubber ducks\n\nYellow ones.\nFor Mum."
    )
    assert not page.locator("[data-send]").is_disabled()


# --- way tag in Coming (F380 D6) ----------------------------------------------------------------


def test_a_waiting_built_plant_shows_build_in_coming(planning, db_path, serve):
    """D6: A waiting plant with Build shows "build" in Coming."""
    client = serve()

    def write(conn):
        metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn,
            planning,
            "plant",
            None,
            '{"text": "Build it", "ask": true, "build": true}',  # as the Plant box sends it
            _at(timedelta(minutes=1)),
        )

    _write(db_path, write)
    html = _page(client)
    section = _coming(html)
    assert re.findall(r'<span class="way-tag">([^<]*)</span>', section) == ["build"]


def test_a_waiting_built_fast_lane_plant_shows_build_fast_lane_in_coming(planning, db_path, serve):
    """D6: A waiting plant with Build and fast lane shows "build · fast lane" in Coming."""
    client = serve()

    def write(conn):
        metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn,
            planning,
            "plant",
            None,
            '{"text": "Build it fast", "ask": true, "build": true, "lane": true}',
            _at(timedelta(minutes=1)),
        )

    _write(db_path, write)
    html = _page(client)
    section = _coming(html)
    assert re.findall(r'<span class="way-tag">([^<]*)</span>', section) == ["build · fast lane"]


def test_a_waiting_ask_fast_lane_plant_shows_ask_fast_lane_in_coming(planning, db_path, serve):
    """D6: A waiting plant with Ask the lead and fast lane shows "ask · fast lane" in Coming."""
    client = serve()

    def write(conn):
        metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn,
            planning,
            "plant",
            None,
            '{"text": "Ask it fast", "ask": true, "lane": true}',
            _at(timedelta(minutes=1)),
        )

    _write(db_path, write)
    html = _page(client)
    section = _coming(html)
    assert re.findall(r'<span class="way-tag">([^<]*)</span>', section) == ["ask · fast lane"]


def test_plain_ask_shows_no_way_tag_in_coming(planning, db_path, serve):
    """D6: Plain Ask (no lane) shows no way tag in Coming."""
    client = serve()

    def write(conn):
        metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn,
            planning,
            "plant",
            None,
            '{"text": "Ask it", "ask": true}',
            _at(timedelta(minutes=1)),
        )

    _write(db_path, write)
    html = _page(client)
    section = _coming(html)
    assert 'class="way-tag"' not in section


def test_just_plant_shows_no_way_tag_in_coming(planning, db_path, serve):
    """D6: Just plant shows no way tag in Coming."""
    client = serve()

    def write(conn):
        metrics.upsert_project(conn, PROJECT)
        metrics.add_request(
            conn, planning, "plant", None, '{"text": "Just plant it"}', _at(timedelta(minutes=1))
        )

    _write(db_path, write)
    html = _page(client)
    section = _coming(html)
    assert 'class="way-tag"' not in section


# --- a waiting plant is edited or cancelled from Coming (F14) --------------------------------


def test_desk_coming_poll_wrapper_when_items_exist(planning, db_path, serve):
    """With a waiting plant, the desk's poll swaps Coming through hx-select-oob;
    #live-desk-coming has no poller of its own."""
    _finished(db_path, planning, "plant", None, NOTE, None)
    html = _page(serve())
    assert '<section id="desk-coming"' in html
    assert (
        'hx-select-oob="#factory-now:innerHTML,#lead-window:innerHTML,#live-desk-coming:innerHTML"'
        in html
    )
    assert "hx-get" not in html.split('id="live-desk-coming"')[1].split(">")[0]


def test_desk_coming_poll_wrapper_absent_when_no_items(planning, serve):
    """With no waiting plant, the #desk-coming section is not rendered
    (only the poll wrapper exists)."""
    html = _page(serve())
    assert '<section id="desk-coming"' not in html


def test_a_new_waiting_plant_makes_coming_appear_within_one_poll(page, planning, db_path, serve):
    """With the page open and nothing in Coming, a new waiting plant shows in Coming
    within one poll (5 s), without a reload."""
    page.clock.install()
    open_page(page, serve(), "/planning")
    assert page.locator("#desk-coming").count() == 0
    _finished(db_path, planning, "plant", None, NOTE, None)
    poll(page)
    assert page.locator("#desk-coming").count() == 1


def test_coming_goes_away_within_one_poll_when_last_item_is_done(page, planning, db_path, serve):
    """With the page open and one waiting plant in Coming, finishing that request
    makes Coming disappear within one poll, without a reload."""
    page.clock.install()
    request_id = _finished(db_path, planning, "plant", None, NOTE, None)
    open_page(page, serve(), "/planning")
    assert page.locator("#desk-coming").count() == 1

    def finish(conn: sqlite3.Connection) -> None:
        metrics.finish_request(conn, request_id, _at(timedelta(minutes=10)), "done")

    _write(db_path, finish)
    poll(page)
    assert page.locator("#desk-coming").count() == 0


def test_plant_before_coming_before_desk_before_archived(planning, db_path, serve):
    """F198 D1: plant first, then Coming (when present), the desk, and Archived last."""
    _finished(db_path, planning, "plant", None, NOTE, None)
    _archive(db_path, planning, "general", timedelta(hours=1))
    html = _page(serve())
    marks = ['id="plant"', '<section id="desk-coming"', 'id="desk"', 'id="archived"']
    places = [html.index(mark) for mark in marks]
    assert places == sorted(places)


# --- Coming sits under the box (f198) --------------------------------------------------------


@pytest.mark.parametrize("width", [390, 1280])
def test_a_plant_stays_put_when_coming_appears(page, planning, db_path, serve, width):
    """At 390 px and at 1280 px, #plant's top is the same before and after a plant is sent,
    and #desk-coming shows below #plant. Each width starts with nothing in Coming."""
    page.set_viewport_size({"width": width, "height": 800})
    open_page(page, serve(), "/planning")
    assert page.locator("#desk-coming").count() == 0
    page.fill('#plant textarea[name="text"]', "A note about the frame")
    # on a phone the button can start below the fold: scroll there first, then measure
    page.locator("[data-send]").scroll_into_view_if_needed()
    plant_top = page.locator("#plant").evaluate("el => el.getBoundingClientRect().top")
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming")
    page.wait_for_timeout(100)
    fresh_top = page.locator("#plant").evaluate("el => el.getBoundingClientRect().top")
    assert abs(fresh_top - plant_top) <= 1
    plant_bottom = page.locator("#plant").evaluate("el => el.getBoundingClientRect().bottom")
    coming_top = page.locator("#desk-coming").evaluate("el => el.getBoundingClientRect().top")
    assert coming_top >= plant_bottom


def test_coming_shows_under_the_box_at_wide_and_phone_widths(page, planning, db_path, serve):
    """At 1280 px, #desk-coming has the same left edge as #plant and #desk's top doesn't
    move when it appears; at 390 px, #desk-coming is above #desk."""
    client = serve()
    page.set_viewport_size({"width": 1280, "height": 800})
    open_page(page, client, "/planning")
    plant_left = page.locator("#plant").evaluate("el => el.getBoundingClientRect().left")
    desk_top_before = page.locator("#desk").evaluate("el => el.getBoundingClientRect().top")
    page.fill('#plant textarea[name="text"]', "A note about the frame")
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming")
    page.wait_for_timeout(100)
    coming_left = page.locator("#desk-coming").evaluate("el => el.getBoundingClientRect().left")
    assert abs(coming_left - plant_left) <= 1
    desk_top_after = page.locator("#desk").evaluate("el => el.getBoundingClientRect().top")
    assert abs(desk_top_after - desk_top_before) <= 1
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, client, "/planning")
    page.fill('#plant textarea[name="text"]', "A note about the frame")
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming")
    coming_top = page.locator("#desk-coming").evaluate("el => el.getBoundingClientRect().top")
    desk_top = page.locator("#desk").evaluate("el => el.getBoundingClientRect().top")
    assert coming_top < desk_top


def test_a_note_half_typed_survives_coming_poll(page, planning, db_path, serve):
    """A note half typed in the box is still there after Coming is drawn again. The poll
    itself waits while the box holds words (liveIdle), so the test draws Coming the way the
    poll does, with a second plant stored meanwhile to show the redraw happened."""
    _finished(db_path, planning, "plant", None, NOTE, None)
    open_page(page, serve(), "/planning")
    page.wait_for_selector("#desk-coming")
    page.type('#plant textarea[name="text"]', "half typed")
    _finished(db_path, planning, "plant", None, json.dumps({"text": "Second", "ask": False}), None)
    page.evaluate(
        """() => htmx.ajax("GET", window.location.href,
            {target: "#live-desk-coming", select: "#desk-coming", swap: "innerHTML"})"""
    )
    page.wait_for_function(
        "() => document.querySelectorAll('#desk-coming .waiting-plant, "
        "#desk-coming .on-its-way-item').length === 2"
    )
    assert page.input_value('#plant textarea[name="text"]') == "half typed"


def test_plant_and_build_shows_on_its_way_at_once_and_a_later_plant_does_not_build(
    page, planning, db_path, serve
):
    """F321: the press says it is on its way before any answer has come, and posts
    ``build``; after that failed send (which says so, F98), "Just plant" doesn't carry it over."""
    open_page(page, serve(), "/planning")
    sent: list[dict[str, Any]] = []
    held: list[Any] = []

    def hold(route: Any) -> None:
        sent.append(json.loads(parse_qs(route.request.post_data)["value"][0]))
        held.append(route)

    page.route("**/requests", hold)
    page.fill('#plant textarea[name="text"]', "A note about the frame")
    page.click('[data-way="build"]')
    press_and_hold(page, "[data-send]", held)
    assert page.locator("#plant-status").inner_text().startswith("On its way")
    held[0].fulfill(status=500, body="")
    page.wait_for_selector("#plant-status.send-fail")
    page.click('[data-way="plant"]')
    press_and_hold(page, "[data-send]", held)
    first, second = sent
    assert (first["ask"], first["build"]) == (True, True)
    assert second["ask"] is False and "build" not in second


# --- text boxes grow with what is typed (f82-01) ------------------------------------------------


def test_the_plant_box_grows_as_you_type_and_has_no_scrollbar_until_60_vh(page, planning, serve):
    """Typing ten lines makes the Plant box taller than at load, with no scrollbar inside
    (scrollHeight equals clientHeight)."""
    open_page(page, serve(), "/planning")
    initial_height = page.locator('#plant textarea[name="text"]').evaluate("el => el.offsetHeight")
    # Type ten lines
    for i in range(10):
        page.type('#plant textarea[name="text"]', f"Line {i + 1}\n")
    page.wait_for_timeout(100)
    textarea = page.locator('#plant textarea[name="text"]')
    assert textarea.evaluate("el => el.offsetHeight") > initial_height
    # scrollHeight may be 1-2px larger than clientHeight due to border calculations;
    # what matters is that there is no scrollbar (scrollHeight ≈ clientHeight)
    assert (
        abs(textarea.evaluate("el => el.scrollHeight") - textarea.evaluate("el => el.clientHeight"))
        <= 2
    )


def test_the_plant_box_stops_at_60_vh_and_scrolls_inside(page, planning, serve):
    """Typing far past 60% of the window's height stops the box at about that height,
    and it scrolls inside (scrollHeight greater than clientHeight)."""
    page.set_viewport_size({"width": 1024, "height": 800})
    open_page(page, serve(), "/planning")
    # Type enough lines to exceed 60vh
    for i in range(100):
        page.type('#plant textarea[name="text"]', f"Line {i + 1}\n")
    page.wait_for_timeout(100)
    textarea = page.locator('#plant textarea[name="text"]')
    max_height = page.evaluate("() => window.innerHeight * 0.6")
    actual_height = textarea.evaluate("el => el.offsetHeight")
    assert abs(actual_height - max_height) < 10
    assert textarea.evaluate("el => el.scrollHeight") > textarea.evaluate("el => el.clientHeight")


def test_emptying_the_plant_box_brings_it_back_to_four_row_height(page, planning, serve):
    """Emptying the box brings it back to its four-row height, never below."""
    open_page(page, serve(), "/planning")
    textarea = page.locator('#plant textarea[name="text"]')
    # Measure the initial height right after page opens
    initial_height = textarea.evaluate("el => el.offsetHeight")
    # Type some text to grow it
    for i in range(10):
        page.type('#plant textarea[name="text"]', f"Line {i + 1}\n")
    page.wait_for_timeout(100)
    grown_height = textarea.evaluate("el => el.offsetHeight")
    # Empty the box
    page.fill('#plant textarea[name="text"]', "")
    page.wait_for_timeout(100)
    empty_height = textarea.evaluate("el => el.offsetHeight")
    assert empty_height < grown_height
    # The box returns to its initial height, never below
    assert abs(empty_height - initial_height) <= 1


def test_after_a_plant_is_sent_the_fresh_box_is_at_four_row_height(page, planning, serve):
    """After a plant is sent, the fresh Plant box is back at its four-row height."""
    open_page(page, serve(), "/planning")
    textarea = page.locator('#plant textarea[name="text"]')
    # Measure the initial height right after page opens
    initial_height = textarea.evaluate("el => el.offsetHeight")
    # Type several lines to grow the box (page.type fires input events)
    for i in range(10):
        page.type('#plant textarea[name="text"]', f"Line {i + 1}\n")
    page.wait_for_timeout(100)
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming")
    page.wait_for_selector("#plant textarea")
    assert page.input_value('#plant textarea[name="text"]') == ""
    fresh_height = textarea.evaluate("el => el.offsetHeight")
    assert abs(fresh_height - initial_height) <= 1


def test_a_box_filled_by_a_script_fits_when_focused(page, planning, serve):
    """A value set by a script fires no input event (Try again on a refused note): the box
    fits its text when it is focused, without a script error (f82 review)."""
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    open_page(page, serve(), "/planning")
    textarea = page.locator('#plant textarea[name="text"]')
    initial_height = textarea.evaluate("el => el.offsetHeight")
    textarea.evaluate(
        "el => { el.value = Array.from({length: 10}, (_, i) => 'Line ' + i).join('\\n'); }"
    )
    assert textarea.evaluate("el => el.offsetHeight") == initial_height
    textarea.focus()
    assert textarea.evaluate("el => el.offsetHeight") > initial_height
    assert textarea.evaluate("el => el.scrollHeight - el.clientHeight") <= 2
    assert errors == []


def test_a_key_point_comment_box_grows_the_same_way(page, planning, db_path, serve):
    """A key point's comment box on a card's thread grows the same way (the rule is
    page-wide, not the Plant box's)."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR))
    open_page(page, serve(), "/planning/f6/proposals/adr-20")
    # Open the first point's comment box
    page.click('.key-point[data-point="1"] .change-btn')
    page.wait_for_timeout(100)
    textarea = page.locator('.key-point[data-point="1"] textarea.comment')
    initial = textarea.evaluate("el => el.offsetHeight")
    # Type to grow it
    for i in range(10):
        page.type('.key-point[data-point="1"] textarea.comment', f"Comment line {i + 1}\n")
    page.wait_for_timeout(100)
    grown = textarea.evaluate("el => el.offsetHeight")
    assert grown > initial
    # scrollHeight may be 1-2px larger than clientHeight due to border calculations
    assert (
        abs(textarea.evaluate("el => el.scrollHeight") - textarea.evaluate("el => el.clientHeight"))
        <= 2
    )


# --- Coming says which reply the lead is writing (F84) ----------------------------------------


def _line(
    serve: Callable[..., TestClient],
    db_path: Path,
    project_id: int,
    *,
    writing: bool = True,
    reason: str = "your message on F84",
) -> TestClient:
    """The live run (``serve``), a planner reply that took 6 min, then the owner's messages on
    f84, f85 and f86, each with its planner row, oldest first. With ``writing``, a planner job
    2 min in whose row is f84's, as the runner marks it (``runner/loop.py``: ``started_job``);
    else only the ticket job ``f1-04-live`` runs, past its typical length."""
    client = serve()

    def write(conn: sqlite3.Connection) -> None:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()
        planner: dict[str, Any] = {
            "ticket_id": None,
            "milestone_id": None,
            "role": "planner",
            "agent": OPUS,
        }
        # one row per run, ticket, role and attempt (``start_job``): the earlier reply is attempt 1
        done = metrics.start_job(
            conn, run["id"], attempt=1, started=_at(timedelta(hours=3)), **planner
        )
        metrics.finish_job(
            conn, done, ended=_at(timedelta(hours=3) - timedelta(minutes=6)), outcome="done"
        )
        rows = {}
        for i, card in enumerate(["f84", "f85", "f86"]):
            asked = _at(timedelta(minutes=40 - i))
            metrics.add_request(conn, project_id, "plan_message", card, '{"text": "When?"}', asked)
            rows[card] = metrics.queue_job(
                conn,
                project_id,
                "planner",
                f"{card}#{i + 1}",
                reason if card == "f84" else "your message",
                _at(timedelta(minutes=30 - i)),
            )
        if writing:
            job = metrics.start_job(
                conn, run["id"], attempt=2, started=_at(timedelta(minutes=2)), **planner
            )
            conn.execute("UPDATE work_queue SET started_job = ? WHERE id = ?", (job, rows["f84"]))

    _write(db_path, write)
    return client


def _boxes(html: str) -> list[tuple[str, str, bool]]:
    """The thread boxes waiting for the lead, in order, from "Your answers wanted": (thread,
    text, drawn as the one being written)."""
    return [
        (thread, _text(body), "at-work" in attrs)
        for thread, attrs, body in re.findall(
            r'<a href="/planning/([^"?]+)[^"]*" class="desk-item on-its-way-item([^"]*)">(.*?)</a>',
            _groups(html)["answers"],
            re.S,
        )
    ]


def test_coming_puts_the_reply_being_written_first_and_the_others_in_line(planning, db_path, serve):
    """F84 D3, D4: only f84's box, whose row the running planner job started, says "writing";
    f85 and f86 say their place in line, with no guessed time."""
    client = _line(serve, db_path, planning)
    writing = "Working now f84 the lead is writing this reply · 2 min in"
    assert _boxes(_page(client)) == [
        ("f84", writing, True),
        ("f85", "f85 next, after F84's reply", False),
        ("f86", "f86 3rd in line", False),
    ]


def test_a_row_not_started_never_says_writing(planning, db_path, serve):
    """The planner job runs but no row names it: no box nor thread page says "writing"."""
    client = _line(serve, db_path, planning)
    _write(db_path, lambda conn: conn.execute("UPDATE work_queue SET started_job = NULL"))
    boxes = _boxes(_page(client))
    assert [b[0] for b in boxes] == ["f84", "f85", "f86"]
    assert not any(at_work or "writing" in text for _, text, at_work in boxes)
    assert boxes[0][1] == "f84 next, after the lead's reply"
    for thread in ("f84", "f85", "f86"):
        assert "writing" not in _text(_thread(client, thread))


def _waiting_line(client: TestClient, thread: str) -> str:
    """All the words of the line on top of ``thread``'s conversation."""
    [line] = re.findall(r'<p id="waiting"[^>]*>(.*?)</p>', _thread(client, thread), re.S)
    return _text(line)


def test_a_look_at_a_blocked_ticket_says_so(planning, db_path, serve):
    client = _line(serve, db_path, planning, reason="a ticket blocked on F84")
    looking = "the lead is looking at the blocked ticket · 2 min in"
    assert _boxes(_page(client))[0][1] == f"Working now f84 {looking}"
    assert _waiting_line(client, "f84") == f"Working now {looking}"


def test_with_a_ticket_job_running_the_first_reply_comes_after_it(planning, db_path, serve):
    """No planner job: the first thread waits for f1-04-live, the next ones follow in order."""
    client = _line(serve, db_path, planning, writing=False)
    assert _boxes(_page(client)) == [
        ("f84", "f84 next, after f1-04-live", False),
        ("f85", "f85 2nd in line", False),
        ("f86", "f86 3rd in line", False),
    ]


def test_each_thread_page_says_its_place_or_that_it_is_being_written(planning, db_path, serve):
    client = _line(serve, db_path, planning)
    assert _waiting_line(client, "f86") == "Next for the lead · 3rd in line"
    assert '<p id="waiting" class="at-work lead"' not in _thread(client, "f86")
    writing = "the lead is writing this reply · 2 min in"
    assert _waiting_line(client, "f84") == f"Working now {writing}"
    assert '<p id="waiting" class="at-work lead"' in _thread(client, "f84")


def test_the_tile_names_the_reply_being_written_and_the_line_after_it(planning, db_path, serve):
    """F84 D6: the ticket job stays above; the line after the reply has no time for all."""
    html = _page(_line(serve, db_path, planning))
    tile = _tile(html, "factory-now")
    assert "Running f1-04-live" in tile
    assert "Working now F84, f84 · 2 min in" in tile
    assert "Then 2 replies in line." in tile
    assert "Your next reply" not in tile
    assert '<a class="key" href="/planning/f84">F84</a>' in html


def test_no_guessing_phrases_with_earlier_replies_and_one_being_written(planning, db_path, serve):
    """F480 D1: with earlier replies to average and one being written, neither /planning's tile
    and desk nor the conversation says "about N min", "any minute now" or "left", and the desk
    row being written has no bar."""
    client = _line(serve, db_path, planning)
    html = _page(client)
    tile = _tile(html, "factory-now")
    for words in (tile, _text(_groups(html)["answers"]), _waiting_line(client, "f84")):
        assert not re.search(r"about \d|any minute now|\bleft\b", words), words
    assert "writing-bar" not in html
    assert "usual length" not in html


_LOOK_OF = """e => { const s = getComputedStyle(e); return {
    left: [s.borderLeftWidth, s.borderLeftStyle, s.borderLeftColor],
    top: s.borderTopStyle, ground: s.backgroundColor, glow: s.boxShadow}; }"""


def _queue_look(page) -> dict[str, Any]:
    """How the queue page's row at work for the lead is drawn, by the same stylesheet."""
    page.evaluate(
        "() => document.body.insertAdjacentHTML('beforeend', '<div class=\"queue-page\">"
        '<ol class="rows"><li class="at-work lead" id="probe">x</li></ol></div>\')'
    )
    look: dict[str, Any] = page.locator("#probe").evaluate(_LOOK_OF)
    page.evaluate("() => document.querySelector('#probe').closest('.queue-page').remove()")
    return look


def _framed(page, selector: str) -> None:
    """``selector`` is drawn as the queue's row at work, closed all round, with its tag."""
    queue = _queue_look(page)
    assert queue["left"][:2] == ["6px", "solid"] and queue["glow"] != "none"
    look = page.locator(selector).evaluate(_LOOK_OF)
    assert {k: look[k] for k in ("left", "ground", "glow")} == {
        k: queue[k] for k in ("left", "ground", "glow")
    }
    assert look["top"] == "solid"
    tag = page.locator(f"{selector} .now-tag")
    assert tag.is_visible()
    assert tag.text_content() == "Working now"


@pytest.mark.parametrize(
    ("boxed", "starred"), [(False, False), (True, False), (False, True), (True, True)]
)
def test_the_row_being_written_is_framed_as_the_queues_work(
    page, planning, db_path, serve, boxed, starred
):
    """F480 D3, D4: f84's row, plain, boxed with an open proposal or starred, has the queue's
    frame, tint and tag over its dashes and the star's pink side; f85's stays dashed, untagged."""
    client = _line(serve, db_path, planning)

    def write(conn: sqlite3.Connection) -> None:
        before = _at(timedelta(hours=1))
        thread = metrics.planner_thread(conn, planning, "f84", before)["id"]
        if boxed:
            proposal = {"id": "a", "kind": "plan", "title": "P", "key_points": []}
            metrics.add_planner_message(
                conn, thread, "lead", before, "A plan.", proposals=[proposal]
            )
        if starred:
            metrics.set_thread_starred(conn, thread, before)

    _write(db_path, write)
    open_page(page, client, "/planning")
    row = (
        '#desk .desk-box:has(a.desk-item[href^="/planning/f84"])'
        if boxed
        else '#desk a.desk-item[href^="/planning/f84"]'
    )
    _framed(page, row)
    assert page.locator(f"{row} .star-stamp").count() == int(starred)
    waiting = page.locator('#desk a.desk-item[href^="/planning/f85"]')
    assert waiting.evaluate("e => getComputedStyle(e).borderTopStyle") == "dashed"
    assert page.locator("#desk .now-tag").count() == 1
    assert page.locator("#factory-now .now-tag").is_visible()


def test_the_tile_says_the_reply_being_written_in_one_line(page, planning, db_path, serve):
    """The tag, the card's link and the words after it, side by side as the mock-up draws them."""
    open_page(page, _line(serve, db_path, planning), "/planning")
    boxes = page.locator("#factory-now .writing-now").evaluate(
        "e => { const words = document.createRange(); words.selectNode(e.lastChild);"
        " return [e.querySelector('.now-tag'), e.querySelector('.key'), words]"
        ".map((part) => part.getBoundingClientRect().toJSON()); }"
    )
    assert max(b["top"] for b in boxes) < min(b["bottom"] for b in boxes)
    assert [b["left"] for b in boxes] == sorted(b["left"] for b in boxes)


def test_the_conversation_being_answered_is_framed_as_the_queues_work(
    page, planning, db_path, serve
):
    """F480 D3: f84's line has the tag and the words in the queue's frame."""
    open_page(page, _line(serve, db_path, planning), "/planning/f84")
    _framed(page, "#waiting")
    assert "the lead is writing this reply · 2 min in" in page.inner_text("#waiting")


@pytest.mark.parametrize("path", ["/planning", "/planning/f84"])
def test_the_framed_reply_keeps_a_phone_from_scrolling_sideways(
    page, planning, db_path, serve, path
):
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, _line(serve, db_path, planning), path)
    assert page.locator(".now-tag").first.is_visible()
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390


def test_a_held_reply_and_a_message_with_no_row_read_as_today(planning, db_path, serve):
    """f85's row is parked for a Claude limit, and f87's message has no row yet: neither has a
    place; the held one says until when and comes last (D4), the other after the reply being
    written."""
    client = _line(serve, db_path, planning)
    until = NOW + timedelta(hours=2)

    def hold_and_ask(conn: sqlite3.Connection) -> None:
        conn.execute(
            "UPDATE work_queue SET not_before = ? WHERE subject = 'f85#2'", (until.isoformat(),)
        )
        value = '{"text": "And?"}'
        metrics.add_request(conn, planning, "plan_message", "f87", value, NOW.isoformat())

    _write(db_path, hold_and_ask)
    held = f"waits for Claude's 5-hour limit, until {until.astimezone():%a %H:%M}"
    assert [b[:2] for b in _boxes(_page(client))][1:] == [
        ("f86", "f86 next, after F84's reply"),
        ("f87", "f87 waiting for the lead · after F84's reply"),
        ("f85", f"f85 waiting for the lead · {held}"),
    ]


# --- one button set (f81-03) --------------------------------------------------------------------


def test_the_plant_box_opens_on_ask_the_lead_first_and_just_plant_last(planning, serve, db_path):
    """F380 D5, F197: the Then selector's three segments in their order, Ask the lead chosen."""
    html = _page(_line(serve, db_path, planning))
    ways = re.findall(r'data-way="(\w+)"[^>]*aria-pressed="(\w+)">([^<]*)</button>', html)
    assert ways == [
        ("ask", "true", "Ask the lead"),
        ("build", "false", "Build"),
        ("plant", "false", "Just plant"),
    ]


def test_the_send_button_says_what_it_will_do(planning, serve, db_path):
    """D5: The send button says "Plant and ask the lead" when Ask the lead is chosen."""
    client = _line(serve, db_path, planning)
    html = _page(client)
    btn = re.search(r"<button[^>]*data-send[^>]*>([^<]+)</button>", html)
    assert btn
    assert "Plant and ask the lead" in btn[1]


def test_the_send_button_is_go_when_ask_or_build(planning, serve, db_path):
    """D5: The send button is class 'btn go' when Ask the lead or Build is chosen."""
    client = _line(serve, db_path, planning)
    html = _page(client)
    btn = re.search(r'<button[^>]*data-send[^>]*class="([^"]*)"', html)
    assert btn
    classes = btn[1].split()
    assert "btn" in classes
    assert "go" in classes


def test_the_hint_explains_the_chosen_way(planning, serve, db_path):
    """D5: The line under the send button explains the chosen way only."""
    client = _line(serve, db_path, planning)
    html = _page(client)
    hint = re.search(r'<p class="way-hint" data-hint>(.*?)</p>', html, re.S)
    assert hint
    assert hint[1].startswith("<b>Ask the lead:</b>")
    assert "Build" not in hint[1] and "Just plant" not in hint[1]


def test_the_lane_switch_is_off_when_the_box_opens(planning, serve, db_path):
    """D5: The Fast lane switch is off when the box opens."""
    client = _line(serve, db_path, planning)
    html = _page(client)
    lane = re.search(r'<button[^>]*data-opt="lane"[^>]*aria-pressed="([^"]*)"', html)
    assert lane
    assert lane[1] == "false"


@pytest.mark.parametrize(
    ("way", "height", "colour", "striped"),
    [
        ("ask", "4px", "rgb(242, 177, 10)", False),
        ("build", "6px", "rgba(0, 0, 0, 0)", True),
        ("plant", "2px", "rgb(63, 70, 80)", False),  # the light theme's --ink-2
    ],
)
def test_the_chosen_segment_has_its_own_underline(
    page, planning, serve, way, height, colour, striped
):
    """D5: yellow for Ask the lead, the hazard stripe for Build, a thin --ink-2 bar for Just
    plant."""
    open_page(page, serve(), "/planning")
    page.click(f'[data-way="{way}"]')
    bar = page.locator(f'[data-way="{way}"]').evaluate(
        "b => { const s = getComputedStyle(b, '::after');"
        " return [s.height, s.backgroundColor, s.backgroundImage]; }"
    )
    assert bar[:2] == [height, colour]
    assert bar[2].startswith("repeating-linear-gradient") is striped


@pytest.mark.parametrize(
    ("way", "lane", "label", "hint", "classes"),
    [
        ("ask", False, "Plant and ask the lead", "Ask the lead:", "btn go"),
        (
            "ask",
            True,
            "Plant and ask the lead · fast lane",
            "Ask the lead, fast lane:",
            "btn first",
        ),
        ("build", False, "Plant and build", "Build:", "btn go"),
        ("build", True, "Plant and build · fast lane", "Build, fast lane:", "btn first"),
        ("plant", False, "Plant", "Just plant:", "btn go calm"),
    ],
)
def test_the_send_button_and_its_line_follow_the_choice(
    page, planning, serve, way, lane, label, hint, classes
):
    """D5: one button says what it will do, and the line under it explains that way only."""
    open_page(page, serve(), "/planning")
    page.click(f'[data-way="{way}"]')
    if lane:
        page.click('[data-opt="lane"]')
    send = page.locator("#plant [data-send]")
    assert send.text_content() == label
    assert send.get_attribute("class") == classes
    assert page.locator("#plant [data-hint] b").all_text_contents() == [hint]


def test_plants_button_is_outlined_not_yellow(page, planning, serve):
    """D5: under Just plant the send button has a border and no fill."""
    open_page(page, serve(), "/planning")
    page.fill('#plant textarea[name="text"]', "A note")
    page.click('[data-way="plant"]')
    look = page.locator("[data-send]").evaluate(
        "b => [getComputedStyle(b).backgroundColor, getComputedStyle(b).borderTopStyle]"
    )
    assert look == ["rgba(0, 0, 0, 0)", "solid"]


def test_the_lane_switch_is_dashed_under_just_plant(page, planning, db_path, serve):
    """D5: Under Just plant the lane switch is off and dashed."""
    open_page(page, serve(), "/planning")
    page.click('[data-way="plant"]')
    lane = page.locator('[data-opt="lane"]')
    assert lane.get_attribute("aria-pressed") == "false"
    assert lane.is_disabled()
    assert "not with Just plant" in lane.inner_text()
    assert lane.evaluate("b => getComputedStyle(b).borderTopStyle") == "dashed"


def test_the_lane_switch_is_on_under_ask_the_lead(page, planning, db_path, serve):
    """D5: Under Ask the lead the lane switch can be turned on."""
    open_page(page, serve(), "/planning")
    page.click('[data-way="ask"]')
    lane = page.locator('[data-opt="lane"]')
    assert not lane.is_disabled()
    page.click('[data-opt="lane"]')
    assert lane.get_attribute("aria-pressed") == "true"


def test_the_lane_switch_is_on_under_build(page, planning, db_path, serve):
    """D5: Under Build the lane switch can be turned on."""
    open_page(page, serve(), "/planning")
    page.click('[data-way="build"]')
    lane = page.locator('[data-opt="lane"]')
    assert not lane.is_disabled()


def test_just_plant_turns_the_lane_off_and_it_stays_off_after(page, planning, serve):
    """D5: the lane never rides into Just plant, nor back out of it; a second tap turns it off."""
    open_page(page, serve(), "/planning")
    lane = page.locator('[data-opt="lane"]')
    send = page.locator("#plant [data-send]")
    page.click('[data-way="build"]')
    page.click('[data-opt="lane"]')
    page.click('[data-way="plant"]')
    assert (lane.get_attribute("aria-pressed"), send.text_content()) == ("false", "Plant")
    page.click('[data-way="build"]')
    assert (lane.get_attribute("aria-pressed"), send.text_content()) == ("false", "Plant and build")
    page.click('[data-opt="lane"]')
    page.click('[data-opt="lane"]')
    assert (lane.get_attribute("aria-pressed"), send.text_content()) == ("false", "Plant and build")


def test_after_send_the_box_resets_to_ask_and_lane_off(page, planning, db_path, serve):
    """D5: After a send the box is drawn with Ask chosen and the lane off."""
    open_page(page, serve(), "/planning")
    page.fill('#plant textarea[name="text"]', "A note")
    page.click('[data-way="build"]')
    page.click('[data-opt="lane"]')
    page.click("[data-send]")
    page.wait_for_selector("#desk-coming")
    # After the form is redrawn, Ask should be chosen and lane off
    ask_btn = page.locator('[data-way="ask"]')
    assert ask_btn.get_attribute("aria-pressed") == "true"
    lane = page.locator('[data-opt="lane"]')
    assert lane.get_attribute("aria-pressed") == "false"


def test_the_plant_box_fits_on_a_390px_page(page, planning, db_path, serve):
    """D5: On a 390 px wide page the box fits without sideways scrolling."""
    open_page(page, serve(), "/planning")
    page.set_viewport_size({"width": 390, "height": 800})
    form = page.locator("#plant")
    assert form.is_visible()
    box = form.bounding_box()
    assert box is not None
    assert box["width"] <= 390
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390
    assert form.evaluate(
        "f => [...f.querySelectorAll('*')].every("
        "e => e.getBoundingClientRect().right <= f.getBoundingClientRect().right)"
    )


def test_the_then_segments_are_at_least_44px_tall(page, planning, db_path, serve):
    """D5: On a 390 px wide page the segments and switch are at least 44 px tall."""
    open_page(page, serve(), "/planning")
    page.set_viewport_size({"width": 390, "height": 800})
    ways = page.locator(".ways button")
    count = ways.count()
    for i in range(count):
        el = ways.nth(i)
        box = el.bounding_box()
        assert box is not None
        assert box["height"] >= 44
    lane = page.locator('[data-opt="lane"]')
    box = lane.bounding_box()
    assert box is not None
    assert box["height"] >= 44


def test_no_button_in_planning_has_inline_style(planning, serve, db_path):
    """D5: no <button> tag in planning templates has style=."""
    client = _line(serve, db_path, planning)
    html = _page(client)
    buttons = re.findall(r"<button[^>]*>", html)
    for b in buttons:
        assert "style=" not in b.lower(), f"Button has inline style: {b[:100]}"


# --- a pressed button shows it is sending (F98 D1) ----------------------------------------------


NOTE_KEPT = (
    "Didn't hear back from the factory. Your note is still here: press again, it won't be"
    " planted twice."
)
BOX = '#plant textarea[name="text"]'


def _plant_held(page, client, note: str, way: str = "plant") -> list[Any]:
    """Planning open, ``note`` pressed the ``way`` asked, its request held: the held routes."""
    open_page(page, client, "/planning")
    held: list[Any] = []
    page.route("**/requests", lambda route: held.append(route))
    page.fill(BOX, note)
    page.click(f'[data-way="{way}"]')
    press_and_hold(page, "[data-send]", held)
    return held


def test_a_pressed_plant_says_planting_and_takes_no_second_press(page, planning, db_path, serve):
    held = _plant_held(page, serve(), "A note for the factory")
    send = page.locator("[data-send]")
    assert send.text_content() == "Planting…"
    assert "sending" in (send.get_attribute("class") or "")
    assert send.is_disabled()
    assert page.locator(BOX).evaluate("e => e.readOnly") is True
    assert page.locator("#plant-status").inner_text() == "Sending to the factory…"
    # the belt and the dashed edge win over the switched-off look
    assert send.evaluate("e => getComputedStyle(e).borderTopColor") == "rgb(242, 177, 10)"
    assert send.evaluate("e => getComputedStyle(e, '::after').animationName") == "belt"
    page.emulate_media(reduced_motion="reduce")
    assert send.evaluate("e => getComputedStyle(e, '::after').animationName") == "none"
    # another way picked meanwhile doesn't draw the button again
    page.click('[data-way="ask"]')
    assert send.text_content() == "Planting…"
    send.evaluate("e => { e.click(); e.form.requestSubmit(); }")
    page.wait_for_timeout(100)
    assert len(held) == 1


@pytest.mark.parametrize("answer", ["error", "lost", "timeout"])
def test_a_plant_with_no_good_answer_comes_back_and_says_to_press_again(
    page, planning, db_path, serve, answer
):
    if answer == "timeout":
        page.add_init_script("window.sendingTimeout = 300")  # the page's 30 s, shortened
    held = _plant_held(page, serve(), "A note that fails")
    if answer == "error":
        held[0].fulfill(status=400, body="Bad request")
    elif answer == "lost":
        held[0].abort()
    page.wait_for_selector("#plant-status.send-fail")
    send = page.locator("[data-send]")
    assert send.text_content() == "Plant"
    assert send.is_enabled()
    assert "sending" not in (send.get_attribute("class") or "")
    assert page.input_value(BOX) == "A note that fails"
    assert page.locator(BOX).evaluate("e => e.readOnly") is False
    status = page.locator("#plant-status")
    assert status.inner_text() == NOTE_KEPT
    assert (
        status.evaluate("e => getComputedStyle(e).color") == "rgb(201, 54, 59)"
    )  # --fail, light theme


def test_after_a_normal_answer_plant_behaves_as_today(page, planning, db_path, serve):
    held = _plant_held(page, serve(), "A note that succeeds")
    held[0].fallback()  # on to open_page's handler, which answers it
    page.wait_for_selector("#desk-coming >> text=A note that succeeds")
    page.wait_for_function("box => document.querySelector(box).value === ''", arg=BOX)
    assert page.locator("[data-send].sending").count() == 0


def test_pause_still_behaves_as_today(page, planning, db_path, serve):
    open_page(page, serve(), "/planning")
    held: list[Any] = []
    page.route("**/requests", lambda route: held.append(route))
    press_and_hold(page, "#factory-status button[data-asked]", held)
    page.wait_for_selector("#factory-status.asked")
    sign = page.locator("#factory-status .sign").first
    sign.wait_for()
    assert sign.evaluate("e => e.disabled") is True
    assert sign.evaluate("e => e.getAttribute('aria-disabled')") == "true"
    assert page.locator(".sending").count() == 0
    held[0].abort()
    page.wait_for_selector("#factory-status >> text=Didn't reach the factory: try again")


# --- files in the Plant box and a thread's reply box (F268 D4) ---------------------------------

# a 1 × 1 picture, and every byte there is, so one changed on the way shows
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)
LOG = bytes(range(256)) * 8
SHOT = {"name": "top bar.png", "mimeType": "image/png", "buffer": PNG}
RUN_LOG = {"name": "run.log", "mimeType": "text/plain", "buffer": LOG}
BOXES = pytest.mark.parametrize(
    ("path", "form"), [("/planning", "#plant"), ("/planning/f6", "#reply")]
)
# Files made in the page, then pasted into the box's text or dropped on it
_GIVE = """([form, how, files]) => {
    const data = new DataTransfer();
    for (const [name, type, size] of files) {
        data.items.add(new File([new Uint8Array(size)], name, {type}));
    }
    const box = document.querySelector(`${form} textarea[name=text]`);
    const event = how === "paste"
        ? new ClipboardEvent("paste", {clipboardData: data, bubbles: true, cancelable: true})
        : new DragEvent("drop", {dataTransfer: data, bubbles: true, cancelable: true});
    box.dispatchEvent(event);
}"""


def _pick(page, form: str, *files: dict[str, Any]) -> None:
    """Files picked through "Add a file", as the browser's own chooser gives them."""
    with page.expect_file_chooser() as chooser:
        page.click(f"{form} [data-add-file]")
    assert chooser.value.is_multiple()
    chooser.value.set_files(list(files))


def _tiles(page, form: str) -> list[str]:
    """The files the box shows, in order, by name."""
    titles: list[str] = page.locator(f"{form} [data-file]").evaluate_all(
        "ts => ts.map(t => t.title)"
    )
    return titles


def _refused_files(page, form: str) -> list[str]:
    lines: list[str] = page.locator(f"{form} .tray-refused").all_inner_texts()
    return lines


def _hold_values(page) -> tuple[list[Any], list[dict[str, Any]]]:
    """Every request held from now on: the routes, and each one's value."""
    held: list[Any] = []
    values: list[dict[str, Any]] = []

    def hold(route: Any) -> None:
        values.append(json.loads(parse_qs(route.request.post_data)["value"][0]))
        held.append(route)

    page.route("**/requests", hold)
    return held, values


def _stored(db_path: Path) -> list[tuple[str, bytes]]:
    conn = metrics.open_db(db_path)
    try:
        return [(r["name"], r["bytes"]) for r in conn.execute("SELECT * FROM owner_files")]
    finally:
        conn.close()


@BOXES
def test_picked_files_show_before_the_send_and_each_has_a_remove(page, planning, serve, path, form):
    open_page(page, serve(), path)
    assert page.locator(f"{form} input[type=file]").get_attribute("accept") is None
    _pick(page, form, SHOT, RUN_LOG)
    assert _tiles(page, form) == ["top bar.png", "run.log"]
    # the picture is drawn, not only there
    page.wait_for_function(
        "form => document.querySelector(`${form} .thumb img`)?.naturalWidth === 1", arg=form
    )
    assert page.locator(f"{form} .chip b").inner_text() == "LOG"
    assert page.locator(f"{form} .chip .fname").inner_text() == "run.log"
    assert page.locator(f"{form} .chip .fsize").inner_text() == "2 KB"
    label = page.locator(f"{form} .tray-label")
    assert label.text_content() == "2 files · up to 6, 25 MB each"
    page.get_by_role("button", name="Remove top bar.png").click()
    assert _tiles(page, form) == ["run.log"]
    # taken out, the same file can be picked again
    _pick(page, form, SHOT)
    assert _tiles(page, form) == ["run.log", "top bar.png"]


@BOXES
@pytest.mark.parametrize("how", ["paste", "drop"])
def test_a_pasted_or_dropped_file_shows_as_a_picked_one_does(
    page, planning, serve, path, form, how
):
    open_page(page, serve(), path)
    page.evaluate(_GIVE, [form, how, [["image.png", "image/png", 10], ["notes.pdf", "", 10]]])
    assert _tiles(page, form) == ["image.png", "notes.pdf"]
    assert page.url.endswith(path)


@BOXES
def test_the_drop_strip_shows_only_while_a_file_is_over_the_box(page, planning, serve, path, form):
    """It goes when the drag leaves and when the file lands, and a drag of words shows none."""
    open_page(page, serve(), path)
    drag = """([form, kind, file]) => {
        const data = new DataTransfer();
        if (file) data.items.add(new File(["x"], "a.txt")); else data.setData("text/plain", "x");
        document.querySelector(`${form} textarea[name=text]`).dispatchEvent(
            new DragEvent(kind, {dataTransfer: data, bubbles: true, cancelable: true}));
    }"""
    tray = page.locator(f"{form} .tray")
    strip = "e => getComputedStyle(e, '::before').content"
    page.evaluate(drag, [form, "dragover", False])
    assert tray.is_visible() is False
    page.evaluate(drag, [form, "dragover", True])
    assert tray.bounding_box()["height"] > 20
    assert tray.evaluate(strip) == '"Drop the file here"'
    page.evaluate(drag, [form, "dragleave", True])
    assert tray.is_visible() is False
    page.evaluate(drag, [form, "dragover", True])
    page.evaluate(drag, [form, "drop", True])
    assert _tiles(page, form) == ["a.txt"]
    assert tray.evaluate(strip) == "none"
    page.locator(f"{form} .x").click()
    assert tray.is_visible() is False


@BOXES
def test_a_seventh_file_or_one_too_big_is_refused_at_once_and_the_others_stay(
    page, planning, db_path, serve, path, form
):
    """The box's limits are the server's (requests.py): exactly 25 MB is taken, a byte more not."""
    open_page(page, serve(), path)
    give = [["whole.bin", "", MAX_FILE_BYTES], ["film.mov", "video/mp4", MAX_FILE_BYTES + 1]]
    page.evaluate(_GIVE, [form, "drop", give])
    assert _tiles(page, form) == ["whole.bin"]
    assert _refused_files(page, form) == ["film.mov isn't added: it is over 25 MB"]
    more = [[f"{n}.txt", "text/plain", 5] for n in range(2, MAX_FILES + 2)]
    page.evaluate(_GIVE, [form, "drop", more])
    kept = ["whole.bin", *(f"{n}.txt" for n in range(2, MAX_FILES + 1))]
    assert _tiles(page, form) == kept
    assert _refused_files(page, form) == ["7.txt isn't added: 6 files at most"]
    assert page.locator(f"{form} .tray-refused").is_visible()
    assert _values(db_path, "plant") == _values(db_path, "plan_message") == []


@BOXES
def test_a_send_carries_each_files_exact_bytes_and_empties_the_box(
    page, planning, db_path, serve, path, form
):
    open_page(page, serve(), path)
    held, values = _hold_values(page)
    page.fill(f"{form} textarea[name=text]", "The top bar is off")
    _pick(page, form, SHOT, RUN_LOG)
    press_and_hold(page, f"{form} [type=submit]", held)
    sent = [(f["name"], f["data"].split(";base64,")) for f in values[0]["files"]]
    assert [(name, start) for name, (start, _) in sent] == [
        ("top bar.png", "data:image/png"),
        ("run.log", "data:text/plain"),
    ]
    assert [base64.b64decode(data) for _, (_, data) in sent] == [PNG, LOG]
    # on its way: what was sent stays in view, and nothing is added or taken out
    page.locator(f"{form} .x").first.click()
    page.evaluate(_GIVE, [form, "drop", [["late.txt", "", 5]]])
    assert _tiles(page, form) == ["top bar.png", "run.log"]
    assert len(_refused_files(page, form)) == 1
    held[0].fallback()
    page.wait_for_function(
        "form => !document.querySelector(`${form} [data-file]`)"
        " && document.querySelector(`${form} textarea[name=text]`).value === ''",
        arg=form,
    )
    assert _stored(db_path) == [("top-bar.png", PNG), ("run.log", LOG)]
    # the next send is of words alone: no `files` left over from this one
    page.wait_for_selector(f"{form} [type=submit]:not(.sending)")
    page.wait_for_selector("#desk-coming" if form == "#plant" else "#reply.plated")
    page.fill(f"{form} textarea[name=text]", "And another thing")
    press_and_hold(page, f"{form} [type=submit]", held)
    assert values[1]["text"] == "And another thing" and "files" not in values[1]


@BOXES
def test_a_send_that_fails_keeps_the_files(page, planning, db_path, serve, path, form):
    open_page(page, serve(), path)
    held, values = _hold_values(page)
    page.fill(f"{form} textarea[name=text]", "Look")
    _pick(page, form, RUN_LOG)
    press_and_hold(page, f"{form} [type=submit]", held)
    held[0].abort()
    page.wait_for_selector(".send-fail")
    assert _tiles(page, form) == ["run.log"]
    press_and_hold(page, f"{form} [type=submit]", held)
    assert values[1] == values[0]


def test_a_send_pressed_while_a_file_is_read_waits_for_it(page, planning, db_path, serve):
    """The read is held back by the test, so the press comes first; nothing goes without it."""
    page.add_init_script(
        "const read = FileReader.prototype.readAsDataURL;"
        "FileReader.prototype.readAsDataURL = function (file) {"
        " window.readNow = () => read.call(this, file); };"
    )
    open_page(page, serve(), "/planning")
    watch_requests(page)
    page.fill(BOX, "Look at the log")
    _pick(page, "#plant", RUN_LOG)
    page.click("[data-send]")
    page.click("[data-send]")
    assert page.evaluate("() => window.requests") == []
    page.evaluate("() => window.readNow()")
    page.wait_for_selector("#desk-coming >> text=Look at the log")
    assert len(_values(db_path, "plant")) == 1
    assert _stored(db_path) == [("run.log", LOG)]


def test_a_file_that_cant_be_read_is_said_and_nothing_goes_without_it(page, planning, serve):
    """A dropped folder, or a file deleted since it was picked."""
    page.add_init_script(
        "FileReader.prototype.readAsDataURL = function () {"
        " window.failNow = () => this.onerror(); };"
    )
    open_page(page, serve(), "/planning")
    watch_requests(page)
    page.fill(BOX, "Look at the log")
    _pick(page, "#plant", RUN_LOG)
    page.click("[data-send]")
    page.evaluate("() => window.failNow()")
    page.wait_for_selector("#plant .tray-refused")
    assert _refused_files(page, "#plant") == ["run.log couldn't be read, so it isn't added"]
    assert _tiles(page, "#plant") == []
    assert page.evaluate("() => window.requests") == []
    assert page.input_value(BOX) == "Look at the log"


def test_files_waiting_in_the_box_hold_the_pages_redraws(page, planning, serve):
    """As typed words do: a reload or a redraw would lose them."""
    open_page(page, serve(), "/planning")
    idle = "() => { getSelection().removeAllRanges(); return window.nothingToLose(); }"
    assert page.evaluate(idle) is True
    page.evaluate(_GIVE, ["#plant", "drop", [["notes.pdf", "", 10]]])
    assert page.evaluate(idle) is False
    page.locator("#plant .x").evaluate("x => x.click()")
    assert page.evaluate(idle) is True


@BOXES
@pytest.mark.parametrize("size", [PHONE, DISPLAY])
def test_six_files_and_the_buttons_fit_the_screen(page, planning, serve, path, form, size):
    """No sideways scroll and nothing past the box's edge; with no file, a paperclip alone."""
    page.set_viewport_size(size)
    open_page(page, serve(), path)
    assert page.locator(f"{form} .tray").is_visible() is False
    add = page.get_by_role("button", name="Add a file")
    assert add.inner_text() == ""
    clip, before = add.bounding_box(), page.locator(f"{form} .row-of .go, {form} .opt")
    assert clip["width"] >= 44 and clip["height"] >= 44
    # after Send in a thread, after Fast lane in the Plant box, on the same row
    beside = before.bounding_box()
    assert clip["x"] >= beside["x"] + beside["width"]
    assert abs(clip["y"] - beside["y"]) < 5
    long = {**RUN_LOG, "name": "runner-log-of-a-very-long-night-2026-11-17.txt"}
    _pick(page, form, SHOT, long, SHOT, SHOT, long, SHOT)
    assert len(_tiles(page, form)) == 6
    assert page.evaluate("() => document.documentElement.scrollWidth") <= size["width"]
    assert page.locator(form).evaluate(
        "f => [...f.querySelectorAll('*')].every("
        "e => e.getBoundingClientRect().right <= f.getBoundingClientRect().right)"
    )
    # each ✕ is on top, so a tap on it reaches it
    assert page.locator(f"{form} .x").evaluate_all(
        "xs => xs.every(x => { x.scrollIntoView({block: 'center'});"
        " const r = x.getBoundingClientRect();"
        " return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) === x; })"
    )


# --- what the desk and a thread's readers share ----------------------------------------------


def test_reading_order_keeps_the_listing_within_a_kind_and_puts_unknown_kinds_last():
    """D8: ADR, mock-up, plan and replan (one rank), merge, seed, anything else; same ranks
    keep their order, whatever order they came in."""
    kinds = ["other", "seed", "replan", "merge", "plan", "mockup", "adr", "plan"]
    items = [(kind, n) for n, kind in enumerate(kinds)]
    assert reading_order(items, lambda item: {"kind": item[0]}) == [
        ("adr", 6),
        ("mockup", 5),
        ("replan", 2),
        ("plan", 4),
        ("plan", 7),
        ("merge", 3),
        ("seed", 1),
        ("other", 0),
    ]


def test_reviewed_at_returns_the_latest_finished_review_time(db_path, db):
    """The function returns the max ended time of finished review jobs for a milestone."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        m4 = conn.execute("SELECT id FROM milestones WHERE key = ?", ("m4",)).fetchone()
        assert m4 is not None
        metrics.upsert_run(conn, project, "20261002-140000", command="test")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-140000'").fetchone()
        job = metrics.start_job(
            conn,
            run["id"],
            ticket_id=None,
            milestone_id=m4["id"],
            role="review",
            agent=OPUS,
            attempt=1,
            started=_at(timedelta(hours=3)),
        )
        metrics.finish_job(conn, job, ended=_at(timedelta(hours=2)), outcome="done")
    finally:
        conn.close()
    found = reviewed_at(db, PROJECT, "m4")
    assert found is not None
    assert found == _at(timedelta(hours=2))


def test_reviewed_at_returns_none_when_no_review_job(db_path, db):
    """When there is no finished review job, the function returns None."""
    conn = metrics.open_db(db_path)
    try:
        m4 = conn.execute("SELECT id FROM milestones WHERE key = ?", ("m4",)).fetchone()
        assert m4 is not None
        # Set the review job outcome to "running" so it doesn't count
        conn.execute(
            "UPDATE jobs SET outcome = 'running' WHERE milestone_id = ? AND role = 'review'",
            (m4["id"],),
        )
    finally:
        conn.close()
    found = reviewed_at(db, PROJECT, "m4")
    assert found is None


def test_reviewed_at_uses_its_own_projects_review(db_path, db):
    """Milestone keys are unique per project only: another project's ``m4`` doesn't
    lend its time to this one's."""
    conn = metrics.open_db(db_path)
    try:
        other = metrics.upsert_project(conn, "elsewhere")
        # the lowest id, so a lookup by key alone finds it first
        conn.execute(
            "INSERT INTO milestones (id, project_id, key, title) VALUES (-1, ?, 'm4', 'Its M4')",
            (other,),
        )
        conn.commit()
        m4 = -1
        metrics.upsert_run(conn, other, "20261002-160000", command="test")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-160000'").fetchone()
        job = metrics.start_job(
            conn,
            run["id"],
            ticket_id=None,
            milestone_id=m4,
            role="review",
            agent=OPUS,
            attempt=1,
            started=_at(timedelta(minutes=20)),
        )
        metrics.finish_job(conn, job, ended=_at(timedelta(minutes=10)), outcome="done")
    finally:
        conn.close()
    # PROJECT's m4 still has its own review from the fixture
    found = reviewed_at(db, PROJECT, "m4")
    assert found is not None


SENT = [
    metrics.OwnerFile("top bar.png", "image/png", PNG),
    metrics.OwnerFile("run.log", "application/octet-stream", LOG),
]


def _plant_with_files(db_path: Path, project: int) -> None:
    conn = metrics.open_db(db_path)
    try:
        said = {"text": "Look at this"}
        at = _at(timedelta(minutes=5))
        metrics.add_request_with_files(conn, project, "plant", None, said, SENT, at)
    finally:
        conn.close()


def test_a_waiting_plant_with_files_shows_a_thumb_and_a_chip(planning, db_path, serve):
    """One item per file, each a link: a thumbnail for a picture, else a chip with the name and
    the size, in the row that shows before it is opened."""
    _plant_with_files(db_path, planning)
    html = _page(serve())
    row = html.split('<details class="waiting-plant', 1)[1].split("</summary>", 1)[0]
    assert re.findall(r'href="/files/(\d+)" class="(\w+)"', row) == [("1", "thumb"), ("2", "chip")]
    assert '<img src="/files/1" alt="top bar.png"' in row
    chip = '<b>LOG</b><span class="fname">run.log</span><span class="fsize">2 KB</span>'
    assert chip in row
    assert html.count('href="/files/') == 2


def test_a_waiting_plants_files_have_the_dashed_edge(page, planning, db_path, serve):
    _plant_with_files(db_path, planning)
    open_page(page, serve(), "/planning")
    for look in ("thumb", "chip"):
        item = page.locator(f".waiting-plant summary .{look}")
        assert item.evaluate("e => getComputedStyle(e).borderTopStyle") == "dashed"


def _press_rows(
    db_path: Path,
    project: int,
    *rows: tuple[str, str | None, str | None, str | None],
) -> list[sqlite3.Row]:
    """``rows`` of ``(kind, subject, value, result)``, each made 20 minutes ago and finished 10
    minutes ago (``_finished``'s shape), unless ``result`` is None, which leaves it on its way;
    the rows as ``refused_press`` reads them."""
    conn = metrics.open_db(db_path)
    try:
        for kind, subject, value, result in rows:
            at = _at(timedelta(minutes=20))
            rid = metrics.add_request(conn, project, kind, subject, value, at)
            if result is not None:
                metrics.finish_request(conn, rid, "done", result)
        return conn.execute("SELECT * FROM owner_requests ORDER BY id").fetchall()
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("kind", "subject", "value", "result", "name", "proposal_kind"),
    [
        # a merge's Approve button sends the same approve_plan as Approve plan's, on the merge
        # proposal; its name comes from the proposal's kind, not the request's
        ("approve_plan", "f6", None, "nope", "Approve plan", "plan"),
        ("approve_plan", "f6", "first", "nope", "Approve first", "plan"),
        ("accept_adr", "f6", "20", "nope", "Accept ADR", "adr"),
        (PLANT, "f6/s1", None, "nope", "Plant it", "seed"),
        ("approve_plan", "f6", None, "nope", "Approve", MERGE),
        # a reject's subject is the thread and the proposal's id (``f6/plan``)
        ("reject", "f6/plan", None, "nope", "Reject", "plan"),
    ],
)
def test_refused_press_names_the_press_as_its_button_says_it(
    db_path, planning, kind, subject, value, result, name, proposal_kind
):
    """F448 D1, D2: each press the runner refuses names itself as its button does."""
    pid = "s1" if kind == PLANT else "merge-f9" if proposal_kind == MERGE else "plan"
    proposal: dict[str, object] = {"id": pid, "kind": proposal_kind}
    if proposal_kind == "adr":
        proposal["path"] = ".softfield/adr/20-the-planning-room.md"
    rows = _press_rows(db_path, planning, (kind, subject, value, result))
    found = refused_press(proposal, "f6", rows)
    assert found is not None
    assert (found.name, found.reason) == (name, "nope")
    assert found.at == _at(timedelta(minutes=20))


@pytest.mark.parametrize(
    ("rows", "proposal"),
    [
        pytest.param((), {"id": "plan", "kind": "plan"}, id="no-press"),
        pytest.param(
            (("send_back", "f6/plan", "", "nope"),),
            {"id": "plan", "kind": "plan"},
            id="send-back",
        ),
        pytest.param(
            (("approve_plan", "f6", "build", "nope"),),
            {"id": "plan", "kind": "plan"},
            id="held-build",
        ),
        pytest.param(
            (("approve_plan", "f6", None, None),),
            {"id": "plan", "kind": "plan"},
            id="on-its-way",
        ),
        pytest.param(
            (("approve_plan", "f6", None, "approved f6 plan branch"),),
            {"id": "plan", "kind": "plan"},
            id="worked",
        ),
        pytest.param(
            (("approve_plan", "f6", None, "nope"), ("approve_plan", "f6", None, "approved")),
            {"id": "plan", "kind": "plan"},
            id="worked-after-a-refusal",
        ),
        pytest.param(
            (("accept_adr", "f6", "20", "nope"),),
            {"id": "plan", "kind": "plan"},
            id="another-proposals-press",
        ),
        pytest.param(
            ((PLANT, "f6/s1", None, CANCELLED_BY_YOU),),
            {"id": "s1", "kind": "seed"},
            id="cancelled-seed",
        ),
    ],
)
def test_refused_press_gives_nothing_for_a_press_it_isnt(db_path, planning, rows, proposal):
    """F448 D2: nothing when there is no press, when the latest is a send-back (the desk's
    "Didn't go through" says it), when the approval is the runner's own held build, when a later
    press is on its way or worked, or when the owner cancelled the seed."""
    found = refused_press(proposal, "f6", _press_rows(db_path, planning, *rows))
    assert found is None
