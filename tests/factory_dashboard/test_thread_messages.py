"""A thread's messages (f6-07, f14-03, f37): what one shows, the lead's points and their links,
the latest exchange over Earlier, and a waiting message's edit and cancel. The helpers the
page's tests also use stay in ``test_thread``."""

import json
import re
import sqlite3
from datetime import timedelta
from pathlib import Path

from runner import metrics
from runner.threads import _plan_message
from tests.factory_dashboard.conftest import (
    NOW,
    _at,
    open_page,
    requests_until,
    watch_requests,
)
from tests.factory_dashboard.test_coming import ASKED, PNG, _asked_changes
from tests.factory_dashboard.test_planning import (
    _SEVEN_POINTS,
    MESSAGE,
    _finished,
    _page,
    _points,
    _seven_points,
    _text,
    _thread,
    _values,
    _write,
)
from tests.factory_dashboard.test_thread import (
    _dashed_links,
    _note_box,
    _said,
    _shown,
)
from tests.layout import PHONE, layout_problems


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


# --- a waiting message is edited or cancelled on its thread (f14-03) --------------------------

SENT = "Sent · the runner picks it up at its next pick"
CHANGED = "changed · the runner picks it up at its next pick"
CANCELLING = "cancelling at the runner's next pick"
COMMENTED = json.dumps({"text": "Make it calm.", "comments": {"2": 'Say "how".'}})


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


def test_a_reply_with_a_remember_point_shows_the_memory_plate_inside_that_point(
    planning, db_path, serve
):
    """A lead reply's point whose outcome is remember shows its line as the memory plate,
    with Keep and Drop, inside that point."""
    from runner.approvals import BUILT
    from runner.planner import RUNNER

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
    assert "<summary>Drop…</summary>" in point_html, "Drop… fold not found"
    assert ">Drop it</button>" in point_html, "Drop it button not found"


def test_a_dropped_remember_point_says_why_on_the_thread(planning, db_path, serve):
    """F435 D5: the thread's plate, once dropped, is declined and says the reason."""
    from runner import memory

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        point = {
            "n": 1,
            "title": "A memory suggestion",
            "answer": "Let's keep this.",
            "action": "> Remember (engineering): Keep a replan ticket.",
            "outcome": "remember",
        }
        said = metrics.add_planner_message(
            conn, thread["id"], "lead", _at(timedelta(minutes=15)), "Reply.", points=[point]
        )
        value = {
            "keep": False,
            "verb": "remember",
            "scope": "engineering",
            "text": "Keep a replan ticket.",
            "why": "too narrow",
        }
        rid = metrics.add_request(
            conn, planning, memory.REMEMBER, f"f6/m{said}/r1", json.dumps(value), NOW.isoformat()
        )
        metrics.finish_request(conn, rid, NOW.isoformat(), memory.DROPPED)

    _write(db_path, write)
    page = serve().get("/planning/f6").text
    assert 'class="idea memory declined"' in page
    assert '<span class="verdict">Dropped<q>“too narrow”</q></span>' in page
    assert ">Drop it</button>" not in page


def test_a_remember_point_says_its_source_on_the_thread(planning, db_path, serve):
    """The memory plate on a thread point says where it came from: the thread's name."""
    from runner.approvals import BUILT
    from runner.planner import RUNNER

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
    # On a thread the "from …" is plain words, not a link
    from_span = re.search(r'<span class="from">(.*?)</span>', point_html, re.S)
    assert from_span, "from span not found"
    assert "<a href=" not in from_span[1], "from should not be a link on a thread"
    assert "from F6&#39;s thread" in from_span[1]
    # The suggestion shows once in the point: the plate replaces the action line
    assert "Remember (engineering)" not in point_html
    assert "Keep a replan ticket after any chain of moves." in point_html
    assert 'class="action"' not in point_html


