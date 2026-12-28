"""Blocked tickets on the desk (F106, F170): the group, Try again or Set aside, the lead's
look and the fix it offers. Shared helpers stay in ``test_planning``."""

import json
import re
from datetime import timedelta
from html import escape, unescape
from pathlib import Path
from typing import Any

import pytest

from factory_dashboard.planning import desk
from runner import metrics
from tests.factory_dashboard.conftest import NOW, PROJECT, _at, open_page
from tests.factory_dashboard.test_planning import (
    FIRST,
    LOOK,
    SECOND,
    _desk_count,
    _finished,
    _group,
    _groups,
    _items,
    _page,
    _two_blocked,
    _write,
)


def test_two_blocked_tickets_appear_second_on_the_desk_with_their_ids_and_reason(
    planning, db_path, db, serve
):
    """Two open blocked rows: the desk's second group is "Blocked tickets" with two items,
    oldest first, each titled with its own ticket's id and worded with its own reason, each
    linking to its ticket's page."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f1-01",
            text="f1-01 blocked: waiting on f12-03",
            created=_at(timedelta(hours=4)),
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f1-02",
            text="f1-02 blocked: waiting on f95-01",
            created=_at(timedelta(hours=2)),
        )
    finally:
        conn.close()
    html = _page(serve())
    groups = _groups(html)
    assert "blocked" in groups
    blocked_markup = groups["blocked"]
    assert "Blocked tickets" in blocked_markup
    items = _items(blocked_markup)
    assert len(items) == 2
    assert items[0] == ("/tickets/f1-01", "f1-01")
    assert items[1] == ("/tickets/f1-02", "f1-02")
    blocked_group_items = _group(db, "blocked")
    assert len(blocked_group_items) == 2
    blocked_group = next(g for g in desk(db, PROJECT, NOW) if g.key == "blocked")
    assert (blocked_group.key, blocked_group.name, blocked_group.color) == (
        "blocked",
        "Blocked tickets",
        "--hazard",
    )
    assert [i.title for i in blocked_group.items] == ["f1-01", "f1-02"]
    assert [i.words for i in blocked_group.items] == [
        "waiting on f12-03",
        "waiting on f95-01",
    ]
    assert [i.link for i in blocked_group.items] == ["/tickets/f1-01", "/tickets/f1-02"]


def test_a_resolved_blocked_ticket_does_not_show_on_the_desk(planning, db_path, db, serve):
    """A resolved blocked row is not on the desk."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        item_id = metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f1-03",
            text="f1-03 blocked: was waiting on something",
            created=_at(timedelta(hours=-4)),
        )
        metrics.resolve_owner_item(conn, item_id, NOW.isoformat())
    finally:
        conn.close()
    html = _page(serve())
    groups = _groups(html)
    blocked_markup = groups.get("blocked", "")
    assert "f1-03" not in blocked_markup
    blocked_group = next(g for g in desk(db, PROJECT, NOW) if g.key == "blocked")
    assert blocked_group.items == []


def test_no_open_blocked_tickets_means_empty_group_and_no_heading(planning, db_path, db, serve):
    """With no open blocked rows, the group is empty and /planning doesn't show its heading."""
    html = _page(serve())
    groups = _groups(html)
    blocked_markup = groups.get("blocked", "")
    assert "Blocked tickets" not in blocked_markup
    blocked_group = next(g for g in desk(db, PROJECT, NOW) if g.key == "blocked")
    assert blocked_group.items == []


# --- Try again or Set aside a blocked ticket (F106 D3) --------------------------------------

ON_ITS_WAY = {
    "queue": "Trying again at the runner's next pick",
    "set_aside": "Set aside at the runner's next pick",
}


def _blocked_item(html: str, ticket: str) -> str:
    found = re.search(
        rf'<article class="blocked-ticket" id="blocked-{ticket}".*?</article>', html, re.S
    )
    assert found, ticket
    return found[0]


