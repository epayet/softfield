"""A thread's page (f6-07, f143-03): ``/planning/{thread}``, its messages and points, Send, the
archive row, a waiting message's edit and cancel, no fast lane lever and a seed's note. The
proposals on it are tested in ``test_thread_proposals``. The helpers shared with the desk stay
in ``test_planning``, those of the review's plates in ``test_sheet``."""

import json
import re
import sqlite3
from datetime import timedelta
from html import unescape
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.coming import DeskItem, _acted_on
from runner import metrics, planner
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    ORIGIN,
    PROJECT,
    _at,
    _job,
    open_page,
    press_and_hold,
)
from tests.factory_dashboard.test_coming import _line
from tests.factory_dashboard.test_planning import (
    _REVIEW_ADR,
    _REVIEW_MERGE,
    _REVIEW_PLAN,
    _SEVEN_POINTS,
    MESSAGE,
    _archive,
    _finished,
    _groups,
    _posts,
    _review,
    _review_page,
    _seven_points,
    _text,
    _thread,
    _trail,
    _write,
)
from tests.factory_dashboard.test_proposal import (
    _REVIEW_MOCKUP,
    _asked,
    _f6_mockup_review,
    _hazard,
    _not_sent,
    _points_and_plan,
)
from tests.factory_dashboard.test_sheet import (
    _IDEA,
    _open_ideas,
    _plant,
    _plants,
    _review_section,
    _sheet,
)
from tests.layout import DISPLAY, PHONE, layout_problems

# --- typed comments wait in the tab (F210 D5, f210-05) ------------------------------------------


def _redraw(page) -> None:
    """The conversation drawn again in place, as a send or the lead's answer does (F19)."""
    page.evaluate("() => { window.redrawn = false; }")
    page.evaluate(
        "() => { document.addEventListener('htmx:afterSettle', () => { window.redrawn = true; },"
        " {once: true}); htmx.ajax('GET', location.href,"
        " {target: '#conversation', select: '#conversation', swap: 'outerHTML'}); }"
    )
    page.wait_for_function("() => window.redrawn")


def test_a_comment_on_a_threads_point_waits_across_steps(page, planning, db_path, serve):
    """A comment typed on point 2: on the plan's page the strip's Conversation says "1 comment
    not sent" in --hazard and the plan's own box is empty; back on the thread point 2's box is
    open with the words, the progress counts it, and two redraws keep the count at 1."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6")
    page.click('li[data-point="2"] summary')
    page.fill('li[data-point="2"] textarea.comment', "Say how it stops.")
    with page.expect_navigation():
        page.click('#card-steps a[href^="/planning/f6/proposals/plan"]')
    assert _not_sent(page) == [("/planning/f6", "1 comment not sent")]
    note = page.locator("#card-steps li:first-child a small.not-sent")
    assert note.evaluate("e => getComputedStyle(e).color") == _hazard(page)
    assert page.locator('textarea.comment[data-point="1"]').input_value() == ""
    assert page.locator("#approve-plan").is_visible()
    with page.expect_navigation():
        page.click("#card-steps li:first-child a")
    box = page.locator('li[data-point="2"] textarea.comment')
    assert box.is_visible() and box.input_value() == "Say how it stops."
    assert page.locator('li[data-point="2"] details.comment-box').get_attribute("open") is not None
    assert page.locator("#progress").inner_text() == "7 points · 1 comment"
    for _ in range(2):
        _redraw(page)
        assert _not_sent(page) == [("/planning/f6", "1 comment not sent")]
        assert box.input_value() == "Say how it stops."


def test_a_comment_typed_under_an_older_reply_of_the_leads_does_not_come_back(
    page, planning, db_path, serve
):
    """A comment typed on point 2, then the lead replies again with points: on a reload the new
    reply's boxes are empty and the strip counts nothing."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6")
    page.click('li[data-point="2"] summary')
    page.fill('li[data-point="2"] textarea.comment', "Say how it stops.")
    assert _not_sent(page) == [("/planning/f6", "1 comment not sent")]

    def again(conn: sqlite3.Connection) -> None:
        f6 = metrics.planner_thread(conn, planning, "f6", _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(
            conn,
            f6,
            "lead",
            _at(timedelta(minutes=5)),
            "Here it is again.",
            points=_SEVEN_POINTS,
            proposals=[_REVIEW_PLAN],
        )

    _write(db_path, again)
    page.reload()
    assert "Here it is again." in page.locator("#conversation").inner_text()
    values = page.locator("textarea.comment").evaluate_all("ts => ts.map(t => t.value)")
    assert values == [""] * 7
    assert _not_sent(page) == []


def test_a_sent_comment_goes_and_a_failed_send_keeps_it(page, planning, db_path, serve):
    """Send failing (500) keeps point 2's comment, after a reload too; Send succeeding empties
    the box and the strip, and a reload brings nothing back."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6")
    page.click('li[data-point="2"] summary')
    page.fill('li[data-point="2"] textarea.comment', "Say how it stops.")
    page.route(f"{ORIGIN}/requests", lambda route: route.fulfill(status=500, body="no"))
    with page.expect_response(f"{ORIGIN}/requests"):
        page.click('#reply button[type="submit"]')
    page.reload()
    box = page.locator('li[data-point="2"] textarea.comment')
    assert box.is_visible() and box.input_value() == "Say how it stops."
    assert _not_sent(page) == [("/planning/f6", "1 comment not sent")]
    page.unroute(f"{ORIGIN}/requests")
    page.click('#reply button[type="submit"]')
    page.wait_for_selector("#reply.plated")  # F267: sent, the box takes notes
    assert page.evaluate("() => sessionStorage.getItem('softfield-comments')") == "{}"
    assert _not_sent(page) == []
    page.reload()
    assert _not_sent(page) == []
    assert page.evaluate("() => sessionStorage.getItem('softfield-comments')") == "{}"


def test_send_with_comments_posts_one_request(page, planning, db_path, serve):
    """Comments on points 2 and 4 and a free message: one ``plan_message`` request about the
    thread carrying them, the other points agreed by saying nothing."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    open_page(page, serve(), "/planning/f6")
    for n, comment in (("2", "Inside, but say how it stops."), ("4", 'Keep "general" too.')):
        page.click(f'li[data-point="{n}"] summary')
        page.fill(f'li[data-point="{n}"] textarea', comment)
    page.fill('#reply textarea[name="text"]', "And the phone?")
    page.wait_for_selector("#progress >> text=7 points · 2 comments")
    page.click('#reply button[type="submit"]')
    page.wait_for_selector("#conversation >> text=And the phone?")
    page.wait_for_selector("#reply.plated >> text=Add note")  # F267: the box takes notes
    # waiting message: #waiting present, the sent message at the top (F30), showing "Sent"
    assert page.locator("#waiting").is_visible()
    msg = page.locator("#conversation .message").first
    assert msg.is_visible()
    assert "And the phone?" in msg.inner_text() and "Sent" in msg.inner_text()
    # it waits: drawn dashed, in hazard, from the stylesheet (f81-05)
    border = msg.evaluate(
        "e => [getComputedStyle(e).borderTopStyle, getComputedStyle(e).borderTopColor]"
    )
    hazard = page.evaluate(
        "() => { const p = document.createElement('p'); p.style.color = 'var(--hazard)';"
        " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; }"
    )
    assert border == ["dashed", hazard]
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE project_id = ?", (planning,))
        asked = [(r["kind"], r["subject"], json.loads(r["value"])) for r in rows]
    finally:
        conn.close()
    assert asked == [
        (
            "plan_message",
            "f6",
            {
                "text": "And the phone?",
                "comments": {"2": "Inside, but say how it stops.", "4": 'Keep "general" too.'},
            },
        )
    ]


def test_a_file_with_no_words_is_held_back_until_there_are_some(page, planning, db_path, serve):
    """F268: the runner refuses a message without words, so the box asks for a few before the
    send; a comment on a point is words enough."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    open_page(page, serve(), "/planning/f6")
    log = {"name": "run.log", "mimeType": "text/plain", "buffer": b"It stopped."}
    page.set_input_files("#reply input[type=file]", log)
    held: list[Any] = []
    page.route("**/requests", lambda route: held.append(route))
    page.click('#reply button[type="submit"]')
    said = page.locator("#reply .tray-refused").inner_text()
    assert said == "Write a few words too: what should the lead look at?"
    assert page.locator("#reply [data-file]").count() == 1
    page.click('li[data-point="2"] summary')
    page.fill('li[data-point="2"] textarea', "See the log.")
    assert held == []
    press_and_hold(page, '#reply button[type="submit"]', held)
    held[0].fallback()
    page.wait_for_selector("#reply.plated")
    assert page.locator("#reply [data-file]").count() == 0
    conn = metrics.open_db(db_path)
    try:
        [asked] = conn.execute("SELECT value FROM owner_requests").fetchall()
        [kept] = conn.execute("SELECT * FROM owner_files").fetchall()
    finally:
        conn.close()
    assert json.loads(asked["value"]) == {
        "text": "",
        "comments": {"2": "See the log."},
        "files": [kept["id"]],
    }
    assert (kept["name"], kept["bytes"]) == ("run.log", b"It stopped.")


def test_a_pending_reply_hides_send_and_shows_the_wait(planning, db_path, serve):
    """An open planner row about this thread: the wait, and the note box (F267) instead of Send
    and the Comment… boxes; one about another thread changes nothing here."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "general#1", "a message", _at(timedelta(minutes=5))
        ),
    )
    client = serve()
    assert '<form id="reply" class="dock"' in _thread(client, "f6")
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "f6#2", "a message", _at(timedelta(minutes=4))
        ),
    )
    html = _thread(client, "f6")
    # F84: behind general's, older, while a ticket job runs
    assert "Next for the lead · 2nd in line" in _text(html)
    _note_box(html)
    assert "Send" not in _text(html.split("<main>", 1)[1])  # the head's script says "Sending…"
    assert "Comment…" not in html


