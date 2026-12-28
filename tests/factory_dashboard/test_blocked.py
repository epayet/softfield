"""Blocked tickets on the desk (F106, F471): each on its card's conversation, or on a red row of
its own, and what the lead was asked and answered (``get_blocked_info``, the ticket's page's
facts). Shared helpers stay in ``test_planning``; the page's buttons are ``test_tickets``'."""

import re
from datetime import timedelta
from html import unescape
from pathlib import Path
from typing import Any

import pytest

from factory_dashboard.blocked import BlockedFacts, get_blocked_info
from factory_dashboard.planning import desk, waiting_for_you
from runner import metrics
from tests.factory_dashboard.conftest import NOW, PROJECT, _at, open_page
from tests.factory_dashboard.test_planning import (
    FIRST,
    LOOK,
    SECOND,
    _desk_count,
    _group,
    _groups,
    _items,
    _page,
    _two_blocked,
    _write,
)

ON_ITS_WAY = {
    "queue": "Trying again at the runner's next pick",
    "set_aside": "Set aside at the runner's next pick",
}
BOARD = "f9-01-board"


def _block(db_path: Path, ticket: str, reason: str = "check-all failed") -> None:
    """``ticket`` blocked, with nothing said of it on any thread."""
    _write(
        db_path,
        lambda conn: metrics.upsert_owner_item(
            conn,
            metrics.upsert_project(conn, PROJECT),
            "blocked",
            ticket,
            text=f"{ticket} blocked: {reason}",
            created=_at(timedelta(hours=4)),
        ),
    )


def _ask(db_path: Path, kind: str, subject: str, value: str = "") -> None:
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            metrics.upsert_project(conn, PROJECT),
            kind,
            subject,
            value,
            _at(timedelta(seconds=5)),
        ),
    )


def _own_rows(db: Any) -> list[Any]:
    """The answers rows that are a blocked ticket with no conversation on the desk."""
    return [i for i in _group(db, "answers") if i.link.startswith("/tickets/")]


# --- the section is gone (F471 D4) ------------------------------------------------------------


def test_the_desk_has_no_blocked_section_and_none_of_its_buttons(planning, db_path, db, serve):
    _blocked_with_replan(db_path)
    _two_blocked(db_path)
    html = _page(serve())
    assert "blocked" not in [g.key for g in desk(db, PROJECT, NOW)]
    assert "desk-blocked" not in html
    text = unescape(html)
    assert "Blocked tickets" not in text
    for button in ("Try again as it is", "Set aside</button>", "Approve the lead's fix"):
        assert button not in text
    for name in (BOARD, FIRST, SECOND):
        assert f'id="try-again-{name}"' not in html and f'id="set-aside-{name}"' not in html
        assert f'id="approve-{name}"' not in html


def test_a_card_blocked_ticket_the_lead_answered_is_counted_once(planning, db_path, db, serve):
    """The conversation is already on the desk: its blocked ticket adds nothing to the count."""
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f9", _at(timedelta(minutes=5)))["id"],
            "lead",
            _at(timedelta(minutes=1)),
            "Raise the timeout.",
        ),
    )
    client = serve()
    before = _desk_count(_page(client))
    _block(db_path, BOARD)
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f9", _at(timedelta(minutes=5)))["id"],
            "runner",
            _at(timedelta(minutes=5)),
            LOOK,
        ),
    )
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f9", _at(timedelta(minutes=5)))["id"],
            "lead",
            _at(timedelta(seconds=30)),
            "Looked.",
        ),
    )
    assert _desk_count(_page(client)) == before
    assert _own_rows(db) == []
    assert [b.title for b in _f9_row(db).blocked] == [BOARD]


# --- a row of its own (F471 D3) ---------------------------------------------------------------


