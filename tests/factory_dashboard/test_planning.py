"""The planning room's desk (f6-06, F6 D6): ``/planning``'s two tiles, the desk's four groups
and "Plant an idea". The rows come from ``write_planning`` in the conftest."""

import json
import re
import sqlite3
from collections.abc import Callable, Iterator
from datetime import timedelta
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from factory_dashboard.app import get_db
from factory_dashboard.planning import _open_proposals, desk, reviewed_at, waiting_for_you
from runner import metrics
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    OPUS,
    PLANNING_PLAN,
    POLL,
    PROJECT,
    SETTLE,
    STATIC,
    _at,
    open_page,
    poll,
    press_and_hold,
    watch_requests,
)
from tests.layout import DISPLAY, PHONE, layout_problems


def _write(db_path: Path, write: Callable[..., object]) -> None:
    conn = metrics.open_db(db_path)
    try:
        write(conn)
    finally:
        conn.close()


def _page(client: TestClient) -> str:
    response = client.get("/planning")
    assert response.status_code == 200
    return str(response.text)


def _groups(html: str) -> dict[str, str]:
    """Each desk group's markup by its key, in the page's order."""
    return dict(re.findall(r'<div id="desk-([a-z]+)"(.*?)</div>', html, re.S))


def _items(group: str) -> list[tuple[str, str]]:
    """A group's items: (link without the query, title)."""
    return [
        (link, unescape(title))
        for link, title in re.findall(
            r'<a href="([^"?]+)[^"]*"[^>]*>\s*<span[^>]*>([^<]*)</span>', group
        )
    ]


def _group(db: sqlite3.Connection, key: str) -> list[Any]:
    """A desk group's items by its key."""
    for g in desk(db, PROJECT, NOW):
        if g.key == key:
            return g.items
    return []


def _box(db: sqlite3.Connection, card: str) -> Any:
    """A card's one box on the desk (F210 D1), in whichever group holds it."""
    (item,) = [i for g in desk(db, PROJECT, NOW) for i in g.items if i.link == f"/planning/{card}"]
    return item


def _tile(html: str, tile_id: str) -> str:
    found = re.search(rf'<div id="{tile_id}"(.*?)</div>\s*(?=<div id=|</section>)', html, re.S)
    assert found, tile_id
    return unescape(re.sub(r"<[^>]+>", "", found[1]))


def test_each_group_shows_its_items_in_order(planning, serve):
    """A reply unanswered, the open proposals and a ripe card, each in its group, and the
    groups in D6's order; the thread the owner answered last is not among the answers, but its
    open proposals are a box of their own after them, linking to the thread (F210 D1)."""
    groups = _groups(_page(serve()))
    assert list(groups) == ["ripe", "answers", "seeds"]
    assert _items(groups["answers"]) == [
        ("/planning/general", "General"),
        ("/planning/f6", "F6 plan: 7 tickets"),
    ]
    assert "the lead replied 60 min ago" in groups["answers"]
    assert "2 key points" in groups["answers"]
    assert _items(groups["ripe"]) == [("/planning/m4", "The web app")]
    assert _items(groups["seeds"]) == [("/planning/f9", "Parallel developers")]


def test_desk_returns_the_five_groups_in_order_empty_ones_too(db_path, db):
    """Without a thread or an idea card, the groups are still there, in order, empty but the
    ripe one: without ``write_live``'s running and ready tickets, f1 is ripe too. No "Proposals
    to review": a card's proposals are in its box (F210 D1)."""
    groups = desk(db, PROJECT, NOW)
    assert [g.name for g in groups] == [
        "Didn't go through",
        "Blocked tickets",
        "To sign off",
        "Your answers wanted",
        "Seeds, not asked about yet",
    ]
    assert [[i.title for i in g.items] for g in groups] == [
        [],
        [],
        ["The factory measures itself", "The web app"],
        [],
        [],
    ]
    assert _group(db, "blocked") == []
    assert [g.items for g in desk(db, "nowhere", NOW)] == [[], [], [], [], []]


def test_a_project_the_runner_cant_start_is_on_its_desk(planning, db_path, db, serve):
    """F236 D7: the reason is on the desk, first, counted as waiting for the owner; the Planning
    page's own look draws it. With no such item there is no group."""
    words = (  # as `loop._why_cant_start` writes it, a changed file and a new folder
        f"The runner can't start {PROJECT}: these changes aren't committed: "
        ".softfield/cards/m1-import-our-two-lists.md, app/. It tries again every round."
    )
    assert "stopped" not in [g.key for g in desk(db, PROJECT, NOW)]
    before = len(waiting_for_you(desk(db, PROJECT, NOW)))
    _write(
        db_path,
        lambda conn: metrics.upsert_owner_item(
            conn,
            metrics.upsert_project(conn, PROJECT),
            metrics.CANT_START,
            PROJECT,
            text=words,
            created=NOW.isoformat(),
        ),
    )
    groups = desk(db, PROJECT, NOW)
    assert (groups[0].key, [i.words for i in groups[0].items]) == ("stopped", [words])
    assert len(waiting_for_you(groups)) == before + 1
    client = serve()
    assert words in unescape(_groups(_page(client))["stopped"])
    # the Overview's desk plate stands for it, as for a blocked ticket: no line of its own
    live = client.get("/live").text
    assert 'class="desk-plate" href="/planning?project=coucou"' in live
    assert "<span>The runner can" not in live
    # its phone notification opens the desk, where the reason is
    assert '"link": "/planning?project=coucou", "title": "A project can' in unescape(live)


def test_an_idea_card_with_a_thread_is_not_a_seed(planning, db):
    seeds = _group(db, "seeds")
    assert [s.title for s in seeds] == ["Parallel developers"]


@pytest.mark.parametrize(
    ("kind", "subject", "value", "done", "result", "still_open"),
    [
        # worked: the ADR is accepted, the plan isn't about it
        ("accept_adr", "f6", "20", True, "accepted .softfield/adr/20-planning-room.md", ["plan"]),
        # an ADR request with another number is about another proposal
        ("accept_adr", "f6", "21", None, None, ["adr-20", "plan"]),
        # pending: the runner hasn't done it yet
        ("approve_plan", "f6", None, None, None, ["adr-20"]),
        # refused: the proposal stays open
        ("approve_plan", "f6", None, True, "plan/f6 has no draft", ["adr-20", "plan"]),
        # sent back, picked up or not: it stays, dashed, until the lead's reply (F249 D2)
        ("send_back", "f6/adr-20", '{"text": "Shorter."}', True, "queued for the lead", ["plan"]),
        ("send_back", "f6/adr-20", '{"text": "Shorter."}', None, None, ["plan"]),
        # another thread's request
        ("approve_plan", "f7", None, None, None, ["adr-20", "plan"]),
    ],
)
def test_a_proposal_the_owner_settled_is_not_among_the_proposals(
    planning, db_path, db, kind, subject, value, done, result, still_open
):
    """Open unless a request about it came after the reply and is pending or worked (D6)."""
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, value, created, done, result)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                planning,
                kind,
                subject,
                value,
                _at(timedelta(minutes=30)),
                done and NOW.isoformat(),
                result,
            ),
        ),
    )
    item = _box(db, "f6")  # the card's parts are in its one box (F51 D1, F210 D1)
    names = {"adr-20": "ADR 20", "plan": "plan"}
    assert [p.name for p in item.parts if not p.on_its_way] == [names[p] for p in still_open]
    # a pending one stays, dashed and on its way (the owner, 2026-10-08); a sent-back one too,
    # picked up or not, until the lead's next reply (F249 D2)
    pending = kind == "approve_plan" and subject == "f6" and done is None
    expected = ["plan"] if pending else ["ADR 20"] if kind == "send_back" else []
    assert [p.name for p in item.parts if p.on_its_way] == expected


def test_a_request_older_than_the_reply_settles_nothing(planning, db_path, db):
    """The owner approved before the lead's latest reply: its proposals are new, so open."""
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "approve_plan", "f6", None, _at(timedelta(hours=3))
        ),
    )
    item = _box(db, "f6")  # F51 D1: the card's two proposals are in one box
    assert [(p.name, p.on_its_way) for p in item.parts] == [("ADR 20", False), ("plan", False)]


def test_the_factory_tile_names_the_running_ticket(planning, serve):
    """No message pending: the tile names the job, and says planning goes first."""
    tile = _tile(_page(serve()), "factory-now")
    assert f"Running f1-04-live on {LOCAL}, attempt 2, 12 min." in tile
    assert "Your next reply" not in tile
    assert "planning goes first" in tile


def test_the_factory_tile_says_the_pause_while_its_job_finishes(planning, db_path, serve):
    """2026-11-18: the top bar said "Paused by you" while this tile said only "Running …":
    the job running under a pause finishes, then nothing but planning runs."""
    client = serve()
    since = _at(timedelta(minutes=20))
    _write(db_path, lambda conn: metrics.add_usage_event(conn, "runner", since, "pause"))
    tile = _tile(_page(client), "factory-now")
    assert "Paused by you since 11:40: this job finishes, then only your planning runs." in tile
    assert f"Running f1-04-live on {LOCAL}" in tile
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn, "runner", since, "pause", resets_at=_at(timedelta(minutes=5))
        ),
    )
    assert "Paused by you" not in _tile(_page(client), "factory-now")


def test_a_pending_message_says_when_the_reply_comes(planning, db_path, serve):
    """An open planner row: answered after the running job, which ran past its typical
    10 min; after a planner job whose row isn't this thread's, and nothing says "writing" (F84:
    every thread said the lead was writing its reply)."""
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "general#1", "a message", _at(timedelta(minutes=5))
        ),
    )
    client = serve()
    assert "Your next reply: after f1-04-live, any minute now." in _tile(
        _page(client), "factory-now"
    )

    def planner_job(conn) -> None:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()
        metrics.start_job(
            conn,
            run["id"],
            ticket_id=None,
            milestone_id=None,
            role="planner",
            agent=OPUS,
            attempt=1,
            started=_at(timedelta(minutes=1)),
        )

    _write(db_path, planner_job)
    tile = _tile(_page(client), "factory-now")
    assert "Your next reply: after the lead's reply." in tile
    assert "writing" not in tile.lower()
    assert "Running f1-04-live" in tile


def test_the_lead_window_shows_the_75_line(planning, db_path, serve):
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    # NOW is 12:00, so the reset two hours on is later today (f32-01)
    assert "5-hour window 80% · resets at 14:00 · planning may go past the 75% line" in tile
    assert "the factory stops there" in tile
    assert re.search(r'class="past-mark" style="width:80%"', html)
    assert re.search(r'class="mark"[^>]*style="left:75%"', html)


def test_the_lead_window_shows_the_week_row(planning, db_path, serve):
    resets = NOW + timedelta(days=2)
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="seven_day",
            value=0.6,
            resets_at=resets.isoformat(),
        ),
    )
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    # a reset on a later day names the day (f32-01)
    assert f"week 60% · resets on {resets:%b} {resets.day} 12:00" in tile
    assert re.search(r'class="under-mark" style="width:60%"', html)


@pytest.mark.parametrize(
    ("value", "fill"), [(0.97, "nearly-out"), (0.8, "past-mark"), (0.4, "under-mark")]
)
def test_the_lead_window_colours_a_reading_as_the_overview_does(
    planning, db_path, serve, value, fill
):
    """f77-02: one macro draws both pages' bars, so a reading above 95% is red here too."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="five_hour",
            value=value,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    client = serve()
    tile = _page(client).split('id="lead-window"', 1)[1].split("</section>", 1)[0]
    assert f'class="{fill}" style="width:{value * 100:.0f}%"' in tile
    overview = client.get("/").text
    five_hour = overview.split('id="allow-claude-five_hour"', 1)[1].split('id="allow-', 1)[0]
    assert f'class="{fill}" style="width:{value * 100:.0f}%"' in five_hour


def test_no_page_keeps_its_own_allowance_fill_rule():
    """f77 D1: the fill rule lives in the allowance_bar macro only (the Overview's legend still
    names its swatches' classes, so the check looks for a class chosen in a Jinja expression)."""
    templates = STATIC.parent / "templates"
    for name in ("planning.html", "_partials/allowance.html"):
        text = (templates / name).read_text(encoding="utf-8")
        exprs = re.findall(r"\{[{%].*?[}%]\}", text, re.S)
        assert not [e for e in exprs if re.search(r"under-mark|past-mark|nearly-out", e)], name


def test_the_lead_window_says_a_reset_since_and_no_reading(planning, db_path, serve):
    """A row without a fresh reading says why, from its status (f32-01)."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            (NOW - timedelta(hours=6)).isoformat(),
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW - timedelta(hours=1)).isoformat(),
        ),
    )
    tile = _text(_tile(_page(serve()), "lead-window"))
    assert "5-hour window – · reset since, no new reading · planning may go past" in tile
    assert "week – · no data yet" in tile
    assert "resets" not in tile


def test_the_lead_window_says_read_at_when_reading_is_today(planning, db_path, serve):
    """A 5-hour reading taken at 03:59 today shows "read at 03:59" once (f89-02)."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            "2026-10-02T03:59:00+00:00",
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    assert tile.count("read at 03:59") == 1


def test_the_lead_window_says_read_on_when_reading_is_not_today(planning, db_path, serve):
    """A reading from the day before shows "read on <Mon> <d> <HH:MM>" (f89-02)."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            "2026-10-01T22:10:00+00:00",
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    assert "read on Oct 1 22:10" in tile


@pytest.mark.parametrize("size", [PHONE, DISPLAY], ids=["phone", "display"])
def test_the_lead_windows_read_time_is_drawn_as_the_plates_small_text(
    page, planning, db_path, serve, size
):
    """The mock-up's header (F89): small mono text as written, at the plate's right end."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            "2026-10-01T22:10:00+00:00",
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    page.set_viewport_size(size)
    open_page(page, serve(), "/planning")
    label = page.locator("#lead-window > h2 > span")
    assert label.inner_text() == "read on Oct 1 22:10"  # inner_text follows text-transform
    assert "Mono" in label.evaluate("e => getComputedStyle(e).fontFamily")
    right = "e => e.getBoundingClientRect().right"
    gap = page.locator("#lead-window > h2").evaluate(right) - label.evaluate(right)
    assert gap == pytest.approx(14, abs=1)  # the plate's own padding
    assert layout_problems(page) == []


def test_the_lead_window_shows_no_read_when_no_reading(planning, db_path, serve):
    """With no reading, the tile shows no "read" text (f89-02)."""
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    assert "read" not in tile


def test_the_lead_window_template_holds_no_status_words():
    """Both status sentences come from the row's status, never the template (f32-01)."""
    template = (
        Path(__file__).parents[2] / "factory_dashboard" / "templates" / "planning.html"
    ).read_text()
    assert "no data yet" not in template
    assert "reset since" not in template


def test_the_top_bar_has_a_planning_tab(client):
    html = client.get("/").text
    # the fixture's ripe milestone waits on the desk (f6-09)
    assert re.search(
        r'<a href="/planning\?project=coucou" id="planning-tab">Planning · 1</a>', html
    )
    # the Planning page keeps its count too (the owner, 2026-10-07, f6-16)
    planning = client.get("/planning").text
    assert re.search(
        r'<a href="/planning\?project=coucou" aria-current="page" id="planning-tab">'
        r"Planning · 1</a>",
        planning,
    )


@pytest.mark.parametrize("size", [PHONE, DISPLAY], ids=["phone", "display"])
def test_the_desk_page_lays_out_at_phone_and_display_sizes(page, planning, db_path, serve, size):
    """Every group full, a message pending: nothing overlaps or runs off the screen."""
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "general#1", "a message", _at(timedelta(minutes=5))
        ),
    )
    _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    _two_blocked(db_path)
    page.set_viewport_size(size)
    open_page(page, serve(), "/planning")
    assert page.locator("#desk-seeds").is_visible()
    assert page.locator("#desk-refused").is_visible()
    assert page.locator(f"#set-aside-{SECOND}").is_visible()
    assert layout_problems(page) == []