def test_a_remember_point_with_no_memory_line_keeps_its_action(planning, db_path, serve):
    """A remember point whose action is not a memory line shows its action, no plate."""
    from runner.approvals import BUILT
    from runner.planner import RUNNER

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

    from runner.approvals import BUILT
    from runner.planner import RUNNER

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
    from runner.approvals import BUILT
    from runner.planner import RUNNER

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
    from runner.approvals import BUILT
    from runner.planner import RUNNER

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


def _send(conn: sqlite3.Connection, project: int, text: str, *names: str) -> int:
    """The owner's message on f6, with a file of each name."""
    files = [
        metrics.OwnerFile(n, "image/png" if n.endswith(".png") else "text/plain", PNG)
        for n in names
    ]
    said = {"text": text, "comments": {}}
    at = _at(timedelta(minutes=5))
    return metrics.add_request_with_files(conn, project, "plan_message", "f6", said, files, at)


def _files_by_message(html: str) -> dict[str, list[tuple[str, str]]]:
    """Each owner's message by its words: the id and look of each file it shows."""
    found = {}
    for article in re.findall(r'<article class="message".*?</article>', html, re.S):
        if said := re.search(r'<p class="said[^"]*">(.*?)</p>', article, re.S):
            found[said[1]] = re.findall(r'href="/files/(\d+)" class="(\w+)"', article)
    return found


def test_a_waiting_message_with_files_shows_a_thumb_and_a_chip(planning, db_path, serve):
    _write(db_path, lambda conn: _send(conn, planning, "Look at this", "top.png", "run.log"))
    html = _thread(serve(), "f6")
    shown = _files_by_message(html)
    assert shown == {"Looks good.": [], "Look at this": [("1", "thumb"), ("2", "chip")]}
    assert '<img src="/files/1" alt="top.png"' in html
    chip = (
        f'<b>LOG</b><span class="fname">run.log</span><span class="fsize">{len(PNG)} bytes</span>'
    )
    assert chip in html


def test_a_planted_cards_first_message_shows_its_plants_files(planning, db_path, serve):
    """The runner writes that message itself, naming the files that came with the plant."""

    def write(conn: sqlite3.Connection) -> None:
        file, at = metrics.OwnerFile("top.png", "image/png", PNG), NOW.isoformat()
        said = {"text": "Blue ducks"}
        metrics.add_request_with_files(conn, planning, "plant", None, said, [file], at)
        words = json.dumps({"text": "Blue ducks", "comments": {}, "files": [1]})
        asked = metrics.add_request(conn, planning, "plan_message", "f6", words, at)
        row = metrics.find_request(conn, asked)
        assert row is not None
        metrics.finish_request(conn, asked, at, _plan_message(conn, planning, NOW, row))

    _write(db_path, write)
    shown = _files_by_message(_thread(serve(), "f6"))
    assert shown == {"Looks good.": [], "Blue ducks": [("1", "thumb")]}


def test_a_message_whose_request_is_done_still_shows_its_files(planning, db_path, serve):
    """Three messages one pick took, at one time: each keeps its own files, one with none."""

    def write(conn: sqlite3.Connection) -> None:
        asked = [
            _send(conn, planning, "First", "top.png"),
            metrics.add_request(
                conn,
                planning,
                "plan_message",
                "f6",
                json.dumps({"text": "Second"}),
                _at(timedelta(minutes=4)),
            ),
            _send(conn, planning, "Third", "run.log"),
        ]
        for request_id in asked:
            row = metrics.find_request(conn, request_id)
            assert row is not None
            result = _plan_message(conn, planning, NOW, row)
            metrics.finish_request(conn, request_id, NOW.isoformat(), result)

    _write(db_path, write)
    html = _thread(serve(), "f6")
    assert "data-waiting" not in html
    assert _files_by_message(html) == {
        "Looks good.": [],
        "First": [("1", "thumb")],
        "Second": [],
        "Third": [("2", "chip")],
    }