@pytest.mark.parametrize(("button", "kind"), [("try-again", "queue"), ("set-aside", "set_aside")])
def test_a_blocked_tickets_button_asks_for_it_by_its_id_and_shows_it_on_its_way(
    page, planning, db_path, serve, button, kind
):
    """Pressed on the second of two blocked tickets: one request of its kind naming that
    ticket; the item shows on its way at once, without buttons; the first keeps both."""
    _two_blocked(db_path)
    open_page(page, serve(), "/planning")
    page.click(f"#{button}-{SECOND}")
    item = page.locator(f"#blocked-{SECOND}")
    item.locator(f"text={ON_ITS_WAY[kind]}").wait_for()
    edge = "e => getComputedStyle(e).borderLeftStyle"
    assert item.locator("a").evaluate(edge) == "dashed"
    assert not page.locator(f"#try-again-{SECOND}").is_visible()
    assert not page.locator(f"#set-aside-{SECOND}").is_visible()
    page.wait_for_selector(f"#blocked-status-{SECOND} >> text=Asked")
    assert page.locator(f"#try-again-{FIRST}").is_visible()
    assert page.locator(f"#set-aside-{FIRST}").is_visible()
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute(
            "SELECT kind, subject FROM owner_requests WHERE kind IN ('queue', 'set_aside')"
        ).fetchall()
        assert [(r["kind"], r["subject"]) for r in rows] == [(kind, SECOND)]
    finally:
        conn.close()


@pytest.mark.parametrize("kind", ["queue", "set_aside"])
def test_a_blocked_ticket_asked_for_is_on_its_way_and_leaves_the_count(
    planning, db_path, db, serve, kind
):
    """An open request for the second ticket: dashed, its words, no button, one fewer in the
    desk's heading; the first ticket keeps its buttons. A finished request changes nothing."""
    _two_blocked(db_path)
    client = serve()
    before = _desk_count(_page(client))
    _finished(db_path, planning, kind, FIRST, None, "done")  # done: the first still waits
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, kind, SECOND, None, NOW.isoformat()),
    )
    html = _page(client)
    assert _desk_count(html) == before - 1
    blocked = _groups(html)["blocked"]
    assert _items(blocked)[1] == (f"/tickets/{SECOND}", SECOND)
    assert f'id="blocked-{SECOND}"' not in html
    second = blocked.split(f'href="/tickets/{SECOND}', 1)[1].split("</a>", 1)[0]
    assert "on-its-way-item" in second
    assert ON_ITS_WAY[kind] in unescape(second)
    assert f"try-again-{SECOND}" not in html and f"set-aside-{SECOND}" not in html
    first = _blocked_item(html, FIRST)
    assert f'id="try-again-{FIRST}"' in first and f'id="set-aside-{FIRST}"' in first
    group = next(g for g in desk(db, PROJECT, NOW) if g.key == "blocked")
    assert [(i.title, i.on_its_way, i.words) for i in group.items] == [
        (FIRST, False, "waiting on f12-03"),
        (SECOND, True, ON_ITS_WAY[kind]),
    ]


# --- the lead looks at a blocked ticket (ADR 29 items 1 and 4, f106-04) ----------------------


def _blocked_words(db, project_id):
    """Return the blocked group's items' words."""
    blocked_group = next(g for g in desk(db, PROJECT, NOW) if g.key == "blocked")
    return [i.words for i in blocked_group.items]