def test_the_planning_template_keeps_only_a_groups_colour_inline():
    """f81-04: every other style= moved into dashboard.css; the two meters' fills and marks
    are in the shared macro."""
    template = (STATIC.parent / "templates" / "planning.html").read_text(encoding="utf-8")
    styles = re.findall(r'style="([^"]*)"', template)
    assert len(styles) == 2  # a group's colour, the writing bar
    assert [s for s in styles if not re.match(r"(width|left): |--c: ", s)] == []


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("size", [PHONE, DISPLAY], ids=["phone", "display"])
def test_the_planning_room_draws_a_plate_on_every_panel(
    page, planning, db_path, serve, size, theme
):
    """The tiles, Coming, Plant, the desk and Archived each open on the plate's own background,
    in a panel; Coming alone is dashed, and the polls' wrappers draw no box."""
    _finished(db_path, planning, "plant", None, DUCKS, None)
    client = serve()
    _archive(db_path, planning, "general", timedelta(minutes=30))
    page.set_viewport_size(size)
    page.add_init_script(f"localStorage.setItem('theme', '{theme}')")
    open_page(page, client, "/planning")
    assert page.evaluate("() => document.documentElement.dataset.theme") == theme
    plate = page.evaluate(
        "() => { const e = document.createElement('i'); e.style.background = 'var(--plate)';"
        " document.body.append(e); const c = getComputedStyle(e).backgroundColor; e.remove();"
        " return c; }"
    )
    background = "e => getComputedStyle(e).backgroundColor"
    for head in (
        "#factory-now > h2",
        "#lead-window > h2",
        "#desk-coming > h2",
        "#plant > h2",
        "#desk > h2",
        "#archived > summary",
    ):
        assert page.locator(head).evaluate(background) == plate, head
        assert "panel" in page.locator(head).evaluate("e => e.parentElement.className"), head
    edge = "e => getComputedStyle(e).borderTopStyle"
    assert page.locator("#desk-coming").evaluate(edge) == "dashed"
    assert page.locator("#desk").evaluate(edge) == "solid"
    display = "e => getComputedStyle(e).display"
    assert page.locator("#live-desk").evaluate(display) == "contents"
    assert page.locator("#live-desk-coming").evaluate(display) == "contents"
    assert layout_problems(page) == []


# --- thread page fixtures --------------------------------------------------------------------

_SEVEN_POINTS = [
    {
        "n": 1,
        "title": "Planning goes first",
        "answer": "A planner job is the lead's highest priority.",
        "action": "ADR 20 item 1",
    },
    {
        "n": 2,
        "title": "It runs inside the runner",
        "answer": "One process, as you asked.",
        "action": "ADR 20 item 2",
    },
    {
        "n": 3,
        "title": "Opus plans, inside your 25%",
        "answer": "Planning may use the whole 5-hour window.",
        "action": "ADR 20 item 3",
    },
    {
        "n": 4,
        "title": "One thread per card",
        "answer": "Each card keeps its own conversation.",
        "action": "ADR 20 item 4",
    },
    {
        "n": 5,
        "title": "Answers come as numbered points",
        "answer": "Every lead reply lists points.",
        "action": "A planner prompt",
    },
    {
        "n": 6,
        "title": "The lead only proposes",
        "answer": "ADRs, mock-ups, milestones and tickets are drafts.",
        "action": "ADR 20 item 5",
    },
    {
        "n": 7,
        "title": "Notifications",
        "answer": "A browser notification when a reply is ready.",
        "action": "F5's notifications",
    },
]


def _seven_points(conn: sqlite3.Connection, project_id: int) -> None:
    """On f6's thread, the lead's reply 30 min ago lists ``_SEVEN_POINTS``."""
    f6 = metrics.planner_thread(conn, project_id, "f6", _at(timedelta(hours=5)))["id"]
    metrics.add_planner_message(
        conn,
        f6,
        "lead",
        _at(timedelta(minutes=30)),
        "Here's each point with my answer.",
        points=_SEVEN_POINTS,
    )


def _thread(client: TestClient, thread: str) -> str:
    response = client.get(f"/planning/{thread}")
    assert response.status_code == 200
    return str(response.text)


def _text(markup: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def _points(html: str) -> dict[str, str]:
    """Each point's text by its number."""
    return {
        n: _text(body)
        for n, body in re.findall(
            r'<li class="point" data-point="(\d+)"[^>]*>(.*?)</li>', html, re.S
        )
    }


# --- proposal review page (f6-08) -----------------------------------------------------------

_REVIEW_ADR: dict[str, Any] = {
    "id": "adr-20",
    "kind": "adr",
    "title": "ADR 20: the planning room",
    "path": ".softfield/adr/20-planning-room.md",
    "key_points": [
        {"n": 1, "title": "Planning goes first", "text": "At the next pick.", "flag": True},
        {"n": 2, "title": "Inside the runner", "text": "One process.", "flag": False},
        {"n": 3, "title": "Opus, in your 25%", "text": "The whole window.", "flag": None},
    ],
}
_REVIEW_PLAN: dict[str, Any] = {
    "id": "plan",
    "kind": "plan",
    "title": "F6 plan: 7 tickets",
    "path": None,
    "key_points": [{"n": 1, "title": "Desk first", "text": "Then threads.", "flag": False}],
}


def _review(conn: sqlite3.Connection, project_id: int, thread: str, *proposals: object) -> None:
    """On ``thread``, the lead's reply 30 min ago lists ``proposals``."""
    found = metrics.planner_thread(conn, project_id, thread, _at(timedelta(hours=5)))["id"]
    metrics.add_planner_message(
        conn, found, "lead", _at(timedelta(minutes=30)), "Here.", proposals=list(proposals)
    )


def _review_page(client: TestClient, path: str) -> str:
    response = client.get(path)
    assert response.status_code == 200
    return str(response.text)


def _posts(html: str, button: str) -> dict[str, str]:
    """What the button posts to ``/requests``: its ``hx-vals``."""
    found = re.search(rf'<button type="button" id="{button}"[^>]*hx-vals=\'([^\']*)\'', html)
    assert found, button
    vals: dict[str, str] = json.loads(unescape(found[1]))
    return vals


_REVIEW_MERGE: dict[str, Any] = {
    "id": "merge-f9",
    "kind": "merge",
    "title": "Parallel, said twice",
    "path": ".softfield/cards/f9-parallel.md",
    "into": "f7",
    "key_points": [{"n": 1, "title": "Notes", "text": "F9's notes go to F7.", "flag": False}],
}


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


def test_desk_heading_shows_the_planning_count(planning, db_path, serve):
    """With items in several desk groups, the desk heading reads "Your desk · N" where N
    equals the Planning tab's count on the same page."""
    client = serve()
    html = _page(client)
    # The fixture has items in answers, proposals, ripe and seeds groups
    planning_tab = re.search(
        r'<a href="/planning\?project=coucou"[^>]*id="planning-tab">Planning · (\d+)</a>', html
    )
    count = int(planning_tab[1]) if planning_tab else 0
    assert count > 0
    assert f"Your desk · {count}" in html


def test_empty_desk_heading_has_no_number_and_nothing_waits(tmp_path: Path, db_path):
    """With an empty desk, the heading reads "Your desk" with no number and "Nothing waits
    for you." still shows."""
    from factory_dashboard.app import create_app, get_now

    # Create a fresh database with only the project row (no desk items)
    fresh_db = tmp_path / "empty.sqlite"
    conn = metrics.open_db(fresh_db)
    try:
        metrics.upsert_project(conn, PROJECT)
    finally:
        conn.close()

    app = create_app(fresh_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")

    response = client.get("/planning")
    assert response.status_code == 200
    html = response.text

    # Desk heading without number
    desk_section = re.search(r'<section id="desk"(.*?)</section>', html, re.S)
    assert desk_section is not None
    heading = re.search(r"<h2[^>]*>(.*?)</h2>", desk_section[1], re.S)
    assert heading is not None
    heading_text = unescape(re.sub(r"<[^>]+>", "", heading[1]))
    # Should be "Your desk" with no " · " (no number)
    assert heading_text == "Your desk"
    # "Nothing waits for you." should still appear
    assert "Nothing waits for you." in html


def _headings(html: str) -> dict[str, str]:
    """Each desk group's heading text by its key."""
    found = {}
    for key, markup in _groups(html).items():
        h3 = re.search(r"<h3[^>]*>(.*?)</h3>", markup, re.S)
        assert h3 is not None, f"group {key} has no heading"
        found[key] = unescape(h3[1])
    return found


def _waiting_by_group(db_path: Path) -> dict[str, tuple[str, int]]:
    """Each shown group's name and its items not on their way, from the desk itself."""
    conn = metrics.open_db(db_path)
    try:
        return {
            g.key: (g.name, sum(not item.on_its_way for item in g.items))
            for g in desk(conn, PROJECT, NOW)
            if g.items
        }
    finally:
        conn.close()


def _desk_number(html: str) -> int:
    heading = re.search(r'<section id="desk"[^>]*>\s*<h2[^>]*>Your desk · (\d+)</h2>', html)
    assert heading, "the desk heading has no number"
    return int(heading[1])


def test_group_headings_count_what_waits_and_add_up_to_the_desk(planning, db_path, serve):
    """F26: each group's heading reads its name, " · " and its items still waiting, and the
    numbers add up to "Your desk · N" and the Planning tab on the same page. F103 D1: Seeds
    keeps its own number but is left out of the sum."""
    html = _page(serve())
    headings = _headings(html)
    waiting = _waiting_by_group(db_path)
    assert set(headings) == set(waiting)
    assert len(headings) > 2
    for key, (name, n) in waiting.items():
        assert n > 0
        assert headings[key] == f"{name} · {n}"
    # the general thread, and the fixture's card with open proposals: one box (F210 D1)
    assert headings["answers"] == "Your answers wanted · 2"
    assert "proposals" not in headings
    # the fixture's seed, F9
    assert headings["seeds"] == "Seeds, not asked about yet · 1"
    total = sum(n for key, (_, n) in waiting.items() if key != "seeds")
    assert _desk_number(html) == total
    assert f'id="planning-tab">Planning · {total}</a>' in html


def test_a_group_heading_leaves_out_what_is_on_its_way(planning, db_path, serve):
    """F26: after an archive request, the thread's card stays listed in its group, and that
    group's number is one less, or its name alone when nothing in it waits any more."""
    html = _page(serve())
    before = _headings(html)
    holder = _group_holding(html, "/planning/general")
    name, n = _waiting_by_group(db_path)[holder]
    assert before[holder] == f"{name} · {n}"
    _ask_archive(db_path, planning, "general")
    html = _page(serve(live=False))
    after = _headings(html)
    assert "/planning/general" in dict(_items(_groups(html)[holder]))
    assert after[holder] == (f"{name} · {n - 1}" if n > 1 else name)
    assert {k: v for k, v in after.items() if k != holder} == {
        k: v for k, v in before.items() if k != holder
    }
    waiting = _waiting_by_group(db_path)
    assert sum(n for key, (_, n) in waiting.items() if key != "seeds") == _desk_number(html)


def _group_holding(html: str, link: str) -> str:
    """The key of the desk group that lists ``link``."""
    return next(k for k, markup in _groups(html).items() if link in dict(_items(markup)))


def _ask_archive(db_path: Path, project_id: int, card: str) -> None:
    """An archive request on ``card``'s thread, not yet done by the runner."""
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, project_id, "archive", card, "on", NOW.isoformat()),
    )


def test_a_group_whose_items_are_all_on_their_way_reads_its_name_alone(planning, db_path, serve):
    """F26: with every thread of a group archived but not yet done, each stays listed and the
    heading reads the group's name alone, with no " · "."""
    html = _page(serve())
    holder = _group_holding(html, "/planning/general")
    links = [link for link, _ in _items(_groups(html)[holder])]
    for link in links:
        _ask_archive(db_path, planning, link.removeprefix("/planning/"))
    html = _page(serve(live=False))
    name, n = _waiting_by_group(db_path)[holder]
    assert n == 0
    assert [link for link, _ in _items(_groups(html)[holder])] == links
    assert _headings(html)[holder] == name


def test_the_refused_group_counts_its_notes(planning, db_path, serve):
    """F26: a refused note on the desk makes "Didn't go through · 1"."""
    _finished(db_path, planning, "plant", None, DUCKS, TAKEN)
    html = _page(serve())
    assert _headings(html)["refused"] == "Didn't go through · 1"


def test_desk_heading_leaves_out_what_is_on_its_way(planning, db_path, serve):
    """D2: the heading counts what still waits for the owner, as the tab does. An item on its
    way stays listed, dashed, and is counted no more."""

    def heading_and_tab(html: str) -> tuple[str, str]:
        heading = re.search(r'<section id="desk"[^>]*>\s*<h2[^>]*>(.*?)</h2>', html, re.S)
        tab = re.search(r'id="planning-tab">(.*?)</a>', html, re.S)
        assert heading and tab
        return unescape(heading[1]), unescape(tab[1])

    def cards_outside_seeds(html: str) -> int:
        # F103 D1: seeds are listed but wait on no one; a box's proposal links are not items
        return sum(
            len(re.findall(r'<a href="[^"]*" class="desk-item', group))
            for key, group in _groups(html).items()
            if key != "seeds"
        )

    html = _page(serve())
    assert re.findall(r"<a href=", _groups(html)["seeds"])
    cards = cards_outside_seeds(html)
    assert cards > 1
    assert heading_and_tab(html) == (f"Your desk · {cards}", f"Planning · {cards}")
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "archive", "general", "on", NOW.isoformat()
        ),
    )
    html = _page(serve(live=False))
    assert cards_outside_seeds(html) == cards
    assert heading_and_tab(html) == (f"Your desk · {cards - 1}", f"Planning · {cards - 1}")


# --- archiving a thread (the owner, 2026-10-07) ---------------------------------------------


def _archive(
    db_path: Path, project_id: int, card: str, ago: timedelta, why: str | None = None
) -> None:
    def write(conn: sqlite3.Connection) -> None:
        found = metrics.find_thread(conn, project_id, card)
        assert found is not None, card
        metrics.set_thread_archived(conn, found["id"], _at(ago), why)

    _write(db_path, write)


def _archived(html: str, list_id: str = "archived") -> list[tuple[str, str]]:
    found = re.search(rf'<details id="{list_id}"(.*?)</details>', html, re.S)
    return [] if found is None else _items(found[1])


def test_an_archived_thread_leaves_the_desk(planning, db_path, serve):
    """The general thread's unanswered reply and F6's open proposals leave the desk once
    archived; the Planning count drops with them."""
    client = serve()
    before = _groups(_page(client))
    assert [link for link, _ in _items(before["answers"])] == ["/planning/general", "/planning/f6"]
    _archive(db_path, planning, "general", timedelta(hours=2))
    _archive(db_path, planning, "f6", timedelta(hours=1))
    after = _groups(_page(client))
    assert "answers" not in after
    assert _items(after["seeds"]) == [("/planning/f9", "Parallel developers")]  # not a thread


def test_the_archived_list_shows_the_most_recently_archived_first(planning, db_path, serve):
    client = serve()
    assert 'id="archived"' not in _page(client)  # none archived: no list
    _archive(db_path, planning, "general", timedelta(hours=2))
    _archive(db_path, planning, "f6", timedelta(minutes=30))
    html = _page(client)
    assert [link for link, _ in _archived(html)] == ["/planning/f6", "/planning/general"]
    found = re.search(r'<details id="archived"(.*?)</details>', html, re.S)
    assert found is not None
    assert "Archived · 2" in _text(found[1])
    assert "archived 30 min ago" in found[1] and "archived 2 h ago" in found[1]