def test_a_pending_setup_reply_hides_the_comment_boxes_like_a_planners(planning, db_path, serve):
    """bug-65: a project being set up answers through a `setup` row (ADR 48 item 5). Once the
    runner has taken the owner's comment and queued it, the thread still waits for the lead: no
    Comment… boxes on the old points to answer again (waifu-gallery's M1, 2026-11-19)."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    client = serve()
    assert "Comment…" in _thread(client, "f6")
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "setup", "f6#2", "your message on F6", _at(timedelta(minutes=4))
        ),
    )
    html = _thread(client, "f6")
    assert "Next for the lead ·" in _text(html)
    _note_box(html)
    assert "Comment…" not in html


def test_a_message_on_another_card_says_it_waits_for_the_setup(planning, db_path, serve):
    """bug-66: while the project is being set up, a message on a card other than M1 is a planner
    row the runner holds until ADR 00 is accepted: the thread says so, not a place in line."""
    _write(db_path, lambda conn: _seven_points(conn, planning))

    def held(conn: sqlite3.Connection) -> None:
        name = conn.execute("SELECT name FROM projects WHERE id = ?", (planning,)).fetchone()[0]
        metrics.set_project_paused(conn, name, metrics.SETTING_UP)
        metrics.queue_job(conn, planning, "planner", "f6#2", "a message", _at(timedelta(minutes=4)))

    _write(db_path, held)
    text = _text(_thread(serve(), "f6"))
    assert "Next for the lead · waits until " in text
    assert "is set up: ADR 00 on M1 first" in text
    assert "in line" not in text


def test_a_waiting_message_names_the_projects_first_card(planning, db_path, serve, tmp_path):
    """F133 D3: with `series = "b"` the line says B1, and B1's own message doesn't wait."""
    (tmp_path / "birds" / ".softfield").mkdir(parents=True)
    (tmp_path / "birds" / ".softfield/project.toml").write_text('[project]\nseries = "b"\n')

    def held(conn: sqlite3.Connection) -> None:
        _seven_points(conn, planning)
        conn.execute(
            "UPDATE projects SET repo = ? WHERE id = ?", (str(tmp_path / "birds"), planning)
        )
        name = conn.execute("SELECT name FROM projects WHERE id = ?", (planning,)).fetchone()[0]
        metrics.set_project_paused(conn, name, metrics.SETTING_UP)
        metrics.queue_job(conn, planning, "planner", "f6#2", "a message", _at(timedelta(minutes=4)))

    _write(db_path, held)
    assert "is set up: ADR 00 on B1 first" in _text(_thread(serve(), "f6"))


def test_only_a_seeds_thread_has_remove_seed(planning, serve):
    """f6-17: F9 is an idea card; F6 isn't, and the general thread is no card."""
    client = serve()
    html = _thread(client, "f9")
    assert "Remove seed" in html and "Remove F9? Its notes go too." in _text(html)
    assert html.index('id="reply"') < html.index('id="drop-seed"')
    assert _posts(html, "drop-seed") == {"kind": "drop_seed", "project": PROJECT, "subject": "f9"}
    for other in ("f6", "general"):
        page = _thread(client, other)
        assert "Remove seed" not in page and 'id="drop-seed"' not in page


def test_remove_seed_asks_first_then_posts_drop_seed(page, planning, db_path, serve):
    open_page(page, serve(), "/planning/f9")
    assert not page.locator("#drop-seed").is_visible()  # the confirm step hides it
    page.click("#remove-seed summary")
    assert page.locator("#drop-seed").is_visible()
    page.click("#drop-seed")
    page.wait_for_selector("#drop-status >> text=Asked")
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE project_id = ?", (planning,))
        asked = [(r["kind"], r["subject"], r["value"]) for r in rows]
    finally:
        conn.close()
    assert asked == [("drop_seed", "f9", None)]


def test_clicking_comment_on_a_point_opens_its_box_and_focuses_the_textarea(
    page, planning, db_path, serve
):
    """f23-01: tapping a point's "Comment…" opens its box and the focused element is that
    point's textarea.comment; tapping it again closes the box and keeps the typed text."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    open_page(page, serve(), "/planning/f6")
    # Click on the first point's "Comment…" summary
    page.click('li[data-point="1"] summary')
    # The details element is now open
    details = page.locator('li[data-point="1"] details[open]')
    assert details.is_visible()
    # The focused element is this point's textarea.comment, not another point's
    assert page.evaluate(
        "() => document.activeElement.matches('li[data-point=\"1\"] textarea.comment')"
    )
    # Type some text
    page.fill('li[data-point="1"] textarea.comment', "First comment")
    # Click again to close
    page.click('li[data-point="1"] summary')
    # The details element is now closed
    assert page.locator('li[data-point="1"] details:not([open])').is_visible()
    # The text is preserved
    assert page.locator('li[data-point="1"] textarea.comment').input_value() == "First comment"


# --- on a phone (f6-10) -------------------------------------------------------------------------


def _shown(page, points: str) -> list[str | None]:
    """The numbers of the points the browser draws."""
    return [p.get_attribute("data-point") for p in page.locator(points).all() if p.is_visible()]


@pytest.mark.parametrize(
    ("path", "points", "comment", "send"),
    [
        ("/planning/f6", "li.point", "summary", "#reply button[type=submit]"),
        ("/planning/f6/proposals/adr-20", ".key-point", ".change-btn", "#send-back"),
    ],
    ids=["thread", "review"],
)
def test_on_a_phone_one_point_shows_at_a_time(
    page, planning, db_path, serve, path, points, comment, send
):
    """At 390 px one point, ◀ ▶ step through them, a commented point's dot is marked, Send
    stays in view at the bottom, every control is 44 px tall and nothing runs off the
    screen; on a display, every point and no ◀ ▶."""
    if points == "li.point":
        _write(db_path, lambda conn: _seven_points(conn, planning))
    else:
        _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), path)
    previous, following = page.locator(".deck-arrows button").all()
    # the nav comes before the first point
    nav = page.locator(".deck-nav").first
    first_point = page.locator(f"{points}:visible").first
    assert nav.bounding_box()["y"] < first_point.bounding_box()["y"]
    # the count says "Point 1 of M"
    count_text = page.locator(".deck-count").first.inner_text()
    assert "POINT 1 OF" in count_text
    assert _shown(page, points) == ["1"]
    following.click()
    assert "POINT 2 OF" in page.locator(".deck-count").first.inner_text()
    assert _shown(page, points) == ["2"]
    page.locator(f"{points}:visible {comment}").click()
    page.locator(f"{points}:visible textarea.comment").fill("Say how it stops.")
    dots = page.locator(".deck-dots span")
    assert ["commented" in (d.get_attribute("class") or "") for d in dots.all()[:3]] == [
        False,
        True,
        False,
    ]
    # the arrows' position doesn't change when stepping through points of different lengths
    arrows_box = page.locator(".deck-arrows").first.bounding_box()
    for _ in range(3):
        following.click()
        new_box = page.locator(".deck-arrows").first.bounding_box()
        assert abs(new_box["y"] - arrows_box["y"]) < 2
        if following.is_disabled():
            previous.click()
    # go back to point 1 to continue the test
    while _shown(page, points) != ["1"]:
        previous.click()
    page.evaluate("() => window.scrollTo(0, 0)")
    box = page.locator(send).bounding_box()
    assert box and PHONE["height"] - 120 < box["y"] + box["height"] <= PHONE["height"]
    for control in page.locator(f"{points}:visible button, {points}:visible summary").all():
        assert (control.bounding_box() or {"height": 0})["height"] >= 44
    for control in (previous, following, page.locator(send)):
        assert (control.bounding_box() or {"height": 0})["height"] >= 44
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]
    # the dock floats over the points by design: check the page with it back in the flow
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    assert layout_problems(page) == []
    page.set_viewport_size(DISPLAY)
    assert len(_shown(page, points)) == (7 if points == "li.point" else 3)
    assert not previous.is_visible()


@pytest.mark.parametrize(
    ("path", "points"),
    [("/planning/f6", "li.point"), ("/planning/f6/proposals/adr-20", ".key-point")],
    ids=["thread", "review"],
)
def test_on_a_phone_the_arrows_come_back_under_the_top_bar(
    page, planning, db_path, serve, path, points
):
    """F306 D3, D4: ◀ or ▶ pressed with the nav scrolled up under the sticky top bar brings it
    back just below the bar; with the nav in view nothing scrolls. A point's headline is 18 px."""
    if points == "li.point":
        _write(db_path, lambda conn: _seven_points(conn, planning))
    else:
        _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), path)
    page.add_style_tag(content="main { padding-bottom: 3000px; }")  # room to scroll the nav up
    previous, following = page.locator(".deck-arrows button").all()
    nav = page.locator(".deck-nav").first

    shown = (
        "() => { const b = document.querySelector('header.bar');"
        " return (parseFloat(getComputedStyle(b).top) || 0) + b.offsetHeight; }"
    )

    def bar() -> float:
        """Where the bar's bottom stands when shown: a scroll down slides it away (f42-02)."""
        return float(page.evaluate(shown))

    def settled() -> None:
        """The scroll up has brought the bar back and its slide has ended."""
        page.wait_for_function(
            f"() => Math.abs(document.querySelector('header.bar').getBoundingClientRect().bottom"
            f" - ({shown})()) < 1"
        )

    def nav_top() -> float:
        return float((nav.bounding_box() or {"y": -1})["y"])

    def scroll_nav_to(y: float) -> None:
        """Scrolls, then lets two frames pass so the page handles the scroll, as for a person."""
        page.evaluate(
            "(by) => { window.scrollBy(0, by); return new Promise((r) =>"
            " requestAnimationFrame(() => requestAnimationFrame(r))); }",
            nav_top() - y,
        )

    headline = page.locator(f"{points}:visible > div > b").first
    assert headline.evaluate("(b) => getComputedStyle(b).fontSize") == "18px"
    # in view: a press doesn't scroll (a dispatched click, so the browser doesn't scroll to it)
    scroll_nav_to(bar() + 80)
    before = page.evaluate("() => window.scrollY")
    following.dispatch_event("click")
    assert page.evaluate("() => window.scrollY") == before
    # under the top bar: ▶, then ◀, bring it back just below the bar
    for button in (following, previous):
        scroll_nav_to(bar() - 40)
        assert nav_top() < bar()
        button.dispatch_event("click")
        settled()
        assert bar() <= nav_top() <= bar() + 20


