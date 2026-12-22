"""A thread's page (f6-07, f143-03): ``/planning/{thread}``, its messages and points, Send, the
archive row, Sign off, the proposals' standing, a waiting message's edit and cancel, no fast
lane lever and a seed's note. The helpers shared with the desk stay in ``test_planning``."""

import json
import re
import sqlite3
from datetime import timedelta
from html import unescape
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from factory_dashboard import milestones
from factory_dashboard.planning import reading_order
from runner import metrics
from tests.factory_dashboard.conftest import (
    NOW,
    OPUS,
    ORIGIN,
    POLL,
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
    _REVIEW_MERGE,
    _REVIEW_PLAN,
    _SEVEN_POINTS,
    ASKED,
    CAUGHT_UP,
    LOOK,
    MESSAGE,
    _archive,
    _asked_changes,
    _finished,
    _group,
    _groups,
    _lead_says,
    _line,
    _page,
    _points,
    _posts,
    _refused_items,
    _review,
    _review_page,
    _scroll,
    _scroll_on,
    _seven_points,
    _text,
    _thread,
    _trail,
    _values,
    _write,
)
from tests.factory_dashboard.test_proposal import (
    _REVIEW_MOCKUP,
    _f6_mockup_review,
    _hazard,
    _not_sent,
    _points_and_plan,
)
from tests.layout import DISPLAY, PHONE, layout_problems
from tests.runner.conftest import git

# The thread reads its page again with a plain fetch (thread.html): count them, called or not
_COUNT_READS = """() => {
    window.reads = 0;
    const read = window.fetch;
    window.fetch = (...args) => { window.reads += 1; return read(...args); };
}"""


def test_a_fixture_reply_with_7_points_shows_each_point(planning, db_path, serve):
    """The card's header, the messages in order, then each point's title, answer and action
    within that point, each with its Comment… box, and the progress line."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    html = _thread(serve(), "f6")
    assert "The planning room" in _text(html.split('<header id="card"', 1)[1].split("</header>")[0])
    text = _text(html)
    assert (
        text.index("Here's each point")
        < text.index("Earlier in this thread (3)")
        < text.index("Looks good.")
        < text.index("A first go.")
    )
    points = _points(html)
    assert list(points) == [str(p["n"]) for p in _SEVEN_POINTS]
    for p in _SEVEN_POINTS:
        point = points[str(p["n"])]
        assert f"{p['title']} {p['answer']} → {p['action']} Comment…" in point
    assert "7 points · 0 comments" in text


# F207 D4: a lead's text with points over 400 characters still folds under "Full reply"
_LONG = "The whole reasoning, at length. " + "Each point weighed against the code. " * 11
assert len(_LONG) > 400


def test_a_reply_with_points_opens_short_text_folds_long_and_one_without_shows_it(
    planning, db_path, serve
):
    """F207 D4 and F41 D2, D3, in the earlier messages as in the latest: a reply with points
    and short text shows it in an open In short plate above them; one with long text keeps it
    in a closed "Full reply"; a reply with no points (its block broken) shows its text open;
    one with points but no text has neither. The owner's never folds."""
    _write(db_path, lambda conn: _seven_points(conn, planning))  # its text is short

    def later(conn: sqlite3.Connection) -> None:
        f6 = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())["id"]
        metrics.add_planner_message(conn, f6, "owner", _at(timedelta(minutes=20)), "Why so?")
        metrics.add_planner_message(
            conn, f6, "lead", _at(timedelta(minutes=10)), "Sorry.\n\n(no json block.)"
        )
        metrics.add_planner_message(
            conn, f6, "lead", _at(timedelta(minutes=7)), _LONG, points=_SEVEN_POINTS[:2]
        )
        metrics.add_planner_message(
            conn, f6, "lead", _at(timedelta(minutes=5)), "", points=_SEVEN_POINTS[:1]
        )

    _write(db_path, later)
    html = _thread(serve(), "f6")
    earlier = html.split('<details id="earlier">', 1)[1]
    [plate] = re.findall(r'<div class="in-short">(.*?)</div>', html, re.S)
    assert _text(plate) == "In short Here's each point with my answer."
    assert plate in earlier
    with_plate = earlier.split('<div class="in-short">', 1)[1].split("</article>", 1)[0]
    assert 'class="deck"' in with_plate  # its points follow the plate, in the same message
    [fold] = re.findall(r'<details class="full-reply"[^>]*>(.*?)</details>', html, re.S)
    assert "open" not in html.split('<details class="full-reply"', 1)[1].split(">", 1)[0]
    assert _text(fold) == f"Full reply {_LONG.strip()}"
    assert fold in earlier
    folded = html.split('class="full-reply"', 1)[1].split("</article>", 1)[0]
    assert 'class="deck"' in folded  # its points follow the fold, in the same message
    assert "Sorry." not in fold + plate and "(no json block.)" in _text(html)
    assert "Why so?" not in fold + plate and "Why so?" in _text(html)
    assert '<p class="said"></p>' not in html


def test_a_lead_with_points_and_short_text_shows_an_in_short_plate(planning, db_path, serve):
    """F207 D4: the latest lead message with points and text of 400 characters shows that text,
    links and all, in an open plate labelled "In short" above its points, with no fold."""
    text = "See /planning/f42 first. " + "x" * 375
    assert len(text) == 400
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f6", _at(timedelta(hours=5)))["id"],
            "lead",
            _at(timedelta(minutes=5)),
            text,
            points=_SEVEN_POINTS[:1],
        ),
    )
    html = _thread(serve(), "f6")
    message = html.split('<article class="message lead-message">', 1)[1].split("</article>")[0]
    [plate] = re.findall(r'<div class="in-short">(.*?)</div>', message, re.S)
    assert _text(plate) == f"In short {text}"
    assert '<a href="/planning/f42?' in plate  # drawn with text_html: its links stay
    assert message.index('class="in-short"') < message.index('class="deck"')
    assert "full-reply" not in html


def test_a_lead_with_points_and_long_text_keeps_the_fold(planning, db_path, serve):
    """F207 D4: one with points and text of 401 characters keeps the closed "Full reply" fold
    and has no plate."""
    text = "y" * 401
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f6", _at(timedelta(hours=5)))["id"],
            "lead",
            _at(timedelta(minutes=5)),
            text,
            points=_SEVEN_POINTS[:1],
        ),
    )
    html = _thread(serve(), "f6")
    assert "in-short" not in html
    [fold] = re.findall(r'<details class="full-reply"[^>]*>(.*?)</details>', html, re.S)
    assert "open" not in html.split('<details class="full-reply"', 1)[1].split(">", 1)[0]
    assert _text(fold) == f"Full reply {text}"


def test_a_lead_with_points_but_no_text_has_neither_plate_nor_fold(planning, db_path, serve):
    """F207: one with points and no text has neither; the points show alone."""
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f6", _at(timedelta(hours=5)))["id"],
            "lead",
            _at(timedelta(minutes=5)),
            "",
            points=_SEVEN_POINTS[:1],
        ),
    )
    html = _thread(serve(), "f6")
    assert re.search(r'<div class="in-short">', html) is None
    assert re.search(r'<details class="full-reply"', html) is None
    assert '<p class="said"></p>' not in html


def test_a_lead_without_points_shows_text_as_before(planning, db_path, serve):
    """F207: one with no points shows its text as before, with no plate."""
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f6", _at(timedelta(hours=5)))["id"],
            "lead",
            _at(timedelta(minutes=5)),
            "Just a plain message with no points at all.",
        ),
    )
    html = _thread(serve(), "f6")
    assert re.search(r'<div class="in-short">', html) is None
    assert "Just a plain message with no points at all." in _text(html)


def test_the_in_short_plate_stays_in_place_on_a_phone(page, planning, db_path, serve):
    """F207: on a phone (390 px) the plate stays in place while ◀ ▶ step through the points."""
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f6", _at(timedelta(hours=5)))["id"],
            "lead",
            _at(timedelta(minutes=5)),
            "Short enough to show in the plate above the points.",
            points=_SEVEN_POINTS,
        ),
    )
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6")
    plate = page.locator(".in-short")
    said = "Short enough to show in the plate above the points."
    assert plate.inner_text().split() == f"IN SHORT {said}".split()
    # on the page, not the screen: a click scrolls the arrows into view (F248's strip in the
    # header pushes them under the fold), and the page moving is not the plate moving
    on_page = (
        "e => { const r = e.getBoundingClientRect();"
        " return [r.x, r.y + scrollY, r.width, r.height]; }"
    )
    before = plate.evaluate(on_page)
    assert before[0] >= 0 and before[0] + before[2] <= PHONE["width"]
    following = page.locator(".deck-arrows button").all()[1]
    following.click()
    assert _shown(page, "li.point") == ["2"]
    following.click()
    assert _shown(page, "li.point") == ["3"]
    assert plate.is_visible() and plate.evaluate(on_page) == before


def test_the_strip_shows_each_proposal_open_or_answered(planning, db_path, serve):
    """The latest listing's proposals, each linking to its review page; one the owner approved
    since is answered (D6) and drawn as waiting."""
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "approve_plan", "f6", None, _at(timedelta(minutes=30))
        ),
    )
    html = _thread(serve(), "f6")
    steps = [(link, words.split(" · ")[0], mark) for link, words, mark in _steps(html)]
    assert steps == [
        ("/planning/f6", "Conversation", "current"),
        ("/planning/f6/proposals/adr-20", "ADR open", ""),
        ("/planning/f6/proposals/plan", "Plan on its way", "waits"),
    ]


# --- one strip of steps (F210 D3, D8) ------------------------------------------------------------

_PLAN_2 = {**_REVIEW_PLAN, "key_points": [*_REVIEW_PLAN["key_points"]] * 2}
_STRIP_MOCKUP = {**_REVIEW_PLAN, "id": "mock", "kind": "mockup", "title": "The strip, drawn"}
_STRIP_ADR = {**_REVIEW_ADR, "id": "adr-9"}
_STRIP_MERGE = {**_REVIEW_MERGE, "id": "merge-f3"}


def _steps(html: str) -> list[tuple[str, str, str]]:
    """The strip's steps: (link, words, "current" or "waits" or "")."""
    nav = html.split('<nav id="card-steps"', 1)[1].split("</nav>", 1)[0]
    return [
        (
            link,
            _text(body),
            "current" if 'aria-current="page"' in attrs else "waits" if "waits" in attrs else "",
        )
        for link, attrs, body in re.findall(r'<a href="([^"?]+)[^"]*"([^>]*)>(.*?)</a>', nav, re.S)
    ]


def test_the_strip_reads_conversation_mock_up_plan_under_the_reply(planning, db_path, serve):
    """A reply listing a plan then a mock-up: in the card's header, under its title, a strip
    reads Conversation (current), Mock-up, Plan, each with its state and key points and
    linking to its page; nothing of the strip is left inside #conversation; the note stays
    under the strip."""
    _write(db_path, lambda conn: _review(conn, planning, "f85", _PLAN_2, _STRIP_MOCKUP))
    html = _thread(serve(), "f85")
    assert _steps(html) == [
        ("/planning/f85", "Conversation", "current"),
        ("/planning/f85/proposals/mock", "Mock-up open · 1 key point", ""),
        ("/planning/f85/proposals/plan", "Plan open · 2 key points", ""),
    ]
    header = html.split('<header id="card"', 1)[1].split("</header>", 1)[0]
    assert header.index("<h2>") < header.index('id="card-steps"') < header.index('id="steps-note"')
    assert 'id="card-steps"' not in html.split('<div id="conversation">', 1)[1]
    assert 'id="proposals"' not in html
    note = html.split('id="steps-note"', 1)[1].split("</p>", 1)[0]
    assert "Nothing becomes a ticket until you approve it." in note


def test_the_strip_reads_adr_mock_up_plan_merge_whatever_the_listing(planning, db_path, serve):
    """D8: a reply listing a plan, a merge, a mock-up and an ADR reads Conversation, ADR,
    Mock-up, Plan, Merge."""
    listed = (_REVIEW_PLAN, _STRIP_MERGE, _STRIP_MOCKUP, _STRIP_ADR)
    _write(db_path, lambda conn: _review(conn, planning, "f85", *listed))
    assert [words.split()[0] for _, words, _ in _steps(_thread(serve(), "f85"))] == [
        "Conversation",
        "ADR",
        "Mock-up",
        "Plan",
        "Merge",
    ]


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


def test_a_thread_with_no_proposals_has_no_strip(planning, db_path, serve):
    _lead_says(db_path, planning, "f85", "No proposal yet.")
    html = _thread(serve(), "f85")
    assert "No proposal yet." in _text(html)
    assert 'id="card-steps"' not in html and 'id="steps-note"' not in html


def test_on_a_phone_the_strip_comes_before_the_reply_box(page, planning, db_path, serve):
    """At 390 px the strip's top is above the lead's latest reply, each step at least
    44 px tall, nothing overflows."""
    _write(db_path, lambda conn: _review(conn, planning, "f85", _PLAN_2, _STRIP_MOCKUP))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f85")
    strip = page.locator("#card-steps").bounding_box()
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    lead = page.locator(".message.lead-message").bounding_box()
    assert strip and lead and strip["y"] + strip["height"] <= lead["y"]
    steps = page.locator("#card-steps a").all()
    assert len(steps) == 3
    for step in steps:
        box = step.bounding_box()
        assert box and box["height"] >= 44 and box["x"] + box["width"] <= PHONE["width"]
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]
    assert layout_problems(page) == []