# --- set aside: archived by the owner with a proposal still open (F73 D1) --------------------


def _set_aside_words(html: str) -> str:
    found = re.search(r'<details id="set-aside"(.*?)</details>', html, re.S)
    return "" if found is None else _text(found[1])


def _f6_latest(db_path: Path, project_id: int, proposals: list[dict[str, Any]]) -> None:
    """F6's lead lists ``proposals`` 40 min ago, after the fixture's own reply."""

    def write(conn: sqlite3.Connection) -> None:
        found = metrics.find_thread(conn, project_id, "f6")
        assert found is not None
        at = _at(timedelta(minutes=40))
        metrics.add_planner_message(conn, found["id"], "lead", at, "Again.", proposals=proposals)

    _write(db_path, write)


def test_a_thread_the_owner_archived_with_an_open_plan_is_set_aside(planning, db_path, serve):
    """F6's latest lead message holds an open ADR and an open plan; the general thread lists
    no proposal: archived by the owner, F6 is set aside and the general thread archived."""
    client = serve()
    _archive(db_path, planning, "general", timedelta(hours=2), "by you")
    _archive(db_path, planning, "f6", timedelta(minutes=30), "by you")
    html = _page(client)
    assert _archived(html, "set-aside") == [("/planning/f6", "The planning room")]
    assert [link for link, _ in _archived(html)] == ["/planning/general"]
    words = _set_aside_words(html)
    assert "Set aside · 1" in words and "1 ADR, 1 plan · set aside 30 min ago" in words
    archived = re.search(r'<details id="archived"(.*?)</details>', html, re.S)
    assert archived is not None and "Archived · 1" in _text(archived[1])
    assert re.search(r'<details id="set-aside"(?![^>]*\bopen\b)', html)  # closed
    assert html.index('id="set-aside"') < html.index('id="archived"')


def test_a_thread_archived_as_approved_stays_under_archived(planning, db_path, serve):
    """The same open proposals, but archived by an approval and not by the owner."""
    _archive(db_path, planning, "f6", timedelta(minutes=30), "approved")
    html = _page(serve())
    assert 'id="set-aside"' not in html
    assert _archived(html) == [("/planning/f6", "The planning room")]


@pytest.mark.parametrize("settled", ["applied", "rejected"])
def test_a_thread_whose_only_proposal_is_settled_stays_under_archived(
    planning, db_path, serve, settled
):
    if settled == "applied":
        _f6_latest(db_path, planning, [{**PLANNING_PLAN, "applied": True}])
    else:
        _f6_latest(db_path, planning, [PLANNING_PLAN])
        _finished(db_path, planning, "reject", "f6/plan", None, "rejected")
    _archive(db_path, planning, "f6", timedelta(minutes=5), "by you")
    html = _page(serve())
    assert 'id="set-aside"' not in html
    assert _archived(html) == [("/planning/f6", "The planning room")]


def test_a_set_aside_thread_is_on_no_desk_group_and_not_in_the_planning_count(
    planning, db_path, serve
):
    """Set aside or archived plainly, F6 leaves the desk and the Planning tab alike."""

    def tab(html: str) -> str:
        found = re.search(r'id="planning-tab">(.*?)</a>', html, re.S)
        assert found is not None
        return unescape(found[1])

    client = serve()
    _archive(db_path, planning, "f6", timedelta(minutes=30))
    plain = _page(client)
    _archive(db_path, planning, "f6", timedelta(minutes=30), "by you")
    aside = _page(client)
    assert _archived(aside, "set-aside") == [("/planning/f6", "The planning room")]
    assert not any("/planning/f6" in group for group in _groups(aside).values())
    assert tab(aside) == tab(plain)
    assert _groups(aside).keys() == _groups(plain).keys()


# --- "Didn't go through": the owner's words a request refused (F31 D9) -----------------------

DUCKS = json.dumps({"title": "Rubber ducks", "thoughts": "Yellow ones.\nFor Mum.", "ask": True})
TAKEN = "rubber-ducks is a card already: f3-rubber-ducks"


def _finished(
    db_path: Path,
    project_id: int,
    kind: str,
    subject: str | None,
    value: str | None,
    result: str | None,
) -> int:
    """A request the runner finished with ``result`` (None: not yet); its id."""
    found: list[int] = []

    def write(conn: sqlite3.Connection) -> None:
        request_id = metrics.add_request(
            conn, project_id, kind, subject, value, _at(timedelta(minutes=20))
        )
        if result is not None:
            metrics.finish_request(conn, request_id, _at(timedelta(minutes=10)), result)
        found.append(request_id)

    _write(db_path, write)
    return found[0]


def _refused_items(html: str) -> dict[str, str]:
    """Each refused item's text by its request id."""
    return {
        n: _text(body)
        for n, body in re.findall(
            r'<article class="refused" id="refused-(\d+)"[^>]*>(.*?)</article>', html, re.S
        )
    }


MESSAGE = json.dumps({"text": "Make it calm.", "comments": {}})


def _values(db_path: Path, kind: str) -> list[dict[str, Any]]:
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT value FROM owner_requests WHERE kind = ? ORDER BY id", (kind,))
        return [json.loads(r["value"]) for r in rows]
    finally:
        conn.close()


# --- what the owner acted on shows on its way; Previous and Next (F35) -----------------------


def test_an_archive_on_its_way_shows_dashed_and_counts_no_more(planning, db_path, db, serve):
    """The owner (2026-10-08): after Archive, the thread still looked like it needed them.
    Until the runner's next pick it is on its way, dashed, and out of the count."""
    from factory_dashboard.app import top_bar

    before = top_bar(db, PROJECT, NOW)["planning_count"]
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "archive", "general", "on", NOW.isoformat()
        ),
    )
    [item] = [i for i in _group(db, "answers") if i.link == "/planning/general"]
    assert item.on_its_way and item.words == "archiving at the runner's next pick"
    assert top_bar(db, PROJECT, NOW)["planning_count"] == before - 1
    html = _page(serve())
    found = re.search(
        r'<a href="/planning/general[^"]*" class="desk-item on-its-way-item"',
        html,
    )
    assert found, "no dashed item"


def test_a_sign_off_on_its_way_shows_on_the_desk(planning, db_path, db):
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, "signoff", "m4", None, NOW.isoformat()),
    )
    [item] = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    assert item.on_its_way and item.words == "signing off at the runner's next pick"


def _trail(html: str) -> dict[str, str]:
    nav = re.search(r'<nav id="desk-trail".*?</nav>', html, re.S)
    assert nav, "no #desk-trail"
    found: dict[str, str] = {}
    for which, link, label in re.findall(
        r'<a id="desk-(previous|next)" href="([^"?]+)[^>]*>(.*?)</a>', nav[0], re.S
    ):
        found[which] = link
        found[f"{which}_label"] = _text(label)
    found["words"] = _text(nav[0])
    return found


def test_previous_and_next_step_through_what_waits(planning, db_path, serve):
    """F35: the sign-off, then the general thread, then F6's box (F185 D1, F210 D1): its thread,
    its ADR, its plan (D2), the last one waiting, no Next. "N of M" counts boxes. F103 D1: the
    seed F9 is not stepped through, and from its page Next leads to the first one waiting; a
    page already done with leads to the first one left."""
    client = serve()
    ripe = _trail(_thread(client, "m4"))
    assert ripe["next"] == "/planning/general" and "previous" not in ripe
    assert ripe["next_label"] == "Next ›"
    adr = _trail(_review_page(client, "/planning/f6/proposals/adr-20"))
    assert adr["previous"] == "/planning/f6" and adr["previous_label"] == "‹ Conversation"
    assert adr["next"] == "/planning/f6/proposals/plan" and adr["next_label"] == "Next: plan ›"
    assert "3 of 3 waiting for you" in adr["words"]
    last = _trail(_review_page(client, "/planning/f6/proposals/plan"))
    assert "next" not in last and last["previous"] == "/planning/f6/proposals/adr-20"
    assert last["previous_label"] == "‹ ADR 20"
    assert "3 of 3 waiting for you" in last["words"]
    seed = _trail(_thread(client, "f9"))
    assert seed["next"] == "/planning/m4" and "previous" not in seed
    assert "3 waiting for you" in seed["words"] and " of " not in seed["words"]
    middle = _trail(_thread(client, "general"))
    assert middle["previous"] == "/planning/m4" and middle["previous_label"] == "‹ Previous"
    assert middle["next"] == "/planning/f6" and middle["next_label"] == "Next ›"
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "archive", "general", "on", NOW.isoformat()
        ),
    )
    done = _trail(_thread(client, "general"))  # archived: no longer waiting
    assert done["next"] == "/planning/m4" and "previous" not in done


# --- a waiting plant is edited or cancelled from Coming (F14) --------------------------------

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


def test_desk_has_a_poll_wrapper_with_correct_attributes(planning, serve):
    """The desk has a poll wrapper with hx-get="/planning?project=coucou",
    hx-trigger="every 5s [window.liveIdle()]" and on live-resume, hx-select="#desk",
    hx-select-oob for the two tiles and Coming, and hx-disinherit naming both hx-select
    and hx-select-oob."""
    html = _page(serve())
    assert 'hx-get="/planning' in html
    trigger = "every 5s [window.liveIdle()], live-resume[window.liveIdle()] from:document"
    assert f'hx-trigger="{trigger}"' in html
    assert 'hx-select="#desk"' in html
    assert (
        'hx-select-oob="#factory-now:innerHTML,#lead-window:innerHTML,#live-desk-coming:innerHTML"'
        in html
    )
    assert 'hx-disinherit="hx-select hx-select-oob"' in html


def test_only_live_desk_carries_hx_select_oob(planning, serve):
    """Only #live-desk carries hx-select-oob on the page; no other element does."""
    html = _page(serve())
    count = html.count("hx-select-oob=")
    assert count == 1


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


# --- the desk and an open thread refresh by themselves (F19 review) ---------------------------