def test_runner_message_only_says_lead_is_looking(planning, db_path, db, serve):
    """Runner message on F9's thread without a lead follow-up: the words are the reason, and
    the plate says the lead is reading."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f9-01-board",
            text="f9-01-board blocked: check-all failed; the work is on task/f9-01-board",
            created=_at(timedelta(hours=4)),
        )
        thread = metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(conn, thread, "runner", _at(timedelta(minutes=5)), LOOK)
    finally:
        conn.close()
    assert _blocked_words(db, project) == ["check-all failed"]
    [item] = _group(db, "blocked")
    assert item.fix_card == "f9"
    assert item.fix_first_point is None
    assert item.fix_replan is None
    html = _page(serve())
    assert "The lead is reading the work and its logs" in html
    assert 'id="approve-f9-01-board"' not in html


def test_runner_message_then_lead_says_waits_on_thread(planning, db_path, db, serve):
    """Runner message followed by a lead message with no points on F9's thread: the words are
    the reason, and the plate says the lead's fix waits on F9's thread."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f9-01-board",
            text="f9-01-board blocked: check-all failed; the work is on task/f9-01-board",
            created=_at(timedelta(hours=4)),
        )
        thread = metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(conn, thread, "runner", _at(timedelta(minutes=5)), LOOK)
        metrics.add_planner_message(
            conn, thread, "lead", _at(timedelta(minutes=1)), "I'll take a look."
        )
    finally:
        conn.close()
    assert _blocked_words(db, project) == ["check-all failed"]
    [item] = _group(db, "blocked")
    assert item.fix_card == "f9"
    assert item.fix_first_point is None
    assert item.fix_replan is None
    html = _page(serve())
    assert "The lead's fix waits on" in html
    assert "F9's thread" in html
    assert "The lead is reading the work" not in html


def test_no_runner_message_words_unchanged(planning, db_path, db):
    """No runner message on the card: words stay as the reason alone."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f1-01",
            text="f1-01 blocked: waiting on f12-03",
            created=_at(timedelta(hours=4)),
        )
    finally:
        conn.close()
    assert _blocked_words(db, project) == ["waiting on f12-03"]


def test_another_tickets_runner_message_does_not_count(planning, db_path, db):
    """A runner message about another ticket on the same thread doesn't count for this one."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f9-02-other",
            text="f9-02-other blocked: waiting on f95-01",
            created=_at(timedelta(hours=4)),
        )
        thread = metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(
            conn,
            thread,
            "runner",
            _at(timedelta(minutes=5)),
            "f9-01-board blocked: check-all failed. Its work is on task/f9-01-board.",
        )
    finally:
        conn.close()
    assert _blocked_words(db, project) == ["waiting on f95-01"]


# --- blocked ticket with lead's fix (f170-03) ------------------------------------------------


def test_blocked_ticket_with_replan_shows_approve_button(planning, db_path, db, serve):
    """A blocked f9-01-board whose card's thread has the runner's look then a lead reply with
    a replan "F9: rework the board" of 3 key points, first point "What went wrong: the test
    run was cut": the item shows that first point, "F9: rework the board · 3 key points",
    a link to /planning/f9, and an "Approve the lead's fix" button posting approve_plan with
    subject f9."""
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
        metrics.add_planner_message(
            conn,
            thread,
            "runner",
            _at(timedelta(minutes=5)),
            "f9-01-board blocked: check-all failed. Its work is on task/f9-01-board.",
        )
        metrics.add_planner_message(
            conn,
            thread,
            "lead",
            _at(timedelta(minutes=1)),
            "Looking.",
            points=[
                {
                    "n": 1,
                    "title": "What went wrong: the test run was cut",
                    "text": "Cut by timeout.",
                },
                {"n": 2, "title": "The runner's limit is too low", "text": "Raise it."},
                {
                    "n": 3,
                    "title": "The fix is to raise the gate timeout",
                    "text": "Update project.toml.",
                },
            ],
            proposals=[
                {
                    "id": "replan",
                    "kind": "replan",
                    "title": "F9: rework the board",
                    "key_points": [
                        {"n": 1, "title": "A"},
                        {"n": 2, "title": "B"},
                        {"n": 3, "title": "C"},
                    ],
                },
            ],
        )
    finally:
        conn.close()
    blocked_group = next(g for g in desk(db, PROJECT, NOW) if g.key == "blocked")
    [item] = blocked_group.items
    assert item.fix_card == "f9"
    assert item.fix_first_point == "What went wrong: the test run was cut"
    assert item.fix_replan is not None
    assert item.fix_replan["title"] == "F9: rework the board"
    assert item.fix_replan["key_points"] == 3
    html = _page(serve())
    assert "Approve the lead's fix" in html
    assert "What went wrong: the test run was cut" in html
    assert "F9: rework the board · 3 key points" in html
    assert re.search(r'href="/planning/f9\?', html)  # the project goes with it
    assert re.search(r'id="approve-f9-01-board"[^>]*class="btn go"', html)
    assert re.search(r'id="try-again-f9-01-board"[^>]*class="btn plain"', html)
    assert re.search(r'id="set-aside-f9-01-board"[^>]*class="btn plain"', html)
    approve_btn = re.search(
        r'<button[^>]*id="approve-f9-01-board"[^>]*hx-vals=\'([^\']*)\'',
        html,
    )
    assert approve_btn
    vals = json.loads(unescape(approve_btn[1]))
    assert vals["kind"] == "approve_plan"
    assert vals["subject"] == "f9"
    # "Try again as it is" posts queue for the ticket
    try_again_btn = re.search(
        r'<button[^>]*id="try-again-f9-01-board"[^>]*hx-vals=\'([^\']*)\'',
        html,
    )
    assert try_again_btn
    vals = json.loads(unescape(try_again_btn[1]))
    assert vals["kind"] == "queue"
    assert vals["subject"] == "f9-01-board"
    # "Set aside" button present
    assert "set-aside-f9-01-board" in html