def test_blocked_bugs_get_red_rows_between_answered_and_dashed(planning, db_path, db, serve):
    """Oldest first, after the answered conversations and before the dashed ones, linking to
    the ticket's page, counted, with no star."""
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f12", _at(timedelta(minutes=5)))["id"],
            "owner",
            _at(timedelta(minutes=1)),
            "Why?",
        ),
    )
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "f12", "your message", NOW.isoformat()
        ),
    )
    client = serve()
    before = _desk_count(_page(client))
    _two_blocked(db_path)
    rows = _group(db, "answers")
    at = [i.link for i in rows].index(f"/tickets/{FIRST}")
    assert [(i.title, i.words, i.link) for i in rows[at : at + 2]] == [
        (FIRST, "blocked ticket · waiting on f12-03", f"/tickets/{FIRST}"),
        (SECOND, "blocked ticket · waiting on f12-03", f"/tickets/{SECOND}"),
    ]
    assert rows[:at] and not any(i.on_its_way for i in rows[:at])
    assert rows[at + 2 :] and all(i.on_its_way for i in rows[at + 2 :])
    assert {f"/tickets/{FIRST}", f"/tickets/{SECOND}"} <= {
        i.link for i in waiting_for_you(desk(db, PROJECT, NOW))
    }
    html = _page(client)
    assert _desk_count(html) == before + 2
    answers = _groups(html)["answers"]
    assert (f"/tickets/{FIRST}", FIRST) in _items(answers)
    assert re.search(rf'<a href="/tickets/{FIRST}\?[^"]*" class="desk-item is-blocked">', html)
    assert f"Star {FIRST}" not in html and f"Star {SECOND}" not in html


@pytest.mark.parametrize("why", ["archived", "no message about it"])
def test_a_cards_blocked_ticket_with_no_row_there_gets_its_own(planning, db_path, db, why):
    def write(conn: Any) -> None:
        thread = metrics.planner_thread(conn, planning, "f9", _at(timedelta(minutes=5)))["id"]
        if why == "archived":
            metrics.add_planner_message(conn, thread, "runner", _at(timedelta(minutes=5)), LOOK)
            metrics.add_planner_message(conn, thread, "lead", _at(timedelta(minutes=1)), "Done.")
            conn.execute(
                "UPDATE planner_threads SET archived = ? WHERE id = ?", (NOW.isoformat(), thread)
            )
            conn.commit()

    _block(db_path, BOARD)
    _write(db_path, write)
    assert [(i.title, i.words, i.on_its_way) for i in _own_rows(db)] == [
        (BOARD, "blocked ticket · check-all failed", False)
    ]
    assert all(i.blocked == () for i in _group(db, "answers"))


@pytest.mark.parametrize("kind", ["queue", "set_aside"])
def test_a_row_of_its_own_asked_for_is_on_its_way_and_leaves_the_count(
    planning, db_path, db, serve, kind
):
    _two_blocked(db_path)
    client = serve()
    before = _desk_count(_page(client))
    _ask(db_path, kind, SECOND)
    html = _page(client)
    assert _desk_count(html) == before - 1
    assert [(i.title, i.on_its_way, i.words) for i in _own_rows(db)] == [
        (FIRST, False, "blocked ticket · waiting on f12-03"),
        (SECOND, True, ON_ITS_WAY[kind]),
    ]
    assert re.search(
        rf'<a href="/tickets/{SECOND}\?[^"]*" class="desk-item is-blocked on-its-way-item">', html
    )


def test_a_resolved_blocked_ticket_does_not_show_on_the_desk(planning, db_path, db, serve):
    def write(conn: Any) -> None:
        item = metrics.upsert_owner_item(
            conn,
            metrics.upsert_project(conn, PROJECT),
            "blocked",
            "f1-03",
            text="f1-03 blocked: was waiting on something",
            created=_at(timedelta(hours=-4)),
        )
        metrics.resolve_owner_item(conn, item, NOW.isoformat())

    _write(db_path, write)
    assert "f1-03" not in _page(serve())
    assert _own_rows(db) == []


@pytest.mark.parametrize("asked", [False, True])
def test_a_row_of_its_own_has_the_fail_side(page, planning, db_path, serve, asked):
    _block(db_path, "bug-90-broken")
    if asked:
        _ask(db_path, "queue", "bug-90-broken")
    open_page(page, serve(), "/planning")
    row = page.locator(".desk-item.is-blocked")
    fail = page.evaluate(
        "() => { const e = document.body.appendChild(document.createElement('i'));"
        " e.style.color = 'var(--fail)'; return getComputedStyle(e).color; }"
    )
    assert row.evaluate("e => getComputedStyle(e).borderLeftColor") == fail
    assert row.evaluate("e => getComputedStyle(e).borderTopStyle") == (
        "dashed" if asked else "solid"
    )


# --- the lead looks at a blocked ticket (ADR 29 items 1 and 4, f106-04) ----------------------


REPLAN = {
    "id": "replan",
    "kind": "replan",
    "title": "F9: rework the board",
    "key_points": [{"n": 1, "title": "A"}],
}


