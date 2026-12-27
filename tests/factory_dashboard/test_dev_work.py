"""What a card holds for the developers (F146): ``DevWork`` on ``board.board``'s cards, and the
developers' view of ``/board``."""

import json
import re
import sqlite3
from collections.abc import Callable
from html import unescape
from pathlib import Path
from typing import Any

import pytest

from factory_dashboard.board_page import _hours
from factory_dashboard.dev_work import DevWork
from factory_dashboard.queries import connect
from runner import metrics
from tests.factory_dashboard.conftest import NOW, ORIGIN, PROJECT, _client, open_page
from tests.factory_dashboard.test_board import (
    _columns,
    _drag,
    _head,
    _links,
    _live_job,
    _page,
    _planted,
    _slot,
    card,
    read,
    write,
)
from tests.layout import PHONE

# --- the developers' line (F146 D1-D4) -------------------------------------------------------


def _tickets(
    *rows: tuple[str, str, str, str, tuple[str, ...]],
) -> Callable[[sqlite3.Connection, int], None]:
    """Planted cards with tickets: (card, ticket, kind, state, depends_on); files from
    ``FILES`` when the ticket id is in it."""

    def change(conn: sqlite3.Connection, p: int) -> None:
        made: dict[str, int] = {}
        for card_key, ticket, kind, state, deps in rows:
            if card_key not in made:
                _planted((card_key, 1))(conn, p)  # near the front of the queue
                made[card_key] = metrics.upsert_milestone(conn, p, card_key)
            metrics.upsert_ticket(
                conn,
                p,
                ticket,
                milestone_id=made[card_key],
                kind=kind,
                state=state,
                depends_on=list(deps),
                files=FILES.get(ticket, []),
            )

    return change


FILES: dict[str, list[str]] = {}


def _work(db: Path, key: str, **filters: Any):
    found = read(db, developers=True, **filters)
    return next(
        c for cards in found.stages.values() for c in cards if c.full_key == key.lower()
    ).developers


def test_developer_work_is_none_without_the_view(board_db):
    found = read(board_db)
    assert all(c.developers is None for cards in found.stages.values() for c in cards)
    assert found.developers == (0, 0, None)
    assert read(board_db, developers=True).line == found.line


def test_a_developer_ticket_that_can_start_is_now_and_one_after_it_is_after(db_path):
    write(
        db_path,
        _tickets(
            ("f60-a", "f60-01", "developer", "ready", ()),
            ("f60-a", "f60-02", "developer", "ready", ("f60-01",)),
            ("f60-a", "f60-03", "lead", "ready", ("f60-02",)),
        ),
    )
    work = _work(db_path, "F60-A")
    assert (work.look, work.now, work.after, work.waiting, work.waits_for) == ("can", 1, 1, 0, ())
    assert work.then == "f60-03"


def test_a_card_with_only_developer_tickets_says_review_next(db_path):
    write(db_path, _tickets(("f61-a", "f61-01", "developer", "ready", ())))
    assert _work(db_path, "F61-A").then == "review"


def test_a_developer_ticket_after_a_lead_one_waits_even_through_another_developer(db_path):
    write(
        db_path,
        _tickets(
            ("f62-a", "f62-01", "lead", "ready", ()),
            ("f62-a", "f62-02", "developer", "ready", ("f62-01",)),
            ("f62-a", "f62-03", "developer", "ready", ("f62-02",)),
        ),
    )
    work = _work(db_path, "F62-A")
    assert (work.look, work.now, work.after, work.waiting) == ("waits", 0, 0, 2)
    assert work.waits_for == ("f62-01",)
    assert work.then is None


def test_a_set_aside_or_unknown_dependency_waits_under_its_own_id(db_path):
    write(
        db_path,
        _tickets(
            ("f63-a", "f63-01", "developer", "later", ()),
            ("f63-a", "f63-02", "developer", "ready", ("f63-01", "nowhere-01")),
        ),
    )
    work = _work(db_path, "F63-A")
    assert (work.look, work.waits_for) == ("waits", ("f63-01", "nowhere-01"))