def test_blocked_with_look_no_lead_reply_shows_reading_message(planning, db_path, db, serve):
    """With the look but no lead reply yet: "The lead is reading the work and its logs;
    its fix comes here", no Approve button."""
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
        metrics.add_planner_message(
            conn,
            thread,
            "runner",
            _at(timedelta(minutes=5)),
            "f9-01-board blocked: check-all failed. Its work is on task/f9-01-board.",
        )
    finally:
        conn.close()
    blocked_group = next(g for g in desk(db, PROJECT, NOW) if g.key == "blocked")
    [item] = blocked_group.items
    assert item.fix_card == "f9"
    assert item.fix_first_point is None
    assert item.fix_replan is None
    html = _page(serve())
    assert "The lead is reading the work and its logs" in html
    assert 'id="approve-f9-01-board"' not in html


def test_blocked_with_lead_reply_no_replan_shows_fix_plate(planning, db_path, db, serve):
    """A lead reply with no replan: no Approve button, the plate says the lead's fix waits
    on F9's thread, with its link."""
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
        metrics.add_planner_message(
            conn,
            thread,
            "runner",
            _at(timedelta(minutes=5)),
            "f9-01-board blocked: check-all failed. Its work is on task/f9-01-board.",
        )
        metrics.add_planner_message(
            conn,
            thread,
            "lead",
            _at(timedelta(minutes=1)),
            "I'll fix it.",
            points=[
                {"n": 1, "title": "Raise the timeout", "text": "Update project.toml."},
            ],
        )
    finally:
        conn.close()
    blocked_group = next(g for g in desk(db, PROJECT, NOW) if g.key == "blocked")
    [item] = blocked_group.items
    assert item.fix_card == "f9"
    assert item.fix_first_point == "Raise the timeout"
    assert item.fix_replan is None
    assert item.lead_replied is True
    html = _page(serve())
    assert "The lead's fix" in html
    assert "raise the timeout" in html.lower() or "Raise the timeout" in html
    assert "F9's thread" in html
    assert 'id="approve-f9-01-board"' not in html