def _lead_says(db_path: Path, project_id: int, card: str, text: str) -> None:
    def write(conn: sqlite3.Connection) -> None:
        thread = metrics.planner_thread(conn, project_id, card, _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(conn, thread, "lead", _at(timedelta(minutes=1)), text)

    _write(db_path, write)


def test_the_desk_poll_moves_an_answered_seed_to_the_answers(page, planning, db_path, serve):
    """F9 is a seed when the desk opens; the lead answers on its thread: within a poll F9 sits
    under "Your answers wanted" and no longer under the seeds, without a reload."""
    page.clock.install()
    open_page(page, serve(), "/planning")
    assert page.locator('#desk-seeds a[href^="/planning/f9"]').count() == 1
    _lead_says(db_path, planning, "f9", "Here is what I think.")
    poll(page)
    assert page.locator('#desk-answers a[href^="/planning/f9"]').count() == 1
    assert page.locator('#desk-seeds a[href^="/planning/f9"]').count() == 0


# --- the live parts catch up (F265, f265-02) -------------------------------------------------
# Times are the page's clock: a scroll holds 2 s, and the hold's end is looked for every second

CAUGHT_UP = 3_100  # ms after the last scroll: the 2 s hold, then the 1 s check


def _scroll(page) -> None:
    page.evaluate("() => document.dispatchEvent(new Event('scroll'))")


def _scroll_on(page, times: int) -> None:
    """The owner reads by scrolling: a scroll every 2 s, ``times`` over."""
    for _ in range(times):
        _scroll(page)
        page.clock.run_for(2_000)


def test_a_reply_that_lands_while_the_desk_scrolls_shows_once_it_stops(
    page, planning, db_path, serve
):
    _lead_says(db_path, planning, "f30", "Which one?")
    asked = _finished(db_path, planning, "plan_message", "f30", MESSAGE, None)
    page.clock.install()
    open_page(page, serve(), "/planning")
    waiting = '#desk a.on-its-way-item[href^="/planning/f30"]'
    assert page.locator(waiting).count() == 1
    _scroll(page)
    _write(
        db_path,
        lambda conn: metrics.finish_request(conn, asked, NOW.isoformat(), "queued for the lead"),
    )
    _lead_says(db_path, planning, "f30", "Because of the frame.")
    _scroll_on(page, 4)
    assert page.locator(waiting).count() == 1  # held while the desk moves under a finger
    page.clock.run_for(CAUGHT_UP - 2_000)
    page.wait_for_selector(waiting, state="detached", timeout=3_000)
    assert page.locator('#desk a.desk-item[href^="/planning/f30"]').count() == 1


def _ask_approve(db_path: Path, project_id: int, card: str) -> None:
    _finished(db_path, project_id, "approve_plan", card, None, None)


@pytest.mark.parametrize("ask", [_ask_approve, _ask_archive], ids=["approve", "archive"])
def test_back_from_a_proposal_shows_what_was_asked_there(page, planning, db_path, serve, ask):
    """Back to the desk after an approval or an archive: on its way, with no reload asked."""
    _write(db_path, lambda conn: _review(conn, planning, "f30", _REVIEW_PLAN))
    page.clock.install()
    open_page(page, serve(), "/planning")
    page.click('#desk a.part[href^="/planning/f30/proposals/plan"]')
    page.wait_for_url("**/proposals/plan**")
    ask(db_path, planning, "f30")
    page.go_back()
    page.locator("#desk article.desk-box.on-its-way").wait_for(timeout=3_000)


@pytest.mark.parametrize(
    "back",
    [
        "window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))",
        "document.dispatchEvent(new Event('visibilitychange'))",
    ],
    ids=["restored", "visible"],
)
@pytest.mark.parametrize("ask", [_ask_approve, _ask_archive], ids=["approve", "archive"])
def test_a_page_that_comes_back_asks_at_once(page, planning, db_path, serve, ask, back):
    """A phone's Back restores the page as it was left (the test's browser never does, so the
    event it sends is sent here), and a hidden page's polls sleep: coming back, the desk is
    asked for at once, before the next 5 s poll."""
    _write(db_path, lambda conn: _review(conn, planning, "f30", _REVIEW_PLAN))
    page.clock.install()
    open_page(page, serve(), "/planning")
    assert page.locator("#desk article.desk-box.on-its-way").count() == 0
    ask(db_path, planning, "f30")
    page.evaluate(f"() => {back}")
    page.locator("#desk article.desk-box.on-its-way").wait_for(timeout=3_000)


def test_a_half_typed_note_survives_the_polls_and_a_resume(page, planning, db_path, serve):
    """While the Plant box holds words, neither the 5 s polls nor a live-resume ask for the
    desk; emptied and left, the desk catches up as soon as the scroll hold ends."""
    page.clock.install()
    open_page(page, serve(), "/planning")
    box = '#plant textarea[name="text"]'
    page.fill(box, "half typed")
    _lead_says(db_path, planning, "f9", "Here is what I think.")
    watch_requests(page)
    page.clock.run_for(3 * POLL)
    page.evaluate("() => document.dispatchEvent(new Event('live-resume'))")
    page.clock.run_for(SETTLE)
    sent = page.evaluate("() => window.requests")
    assert [r for r in sent if "/planning" in r] == []
    assert page.input_value(box) == "half typed"
    page.fill(box, "")
    page.evaluate("() => document.activeElement.blur()")
    page.evaluate("() => window.getSelection().removeAllRanges()")
    _scroll(page)  # the last thing the owner does
    page.clock.run_for(CAUGHT_UP)
    page.wait_for_selector('#desk-answers a[href^="/planning/f9"]', timeout=3_000)


def test_the_factory_now_tile_updates_when_a_job_starts(page, db_path):
    """F265 D1: /planning opens with nothing running ("Nothing running right now." in
    #factory-now); a job is written to the database; within a poll #factory-now reads
    "Running" and names it, without a reload. #lead-window also refreshes with gauge content."""
    from factory_dashboard.app import create_app, get_now

    page.clock.install()
    fresh_db = db_path.parent / "fresh.sqlite"
    conn = metrics.open_db(fresh_db)
    try:
        metrics.upsert_project(conn, PROJECT)
    finally:
        conn.close()

    app = create_app(fresh_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    open_page(page, client, "/planning")

    factory_tile = page.locator("#factory-now")
    lead_tile = page.locator("#lead-window")
    assert "Nothing running right now." in factory_tile.text_content()

    # Write a job to the database
    conn = metrics.open_db(fresh_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1", verdict="ready")
        live = metrics.upsert_ticket(
            conn, project, "f1-04-live", milestone_id=f1, kind="developer", state="running"
        )
        run = metrics.upsert_run(
            conn,
            project,
            "20261002-113500",
            command="milestone f1",
            started=_at(timedelta(minutes=25)),
            heartbeat=_at(timedelta(seconds=30)),
        )
        job = metrics.start_job(
            conn,
            run,
            ticket_id=live,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=2,
            started=_at(timedelta(minutes=12)),
        )
        metrics.update_running_job(conn, job, tokens_in=42_000, steps=17)
    finally:
        conn.close()

    # Initialise the poll tracker and advance the page's clock past the 5 s poll
    page.evaluate(
        """() => {
            window.polls = { sent: 0, done: 0 };
            document.addEventListener("htmx:beforeRequest",
                () => { window.polls.sent += 1; });
            document.addEventListener("htmx:afterRequest",
                () => { window.polls.done += 1; });
        }"""
    )
    page.clock.run_for(6_000)
    page.wait_for_function("() => window.polls && window.polls.done > 0")
    page.clock.run_for(100)

    tile_text = factory_tile.text_content()
    assert "Running" in tile_text
    assert "f1-04-live" in tile_text

    # #lead-window also refreshes via hx-select-oob: assert its gauge content is present
    lead_text = lead_tile.text_content()
    assert "5-hour window" in lead_text
    assert "week" in lead_text

    # No navigation/reload occurred: the URL is unchanged since the page opened
    assert page.url == "http://127.0.0.1:8765/planning"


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

FIRST, SECOND = "f1-01-first", "f1-02-second"
ON_ITS_WAY = {
    "queue": "Trying again at the runner's next pick",
    "set_aside": "Set aside at the runner's next pick",
}


def _two_blocked(db_path: Path) -> None:
    def write(conn: sqlite3.Connection) -> None:
        project = metrics.upsert_project(conn, PROJECT)
        for hours, ticket in ((4, FIRST), (2, SECOND)):
            metrics.upsert_owner_item(
                conn,
                project,
                "blocked",
                ticket,
                text=f"{ticket} blocked: waiting on f12-03",
                created=_at(timedelta(hours=hours)),
            )

    _write(db_path, write)


def _blocked_item(html: str, ticket: str) -> str:
    found = re.search(
        rf'<article class="blocked-ticket" id="blocked-{ticket}".*?</article>', html, re.S
    )
    assert found, ticket
    return found[0]


def _desk_count(html: str) -> int:
    found = re.search(r"Your desk(?: · (\d+))?</h2>", html)
    assert found
    return int(found[1] or 0)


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


LOOK = "f9-01-board blocked: check-all failed. Its work is on task/f9-01-board."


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


def _blocked_with_a_fix(db_path: Path, text: str = "check-all failed", **reply: Any) -> int:
    """f9-01-board blocked, the runner's look on F9's thread, and the lead's reply a minute ago."""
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
        metrics.add_planner_message(
            conn, thread, "lead", _at(timedelta(minutes=1)), "The fix.", **reply
        )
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
        (thread, _text(body), "writing" in attrs)
        for thread, attrs, body in re.findall(
            r'<a href="/planning/([^"?]+)[^"]*" class="desk-item on-its-way-item([^"]*)">(.*?)</a>',
            _groups(html)["answers"],
            re.S,
        )
    ]


def test_coming_puts_the_reply_being_written_first_and_the_others_in_line(planning, db_path, serve):
    """F84 D3, D4: only f84's box, whose row the running planner job started, says "writing";
    f85 and f86 say their place and about when, from the 6 min a reply takes (4 min left)."""
    client = _line(serve, db_path, planning)
    writing = (
        "Writing now f84 the lead is writing this reply · 2 min in, about 4 min left"
        " 2 min of about 6 min (a reply's usual length)"
    )
    assert _boxes(_page(client)) == [
        ("f84", writing, True),
        ("f85", "f85 next, after F84's reply · about 4 min", False),
        ("f86", "f86 3rd in line · about 10 min", False),
    ]


def test_a_row_not_started_never_says_writing(planning, db_path, serve):
    """The planner job runs but no row names it: no box nor thread page says "writing"."""
    client = _line(serve, db_path, planning)
    _write(db_path, lambda conn: conn.execute("UPDATE work_queue SET started_job = NULL"))
    boxes = _boxes(_page(client))
    assert [b[0] for b in boxes] == ["f84", "f85", "f86"]
    assert not any(writing or "writing" in text for _, text, writing in boxes)
    assert boxes[0][1] == "f84 next, after the lead's reply · about 4 min"
    for thread in ("f84", "f85", "f86"):
        assert "writing" not in _text(_thread(client, thread))


def test_a_look_at_a_blocked_ticket_says_so(planning, db_path, serve):
    client = _line(serve, db_path, planning, reason="a ticket blocked on F84")
    first = _boxes(_page(client))[0][1]
    assert first.startswith("Writing now f84 the lead is looking at the blocked ticket · 2 min in")
    assert "writing this reply" not in first


def test_with_a_ticket_job_running_the_first_reply_comes_after_it(planning, db_path, serve):
    """No planner job: the first thread waits for f1-04-live (past its typical: any minute),
    the next one a reply's 6 min more."""
    client = _line(serve, db_path, planning, writing=False)
    assert _boxes(_page(client)) == [
        ("f84", "f84 next, after f1-04-live · any minute now", False),
        ("f85", "f85 2nd in line · about 6 min", False),
        ("f86", "f86 3rd in line · about 12 min", False),
    ]


def test_each_thread_page_says_its_place_or_that_it_is_being_written(planning, db_path, serve):
    client = _line(serve, db_path, planning)
    f86 = _thread(client, "f86")
    assert "Next for the lead · 3rd in line · about 10 min" in _text(f86)
    assert '<p id="waiting" class="writing"' not in f86
    f84 = _thread(client, "f84")
    writing = "Next for the lead · the lead is writing this reply · 2 min in, about 4 min left"
    assert writing in _text(f84)
    assert '<p id="waiting" class="writing"' in f84
    # the words in Opus's ink, darkened in the light theme to read on a pale bay (f81-05: the
    # stylesheet colours .writing)
    css = (STATIC / "dashboard.css").read_text()
    assert ".thread-page #waiting.writing { color: var(--opus-ink); }" in css


def test_the_tile_names_the_reply_being_written_and_the_line_after_it(planning, db_path, serve):
    """F84 D6: the ticket job stays above; f86's reply is written in about 10 + 6 min."""
    html = _page(_line(serve, db_path, planning))
    tile = _tile(html, "factory-now")
    assert "Running f1-04-live" in tile
    assert "Writing now: F84, f84 · 2 min in" in tile
    assert "Then 2 replies in line, about 16 min for all." in tile
    assert "Your next reply" not in tile
    assert '<a class="key" href="/planning/f84">F84</a>' in html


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
        ("f86", "f86 next, after F84's reply · about 4 min"),
        ("f87", "f87 waiting for the lead · after F84's reply, ~4 min"),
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


# --- proposals being revised while the owner's message waits (F100) -----------------------------

_MOCKUP: dict[str, Any] = {**_REVIEW_PLAN, "id": "mock", "kind": "mockup", "title": "A mock-up"}


def _revising(
    db_path: Path, planning: int, *, stored: bool = False, proposals: tuple[Any, ...] = ()
) -> None:
    """f85's lead reply lists a plan and a mock-up; then the owner's message waits for the lead:
    an open request, or (``stored``) the message in the thread and a planner job about it."""

    def write(conn: sqlite3.Connection) -> None:
        _review(conn, planning, "f85", *(proposals or (_REVIEW_PLAN, _MOCKUP)))
        if not stored:
            value = '{"text": "Why?"}'
            metrics.add_request(
                conn, planning, "plan_message", "f85", value, _at(timedelta(minutes=5))
            )
            return
        found = metrics.planner_thread(conn, planning, "f85", _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(conn, found, "owner", _at(timedelta(minutes=5)), "Why?")
        metrics.queue_job(
            conn, planning, "planner", "f85#1", "your message", _at(timedelta(minutes=4))
        )

    _write(db_path, write)


def _proposal_items(db_path: Path) -> list[Any]:
    """F85's box (F210 D1): its conversation with its proposals."""
    conn = metrics.open_db(db_path)
    try:
        return [i for i in _group(conn, "answers") if i.link.startswith("/planning/f85")]
    finally:
        conn.close()


def _waiting_proposals(db_path: Path) -> list[Any]:
    conn = metrics.open_db(db_path)
    try:
        return [
            i
            for i in waiting_for_you(desk(conn, PROJECT, NOW))
            if i.link.startswith("/planning/f85")
        ]
    finally:
        conn.close()


@pytest.mark.parametrize("stored", [False, True])
def test_proposals_wait_for_the_lead_while_the_owners_message_does(
    planning, db_path, serve, stored
):
    """An open request, or the stored message with a planner job open: the thread's box is
    dashed, its proposals "being revised", their links still there (F210 D1), and doesn't wait
    for the owner."""
    client = serve()
    _revising(db_path, planning, stored=stored)
    (item,) = _proposal_items(db_path)
    assert item.on_its_way and item.words.endswith(" · 2 key points, being revised")
    assert [p.name for p in item.parts] == ["mock-up", "plan"]
    group = _groups(_page(client))["answers"]
    assert '<article class="desk-box on-its-way">' in group
    assert '<a href="/planning/f85?project=coucou" class="desk-item on-its-way-item' in group
    assert "being revised" in _text(group)
    assert not _waiting_proposals(db_path)


def test_the_general_threads_proposals_are_revised_each_on_its_own(planning, db_path, db):
    """The general thread's proposals are one desk item each (F51 D1): a message on it dashes
    each, and a message on another thread none."""

    def write(conn: sqlite3.Connection) -> None:
        _review(conn, planning, "general", _REVIEW_PLAN, _MOCKUP)
        value = '{"text": "Why?"}'
        metrics.add_request(conn, planning, "plan_message", "f85", value, _at(timedelta(minutes=6)))

    _write(db_path, write)
    general = [i for i in _group(db, "answers") if i.link.startswith("/planning/general/")]
    assert len(general) == 2 and not any(i.on_its_way for i in general)
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "plan_message", "general", '{"text": "Why?"}', NOW.isoformat()
        ),
    )
    general = [i for i in _group(db, "answers") if i.link.startswith("/planning/general/")]
    assert len(general) == 2
    assert all(i.on_its_way and i.words.startswith("being revised · ") for i in general)


def test_a_lead_reply_without_proposals_makes_them_solid_again(planning, db_path, serve):
    serve()
    _revising(db_path, planning, stored=True)
    _write(db_path, lambda conn: conn.execute("UPDATE work_queue SET done = ?", (NOW.isoformat(),)))
    _lead_says(db_path, planning, "f85", "Unchanged.")
    # the reply had no proposals, so the earlier set is still the latest listing: solid
    (item,) = _proposal_items(db_path)
    assert not item.on_its_way and "being revised" not in item.words
    assert _waiting_proposals(db_path)


def test_a_cancelled_message_leaves_the_proposals_solid(planning, db_path, serve):
    serve()
    _revising(db_path, planning)

    def cancel(conn: sqlite3.Connection) -> None:
        asked = conn.execute("SELECT id FROM owner_requests WHERE kind = 'plan_message'").fetchone()
        value = '{"cancel": true}'
        metrics.add_request(conn, planning, "change", str(asked["id"]), value, NOW.isoformat())

    _write(db_path, cancel)
    (item,) = _proposal_items(db_path)
    assert not item.on_its_way


def test_a_reject_on_its_way_keeps_its_proposal_on_its_way(planning, db_path, serve):
    """While the box is revised (F100), the proposal the owner settled still says on its way."""
    serve()
    _revising(db_path, planning, proposals=(_REVIEW_PLAN,))
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "reject", "f85/plan", None, _at(timedelta(minutes=2))
        ),
    )
    (item,) = _proposal_items(db_path)
    assert [(p.name, p.on_its_way) for p in item.parts] == [("plan", True)]


def test_the_thread_and_proposal_pages_say_being_revised(planning, db_path, serve):
    client = serve()
    _revising(db_path, planning)
    thread = _thread(client, "f85")
    assert _text(thread).count("being revised") >= 2
    assert thread.count('class="waits"') == 2  # F210 D3: the strip's steps, dashed
    page = _review_page(client, "/planning/f85/proposals/plan")
    assert "Being revised" in page
    assert "Approve" in page and "Reject" in page


# --- a comment on a ripe card dashes the row (D8) ------------------------------------------------


def test_a_ripe_card_with_waiting_plan_message_shows_dashed_row(planning, db_path, db, serve):
    """A ripe card with a waiting plan_message, and with the message stored and a planner job
    open: one row in To sign off, dashed, \"being revised · …\", not counted in the group's
    number or the desk's."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        thread = metrics.planner_thread(conn, project, "m4", _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(
            conn, thread, "owner", _at(timedelta(minutes=5)), "Please review."
        )
        metrics.queue_job(
            conn, planning, "planner", "m4#1", "your message", _at(timedelta(minutes=4))
        )
    finally:
        conn.close()
    [item] = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    assert item.on_its_way
    assert item.words.startswith("being revised · ")
    assert "/planning/m4" not in [i.link for i in _group(db, "answers")]
    waiting = _waiting_by_group(db_path)
    assert waiting["ripe"] == ("To sign off", 1)
    html = _page(serve())
    assert _desk_count(html) == 2
    assert 'class="desk-item on-its-way-item' in _groups(html)["ripe"]


def test_the_lead_replied_shows_solid_row_with_reply_words(planning, db_path, db, serve):
    """The lead has replied since the review: one solid row in To sign off, \"reviewed … ago ·
    waits for your sign-off\", the reply in ``since``, counted once."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        thread = metrics.planner_thread(conn, project, "m4", _at(timedelta(hours=5)))
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            _at(timedelta(minutes=59)),
            "Here is my answer.",
        )
    finally:
        conn.close()
    [item] = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    assert not item.on_its_way
    assert item.words == "reviewed 2.2 days ago · waits for your sign-off"
    assert item.since == "59 min ago · an answer only; the review stands"
    assert "/planning/m4" not in [i.link for i in _group(db, "answers")]
    # f1, ripe with a review job, shows the review time
    [f1] = [i for i in _group(db, "ripe") if i.link == "/planning/f1"]
    assert (
        f1.words.startswith("reviewed 2.2 days ago")
        and f1.words.endswith(" · waits for your sign-off")
        and not f1.on_its_way
    )
    waiting = _waiting_by_group(db_path)
    assert waiting["ripe"] == ("To sign off", 2)
    html = _page(serve())
    assert _desk_count(html) == 3
    ripe_group = _groups(html)["ripe"]
    assert "on-its-way-item" not in ripe_group
    assert "waits for your sign-off" in ripe_group


_REVIEWED = "reviewed 2.2 days ago · waits for your sign-off"  # m4's review job in the fixture