def test_the_owners_message_dashes_the_open_steps_without_a_reload(page, planning, db_path, serve):
    """F100 in the strip: the owner sends a message, and the open proposals' steps say "being
    revised", dashed in hazard, on the same load."""
    _write(db_path, lambda conn: _review(conn, planning, "f85", _PLAN_2, _STRIP_MOCKUP))
    open_page(page, serve(), "/planning/f85")
    page.evaluate("() => { window.loadedOnce = true; }")
    assert page.locator("#card-steps a.waits").count() == 0
    page.fill('#reply textarea[name="text"]', "Why two?")
    page.click('#reply button[type="submit"]')
    page.locator("#card-steps a.waits").nth(1).wait_for()
    waits = page.locator("#card-steps a.waits").all()
    assert [w.inner_text().split("\n", 1)[1] for w in waits] == [
        "being revised · 1 key point",
        "being revised · 2 key points",
    ]
    hazard = page.evaluate(
        "() => { const p = document.createElement('p'); p.style.color = 'var(--hazard)';"
        " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; }"
    )
    for step in waits:
        border = step.evaluate(
            "e => [getComputedStyle(e).borderTopStyle, getComputedStyle(e).borderTopColor]"
        )
        assert border == ["dashed", hazard]
    assert page.evaluate("() => window.loadedOnce") is True


def test_a_first_proposal_brings_the_strip_into_the_header_through_the_poll(
    page, planning, db_path, serve
):
    """F248 D2: a thread with no proposal is open; the lead's reply listing a plan and a
    mock-up arrives through the 5 s poll, and the strip and its note show in the card's
    header, under the title, without a reload."""
    page.clock.install()
    open_page(page, serve(), "/planning/f85")
    page.evaluate("() => { window.loadedOnce = true; }")
    assert page.locator("#card-steps").count() == 0
    _write(db_path, lambda conn: _review(conn, planning, "f85", _PLAN_2, _STRIP_MOCKUP))
    page.clock.run_for(POLL)  # the thread's own 5 s read (a fetch, not htmx)
    page.locator("header#card #card-steps").wait_for()
    assert page.locator("#card-steps a").count() == 3
    assert page.locator("#conversation #card-steps").count() == 0
    order = page.evaluate(
        "() => Array.from(document.querySelectorAll('#card > h2, #card-steps, #steps-note'),"
        " e => e.id || e.tagName)"
    )
    assert order == ["H2", "card-steps", "steps-note"]
    assert page.evaluate("() => window.loadedOnce") is True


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


def test_an_open_plan_message_request_shows_sent_with_dashed_border(planning, db_path, serve):
    """An open plan_message request: the owner's message element has the text, \"On N: <comment>\"
    and \"Sent\", a dashed hazard border in its style, `#waiting` is present and `#reply` is
    the note box (F267)."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            planning,
            "plan_message",
            "f6",
            json.dumps(
                {
                    "text": "And the phone?",
                    "comments": {"2": "Inside, but say how it stops.", "4": 'Keep "general" too.'},
                }
            ),
            _at(timedelta(minutes=5)),
        ),
    )
    html = _thread(serve(), "f6")
    # find the owner's waiting message containing "And the phone?"
    msg_html = ""
    msg_style = ""
    for m in re.finditer(r'<article class="message"([^>]*)>(.*?)</article>', html, re.S):
        if "And the phone?" in m[2]:
            msg_html = m[2]
            msg_style = m[1]
            break
    assert msg_html, "no message with 'And the phone?' found"
    # text and comment reference
    assert "And the phone?" in _text(msg_html)
    assert "On 2:" in _text(msg_html) and "Inside, but say how it stops." in _text(msg_html)
    # "Sent" status
    assert "Sent" in _text(msg_html)
    # dashed hazard border (on the article via data-waiting attribute)
    assert "data-waiting" in msg_style
    # #waiting present, #reply the note box
    assert '<p id="waiting"' in html
    _note_box(html)


def test_a_waiting_messages_comments_show_in_point_order(planning, db_path, serve):
    """By number, as the runner keeps them: point 2's before point 10's."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    value = json.dumps({"text": "", "comments": {"10": "Ten.", "2": "Two.", "3": "  "}})
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "plan_message", "f6", value, _at(timedelta(minutes=5))
        ),
    )
    text = _text(_thread(serve(), "f6"))
    assert text.index("On 2:") < text.index("On 10:")
    assert "On 3:" not in text  # a blank comment says nothing


def test_a_done_plan_message_with_lead_reply_shows_once(planning, db_path, serve):
    """Once the request is done and the lead replies: the text shows once, with no \"Sent\" and
    no dashed border."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            planning,
            "plan_message",
            "f6",
            '{"text": "And the phone?"}',
            _at(timedelta(minutes=5)),
        ),
    )
    client = serve()
    # first: the waiting message is there
    html = _thread(client, "f6")
    assert "Sent" in _text(html)
    assert "data-waiting" in html

    # now the request is done and the lead has replied
    def done_and_replied(conn: sqlite3.Connection) -> None:
        conn.execute(
            "UPDATE owner_requests SET done = ? WHERE kind = 'plan_message'",
            (_at(timedelta(minutes=4)),),
        )
        thread = metrics.planner_thread(
            conn, project_id=planning, card="f6", created=_at(timedelta(minutes=4))
        )["id"]
        metrics.add_planner_message(
            conn, thread, "owner", _at(timedelta(minutes=4)), "And the phone?"
        )
        metrics.add_planner_message(conn, thread, "lead", _at(timedelta(minutes=1)), "It passes.")

    _write(db_path, done_and_replied)
    html = _thread(client, "f6")
    # text appears once (no "Sent" line, no data-waiting)
    assert html.count("And the phone?") == 1
    assert "Sent" not in _text(html)
    assert "data-waiting" not in html


def test_an_open_send_back_shows_as_the_owner_waiting_message(planning, db_path, serve):
    """An open ``send_back``: the owner's message element has the text, "On N: <comment>",
    "Sent", a dashed hazard border, ``#waiting`` present and ``#reply`` the note box."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            planning,
            "send_back",
            "f6/plan",
            json.dumps(
                {
                    "text": "Revised.",
                    "comments": {"2": "Inside, but say how it stops.", "4": 'Keep "general" too.'},
                }
            ),
            _at(timedelta(minutes=5)),
        ),
    )
    html = _thread(serve(), "f6")
    msg_html = ""
    msg_style = ""
    for m in re.finditer(r'<article class="message"([^>]*)>(.*?)</article>', html, re.S):
        if "Revised." in m[2]:
            msg_html = m[2]
            msg_style = m[1]
            break
    assert msg_html, "no message with 'Revised.' found"
    assert "Revised." in _text(msg_html)
    assert "On 2:" in _text(msg_html) and "Inside, but say how it stops." in _text(msg_html)
    assert "Sent" in _text(msg_html)
    assert "data-waiting" in msg_style
    assert '<p id="waiting"' in html
    _note_box(html)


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


def test_the_latest_exchange_comes_first_and_the_older_messages_fold_newest_first(
    planning, db_path, serve
):
    """F30 D1: the lead's latest message, then Send, then a closed Earlier holding every older
    message, newest first."""
    _write(db_path, lambda conn: _seven_points(conn, planning))

    def replied(conn: sqlite3.Connection) -> None:
        f6 = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())["id"]
        metrics.add_planner_message(conn, f6, "owner", _at(timedelta(minutes=4)), "And the phone?")
        metrics.add_planner_message(conn, f6, "lead", _at(timedelta(minutes=1)), "It passes.")

    _write(db_path, replied)
    html = _thread(serve(), "f6")
    conversation = html.split('<div id="conversation">', 1)[1]
    assert (
        conversation.index("It passes.")
        < conversation.index('<form id="reply"')
        < conversation.index('<details id="earlier">')
    )
    # Earlier closes #conversation; the page's script comes next
    earlier = html.split('<details id="earlier">', 1)[1].split("<script>", 1)[0]
    said = _text(earlier)
    assert said.startswith("Earlier in this thread (5) ")
    order = [
        "And the phone?",
        "Here's each point",
        "Looks good.",
        "Here's the plan.",
        "A first go.",
    ]
    assert [said.index(words) for words in order] == sorted(said.index(w) for w in order)
    assert "It passes." not in said
    assert html.count("It passes.") == 1 and html.count("And the phone?") == 1
    # the points folded away are commented on no more: no Comment…, no "7 points" by Send
    assert "Comment…" not in html and 'id="progress"' not in html


def test_waiting_messages_show_above_the_leads_latest_newest_first(planning, db_path, serve):
    """F30 D1: what waits for the lead comes first: the wait, then the owner's messages, newest
    first and dashed, then the lead's latest message; no Send, the note box (F267)."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    for minutes, words in ((6, "And the phone?"), (5, "And the tablet?")):
        value = json.dumps({"text": words, "comments": {}})
        _write(
            db_path,
            lambda conn, value=value, minutes=minutes: metrics.add_request(
                conn, planning, "plan_message", "f6", value, _at(timedelta(minutes=minutes))
            ),
        )
    html = _thread(serve(), "f6")
    conversation = html.split('<div id="conversation">', 1)[1]
    assert (
        conversation.index('<p id="waiting"')
        < conversation.index("And the tablet?")
        < conversation.index("And the phone?")
        < conversation.index("each point with my answer")
        < conversation.index('<details id="earlier">')
    )
    tablet, phone, _ = _said(html)
    assert "data-waiting" in tablet and "data-waiting" in phone
    _note_box(html)


def test_a_messages_stamp_is_local(paris, planning, db_path, serve):
    """F187: a message stored at 23:30 UTC reads the next day at 00:30 in Paris."""

    def lead_only(conn: sqlite3.Connection) -> None:
        f7 = metrics.planner_thread(conn, planning, "f7", NOW.isoformat())["id"]
        metrics.add_planner_message(conn, f7, "lead", "2026-10-29T23:30:00+00:00", "Hello there.")

    _write(db_path, lead_only)
    assert "The lead · 2026-10-30 00:30" in _thread(serve(), "f7")


def test_a_thread_with_one_message_has_no_earlier(planning, db_path, serve):
    """F30 D1: a lone lead message, or the owner's first message still waiting, shows open,
    with nothing folded."""

    def lead_only(conn: sqlite3.Connection) -> None:
        f7 = metrics.planner_thread(conn, planning, "f7", NOW.isoformat())["id"]
        metrics.add_planner_message(conn, f7, "lead", _at(timedelta(minutes=5)), "Hello there.")

    _write(db_path, lead_only)
    client = serve()
    html = _thread(client, "f7")
    assert "Hello there." in _text(html.split('<div id="conversation">', 1)[1])
    assert 'id="earlier"' not in html and "Earlier in this thread" not in html
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "plan_message", "general", MESSAGE, _at(timedelta(minutes=5))
        ),
    )
    _write(db_path, lambda conn: conn.execute("DELETE FROM planner_messages"))
    html = _thread(client, "general")
    [waiting] = _said(html)
    assert "Make it calm." in waiting and "data-waiting" in waiting
    assert 'id="earlier"' not in html and '<p id="waiting"' in html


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


# --- a finished card shows its review, and Sign off (F50) ------------------------------------


def _review_section(html: str) -> str:
    found = re.search(r'<section id="review".*?</section>', html, re.S)
    assert found, "no #review"
    return found[0]


def test_a_ripe_cards_page_shows_its_sheet_and_signs_off(planning, db_path, db, serve):
    """F50 D2, D3: m4's review is written and every ticket done: its page opens on What
    changed, links the whole review, and Sign off posts a signoff with its full key."""
    html = _thread(serve(), "m4")
    review = _review_section(html)
    assert _text(review).startswith("The review What changed The web app.")
    assert "Decisions waiting for you" not in review  # no decisions in its sheet
    assert '<a href="/milestones/m4?project=' in review
    assert _posts(review, "signoff-button") == {
        "kind": "signoff",
        "project": PROJECT,
        "subject": "m4",
    }
    assert html.index('id="review"') < html.index('id="conversation"')
    [item] = _group(db, "ripe")
    assert re.fullmatch(
        r"reviewed [0-9.]+ (s|min|h|days?) ago · waits for your sign-off", item.words
    )


def test_a_sign_off_on_its_way_shows_and_the_button_goes(planning, db_path, serve):
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, "signoff", "m4", None, NOW.isoformat()),
    )
    review = _review_section(_thread(serve(), "m4"))
    assert "Signing off at the runner's next pick" in _text(review)
    assert 'id="signoff-button"' not in review


def test_a_card_with_tickets_left_shows_its_sheet_but_no_sign_off(planning, db_path, serve):
    """f1's sheet is stored but it has a ticket left: nothing to sign off yet."""
    review = _review_section(_thread(serve(), "f1"))
    assert "The factory measures itself." in _text(review)
    assert 'id="signoff-button"' not in review


def test_a_card_with_no_review_has_no_review_section(planning, serve):
    assert 'id="review"' not in _thread(serve(), "f6")


def test_the_thread_s_review_shows_the_choices_made_along_the_way_and_no_none(
    planning, db_path, serve
):
    """F216 D13: What changed, How to test, Decisions waiting for you, Decisions made along
    the way; a ``decisions`` starting "None" (any case) is left out, as on the card's page."""

    def write(conn):
        for key, decisions in (("f8-none", "None. ADR 31 was settled."), ("f9-asks", "ADR 39?")):
            metrics.upsert_milestone(
                conn,
                _project_id(conn),
                key,
                title=f"Card {key}",
                status="done",
                signoff={
                    "changed": "- It changed.",
                    "how_to_test": "1. Open it.",
                    "decisions": decisions,
                    "along_the_way": "- **Kept the old name.** Fewer links break. *The review.*",
                    "later": "- Not on the thread.",
                },
            )

    _write(db_path, write)
    client = serve()
    review = _text(_review_section(_thread(client, "f8")))
    assert "Decisions waiting for you" not in review and "None." not in review
    assert re.search(
        r"What changed It changed\. How to test Open it\. Decisions made along the way"
        r" Kept the old name\. Fewer links break\. The review\.",
        review,
    ), review
    assert "Not on the thread" not in review
    asks = _text(_review_section(_thread(client, "f9")))
    assert asks.index("Decisions waiting for you ADR 39?") < asks.index(
        "Decisions made along the way"
    )


def test_a_refused_sign_off_keeps_its_word_under_the_button(planning, db_path, serve):
    """F50 D3: the runner refused (a dirty main): after a reload the button is back, and the
    runner's word stays under it."""
    _finished(db_path, planning, "signoff", "m4", None, "main has uncommitted changes")
    review = _review_section(_thread(serve(), "m4"))
    assert 'id="signoff-button"' in review
    assert "The runner said: main has uncommitted changes" in _text(review)