def test_blocked_bug_ticket_keeps_standard_buttons(planning, db_path, db, serve):
    """A blocked bug ticket: "Try again" and "Set aside" as today."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            "f1-01",
            text="f1-01 blocked: waiting on f12-03",
            created=_at(timedelta(hours=4)),
        )
    finally:
        conn.close()
    blocked_group = next(g for g in desk(db, PROJECT, NOW) if g.key == "blocked")
    [item] = blocked_group.items
    assert item.fix_card is None
    assert item.fix_first_point is None
    assert item.fix_replan is None
    html = _page(serve())
    assert re.search(r'id="try-again-f1-01"[^>]*class="btn go".*?>Try again</button>', html, re.S)
    assert re.search(
        r'id="set-aside-f1-01"[^>]*class="btn plain".*?>Set aside</button>', html, re.S
    )
    assert "Try again as it is" not in html


def test_approve_shows_item_on_its_way(page, planning, db_path, serve):
    """Pressing Approve shows the item on its way at once, dashed orange, its buttons gone."""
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
        metrics.add_planner_message(
            conn,
            thread,
            "runner",
            _at(timedelta(minutes=5)),
            "f9-01-board blocked: check-all failed. Its work is on task/f9-01-board.",
        )
        metrics.add_planner_message(
            conn,
            thread,
            "lead",
            _at(timedelta(minutes=1)),
            "Looking.",
            points=[
                {
                    "n": 1,
                    "title": "What went wrong: the test run was cut",
                    "text": "Cut by timeout.",
                },
            ],
            proposals=[
                {
                    "id": "replan",
                    "kind": "replan",
                    "title": "F9: rework the board",
                    "key_points": [{"n": 1, "title": "A"}],
                },
            ],
        )
    finally:
        conn.close()
    open_page(page, serve(), "/planning")
    page.click("#approve-f9-01-board")
    item = page.locator("#blocked-f9-01-board")
    item.locator("text=Approving the lead's fix at the runner's next pick").wait_for()
    link = item.locator("a[href^='/tickets/']")
    assert link.evaluate("e => getComputedStyle(e).borderLeftStyle") == "dashed"
    assert not page.locator("#approve-f9-01-board").is_visible()
    assert not page.locator("#try-again-f9-01-board").is_visible()
    assert not page.locator("#set-aside-f9-01-board").is_visible()
    # Fix plate hidden
    assert not page.locator("#blocked-f9-01-board .fix").is_visible()


# --- what stands of the lead's fix on the desk (f170 review) ------------------------------------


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
            "f9-01-board",
            text=f"f9-01-board blocked: {text}",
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


def test_blocked_words_keep_what_follows_the_branch(planning, db_path, db):
    """As the runner writes it: only where the work is goes, the tickets behind it stay."""
    project = _blocked_with_a_fix(
        db_path,
        "the finished work failed check-all; its work is on task/f9-01-board"
        " · 1 ticket waits behind it",
    )
    assert _blocked_words(db, project) == [
        "the finished work failed check-all · 1 ticket waits behind it"
    ]


def test_an_open_approve_keeps_the_blocked_item_on_its_way(planning, db_path, db, serve):
    """The page drawn again after Approve: on its way, no button to press a second time."""
    project = _blocked_with_a_fix(db_path, proposals=[REPLAN])
    conn = metrics.open_db(db_path)
    try:
        metrics.add_request(conn, project, "approve_plan", "f9", "", _at(timedelta(seconds=5)))
    finally:
        conn.close()
    [item] = _group(db, "blocked")
    assert item.on_its_way
    assert item.words == "Approving the lead's fix at the runner's next pick"
    assert 'id="approve-f9-01-board"' not in _page(serve())


def test_another_cards_approve_leaves_the_blocked_item_alone(planning, db_path, db):
    project = _blocked_with_a_fix(db_path, proposals=[REPLAN])
    conn = metrics.open_db(db_path)
    try:
        metrics.add_request(conn, project, "approve_plan", "f8", "", _at(timedelta(seconds=5)))
    finally:
        conn.close()
    [item] = _group(db, "blocked")
    assert not item.on_its_way
    assert item.fix_replan is not None


def test_a_later_lead_message_leaves_the_fix_on_offer(planning, db_path, db, serve):
    """The lead answers something else after the fix: an approval still reads the replan, so
    the desk keeps offering it and its first point."""
    project = _blocked_with_a_fix(
        db_path, points=[{"n": 1, "title": "What went wrong"}], proposals=[REPLAN]
    )
    conn = metrics.open_db(db_path)
    try:
        thread = metrics.planner_thread(conn, project, "f9", _at(timedelta(minutes=5)))["id"]
        metrics.add_planner_message(
            conn,
            thread,
            "lead",
            _at(timedelta(seconds=30)),
            "It runs after f8.",
            points=[{"n": 1, "title": "Your question"}],
        )
    finally:
        conn.close()
    [item] = _group(db, "blocked")
    assert item.fix_first_point == "What went wrong"
    assert item.fix_replan is not None
    assert 'id="approve-f9-01-board"' in _page(serve())


@pytest.mark.parametrize(
    ("kind", "subject", "result"),
    [
        ("reject", "f9/replan", "rejected"),
        ("send_back", "f9/replan", "queued for the lead"),
        ("approve_plan", "f9", "approved plan/f9: queued nothing"),
    ],
)
def test_a_settled_replan_is_not_offered(planning, db_path, db, serve, kind, subject, result):
    """Rejected, sent back or approved, with the item still open: the plan branch may be gone,
    so Approve would only be refused. The plate still says where the lead's words are."""
    project = _blocked_with_a_fix(db_path, proposals=[REPLAN])
    conn = metrics.open_db(db_path)
    try:
        request = metrics.add_request(conn, project, kind, subject, "", _at(timedelta(seconds=5)))
        metrics.finish_request(conn, request, _at(timedelta(seconds=1)), result)
    finally:
        conn.close()
    [item] = _group(db, "blocked")
    assert item.lead_replied
    assert item.fix_replan is None
    html = _page(serve())
    assert 'id="approve-f9-01-board"' not in html
    assert "the lead's fix then still waits" not in html