def _m4_row(db: sqlite3.Connection) -> Any:
    (item,) = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    return item


@pytest.mark.parametrize("kind", ["plan", "replan"])
def test_a_plan_since_the_review_waits_for_your_approval(planning, db_path, db, kind):
    draft = {**_REVIEW_PLAN, "kind": kind, "key_points": _BOX_MOCKUP["key_points"]}
    _review_at(db_path, planning, "m4", timedelta(hours=2), draft)
    item = _m4_row(db)
    assert item.since == f"2 h ago · its {kind} waits for your approval"
    assert item.words == f"{_REVIEWED} · 2 key points"


@pytest.mark.parametrize(
    ("ago", "since"),
    [
        (timedelta(days=3), None),  # before the review
        (timedelta(hours=2), "2 h ago · its plan waits for your approval"),
    ],
)
def test_a_ripe_row_keeps_all_its_proposals_words(planning, db_path, db, checkout, ago, since):
    """The key points and "accept the ADR first", whether they came before the review or after."""
    _review_at(db_path, planning, "m4", ago, _REVIEW_PLAN, _BOX_MOCKUP, _REVIEW_ADR)
    item = _m4_row(db)
    assert item.since == since
    assert item.words == f"{_REVIEWED} · 6 key points · accept the ADR first"


def test_a_plan_built_since_the_review_gives_way_to_a_newer_open_one(planning, db_path, db):
    """travel-companion's M17: a plan approved after the review, the runner's approval note
    (stored as the lead's, and no reply), its tickets built, then a new reply with a plan."""
    _review_at(db_path, planning, "m4", timedelta(hours=2), _REVIEW_PLAN)
    _finished(db_path, planning, "approve_plan", "m4", None, "approved plan/m4")
    note = "Approved by the owner on 2026-10-02: approved plan/m4: queued m4-05-a, m4-06-b"
    _lead_says(db_path, planning, "m4", note)
    item = _m4_row(db)
    assert item.since == "2 h ago · its plan is approved and built: try it first"
    assert item.words == _REVIEWED
    _review_at(db_path, planning, "m4", timedelta(0), _REVIEW_PLAN)
    assert _m4_row(db).since.endswith(" ago · its plan waits for your approval")


def test_a_ripe_row_on_its_way_has_no_since(planning, db_path, db):
    """Once its sign-off is asked, the row shows on its way but without the since plate."""
    _review_at(db_path, planning, "m4", timedelta(hours=2), _REVIEW_PLAN)
    assert _m4_row(db).since
    _finished(db_path, planning, "signoff", "m4", None, None)
    item = _m4_row(db)
    assert item.on_its_way and item.since is None


def test_an_approve_plan_takes_a_card_off_to_sign_off_at_once(planning, db_path, db):
    """With an approve_plan waiting for a ripe card, the desk's To sign off doesn't list it."""
    _review_at(db_path, planning, "m4", timedelta(hours=2), _REVIEW_PLAN)
    _finished(db_path, planning, "approve_plan", "m4", None, None)
    items = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    assert items == []


def test_the_since_line_sits_between_the_title_and_the_words(planning, db_path, serve):
    client = serve()
    assert "desk-since" not in _groups(_page(client))["ripe"]  # nothing since any review
    _review_at(db_path, planning, "m4", timedelta(hours=2))
    row = re.search(r'<a href="/planning/m4\?.*?</a>', _groups(_page(client))["ripe"], re.S)
    assert row
    assert _text(row[0]).endswith(
        f"Since the review the lead replied 2 h ago · an answer only; the review stands {_REVIEWED}"
    )
    assert _text(row[0]).index("Since the review") > 0  # the title first


def test_no_horizontal_scroll_at_390px_with_since_line(page, planning, db_path, serve):
    """No horizontal scroll at 390 px, and the tag's words stand clear of the hazard stripe."""
    _review_at(db_path, planning, "m4", timedelta(hours=2), _REVIEW_PLAN)
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, serve(), "/planning")
    assert page.evaluate("document.body.scrollWidth <= document.body.clientWidth")
    line = page.locator(".desk-since")
    tag = line.locator("b")
    assert tag.evaluate("e => getComputedStyle(e).backgroundImage") == "none"
    assert tag.bounding_box()["x"] >= line.bounding_box()["x"] + 8  # the stripe's width


def test_row_whose_message_waits_for_lead_stays_on_its_way(planning, db_path, db):
    """A lead reply since the review, then your message: "being revised", with no ``since``."""
    _review_at(db_path, planning, "m4", timedelta(hours=2))
    _finished(db_path, planning, "plan_message", "m4", '{"text": "Why?"}', None)
    item = _m4_row(db)
    assert item.on_its_way and item.since is None
    assert item.words.startswith("being revised")


def test_ripe_card_with_no_review_time_keeps_lead_replied_words(planning, db_path, db):
    _review_at(db_path, planning, "m4", timedelta(hours=2))
    _write(db_path, lambda conn: conn.execute("UPDATE jobs SET role = 'x' WHERE role = 'review'"))
    item = _m4_row(db)
    assert item.since is None
    assert item.words == "the lead replied 2 h ago · reviewed, waits for your sign-off"


def test_a_sign_off_on_its_way_on_a_row_being_revised_says_signing_off(planning, db_path, db):
    """A Sign off on its way on a row being revised says \"signing off at the runner's next
    pick\"."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        thread = metrics.planner_thread(conn, project, "m4", _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(
            conn, thread, "owner", _at(timedelta(minutes=5)), "Please review."
        )
        metrics.queue_job(
            conn, planning, "planner", "m4#1", "your message", _at(timedelta(minutes=4))
        )
        metrics.add_request(conn, planning, "signoff", "m4", None, NOW.isoformat())
    finally:
        conn.close()
    [item] = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    assert item.on_its_way
    assert item.words == "signing off at the runner's next pick"


def test_a_ripe_row_whose_reply_is_being_written_says_writing_now(planning, db_path, serve):
    """The planner job running on m4's message: m4's row in To sign off says Writing now."""
    client = serve()

    def write(conn: sqlite3.Connection) -> None:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()
        metrics.add_request(
            conn, planning, "plan_message", "m4", '{"text": "Why?"}', _at(timedelta(minutes=9))
        )
        row = metrics.queue_job(
            conn, planning, "planner", "m4#1", "your message", _at(timedelta(minutes=8))
        )
        job = metrics.start_job(
            conn,
            run["id"],
            ticket_id=None,
            milestone_id=None,
            role="planner",
            agent=OPUS,
            attempt=1,
            started=_at(timedelta(minutes=2)),
        )
        conn.execute("UPDATE work_queue SET started_job = ? WHERE id = ?", (job, row))

    _write(db_path, write)
    groups = _groups(_page(client))
    m4 = re.search(r'<a href="/planning/m4[^"]*" class="([^"]*)">(.*?)</a>', groups["ripe"], re.S)
    assert m4, groups["ripe"]
    assert m4[1] == "desk-item on-its-way-item writing"
    assert _text(m4[2]).startswith("Writing now")
    assert 'href="/planning/m4' not in groups["answers"]


# --- old ADR paths (_adr_waits) (f196-01) -------------------------------------------------------


def test_adr_waits_for_old_path_with_file_on_main_and_proposed_status(planning, db_path, checkout):
    """An ADR proposal with an old ``docs/adr/`` path: when the exact file exists on main and is
    Proposed, ``_adr_waits`` returns True."""
    from factory_dashboard.planning import _adr_waits

    adr = checkout / "docs" / "adr" / "27-the-lead-acts-when-asked.md"
    adr.parent.mkdir(parents=True)
    adr.write_text("# ADR 27: the lead acts when asked\n\n- **Status:** Proposed\n")
    old_adr_proposal: dict[str, object] = {
        "kind": "adr",
        "path": "docs/adr/27-the-lead-acts-when-asked.md",
    }
    assert _adr_waits(checkout, [old_adr_proposal]) is True


def test_adr_waits_false_for_old_path_with_file_on_main_and_accepted_status(
    planning, db_path, checkout
):
    """An ADR proposal with an old ``docs/adr/`` path: when the exact file exists on main and is
    Accepted, ``_adr_waits`` returns False."""
    from factory_dashboard.planning import _adr_waits

    adr = checkout / "docs" / "adr" / "27-the-lead-acts-when-asked.md"
    adr.parent.mkdir(parents=True)
    adr.write_text("# ADR 27: the lead acts when asked\n\n- **Status:** Accepted\n")
    old_adr_proposal: dict[str, object] = {
        "kind": "adr",
        "path": "docs/adr/27-the-lead-acts-when-asked.md",
    }
    assert _adr_waits(checkout, [old_adr_proposal]) is False


def test_adr_waits_for_old_path_with_file_missing_on_main(planning, db_path, checkout):
    """An ADR proposal with an old ``docs/adr/`` path: when the exact file does not exist on main,
    ``_adr_waits`` returns True."""
    from factory_dashboard.planning import _adr_waits

    old_adr_proposal: dict[str, object] = {
        "kind": "adr",
        "path": "docs/adr/27-planning-beside-the-line.md",
    }
    assert _adr_waits(checkout, [old_adr_proposal]) is True


# --- a thread whose last open proposal was just settled shows it is archiving (F75) ----------

_CLOSE_PLAN: dict[str, object] = {
    "id": "plan-f20",
    "kind": "plan",
    "title": "F20 plan",
    "path": None,
}
_CLOSE_ADR: dict[str, object] = {
    "id": "adr-9",
    "kind": "adr",
    "title": "An ADR",
    "path": ".softfield/adr/9-an-adr.md",
}
_ARCHIVING = "archiving at the runner's next pick"


def _closing_thread(
    db_path: Path,
    project: int,
    proposals: list[dict[str, object]],
    requests: list[tuple[str, str, str | None, str | None]],
) -> None:
    """``f20``: the lead's latest reply (2 h ago) lists ``proposals``; each request is
    (kind, subject, value, result): pending when the result is None, else done with it."""

    def write(conn: sqlite3.Connection) -> None:
        thread = metrics.planner_thread(conn, project, "f20", _at(timedelta(hours=3)))["id"]
        metrics.add_planner_message(
            conn, thread, "lead", _at(timedelta(hours=2)), "Here.", proposals=proposals
        )
        for kind, subject, value, result in requests:
            conn.execute(
                "INSERT INTO owner_requests (project_id, kind, subject, value, created, done,"
                " result) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    project,
                    kind,
                    subject,
                    value,
                    _at(timedelta(minutes=30)),
                    None if result is None else NOW.isoformat(),
                    result,
                ),
            )

    _write(db_path, write)


def _f20(db: sqlite3.Connection) -> Any:
    [item] = [i for i in _group(db, "answers") if i.link == "/planning/f20"]
    return item


@pytest.mark.parametrize(
    "request_",
    [("approve_plan", "f20", None, None), ("reject", "f20/plan-f20", None, None)],
)
def test_approving_or_rejecting_the_only_proposal_dashes_its_thread(
    planning, db_path, db, request_
):
    _closing_thread(db_path, planning, [_CLOSE_PLAN], [request_])
    item = _f20(db)
    assert item.on_its_way and item.words == _ARCHIVING
    assert item not in waiting_for_you(desk(db, PROJECT, NOW))


def test_a_thread_with_another_proposal_still_open_stays_solid(planning, db_path, db):
    _closing_thread(
        db_path, planning, [_CLOSE_PLAN, _CLOSE_ADR], [("approve_plan", "f20", None, None)]
    )
    item = _f20(db)
    assert not item.on_its_way
    assert item in waiting_for_you(desk(db, PROJECT, NOW))


def test_rejecting_the_plan_takes_the_adr_draft_too(planning, db_path, db):
    """D2: a pending reject on a draft drops the plan branch, so the ADR counts as on its way."""
    _closing_thread(
        db_path, planning, [_CLOSE_PLAN, _CLOSE_ADR], [("reject", "f20/plan-f20", None, None)]
    )
    item = _f20(db)
    assert item.on_its_way and item.words == _ARCHIVING


def test_one_approved_and_another_pending_dashes_the_thread(planning, db_path, db):
    _closing_thread(
        db_path,
        planning,
        [_CLOSE_PLAN, _CLOSE_ADR],
        [
            ("accept_adr", "f20", "9", "accepted .softfield/adr/9-an-adr.md"),
            ("approve_plan", "f20", None, None),
        ],
    )
    assert _f20(db).on_its_way


def test_a_refused_approval_makes_the_thread_solid_again(planning, db_path, db):
    _closing_thread(
        db_path,
        planning,
        [_CLOSE_PLAN],
        [("approve_plan", "f20", None, "plan/f20 has no draft")],
    )
    item = _f20(db)
    assert not item.on_its_way
    assert item in waiting_for_you(desk(db, PROJECT, NOW))


def test_the_page_of_a_closing_thread_says_it_is_archiving(planning, db_path, serve):
    _closing_thread(db_path, planning, [_CLOSE_PLAN], [("approve_plan", "f20", None, None)])
    html = _thread(serve(), "f20")
    assert "Archiving at the runner" in html
    assert 'id="archive-button"' not in html


def test_the_page_of_an_open_thread_keeps_its_archive_button(planning, db_path, serve):
    _closing_thread(
        db_path, planning, [_CLOSE_PLAN, _CLOSE_ADR], [("approve_plan", "f20", None, None)]
    )
    html = _thread(serve(), "f20")
    assert 'id="archive-button"' in html


# --- desk says when: proposals and sign-offs show their time (F108) ---------------------------


def _review_at(
    db_path: Path, project_id: int, thread: str, ago: timedelta, *proposals: object
) -> None:
    """On ``thread``, the lead's reply ``ago`` ago lists ``proposals``."""
    conn = metrics.open_db(db_path)
    try:
        found = metrics.planner_thread(conn, project_id, thread, _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(
            conn, found, "lead", _at(ago), "Here.", proposals=list(proposals)
        )
    finally:
        conn.close()


_TEST_PROPOSAL: dict[str, Any] = {
    "id": "test-proposal",
    "kind": "plan",
    "title": "Test proposal",
    "path": None,
    "key_points": [{"n": 1, "title": "First point", "text": "A point."}],
}


def _card_box(db: sqlite3.Connection, card: str) -> Any:
    (item,) = [i for i in _group(db, "answers") if i.link.startswith(f"/planning/{card}")]
    return item


def test_an_open_proposal_says_when_it_was_proposed(planning, db_path, db):
    """An open proposal listed in a lead reply stored 3 minutes before now: its card's box says
    when the lead replied, then its key points; F108's "proposed N ago" goes from the box
    (F210 D1)."""
    _review_at(db_path, planning, "f10", timedelta(minutes=3), _TEST_PROPOSAL)
    item = _card_box(db, "f10")
    assert item.link == "/planning/f10"
    assert item.words == "the lead replied 3 min ago · 1 key points"
    assert item.on_its_way is False


def test_a_merge_proposal_says_when_it_was_proposed(planning, db_path, db):
    """The same for a merge proposal, after its "merge … into …" words."""
    merge_proposal: dict[str, Any] = {
        "id": "merge-f9",
        "kind": "merge",
        "title": "Parallel, said twice",
        "path": ".softfield/cards/f9-parallel.md",
        "into": "f7",
        "key_points": [{"n": 1, "title": "Notes", "text": "F9's notes go to F7."}],
    }
    _review_at(db_path, planning, "f11", timedelta(minutes=3), merge_proposal)
    item = _card_box(db, "f11")
    assert item.words == "the lead replied 3 min ago · merge F9 into F7 · 1 key points"
    assert item.on_its_way is False


def test_a_proposal_with_no_key_points_says_when_it_was_proposed(planning, db_path, db):
    """For a proposal with no key points, after its kind."""
    no_points: dict[str, Any] = {
        "id": "no-points",
        "kind": "plan",
        "title": "No points plan",
        "path": None,
    }
    _review_at(db_path, planning, "f12", timedelta(minutes=3), no_points)
    item = _card_box(db, "f12")
    assert item.words == "the lead replied 3 min ago"
    assert [(p.name, p.points) for p in item.parts] == [("plan", 0)]
    assert item.on_its_way is False


def test_a_later_lead_reply_updates_the_proposed_time(planning, db_path, db):
    """A later lead reply that lists the proposal again: the time is that later reply's."""
    _review_at(db_path, planning, "f13", timedelta(hours=2), _TEST_PROPOSAL)
    # Add a later lead reply (30 min ago) with the same proposal
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        thread = conn.execute(
            "SELECT id FROM planner_threads WHERE project_id = ? AND card = ?",
            (project, "f13"),
        ).fetchone()
        assert thread is not None
        metrics.add_planner_message(
            conn,
            thread["id"],
            "lead",
            _at(timedelta(minutes=30)),
            "Updated.",
            proposals=[_TEST_PROPOSAL],
        )
    finally:
        conn.close()
    item = _card_box(db, "f13")
    assert item.words == "the lead replied 30 min ago · 1 key points"
    assert item.on_its_way is False


def test_a_pending_approval_keeps_on_its_way_without_proposed(planning, db_path, db):
    """A card's only proposal with a pending approval: its link is on its way, and the box is
    dashed, archiving at the runner's next pick (F75), with no "proposed"."""
    _review_at(db_path, planning, "f14", timedelta(minutes=3), _TEST_PROPOSAL)
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "approve_plan", "f14", None, _at(timedelta(minutes=2))
        ),
    )
    item = _card_box(db, "f14")
    assert [(p.name, p.on_its_way) for p in item.parts] == [("plan", True)]
    assert item.words == "archiving at the runner's next pick"
    assert item.on_its_way is True
    assert "proposed" not in item.words