def test_sign_off_shows_on_its_way_at_once(page, planning, db_path, serve):
    """The owner (2026-10-07): the press shows the dashed "Signing off" at once, as a reload
    would, and the button goes."""
    open_page(page, serve(), "/planning/m4")
    page.click("#signoff-button")
    page.wait_for_selector("#signoff-status >> text=Asked")
    assert page.locator("#signing-off").is_visible()
    assert page.locator("#signoff-button").count() == 0
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE project_id = ?", (planning,))
        asked = [(r["kind"], r["subject"]) for r in rows]
    finally:
        conn.close()
    assert asked == [("signoff", "m4")]


# --- a review's ideas are plates, with Plant (F164 D4, D5) -----------------------------------

_IDEA = "Plans: every Done-when line is carried by a ticket."
_WHAT_NEXT = f"- **Factory:**\n  - Worth a planted card:\n    > {_IDEA}\n"


def _sheet(db_path, key: str, what_next: str = _WHAT_NEXT) -> None:
    def write(conn):
        metrics.upsert_milestone(
            conn,
            _project_id(conn),
            key,
            title=f"Card {key}",
            status="done",
            signoff={"changed": "- It changed.", "what_next": what_next},
        )

    _write(db_path, write)


def _project_id(conn) -> int:
    pid = metrics.find_project(conn, PROJECT)
    assert pid is not None
    return pid


def _plant(db_path, value: dict[str, str], done=None, result=None) -> None:
    def write(conn):
        metrics.add_request(
            conn, _project_id(conn), "plant", "", json.dumps(value), NOW.isoformat()
        )
        if done:
            conn.execute("UPDATE owner_requests SET done = ?, result = ?", (done, result))
            conn.commit()

    _write(db_path, write)


def test_a_plant_of_the_leads_words_is_not_the_owners_own():
    """f59 review: an unedited plant, from a review or a weekly report, ends with the line
    `idea_vals` wrote, so its plate never says "your words" (F327 D1)."""
    for idea_id in ("f28/1", "report-2026-10-19/1"):
        idea = milestones.Idea(idea_id, _IDEA, "factory", PROJECT, "plant", None, None)
        sent = json.loads(milestones.idea_vals(idea, False))["value"]["text"]
        row = {"value": json.dumps({"text": sent, "from": idea_id})}
        assert milestones._sent_words(idea, row) is None, sent  # type: ignore[arg-type]
    report = milestones.Idea("report-2026-10-19/1", _IDEA, "factory", PROJECT, "plant", None, None)
    assert milestones.idea_source(report) == "the report of the week of 19 Oct"


def _idea_buttons(html: str) -> dict[str, dict[str, Any]]:
    """Each button of the plates by its label: what it posts, its value parsed."""
    found = {}
    for vals, label in re.findall(r"<button[^>]*hx-vals='([^']*)'[^>]*>([^<]*)</button>", html):
        posted = json.loads(unescape(vals))
        if isinstance(posted["value"], str):
            posted["value"] = json.loads(posted["value"])
        found[label] = posted
    return found


def test_an_idea_with_no_plant_has_both_buttons_that_post_it(planning, db_path, serve):
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    assert "Ideas from this review · 1" in _text(review)
    assert f"for {PROJECT}" in _text(review)
    buttons = _idea_buttons(review)
    plant, ask = buttons["Plant"], buttons["Plant and ask the lead"]
    assert plant["kind"] == "plant" and plant["project"] == PROJECT
    assert plant["value"] == {
        "text": f"{_IDEA} From F28's review.",
        "ask": False,
        "area": "factory",
        "from": "f28/1",
    }
    assert ask["value"]["ask"] is True
    assert review.index("Ideas from this review") < review.index("The whole review")


def test_an_idea_plate_puts_plant_and_ask_before_plant_with_the_right_classes(
    planning, db_path, serve
):
    """F197-02 D2, F321: on an idea with no plant, "Plant and ask the lead" comes first with btn go,
    "Plant and build" comes second with btn build, and "Plant" comes third with btn plain;
    ask is true on the first two, false on the last. build is true only on the second."""
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    buttons = _idea_buttons(review)
    plant, ask, build = (
        buttons["Plant"],
        buttons["Plant and ask the lead"],
        buttons["Plant and build"],
    )
    assert ask["value"]["ask"] is True
    assert build["value"]["ask"] is True
    assert build["value"]["build"] is True
    assert plant["value"]["ask"] is False
    assert "build" not in plant["value"]
    actions = re.findall(r'<button[^>]*class="([^"]*)"[^>]*>([^<]*)</button>', review)
    labels = [b[1] for b in actions]
    assert labels.index("Plant and ask the lead") < labels.index("Plant and build")
    assert labels.index("Plant and build") < labels.index("Plant")
    classes = {b[1]: b[0] for b in actions}
    assert "btn go" in classes["Plant and ask the lead"]
    assert "btn build" in classes["Plant and build"]
    assert "btn plain" in classes["Plant"]


def test_a_planted_idea_links_to_its_card_with_no_buttons(planning, db_path, serve):
    _sheet(db_path, "f28")
    _plant(
        db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "planted f166-plans"
    )
    review = _review_section(_thread(serve(), "f28"))
    assert "Ideas from this review · 1" in _text(review)
    assert 'href="/planning/f166?project=' in review
    assert "F166 Planted · open its thread" in _text(review)
    assert "<button" not in review.replace("signoff-button", "")


def test_an_idea_on_its_way_shows_so_with_no_buttons_after_a_reload(planning, db_path, serve):
    _sheet(db_path, "f28")
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"})
    client = serve()
    for _ in range(2):
        review = _review_section(_thread(client, "f28"))
        assert "On its way · planted at the runner's next pick" in _text(review)
        assert "idea factory on-its-way" in review
        assert "Plant and ask the lead" not in review


def test_a_refused_idea_says_why_and_has_its_buttons_back(planning, db_path, serve):
    _sheet(db_path, "f28")
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "no room")
    review = _review_section(_thread(serve(), "f28"))
    assert "Didn't go through: no room" in _text(review)
    assert set(_idea_buttons(review)) == {"Plant", "Plant and ask the lead", "Plant and build"}


def test_an_editable_idea_shows_edit_first_button(planning, db_path, serve):
    """An idea that can still be planted shows "Edit first" beside Plant and ask
    the lead, Plant and build, and Plant."""
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    assert "Plant and ask the lead" in _text(review)
    assert "Plant and build" in _text(review)
    assert "Plant Edit first" in _text(review)


def test_pressing_edit_first_shows_the_box_with_the_leads_words(page, planning, db_path, serve):
    """D4: Edit first hides the quote, shows a textarea filled with the plant's text, the
    "your words" indicator, and the lead's words with "Put them back"."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
    page.click("#idea-f28-1 [data-edit]")
    textarea = page.locator("#idea-f28-1 textarea")
    textarea.wait_for(state="visible")
    assert textarea.input_value() == f"{_IDEA} From F28's review."
    assert page.locator("#idea-f28-1 q[data-view]").is_hidden()
    assert page.locator("#idea-f28-1 [data-edit]").is_hidden()
    assert page.locator("#idea-f28-1 .yours").is_visible()
    assert "The lead wrote:" in page.locator("#idea-f28-1").inner_text()
    assert "Put them back" in page.locator("#idea-f28-1").inner_text()


def _plants(db_path) -> list[dict[str, Any]]:
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT value FROM owner_requests WHERE kind = 'plant'").fetchall()
    finally:
        conn.close()
    return [json.loads(r["value"]) for r in rows]


@pytest.mark.parametrize(
    ("label", "ask", "build"),
    [
        ("Plant", False, {}),
        ("Plant and ask the lead", True, {}),
        ("Plant and build", True, {"build": True}),
    ],
)
def test_after_edit_first_a_plant_button_sends_the_edited_words(
    page, planning, db_path, serve, label, ask, build
):
    """F302 D3: after editing the box, each Plant button stores one plant whose text is the
    edited words, with the idea's ask, area and from."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
    page.click("#idea-f28-1 [data-edit]")
    page.locator("#idea-f28-1 textarea").fill("Changed words.\n\nMy own note.")
    with page.expect_response("**/requests"):
        page.locator("#idea-f28-1").get_by_role("button", name=label, exact=True).click()
    assert _plants(db_path) == [
        {"text": "Changed words.\n\nMy own note.", "ask": ask, "area": "factory", "from": "f28/1"}
        | build
    ]
    assert page.locator("#idea-f28-1 textarea").input_value() == "Changed words.\n\nMy own note."
    assert page.locator("#idea-f28-1 button").count() == 0


def test_an_emptied_box_disables_both_plant_buttons(page, planning, db_path, serve):
    """An emptied box greys out both Plant buttons; "Put them back" restores the original text."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
    page.click("#idea-f28-1 [data-edit]")
    textarea = page.locator("#idea-f28-1 textarea")
    buttons = page.locator("#idea-f28-1 [data-press]")
    textarea.fill("  ")
    assert all(buttons.nth(i).is_disabled() for i in range(3))
    # F364 D3: all three drawn dashed, Plant and build too
    style = "b => getComputedStyle(b).borderTopStyle"
    assert [buttons.nth(i).evaluate(style) for i in range(3)] == ["dashed"] * 3
    page.click("#idea-f28-1 [data-undo]")
    assert textarea.input_value() == f"{_IDEA} From F28's review."
    assert all(buttons.nth(i).is_enabled() for i in range(3))


def test_a_lit_idea_plant_keeps_its_button_edges(page, planning, db_path, serve):
    """Before any edit, the idea plate's Plant has a solid border
    and Plant and build has the hazard colour."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
    plant = page.locator("#idea-f28-1").get_by_role("button", name="Plant", exact=True)
    plant_build = page.locator("#idea-f28-1").get_by_role(
        "button", name="Plant and build", exact=True
    )
    style = "b => getComputedStyle(b).borderTopStyle"
    assert plant.evaluate(style) == "solid"
    # --hazard is #f2b10a which the browser resolves to rgb(242, 177, 10)
    plant_build_color = plant_build.evaluate("b => getComputedStyle(b).borderTopColor")
    assert plant_build_color == "rgb(242, 177, 10)"


def test_pressing_plant_without_edit_first_stores_the_leads_words(page, planning, db_path, serve):
    """Pressing Plant without Edit first still stores the lead's words, as today."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
    with page.expect_response("**/requests"):
        page.locator("#idea-f28-1").get_by_role("button", name="Plant", exact=True).click()
    assert [p["text"] for p in _plants(db_path)] == [f"{_IDEA} From F28's review."]


def test_edit_first_on_one_plate_leaves_its_neighbour_as_it_was(page, planning, db_path, serve):
    """A review has several plates (F290's has two): Edit first opens only its own, and the
    neighbour's Plant still sends the lead's words."""
    other = "Reviews: every finding names its file."
    _sheet(db_path, "f28", f"{_WHAT_NEXT}    > {other}\n")
    open_page(page, serve(), "/planning/f28")
    page.click("#idea-f28-1 [data-edit]")
    page.locator("#idea-f28-1 textarea").fill("Changed words.")
    assert page.locator("#idea-f28-2 textarea").is_hidden()
    assert page.locator("#idea-f28-2 q[data-view]").is_visible()
    with page.expect_response("**/requests"):
        page.locator("#idea-f28-2").get_by_role("button", name="Plant", exact=True).click()
    assert [p["text"] for p in _plants(db_path)] == [f"{other} From F28's review."]
    assert page.locator("#idea-f28-1 textarea").input_value() == "Changed words."


def test_a_planted_plate_shows_no_edit_first(planning, db_path, serve):
    """A planted plate shows none of the edit controls."""
    _sheet(db_path, "f28")
    _plant(
        db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "planted f166-plans"
    )
    review = _review_section(_thread(serve(), "f28"))
    for gone in ("Edit first", "your words", "<textarea", "Put them back"):
        assert gone not in review
    assert "F166 Planted · open its thread" in _text(review)


def test_an_on_its_way_plate_shows_no_edit_first(planning, db_path, serve):
    """An on-its-way plate shows none of the edit controls."""
    _sheet(db_path, "f28")
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"})
    review = _review_section(_thread(serve(), "f28"))
    for gone in ("Edit first", "your words", "<textarea", "Put them back"):
        assert gone not in review


# --- F327: a plate planted with the owner's words keeps them ---------------------------------

_MINE = "Plans: every Done-when line is carried by its own ticket.\n\nMy own note."
_MINE_PLANT = {"text": f"{_MINE}\n\nFrom F28's review.", "from": "f28/1"}


@pytest.mark.parametrize(
    ("done", "result", "end"),
    [
        ("x", "planted f166-plans", "F166 Planted · open its thread"),
        (None, None, "On its way · planted at the runner's next pick"),
        ("x", "no room", "Didn't go through: no room"),
    ],
)
def test_a_plate_planted_with_changed_words_shows_them_and_the_leads(
    planning, db_path, serve, done, result, end
):
    """F327 D2, D3, D4: the quote holds the words sent (class mine, no source line), the tag
    says "your words", and the lead's first line shows."""
    _sheet(db_path, "f28")
    _plant(db_path, _MINE_PLANT, done, result)
    review = _review_section(_thread(serve(), "f28"))
    [quote] = re.findall(r'<q data-view class="mine">(.*?)</q>', review, re.S)
    assert unescape(quote) == _MINE
    text = _text(review)
    assert f"for {PROJECT} · your words" in text
    assert text.count("The lead wrote:") == 1  # F341 D1: one line, whichever branch draws it
    assert f"The lead wrote: “{_IDEA}”" in text
    assert "From F28's review" not in text
    assert text.index("The lead wrote:") > text.index("My own note.")
    assert end in text


def test_a_plate_with_changed_words_cuts_the_leads_line_at_80(planning, db_path, serve):
    long = "Plans: " + "every Done-when line is carried by a ticket, " * 3 + "always."
    _sheet(db_path, "f28", f"- **Factory:**\n  - Worth a planted card:\n    > {long}\n")
    _plant(db_path, _MINE_PLANT, "x", "planted f166-plans")
    text = _text(_review_section(_thread(serve(), "f28")))
    assert f"The lead wrote: “{long[:79]}…”" in text


@pytest.mark.parametrize(
    "words",
    [
        f"{_IDEA} From F28's review.",
        f"{_IDEA}  From F28's review...",
        f"  {_IDEA[:-1]}\n\nFrom F28's review.",
    ],
)
def test_a_plate_planted_with_the_leads_words_draws_as_today(planning, db_path, serve, words):
    """F327 D2: words equal to the lead's but for spaces, a full stop or the source line's
    dots draw the plate exactly as the lead's own plant does."""
    _sheet(db_path, "f28")
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "no room")
    today = _review_section(_thread(serve(), "f28"))
    _write(db_path, lambda conn: (conn.execute("DELETE FROM owner_requests"), conn.commit()))
    _plant(db_path, {"text": words, "from": "f28/1"}, "x", "no room")
    assert _review_section(_thread(serve(), "f28")) == today
    assert "mine" not in today