def test_a_threads_button_archives_it_and_an_archived_ones_opens_it_again(planning, db_path, serve):
    """The archive row sits after the reply box, not in the card header."""
    client = serve()
    html = _thread(client, "general")
    assert html.index('id="reply"') < html.index('id="archive-button"')
    header = html.split('<header id="card"', 1)[1].split("</header>", 1)[0]
    assert 'id="archive-button"' not in header
    assert 'id="remove-seed"' not in header
    assert _posts(html, "archive-button") == {
        "kind": "archive",
        "project": PROJECT,
        "subject": "general",
        "value": "on",
    }
    assert ">Archive</button>" in html
    _archive(db_path, planning, "general", timedelta(hours=1))
    html = _thread(client, "general")
    assert _posts(html, "archive-button")["value"] == "off"
    assert ">Unarchive</button>" in html
    assert "Or just reply: a message opens it again." in _text(html)


def test_an_archive_on_its_way_shows_at_once_and_its_button_goes(planning, db_path, serve):
    """What the owner asked shows on its way until the runner's next pick (owner.md)."""
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "archive", "general", "on", NOW.isoformat()
        ),
    )
    html = _thread(serve(), "general")
    assert "Archiving at the runner's next pick" in _text(html)
    assert html.index('id="reply"') < html.index("Archiving at the runner")  # F22: at the bottom
    assert 'id="archive-button"' not in html


def test_the_archive_row_still_shows_when_a_reply_waits(planning, db_path, serve):
    """While a reply waits (``id="waiting"`` and the note box, F267), the Archive row
    still shows after it."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            planning,
            "plan_message",
            "general",
            json.dumps({"text": "Waiting.", "comments": {}}),
            _at(timedelta(minutes=5)),
        ),
    )
    html = _thread(serve(), "general")
    assert '<p id="waiting"' in html
    _note_box(html)
    assert 'id="archive-button"' in html
    assert html.index('id="waiting"') < html.index('id="archive"')


def test_a_card_with_no_thread_has_no_archive_button(planning, serve):
    """F9 is an idea card nobody has talked about yet: nothing to archive."""
    assert 'id="archive-button"' not in _thread(serve(), "f9")


def test_archive_posts_once_and_the_button_goes(page, planning, db_path, serve):
    open_page(page, serve(), "/planning/general")
    page.click("#archive-button")
    page.wait_for_selector("#archive-status >> text=Asked")
    assert page.locator("#archive-button").count() == 0
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE project_id = ?", (planning,))
        asked = [(r["kind"], r["subject"], r["value"]) for r in rows]
    finally:
        conn.close()
    assert asked == [("archive", "general", "on")]


def test_on_a_phone_archive_shows_under_send_at_the_end_of_the_page(page, planning, db_path, serve):
    """F22 D1: Send sticks at the bottom while the thread is read, the Archive row out of
    view; scrolled to the end, the row shows under Send, not behind it."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    short = {"width": PHONE["width"], "height": 500}
    page.set_viewport_size(short)
    open_page(page, serve(), "/planning/f6")
    # into the thread: the card's header (F248's strip in it) can fill a short screen alone
    page.locator(".message.lead-message").first.evaluate("e => e.scrollIntoView()")
    send, archive = page.locator("#reply"), page.locator("#archive-button")
    box, button = send.bounding_box(), archive.bounding_box()
    assert box and button
    assert box["y"] + box["height"] <= short["height"] + 1 <= button["y"] + 1
    page.evaluate("() => window.scrollTo(0, document.documentElement.scrollHeight)")
    box, button = send.bounding_box(), archive.bounding_box()
    assert box and button
    assert box["y"] + box["height"] <= button["y"] + 1
    assert button["y"] + button["height"] <= short["height"] + 1


# --- F380: the fast lane switch on idea plates (f380-03) ------------------------------------

# what every plant of f28's idea sends, before the button's own keys
_SENT = {"text": _IDEA, "area": "factory", "from": "f28/1"}


def test_every_plantable_plate_shows_a_fast_lane_switch_off(planning, db_path, serve):
    """F380 D8: every plantable plate (state=plant or refused) shows a Fast lane switch,
    off as drawn; a planted or on-its-way plate shows none."""
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    assert "data-lane" in review, "a plantable plate shows a Fast lane switch"
    assert 'aria-pressed="false"' in review
    assert "lane-on" not in review
    # A planted plate shows no switch.
    _plant(
        db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "planted f166-plans"
    )
    review = _review_section(_thread(serve(), "f28"))
    assert "data-lane" not in review
    # An on-its-way plate shows no switch.
    _write(db_path, lambda conn: conn.execute("DELETE FROM owner_requests"))
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"})
    review = _review_section(_thread(serve(), "f28"))
    assert "data-lane" not in review


def test_an_idea_plate_with_the_lane_on_shows_lane_labels(page, planning, db_path, serve):
    """F380 D8: with the switch on, Plant and ask the lead reads Ask · fast lane,
    Plant and build reads Build · fast lane, both with btn.first; Plant is disabled."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    before = plate.locator("[data-press]").all_inner_texts()
    # Turn the lane switch on.
    plate.locator("[data-lane]").click()
    # Check the button labels and classes.
    ask_btn = plate.get_by_role("button", name="Ask · fast lane", exact=True)
    build_btn = plate.get_by_role("button", name="Build · fast lane", exact=True)
    plant_btn = plate.get_by_role("button", name="Plant", exact=True)
    assert ask_btn.is_visible()
    assert build_btn.is_visible()
    assert "btn first" in (ask_btn.get_attribute("class") or "")
    assert "btn first" in (build_btn.get_attribute("class") or "")
    assert ask_btn.locator("i").is_visible()
    assert build_btn.locator("i").is_visible()
    assert plant_btn.is_disabled()
    # Edit first is unchanged.
    assert plate.get_by_role("button", name="Edit first").is_visible()
    # As the mock-up draws it: the stripe on the button's edge, the switch no wider than its words.
    button, stripe = ask_btn.bounding_box(), ask_btn.locator("i").bounding_box()
    assert abs(stripe["x"] - button["x"]) <= 1 and stripe["width"] == 18
    assert plate.locator("[data-lane]").bounding_box()["width"] < plate.bounding_box()["width"] / 2
    # Off again: the buttons are as they were.
    plate.locator("[data-lane]").click()
    assert plate.locator("[data-press]").all_inner_texts() == before
    assert plate.locator("[data-press] i").count() == 0
    assert plant_btn.is_enabled()


def test_a_product_plate_keeps_its_left_edge_with_the_lane_on(page, planning, db_path, serve):
    """The left edge is the area's colour (F164); a factory plate's is the lane's own yellow."""
    _sheet(db_path, "f28", f"- **Product:**\n  > {_IDEA}\n")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    edges = "e => [getComputedStyle(e).borderLeftColor, getComputedStyle(e).borderTopColor]"
    area, _ = plate.evaluate(edges)
    plate.locator("[data-lane]").click()
    assert plate.evaluate(edges) == [area, _hazard(page)]
    assert area != _hazard(page)


def test_the_lane_and_an_empty_box_each_keep_plant_off(page, planning, db_path, serve):
    """F380's review: typing in the box doesn't bring Plant back while the lane is on, and
    turning the lane on or off doesn't bring a button back while the box is empty."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    lane, box = plate.locator("[data-lane]"), plate.locator("textarea")

    def enabled() -> list[bool]:
        """Ask, Build and Plant."""
        return [b.is_enabled() for b in plate.locator("[data-press]").all()]

    lane.click()
    plate.locator("[data-edit]").click()
    box.fill("My words.")
    assert enabled() == [True, True, False]
    box.fill(" ")
    assert enabled() == [False, False, False]
    lane.click()
    assert enabled() == [False, False, False]
    box.fill("My words.")
    assert enabled() == [True, True, True]


def test_a_lane_plant_on_its_way_still_says_so_after_a_reload(planning, db_path, serve):
    _sheet(db_path, "f28")
    _plant(db_path, {**_SENT, "ask": True, "build": True, "lane": True})
    review = _text(_review_section(_thread(serve(), "f28")))
    assert "On its way · fast lane · planted at the runner's next pick" in review


def test_the_lane_switch_off_leaves_the_plate_as_today(page, planning, db_path, serve):
    """F380 D8: with the switch off, the plate looks and sends exactly as today."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    # The switch is off by default.
    assert plate.locator("[data-lane]").get_attribute("aria-pressed") == "false"
    assert "lane-on" not in (plate.get_attribute("class") or "")
    # The buttons have their today classes.
    ask_btn = plate.get_by_role("button", name="Plant and ask the lead", exact=True)
    build_btn = plate.get_by_role("button", name="Plant and build", exact=True)
    assert "btn go" in (ask_btn.get_attribute("class") or "")
    assert "btn build" in (build_btn.get_attribute("class") or "")
    # Pressing Plant sends as today (no lane key).
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Plant", exact=True).click()
    assert page.locator("#idea-f28-1.on-its-way").is_visible()
    assert (
        page.locator("#idea-f28-1 .way").inner_text()
        == "On its way · planted at the runner's next pick"
    )
    assert _plants(db_path) == [{**_SENT, "ask": False}]