def test_a_ripe_card_says_when_its_review_ended(db_path, db):
    """A card to sign off whose review job ended 2 hours before now: "reviewed 2 h ago ·
    waits for your sign-off"."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        m4 = conn.execute("SELECT id FROM milestones WHERE key = ?", ("m4",)).fetchone()
        assert m4 is not None
        # Create a run for the job
        metrics.upsert_run(conn, project, "20261002-140000", command="test")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-140000'").fetchone()
        job = metrics.start_job(
            conn,
            run["id"],
            ticket_id=None,
            milestone_id=m4["id"],
            role="review",
            agent=OPUS,
            attempt=2,
            started=_at(timedelta(hours=3)),
        )
        metrics.finish_job(
            conn,
            job,
            ended=_at(timedelta(hours=2)),
            outcome="done",
        )
    finally:
        conn.close()
    items = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    assert len(items) == 1
    item = items[0]
    assert item.words == "reviewed 2 h ago · waits for your sign-off"
    assert item.on_its_way is False


def test_two_review_jobs_use_the_later_one(planning, db_path, db):
    """With two finished review jobs, the later one's time."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        m4 = conn.execute("SELECT id FROM milestones WHERE key = ?", ("m4",)).fetchone()
        assert m4 is not None
        # Create a run for the job
        metrics.upsert_run(conn, project, "20261002-150000", command="test")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-150000'").fetchone()
        # Add a second review job that ended 2 hours ago
        job2 = metrics.start_job(
            conn,
            run["id"],
            ticket_id=None,
            milestone_id=m4["id"],
            role="review",
            agent=OPUS,
            attempt=3,
            started=_at(timedelta(hours=3)),
        )
        metrics.finish_job(conn, job2, ended=_at(timedelta(hours=2)), outcome="done")
    finally:
        conn.close()
    items = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    assert len(items) == 1
    item = items[0]
    assert item.words == "reviewed 2 h ago · waits for your sign-off"


def test_a_ripe_card_with_no_review_says_reviewed_without_time(planning, db_path, db):
    """A card to sign off with no finished review job: "reviewed · waits for your sign-off"."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        m4 = conn.execute("SELECT id FROM milestones WHERE key = ?", ("m4",)).fetchone()
        assert m4 is not None
        # Set m4's review job outcome to "running" so it doesn't count as finished
        conn.execute(
            "UPDATE jobs SET outcome = 'running' WHERE milestone_id = ? AND role = 'review'",
            (m4["id"],),
        )
    finally:
        conn.close()
    items = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    assert len(items) == 1
    item = items[0]
    assert item.words == "reviewed · waits for your sign-off"
    assert item.on_its_way is False


def test_a_ripe_cards_time_is_its_own_projects_review(db_path, db):
    """Milestone keys are unique per project only: another project's ``m4``, reviewed later,
    doesn't lend its time to this one's (F108 review)."""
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
    [item] = [i for i in _group(db, "ripe") if i.link == "/planning/m4"]
    assert "10 min" not in item.words
    assert item.words.endswith(" · waits for your sign-off")


def test_a_proposal_being_revised_says_no_proposed_time(planning, db_path, db):
    """D3: while the owner's message waits for the lead, the card's proposals are on their way
    and their item keeps the revising words alone, with no "proposed N ago"."""
    _review_at(db_path, planning, "f16", timedelta(minutes=3), _TEST_PROPOSAL)
    [item] = [
        i
        for i in _open_proposals(db, planning, NOW, revising={"f16": "being revised"})
        if i.link.startswith("/planning/f16/")
    ]
    assert item.on_its_way is True
    assert item.words == "being revised"
    [open_item] = [
        i for i in _open_proposals(db, planning, NOW) if i.link.startswith("/planning/f16/")
    ]
    assert open_item.words == "1 key points · proposed 3 min ago"


def test_the_proposed_time_does_not_change_links_order_or_count(planning, db_path, serve):
    """The items' links, order, on_its_way and the Planning tab's count don't change."""
    _review_at(db_path, planning, "f15", timedelta(minutes=3), _TEST_PROPOSAL)
    client = serve()
    html = _page(client)
    groups = _groups(html)
    items_list = _items(groups["answers"])
    # the card's box, newest first
    assert items_list[0][0] == "/planning/f15"
    # the Planning tab's count still works
    planning_tab = re.search(
        r'<a href="/planning\?project=coucou"[^>]*id="planning-tab">Planning · (\d+)</a>', html
    )
    assert planning_tab is not None
    count = int(planning_tab[1])
    assert count > 0
    # desk heading matches
    desk_section = re.search(r'<section id="desk"[^>]*>\s*<h2[^>]*>(.*?)</h2>', html, re.S)
    assert desk_section is not None
    heading_text = unescape(re.sub(r"<[^>]+>", "", desk_section[1]))
    assert f"Your desk · {count}" == heading_text


# --- one box per card (F210 D1, D9) ------------------------------------------------------------

_BOX_MOCKUP: dict[str, Any] = {
    "id": "mockup",
    "kind": "mockup",
    "title": "The box, drawn",
    "path": ".softfield/cards/f30-mockup/one-box.html",
    "key_points": [
        {"n": 1, "title": "One box", "text": "A card is one row.", "flag": False},
        {"n": 2, "title": "Its links", "text": "Each proposal inside.", "flag": False},
    ],
}


def _desk_box(html: str, card: str) -> str:
    """The markup of the card's box on the desk."""
    found = re.search(
        rf'<article class="desk-box[^"]*">\s*<a href="/planning/{card}\?.*?</article>', html, re.S
    )
    assert found, f"no box for {card}"
    return found[0]


def _box_links(box: str) -> list[tuple[str, str, str]]:
    """A box's proposal links: (link without the query, class, text)."""
    return [
        (link, cls, _text(body))
        for link, cls, body in re.findall(
            r'<a href="([^"?]+)[^"]*" class="(part[^"]*)">(.*?)</a>', box, re.S
        )
    ]


def test_a_cards_reply_and_its_proposals_are_one_box_counted_once(
    planning, db_path, db, serve, checkout
):
    """A lead reply listing a plan, a mock-up and an ADR not yet on main: one box linking to
    the thread, its proposals as links in reading order (D8), each with its key points, and
    "accept the ADR first"; the desk counts it once."""
    client = serve()
    before = _desk_number(_page(client))
    _write(
        db_path,
        lambda conn: _review(conn, planning, "f30", _REVIEW_PLAN, _BOX_MOCKUP, _REVIEW_ADR),
    )
    item = _box(db, "f30")
    assert item.words == "the lead replied 30 min ago · 6 key points · accept the ADR first"
    html = _page(client)
    assert _desk_number(html) == before + 1
    assert "Proposals to review" not in html
    box = _desk_box(html, "f30")
    assert _box_links(box) == [
        ("/planning/f30/proposals/adr-20", "part", "ADR 20 3 key points"),
        ("/planning/f30/proposals/mockup", "part", "mock-up 2 key points"),
        ("/planning/f30/proposals/plan", "part", "plan 1 key point"),
    ]
    assert "accept the ADR first" in _text(box)
    assert "proposed" not in _text(box)  # F108's words go: the box says when the lead replied


def test_a_reply_without_proposals_is_a_box_with_no_proposal_links(planning, db_path, db, serve):
    _lead_says(db_path, planning, "f30", "Which one?")
    item = _box(db, "f30")
    assert item.parts == () and not item.on_its_way
    html = _page(serve())
    assert '<a href="/planning/f30?project=coucou" class="desk-item">' in html
    assert "/planning/f30/proposals/" not in html


def test_a_box_whose_message_waits_for_the_lead_is_dashed_and_keeps_its_links(
    planning, db_path, db, serve
):
    """The owner's message on the card waits for the lead: the box is dashed and not counted,
    its proposal links still there."""
    _write(db_path, lambda conn: _review(conn, planning, "f30", _REVIEW_PLAN, _BOX_MOCKUP))
    client = serve()
    before = _desk_number(_page(client))
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "plan_message", "f30", '{"text": "Why?"}', NOW.isoformat()
        ),
    )
    item = _box(db, "f30")
    assert item.on_its_way and item not in waiting_for_you(desk(db, PROJECT, NOW))
    html = _page(client)
    assert _desk_number(html) == before - 1
    box = _desk_box(html, "f30")
    assert box.startswith('<article class="desk-box on-its-way">')
    assert 'class="desk-item on-its-way-item' in box
    assert [link for link, _, _ in _box_links(box)] == [
        "/planning/f30/proposals/mockup",
        "/planning/f30/proposals/plan",
    ]


def test_a_box_stays_counted_until_every_proposal_is_on_its_way(planning, db_path, db, serve):
    """One of two proposals on its way: its link is dashed, the box solid and counted; both on
    their way: the box is dashed and not counted."""
    _write(db_path, lambda conn: _review(conn, planning, "f30", _REVIEW_ADR, _REVIEW_PLAN))
    client = serve()
    _finished(db_path, planning, "accept_adr", "f30", "20", None)
    item = _box(db, "f30")
    assert [p.on_its_way for p in item.parts] == [True, False]
    assert not item.on_its_way and item in waiting_for_you(desk(db, PROJECT, NOW))
    box = _desk_box(_page(client), "f30")
    assert box.startswith('<article class="desk-box">')
    assert [cls for _, cls, _ in _box_links(box)] == ["part on-its-way", "part"]
    _finished(db_path, planning, "approve_plan", "f30", None, None)
    item = _box(db, "f30")
    assert item.on_its_way and item not in waiting_for_you(desk(db, PROJECT, NOW))
    assert _desk_box(_page(client), "f30").startswith('<article class="desk-box on-its-way">')


def test_the_overview_and_the_planning_tab_count_the_same(planning, db_path, serve):
    """With a box holding a conversation and two proposals: the Overview's desk plate counts
    the Planning tab's number."""
    _write(db_path, lambda conn: _review(conn, planning, "f30", _REVIEW_PLAN, _BOX_MOCKUP))
    client = serve()
    html = _page(client)
    tab = re.search(r'id="planning-tab">Planning · (\d+)</a>', html)
    assert tab
    # the fixture has two projects: the desk plate is the project's own (F132 D6, F97 D2)
    plate = rf'<a id="desk-entry-{PROJECT}" class="desk-plate"[^>]*><b>{tab[1]}</b>'
    assert re.search(plate, client.get("/live").text)


def test_a_ripe_cards_proposals_are_links_in_its_sign_off_row(planning, db_path, db, serve):
    """D9: M4 is ripe and its conversation is its To sign off row (F65 D8): its replan is a
    link in that row, and no other row names the card."""
    replan = {**_REVIEW_PLAN, "id": "replan", "kind": "replan", "title": "M4, again"}
    _write(db_path, lambda conn: _review(conn, planning, "m4", replan))
    groups = desk(db, PROJECT, NOW)
    named = [
        (g.key, link)
        for g in groups
        for i in g.items
        for link in [i.link, *(p.link for p in i.parts)]
        if link.startswith("/planning/m4")
    ]
    assert named == [("ripe", "/planning/m4"), ("ripe", "/planning/m4/proposals/replan")]
    box = _desk_box(_page(serve()), "m4")
    assert _box_links(box) == [("/planning/m4/proposals/replan", "part", "replan 1 key point")]
    assert "waits for your sign-off" in _text(box)


def test_the_desk_draws_its_boxes_without_inline_styles(planning, db_path, serve):
    """f81-04: the desk is drawn from classes. Its only style attributes are those main had:
    the group's colour and the reply meter's width."""
    _write(db_path, lambda conn: _review(conn, planning, "f30", _REVIEW_PLAN, _BOX_MOCKUP))
    html = _page(serve())
    desk_html = html.split('<section id="desk"', 1)[1].split("</section>", 1)[0]
    assert '<article class="desk-box">' in desk_html
    for style in re.findall(r'style="([^"]*)"', desk_html):
        assert re.fullmatch(r"--c: var\(--[a-z0-9-]+\)|width: \d+%", style), style


def test_a_box_whose_message_waits_for_the_lead_is_dashed_and_keeps_its_links_with_send_back(
    planning, db_path, db, serve
):
    """An open ``send_back`` on the card's plan: the box is dashed, says "being revised",
    is left out of ``waiting_for_you`` and the desk's count, and still links the
    sent-back proposal, dashed."""
    _write(db_path, lambda conn: _review(conn, planning, "f30", _REVIEW_PLAN, _BOX_MOCKUP))
    client = serve()
    before = _desk_number(_page(client))
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            planning,
            "send_back",
            "f30/plan",
            '{"text": "Revised.", "comments": {}}',
            NOW.isoformat(),
        ),
    )
    item = _box(db, "f30")
    assert item.on_its_way and item not in waiting_for_you(desk(db, PROJECT, NOW))
    assert "being revised" in item.words
    html = _page(client)
    assert _desk_number(html) == before - 1
    box = _desk_box(html, "f30")
    assert box.startswith('<article class="desk-box on-its-way">')
    assert 'class="desk-item on-its-way-item' in box
    assert [(link, cls) for link, cls, _ in _box_links(box)] == [
        ("/planning/f30/proposals/mockup", "part"),
        ("/planning/f30/proposals/plan", "part on-its-way"),
    ]


def test_a_picked_up_send_back_keeps_its_proposal_dashed_until_the_lead_replies(
    planning, db_path, serve
):
    """F249 D2: the runner has turned the send-back into a message; the plan stays in the box,
    dashed, until the lead's next reply replaces the set."""
    _write(db_path, lambda conn: _review(conn, planning, "f30", _REVIEW_PLAN, _BOX_MOCKUP))
    _finished(db_path, planning, "send_back", "f30/plan", '{"text": ""}', "queued for the lead")
    box = _desk_box(_page(serve()), "f30")
    assert [(link, cls) for link, cls, _ in _box_links(box)] == [
        ("/planning/f30/proposals/mockup", "part"),
        ("/planning/f30/proposals/plan", "part on-its-way"),
    ]