def test_edit_first_on_a_refused_plate_starts_from_the_words_sent(page, planning, db_path, serve):
    """F327 D5: a refused plate's Edit first opens with the words sent and the source line;
    Put them back gives the lead's plant."""
    _sheet(db_path, "f28")
    _plant(db_path, _MINE_PLANT, "x", "no room")
    open_page(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    assert plate.locator("[data-undo]").is_hidden()
    page.click("#idea-f28-1 [data-edit]")
    textarea = plate.locator("textarea")
    textarea.wait_for(state="visible")
    assert textarea.input_value() == f"{_MINE} From F28's review."
    assert plate.locator("q[data-view]").is_hidden()
    page.click("#idea-f28-1 [data-undo]")
    assert textarea.input_value() == f"{_IDEA} From F28's review."


def test_pressing_plant_turns_the_plate_on_its_way_at_once_and_posts_it(
    page, planning, db_path, serve
):
    """D4: the press makes the plate dashed "On its way" and takes its buttons away before the
    answer comes, and the plant request is stored for the idea."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    plate.get_by_role("button", name="Plant", exact=True).click()
    page.wait_for_selector("#idea-f28-1.on-its-way")
    assert plate.locator(".way").is_visible()
    assert plate.locator("button").count() == 0
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT kind, value FROM owner_requests").fetchall()
    finally:
        conn.close()
    assert [(r["kind"], json.loads(r["value"])["from"]) for r in rows] == [("plant", "f28/1")]


def test_a_sheet_with_no_quoted_line_shows_no_ideas_heading(planning, db_path, serve):
    _sheet(db_path, "f28", "- **Factory:** nothing.")
    assert "Ideas from this review" not in _thread(serve(), "f28")


# --- F380: the fast lane switch on idea plates (f380-03) ------------------------------------


def test_every_plantable_plate_shows_a_fast_lane_switch_off(planning, db_path, serve):
    """F380 D8: every plantable plate (state=plant or refused) shows a Fast lane switch,
    off as drawn; a planted or on-its-way plate shows none."""
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    assert "data-lane" in review, "a plantable plate shows a Fast lane switch"
    assert 'aria-pressed="false"' in review
    assert "idea.lane-on" not in review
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
    open_page(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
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


def test_the_lane_switch_off_leaves_the_plate_as_today(page, planning, db_path, serve):
    """F380 D8: with the switch off, the plate looks and sends exactly as today."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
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
        "On its way · planted at the runner's next pick"
        in page.locator("#idea-f28-1 .way").inner_text()
    )
    plants = _plants(db_path)
    assert len(plants) == 1
    assert "lane" not in plants[0]


def test_pressing_build_fast_lane_sends_lane_true(page, planning, db_path, serve):
    """F380 D8: pressing Build · fast lane sends the value Plant and build sends plus lane: true."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    plate.locator("[data-lane]").click()
    plate.get_by_role("button", name="Build · fast lane", exact=True).click()
    assert page.locator("#idea-f28-1.on-its-way").is_visible()
    plants = _plants(db_path)
    assert len(plants) == 1
    assert plants[0]["lane"] is True
    assert plants[0]["build"] is True


def test_pressing_ask_fast_lane_sends_lane_true(page, planning, db_path, serve):
    """F380 D8: pressing Ask · fast lane sends Plant and ask the lead's value plus lane: true."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    plate.locator("[data-lane]").click()
    plate.get_by_role("button", name="Ask · fast lane", exact=True).click()
    assert page.locator("#idea-f28-1.on-its-way").is_visible()
    plants = _plants(db_path)
    assert len(plants) == 1
    assert plants[0]["lane"] is True
    assert plants[0]["ask"] is True


def test_edit_first_with_lane_sends_edited_words(page, planning, db_path, serve):
    """F380 D8: with Edit first open, the box's words are sent as today, plus lane: true."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    plate.locator("[data-lane]").click()
    page.click("#idea-f28-1 [data-edit]")
    page.locator("#idea-f28-1 textarea").fill("Changed words.\n\nMy own note.")
    plate.get_by_role("button", name="Build · fast lane", exact=True).click()
    assert page.locator("#idea-f28-1.on-its-way").is_visible()
    plants = _plants(db_path)
    assert len(plants) == 1
    assert plants[0]["text"] == "Changed words.\n\nMy own note."
    assert plants[0]["lane"] is True


def test_a_lane_plate_shows_fast_lane_in_the_on_its_way_line(page, planning, db_path, serve):
    """F380 D8: the plate's On its way line reads On its way · fast lane · planted at the
    runner's next pick after a lane press."""
    _sheet(db_path, "f28")
    open_page(page, serve(), "/planning/f28")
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
    open_page(page, serve(), "/planning/f28")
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


# --- a proposal says where it stands (F31 D3, f31-02) ----------------------------------------


def test_pressing_approve_shows_it_on_its_way_at_once_and_after_a_reload(
    page, planning, db_path, serve
):
    """The owner (F47): after Approve plan and a refresh, the button was back and could be
    pressed again. Now the dock turns into the dashed "on its way" box at once, and a reload
    shows the same box with no button and no Comment…."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    client = serve()
    open_page(page, client, "/planning/f9/proposals/merge-f9")
    assert page.locator("#approve-merge").is_visible()
    assert page.locator("#reject summary").is_visible()
    page.click("#approve-merge")
    page.wait_for_selector("#review-status >> text=Asked")
    assert page.locator("#actions.on-its-way .way-title").is_visible()
    assert not page.locator("#approve-merge").is_visible()
    page.reload()
    assert page.locator("#actions.on-its-way .way-title").is_visible()
    assert "Asked" in page.locator("#review-status").inner_text()
    assert page.locator("#approve-merge").count() == 0
    assert page.locator(".change-btn").count() == 0


@pytest.mark.parametrize(
    ("result", "words", "buttons"),
    [
        (
            "approved: merged F9 into F7",
            ["Approved", "The runner said: approved: merged F9 into F7"],
            False,
        ),
        ("rejected merge-f9", ["Rejected", "The runner said: rejected merge-f9"], False),
        (
            "F9 has no card in .softfield/cards/: not merged",
            ["The runner said: F9 has no card"],
            True,
        ),
    ],
)
def test_a_settled_proposal_shows_its_word_and_the_runners_result(
    planning, db_path, serve, result, words, buttons
):
    """Approved or rejected: the word and the result, no button. A refused approval: its
    reason, and the buttons again."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    kind = "reject" if result.startswith("rejected") else "approve_plan"
    subject = "f9/merge-f9" if kind == "reject" else "f9"
    _finished(db_path, planning, kind, subject, None, result)
    dock = _text(
        _review_page(serve(), "/planning/f9/proposals/merge-f9")
        .split('id="actions"', 1)[1]
        .split("</section>", 1)[0]
    )
    for word in words:
        assert word in dock
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    assert ('id="approve-merge"' in html) is buttons
    found = re.search(r'class="[^"]*change-btn[^"]*"', html) is not None
    assert found is buttons


def test_a_sent_back_proposal_says_so_with_no_buttons(planning, db_path, serve):
    """f31-02's Done when: sent back shows its word, with no button, no Reject and no
    Comment…, on its page and on the thread's card."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    said = json.dumps({"text": "", "comments": {"1": "Keep both."}})
    _finished(db_path, planning, "send_back", "f9/merge-f9", said, "queued for the lead")
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    dock = _text(html.split('id="actions"', 1)[1].split("</section>", 1)[0])
    assert "Sent back" in dock
    for gone in ('id="approve-merge"', 'id="send-back"', 'id="reject"', 'class="change-btn"'):
        assert gone not in html
    thread = _thread(serve(), "f9")
    assert re.findall(r'<span class="state">([^<]*)</span>', thread) == ["sent back"]


def test_a_proposal_from_an_older_reply_is_replaced(planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    newer = {**_REVIEW_MERGE, "id": "merge-f9-again"}
    _write(db_path, lambda conn: _review(conn, planning, "f9", newer))
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    assert "Replaced by a newer reply" in _text(html)
    assert 'id="approve-merge"' not in html


def test_a_lead_message_with_empty_proposals_keeps_earlier_on_thread_and_review(
    planning, db_path, serve
):
    """A lead message whose proposals are ``'[]'`` leaves the thread's earlier proposals
    open, with their buttons on the thread and on each proposal's review page."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    # A later lead reply with no proposals (stored as '[]')
    conn = metrics.open_db(db_path)
    f9 = metrics.planner_thread(conn, planning, "f9", _at(timedelta(hours=5)))["id"]
    conn.close()
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn, f9, "lead", _at(timedelta(minutes=15)), "No replan.", proposals=[]
        ),
    )
    # The thread should still show the earlier proposal with its approve button
    thread_html = _thread(serve(), "f9")
    # The link to the proposal's review page is on the thread, its step named by its title
    # (F210 D3: the strip names the kind, the title is the link's)
    assert 'href="/planning/f9/proposals/merge-f9?' in thread_html
    assert 'title="Parallel, said twice"' in thread_html
    # The proposal card shows it is still open
    assert '<span class="state">open</span>' in thread_html
    # The review page should show the proposal as open, not "replaced"
    review_html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    assert "Replaced by a newer reply" not in _text(review_html)
    assert 'id="approve-merge"' in review_html