def _blocked_with_a_fix(
    db_path: Path, text: str = "check-all failed", *, replied: bool = True, **reply: Any
) -> int:
    """f9-01-board blocked, the runner's look on F9's thread, and the lead's reply a minute ago
    (none yet unless ``replied``)."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            BOARD,
            text=f"{BOARD} blocked: {text}",
            created=_at(timedelta(hours=4)),
        )
        thread = metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(conn, thread, "runner", _at(timedelta(minutes=5)), LOOK)
        if replied:
            at = _at(timedelta(minutes=1))
            metrics.add_planner_message(conn, thread, "lead", at, "The fix.", **reply)
        return project
    finally:
        conn.close()


def _facts(db: Any, project: int, ticket: str = BOARD) -> BlockedFacts:
    facts = get_blocked_info(db, project, ticket)
    assert facts is not None
    return facts


@pytest.mark.parametrize("replied", [False, True])
def test_the_facts_say_whether_the_lead_has_replied(planning, db_path, db, replied):
    project = _blocked_with_a_fix(db_path, replied=replied)
    facts = _facts(db, project)
    assert (facts.fix_card, facts.lead_replied) == ("f9", replied)
    assert facts.fix_first_point is None and facts.fix_replan is None


def test_with_no_runner_message_the_reason_is_alone(planning, db_path, db):
    _block(db_path, "f1-01", "waiting on f12-03")
    facts = _facts(db, planning, "f1-01")
    assert (facts.reason, facts.fix_card) == ("waiting on f12-03", None)


def test_another_tickets_runner_message_does_not_count(planning, db_path, db):
    """A runner message about another ticket on the same thread doesn't count for this one."""
    _block(db_path, "f9-02-other", "waiting on f95-01")
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, planning, "f9", _at(timedelta(minutes=5)))["id"],
            "runner",
            _at(timedelta(minutes=5)),
            LOOK,
        ),
    )
    facts = _facts(db, planning, "f9-02-other")
    assert (facts.reason, facts.fix_card) == ("waiting on f95-01", None)


def test_the_facts_give_the_leads_first_point_and_its_replan(planning, db_path, db):
    project = _blocked_with_a_fix(
        db_path,
        points=[{"n": 1, "title": "What went wrong"}, {"n": 2, "title": "The limit is low"}],
        proposals=[{**REPLAN, "key_points": [{"n": 1}, {"n": 2}, {"n": 3}]}],
    )
    facts = _facts(db, project)
    assert facts.fix_first_point == "What went wrong"
    assert facts.fix_replan == {"title": "F9: rework the board", "key_points": 3}


def test_blocked_words_keep_what_follows_the_branch(planning, db_path, db):
    """As the runner writes it: only where the work is goes, the tickets behind it stay."""
    _blocked_with_a_fix(
        db_path,
        "the finished work failed check-all; its work is on task/f9-01-board"
        " · 1 ticket waits behind it",
    )
    assert [b.words for b in _f9_row(db).blocked] == [
        "the finished work failed check-all · 1 ticket waits behind it"
    ]


def test_the_facts_keep_the_jobs_words(planning, db_path, db):
    project = _blocked_with_a_fix(db_path, "it changed nothing\nThe page is gone.")
    facts = _facts(db, project)
    assert (facts.reason, facts.said) == ("it changed nothing", "The page is gone.")


def test_a_later_lead_message_leaves_the_fix_on_offer(planning, db_path, db):
    """The lead answers something else after the fix: an approval still reads the replan, so
    it stays on offer with its first point."""
    project = _blocked_with_a_fix(
        db_path, points=[{"n": 1, "title": "What went wrong"}], proposals=[REPLAN]
    )
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"],
            "lead",
            _at(timedelta(seconds=30)),
            "It runs after f8.",
            points=[{"n": 1, "title": "Your question"}],
        ),
    )
    facts = _facts(db, project)
    assert facts.fix_first_point == "What went wrong"
    assert facts.fix_replan is not None


@pytest.mark.parametrize(
    ("kind", "subject", "result"),
    [
        ("reject", "f9/replan", "rejected"),
        ("send_back", "f9/replan", "queued for the lead"),
        ("approve_plan", "f9", "approved plan/f9: queued nothing"),
    ],
)
def test_a_settled_replan_is_not_offered(planning, db_path, db, kind, subject, result):
    """Rejected, sent back or approved, with the item still open: the plan branch may be gone,
    so Approve would only be refused."""
    project = _blocked_with_a_fix(db_path, proposals=[REPLAN])

    def settle(conn: Any) -> None:
        request = metrics.add_request(conn, project, kind, subject, "", _at(timedelta(seconds=5)))
        metrics.finish_request(conn, request, _at(timedelta(seconds=1)), result)

    _write(db_path, settle)
    facts = _facts(db, project)
    assert facts.lead_replied
    assert facts.fix_replan is None