def test_pressing_build_fast_lane_sends_lane_true(page, planning, db_path, serve):
    """F380 D8: pressing Build · fast lane sends the value Plant and build sends plus lane: true."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    plate.locator("[data-lane]").click()
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Build · fast lane", exact=True).click()
    assert page.locator("#idea-f28-1.on-its-way").is_visible()
    assert _plants(db_path) == [{**_SENT, "ask": True, "build": True, "lane": True}]


def test_pressing_ask_fast_lane_sends_lane_true(page, planning, db_path, serve):
    """F380 D8: pressing Ask · fast lane sends Plant and ask the lead's value plus lane: true."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    plate.locator("[data-lane]").click()
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Ask · fast lane", exact=True).click()
    assert page.locator("#idea-f28-1.on-its-way").is_visible()
    assert _plants(db_path) == [{**_SENT, "ask": True, "lane": True}]


def test_edit_first_with_lane_sends_edited_words(page, planning, db_path, serve):
    """F380 D8: with Edit first open, the box's words are sent as today, plus lane: true."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    plate.locator("[data-lane]").click()
    page.click("#idea-f28-1 [data-edit]")
    page.locator("#idea-f28-1 textarea").fill("Changed words.\n\nMy own note.")
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Build · fast lane", exact=True).click()
    assert page.locator("#idea-f28-1.on-its-way").is_visible()
    words = "Changed words.\n\nMy own note."
    ways = {"ask": True, "build": True, "lane": True}
    assert _plants(db_path) == [{**_SENT, "text": words, "edited": True, **ways}]


def test_a_lane_plate_shows_fast_lane_in_the_on_its_way_line(page, planning, db_path, serve):
    """F380 D8: the plate's On its way line reads On its way · fast lane · planted at the
    runner's next pick after a lane press."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    plate.locator("[data-lane]").click()
    plate.get_by_role("button", name="Build · fast lane", exact=True).click()
    page.wait_for_selector("#idea-f28-1.on-its-way")
    assert plate.locator(".way").is_visible()
    assert (
        plate.locator(".way").inner_text()
        == "On its way · fast lane · planted at the runner's next pick"
    )


def test_on_a_phone_390px_the_plate_fits_and_the_switch_is_44px_tall(
    page, planning, db_path, serve
):
    """F380 D8: on a 390 px wide page the plate fits without sideways scrolling,
    the switch at least 44 px tall."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    page.set_viewport_size({"width": 390, "height": 800})
    plate = page.locator("#idea-f28-1")
    box = plate.bounding_box()
    assert box["width"] <= 390, "the plate fits within 390 px"
    switch = plate.locator("[data-lane]")
    switch_box = switch.bounding_box()
    assert switch_box["height"] >= 44, "the switch is at least 44 px tall"
    # The page should not have horizontal overflow.
    scroll_width = page.evaluate("document.documentElement.scrollWidth")
    assert scroll_width <= 390 + 1


def test_a_refused_plate_shows_the_lane_switch_and_buttons(planning, db_path, serve):
    """A refused plate (refused-and-planted) shows the Fast lane switch and its buttons."""
    _sheet(db_path, "f28")
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "no room")
    review = _review_section(_thread(serve(), "f28"))
    assert "data-lane" in review
    assert "Didn't go through" in _text(review)
    assert "Plant and ask the lead" in _text(review)
    assert "Plant and build" in _text(review)


def _said(html: str) -> list[str]:
    """The owner's messages on a thread, each one's markup, in the page's order."""
    return [
        m[0]
        for m in re.finditer(r'<article class="message"[^>]*>.*?</article>', html, re.S)
        if "You · " in m[0]
    ]


def _dashed_links(html: str) -> list[str]:
    """The links of the dashed (on its way) boxes in "Your answers wanted"."""
    return re.findall(
        r'<a href="([^"?]+)[^"]*"[^>]*class="[^"]*on-its-way-item', _groups(html).get("answers", "")
    )


# --- a card's fast lane lever is on its page under the board (F172 D8) --------------------


def _reserve_client(board_db: Path, tmp_path: Path) -> TestClient:
    """``board_db``, its checkout marking F23 (planted) and F20 (a seed); F24 and F25 are
    growing and unmarked, F1 is ripe."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from tests.factory_dashboard.conftest import mark_reserve

    mark_reserve(board_db, tmp_path / "repo", "f23-planted", "f20-duck-pond")
    app = create_app(board_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url=ORIGIN)


@pytest.mark.parametrize("thread", ["f23", "f24"])
def test_a_planted_card_s_thread_has_no_lever(board_db, tmp_path, thread):
    """F172 D8: the lever lives on the card's page under the board, not on its thread, even
    for F23 (marked) and F24 (unmarked), which have one there."""
    page = _thread(_reserve_client(board_db, tmp_path), thread)
    head = page.split('<header id="card"', 1)[1].split("</header>", 1)[0]
    assert 'role="switch"' not in head and "fast lane" not in head.lower()
    assert "reserve-bay" not in page and 'id="fast-lane"' not in page
    assert "Claude's reserve" not in page


def _doc(checkout: Path, key: str, body: str) -> None:
    cards = checkout / ".softfield" / "cards"
    cards.mkdir(parents=True, exist_ok=True)
    (cards / f"{key}.md").write_text(f"# Milestone {key}\n\n{body}", encoding="utf-8")


def test_a_seed_shows_its_whole_note_under_a_cut_title(planning, checkout, serve):
    """F90 D2: the title is cut, the doc's Notes shown whole, escaped, in #note."""
    note = "is the planning conversation efficient atm, " + "x" * 60 + " <b>end</b>?"
    assert len(note) > 100
    _doc(checkout, "f9", f"## Notes\n{note}\n\n## Why\nnot this\n")
    html = _thread(serve(), "f9")
    section = html.split('<section id="note"', 1)[1].split("</section>", 1)[0]
    assert "&lt;b&gt;end&lt;/b&gt;?" in section and "not this" not in section
    assert '<p class="said">' in section and "<details" not in section  # pre-line, in the CSS
    assert html.index('id="card"') < html.index('id="note"')


def test_a_card_with_a_thread_folds_the_note(planning, checkout, db_path, serve):
    _doc(checkout, "f7", "## Notes\nWhole note.\n")

    def lead_only(conn: sqlite3.Connection) -> None:
        f7 = metrics.planner_thread(conn, planning, "f7", NOW.isoformat())["id"]
        metrics.add_planner_message(conn, f7, "lead", _at(timedelta(minutes=5)), "Hello.")

    _write(db_path, lead_only)
    html = _thread(serve(), "f7")
    assert '<details id="note">' in html and "Your note" in html and "Whole note." in html
    assert '<section id="note"' not in html


def test_a_merged_note_shows_without_the_factorys_marks(planning, checkout, serve):
    """f90-F1: F15's page showed "### From F18: …" and a quoted line's escaping backslash."""
    merged = "When?\n\n### From F18: Arrows (merged by the owner on 2026-10-13)\n\\> as I said"
    _doc(checkout, "f9", f"## Notes\n{merged}\n\n## Why\nx\n")
    html = _thread(serve(), "f9")
    note = unescape(html.split('<section id="note"', 1)[1].split("</section>", 1)[0])
    assert "From F18: Arrows" in note and "\n> as I said" in note
    assert "###" not in note and "\\" not in note


@pytest.mark.parametrize("has_thread", [False, True])
def test_a_review_s_card_s_note_says_who_suggested_it(
    planning, checkout, db_path, serve, has_thread
):
    """F299 D4: folded or not, "F286's review suggested" and a link to that review."""
    _doc(
        checkout,
        "f7",
        "> **State:** idea · **Origin:** review · **From:** F286 · **Edited:** yes\n"
        "> Planted by the owner on 2026-11-25.\n\n## Notes\nWhole note.\n",
    )
    _doc(checkout, "f286-net-code", "x\n")

    def lead_only(conn: sqlite3.Connection) -> None:
        f7 = metrics.planner_thread(conn, planning, "f7", NOW.isoformat())["id"]
        metrics.add_planner_message(conn, f7, "lead", _at(timedelta(minutes=5)), "Hello.")

    if has_thread:
        _write(db_path, lead_only)
    html = unescape(_thread(serve(), "f7"))
    note = html.split('id="note"', 1)[1].split("</details>" if has_thread else "</section>")[0]
    assert "F286's review suggested" in note and "Your note" not in note
    assert "you planted it on 25 Nov, edited by you" in note
    assert re.search(r'href="/milestones/f286-net-code[^"]*#review"', note)


def test_no_notes_none_or_the_general_thread_show_no_note(planning, checkout, serve):
    client = serve()
    _doc(checkout, "f9", "## Why\nNo notes here.\n")
    _doc(checkout, "f6", "## Notes\n(none)\n\n## Why\nx\n")
    _doc(checkout, "general", "## Notes\nNot a card.\n")
    for thread in ("f9", "f6", "general"):
        assert 'id="note"' not in _thread(client, thread)