def test_the_threads_cards_say_the_same_word(planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    _finished(db_path, planning, "reject", "f9/merge-f9", None, "rejected merge-f9")
    html = _thread(serve(), "f9")
    assert re.findall(r'<span class="state">([^<]*)</span>', html) == ["rejected"]


def test_a_plans_ticket_rows_say_who_builds_them_and_colour_the_word(
    planning, db_path, serve, checkout
):
    """F31 D8: each ticket's builder (lead, or developer when its frontmatter names none) and
    difficulty beside its word, the word in its colour; another file shows neither."""
    git(checkout, "checkout", "-q", "-b", "plan/f7")
    for rel, text in (
        (
            ".softfield/tasks/later/f7-01-a.md",
            "---\nid: f7-01-a\nagent: lead\ndifficulty: 6\n---\nx\n",
        ),
        (".softfield/tasks/later/f7-02-b.md", "---\nid: f7-02-b\ndifficulty: 2\n---\nx\n"),
        (".softfield/cards/f7-x.md", "# Milestone F7: x\n"),
    ):
        (checkout / rel).parent.mkdir(parents=True, exist_ok=True)
        (checkout / rel).write_text(text)
    git(checkout, "add", "-A")
    git(checkout, "commit", "-q", "-m", "plan")
    git(checkout, "checkout", "-q", "main")
    _write(db_path, lambda conn: _review(conn, planning, "f7", _REVIEW_PLAN))
    html = _review_page(serve(), "/planning/f7/proposals/plan")
    section = html.split('id="plan-changes"', 1)[1].split("</section>", 1)[0]
    rows = re.findall(r'<li class="plan-change"[^>]*>(.*?)</li>', section, re.S)
    found = {
        re.search(r'<code class="path"[^>]*>([^<]*)</code>', r)[1]: (  # type: ignore[index]
            re.search(r'class="word"[^>]*style="[^"]*--c:\s*var\((--[\w-]+)\)', r)[1],  # type: ignore[index]
            _text(m[1]) if (m := re.search(r'<span class="who"[^>]*>(.*?)</span>', r)) else "",
        )
        for r in rows
    }
    assert found == {
        ".softfield/cards/f7-x.md": ("--good", ""),
        ".softfield/tasks/later/f7-01-a.md": ("--good", "lead · difficulty 6"),
        ".softfield/tasks/later/f7-02-b.md": ("--good", "developer · difficulty 2"),
    }


# --- a waiting message is edited or cancelled on its thread (f14-03) --------------------------

SENT = "Sent · the runner picks it up at its next pick"
CHANGED = "changed · the runner picks it up at its next pick"
CANCELLING = "cancelling at the runner's next pick"
COMMENTED = json.dumps({"text": "Make it calm.", "comments": {"2": 'Say "how".'}})


def _said(html: str) -> list[str]:
    """The owner's messages on a thread, each one's markup, in the page's order."""
    return [
        m[0]
        for m in re.finditer(r'<article class="message"[^>]*>.*?</article>', html, re.S)
        if "You · " in m[0]
    ]


def _lines(locator) -> list[str]:
    return [line.strip() for line in locator.inner_text().splitlines() if line.strip()]


def test_a_waiting_message_has_edit_and_cancel_it_and_a_stored_one_neither(
    planning, db_path, serve
):
    """The editor waits closed, holding the message's own text; the message the runner took
    ("Looks good.") is on the thread for good."""
    said = _finished(db_path, planning, "plan_message", "f6", MESSAGE, None)
    waiting, stored = _said(_thread(serve(), "f6"))
    assert "Looks good." in stored and "<button" not in stored and "<form" not in stored
    assert _text(waiting).endswith(
        f"Make it calm. {SENT} Your message Make it calm. Edit Save Cancel it"
    )
    assert re.search(
        rf'<form id="editor-{said}" hidden[^>]*>.*?<textarea name="text"[^>]*>Make it calm.</t',
        waiting,
        re.S,
    )
    assert re.search(
        rf'<button[^>]*type="submit"[^>]*form="editor-{said}"[^>]*id="save-{said}"[^>]*hidden',
        waiting,
    )
    assert f'id="edit-{said}"' in waiting and f'id="cancel-{said}"' in waiting
    assert "on-its-way" not in waiting and "line-through" not in waiting


def test_an_edit_on_its_way_shows_edit_and_cancel_and_holds_the_edited_text(
    planning, db_path, serve
):
    """The edit's own words and comments show, its status polling, and the row still opens
    so the owner can edit again: Edit, the box with the edited text, and Cancel it."""
    said = _finished(db_path, planning, "plan_message", "f6", COMMENTED, None)
    other = _finished(db_path, planning, "plan_message", "f6", MESSAGE, None)
    edit = json.dumps({"text": "Make it bright.", "comments": {"3": "Shorter."}})
    change = _finished(db_path, planning, "change", str(said), edit, None)
    html = _thread(serve(), "f6")
    messages = _said(html)
    changed = next(m for m in messages if f'id="edit-{said}"' in m)
    untouched = next(m for m in messages if f'id="edit-{other}"' in m)
    assert "line-through" not in changed
    text = _text(changed)
    assert text == (
        "You · 2026-10-02 11:40 Make it bright. changed · the runner picks it up at its "
        "next pick Asked: the runner will do it. On 3: Shorter. Your message Make it "
        "bright. Edit Save Cancel it"
    )
    assert f'hx-get="/requests/{change}"' in changed
    assert (
        f'id="edit-{said}"' in changed
        and f'id="save-{said}"' in changed
        and f'id="cancel-{said}"' in changed
    )
    assert re.search(r'<textarea name="text"[^>]*>Make it bright.</textarea>', changed)
    assert f'id="edit-{other}"' in untouched and "on-its-way" not in untouched
    assert '<p id="waiting"' in html
    _note_box(html)


def test_a_second_edit_replaces_the_first_and_stays_editable(planning, db_path, serve):
    """Two edits stay open on one message: the page shows the later change's text and comments,
    its box holds that text, and its status polls the later change."""
    said = _finished(db_path, planning, "plan_message", "f6", COMMENTED, None)
    first = json.dumps({"text": "Make it bright.", "comments": {"3": "Shorter."}})
    _finished(db_path, planning, "change", str(said), first, None)
    second = json.dumps({"text": "Make it quiet.", "comments": {"3": "Again."}})
    change2 = _finished(db_path, planning, "change", str(said), second, None)
    client = serve()
    changed, _ = _said(_thread(client, "f6"))
    text = _text(changed)
    assert text == (
        "You · 2026-10-02 11:40 Make it quiet. changed · the runner picks it up at its "
        "next pick Asked: the runner will do it. On 3: Again. Your message Make it "
        "quiet. Edit Save Cancel it"
    )
    assert f'id="edit-{said}"' in changed and f'id="cancel-{said}"' in changed
    assert re.search(r'<textarea name="text"[^>]*>Make it quiet.</textarea>', changed)
    assert f'hx-get="/requests/{change2}"' in changed


def test_an_edit_the_runner_will_refuse_keeps_the_messages_words(planning, db_path, serve):
    """A refused edit keeps the message's original words, but the row still opens so the
    owner can try again."""
    said = _finished(db_path, planning, "plan_message", "f6", COMMENTED, None)
    _finished(db_path, planning, "change", str(said), '{"comments": {"x": "?"}}', None)
    changed, _ = _said(_thread(serve(), "f6"))
    assert _text(changed).endswith(
        "Make it calm. changed · the runner picks it up at its next pick "
        'Asked: the runner will do it. On 2: Say "how". Your message Make it '
        "calm. Edit Save Cancel it"
    )
    assert f'id="edit-{said}"' in changed and f'id="cancel-{said}"' in changed
    assert re.search(r'<textarea name="text"[^>]*>Make it calm.</textarea>', changed)


def test_a_cancel_on_its_way_strikes_the_message_and_the_send_form_comes_back(
    planning, db_path, serve
):
    """A cancelled message waits for no reply: Send is back, until another message waits."""
    said = _finished(db_path, planning, "plan_message", "f6", MESSAGE, None)
    cancel = _finished(db_path, planning, "change", str(said), '{"cancel": true}', None)
    client = serve()
    html = _thread(client, "f6")
    cancelled, _ = _said(html)
    assert '<p class="said struck">Make it calm.</p>' in cancelled
    assert _text(cancelled).endswith(f"Make it calm. {CANCELLING} {ASKED}")
    assert f'hx-get="/requests/{cancel}"' in cancelled
    assert "<button" not in cancelled and "<form" not in cancelled
    assert '<form id="reply" class="dock"' in html and '<p id="waiting"' not in html
    _finished(db_path, planning, "plan_message", "f6", MESSAGE, None)
    html = _thread(client, "f6")
    assert '<p id="waiting"' in html
    _note_box(html)


def _dashed_links(html: str) -> list[str]:
    """The links of the dashed (on its way) boxes in "Your answers wanted"."""
    return re.findall(
        r'<a href="([^"?]+)[^"]*"[^>]*class="[^"]*on-its-way-item', _groups(html).get("answers", "")
    )


def test_a_cancelled_message_no_longer_puts_its_thread_in_answers_wanted(planning, db_path, serve):
    """The desk says what the thread says: a message with a cancel on its way waits for no
    reply; an edited one still does, and so does a second message nobody cancelled."""
    said = _finished(db_path, planning, "plan_message", "general", MESSAGE, None)
    client = serve()
    assert _dashed_links(_page(client)) == ["/planning/general"]
    edit = _finished(db_path, planning, "change", str(said), COMMENTED, None)
    assert _dashed_links(_page(client)) == ["/planning/general"]
    _write(db_path, lambda conn: metrics.finish_request(conn, edit, NOW.isoformat(), "changed"))
    _finished(db_path, planning, "change", str(said), '{"cancel": true}', None)
    assert _dashed_links(_page(client)) == []  # nothing else was coming
    _finished(db_path, planning, "plan_message", "general", MESSAGE, None)
    assert _dashed_links(_page(client)) == ["/planning/general"]


def test_edit_then_save_posts_a_change_and_the_message_shows_it_at_once(
    page, planning, db_path, serve
):
    """On a phone: Edit opens the text in place with Save; Save posts one change naming the
    message, with the new text and its comments as they were; the message is drawn again
    with no reload, on its way and with its buttons so the owner can edit again."""
    said = _finished(db_path, planning, "plan_message", "f6", COMMENTED, None)
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6")
    assert not page.locator(f"#editor-{said}").is_visible()
    assert not page.locator(f"#save-{said}").is_visible()
    page.click(f"#edit-{said}")
    assert page.input_value(f'#editor-{said} textarea[name="text"]') == "Make it calm."
    assert page.locator(f"#edit-{said}").count() == 0
    for button in (f"#save-{said}", f"#cancel-{said}"):
        assert page.locator(button).is_visible()
        assert page.locator(button).evaluate("e => e.offsetHeight") >= 44
    page.fill(f'#editor-{said} textarea[name="text"]', "Make it bright.")
    page.click(f"#save-{said}")
    page.wait_for_selector("#conversation .on-its-way")
    assert page.url.endswith("/planning/f6")
    message = page.locator("#conversation .message").first
    assert _lines(message)[1:] == [
        "Make it bright.",
        CHANGED,
        ASKED,
        'On 2: Say "how".',
        "EDIT",
        "CANCEL IT",
    ]
    assert page.locator(f"#edit-{said}, #cancel-{said}").count() == 2
    assert page.locator("#conversation").count() == 1
    assert page.locator("#waiting").is_visible() and page.locator("#reply.plated").is_visible()
    words = {"text": "Make it bright.", "comments": {"2": 'Say "how".'}}
    assert _asked_changes(db_path) == [(str(said), words)]
    assert _values(db_path, "plan_message") == [json.loads(COMMENTED)]  # never edited


def test_cancel_it_strikes_the_message_at_once_and_the_send_form_comes_back(
    page, planning, db_path, serve
):
    said = _finished(db_path, planning, "plan_message", "f6", MESSAGE, None)
    open_page(page, serve(), "/planning/f6")
    assert page.locator("#reply.plated").is_visible()
    page.click(f"#cancel-{said}")
    page.wait_for_selector("#conversation .on-its-way")
    message = page.locator("#conversation .message").first
    assert _lines(message)[1:] == ["Make it calm.", CANCELLING, ASKED]
    struck = message.locator("p").first
    assert struck.inner_text() == "Make it calm."
    assert "line-through" in struck.evaluate("e => getComputedStyle(e).textDecorationLine")
    assert page.locator(f"#edit-{said}, #cancel-{said}").count() == 0
    assert page.locator("#reply").is_visible() and page.locator("#waiting").count() == 0
    assert page.locator("#reply.plated").count() == 0  # F267: nothing waits, Send is back
    assert _asked_changes(db_path) == [(str(said), {"cancel": True})]


def test_a_message_change_that_isnt_stored_leaves_the_editor_open(page, planning, db_path, serve):
    """The post is refused: nothing is drawn again, and the editor keeps what was typed."""
    said = _finished(db_path, planning, "plan_message", "f6", MESSAGE, None)
    open_page(page, serve(), "/planning/f6")
    page.route("**/requests", lambda route: route.fulfill(status=400, body="Bad request"))
    page.click(f"#edit-{said}")
    page.fill(f'#editor-{said} textarea[name="text"]', "Geese")
    watch_requests(page)
    with page.expect_response("**/requests"):
        page.click(f"#save-{said}")
    sent = requests_until(page, "afterRequest post /requests")
    assert sent == ["beforeRequest post /requests", "afterRequest post /requests"]
    assert page.input_value(f'#editor-{said} textarea[name="text"]') == "Geese"
    assert page.locator("#conversation .on-its-way").count() == 0
    assert _asked_changes(db_path) == []


def test_the_leads_answer_appears_on_an_open_thread(page, planning, db_path, serve):
    """With F6's thread open, the lead's new answer shows in the conversation within a poll,
    and its points come back as a deck (deck.js binds the drawn-again conversation)."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    page.clock.install()
    open_page(page, serve(), "/planning/f6")
    _lead_says(db_path, planning, "f6", "A second answer.")
    page.clock.run_for(POLL)
    page.locator("#conversation >> text=A second answer.").wait_for()
    assert page.locator("#conversation").count() == 1
    assert page.locator(".deck").count() == page.locator(".deck[data-up]").count() > 0


def test_a_reply_that_lands_while_a_thread_scrolls_shows_once_it_stops(
    page, planning, db_path, serve
):
    """F375: a reply finished while its thread was read by scrolling, and only a reload showed
    it. It shows as soon as the scrolling stops."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    page.clock.install()
    open_page(page, serve(), "/planning/f6")
    reply = page.locator("#conversation >> text=A second answer.")
    _scroll(page)
    _lead_says(db_path, planning, "f6", "A second answer.")
    _scroll_on(page, 4)
    assert reply.count() == 0  # held while the thread moves under a finger
    page.clock.run_for(CAUGHT_UP - 2_000)
    reply.wait_for(timeout=3_000)


def test_a_thread_asks_on_resume_and_not_while_the_owner_types(page, planning, db_path, serve):
    """live-resume reads the thread at once, without waiting for the 5 s read; with words in
    the reply box it reads nothing."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    page.clock.install()
    open_page(page, serve(), "/planning/f6")
    page.evaluate(_COUNT_READS)
    resume = "() => document.dispatchEvent(new Event('live-resume'))"
    _lead_says(db_path, planning, "f6", "A second answer.")
    page.evaluate(resume)  # the page's clock hasn't moved: no 5 s read has run
    page.locator("#conversation >> text=A second answer.").wait_for(timeout=3_000)
    box = '#reply textarea[name="text"]'
    page.fill(box, "Half a thought")
    reads = page.evaluate("() => window.reads")
    page.evaluate(resume)
    assert page.evaluate("() => window.reads") == reads
    assert page.input_value(box) == "Half a thought"


def test_an_open_thread_waits_while_the_owner_types(page, planning, db_path, serve):
    """Text in the reply box holds the conversation as it is (the text stays); emptied and
    left, the lead's answer arrives."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    page.clock.install()
    open_page(page, serve(), "/planning/f6")
    page.fill('#reply textarea[name="text"]', "Half a thought")
    _lead_says(db_path, planning, "f6", "A second answer.")
    page.evaluate(_COUNT_READS)
    # the fill scrolled the box into view, which holds the reads 2 s by itself (liveIdle):
    # past that hold, only the typed text keeps the thread's own read from starting
    page.clock.run_for(2 * POLL)
    poll(page)  # the top bar's poll runs; the thread's own read holds: it never starts
    assert page.evaluate("() => window.reads") == 0
    assert page.locator("#conversation >> text=A second answer.").count() == 0
    assert page.input_value('#reply textarea[name="text"]') == "Half a thought"
    page.fill('#reply textarea[name="text"]', "")
    page.evaluate("() => document.activeElement.blur()")
    page.evaluate("() => window.getSelection().removeAllRanges()")
    # the fill scrolled again: the next read after its hold brings the answer
    page.clock.run_for(2 * POLL)
    page.locator("#conversation >> text=A second answer.").wait_for()


def test_a_comment_folded_away_still_holds_the_refresh(page, planning, db_path, serve):
    """A comment typed on a point, its box then closed, is still sent with the message: the
    page doesn't count as idle while it waits, though the box is hidden."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    open_page(page, serve(), "/planning/f6")
    page.click('li[data-point="2"] summary')
    page.fill('li[data-point="2"] textarea', "Inside, but say how it stops.")
    page.click('li[data-point="2"] summary')
    page.evaluate("() => document.activeElement.blur()")
    assert not page.locator('li[data-point="2"] textarea').is_visible()
    assert page.evaluate("() => window.liveIdle()") is False


def test_the_runners_look_shows_as_the_runners_and_waits_for_the_lead(planning, db_path, serve):
    """The runner's message on F9's thread, its planner row open: drawn as the runner's, not
    as the owner's words; nowhere under "Didn't go through" or "Your answers wanted"; the
    thread waits for the lead."""

    def look(conn: sqlite3.Connection) -> None:
        thread = metrics.planner_thread(conn, planning, "f9", _at(timedelta(minutes=5)))["id"]
        said = metrics.add_planner_message(conn, thread, "runner", _at(timedelta(minutes=5)), LOOK)
        metrics.queue_job(
            conn, planning, "planner", f"f9#m{said}", "a blocked ticket", _at(timedelta(minutes=5))
        )

    _write(db_path, look)
    client = serve()
    page = _thread(client, "f9")
    [drawn] = re.findall(r'<article class="message[^"]*"[^>]*>(.*?)</article>', page, re.S)
    assert _text(drawn).startswith("The runner · ") and LOOK in _text(drawn)
    assert "You ·" not in _text(drawn) and "Edit" not in _text(drawn)
    assert 'id="waiting"' in page  # the lead's reply is next
    html = _page(client)
    assert not _refused_items(html)
    assert _dashed_links(html) == ["/planning/f9"]  # one dashed box, nothing asks for the owner
    assert 'id="desk-coming"' not in html.replace('id="live-desk-coming"', "")


# --- a card's fast lane lever is on its page under the board (F172 D8) --------------------


def _reserve_client(board_db: Path, tmp_path: Path) -> TestClient:
    """``board_db``, its checkout marking F23 (planted) and F20 (a seed); F24 and F25 are
    growing and unmarked, F1 is ripe."""
    from factory_dashboard.app import create_app, get_now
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


# --- every number the lead writes links to what it names (F37 D2, D3) -------------------------

_F42 = "The space for me to scroll extraordinarily far"
_ADR_29 = "The lead looks at a blocked ticket before the owner does"
_NUMBERS = (
    "F42 waits for F15, Reprioritising tickets and f15-06-card-actions; f63-01 runs late,"
    " F50 is on main; f99-09 and F777 name nothing, as ADR 29 says."
)
# what _NUMBERS shows on a thread, each as the page draws it
_F42_LINK = (
    f'<a class="ref" href="/planning/f42?project=coucou" title="{_F42}">F42'
    '<span class="named">, The space for me to scroll…</span></a>'
)
_F15_LINK = (
    '<a class="ref" href="/planning/f15?project=coucou" title="Reprioritising tickets">F15</a>'
    ", Reprioritising tickets"
)
_F50_LINK = '<a class="ref" href="/planning/f50?project=coucou">F50</a> is on main'
_TICKET_LINK = (
    '<a class="ref" href="/tickets/f15-06-card-actions?project=coucou">f15-06-card-actions</a>'
)
_SHORT_LINK = (
    '<a class="ref" href="/tickets/f63-01-desk-order?project=coucou" title="f63-01-desk-order">'
    'f63-01<span class="named">, desk order</span></a>'
)
_ADR_NAMED = (
    f'<span class="ref-plain" title="{_ADR_29}">ADR 29'
    '<span class="named">, The lead looks at a blocked ticket…</span></span>'
)
_NAMED = (_F42_LINK, _F15_LINK, _F50_LINK, _TICKET_LINK, _SHORT_LINK, _ADR_NAMED)


def _numbers_thread(db_path: Path, project_id: int, checkout: Path) -> None:
    """F42 and F50 have docs on main, F15 and F42 milestone rows with titles; two tickets and
    ADR 29. On f6's thread: the runner's message, the owner's, the lead's plain reply, then its
    latest with ``_NUMBERS`` in its text and in one point's title, answer and action."""
    cards = checkout / ".softfield" / "cards"
    cards.mkdir(parents=True)
    (cards / "f42-the-space.md").write_text("# Milestone F42: The space\n")
    (cards / "f50-on-main.md").write_text("# Milestone F50: On main\n")
    adrs = checkout / ".softfield" / "adr"
    adrs.mkdir(parents=True)
    (adrs / "29-the-lead-looks.md").write_text(f"# ADR 29: {_ADR_29}\n\n## Status\nAccepted\n")

    def write(conn: sqlite3.Connection) -> None:
        metrics.upsert_milestone(conn, project_id, "f42-the-space", title=_F42)
        metrics.upsert_milestone(
            conn, project_id, "f15-reprioritising", title="Reprioritising tickets"
        )
        metrics.upsert_ticket(conn, project_id, "f15-06-card-actions")
        metrics.upsert_ticket(conn, project_id, "f63-01-desk-order")
        f6 = metrics.planner_thread(conn, project_id, "f6", _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(conn, f6, "runner", _at(timedelta(hours=4)), _NUMBERS)
        owner = "Is F42 <b>done</b>?"
        metrics.add_planner_message(conn, f6, "owner", _at(timedelta(hours=3)), owner)
        metrics.add_planner_message(conn, f6, "lead", _at(timedelta(hours=2)), _NUMBERS)
        point = {"n": 1, "title": _NUMBERS, "answer": _NUMBERS, "action": _NUMBERS}
        metrics.add_planner_message(
            conn, f6, "lead", _at(timedelta(hours=1)), _NUMBERS, points=[point]
        )

    _write(db_path, write)


def test_a_lead_point_links_cards_and_tickets_and_names_what_the_lead_left_bare(
    planning, db_path, serve, checkout
):
    """F42 links to its thread with its title cut at a word (the whole title on the link);
    "F15, Reprioritising tickets" isn't named twice; F50 (on main, no title) links bare; a
    ticket links to its page; f63-01 to its one ticket with its words; ADR 29 shows its title
    with no link; f99-09 and F777 name nothing and stay plain. In each of the point's lines."""
    _numbers_thread(db_path, planning, checkout)
    point = _thread(serve(), "f6").split('<li class="point"', 1)[1].split("</li>", 1)[0]
    lines = re.search(
        r'<div>\s*<b>(.*?)</b>\s*<span class="answer">(.*?)</span>\s*'
        r'<span class="action"><i>→ </i>(.*?)</span>\s*<details',
        point,
        re.S,
    )
    assert lines
    for said in lines.groups():
        assert said.startswith(_F42_LINK)
        for named in _NAMED:
            assert named in said, named
        assert "; f99-09 and F777 name nothing, as " in said
        assert said.endswith(f"{_ADR_NAMED} says.")
    assert _text(point).count("Reprioritising tickets") == 3  # once in each line, never twice
    assert "/tickets/f99-09" not in point and "/planning/f777" not in point


def test_the_leads_text_and_the_runners_link_but_the_owners_stays_plain(
    planning, db_path, serve, checkout
):
    """The lead's text with points (in In short, F207) and without, and the runner's message,
    link and name the same; the owner's message shows F42 and ``<b>`` as plain text."""
    _numbers_thread(db_path, planning, checkout)
    html = _thread(serve(), "f6")
    said = re.findall(r'<p class="said">(.*?)</p>', html, re.S)
    said += re.findall(r'<div class="in-short">\s*<b>In short</b>\s*<p>(.*?)</p>', html, re.S)
    linked = [s for s in said if s.startswith(_F42_LINK)]
    assert len(linked) == 3  # the latest reply's In short, the plain reply, the runner's
    for s in linked:
        for named in _NAMED:
            assert named in s, named
    plate = html.split('<div class="in-short">', 1)[1].split("</div>", 1)[0]
    assert _F42_LINK in plate
    runner = html.split('class="message runner-message"', 1)[1].split("</article>", 1)[0]
    assert _F42_LINK in runner
    assert '<p class="said">Is F42 &lt;b&gt;done&lt;/b&gt;?</p>' in html


def test_a_named_number_fits_a_phone(page, planning, db_path, serve, checkout):
    """At 390 px the point with its links and added names runs off nothing."""
    _numbers_thread(db_path, planning, checkout)
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6")
    assert page.locator("li.point a.ref .named").first.is_visible()
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    assert layout_problems(page) == []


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
    assert _words(form) == f"Add a note after this reply {_NOTE_LABEL} Add note {_NOTE_ASIDE}"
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
    assert _words(form) == (
        "7 points · 0 comments Anything else? A question, a new thought Send "
        "Every point is agreed unless you comment on it."
    )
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


# --- F321: thread card head plates for build plants ---------------------------------------


_BUILT = "Approved on its own: you planted it to build"
_HELD = "The lead answered your message on F6: your answers are wanted. · held for you: "


def _runner_says(conn, project_id: int, text: str) -> None:
    thread = metrics.planner_thread(conn, project_id, "f6", NOW.isoformat())
    metrics.add_planner_message(conn, thread["id"], "runner", NOW.isoformat(), text)


def _owner_item(conn, project_id: int, text: str) -> int:
    return metrics.upsert_owner_item(
        conn, project_id, "planning", "f6", text=text, created=NOW.isoformat()
    )


def test_approved_on_its_own_shows_built_plate(db_path, planning, serve):
    """A thread whose last runner line is "Approved on its own…" shows the "Planted to build"
    plate with its time, in place of "Nothing becomes a ticket until you approve it"."""

    def write(conn):
        _seven_points(conn, planning)
        _runner_says(conn, planning, _BUILT)
        card = metrics.upsert_milestone(conn, planning, "f6", title="Card f6")
        for ticket in ("f6-01-one", "f6-02-two"):
            metrics.upsert_ticket(conn, planning, ticket, milestone_id=card, state="ready")

    _write(db_path, write)
    card = _card_section(_thread(serve(), "f6"))
    assert 'class="built"' in card
    assert "Planted to build" in _text(card)
    assert re.search(r"Approved on its own on \d\d \w{3} at \d\d:\d\d: 2 tickets", _text(card))
    assert "Nothing becomes a ticket" not in card


def test_a_later_runner_line_takes_the_built_plate_away(db_path, planning, serve):
    def write(conn):
        _seven_points(conn, planning)
        _runner_says(conn, planning, _BUILT)
        _runner_says(conn, planning, "Something else happened")

    _write(db_path, write)
    card = _card_section(_thread(serve(), "f6"))
    assert 'class="built"' not in card
    assert "Nothing becomes a ticket" in card


def test_held_for_you_shows_hold_plate_until_the_item_is_resolved(db_path, planning, serve):
    """A thread with an open item ending "held for you: …" shows the "held for you" plate
    with that reason."""
    items: list[int] = []

    def write(conn):
        _seven_points(conn, planning)
        items.append(_owner_item(conn, planning, _HELD + "the plan drafts ADR 57"))

    _write(db_path, write)
    client = serve()
    card = _card_section(_thread(client, "f6"))
    assert 'class="hold"' in card
    assert "Planted to build · held for you the plan drafts ADR 57" in " ".join(_text(card).split())
    assert "Nothing becomes a ticket" not in card

    _write(db_path, lambda conn: metrics.resolve_owner_item(conn, items[0], NOW.isoformat()))
    card = _card_section(_thread(client, "f6"))
    assert 'class="hold"' not in card
    assert "Nothing becomes a ticket" in card


def test_a_refused_build_approval_shows_the_hold_plate_with_why(db_path, planning, serve):
    """F321 Done when 3: a refused approval's desk item, as `requests._built` writes it, also
    says why on the thread."""
    refused = "not approved: f6-01-a: referenced path does not exist: conftest.py"
    said = "The lead planned F6 · held for you: approving it on its own didn't go through: "
    said += refused

    def write(conn):
        _seven_points(conn, planning)
        _owner_item(conn, planning, said)

    _write(db_path, write)
    card = " ".join(_text(_card_section(_thread(serve(), "f6"))).split())
    assert f"held for you approving it on its own didn't go through: {refused}" in card


def test_a_built_thread_shows_the_card_built_tag_in_the_stamp(planning, db_path, serve):
    """F368 D4: a thread whose card is in built_cards has the card-built tag inside its
    stamp line; other threads have none."""
    from runner.planner import RUNNER
    from runner.requests import BUILT

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(conn, thread["id"], RUNNER, NOW.isoformat(), BUILT)

    _write(db_path, write)
    client = serve()
    page = client.get("/planning/f6").text
    stamp_match = re.search(r'<span class="stamp">(.*?)</span>', page, re.S)
    assert stamp_match, "no stamp found"
    stamp_text = stamp_match.group(1)
    assert 'class="card-built"' in stamp_text, "built thread should have card-built class in stamp"
    assert "planted to build" in stamp_text, (
        "built thread should have planted to build text in stamp"
    )


def test_a_non_built_thread_has_no_card_built_tag_in_stamp(planning, serve):
    """F368 D4: a non-built thread has no card-built tag in its stamp."""
    client = serve()
    page = client.get("/planning/f6").text
    card_header = re.search(r'<header id="card"[^>]*>(.*?)</header>', page, re.S)
    assert card_header, "no card header"
    assert 'class="card-built"' not in card_header.group(1), (
        "non-built thread should not have card-built class"
    )


def test_a_built_thread_shows_the_card_built_tag_when_card_meta_is_absent(planning, db_path, serve):
    """F368 D4: when card_meta is empty but the card is built, the stamp still
    shows the card-built tag."""
    from runner.planner import RUNNER
    from runner.requests import BUILT

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(conn, thread["id"], RUNNER, NOW.isoformat(), BUILT)

    _write(db_path, write)
    client = serve()
    page = client.get("/planning/f6").text
    stamp_match = re.search(r'<span class="stamp">(.*?)</span>', page, re.S)
    assert stamp_match, "no stamp found"
    stamp_text = stamp_match.group(1)
    assert 'class="card-built"' in stamp_text, (
        "built thread with no card_meta should have card-built class in stamp"
    )
    assert "planted to build" in stamp_text, (
        "built thread with no card_meta should have planted to build text in stamp"
    )


def test_a_reply_with_a_remember_point_shows_the_memory_plate_inside_that_point(
    planning, db_path, serve
):
    """A lead reply's point whose outcome is remember shows its line as the memory plate,
    with Keep and Drop, inside that point."""
    from runner.planner import RUNNER
    from runner.requests import BUILT

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(
            conn,
            thread["id"],
            RUNNER,
            NOW.isoformat(),
            BUILT,
        )
        # A lead reply with a remember point
        remember_point = {
            "n": 1,
            "title": "A memory suggestion",
            "answer": "Let's keep this.",
            "action": "> Remember (engineering): Keep a replan ticket after any chain of moves.",
            "outcome": "remember",
        }
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            _at(timedelta(minutes=15)),
            "Here's my reply.",
            points=[remember_point],
        )

    _write(db_path, write)
    client = serve()
    page = client.get("/planning/f6").text

    # The memory plate is inside the point
    point_match = re.search(r'<li class="point" data-point="1">(.*?)</li>', page, re.S)
    assert point_match, "point 1 not found"
    point_html = point_match.group(1)
    assert 'class="idea memory"' in point_html, "memory plate not rendered inside point"
    assert "Keep" in point_html, "Keep button not found"
    assert "Drop" in point_html, "Drop button not found"


def test_a_remember_point_says_its_source_on_the_thread(planning, db_path, serve):
    """The memory plate on a thread point says where it came from: the thread's name."""
    from runner.planner import RUNNER
    from runner.requests import BUILT

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(
            conn,
            thread["id"],
            RUNNER,
            NOW.isoformat(),
            BUILT,
        )
        remember_point = {
            "n": 2,
            "title": "A memory suggestion",
            "answer": "Let's keep this.",
            "action": "> Remember (engineering): Keep a replan ticket after any chain of moves.",
            "outcome": "remember",
        }
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            _at(timedelta(minutes=15)),
            "Here's my reply.",
            points=[remember_point],
        )

    _write(db_path, write)
    client = serve()
    page = client.get("/planning/f6").text

    point_match = re.search(r'<li class="point" data-point="2">(.*?)</li>', page, re.S)
    assert point_match, "point 2 not found"
    point_html = point_match.group(1)
    # The plate's own from text references the thread (Jinja escapes ' to &#39;)
    assert "from F6&#39;s thread" in point_html
    # The suggestion shows once in the point: the plate replaces the action line
    assert "Remember (engineering)" not in point_html
    assert "Keep a replan ticket after any chain of moves." in point_html
    assert 'class="action"' not in point_html