# --- f471-01: a blocked ticket marks its conversation -----------------------------------------


def _f9_row(db: Any) -> Any:
    return next(i for i in _group(db, "answers") if i.link == "/planning/f9")


def _f9_box(html: str) -> str:
    """F9's box in "Your answers wanted", which must be marked blocked."""
    for box in re.findall(r'<article class="desk-box[^"]*is-blocked.*?</article>', html, re.S):
        if 'href="/planning/f9?' in box:
            return str(box)
    raise AssertionError("no blocked box for F9")


def _lines(box: str) -> list[tuple[str, str]]:
    """Each blocked line of a box: its classes and what it says."""
    return [
        (classes, unescape(f"{head} | {words}"))
        for classes, head, words in re.findall(
            r'class="(blocked-line[^"]*)"><b>(.*?)</b><span>(.*?)</span></a>', box
        )
    ]


def _blocked_with_replan(db_path: Path, text: str = "check-all failed") -> tuple[int, int]:
    """f9-01-board blocked, the runner's look on F9's thread, and a lead reply with a replan.

    Returns (project_id, thread_id).
    """
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f9-01-board",
            text=f"f9-01-board blocked: {text}",
            created=_at(timedelta(hours=4)),
        )
        thread_id = metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(conn, thread_id, "runner", _at(timedelta(minutes=5)), LOOK)
        metrics.add_planner_message(
            conn,
            thread_id,
            "lead",
            _at(timedelta(minutes=1)),
            "Looking.",
            points=[{"n": 1, "title": "What went wrong"}],
            proposals=[
                {
                    "id": "replan",
                    "kind": "replan",
                    "title": "F9: rework the board",
                    "key_points": [{"n": 1, "title": "A"}],
                },
            ],
        )
        return project, thread_id
    finally:
        conn.close()


def test_a_blocked_ticket_with_replan_shows_on_its_card_in_answers(planning, db_path, db, serve):
    """With f9-01-board blocked for 'check-all failed', the runner's message on F9's thread
    and a lead's reply with a replan: F9's box in 'Your answers wanted' has the red side
    and one line: 'Blocked ticket', 'f9-01-board' and 'check-all failed', linking to the
    ticket's page; the replan's link is still there."""
    _blocked_with_replan(db_path)
    assert [(b.title, b.words, b.link) for b in _f9_row(db).blocked] == [
        ("f9-01-board", "check-all failed", "/tickets/f9-01-board")
    ]
    box = _f9_box(_page(serve()))
    assert _lines(box) == [("blocked-line", "Blocked ticket | f9-01-board · check-all failed")]
    assert 'href="/tickets/f9-01-board?' in box
    assert 'href="/planning/f9/proposals/' in box  # the replan's link
    assert box.index("desk-item") < box.index("blocked-line") < box.index('class="parts"')


def test_a_reply_with_no_proposal_gets_the_line_too(planning, db_path, db, serve):
    """A reply with no proposal: the card still gets the red side and the line."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f9-01-board",
            text="f9-01-board blocked: check-all failed",
            created=_at(timedelta(hours=4)),
        )
        thread = metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(conn, thread, "runner", _at(timedelta(minutes=5)), LOOK)
        metrics.add_planner_message(
            conn, thread, "lead", _at(timedelta(minutes=1)), "Raise the timeout."
        )
    finally:
        conn.close()
    box = _f9_box(_page(serve()))
    assert _lines(box) == [("blocked-line", "Blocked ticket | f9-01-board · check-all failed")]
    assert 'class="parts"' not in box


def test_while_the_lead_looks_the_box_is_dashed_and_not_counted(planning, db_path, db, serve):
    """While the lead is still looking, the box is dashed, has the line, and isn't counted."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f9-01-board",
            text="f9-01-board blocked: check-all failed",
            created=_at(timedelta(hours=4)),
        )
        thread = metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(conn, thread, "runner", _at(timedelta(minutes=5)), LOOK)
        metrics.queue_job(conn, project, "planner", "f9", "a ticket blocked on F9", NOW.isoformat())
    finally:
        conn.close()
    assert _f9_row(db).on_its_way
    assert _own_rows(db) == []
    box = _f9_box(_page(serve()))
    assert box.startswith('<article class="desk-box on-its-way is-blocked">')
    assert len(_lines(box)) == 1