def test_a_repo_that_is_not_a_folder_shows_no_note(planning, db_path, serve):
    _write(db_path, lambda conn: metrics.upsert_project(conn, PROJECT, repo="https://x/y.git"))
    assert 'id="note"' not in _thread(serve(), "f9")


def test_the_dock_is_compact_on_a_phone(page, planning, db_path, serve, checkout):
    """At 390 × 844 the count leaves the bar; the dock is at most 72 px tall and holds the
    button and the closed Reject… fold on one row, the fold to the right of the button;
    opened, the fold may grow the dock. On a wide screen the count still shows."""
    _f6_mockup_review(db_path, planning, checkout)
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/mockup")
    assert not page.locator("#review-count").is_visible()
    dock = page.locator(".proposal-page .dock")
    height = dock.evaluate("e => e.offsetHeight")
    assert height <= 72, height
    assert not page.locator(".dock > h2").is_visible()
    assert not page.locator("#review-status").is_visible()
    approve = page.locator("#approve-plan").bounding_box()
    fold = page.locator("#reject > summary").bounding_box()
    dock_box = dock.bounding_box()
    assert approve and dock_box
    assert approve["y"] >= dock_box["y"]
    assert approve["y"] + approve["height"] <= dock_box["y"] + height
    assert fold and dock_box
    assert fold["y"] >= dock_box["y"]
    assert fold["y"] + fold["height"] <= dock_box["y"] + height
    assert approve["x"] < fold["x"]
    # the button at the left, the fold at the right edge, as in F188's mock-up
    assert fold["x"] > dock_box["x"] + dock_box["width"] / 2
    # this page is shorter than the screen, so the dock sits in the flow: Send at the bottom on a
    # long page is test_on_a_phone_one_point_shows_at_a_time's check
    assert approve["y"] + approve["height"] <= PHONE["height"]
    page.locator("#reject > summary").click()
    assert page.locator("#reject-button").is_visible()
    # on a wide screen the count still shows
    page.set_viewport_size(DISPLAY)
    assert page.locator("#review-count").is_visible()


def test_a_comment_writes_send_one_change_back_with_no_count(page, planning, db_path, serve):
    """With a comment written at 390 px the bar shows "Send 1 change back" and still no
    count; on a wide screen the count shows the comment (F188 D2)."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/adr-20")
    page.click(".key-point:visible .change-btn")
    page.fill('textarea.comment[data-point="1"]', "This needs work.")
    assert page.locator("#send-back").inner_text().lower() == "send 1 change back"
    assert not page.locator("#review-count").is_visible()
    page.set_viewport_size(DISPLAY)
    assert page.locator("#review-count").inner_text().lower().endswith("· 1 to change")


def test_the_review_status_shows_after_sending_on_a_phone(page, planning, db_path, serve, checkout):
    """After sending, the request's answer shows in the dock at 390 px."""
    _f6_mockup_review(db_path, planning, checkout)
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/mockup")
    page.click("#approve-plan")
    page.wait_for_selector("#review-status >> text=Asked")
    status = page.locator("#review-status")
    assert status.is_visible()
    assert "Asked" in status.inner_text()


def test_next_walks_a_cards_conversation_and_proposals_then_the_next_card(planning, db_path, serve):
    """F210 D2: F30's reply lists a plan then a mock-up; its box is the desk's second, after
    M4's sign-off. From its thread Next is the mock-up, then the plan (D8's order), then the
    general thread, each step naming where it goes inside the card; every page of the box says
    "2 of 4", boxes counted. A page already settled leads to the first one left."""
    _write(db_path, lambda conn: _review(conn, planning, "f30", _REVIEW_PLAN, _REVIEW_MOCKUP))
    client = serve()
    thread = _trail(_thread(client, "f30"))
    assert (thread["previous"], thread["previous_label"]) == ("/planning/m4", "‹ Previous")
    assert thread["next"] == "/planning/f30/proposals/mockup"
    assert thread["next_label"] == "Next: mock-up ›"
    mockup = _trail(_review_page(client, "/planning/f30/proposals/mockup"))
    assert (mockup["previous"], mockup["previous_label"]) == ("/planning/f30", "‹ Conversation")
    assert (mockup["next"], mockup["next_label"]) == (
        "/planning/f30/proposals/plan",
        "Next: plan ›",
    )
    plan = _trail(_review_page(client, "/planning/f30/proposals/plan"))
    assert plan["previous_label"] == "‹ Mock-up"
    assert (plan["next"], plan["next_label"]) == ("/planning/general", "Next ›")
    for trail in (thread, mockup, plan):
        assert "2 of 4 waiting for you" in trail["words"]
    settled = _trail(_review_page(client, "/planning/f6/proposals/old"))
    assert settled["next"] == "/planning/m4" and "previous" not in settled
    assert "4 waiting for you" in settled["words"] and " of " not in settled["words"]


def test_a_card_title_shows_its_status_and_not_its_area(planning, db_path, serve):
    """The thread page's stamp shows the milestone's status, never its area (f133-03)."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    # f6 has no status set; give it one so the stamp renders
    _write(
        db_path,
        lambda conn: metrics.upsert_milestone(conn, planning, "f6-planning-room", status="done"),
    )
    html = _thread(serve(), "f6")
    header = html.split('<header id="card"', 1)[1].split("</header>")[0]
    stamp_match = re.search(r'<span class="stamp">([^<]*)</span>', header)
    assert stamp_match, "no stamp in the thread page header"
    stamp_text = stamp_match[1]
    assert "factory" not in stamp_text.lower()
    assert "product" not in stamp_text.lower()


# --- F267: the note box while the lead writes (D1) -------------------------------------------

_NOTE_LABEL = "Add a note · the lead reads it after this reply"
_NOTE_ASIDE = "Every note sent before the lead starts again goes in one reply."


def _form(html: str) -> str:
    """The thread's message box, from its opening tag to ``</form>``."""
    return '<form id="reply"' + html.split('<form id="reply"', 1)[1].split("</form>", 1)[0]


def _words(form: str) -> str:
    """A form's words, after its opening tag (whose ``hx-vals`` script holds a ``>``)."""
    return _text(form.split("}'>", 1)[1])


def _note_box(html: str) -> str:
    """The box while the lead owes a reply (F267 D1): the plate, its label, Add note and the
    aside, and no Send nor point count; returns the form."""
    form = _form(html)
    assert form.startswith('<form id="reply" class="dock plated"')
    plate = re.search(r'<div class="plate">(.*?)</div>', form, re.S)
    assert plate and plate[1] == "<i></i><b>Add a note</b><span>after this reply</span>"
    # the hint is in the form too
    assert _words(form).endswith(f"Add note {_NOTE_ASIDE}")
    assert "Drop or paste a file here" in _words(form)
    return form


def _sent_line(html: str, words: str) -> str:
    """The "Sent · …" line of the waiting message saying ``words``."""
    [said] = [m for m in _said(html) if words in m and "data-waiting" in m]
    [line] = re.findall(r'<p class="aside">(Sent · [^<]*)</p>', said)
    return str(line)


def _card_section(html: str) -> str:
    """The thread's card header (#card) by its raw HTML."""
    found = re.search(r'<header id="card"[^>]*>(.*?)</header>', html, re.S)
    assert found, "no card header"
    return found.group(1)


def test_while_the_lead_writes_the_threads_reply_the_box_takes_notes(planning, db_path, serve):
    """F84's reply being written: its page has the note box under its plate, and its waiting
    message says the lead reads it after this reply, with Edit and Cancel it."""
    client = _line(serve, db_path, planning)
    html = _thread(client, "f84")
    assert '<p id="waiting" class="writing"' in html
    _note_box(html)
    assert _sent_line(html, "When?") == "Sent · the lead reads it after this reply"
    [said] = [m for m in _said(html) if "When?" in m]
    assert "Edit" in _text(said) and "Cancel it" in _text(said)
    assert "Comment…" not in html


def test_a_thread_in_line_has_the_note_box_and_its_message_waits_for_the_runner(
    planning, db_path, serve
):
    """F85 waits behind F84's reply: a reply is owed, so the note box shows, but the lead isn't
    writing F85's, so its message still waits for the runner's next pick."""
    client = _line(serve, db_path, planning)
    html = _thread(client, "f85")
    assert '<p id="waiting"' in html and '<p id="waiting" class="writing"' not in html
    _note_box(html)
    assert _sent_line(html, "When?") == "Sent · the runner picks it up at its next pick"


def test_with_nothing_waiting_the_box_reads_as_today(planning, db_path, serve):
    """No reply owed on f6: Send, today's words, the points' count and their Comment… boxes."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    html = _thread(serve(), "f6")
    form = _form(html)
    assert form.startswith('<form id="reply" class="dock"') and "plated" not in form
    assert 'class="plate"' not in form
    # the hint is in the form too
    assert _words(form).endswith("Send Every point is agreed unless you comment on it.")
    assert "Drop or paste a file here" in _words(form)
    assert html.count("Comment…") == 7


def test_on_a_phone_the_note_box_is_drawn_as_a_plate(page, planning, db_path, serve):
    """At 390 px, while F84's reply is written: the plate's stripe is drawn, the box has the
    two corner ticks, and Add note is a 44 px tap."""
    page.set_viewport_size(PHONE)
    open_page(page, _line(serve, db_path, planning), "/planning/f84")
    stripe = page.locator("#reply .plate i")
    assert stripe.evaluate("e => getComputedStyle(e).backgroundImage").startswith(
        "repeating-linear-gradient"
    )
    ticks = page.locator("#reply").evaluate(
        "e => ['::before', '::after'].map(p => getComputedStyle(e, p).borderBottomWidth)"
    )
    assert ticks == ["2px", "2px"]
    button = page.locator('#reply button[type="submit"]')
    assert button.inner_text().strip().lower() == "add note"
    assert button.evaluate("e => e.offsetHeight") >= 44


# F333: starred threads on the thread head ----------------------------------------------------


def _star(db_path, project_id, card, value):
    """Store an open ``star`` request for a card."""
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "INSERT INTO owner_requests "
            "(project_id, kind, subject, value, created) "
            "VALUES (?, 'star', ?, ?, ?)",
            (project_id, card, value, NOW.isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


def test_the_thread_head_has_a_star_button(planning, serve):
    """A thread's head has a star button when the thread has messages."""
    html = _thread(serve(), "f6")
    assert 'class="star-btn"' in html