def test_a_replan_with_no_points_still_shows_its_title(planning, db_path, serve):
    """Approve is offered, so what it approves is named, first point or not."""
    _blocked_with_a_fix(db_path, proposals=[REPLAN])
    html = _page(serve())
    assert "F9: rework the board · 1 key point ·" in html
    assert 'id="approve-f9-01-board"' in html


# --- the job's words plate on the desk (f457-02) ----------------------------------------------


REASON = "the lead ticket changed nothing · 2 tickets wait behind it"


@pytest.mark.parametrize("fixed", [False, True])
def test_the_jobs_words_have_their_own_plate_under_the_reason(planning, db_path, db, serve, fixed):
    """While the lead is reading and once its fix is there: the link says the reason alone,
    the plate under it the words, once and as typed."""
    words = "I changed <b>nothing</b>: the page is gone."
    _blocked_with_a_fix(db_path, f"{REASON}\n{words}", replied=fixed, proposals=[REPLAN])
    [item] = _group(db, "blocked")
    assert (item.words, item.said) == (REASON, words)
    link, under = _blocked_item(_page(serve()), "f9-01-board").split("</a>", 1)
    assert REASON in link and "I changed" not in link
    assert "The job said" in under and under.count(escape(words)) == 1
    assert ("The lead is reading the work" in under) is not fixed


def test_a_blocked_ticket_with_no_words_has_no_plate(planning, db_path, db, serve):
    _blocked_with_a_fix(db_path, REASON)
    [item] = _group(db, "blocked")
    assert (item.words, item.said) == (REASON, None)
    assert "job-said" not in _blocked_item(_page(serve()), "f9-01-board")


@pytest.mark.parametrize("button", ["approve", "try-again", "set-aside"])
def test_a_press_hides_the_jobs_words_at_once(page, planning, db_path, serve, button):
    _blocked_with_a_fix(db_path, f"{REASON}\nNo hook.", proposals=[REPLAN])
    open_page(page, serve(), "/planning")
    item = page.locator("#blocked-f9-01-board")
    assert item.locator(".job-said").is_visible()
    page.click(f"#{button}-f9-01-board")
    item.locator("text=at the runner's next pick").first.wait_for()
    assert not item.locator(".job-said").is_visible()


def test_a_long_word_of_the_job_wraps_on_a_phone(page, planning, db_path, serve):
    _blocked_with_a_fix(db_path, f"{REASON}\n{'x' * 200}")
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, serve(), "/planning")
    assert page.locator(".job-said p").evaluate("p => p.scrollWidth <= p.clientWidth")
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390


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