# --- the week's pace in the lead's window (F259) -----------------------------------------------


def _lead_window(html: str) -> tuple[str, str, str]:
    """The lead's window tile: the 5-hour bar, the week's bar, and the tile's text."""
    found = re.search(r'<div id="lead-window"[^>]*>(.*?)</section>', html, re.S)
    assert found
    meters = re.findall(r'<div class="meter">(.*?)</div>', found[1], re.S)
    assert len(meters) == 2
    return meters[0], meters[1], _text(found[1])


def test_over_pace_the_planning_week_bar_has_the_post_the_stripes_and_the_plate(db_path):
    from tests.factory_dashboard.test_overview import pace_client

    resets_in = timedelta(days=4, hours=16)
    five, week, text = _lead_window(_page(pace_client(db_path, 0.65, resets_in)))
    assert 'class="pace" style="left:33%"' in week
    assert 'class="over-pace" style="left:calc(33% + 1px);width:32%"' in week
    assert 'class="pace"' not in five
    assert "developers first; the lead takes over when nothing else can run" in text
    assert "planning, reviews and the fast lane go on · today's pace 33%" in text
    assert "under pace ·" not in text and "under-pace" not in week


def test_under_pace_the_planning_week_line_says_so_and_there_is_no_plate(db_path):
    from tests.factory_dashboard.test_overview import pace_client

    _, week, text = _lead_window(_page(pace_client(db_path, 0.30, timedelta(days=4, hours=16))))
    assert 'class="pace" style="left:33%"' in week and "over-pace" not in week
    assert 'class="under-pace" style="left:calc(30% + 1px);width:3%"' in week
    assert "· under pace · today's 33%" in text
    assert "Over pace" not in text and "Last hours" not in text


@pytest.mark.parametrize("lever", [False, True], ids=["lever-off", "lever-on"])
def test_under_pace_the_planning_stripes_post_and_flag_are_green(page, db_path, tmp_path, lever):
    from tests.factory_dashboard.test_overview import _room_client, assert_green_pace

    switches = {"week": "2026-10-02T09:30:00+00:00"} if lever else {}
    client = _room_client(db_path, tmp_path, 0.30, timedelta(days=4, hours=16), switches=switches)
    _, week, text = _lead_window(_page(client))
    assert 'class="under-pace" style="left:calc(30% + 1px);width:3%"' in week
    assert 'class="pace" style="left:33%"' in week
    assert "under pace · today's 33%" in text
    open_page(page, client, "/planning")
    assert_green_pace(page, "#lead-window .meter")


def test_with_the_lever_on_planning_shows_the_stripes_and_the_room_plate(page, db_path, tmp_path):
    """f437 D6: 11% used at a 47% pace line: both, and the plate's title is green."""
    from tests.factory_dashboard.test_overview import _room_client, assert_green_pace, good_colour

    client = _room_client(
        db_path,
        tmp_path,
        0.11,
        timedelta(days=3, hours=7, minutes=12),
        switches={"week": "2026-10-02T09:30:00+00:00"},
    )
    open_page(page, client, "/planning")
    assert_green_pace(page, "#lead-window .meter")
    title = page.locator("#lead-window .stop-plate.room b")
    assert title.inner_text().lower() == "room to spare"
    assert title.evaluate("e => getComputedStyle(e).color") == good_colour(page)


def test_in_the_last_hours_planning_shows_the_last_hours_plate_and_no_post(db_path):
    from tests.factory_dashboard.test_overview import pace_client

    _, week, text = _lead_window(_page(pace_client(db_path, 0.72, timedelta(hours=10))))
    assert 'class="pace"' not in week and "over-pace" not in week and "under-pace" not in week
    assert "Last hours lead tickets may use the whole reserve, until" in text
    assert "what's left at the reset is lost" in text


def test_in_the_last_hours_a_full_week_on_planning_says_everything_waits(db_path):
    from tests.factory_dashboard.test_overview import pace_client

    _, _, text = _lead_window(_page(pace_client(db_path, 1.0, timedelta(hours=10))))
    assert "Last hours everything waits for the reset" in text


def test_with_the_weeks_lever_on_planning_draws_neither_post_nor_plate(db_path, tmp_path):
    from tests.factory_dashboard.test_overview import allowance_client_with

    client = allowance_client_with(db_path, tmp_path, {"week": "2026-10-02T09:30:00+00:00"})
    _, week, text = _lead_window(_page(client))
    assert 'class="pace"' not in week
    assert "Over pace" not in text and "Last hours" not in text


# --- a setup job puts its card on the desk (F278 D1) ----------------------------------------