def test_the_star_button_shows_starred_when_the_thread_is_starred(planning, db_path, serve):
    """The star button shows "★ Starred" when the thread is starred."""
    conn = metrics.open_db(db_path)
    try:
        conn.execute("UPDATE planner_threads SET starred = ? WHERE card = 'f6'", (NOW.isoformat(),))
        conn.commit()
    finally:
        conn.close()
    html = _thread(serve(), "f6")
    assert 'aria-pressed="true"' in html
    assert "★ Starred</button>" in html


def test_the_star_button_shows_unstarred_when_the_thread_is_not_starred(planning, serve):
    """The star button shows "☆ Star" when the thread is not starred."""
    html = _thread(serve(), "f6")
    # The button should have aria-pressed="false" when not starred
    assert 'aria-pressed="false"' in html or "☆ Star" in html


def test_an_open_star_request_shows_dashed_on_the_thread(planning, db_path, serve, page):
    """An open ``star`` request shows the thread's star button dashed."""
    before = _thread(serve(), "f6")
    assert 'class="star-btn"' in before and "☆ Star</button>" in before
    _star(db_path, planning, "f6", "on")
    html = _thread(serve(), "f6")
    assert 'class="star-btn asked"' in html
    assert 'aria-pressed="true"' in html
    assert "★ Starred</button>" in html
    assert "☆ Star</button>" not in html


def test_an_open_star_off_overrides_a_stored_star_on_the_thread(planning, db_path, serve, page):
    """F333-03: an open ``off`` star request overrides a stored star on the thread page."""
    # Store a star for f6
    conn = metrics.open_db(db_path)
    try:
        conn.execute("UPDATE planner_threads SET starred = ? WHERE card = 'f6'", (NOW.isoformat(),))
        conn.commit()
    finally:
        conn.close()
    html = _thread(serve(), "f6")
    assert "★ Starred</button>" in html
    # Now add an open ``off`` star request
    _star(db_path, planning, "f6", "off")
    html = _thread(serve(), "f6")
    assert 'class="star-btn asked"' in html
    assert 'aria-pressed="false"' in html
    assert "☆ Star</button>" in html


def test_newest_open_star_request_wins_on_the_thread(planning, db_path, serve, page):
    """F333-03: the newest open ``star`` request wins over older requests on the thread page."""

    # Rows are inserted newest first, so the row ids run against the timestamps: only
    # ``created`` can tell which request is the newest.
    def ask(value: str, created: Any) -> None:
        conn = metrics.open_db(db_path)
        try:
            conn.execute(
                "INSERT INTO owner_requests "
                "(project_id, kind, subject, value, created) "
                "VALUES (?, 'star', ?, ?, ?)",
                (planning, "f6", value, created.isoformat()),
            )
            conn.commit()
        finally:
            conn.close()

    # Stored: not starred. The newest request (``on``, inserted first, lowest id) wins over the
    # older ``off`` (inserted last, highest id).
    ask("on", NOW)
    ask("off", NOW - timedelta(hours=1))
    html = _thread(serve(), "f6")
    assert 'aria-pressed="true"' in html
    assert "★ Starred</button>" in html
    assert 'class="star-btn asked"' in html
    # The reverse: a newer ``off`` over an older ``on`` with the higher id.
    conn = metrics.open_db(db_path)
    try:
        conn.execute("DELETE FROM owner_requests WHERE kind = 'star'")
        conn.commit()
    finally:
        conn.close()
    ask("off", NOW)
    ask("on", NOW - timedelta(hours=1))
    html = _thread(serve(), "f6")
    assert 'aria-pressed="false"' in html
    assert "☆ Star</button>" in html
    assert 'class="star-btn asked"' in html


def test_a_thread_of_a_project_the_factory_does_not_know_still_answers(planning, serve):
    """The desk shows such a project empty; its thread page does too, with nothing starred."""
    answer = serve().get("/planning/f6", params={"project": "nowhere"})
    assert answer.status_code == 200
    assert "★ Starred</button>" not in answer.text


# --- a pressed button shows it is sending (F98 D1) ----------------------------------------------


def test_a_pressed_remove_says_removing_and_comes_back_without_an_answer(
    page, planning, db_path, serve
):
    open_page(page, serve(), "/planning/f9")
    page.click("#remove-seed summary")
    held: list[Any] = []
    page.route("**/requests", lambda route: held.append(route))
    press_and_hold(page, "#drop-seed", held)
    remove = page.locator("#drop-seed")
    assert remove.text_content() == "Removing…"
    assert "sending" in (remove.get_attribute("class") or "")
    assert remove.is_disabled()
    held[0].abort()
    page.wait_for_selector("#drop-status.send-fail")
    assert remove.text_content() == "Remove" and remove.is_enabled()
    # no text box, so no note to keep
    assert page.inner_text("#drop-status") == "Didn't hear back from the factory: press again."
    # the next press clears the failure words
    press_and_hold(page, "#drop-seed", held)
    assert page.inner_text("#drop-status") == "Sending to the factory…"
    held[1].fallback()
    page.wait_for_selector("#drop-status >> text=Asked")
    assert page.locator("#drop-status.send-fail, #drop-status.send-way").count() == 0


def test_a_saved_edit_says_saving_and_an_archive_stays_as_it_was(page, planning, db_path, serve):
    """Save sits outside its form; Archive's page takes its button away itself (F98 D1)."""
    said = _finished(db_path, planning, "plan_message", "f6", MESSAGE, None)
    open_page(page, serve(), "/planning/f6")
    held: list[Any] = []
    page.route("**/requests", lambda route: held.append(route))
    page.click(f"#edit-{said}")
    press_and_hold(page, f"#save-{said}", held)
    save = page.locator(f"#save-{said}")
    assert save.text_content() == "Saving…" and save.is_disabled()
    assert page.locator(f'#editor-{said} textarea[name="text"]').evaluate("e => e.readOnly")
    press_and_hold(page, "#archive-button", held)
    assert page.locator("#archive-button").count() == 0
    assert page.locator(".sending").count() == 1  # Save's alone


# --- split a merge back out (F311 D3, D4) -------------------------------------------------------

_SPLIT = "Not a repeat: split it back"
_SPLITTING = "Splitting back at the runner's next pick"


def _merged_away(checkout, db_path, project_id) -> None:
    """F107 merged into F95 (no F107 doc on main), F107's thread holding the lead's points."""
    cards = checkout / ".softfield" / "cards"
    cards.mkdir(parents=True, exist_ok=True)
    doc = planner.merged_card(
        "# Milestone F95: Plans get merged\n\n## Notes\n",
        "notes",
        "From F107: When plans get merged (merged by the lead on 2026-10-13)",
    )
    (cards / "f95-plans-get-merged.md").write_text(doc)

    def seed(conn: sqlite3.Connection) -> None:
        metrics.upsert_milestone(conn, project_id, "f95-plans-get-merged", title="Plans get merged")
        f107 = metrics.planner_thread(conn, project_id, "f107", _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(
            conn, f107, "lead", _at(timedelta(minutes=30)), "A repeat.", points=_SEVEN_POINTS
        )

    _write(db_path, seed)


def _split_asked(db_path, project_id) -> list[tuple[str, str, str | None]]:
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute(
            "SELECT kind, subject, value FROM owner_requests WHERE project_id = ?", (project_id,)
        )
        return [(r["kind"], r["subject"], r["value"]) for r in rows]
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("thread", "where", "aside"),
    [
        ("f107", ".merged-on-card", "Brings F107 back as its own card, at the runner's next pick"),
        ("f95", "#card", None),
    ],
)
def test_split_it_back_posts_the_merged_cards_key_and_says_so_at_once(
    page, planning, db_path, serve, checkout, thread, where, aside
):
    """Both pages of a merge have the button; pressed, the dashed pill takes its place before
    any answer, and after a reload, while the request waits, the pill still shows."""
    _merged_away(checkout, db_path, planning)
    open_page(page, serve(), f"/planning/{thread}")
    button = page.locator(f"{where} button.split-back")
    assert button.text_content().strip() == _SPLIT
    assert "btn plain" in button.get_attribute("class")
    said = page.locator(where).text_content()
    assert (aside in said) if aside else ("Brings F107 back" not in said)
    held: list[Any] = []
    page.route("**/requests", lambda route: held.append(route))
    press_and_hold(page, f"{where} button.split-back", held)
    pill = page.locator(f"{where} .pill.asked")
    assert pill.text_content() == _SPLITTING
    assert pill.evaluate("e => getComputedStyle(e).borderTopStyle") == "dashed"
    assert page.locator("button.split-back").count() == 0
    with page.expect_response("**/requests"):
        held[0].fallback()
    assert _split_asked(db_path, planning) == [("split", "f107", "f95")]
    page.reload()
    assert page.locator(f"{where} .pill.asked").text_content() == _SPLITTING
    assert page.locator("button.split-back").count() == 0