def test_a_card_with_a_ticket_that_can_run_and_one_that_waits_is_can(db_path):
    write(
        db_path,
        _tickets(
            ("f64-a", "f64-01", "lead", "ready", ()),
            ("f64-a", "f64-02", "developer", "ready", ("f64-01",)),
            ("f64-a", "f64-03", "developer", "ready", ()),
        ),
    )
    work = _work(db_path, "F64-A")
    assert (work.look, work.now, work.waiting, work.then) == ("can", 1, 1, "f64-01")


def test_a_lead_only_card_and_the_other_stages_look_none(db_path):
    write(db_path, _tickets(("f65-a", "f65-01", "lead", "ready", ())))
    found = read(db_path, developers=True)
    assert card(found, "F65").developers == DevWork("none")
    assert all(
        c.developers == DevWork("none")
        for stage in ("seed", "sprouting", "ripe", "harvested")
        for c in found.stages[stage]
    )


def test_a_ticket_under_a_protected_path_is_the_lead_s_with_a_checkout(db_path, tmp_path):
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield" / "protected-paths.txt").write_text("runner/**\n", encoding="utf-8")
    FILES["f66-01"] = ["runner/x.py"]
    try:
        write(db_path, _tickets(("f66-a", "f66-01", "developer", "ready", ())))
        assert _work(db_path, "F66-A").look == "can"  # no checkout: kind alone
        write(db_path, lambda conn, p: metrics.upsert_project(conn, PROJECT, repo=str(tmp_path)))
        assert _work(db_path, "F66-A").look == "none"
    finally:
        FILES.clear()


def test_the_board_counts_the_cards_and_tickets_developers_can_work_on(db_path):
    write(
        db_path,
        _tickets(
            ("f67-a", "f67-01", "developer", "ready", ()),
            ("f67-a", "f67-02", "developer", "ready", ("f67-01",)),
            ("f68-b", "f68-03", "developer", "ready", ("f68-04",)),
            ("f68-b", "f68-04", "lead", "ready", ()),
        ),
    )
    # two tickets times the fixture's one merged ticket, 10 minutes long
    assert read(db_path, developers=True).developers == (1, 2, 20.0)


def test_a_planted_card_with_every_ticket_done_says_review_next(db_path):
    write(db_path, _tickets(("f69-a", "f69-01", "developer", "done", ())))
    assert _work(db_path, "F69-A") == DevWork("none", then="review")
    _, words = _slot(_page(_client(db_path), "?view=developers"), "/milestones/f69-a")
    assert words == "every ticket done · then Claude's review"


# --- the developer's view (f146-02, after .softfield/cards/f146-mockup/developers-only.html) ------


def _lever(html: str) -> tuple[str, str]:
    """The lever's link and whether it is on."""
    found = re.search(
        r'<a href="([^"]*)" class="lever" role="switch" aria-checked="(true|false)"', html
    )
    assert found
    return unescape(found[1]), found[2]


def _three_looks(db: Path) -> None:
    """F70 developers can work on (1 running now, 5 after it, then the lead's f70-07), F71 whose
    two developer tickets wait for the lead's f71-01, and F72, lead only."""
    write(
        db,
        _tickets(
            ("f70-a", "f70-01", "developer", "running", ()),
            *[("f70-a", f"f70-0{n}", "developer", "ready", ("f70-01",)) for n in range(2, 7)],
            ("f70-a", "f70-07", "lead", "ready", ("f70-02",)),
            ("f71-a", "f71-01", "lead", "ready", ()),
            ("f71-a", "f71-02", "developer", "ready", ("f71-01",)),
            ("f71-a", "f71-03", "developer", "ready", ("f71-01",)),
            ("f72-a", "f72-01", "lead", "ready", ()),
        ),
    )


def test_the_lever_comes_after_the_kinds_off_and_links_to_the_view(board_client):
    html = _page(board_client)
    form = re.search(r'<form id="board-filter"(.*?)</form>', html, re.S)
    assert form
    assert form[1].index('class="kinds"') < form[1].index('class="lever"')
    assert _lever(html) == (f"/board?project={PROJECT}&view=developers", "false")
    assert 'name="view"' not in form[1]

    on = _page(board_client, "?view=developers&q=duck&kind=bug")
    assert _lever(on) == (f"/board?project={PROJECT}&q=duck&kind=bug", "true")
    # searching or picking a kind sends the view with them
    form = re.search(r'<form id="board-filter"(.*?)</form>', on, re.S)
    assert form
    assert '<input type="hidden" name="view" value="developers">' in form[1]
    assert _lever(_page(board_client, "?q=duck&kind=bug"))[0] == (
        f"/board?project={PROJECT}&q=duck&kind=bug&view=developers"
    )


def test_each_planted_card_says_what_it_holds_for_developers(db_path):
    _three_looks(db_path)
    html = _page(_client(db_path), "?view=developers")
    assert 'class="field dev-view"' in html
    assert _slot(html, "/milestones/f70-a") == (
        ["dev-can"],
        "developers: working on f70-01 · 5 after it · then the lead's f70-07",
    )
    assert _slot(html, "/milestones/f71-a") == (
        ["dev-waits"],
        "2 developer tickets wait for f71-01",
    )
    assert _slot(html, "/milestones/f72-a") == (["dev-none"], "lead only")


def test_the_planted_head_counts_what_developers_can_work_on_and_how_long(db_path, monkeypatch):
    _three_looks(db_path)
    monkeypatch.setattr("factory_dashboard.board.ticket_minutes", lambda conn, p: [50.5, 40, 60])
    head = _head(_columns(_page(_client(db_path), "?view=developers"))["planted"])
    # one card, its six developer tickets (1 running + 5 ready), 6 × the median 50.5 minutes
    assert head.endswith(
        "Developers can work on 1 card, 6 tickets , about 5 h 03 min,"
        " before every developer ticket left waits for the lead"
    )
    assert _hours(45.4) == "45 min"


def test_a_running_dev_ticket_lights_its_card(db_path):
    """A card with a running developer ticket and a ready lead ticket is lit and reads
    "developers: working on f70-01 · then the lead's f70-02"."""
    write(
        db_path,
        _tickets(
            ("f70-a", "f70-01", "developer", "running", ()),
            ("f70-a", "f70-02", "lead", "ready", ("f70-01",)),
        ),
    )
    work = _work(db_path, "F70-A")
    assert work.look == "can"
    assert work.running == ("f70-01",)
    assert work.now == 0
    assert work.after == 0
    assert work.then == "f70-02"
    html = _page(_client(db_path), "?view=developers")
    assert _slot(html, "/milestones/f70-a") == (
        ["dev-can"],
        "developers: working on f70-01 · then the lead's f70-02",
    )


def test_a_dev_ticket_after_a_running_one_counts_as_after_not_waits(db_path):
    """A card with a running developer ticket and a ready developer ticket that depends on it
    is lit and reads "developers: working on f70-01 · 1 after it · then Claude's review",
    and doesn't say the second ticket waits for the lead."""
    write(
        db_path,
        _tickets(
            ("f70-a", "f70-01", "developer", "running", ()),
            ("f70-a", "f70-02", "developer", "ready", ("f70-01",)),
        ),
    )
    work = _work(db_path, "F70-A")
    assert work.look == "can"
    assert work.running == ("f70-01",)
    assert work.now == 0
    assert work.after == 1
    assert work.then == "review"
    html = _page(_client(db_path), "?view=developers")
    assert _slot(html, "/milestones/f70-a") == (
        ["dev-can"],
        "developers: working on f70-01 · 1 after it · then Claude's review",
    )


def test_an_escalated_dev_ticket_reads_tried_and_now_with_the_lead(db_path):
    """A card with an escalated developer ticket and a ready lead ticket is faded and reads
    "developers tried f72-01 · now with the lead"."""
    write(
        db_path,
        _tickets(
            ("f72-a", "f72-01", "developer", "escalated", ()),
            ("f72-a", "f72-02", "lead", "ready", ()),
        ),
    )
    work = _work(db_path, "F72-A")
    assert work.look == "none"
    assert work.with_lead == ("f72-01",)
    assert work.waiting == 0
    html = _page(_client(db_path), "?view=developers")
    assert _slot(html, "/milestones/f72-a") == (
        ["dev-none"],
        "developers tried f72-01 · now with the lead",
    )
    # a faded card isn't among the cards developers can work on
    assert read(db_path, developers=True).developers[:2] == (0, 0)


@pytest.mark.parametrize("kind", ["direction", "last-attempt"])
def test_a_direction_waits_for_the_leads_direction(db_path, kind):
    """A ready developer ticket with an open direction row counts as with the lead: its card
    is not lit (dev-waits), reads "developers tried f72-01 · waits for Sonnet's last try",
    and is left out of Board.developers (F233 D1). Since ADR 58 the row is its last attempt's;
    one queued before reads the same."""
    write(
        db_path,
        _tickets(
            ("f72-a", "f72-01", "developer", "ready", ()),
            ("f72-a", "f72-02", "lead", "ready", ()),
        ),
    )

    def add_direction(conn: sqlite3.Connection, p: int) -> None:
        metrics.queue_job(
            conn,
            p,
            kind,
            "f72-01",
            "needs direction",
            NOW.isoformat(),
            None,
        )

    write(db_path, add_direction)
    work = _work(db_path, "F72-A")
    assert work.look == "waits"
    assert work.now == 0
    assert work.after == 0
    assert work.waiting == 1
    assert work.waits_for == ("f72-01",)
    assert work.waits_direction == ("f72-01",)
    html = _page(_client(db_path), "?view=developers")
    assert _slot(html, "/milestones/f72-a") == (
        ["dev-waits"],
        "developers tried f72-01 · waits for Sonnet's last try",
    )
    # the ticket is left out of Board.developers
    found = read(db_path, developers=True)
    can = [
        c.developers for c in found.stages["planted"] if c.developers and c.developers.look == "can"
    ]
    tickets = sum(d.now + d.after + len(d.running) for d in can)
    assert tickets == 0


def test_a_ready_ticket_depends_on_one_waiting_for_direction(db_path):
    """A ready developer ticket that depends on one waiting for its direction counts as
    waiting, and names it in waits_for (F233 D1)."""
    write(
        db_path,
        _tickets(
            ("f73-a", "f73-01", "developer", "ready", ()),
            ("f73-a", "f73-02", "developer", "ready", ("f73-01",)),
        ),
    )

    def add_direction(conn: sqlite3.Connection, p: int) -> None:
        metrics.queue_job(
            conn,
            p,
            "direction",
            "f73-01",
            "needs direction",
            NOW.isoformat(),
            None,
        )

    write(db_path, add_direction)
    work = _work(db_path, "F73-A")
    assert work.look == "waits"
    assert work.now == 0
    assert work.after == 0
    assert work.waiting == 2
    assert work.waits_for == ("f73-01",)
    assert work.waits_direction == ("f73-01",)


def test_a_card_with_direction_and_now_ticket_stays_lit(db_path):
    """A card with one ticket waiting for its direction and another developers can take now
    stays lit and counts only the second (F233 D5)."""
    write(
        db_path,
        _tickets(
            ("f74-a", "f74-01", "developer", "ready", ()),
            ("f74-a", "f74-02", "developer", "ready", ()),
        ),
    )

    def add_direction(conn: sqlite3.Connection, p: int) -> None:
        metrics.queue_job(
            conn,
            p,
            "direction",
            "f74-01",
            "needs direction",
            NOW.isoformat(),
            None,
        )

    write(db_path, add_direction)
    work = _work(db_path, "F74-A")
    assert work.look == "can"
    assert work.now == 1
    assert work.after == 0
    assert work.waiting == 1
    assert work.waits_for == ("f74-01",)
    assert work.waits_direction == ("f74-01",)
    html = _page(_client(db_path), "?view=developers")
    assert _slot(html, "/milestones/f74-a") == (
        ["dev-can"],
        "developers: 1 now · then Claude's review",
    )


def test_a_direction_done_makes_the_ticket_count_again(db_path):
    """Once the direction row is done, the ticket counts as it does today (F233 D4)."""
    write(
        db_path,
        _tickets(
            ("f75-a", "f75-01", "developer", "ready", ()),
        ),
    )

    def add_and_finish_direction(conn: sqlite3.Connection, p: int) -> None:
        qid = metrics.queue_job(
            conn,
            p,
            "direction",
            "f75-01",
            "needs direction",
            NOW.isoformat(),
            None,
        )
        metrics.finish_queued(conn, qid, NOW.isoformat())

    write(db_path, add_and_finish_direction)
    work = _work(db_path, "F75-A")
    assert work.look == "can"
    assert work.now == 1
    assert work.after == 0
    assert work.waiting == 0
    assert work.waits_direction == ()


def test_a_blocked_dev_ticket_reads_is_blocked(db_path):
    """A card with a blocked developer ticket and a ready lead ticket is faded and reads
    "f72-01 is blocked"."""
    write(
        db_path,
        _tickets(
            ("f72-a", "f72-01", "developer", "blocked", ()),
            ("f72-a", "f72-02", "lead", "ready", ()),
        ),
    )
    work = _work(db_path, "F72-A")
    assert work.look == "none"
    assert work.blocked == ("f72-01",)
    html = _page(_client(db_path), "?view=developers")
    assert _slot(html, "/milestones/f72-a") == (
        ["dev-none"],
        "f72-01 is blocked",
    )


def test_two_blocked_dev_tickets_read_are_blocked(db_path):
    write(
        db_path,
        _tickets(
            ("f72-a", "f72-01", "developer", "blocked", ()),
            ("f72-a", "f72-02", "developer", "blocked", ()),
        ),
    )
    html = _page(_client(db_path), "?view=developers")
    assert _slot(html, "/milestones/f72-a") == (["dev-none"], "f72-01, f72-02 are blocked")


def test_a_card_holding_only_lead_tickets_still_says_lead_only(db_path):
    """A card holding only lead tickets still reads "lead only", and every line of
    test_each_planted_card_says_what_it_holds_for_developers still passes."""
    write(db_path, _tickets(("f72-a", "f72-01", "lead", "ready", ())))
    found = read(db_path, developers=True)
    assert card(found, "F72").developers == DevWork("none")
    assert all(
        c.developers == DevWork("none")
        for stage in ("seed", "sprouting", "ripe", "harvested")
        for c in found.stages[stage]
    )


def test_a_lit_card_with_escalated_dev_and_no_lead_ticket_says_then_the_leads_ticket(db_path):
    """A lit card with an escalated developer ticket and no lead ticket left reads "then the
    lead's" that ticket, not "then Claude's review" (F206 D3)."""
    write(
        db_path,
        _tickets(
            ("f70-a", "f70-01", "developer", "running", ()),
            ("f70-a", "f70-02", "developer", "escalated", ()),
        ),
    )
    work = _work(db_path, "F70-A")
    assert work.look == "can"
    assert work.with_lead == ("f70-02",)
    assert work.then == "f70-02"
    html = _page(_client(db_path), "?view=developers")
    assert _slot(html, "/milestones/f70-a") == (
        ["dev-can"],
        "developers: working on f70-01 · then the lead's f70-02",
    )


def test_a_lit_card_says_what_developers_can_take_over_a_handed_on_ticket(db_path):
    """A card with a ready developer ticket and an escalated one is lit and says what
    developers can take, not only that one was handed on (F206 D1, D3)."""
    write(
        db_path,
        _tickets(
            ("f70-a", "f70-01", "developer", "ready", ()),
            ("f70-a", "f70-02", "developer", "blocked", ()),
        ),
    )
    html = _page(_client(db_path), "?view=developers")
    assert _slot(html, "/milestones/f70-a") == (
        ["dev-can"],
        "developers: 1 now · then the lead's f70-02",
    )


def test_the_planted_head_counts_a_running_ticket(db_path, monkeypatch):
    """The Planted stage's head counts a running ticket among the tickets developers can work on."""
    monkeypatch.setattr("factory_dashboard.board.ticket_minutes", lambda conn, p: [])
    write(
        db_path,
        _tickets(
            ("f70-a", "f70-01", "developer", "running", ()),
            ("f70-a", "f70-02", "developer", "ready", ("f70-01",)),
        ),
    )
    found = read(db_path, developers=True)
    # the running ticket + the ready ticket = 2 tickets developers can work on
    assert found.developers == (1, 2, None)


def test_the_legend_faded_entry_says_nothing_for_developers_to_take(db_path):
    """The legend's faded entry reads "faded: nothing for developers to take"."""
    write(
        db_path,
        _tickets(
            ("f72-a", "f72-01", "lead", "ready", ()),
        ),
    )
    html = _page(_client(db_path), "?view=developers")
    assert "faded: nothing for developers to take" in html
    assert "faded: lead only" not in html


def test_off_the_lever_gives_the_normal_board_unchanged(db_path):
    _three_looks(db_path)
    client = _client(db_path)
    normal = _page(client)
    for page in (normal, _page(client, "?view=nonsense")):
        assert "dev-" not in page
        assert "Developers can work on" not in page
    assert _columns(_page(client, "?view=nonsense")) == _columns(normal)
    # the view changes looks and words only: the same cards, in the same places
    assert _links(_page(client, "?view=developers")) == _links(normal)


def test_sending_from_the_view_posts_the_same_reorder(page, board_db):
    write(board_db, _planted(("f27-third", 9)))
    page.set_viewport_size(PHONE)
    open_page(page, _client(board_db), "/board?view=developers")
    assert page.locator("#field.dev-view").count() == 1
    line = [key for key, _ in read(board_db).line]
    posts: list[str] = []
    page.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
    _drag(page, "f27", "f23")
    page.get_by_role("button", name="Send new order").click()
    page.locator(".slot[data-key=f27] .card.on-its-way").wait_for()
    assert posts == [f"{ORIGIN}/requests"]
    conn = connect(board_db)
    try:
        rows = conn.execute("SELECT kind, value FROM owner_requests").fetchall()
    finally:
        conn.close()
    line.remove("f27")
    line.insert(line.index("f23"), "f27")
    assert [(r["kind"], json.loads(r["value"])) for r in rows] == [("reorder", line)]


def test_in_the_developers_view_a_card_at_work_keeps_its_frame_at_full_strength(page, db_path):
    """F209 D2: a developer at work on a card of each look (F70 can, F71 waits and F72 none: the
    ticket is a lead's, the job a developer's, since a running developer ticket lights its card,
    F206 D1) is framed and headed in blue, unfaded; the lead at work on F73 (none) keeps its
    orange frame. Colours are read off the legend's swatches, in whichever theme the page opens."""
    _three_looks(db_path)
    write(
        db_path,
        _tickets(
            ("f71-a", "f71-04", "lead", "running", ()),
            ("f73-a", "f73-01", "lead", "ready", ()),
        ),
    )
    for ticket, role in (
        ("f70-01", "developer"),
        ("f71-04", "developer"),
        ("f72-01", "developer"),
        ("f73-01", "lead-ticket"),
    ):
        write(db_path, _live_job(role, ticket=ticket))
    page.set_viewport_size(PHONE)
    open_page(page, _client(db_path), "/board?view=developers")
    colour = {
        who: page.locator(f".swatch.at-work-{who}").evaluate(
            "el => getComputedStyle(el).backgroundColor"
        )
        for who in ("lead", "developer")
    }
    assert colour["lead"] != colour["developer"]
    for key, look, who in (
        ("f70", "dev-can", "developer"),
        ("f71", "dev-waits", "developer"),
        ("f72", "dev-none", "developer"),
        ("f73", "dev-none", "lead"),
    ):
        slot = page.locator(f".slot[data-key={key}]")
        assert slot.evaluate("el => [...el.classList]")[:2] == ["slot", look], key
        assert slot.evaluate("el => getComputedStyle(el).opacity") == "1", key
        assert colour[who] in slot.evaluate("el => getComputedStyle(el).boxShadow"), key
        card_el = slot.locator(".card")
        assert card_el.evaluate("el => getComputedStyle(el).borderTopColor") == colour[who], key
        head = slot.locator(".at-work-head")
        assert head.evaluate("el => getComputedStyle(el).backgroundColor") == colour[who], key
        assert head.evaluate("el => getComputedStyle(el).opacity") == "1", key
    # a faded card with nothing at work still fades, so the strength above is the work's
    write(db_path, _tickets(("f74-a", "f74-01", "lead", "ready", ())))
    open_page(page, _client(db_path), "/board?view=developers")
    assert (
        page.locator(".slot[data-key=f74]").evaluate("el => getComputedStyle(el).opacity") == "0.32"
    )