def test_two_blocked_tickets_of_one_card_make_two_lines(planning, db_path, db, serve):
    """Two blocked tickets of one card make two lines in the one box."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for ticket, reason in [("f9-01-board", "check-all failed"), ("f9-02-other", "timeout")]:
            metrics.upsert_owner_item(
                conn,
                project,
                "blocked",
                ticket,
                text=f"{ticket} blocked: {reason}",
                created=_at(timedelta(hours=4)),
            )
        thread = metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"]
        for ticket in ("f9-01-board", "f9-02-other"):
            said = f"{ticket} blocked: look"
            metrics.add_planner_message(conn, thread, "runner", _at(timedelta(minutes=5)), said)
        metrics.add_planner_message(conn, thread, "lead", _at(timedelta(minutes=1)), "Done.")
    finally:
        conn.close()
    assert _lines(_f9_box(_page(serve()))) == [
        ("blocked-line", "Blocked ticket | f9-01-board · check-all failed"),
        ("blocked-line", "Blocked ticket | f9-02-other · timeout"),
    ]


@pytest.mark.parametrize("kind", ["queue", "set_aside"])
def test_after_a_press_on_the_ticket_the_line_is_dashed(planning, db_path, serve, kind):
    """After Try again or Set aside is asked, the line is dashed and says what is coming."""
    project, _ = _blocked_with_replan(db_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.add_request(conn, project, kind, "f9-01-board", "", NOW.isoformat())
    finally:
        conn.close()
    assert _lines(_f9_box(_page(serve()))) == [
        ("blocked-line on-its-way", f"Blocked ticket | f9-01-board · {ON_ITS_WAY[kind]}")
    ]


def test_another_cards_row_looks_as_today(planning, db_path, db):
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        other = metrics.planner_thread(conn, project, "f12", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(conn, other, "lead", _at(timedelta(minutes=1)), "Done.")
    finally:
        conn.close()
    _blocked_with_replan(db_path)
    rows = {i.link: i for i in _group(db, "answers")}
    assert rows["/planning/f12"].blocked == ()
    assert len(rows["/planning/f9"].blocked) == 1


def test_a_resolved_blocked_ticket_looks_normal(planning, db_path, db, serve):
    """A row whose blocked ticket is resolved looks as today."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        item_id = metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f9-01-board",
            text="f9-01-board blocked: was fixed",
            created=_at(timedelta(hours=-4)),
        )
        metrics.add_planner_message(
            conn,
            metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"],
            "lead",
            _at(timedelta(minutes=1)),
            "Done.",
        )
        metrics.resolve_owner_item(conn, item_id, NOW.isoformat())
    finally:
        conn.close()
    assert _f9_row(db).blocked == ()
    assert "is-blocked" not in _page(serve())


def test_on_a_phone_a_long_ticket_name_wraps_in_a_44px_line(page, planning, db_path, serve):
    """At 390 px the page doesn't scroll sideways, and the line is at least 44 px high."""
    project, thread_id = _blocked_with_replan(db_path)
    conn = metrics.open_db(db_path)
    try:
        ticket = "f9-02-" + "averylongticketname" * 6
        text = f"{ticket} blocked: x"
        metrics.upsert_owner_item(
            conn, project, "blocked", ticket, text=text, created=_at(timedelta())
        )
        metrics.add_planner_message(conn, thread_id, "runner", _at(timedelta(minutes=5)), text)
    finally:
        conn.close()
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, serve(), "/planning")
    lines = page.locator(".blocked-line")
    assert lines.count() == 2
    for line in lines.all():
        assert line.bounding_box()["height"] >= 44
        assert line.evaluate("e => e.scrollWidth <= e.clientWidth")
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390


@pytest.mark.parametrize("starred", [False, True])
def test_the_left_side_colour_is_fail_token(page, planning, db_path, serve, starred):
    """The box's left side is the ``--fail`` colour, starred too, and a star keeps its stamp."""
    _, thread_id = _blocked_with_replan(db_path)
    if starred:
        conn = metrics.open_db(db_path)
        try:
            metrics.set_thread_starred(conn, thread_id, NOW.isoformat())
        finally:
            conn.close()
    open_page(page, serve(), "/planning")
    box = page.locator(".desk-box.is-blocked")
    fail = page.evaluate(
        "() => { const e = document.body.appendChild(document.createElement('i'));"
        " e.style.color = 'var(--fail)'; return getComputedStyle(e).color; }"
    )
    assert box.evaluate("e => getComputedStyle(e).borderLeftColor") == fail
    assert box.locator(".star-stamp").count() == int(starred)