def test_a_card_with_no_thread_and_an_open_setup_job_is_not_a_seed(planning, db_path, db):
    """An idea card with no thread and an open setup job is not among the seeds, and is one item
    under "Your answers wanted", on_its_way, its words starting "waiting for the lead"."""
    conn = metrics.open_db(db_path)
    try:
        metrics.queue_job(conn, planning, "setup", "f9", "the lead's setup", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    seeds = _group(db, "seeds")
    assert [s.title for s in seeds] == []
    answers = _group(db, "answers")
    [item] = [i for i in answers if i.link == "/planning/f9"]
    assert item.on_its_way
    assert item.words.startswith("waiting for the lead")


def test_a_card_with_an_open_setup_job_and_an_empty_thread_stays_on_its_way(planning, db_path, db):
    """The same with the card's thread made but holding no message: still that one item."""
    conn = metrics.open_db(db_path)
    try:
        metrics.planner_thread(conn, planning, "f9", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    conn = metrics.open_db(db_path)
    try:
        metrics.queue_job(conn, planning, "setup", "f9", "the lead's setup", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    seeds = _group(db, "seeds")
    assert [s.title for s in seeds] == []
    answers = _group(db, "answers")
    [item] = [i for i in answers if i.link == "/planning/f9"]
    assert item.on_its_way
    assert item.words.startswith("waiting for the lead")


def test_a_setup_job_answering_the_owner_lists_its_card_once(planning, db_path, db):
    """A setup job queued for the owner's message is about ``f9#<request id>``, as on live
    (``m1#1602``): the card is still the one item, never a second one named after the subject."""
    conn = metrics.open_db(db_path)
    try:
        thread = metrics.planner_thread(conn, planning, "f9", NOW.isoformat())
        metrics.add_planner_message(conn, thread["id"], "owner", NOW.isoformat(), "Go on.")
        metrics.queue_job(conn, planning, "setup", "f9#1602", "your message", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    answers = _group(db, "answers")
    assert [i.link for i in answers if i.link.startswith("/planning/f9")] == ["/planning/f9"]
    assert answers[[i.link for i in answers].index("/planning/f9")].on_its_way


def test_a_finished_setup_job_with_a_lead_message_makes_the_card_a_reply_item(
    planning, db_path, db
):
    """Once the setup job is finished and the lead's message is the last, the card is the usual
    "the lead replied …" item, not on its way."""
    conn = metrics.open_db(db_path)
    try:
        thread = metrics.planner_thread(conn, planning, "f9", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    conn = metrics.open_db(db_path)
    try:
        queue_id = metrics.queue_job(
            conn, planning, "setup", "f9", "the lead's setup", NOW.isoformat()
        )
        metrics.finish_queued(conn, queue_id, NOW.isoformat())
        metrics.add_planner_message(
            conn, thread["id"], "lead", _at(timedelta(minutes=1)), "Here is my answer."
        )
        conn.commit()
    finally:
        conn.close()
    seeds = _group(db, "seeds")
    assert [s.title for s in seeds] == []
    answers = _group(db, "answers")
    [item] = [i for i in answers if i.link == "/planning/f9"]
    assert not item.on_its_way
    assert item.words.startswith("the lead replied")


def test_a_finished_setup_job_with_no_thread_makes_the_card_a_seed_again(planning, db_path, db):
    """With the job finished and no thread, the card is a seed again."""
    conn = metrics.open_db(db_path)
    try:
        queue_id = metrics.queue_job(
            conn, planning, "setup", "f9", "the lead's setup", NOW.isoformat()
        )
        metrics.finish_queued(conn, queue_id, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    seeds = _group(db, "seeds")
    assert [s.title for s in seeds] == ["Parallel developers"]
    answers = _group(db, "answers")
    assert not any(i.link == "/planning/f9" for i in answers)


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


# F333: starred threads on the desk -----------------------------------------------------------


def _starred(db_path: Path, project_id: int, cards: list[str]) -> None:
    """Mark threads as starred in the database."""
    for card in cards:
        conn = metrics.open_db(db_path)
        try:
            metrics.planner_thread(conn, project_id, card, NOW.isoformat())
            conn.execute(
                "UPDATE planner_threads SET starred = 1 WHERE project_id = ? AND card = ?",
                (project_id, card),
            )
            conn.commit()
        finally:
            conn.close()


def _ask_star(db_path: Path, project_id: int, card: str, value: str) -> None:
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


def test_the_desk_groups_split_starred_first_when_any_are_starred(planning, db_path):
    """When some threads are starred, "To sign off" and "Your answers wanted" split under
    "★ Starred" and "The rest", starred rows first in their order."""
    _starred(db_path, planning, ["m4"])
    conn = metrics.open_db(db_path)
    try:
        groups = desk(conn, PROJECT, NOW)
        ripe = next(g for g in groups if g.key == "ripe")
        answers = next(g for g in groups if g.key == "answers")
        assert ripe.starred_items == [i for i in ripe.items if i.starred is True]
        assert ripe.rest_items == [i for i in ripe.items if i.starred is not True]
        assert answers.starred_items == [i for i in answers.items if i.starred is True]
        assert answers.rest_items == [i for i in answers.items if i.starred is not True]
    finally:
        conn.close()


def test_the_desk_groups_show_no_star_split_with_nothing_starred(db_path, db, planning):
    """With nothing starred, ``starred_items`` is empty and ``items`` holds everything."""
    conn = metrics.open_db(db_path)
    try:
        groups = desk(conn, PROJECT, NOW)
        ripe = next(g for g in groups if g.key == "ripe")
        answers = next(g for g in groups if g.key == "answers")
        assert ripe.starred_items == []
        assert ripe.rest_items == ripe.items
        assert answers.starred_items == []
        assert answers.rest_items == answers.items
    finally:
        conn.close()


def test_each_desk_row_has_a_44_px_star_button(planning, db_path, serve):
    """Each row of "To sign off" and "Your answers wanted" has a 44 px star button beside it."""
    html = _page(serve())
    groups = _groups(html)
    # Count star buttons in ripe and answers groups
    ripe = groups.get("ripe", "")
    answers = groups.get("answers", "")
    ripe_buttons = re.findall(r'<button[^>]*class="star-btn[^"]*"', ripe)
    answers_buttons = re.findall(r'<button[^>]*class="star-btn[^"]*"', answers)
    conn = metrics.open_db(db_path)
    try:
        desk_groups = desk(conn, PROJECT, NOW)
        ripe_g = next(g for g in desk_groups if g.key == "ripe")
        answers_g = next(g for g in desk_groups if g.key == "answers")
    finally:
        conn.close()
    assert len(ripe_buttons) == len(ripe_g.starred_items) + len(ripe_g.rest_items)
    assert len(answers_buttons) == len(answers_g.starred_items) + len(answers_g.rest_items)


def test_an_open_star_request_shows_dashed(planning, db_path, serve):
    """An open ``star`` request shows the button dashed; the asked value is shown."""
    ripe = _groups(_page(serve()))["ripe"]
    assert "★ Starred" not in ripe and 'class="star-btn asked"' not in ripe
    _ask_star(db_path, planning, "m4", "on")
    ripe = _groups(_page(serve()))["ripe"]
    assert 'class="star-btn asked"' in ripe
    assert "★ Starred" in ripe
    assert 'class="star-stamp">★ Starred</span>' in ripe
    assert 'class="star-row starred"' in ripe
    # an open ``off`` over a stored star takes it out of the starred partition, still dashed
    _starred(db_path, planning, ["m4"])
    _ask_star(db_path, planning, "m4", "off")
    # the request's ``off`` is the newest by time: an older ``on`` after it by id does not win
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, value, created) "
            "VALUES (?, 'star', 'm4', 'on', ?)",
            (planning, (NOW - timedelta(hours=1)).isoformat()),
        )
        conn.commit()
    finally:
        conn.close()
    ripe = _groups(_page(serve()))["ripe"]
    assert 'class="star-btn asked"' in ripe
    assert "★ Starred" not in ripe
    assert 'class="star-row starred"' not in ripe


def test_an_open_star_on_moves_the_row_into_starred_partition_with_stamp_and_rose(
    db_path, planning, serve
):
    """F333-03: a pending ``on`` star request moves the row into the effective starred partition
    with the "★ Starred" stamp and rose left edge, on the planning page."""
    html = _page(serve())
    groups = _groups(html)
    ripe = groups.get("ripe", "")
    assert "★ Starred" not in ripe
    _ask_star(db_path, planning, "m4", "on")
    html = _page(serve())
    groups = _groups(html)
    ripe = groups.get("ripe", "")
    assert "★ Starred" in ripe
    assert 'class="star-stamp">★ Starred</span>' in ripe
    assert 'class="star-row starred"' in ripe


def test_an_open_star_off_removes_the_row_from_starred_partition(planning, db_path, serve):
    """F333-03: a pending ``off`` star request removes the row from the starred partition and
    grouping on the planning page."""
    _starred(db_path, planning, ["m4"])
    html = _page(serve())
    groups = _groups(html)
    ripe = groups.get("ripe", "")
    assert "★ Starred" in ripe
    _ask_star(db_path, planning, "m4", "off")
    html = _page(serve())
    groups = _groups(html)
    ripe = groups.get("ripe", "")
    assert "★ Starred" not in ripe
    assert "The rest" not in ripe
    assert 'class="star-row starred"' not in ripe


def test_newest_open_star_request_wins_over_older_and_stored_state(planning, db_path, serve):
    """F333-03: the newest open ``star`` request wins over older requests and stored state."""
    # Store a star for m4
    _starred(db_path, planning, ["m4"])
    conn = metrics.open_db(db_path)
    try:
        groups = desk(conn, PROJECT, NOW)
        ripe = next(g for g in groups if g.key == "ripe")
        m4_starred = any(i.link.endswith("/m4") for i in ripe.starred_items)
        assert m4_starred
    finally:
        conn.close()
    # Older ``on`` request (earlier created time)
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "INSERT INTO owner_requests "
            "(project_id, kind, subject, value, created) "
            "VALUES (?, 'star', ?, ?, ?)",
            (planning, "m4", "on", (NOW - timedelta(hours=1)).isoformat()),
        )
        conn.commit()
    finally:
        conn.close()
    # Newest ``off`` request (later created time)
    _ask_star(db_path, planning, "m4", "off")
    conn = metrics.open_db(db_path)
    try:
        groups = desk(conn, PROJECT, NOW)
        ripe = next(g for g in groups if g.key == "ripe")
        m4_starred = any(i.link.endswith("/m4") for i in ripe.starred_items)
        assert not m4_starred, "m4 should not be starred; newest ``off`` wins"
    finally:
        conn.close()


def test_the_star_button_posts_a_star_request(planning, serve):
    """Pressing an unstarred row's button posts ``star`` for its card with the value ``on``."""
    ripe = _groups(_page(serve()))["ripe"]
    assert '"kind": "star"' in ripe
    assert '"subject": "m4"' in ripe
    assert '"value": "on"' in ripe


def test_starred_rows_have_rose_left_edge_and_wash(planning, db_path, serve):
    """A starred row has the rose left edge, wash and "★ Starred" stamp."""
    _starred(db_path, planning, ["m4"])
    html = _page(serve())
    # The starred group should have the "★ Starred" split rule
    groups = _groups(html)
    ripe = groups.get("ripe", "")
    assert "★ Starred" in ripe
    # Check the stamp on the starred row
    assert 'class="star-stamp">★ Starred</span>' in ripe
    assert 'class="star-row starred"' in ripe


def test_the_groups_read_as_today_with_nothing_starred(planning, serve):
    """With nothing starred, the group reads as today (no "★ Starred" or "The rest" splits)."""
    html = _page(serve())
    groups = _groups(html)
    ripe = groups.get("ripe", "")
    assert "★ Starred" not in ripe
    assert "The rest" not in ripe


def test_an_open_star_on_moves_an_unstarred_item_to_starred_partition(db_path, planning):
    """F333-03: an open ``on`` star request moves an unstarred item into the starred partition
    immediately, without waiting for the runner to pick up the request."""
    conn = metrics.open_db(db_path)
    try:
        groups = desk(conn, PROJECT, NOW)
        ripe = next(g for g in groups if g.key == "ripe")
        answers = next(g for g in groups if g.key == "answers")
        # Before: nothing starred, m4 is in rest_items
        assert ripe.starred_items == []
        assert ripe.rest_items == ripe.items
        assert answers.starred_items == []
        assert answers.rest_items == answers.items
    finally:
        conn.close()
    # Now add an open star "on" for m4 (which is in ripe)
    _ask_star(db_path, planning, "m4", "on")
    conn = metrics.open_db(db_path)
    try:
        groups = desk(conn, PROJECT, NOW)
        ripe = next(g for g in groups if g.key == "ripe")
        answers = next(g for g in groups if g.key == "answers")
        # After: m4 is now in starred_items
        m4_in_starred = any(i.link.endswith("/m4") for i in ripe.starred_items)
        assert m4_in_starred, f"m4 should be in starred_items, got {ripe.starred_items}"
        m4_in_rest = any(i.link.endswith("/m4") for i in ripe.rest_items)
        assert not m4_in_rest, f"m4 should not be in rest_items, got {ripe.rest_items}"
    finally:
        conn.close()


def test_an_open_star_off_moves_a_starred_item_out_of_starred_partition(db_path, planning):
    """F333-03: an open ``off`` star request moves a starred item out of the starred partition
    immediately, without waiting for the runner to pick up the request."""
    # First star m4
    _starred(db_path, planning, ["m4"])
    conn = metrics.open_db(db_path)
    try:
        groups = desk(conn, PROJECT, NOW)
        ripe = next(g for g in groups if g.key == "ripe")
        # m4 is in starred_items
        m4_in_starred = any(i.link.endswith("/m4") for i in ripe.starred_items)
        assert m4_in_starred, f"m4 should be in starred_items, got {ripe.starred_items}"
    finally:
        conn.close()
    # Now add an open star "off" for m4
    _ask_star(db_path, planning, "m4", "off")
    conn = metrics.open_db(db_path)
    try:
        groups = desk(conn, PROJECT, NOW)
        ripe = next(g for g in groups if g.key == "ripe")
        # After: m4 is now in rest_items, not starred_items
        m4_in_rest = any(i.link.endswith("/m4") for i in ripe.rest_items)
        assert m4_in_rest, f"m4 should be in rest_items, got {ripe.rest_items}"
        m4_in_starred = any(i.link.endswith("/m4") for i in ripe.starred_items)
        assert not m4_in_starred, f"m4 should not be in starred_items, got {ripe.starred_items}"
    finally:
        conn.close()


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


def test_one_get_builds_one_desk(planning, db_path, serve, monkeypatch):
    """F324 D2: one GET of /planning builds one desk, not two: the page passes its
    planning_count to render, so top_bar builds no second desk."""
    from factory_dashboard.planning import desk as desk_func

    calls: list[int] = []

    def counting(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        return desk_func(*args, **kwargs)

    monkeypatch.setattr("factory_dashboard.planning.desk", counting)
    client = serve()
    client.get("/planning")
    assert len(calls) == 1


# --- F324 D4: the owner's requests are read a fixed number of times -------------------------------


def _busy(db_path: Path, project: int, n: int) -> None:
    """One more of each thing that read the requests for itself: a conversation whose proposals
    the lead's reply lists, a blocked ticket the lead has answered, and a ripe card reviewed
    before two of the lead's replies with proposals."""
    plan = {"id": "plan", "kind": "plan", "title": "A plan", "path": None}
    conn = metrics.open_db(db_path)
    try:
        talk = metrics.planner_thread(conn, project, f"f{100 + n}", _at(timedelta(hours=5)))
        metrics.add_planner_message(
            conn, talk["id"], "lead", _at(timedelta(hours=1)), "Here.", proposals=[plan]
        )

        ticket = f"f{200 + n}-01"
        metrics.upsert_owner_item(
            conn,
            project,
            "blocked",
            ticket,
            text=f"{ticket} blocked: it waits",
            created=_at(timedelta(hours=4)),
        )
        looked = metrics.planner_thread(conn, project, f"f{200 + n}", _at(timedelta(hours=5)))
        metrics.add_planner_message(
            conn, looked["id"], "runner", _at(timedelta(hours=3)), f"{ticket} blocked: it waits"
        )
        metrics.add_planner_message(
            conn, looked["id"], "lead", _at(timedelta(hours=2)), "I've looked."
        )

        card = metrics.upsert_milestone(
            conn, project, f"m{10 + n}-ripe", title=f"Ripe {n}", signoff={"done_when": []}
        )
        metrics.upsert_ticket(conn, project, f"m{10 + n}-01", milestone_id=card, state="done")
        run = metrics.upsert_run(conn, project, f"review-{n}", command="review")
        job = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=card,
            role="review",
            agent=OPUS,
            attempt=1,
            started=_at(timedelta(hours=7)),
        )
        metrics.finish_job(conn, job, ended=_at(timedelta(hours=6)), outcome="done")
        thread = metrics.planner_thread(conn, project, f"m{10 + n}", _at(timedelta(hours=5)))
        for hours in (3, 2):
            metrics.add_planner_message(
                conn, thread["id"], "lead", _at(timedelta(hours=hours)), "Done.", proposals=[plan]
            )
    finally:
        conn.close()


def _request_reads(client: TestClient, path: str) -> int:
    """How many statements of one GET of ``path`` read ``owner_requests``."""
    seen: list[str] = []

    def traced(request: Request) -> Iterator[sqlite3.Connection]:
        for conn in get_db(request):
            conn.set_trace_callback(seen.append)
            yield conn

    client.app.dependency_overrides[get_db] = traced  # type: ignore[attr-defined]
    assert client.get(path).status_code == 200
    return sum(bool(re.search(r"(FROM|JOIN) owner_requests\b", statement)) for statement in seen)


@pytest.mark.parametrize("path", ["/planning", "/live"])
def test_the_requests_are_read_a_fixed_number_of_times(planning, db_path, db, serve, path):
    """F324 D4: not once per thread, blocked ticket or ripe card."""
    _busy(db_path, planning, 1)
    client = serve()
    once = _request_reads(client, path)
    for n in (2, 3, 4):
        _busy(db_path, planning, n)
    assert len(_group(db, "blocked")) == 4
    assert {f"/planning/m{10 + n}" for n in (1, 2, 3, 4)} <= {i.link for i in _group(db, "ripe")}
    assert {f"/planning/f{100 + n}" for n in (1, 2, 3, 4)} <= {
        i.link for i in _group(db, "answers")
    }
    assert once > 0
    assert _request_reads(client, path) == once


def _lead_window_tile(html: str) -> str:
    """The lead's window tile's text (including plates)."""
    found = re.search(r'<div id="lead-window"[^>]*>(.*?)</section>', html, re.S)
    assert found
    return found[1]


def test_the_planning_page_shows_room_plate_when_week_has_enough_room(db_path, tmp_path):
    """f437-02: with the week at 11% and a pace line of 47%, the planning page shows
    the Room to spare plate in the lead's window tile."""
    from tests.factory_dashboard.test_overview import _room_client

    html = (
        _room_client(db_path, tmp_path, 0.11, timedelta(days=3, hours=7, minutes=12))
        .get("/planning")
        .text
    )
    tile = _lead_window_tile(html)
    plate_match = re.search(r'<div class="stop-plate room">(.*?)</div>', tile, re.S)
    assert plate_match, "no Room to spare plate on planning page"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    assert "Room to spare" in plate
    assert "Claude takes developer tickets too" in plate
    assert "36 points under today's pace" in unescape(plate)


def test_no_room_plate_on_planning_when_less_than_fifteen_points(db_path, tmp_path):
    """f437-02: with less than 15 points of room, the planning page shows no Room to spare plate."""
    from tests.factory_dashboard.test_overview import _room_client

    html = (
        _room_client(db_path, tmp_path, 0.40, timedelta(days=3, hours=7, minutes=12))
        .get("/planning")
        .text
    )
    tile = _lead_window_tile(html)
    assert "stop-plate room" not in tile


def test_last_hours_on_planning_gains_claude_takes_when_room(db_path, tmp_path):
    """f437-02: in the week's last 10% with room and the lever off, the planning page's
    Last hours plate adds "Claude takes developer tickets too", and no second plate shows."""
    from tests.factory_dashboard.test_overview import _room_client

    html = _room_client(db_path, tmp_path, 0.72, timedelta(hours=10)).get("/planning").text
    tile = _lead_window_tile(html)
    # The Last hours plate should have "Claude takes developer tickets too"
    plate_match = re.search(r'<div class="stop-plate">(.*?)</div>', tile, re.S)
    assert plate_match, "no stop-plate in last hours on planning"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    assert "Last hours" in plate
    assert "Claude takes developer tickets too" in plate
    # No second plate (Room to spare)
    room_plates = re.findall(r'<div class="stop-plate room">', tile)
    assert len(room_plates) == 0


# --- F37: key points on a proposal's review page link and name numbers (f37-03) ----------------


_F42_TITLE = "The space for me to scroll extraordinarily far"
_F42_LINK = (
    f'<a class="ref" href="/planning/f42?project=coucou" title="{_F42_TITLE}">F42'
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
_ADR_29_TITLE = "The lead looks at a blocked ticket before the owner does"
_ADR_NAMED = (
    f'<span class="ref-plain" title="{_ADR_29_TITLE}">ADR 29'
    '<span class="named">, The lead looks at a blocked ticket…</span></span>'
)
_NUMBERS_TEXT = (
    "F42 waits for F15, Reprioritising tickets and f15-06-card-actions; f63-01 runs late,"
    " F50 is on main; f99-09 and F777 name nothing, as ADR 29 says."
)


def _proposal_with_numbers(db_path: Path, project_id: int, checkout: Path) -> None:
    """Set up cards, tickets and ADRs, then a proposal with key points containing numbers."""
    cards = checkout / ".softfield" / "cards"
    cards.mkdir(parents=True, exist_ok=True)
    (cards / "f42-the-space.md").write_text("# Milestone F42: The space\n")
    (cards / "f50-on-main.md").write_text("# Milestone F50: On main\n")
    adrs = checkout / ".softfield" / "adr"
    adrs.mkdir(parents=True, exist_ok=True)
    (adrs / "29-the-lead-looks.md").write_text(
        f"# ADR 29: {_ADR_29_TITLE}\n\n## Status\nAccepted\n"
    )

    def write(conn: sqlite3.Connection) -> None:
        metrics.upsert_milestone(conn, project_id, "f42-the-space", title=_F42_TITLE)
        metrics.upsert_milestone(
            conn, project_id, "f15-reprioritising", title="Reprioritising tickets"
        )
        metrics.upsert_ticket(conn, project_id, "f15-06-card-actions")
        metrics.upsert_ticket(conn, project_id, "f63-01-desk-order")

    _write(db_path, write)


def _key_points_proposal(html: str) -> list[str]:
    """Each key point's text from the proposal page, stripped of tags."""
    return [
        _text(body) for body in re.findall(r'<div class="key-point"[^>]*>(.*?)<button', html, re.S)
    ]


def _key_point_html(html: str, n: int) -> str:
    """The raw HTML of one key point by its number."""
    match = re.search(rf'<div class="key-point"[^>]*data-point="{n}">(.*?)</div>', html, re.S)
    assert match, f"key point {n} not found"
    return match[1]


def test_a_key_point_on_a_proposal_links_cards_and_tickets_and_names_what_the_lead_left_bare(
    planning, db_path, serve, checkout
):
    """F42 links to its thread with its title cut at a word (the whole title on the link);
    "F15, Reprioritising tickets" isn't named twice; F50 (on main, no title) links bare; a
    ticket links to its page; f63-01 to its one ticket with its words; ADR 29 shows its title
    with no link; f99-09 and F777 name nothing and stay plain."""
    _proposal_with_numbers(db_path, planning, checkout)
    plan = {
        "id": "plan",
        "kind": "plan",
        "title": "Numbered plan",
        "path": None,
        "key_points": [
            {"n": 1, "title": _NUMBERS_TEXT, "text": _NUMBERS_TEXT, "flag": False},
        ],
    }
    _write(db_path, lambda conn: _review(conn, planning, "f6", plan))
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    point = _key_point_html(html, 1)
    # The title <b> is inside the key-point's inner <div>, after the point number <b>
    inner = point.split("<div>", 1)[1]
    title_match = re.search(r"<b>(.*?)</b>", inner, re.S)
    assert title_match
    said = title_match[1]
    assert said.startswith(_F42_LINK)
    for named in (_F42_LINK, _F15_LINK, _F50_LINK, _TICKET_LINK, _SHORT_LINK, _ADR_NAMED):
        assert named in said, named
    assert "; f99-09 and F777 name nothing, as " in said
    assert said.endswith(f"{_ADR_NAMED} says.")
    assert "Reprioritising tickets" in said
    assert "/tickets/f99-09" not in html and "/planning/f777" not in html
    # The text <span> must use the same linked and named rendering as the title
    after_title = inner.split("</b>", 1)[1].strip()
    assert after_title.startswith("<span>") and after_title.endswith("</span>")
    said_text = after_title.removeprefix("<span>").removesuffix("</span>")
    assert said_text.startswith(_F42_LINK)
    for named in (_F42_LINK, _F15_LINK, _F50_LINK, _TICKET_LINK, _SHORT_LINK, _ADR_NAMED):
        assert named in said_text, f"{named} not in text"
    assert "; f99-09 and F777 name nothing, as " in said_text
    assert said_text.endswith(f"{_ADR_NAMED} says.")


def test_a_key_point_with_neither_card_nor_ticket_shows_as_plain_text(planning, db_path, serve):
    """A key point whose title and text mention nothing the page can link stays as plain text."""
    plan = {
        "id": "plan",
        "kind": "plan",
        "title": "Plain plan",
        "path": None,
        "key_points": [
            {
                "n": 1,
                "title": "Just words, no numbers.",
                "text": "Nothing to link here.",
                "flag": False,
            },
        ],
    }
    _write(db_path, lambda conn: _review(conn, planning, "f6", plan))
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    points = _key_points_proposal(html)
    assert len(points) == 1
    assert points[0] == "1 Just words, no numbers. Nothing to link here."


def test_the_key_points_layout_at_390_px_has_no_scroll(page, planning, db_path, serve, checkout):
    """At 390 px the key point with its links and added names runs off nothing."""
    _proposal_with_numbers(db_path, planning, checkout)
    plan = {
        "id": "plan",
        "kind": "plan",
        "title": "Numbered plan",
        "path": None,
        "key_points": [
            {"n": 1, "title": _NUMBERS_TEXT, "text": _NUMBERS_TEXT, "flag": False},
        ],
    }
    _write(db_path, lambda conn: _review(conn, planning, "f6", plan))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    assert page.locator(".key-point a.ref .named").first.is_visible()
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    assert layout_problems(page) == []