def test_a_key_merged_twice_names_each_merge_and_one_planted_again_has_no_button(
    planning, db_path, serve, checkout
):
    """As F107 (merged into F73 and F95 on one day) and F65 (merged into F62, then planted
    again) are on main: each button names its own merge, and a card on main has none."""
    _merged_away(checkout, db_path, planning)
    cards = checkout / ".softfield" / "cards"
    source = "From F107: Set aside (merged by the lead on 2026-10-13)"
    doc = planner.merged_card("# Milestone F73: Park it\n\n## Notes\n", "notes", source)
    (cards / "f73-park-it.md").write_text(doc)
    client = serve()
    html = _thread(client, "f107")
    assert html.count("split-back") == 2
    for kept in ("f73", "f95"):
        asked = f'"subject": "f107", "value": "{kept}"'
        assert asked in html and asked in _thread(client, kept)
    (cards / "f107-again.md").write_text("# Milestone F107: Again\n\n## Notes\nx\n")
    for thread in ("f73", "f95", "f107"):
        assert "split-back" not in _thread(client, thread)


def test_a_hint_has_no_corner_ticks(page, planning, db_path, serve, checkout):
    """F159's plate for a set-aside ticket drew its ticks on every muted hint."""
    _merged_away(checkout, db_path, planning)
    open_page(page, serve(), "/planning/f107")
    hint = page.locator(".split-plate .aside")
    assert hint.evaluate("e => getComputedStyle(e, '::before').content") == "none"


@pytest.mark.parametrize("size", [PHONE, DISPLAY])
def test_split_it_back_is_a_tap_that_fits_the_screen(
    page, planning, db_path, serve, checkout, size
):
    _merged_away(checkout, db_path, planning)
    page.set_viewport_size(size)
    client = serve()
    for thread in ("f107", "f95"):
        open_page(page, client, f"/planning/{thread}")
        button = page.locator("button.split-back")
        assert button.evaluate("e => e.offsetHeight") >= 44
        assert button.evaluate("e => getComputedStyle(e).borderTopColor") == _hazard(page)
        assert layout_problems(page) == []


def test_a_merged_away_page_has_no_comment_boxes(planning, db_path, serve, checkout):
    """There is no Send box to send a comment with; the kept card's page keeps its own."""
    _merged_away(checkout, db_path, planning)
    client = serve()
    html = _thread(client, "f107")
    assert 'data-point="1"' in html
    assert "Comment…" not in html and 'class="comment"' not in html


def test_a_waiting_split_puts_its_desk_item_on_its_way(planning, db_path):
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, "split", "f107", None, NOW.isoformat()),
    )
    item = DeskItem("answers", "Plans", "waits for you", "/planning/f107")
    conn = metrics.open_db(db_path)
    try:
        [found] = _acted_on(conn, planning, [item])
    finally:
        conn.close()
    assert (found.words, found.on_its_way) == ("splitting back at the runner's next pick", True)


def test_a_merge_the_lead_applied_says_where_to_split_it_back(planning, db_path, serve):
    merge = {**_REVIEW_MERGE, "applied": True}
    _write(db_path, lambda conn: _review(conn, planning, "f9", merge))
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    said = (
        "Done: the lead merged them. Not a repeat? Split it back from either card's page,"
        " until work starts on the kept card."
    )
    assert said in unescape(html)


# --- no split once work started (F311 D7, D8) ----------------------------------------------------


def _merges(checkout, db_path, project_id, kept: dict[str, list[str]]) -> None:
    """Each kept card's doc on main with its merged cards, and its milestone."""
    cards = checkout / ".softfield" / "cards"
    cards.mkdir(parents=True, exist_ok=True)
    for key, sources in kept.items():
        doc = f"# Milestone {key.upper()}: Plans get merged\n\n## Notes\n"
        for source in sources:
            heading = (
                f"From {source.upper()}: When plans get merged into the one that was there"
                " before them (merged by the lead on 2026-10-13)"
            )
            doc = planner.merged_card(doc, "notes", heading)
        (cards / f"{key}-card.md").write_text(doc)

    def seed(conn: sqlite3.Connection) -> None:
        for key in kept:
            metrics.upsert_milestone(conn, project_id, f"{key}-card", title="Plans get merged")
        metrics.planner_thread(conn, project_id, "f107", _at(timedelta(hours=5)))

    _write(db_path, seed)


def _work(
    db_path,
    project_id,
    key: str,
    state: str | None = "running",
    status: str | None = None,
    removed: bool = False,
) -> None:
    """A second milestone row of the kept card (a replan), with one ticket in ``state``."""

    def seed(conn: sqlite3.Connection) -> None:
        mid = metrics.upsert_milestone(conn, project_id, f"{key}-replanned", status=status)
        if state:
            metrics.upsert_ticket(
                conn,
                project_id,
                f"{key}-01",
                milestone_id=mid,
                kind="developer",
                state=state,
                difficulty=3,
                title="A ticket.",
            )
        if removed:
            conn.execute("UPDATE milestones SET state = ? WHERE id = ?", (metrics.REMOVED, mid))

    _write(db_path, seed)


@pytest.mark.parametrize(
    ("state", "status"),
    [("running", None), ("done", None), ("escalated", None), ("blocked", None), (None, "done")],
)
def test_a_started_card_has_no_split_button_on_either_page(
    planning, db_path, serve, checkout, state, status
):
    _merges(checkout, db_path, planning, {"f95": ["f107"]})
    _work(db_path, planning, "f95", state=state, status=status)
    client = serve()
    kept, away = _thread(client, "f95"), _thread(client, "f107")
    assert "split-back" not in kept
    assert "split-back" not in away
    assert 'href="/planning/f107?' in kept
    assert 'href="/planning/f95?' in away
    assert '<details class="merges"' not in kept  # one merge: no fold


@pytest.mark.parametrize(
    ("state", "status", "removed"),
    [
        ("ready", None, False),
        ("later", None, False),
        (None, None, False),
        ("running", None, True),
        (None, "done", True),
    ],
)
def test_a_card_not_started_keeps_the_button_on_both_pages(
    planning, db_path, serve, checkout, state, status, removed
):
    _merges(checkout, db_path, planning, {"f95": ["f107", "f73"]})
    _work(db_path, planning, "f95", state=state, status=status, removed=removed)
    client = serve()
    kept = _thread(client, "f95")
    assert kept.count("btn plain split-back") == 2
    assert '<details class="merges"' not in kept
    assert "btn plain split-back" in _thread(client, "f107")


@pytest.mark.parametrize(
    ("state", "command", "started"),
    [("ready", "run", True), ("ready", "bench", False), ("later", "run", False)],
)
def test_a_ticket_back_in_line_after_an_attempt_has_started(
    planning, db_path, serve, checkout, state, command, started
):
    """As f311-04 was, skipped three times: the board calls its card started, so this does too.
    A bench replay is no work on the card, and a set-aside ticket doesn't count."""
    _merges(checkout, db_path, planning, {"f95": ["f107", "f73"]})
    _work(db_path, planning, "f95", state=state)

    def attempt(conn: sqlite3.Connection) -> None:
        [(ticket, mid)] = conn.execute(
            "SELECT id, milestone_id FROM tickets WHERE ticket = 'f95-01'"
        ).fetchall()
        run = metrics.upsert_run(conn, planning, "attempt", command=command)
        _job(conn, run, mid, ticket, "developer", LOCAL, 1, "failed")

    _write(db_path, attempt)
    client = serve()
    kept, away = _thread(client, "f95"), _thread(client, "f107")
    assert ('<details class="merges"' in kept) is started
    for html in (kept, away):
        assert ("btn plain split-back" not in html) is started


def test_merged_into_two_keeps_the_button_of_the_card_not_started(
    planning, db_path, serve, checkout
):
    _merges(checkout, db_path, planning, {"f95": ["f107"], "f73": ["f107"]})
    _work(db_path, planning, "f95")
    html = _thread(serve(), "f107")
    assert html.count("btn plain split-back") == 1
    assert '"subject": "f107", "value": "f73"' in html


def test_a_split_asked_for_opens_the_fold_and_shows_on_both_pages(
    planning, db_path, serve, checkout
):
    _merges(checkout, db_path, planning, {"f95": ["f107", "f73"]})
    _work(db_path, planning, "f95")
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, "split", "f107", "f95", NOW.isoformat()),
    )
    client = serve()
    kept, away = _thread(client, "f95"), _thread(client, "f107")
    assert '<details class="merges" open>' in kept
    for html in (kept, away):
        assert 'class="pill asked splitting"' in html
        assert "btn plain split-back" not in html


@pytest.mark.parametrize("size", [PHONE, DISPLAY])
def test_six_merges_on_a_started_card_fold_into_one_line(
    page, planning, db_path, serve, checkout, size
):
    sources = ["f107", "f73", "f105", "f157", "f99", "f176"]
    _merges(checkout, db_path, planning, {"f95": sources})
    _work(db_path, planning, "f95")
    page.set_viewport_size(size)
    open_page(page, serve(), "/planning/f95")
    fold = page.locator("details.merges")
    assert fold.get_attribute("open") is None
    assert fold.locator(".gist").text_content() == "6 cards"
    assert fold.evaluate("e => e.offsetHeight") < 60
    assert layout_problems(page) == []
    fold.locator("summary").click()
    links = fold.locator("a.merged-here")
    assert links.count() == 6
    assert links.first.is_visible()
    said = links.first.text_content()
    assert "When plans get merged" in said and "2026-10-13" in said
    assert page.locator("button.split-back").count() == 0
    assert layout_problems(page) == []