def test_a_remember_point_with_no_memory_line_keeps_its_action(planning, db_path, serve):
    """A remember point whose action is not a memory line shows its action, no plate."""
    from runner.planner import RUNNER
    from runner.requests import BUILT

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(conn, thread["id"], RUNNER, NOW.isoformat(), BUILT)
        point = {
            "n": 2,
            "title": "Not a memory",
            "answer": "Fine.",
            "action": "Just do the plain thing",
            "outcome": "remember",
        }
        metrics.add_planner_message(
            conn, thread["id"], "lead", _at(timedelta(minutes=15)), "Reply.", points=[point]
        )

    _write(db_path, write)
    page = serve().get("/planning/f6").text
    point_match = re.search(r'<li class="point" data-point="2">(.*?)</li>', page, re.S)
    assert point_match, "point 2 not found"
    point_html = point_match.group(1)
    assert "Just do the plain thing" in point_html
    assert 'class="idea memory"' not in point_html


def test_a_remember_point_posts_kind_remember_with_the_point_id(planning, db_path, serve):
    """Assert what a Keep button posts: kind remember, the suggestion's id."""
    from html import unescape

    from runner.planner import RUNNER
    from runner.requests import BUILT

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(
            conn,
            thread["id"],
            RUNNER,
            NOW.isoformat(),
            BUILT,
        )
        remember_point = {
            "n": 3,
            "title": "A memory suggestion",
            "answer": "Let's keep this.",
            "action": "> Remember (engineering): Keep a replan ticket after any chain of moves.",
            "outcome": "remember",
        }
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            _at(timedelta(minutes=15)),
            "Here's my reply.",
            points=[remember_point],
        )

    _write(db_path, write)
    client = serve()
    page = client.get("/planning/f6").text

    # Extract the main button's hx-vals
    go_match = re.search(
        r'<button[^>]*class="btn go"[^>]*>[^<]*</button>',
        page,
        re.S,
    )
    assert go_match, "go button not found"
    button_block = go_match.group(0)
    vals_match = re.search(r"hx-vals='([^']*)'", button_block)
    assert vals_match, "hx-vals not found on button"
    vals = json.loads(unescape(vals_match.group(1)))
    assert vals["kind"] == "remember", f"kind should be 'remember', got {vals['kind']!r}"
    assert "/r1" in vals["subject"], f"suggestion id should contain /r1, got {vals['subject']!r}"