def test_one_get_builds_one_desk(planning, serve, monkeypatch):
    """F324 D8: one GET of /planning/<card> builds one desk: the page passes its
    planning_count to render, so top_bar builds no second desk."""
    from factory_dashboard.planning import desk as desk_func

    desk_calls: list[int] = []

    def counting_desk(*args: Any, **kwargs: Any) -> Any:
        desk_calls.append(1)
        return desk_func(*args, **kwargs)

    monkeypatch.setattr("factory_dashboard.thread.desk", counting_desk)
    monkeypatch.setattr("factory_dashboard.planning.desk", counting_desk)  # top_bar's

    assert serve().get("/planning/f1").status_code == 200
    assert len(desk_calls) == 1


# --- tap an answer on a question (F459 D3, D4, D5, f459-03) -------------------------------------

_LOGS = [
    {"label": "Leave Logs closed", "text": "Run moves nothing."},
    {"label": 'Open "Logs" <now>', "text": "You see the build at once."},
]
_ASKING: list[dict[str, Any]] = [
    {"n": 1, "title": "Run", "answer": "It runs.", "action": "Nothing", "outcome": "info"},
    {
        "n": 2,
        "title": "Which computer?",
        "answer": "I can't tell from here.",
        "action": "Tell me here.",
        "outcome": "question",
    },
    {"n": 3, "title": "Stop", "answer": "It stops.", "action": "Nothing", "outcome": "info"},
    {
        "n": 4,
        "title": "Should Run open the Logs box?",
        "answer": "On a phone the line is cut.",
        "action": "A small ticket either way.",
        "outcome": "question",
        "options": _LOGS,
        "pick": 0,
    },
]
_OTHER_LABEL = 'Chose: Open "Logs" <now>'
_Q = 'li[data-point="4"]'
_FOLLOWS = "A question you leave follows the lead's pick."


def _asking(conn: sqlite3.Connection, project_id: int, ago: int = 30) -> None:
    """On f6's thread, the lead's reply ``ago`` minutes old: two points, an open question and
    one with options."""
    f6 = metrics.planner_thread(conn, project_id, "f6", _at(timedelta(hours=5)))["id"]
    metrics.add_planner_message(
        conn, f6, "lead", _at(timedelta(minutes=ago)), "My answers.", points=_ASKING
    )


def _asking_page(page, planning, db_path, serve, size: dict[str, int] = DISPLAY) -> None:
    _write(db_path, lambda conn: _asking(conn, planning))
    page.set_viewport_size(size)
    open_page(page, serve(), "/planning/f6")


def _taps(page) -> list[str | None]:
    options = page.locator(f"{_Q} .choice-option").all()
    return [o.get_attribute("aria-pressed") for o in options]


def _tap(page, n: int) -> None:
    page.locator(f"{_Q} .choice-option").nth(n).click()


def _words_box(page):
    """The point's words box, its Comment… fold opened."""
    fold = page.locator(f"{_Q} details.comment-box")
    if fold.get_attribute("open") is None:
        fold.locator("summary").click()
    return page.locator(f"{_Q} textarea.choice-words")


def _counted(page) -> str:
    return str(page.locator("#progress").text_content())


def test_a_question_with_options_shows_them_with_nothing_pressed(page, planning, db_path, serve):
    """The tag, both options with the lead's pick marked, none pressed, Comment… under them;
    the open question without options is as today."""
    _asking_page(page, planning, db_path, serve)
    point = page.locator(_Q)
    assert point.locator(".tag").text_content() == "Your choice"
    assert point.locator(".tag").is_visible()
    assert _taps(page) == ["false", "false"]
    pick = point.locator(".choice-option").first.locator(".leads-pick")
    assert pick.text_content() == "Lead's pick"
    assert point.locator(".leads-pick").count() == 1
    options = point.locator(".choice-options").bounding_box()
    fold = point.locator("details.comment-box").bounding_box()
    assert options["y"] + options["height"] <= fold["y"]
    assert point.evaluate("e => getComputedStyle(e).borderLeftWidth") == "6px"
    assert _counted(page) == "4 points · 0 of 1 answered · 0 comments"
    assert _FOLLOWS in page.locator("#reply-status").text_content()
    plain = page.locator('li[data-point="2"]')
    assert plain.locator(".tag, .choice-option, .choice-words").count() == 0
    assert plain.locator("textarea.comment").count() == 1
    assert plain.evaluate("e => getComputedStyle(e).borderLeftWidth") == "1px"


def test_a_reply_without_options_counts_as_before(planning, db_path, serve):
    _write(db_path, lambda conn: _seven_points(conn, planning))
    html = _thread(serve(), "f6")
    assert ">7 points · 0 comments</span>" in html
    assert "follows the lead" not in html and "choice-option" not in html


def test_a_tap_presses_one_option_and_a_second_takes_it_back(page, planning, db_path, serve):
    _asking_page(page, planning, db_path, serve)
    _tap(page, 0)  # the lead's pick is an answer like any other
    assert _taps(page) == ["true", "false"]
    assert _counted(page) == "4 points · 1 of 1 answered · 0 comments"
    _tap(page, 1)
    assert _taps(page) == ["false", "true"]
    _tap(page, 1)
    assert _taps(page) == ["false", "false"]
    assert _counted(page) == "4 points · 0 of 1 answered · 0 comments"
    page.click('li[data-point="2"] summary')
    page.fill('li[data-point="2"] textarea.comment', "A laptop.")
    assert _counted(page) == "4 points · 0 of 1 answered · 1 comment"


@pytest.mark.parametrize(
    ("tap", "words", "comment"),
    [
        (True, "", _OTHER_LABEL),
        (True, "Only on a phone.", f"{_OTHER_LABEL}\nOnly on a phone."),
        (False, "Neither of them.", "Neither of them."),
    ],
    ids=["option", "option and words", "words"],
)
def test_send_posts_the_answer_as_the_points_comment(
    page, planning, db_path, serve, tap, words, comment
):
    """One ``plan_message``; the message shows at once, and Edit then Save keeps the answer."""
    _asking_page(page, planning, db_path, serve)
    if words:
        _words_box(page).fill(words)  # words typed before the tap follow it too
    if tap:
        _tap(page, 1)
    page.click('#reply button[type="submit"]')
    page.wait_for_selector("#reply.plated")
    [(kind, subject, value)] = _asked(db_path, planning)
    assert (kind, subject) == ("plan_message", "f6")
    assert json.loads(value) == {"text": "", "comments": {"4": comment}}
    sent = page.locator("#conversation .message[data-waiting] .comment-on")
    assert sent.inner_text() == f"On 4: {comment}"  # as drawn: the words on the next line
    assert _taps(page) == ["false", "false"]
    page.click('.waiting-message button:text("Edit")')
    page.fill('.waiting-message textarea[name="text"]', "And hurry.")
    page.click('.waiting-message button:text("Save")')
    page.wait_for_selector("#conversation >> text=changed · the runner picks it up")
    change = json.loads(_asked(db_path, planning)[-1][2])
    assert change == {"text": "And hurry.", "comments": {"4": comment}}
    assert sent.inner_text() == f"On 4: {comment}"


@pytest.mark.parametrize(
    ("tap", "words"),
    [(True, ""), (True, "Only on a phone."), (False, "Neither of them.")],
    ids=["option", "option and words", "words"],
)
def test_an_answer_comes_back_after_a_reload_and_a_redraw(
    page, planning, db_path, serve, tap, words
):
    _asking_page(page, planning, db_path, serve)
    if tap:
        _tap(page, 1)
    if words:
        _words_box(page).fill(words)

    def kept() -> None:
        assert _taps(page) == ["false", "true" if tap else "false"]
        assert page.locator(f"{_Q} textarea.choice-words").input_value() == words
        assert page.locator(f"{_Q} textarea.choice-words").is_visible() == bool(words)
        assert _counted(page) == "4 points · 1 of 1 answered · 0 comments"

    page.reload()
    kept()
    for _ in range(2):
        _redraw(page)
        kept()
    if tap:  # the redrawn options still work: a second tap takes the answer back
        _tap(page, 1)
        assert _taps(page) == ["false", "false"]


@pytest.mark.parametrize("why", ["older", "waiting"])
def test_options_are_switched_off_on_an_older_reply_and_while_one_is_coming(
    page, planning, db_path, serve, why
):
    _write(db_path, lambda conn: _asking(conn, planning))
    if why == "older":
        _write(db_path, lambda conn: _asking(conn, planning, ago=10))
    else:
        _write(
            db_path,
            lambda conn: metrics.queue_job(
                conn, planning, "planner", "f6#1", "a message", _at(timedelta(minutes=4))
            ),
        )
    open_page(page, serve(), "/planning/f6")
    scope = "#earlier " if why == "older" else "#conversation "
    if why == "older":
        page.click("#earlier > summary")
    options = page.locator(f"{scope}{_Q} .choice-option")
    assert options.count() == 2 and all(o.is_disabled() for o in options.all())
    assert page.locator(f"{scope}{_Q} details.comment-box").count() == 0
    assert page.locator(f"{scope}{_Q} textarea").count() == 0
    if why == "waiting":
        assert page.locator("#progress").count() == 0
        assert _FOLLOWS not in page.locator("#reply").text_content()


def test_on_a_phone_the_options_are_a_thumbs_target_and_mark_the_dot(
    page, planning, db_path, serve
):
    _asking_page(page, planning, db_path, serve, PHONE)
    following = page.locator(".deck-arrows button").nth(1)
    for _ in range(3):
        following.click()
    _tap(page, 1)
    assert "commented" in page.locator(".deck-dots span").nth(3).get_attribute("class")
    boxes = [o.bounding_box() for o in page.locator(f"{_Q} .choice-option").all()]
    assert all(b["height"] >= 44 and b["x"] + b["width"] <= PHONE["width"] for b in boxes)
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    page.evaluate("() => window.scrollTo(0, 0)")
    assert layout_problems(page) == []