def test_two_remember_points_post_their_own_ids_as_the_memory_page_numbers_them(
    planning, db_path, serve
):
    """The review of F180: each plate of a reply had the id ``/r1``, so the second's Keep
    settled the first's suggestion on the Memory page."""
    from html import unescape

    from runner import memory

    said = {}

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        points = [
            {"n": 1, "title": "One", "action": "> Remember (you): answer from the code"},
            {"n": 2, "title": "Two", "action": "> Forget (engineering): Low ceremony"},
        ]
        points = [{**p, "answer": "", "outcome": "remember"} for p in points]
        said["id"] = metrics.add_planner_message(
            conn, thread["id"], "lead", _at(timedelta(minutes=15)), "Reply.", points=points
        )

    _write(db_path, write)
    page = serve().get("/planning/f6").text
    keeps = re.findall(r"<button[^>]*class=\"btn go\"[^>]*>[^<]*</button>", page, re.S)
    found = (re.search(r"hx-vals='([^']*)'", b) for b in keeps)
    posted = [json.loads(unescape(m[1])) for m in found if m]
    words = [(v["subject"], json.loads(v["value"])["verb"]) for v in posted]
    source = f"f6/m{said['id']}"
    assert words == [(f"{source}/r1", "remember"), (f"{source}/r2", "forget")]
    conn = metrics.open_db(db_path)
    try:
        waiting = [s.id for s in memory.waiting(conn, None, lambda sheet, key: [])]
    finally:
        conn.close()
    assert waiting == [f"{source}/r1", f"{source}/r2"]


def test_a_point_with_no_remember_outcome_looks_as_it_does_today(planning, db_path, serve):
    """A point with any other outcome looks as it does today: no memory plate rendered."""
    from runner.planner import RUNNER
    from runner.requests import BUILT

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(
            conn,
            thread["id"],
            RUNNER,
            NOW.isoformat(),
            BUILT,
        )
        # A regular point with outcome "info" (not remember)
        info_point = {
            "n": 4,
            "title": "Just info",
            "answer": "Nothing to remember here.",
            "action": "F5's notifications",
            "outcome": "info",
        }
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            _at(timedelta(minutes=15)),
            "Here's my reply.",
            points=[info_point],
        )

    _write(db_path, write)
    client = serve()
    page = client.get("/planning/f6").text

    # No memory plate class in the point
    point_match = re.search(r'<li class="point" data-point="4">(.*?)</li>', page, re.S)
    assert point_match, "point 4 not found"
    point_html = point_match.group(1)
    assert 'class="idea memory"' not in point_html, (
        "non-remember point should not have memory plate"
    )


def test_a_remember_point_with_non_memory_action_shows_action_without_plate(
    planning, db_path, serve
):
    """A remember point whose action is not a memory line shows its action as
    today, with no plate."""
    from runner.planner import RUNNER
    from runner.requests import BUILT

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(
            conn,
            thread["id"],
            RUNNER,
            NOW.isoformat(),
            BUILT,
        )
        # A remember point with an action that doesn't parse as a memory line
        remember_point = {
            "n": 5,
            "title": "A memory suggestion",
            "answer": "Let's keep this.",
            "action": "Not a memory line at all",
            "outcome": "remember",
        }
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            _at(timedelta(minutes=15)),
            "Here's my reply.",
            points=[remember_point],
        )

    _write(db_path, write)
    client = serve()
    page = client.get("/planning/f6").text

    # No memory plate class in the point
    point_match = re.search(r'<li class="point" data-point="5">(.*?)</li>', page, re.S)
    assert point_match, "point 5 not found"
    point_html = point_match.group(1)
    assert 'class="idea memory"' not in point_html, (
        "remember point with non-memory action should not have memory plate"
    )
    # The action text is shown as-is
    assert "Not a memory line at all" in point_html, "action text should appear in the point"


def _say_on_m4(
    db_path: Path, planning: int, who: str, ago: timedelta, words: str, *ids: str
) -> None:
    """A message on m4's thread as the planner stores it, a lead's listing drafts ``ids``."""
    drafts: list[dict[str, Any]] = [
        {
            "id": i,
            "kind": i,
            "title": i,
            "path": ".softfield/adr/0007-x.md" if i == "adr" else None,
            "key_points": [],
        }
        for i in ids
    ]

    def write(conn: sqlite3.Connection) -> None:
        thread = metrics.planner_thread(conn, planning, "m4", _at(timedelta(hours=6)))["id"]
        metrics.add_planner_message(conn, thread, who, _at(ago), words, proposals=drafts or None)

    _write(db_path, write)


def _plate_lines(plate: str) -> list[str]:
    """The words of the plate's lines, each without its time."""
    return [_text(li).split(" ", 1)[1] for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]


def test_an_owner_message_then_a_lead_reply_with_replan_gives_two_lines(planning, db_path, serve):
    """An owner message then a lead reply with a replan after the review give two lines,
    oldest first, the reply's line linking the replan as open, and D3's open-replan words."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "owner", timedelta(hours=1), "Looking good.")
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "I have a replan.", "replan")
    plate = _plate(_thread(serve(), "m4"))
    assert _plate_lines(plate) == [
        "You wrote “Looking good.”",
        "The lead replied I have a replan. Replan · open · 0 key points",
    ]
    assert f'<a href="/planning/m4/proposals/replan?project={PROJECT}">' in plate
    assert _stands(plate) == (
        "Still open, but the replan adds tickets: "
        "approve it and they are built before you sign off."
    )


def test_each_lead_line_shows_only_its_own_proposals(planning, db_path, serve):
    """Each lead line in the since-review plate links only the drafts of that lead message,
    not all the thread's (f180-03 fix)."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "lead", timedelta(hours=1), "I have a plan.", "plan")
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "I have a mockup.", "mockup")
    plate = _plate(_thread(serve(), "m4"))
    first, second = re.findall(r"<li[^>]*>.*?</li>", plate, re.S)
    assert re.findall(r"proposals/(\w+)", first) == ["plan"]
    assert re.findall(r"proposals/(\w+)", second) == ["mockup"]


def test_an_approved_adr_stays_on_its_line_and_the_review_stands(planning, db_path, serve):
    """A reply's draft the owner approved keeps its line, as approved (D2); an ADR adds no
    tickets, so the review stands with nothing left to approve."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "Here is the ADR.", "adr")

    def approve(conn: sqlite3.Connection) -> None:
        asked = metrics.add_request(
            conn, planning, "accept_adr", "m4", "7", _at(timedelta(minutes=20))
        )
        metrics.finish_request(conn, asked, _at(timedelta(minutes=10)), "accepted ADR 7")

    _write(db_path, approve)
    plate = _plate(_thread(serve(), "m4"))
    assert _plate_lines(plate) == [
        "The lead replied Here is the ADR. ADR · approved · 0 key points"
    ]
    assert _stands(plate) == "The review stands: an answer only, nothing new to approve."


@pytest.mark.parametrize("kind", ["replan", "plan"])
def test_an_approved_replan_since_the_review_says_its_tickets_come_first(
    planning, db_path, serve, kind
):
    """F180's case: the lead replied with a mock-up and a replan, the owner approved them, and
    the runner's approval note followed. Both drafts stay on the reply's line as approved, and
    the sign-off line says the new tickets are built first, "plan" for a plan (D3)."""
    _since_m4(db_path, planning, ("owner", timedelta(hours=2), "Should Keep say Forget?"))
    _say_on_m4(
        db_path,
        planning,
        "lead",
        timedelta(hours=1),
        "That suggestion is written in code terms, so I explain it below and recommend"
        " dropping it. I also planned what you asked for.",
        "mockup",
        kind,
    )

    def approve(conn: sqlite3.Connection) -> None:
        asked = metrics.add_request(
            conn, planning, "approve_plan", "m4", None, _at(timedelta(minutes=40))
        )
        metrics.finish_request(conn, asked, _at(timedelta(minutes=35)), "approved plan/m4")
        thread = metrics.planner_thread(conn, planning, "m4", _at(timedelta(hours=6)))["id"]
        metrics.add_planner_message(
            conn,
            thread,
            "lead",
            _at(timedelta(minutes=35)),
            "Approved by the owner on 2026-10-02: approved plan/m4: queued m4-05-a, m4-06-b",
        )

    _write(db_path, approve)
    plate = _plate(_thread(serve(), "m4"))
    reply = _plate_lines(plate)[1]
    assert "Mock-up · approved" in reply and f"{kind.capitalize()} · approved" in reply
    assert _stands(plate) == (
        f"The {kind} was approved: its tickets are built before you can sign off."
    )


def test_waiting_owner_shows_waiting_standing(planning, db_path, serve):
    """An owner message still waiting for the lead gives the waiting standing text, over an
    open replan's."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "A replan.", "replan")
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            planning,
            "plan_message",
            "m4",
            json.dumps({"text": "Still there?"}),
            _at(timedelta(minutes=5)),
        ),
    )
    plate = _plate(_thread(serve(), "m4"))
    assert _stands(plate) == (
        "Your message waits for the lead: the sign-off can wait for the answer."
    )


def test_messages_before_review_are_excluded(planning, db_path, serve):
    """Messages before the review time are excluded from the since-review plate."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "owner", timedelta(hours=5), "Before review.")
    _say_on_m4(db_path, planning, "owner", timedelta(hours=1), "After review.")
    assert _plate_lines(_plate(_thread(serve(), "m4"))) == ["You wrote “After review.”"]


def test_lead_reply_with_no_proposals_gives_answer_only(planning, db_path, serve):
    """A reply that only answers stays answer-only, though the thread's latest drafts, from
    before the review, are still open: they are not put on its line."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "lead", timedelta(hours=5), "An old plan.", "plan")
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "Just an answer.")
    html = _thread(serve(), "m4")
    plate = _plate(html)
    assert f"/planning/m4/proposals/plan?project={PROJECT}" in html  # still the thread's
    assert _plate_lines(plate) == ["The lead replied Just an answer."]
    assert "proposals/plan" not in plate
    assert _stands(plate) == "The review stands: an answer only, nothing new to approve."


def _since_m4(db_path: Path, planning: int, *messages: tuple[str, timedelta, str]) -> None:
    """m4 is ripe (its sheet stored, every ticket done): its review job ended 3 hours ago,
    then ``messages`` (author, how long ago, words) on its thread, the lead's last with a
    mock-up of 4 key points."""

    def write(conn: sqlite3.Connection) -> None:
        m4 = conn.execute("SELECT id FROM milestones WHERE key = 'm4'").fetchone()
        metrics.upsert_run(conn, planning, "20261002-140000", command="test")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-140000'").fetchone()
        job = metrics.start_job(
            conn,
            run["id"],
            ticket_id=None,
            milestone_id=m4["id"],
            role="review",
            agent=OPUS,
            attempt=1,
            started=_at(timedelta(hours=4)),
        )
        metrics.finish_job(conn, job, ended=_at(timedelta(hours=3)), outcome="done")
        thread = metrics.planner_thread(conn, planning, "m4", _at(timedelta(hours=6)))["id"]
        lead = [i for i, (who, _, _) in enumerate(messages) if who == "lead"]
        for i, (who, ago, words) in enumerate(messages):
            mockup: dict[str, Any] = {
                "id": "mockup",
                "kind": "mockup",
                "title": "A mock-up",
                "path": None,
                "key_points": ["a", "b", "c", "d"],
            }
            drafts = [mockup] if lead and i == lead[-1] else None
            metrics.add_planner_message(conn, thread, who, _at(ago), words, proposals=drafts)

    _write(db_path, write)


def _plate(html: str) -> str:
    found = re.search(r'<section class="since".*?</section>', html, re.S)
    assert found, "no since plate"
    return found[0]


def _stands(plate: str) -> str:
    """The whole of the plate's sign-off sentence, without its "Sign-off" label."""
    [said] = re.findall(r'<p class="stands"><b>Sign-off</b>(.*?)</p>', plate, re.S)
    return _text(said)


def test_a_ripe_cards_plate_lists_what_came_since_the_review_above_the_steps(
    planning, db_path, serve
):
    """F382 D4: in the card head, above "This card's steps", one line per message since the
    review, oldest first, with its time, who and words; the reply's draft links to its page
    with its state; a message from before the review has no line."""
    _since_m4(
        db_path,
        planning,
        ("owner", timedelta(hours=5), "Before the review."),
        ("owner", timedelta(hours=1), "Why Keep?"),
        ("lead", timedelta(minutes=30), "Keep means do it."),
    )
    html = _thread(serve(), "m4")
    header = html.split('<header id="card"', 1)[1].split("</header>", 1)[0]
    plate = _plate(header)
    assert header.index('class="since"') < header.index('id="card-steps"')
    lines = [_text(li) for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]
    assert len(lines) == 2
    assert re.fullmatch(r"\d\d:\d\d You wrote “Why Keep\?”", lines[0])
    assert re.fullmatch(
        r"\d\d:\d\d The lead replied Keep means do it\. Mock-up · open · 4 key points", lines[1]
    )
    assert f'<a href="/planning/m4/proposals/mockup?project={PROJECT}">' in plate
    head = _text(plate.split("<ol>")[0])
    assert re.fullmatch(r"Since the review reviewed today \d\d:\d\d", head)
    assert _stands(plate) == "The review stands; the new drafts wait for your approval."


def test_a_leads_first_sentence_over_120_is_cut_at_last_space_with_ellipsis(
    planning, db_path, serve
):
    """A lead reply whose first sentence exceeds 120 characters is cut at the last space
    before 120 and ends in "…"; the second sentence is not shown."""
    _since_m4(
        db_path,
        planning,
        (
            "lead",
            timedelta(hours=1),
            (
                "That suggestion is written in code terms, so I explain it below and "
                "recommend dropping it because it is too technical for the project team. "
                "I also planned what you asked for the factory."
            ),
        ),
    )
    plate = _plate(_thread(serve(), "m4"))
    lines = [_text(li) for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]
    assert len(lines) == 1
    assert re.fullmatch(
        (
            r"\d\d:\d\d The lead replied That suggestion is written in code terms, "
            r"so I explain it below and recommend dropping it because it is too "
            r"technical… Mock-up · open · 4 key points"
        ),
        lines[0],
    )


def test_a_lead_line_is_its_first_sentence_and_a_long_owner_message_is_cut(
    planning, db_path, serve
):
    """F382 D2: a reply's first sentence that fits shows whole, without "…" or the rest; an
    owner message over 120 characters is cut at the last space before 120, with "…"."""
    long = (
        "I read the replan and I am not sure the second ticket is needed, since the first one "
        "already moves the desk row and its words. Can you check?"
    )
    _since_m4(
        db_path,
        planning,
        ("owner", timedelta(hours=2), long),
        (
            "lead",
            timedelta(hours=1),
            "Yes, it can go! I folded its test into the first ticket. The replan is updated.",
        ),
    )
    assert _plate_lines(_plate(_thread(serve(), "m4"))) == [
        "You wrote “I read the replan and I am not sure the second ticket is needed, since the"
        " first one already moves the desk row and its…”",
        "The lead replied Yes, it can go! Mock-up · open · 4 key points",
    ]


def test_an_owner_message_of_120_characters_shows_whole(planning, db_path, serve):
    """An owner message of 120 characters or fewer shows in full, without "…"."""
    _since_m4(
        db_path,
        planning,
        (
            "owner",
            timedelta(hours=1),
            (
                "This is exactly one hundred twenty characters long and should "
                "display in full without any truncation. Please confirm now"
            ),
        ),
    )
    plate = _plate(_thread(serve(), "m4"))
    lines = [_text(li) for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]
    assert len(lines) == 1
    assert re.fullmatch(
        (
            "\\d\\d:\\d\\d You wrote \u201cThis is exactly one hundred twenty "
            "characters long and should display in full without any truncation. "
            "Please confirm now\u201d"
        ),
        lines[0],
    )


def test_every_lead_reply_since_the_review_keeps_its_own_drafts(planning, db_path, serve):
    """An earlier reply's drafts stay on its line, as replaced by the newer reply; one the
    owner approved before that reply stays approved; an answer has none."""
    _since_m4(db_path, planning)

    def write(conn: sqlite3.Connection) -> None:
        thread = metrics.planner_thread(conn, planning, "m4", _at(timedelta(hours=6)))["id"]

        def reply(ago: timedelta, words: str, *ids: str) -> None:
            drafts: list[dict[str, Any]] = [
                {
                    "id": i,
                    "kind": i,
                    "title": i,
                    "path": ".softfield/adr/0007-x.md" if i == "adr" else None,
                    "key_points": ["a"],
                }
                for i in ids
            ]
            metrics.add_planner_message(
                conn, thread, "lead", _at(ago), words, proposals=drafts or None
            )

        reply(timedelta(hours=2), "A plan and an ADR.", "plan", "adr")
        approval = metrics.add_request(
            conn, planning, "accept_adr", "m4", "7", _at(timedelta(minutes=90))
        )
        metrics.finish_request(conn, approval, _at(timedelta(minutes=80)), "accepted ADR 7")
        reply(timedelta(hours=1), "A mock-up.", "mockup")
        reply(timedelta(minutes=30), "Just an answer.")

    _write(db_path, write)
    plate = _plate(_thread(serve(), "m4"))
    lines = [_text(li) for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]
    assert [line.split(" ", 1)[1] for line in lines] == [
        "The lead replied A plan and an ADR. ADR · approved · 1 key point"
        " Plan · replaced by a newer reply · 1 key point",
        "The lead replied A mock-up. Mock-up · open · 1 key point",
        "The lead replied Just an answer.",
    ]
    assert _stands(plate) == "The review stands; the new drafts wait for your approval."


def test_with_nothing_since_the_review_the_plate_says_it_waits(planning, db_path, serve):
    """F382 D4: no message since the review: the plate's header and its one line, with no
    lines and no Read the reply link."""
    _since_m4(db_path, planning, ("owner", timedelta(hours=5), "Before the review."))
    plate = _plate(_thread(serve(), "m4"))
    assert re.fullmatch(
        r"Since the review reviewed today \d\d:\d\d Sign-off"
        r" Nothing since the review: it waits for your sign-off\.",
        _text(plate),
    )
    assert "<ol>" not in plate and "latest-reply" not in plate


@pytest.mark.parametrize(
    ("ago", "said"),
    [
        # NOW is 14:00 on 2 Oct in Paris; 23:30 UTC on 1 Oct is 01:30 there, the same day
        (timedelta(hours=12, minutes=30), "reviewed today 01:30"),
        (timedelta(days=4), "reviewed 28 Sep 14:00"),
    ],
)
def test_the_plate_says_the_reviews_local_day_when_not_today(
    paris, planning, db_path, serve, ago, said
):
    """F382 D4: the header's time is local, "today" by the local day, else with its day."""
    _since_m4(db_path, planning)

    def write(conn: sqlite3.Connection) -> None:
        conn.execute(
            "UPDATE jobs SET ended = ? WHERE role = 'review' AND milestone_id IN ("
            "  SELECT id FROM milestones WHERE key = 'm4')",
            (_at(ago),),
        )

    _write(db_path, write)
    plate = _plate(_thread(serve(), "m4"))
    assert _text(plate.split('<p class="stands">')[0]) == f"Since the review {said}"


def test_read_the_reply_jumps_to_the_leads_latest_message_only(planning, db_path, serve):
    """F382 D4: "Read the reply ↓" links to #latest-reply, which is the lead's latest message
    and no other; with only the owner's line since the review, there is no link."""
    _since_m4(
        db_path,
        planning,
        ("lead", timedelta(hours=5), "An older reply."),
        ("owner", timedelta(hours=1), "Why Keep?"),
        ("lead", timedelta(minutes=30), "The latest reply."),
    )
    html = _thread(serve(), "m4")
    assert '<a class="jump" href="#latest-reply">Read the reply ↓</a>' in _plate(html)
    [target] = re.findall(r'<article [^>]*id="latest-reply"[^>]*>.*?</article>', html, re.S)
    assert "The latest reply." in target and "An older reply." not in target


def test_with_only_the_owners_line_there_is_no_read_the_reply(planning, db_path, serve):
    _since_m4(
        db_path,
        planning,
        ("lead", timedelta(hours=5), "An older reply."),
        ("owner", timedelta(hours=1), "Why Keep?"),
    )
    html = _thread(serve(), "m4")
    assert "Why Keep?" in _text(_plate(html))
    assert "latest-reply" not in html


def test_an_owner_line_still_waiting_is_dashed(page, planning, db_path, serve):
    """F382: the owner's message still waiting for the lead is dashed in hazard, as its message
    is, and a line the lead already has is not."""
    _since_m4(db_path, planning, ("owner", timedelta(hours=1), "Why Keep?"))
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            planning,
            "plan_message",
            "m4",
            json.dumps({"text": "Still there?"}),
            _at(timedelta(minutes=5)),
        ),
    )
    url = serve()
    plate = _plate(_thread(url, "m4"))
    [waiting] = re.findall(r"<li data-waiting>.*?</li>", plate, re.S)
    # the waiting line carries the conversation's next_reply words; the other line none
    words = "after f1-04-live, any minute now"
    assert f"Next for the lead · {words}" in _text(_thread(url, "m4"))
    assert _text(waiting).split(" ", 1)[1] == f"You wrote “Still there?” {words}"
    assert _plate_lines(plate) == [
        "You wrote “Why Keep?”",
        f"You wrote “Still there?” {words}",
    ]
    assert _stands(plate) == (
        "Your message waits for the lead: the sign-off can wait for the answer."
    )
    open_page(page, url, "/planning/m4")
    hazard = page.evaluate(
        "() => { const p = document.createElement('p'); p.style.color = 'var(--hazard)';"
        " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; }"
    )
    sides = (
        "e => ['Top', 'Right', 'Bottom', 'Left'].map(s =>"
        " [getComputedStyle(e)[`border${s}Style`], getComputedStyle(e)[`border${s}Color`]])"
    )
    had, still = page.locator("section.since li").all()
    assert still.evaluate(sides) == [["dashed", hazard]] * 4
    assert "dashed" not in [style for style, _ in had.evaluate(sides)]


def test_no_plate_without_a_review_with_tickets_left_or_signing_off(planning, db_path, serve):
    """F382 D4: f6 has no review, f1 has tickets left, and m4 with its sign-off on its way
    shows none either."""
    _since_m4(db_path, planning, ("owner", timedelta(hours=1), "Why Keep?"))
    assert 'class="since"' in _thread(serve(), "m4")
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, "signoff", "m4", None, NOW.isoformat()),
    )
    for card in ("f6", "f1", "m4"):
        assert 'class="since"' not in _thread(serve(), card), card


def test_the_since_plate_fits_a_phone(page, planning, db_path, serve):
    """F382: at 390 px the plate, its drafts and a long word run off nothing."""
    _since_m4(
        db_path,
        planning,
        ("owner", timedelta(hours=1), "x" * 120),
        ("lead", timedelta(minutes=30), "A reply that runs on for a while about the plate."),
    )
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/m4")
    plate = page.locator("section.since")
    assert plate.is_visible()
    box = plate.bounding_box()
    assert box is not None and box["x"] >= 0 and box["x"] + box["width"] <= PHONE["width"]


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
