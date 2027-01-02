"""The proposal review page and the mock-up route (f6-08, f165-01):
``/planning/{thread}/proposals/{id}`` and ``/planning/mockups/...``. The helpers shared with the
desk and the thread page stay in ``test_planning``."""

import json
import re
import sqlite3
from datetime import timedelta
from html import unescape
from pathlib import Path
from typing import Any

import pytest

from factory_dashboard.planning import desk, waiting_for_you
from factory_dashboard.queries import local
from runner import metrics
from runner.planner import sent_back
from tests.factory_dashboard.conftest import (
    NOW,
    ORIGIN,
    PROJECT,
    _at,
    open_page,
    poll,
    token_colour,
)
from tests.factory_dashboard.test_coming import _line
from tests.factory_dashboard.test_planning import (
    _REVIEW_ADR,
    _REVIEW_MERGE,
    _REVIEW_PLAN,
    _SEVEN_POINTS,
    _finished,
    _group,
    _lead_says,
    _posts,
    _review,
    _review_page,
    _text,
    _write,
)
from tests.layout import PHONE, layout_problems
from tests.runner.conftest import git

_REVIEW_MOCKUP: dict[str, Any] = {
    "id": "mockup",
    "kind": "mockup",
    "title": "The desk, drawn",
    "path": ".softfield/cards/f6-mockup/index.html",
    "key_points": [],
}
_REVIEW_SEED: dict[str, Any] = {
    "id": "seed-1",
    "kind": "seed",
    "title": "Parallel developers",
    "path": None,
    "key_points": [{"n": 1, "title": "Two at once", "text": "Beside each other.", "flag": False}],
}
ADR_ON_MAIN = "# ADR 20: the planning room\n\n- **Status:** {status}\n"
REFRESH = (
    "Check this against main as it is now: renumber what is taken, drop what is done or gone,"
    " and update the tickets."
)


def _key_points(html: str) -> list[str]:
    return [
        _text(body) for body in re.findall(r'<div class="key-point"[^>]*>(.*?)<button', html, re.S)
    ]


def test_an_adr_proposal_shows_its_points_in_order_with_their_flags(planning, db_path, serve):
    """Each point's number, title and text in the proposal's order, a ⚑ only where ``flag`` is
    true; tabs for the card's proposals; Accept ADR posts the number from the path."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    html = _review_page(serve(), "/planning/f6/proposals/adr-20")
    assert _key_points(html) == [
        "1 ⚑ Planning goes first At the next pick.",
        "2 Inside the runner One process.",
        "3 Opus, in your 25% The whole window.",
    ]
    nav = html.split('<nav id="card-steps"', 1)[1].split("</nav>", 1)[0]
    assert re.findall(r'<a href="([^"?]+)[^>]*?( aria-current="page")?>', nav) == [
        ("/planning/f6", ""),
        ("/planning/f6/proposals/adr-20", ' aria-current="page"'),
        ("/planning/f6/proposals/plan", ""),
    ]
    assert _posts(html, "accept-adr") == {
        "kind": "accept_adr",
        "project": PROJECT,
        "subject": "f6",
        "value": "20",
    }
    assert 'id="approve-plan"' not in html
    assert '<iframe id="mockup"' not in html


def test_a_plans_page_shows_the_threads_strip_with_plan_current(planning, db_path, serve):
    """F210 D3: a reply listing a plan then a mock-up; the plan's page has the thread's strip,
    in the same order (D8), Plan current and Conversation linking to the thread, in the tabs'
    place above the In short plate; no tabs."""
    plan = {**_REVIEW_PLAN, "tldr": "Seven tickets, the desk first."}
    _write(db_path, lambda conn: _review(conn, planning, "f85", plan, _REVIEW_MOCKUP))
    client = serve()
    html = _review_page(client, "/planning/f85/proposals/plan")
    nav = html.split('<nav id="card-steps"', 1)[1].split("</nav>", 1)[0]
    found = re.findall(r'<a href="([^"?]+)[^>]*?( aria-current="page")?>(.*?)</a>', nav, re.S)
    assert [(link, _text(body), current) for link, current, body in found] == [
        ("/planning/f85", "Conversation", ""),
        ("/planning/f85/proposals/mockup", "Mock-up open", ""),
        ("/planning/f85/proposals/plan", "Plan open · 1 key point", ' aria-current="page"'),
    ]
    thread = client.get("/planning/f85").text
    thread_nav = thread.split('<nav id="card-steps"', 1)[1].split("</nav>", 1)[0]
    assert re.findall(r'<a href="([^"?]+)', thread_nav) == [link for link, _, _ in found]
    assert "proposal-tabs" not in html
    header = html.split('<header class="card-head"', 1)[1].split("</header>", 1)[0]
    assert 'id="card-steps"' in header
    assert html.index('id="card-steps"') < html.index('class="in-short"')


def test_a_comment_turns_the_primary_button_into_send_back(page, planning, db_path, serve):
    """Accept ADR until a comment; then Send back alone, posting the comments by point."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR))
    open_page(page, serve(), "/planning/f6/proposals/adr-20")
    assert page.locator("#accept-adr").is_visible()
    assert not page.locator("#send-back").is_visible()
    page.click('.change-btn[data-point="2"]')
    page.fill('textarea.comment[data-point="2"]', "Say how it stops.")
    assert not page.locator("#accept-adr").is_visible()
    assert page.locator("#send-back").inner_text().lower() == "send 1 change back"
    page.click("#send-back")
    page.wait_for_selector("#review-status >> text=Asked")
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE project_id = ?", (planning,))
        asked = [(r["kind"], r["subject"], json.loads(r["value"])) for r in rows]
    finally:
        conn.close()
    assert asked == [
        ("send_back", "f6/adr-20", {"text": "", "comments": {"2": "Say how it stops."}})
    ]


def test_approve_plan_waits_for_the_cards_adr_on_main(planning, db_path, serve, checkout):
    """Disabled while ADR 20 is missing from main, then while it is Proposed; enabled once
    Accepted. It posts ``approve_plan`` about the card."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    client = serve()

    def approve() -> str:
        html = _review_page(client, "/planning/f6/proposals/plan")
        found = re.search(r'<button type="button" id="approve-plan"[^>]*>', html)
        assert found
        assert _posts(html, "approve-plan") == {
            "kind": "approve_plan",
            "project": PROJECT,
            "subject": "f6",
        }
        return found[0]

    assert " disabled" in approve()
    adr = checkout / ".softfield" / "adr" / "20-planning-room.md"
    adr.parent.mkdir(parents=True)
    adr.write_text(ADR_ON_MAIN.format(status="Proposed"))
    assert " disabled" in approve()
    adr.write_text(ADR_ON_MAIN.format(status="Accepted"))
    assert " disabled" not in approve()


def test_an_open_accept_adr_enables_approve_plan_and_says_so(planning, db_path, serve, checkout):
    """An open accept_adr for the card's ADR counts as accepted: the runner applies it first."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    adr = checkout / ".softfield" / "adr" / "20-planning-room.md"
    adr.parent.mkdir(parents=True)
    adr.write_text(ADR_ON_MAIN.format(status="Proposed"))
    client = serve()
    waiting = _review_page(client, "/planning/f6/proposals/plan")
    assert " disabled" in re.search(r'<button type="button" id="approve-plan"[^>]*>', waiting)[0]  # type: ignore[index]
    assert "acceptance is on its way" not in waiting
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "accept_adr", "f6", "20", "2026-10-28T10:00:00+00:00"
        ),
    )
    html = _review_page(client, "/planning/f6/proposals/plan")
    assert " disabled" not in re.search(r'<button type="button" id="approve-plan"[^>]*>', html)[0]  # type: ignore[index]
    assert "ADR 20's acceptance is on its way: the runner applies it first." in html


def test_a_seeds_button_posts_plant_about_its_general_id(planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "general", _REVIEW_SEED))
    html = _review_page(serve(), "/planning/general/proposals/seed-1")
    assert _posts(html, "plant") == {
        "kind": "plant",
        "project": PROJECT,
        "subject": "general/seed-1",
    }
    assert 'id="accept-adr"' not in html
    assert 'id="approve-plan"' not in html


def test_a_card_threads_seed_button_posts_plant_about_that_thread(planning, db_path, serve):
    """f303-05: it posted ``general/<id>``, which the runner refused."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_SEED))
    html = _review_page(serve(), "/planning/f6/proposals/seed-1")
    assert _posts(html, "plant") == {
        "kind": "plant",
        "project": PROJECT,
        "subject": "f6/seed-1",
    }


def test_a_merge_shows_like_the_others_and_its_button_approves_the_threads_plan(
    planning, db_path, db, serve
):
    """f6-12: on the desk and its page, its words say "merge F9 into F7"; approving it is the
    thread's ``approve_plan``, which settles it (D6)."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    item = _box(db, "f9")
    assert item.words == "the lead replied 30 min ago · merge F9 into F7 · 1 key points"
    assert [p.link for p in item.parts] == ["/planning/f9/proposals/merge-f9"]
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    assert ">Merge F9 into F7</span>" in html and "Approve: merge F9 into F7" in html
    assert _posts(html, "approve-merge") == {
        "kind": "approve_plan",
        "project": PROJECT,
        "subject": "f9",
    }
    assert 'id="approve-plan"' not in html and 'id="accept-adr"' not in html
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "approve_plan", "f9", None, NOW.isoformat()
        ),
    )
    item = _box(db, "f9")
    assert item.on_its_way  # on its way until the runner's next pick, no longer waiting on you


def _merges_on_the_desk(db: sqlite3.Connection) -> list[str]:
    """The merges the desk's boxes still ask about (F210 D1)."""
    return [
        p.link
        for i in _group(db, "answers")
        if not i.on_its_way
        for p in i.parts
        if "/merge-" in p.link and not p.on_its_way
    ]


def test_an_approved_merge_leaves_the_desk(planning, db_path, db):
    """2026-10-08: a merge-only approval's result is "approved: merged F9 into F7", which the
    desk didn't count as worked, so every approved merge stayed."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    _finished(db_path, planning, "approve_plan", "f9", None, "approved: merged F9 into F7")
    assert _merges_on_the_desk(db) == []


@pytest.mark.parametrize("gone", ["f9", "f7"])
def test_a_merge_whose_card_left_main_asks_nothing(planning, db_path, db, checkout, gone):
    """F9 or F7 was merged elsewhere since the lead proposed it: nothing is left to ask."""
    docs = checkout / ".softfield" / "cards"
    docs.mkdir(parents=True)
    for key in {"f9", "f7"} - {gone}:
        (docs / f"{key}-x.md").write_text(f"# Milestone {key.upper()}: x\n")
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    assert _merges_on_the_desk(db) == []
    (docs / f"{gone}-x.md").write_text(f"# Milestone {gone.upper()}: x\n")
    assert _merges_on_the_desk(db) == ["/planning/f9/proposals/merge-f9"]


@pytest.mark.parametrize(
    ("thread", "proposal", "words"),
    [
        ("f6", "plan", "the card's plan branch goes"),
        ("f9", "merge-f9", "only this proposal closes"),
    ],
)
def test_reject_posts_a_reject_and_says_what_it_takes(
    planning, db_path, serve, thread, proposal, words
):
    """F31 D2: Reject… opens, says what goes, and its button posts `reject` on the proposal."""
    if thread == "f9":
        _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    html = _review_page(serve(), f"/planning/{thread}/proposals/{proposal}")
    fold = html.split('<details id="reject">', 1)[1].split("</details>", 1)[0]
    assert words in _text(fold)
    assert _posts(fold, "reject-button") == {
        "kind": "reject",
        "project": PROJECT,
        "subject": f"{thread}/{proposal}",
    }


_FIRST_WORDS = (
    "It goes first on the board and into the fast lane: ahead of every other job, planning and"
    " reviews too, and it may use Claude's reserve. You can take it out of the lane on its card's"
    " page."
)


def _approve_first(html: str) -> str:
    """The Approve first… fold's markup (F224 D5)."""
    return html.split('<details id="approve-first">', 1)[1].split("</details>", 1)[0]


def _button(html: str, button: str) -> str:
    """The button's opening tag."""
    found = re.search(rf'<button type="button" id="{button}"[^>]*>', html)
    assert found, button
    return found[0]


_REVIEW_REPLAN: dict[str, Any] = {
    "id": "replan",
    "kind": "replan",
    "title": "F7, redirected",
    "path": None,
    "key_points": [{"n": 1, "title": "Less", "text": "Set b aside.", "flag": False}],
}


@pytest.mark.parametrize("review", [_REVIEW_PLAN, _REVIEW_MOCKUP, _REVIEW_REPLAN])
def test_approve_first_is_a_closed_fold_between_approve_plan_and_reject(
    planning, db_path, serve, review
):
    """F224 D3, D5: on a plan, a mock-up or a replan, closed, after #primary and before Reject…,
    saying what it costs; its button posts ``approve_plan`` valued ``first`` about the card."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", review))
    html = _review_page(serve(), f"/planning/f6/proposals/{review['id']}")
    assert html.index('id="primary"') < html.index('<details id="approve-first">')
    assert html.index('<details id="approve-first">') < html.index('<details id="reject">')
    fold = _approve_first(html)
    assert _text(fold.split("</summary>", 1)[0]) == "Approve first… First…"  # one per width
    assert _FIRST_WORDS in _text(fold)
    assert _posts(fold, "approve-first-button") == {
        "kind": "approve_plan",
        "project": PROJECT,
        "subject": "f6",
        "value": "first",
    }
    assert " disabled" not in _button(fold, "approve-first-button")


def test_approve_first_is_disabled_while_the_cards_adr_waits(page, planning, db_path, serve):
    """As Approve plan is: ADR 20 isn't on main, so both wait."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    page.set_viewport_size({"width": 1280, "height": 800})
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#approve-first > summary")
    plan_btn = page.locator("#approve-plan")
    first_btn = page.locator("#approve-first-button")
    assert plan_btn.is_disabled()
    assert first_btn.is_disabled()
    muted = token_colour(page, "--muted")
    assert plan_btn.evaluate("e => getComputedStyle(e).color") == muted
    assert first_btn.evaluate("e => getComputedStyle(e).color") == muted
    assert plan_btn.evaluate("e => getComputedStyle(e).backgroundColor") == "rgba(0, 0, 0, 0)"
    assert first_btn.evaluate("e => getComputedStyle(e).backgroundColor") == "rgba(0, 0, 0, 0)"
    assert first_btn.evaluate("e => getComputedStyle(e).borderTopStyle") == "dashed"
    assert not first_btn.locator("i").is_visible()


@pytest.mark.parametrize(
    ("thread", "review"),
    [("f6", _REVIEW_ADR), ("f9", _REVIEW_MERGE), ("general", _REVIEW_SEED)],
)
def test_no_approve_first_on_an_adr_a_merge_or_a_seed(planning, db_path, serve, thread, review):
    _write(db_path, lambda conn: _review(conn, planning, thread, review))
    html = _review_page(serve(), f"/planning/{thread}/proposals/{review['id']}")
    assert 'id="primary"' in html
    assert 'id="approve-first' not in html and '"value": "first"' not in unescape(html)


def _top(page, selector: str) -> float:
    box = page.locator(selector).bounding_box()
    assert box, selector
    return float(box["y"])


@pytest.mark.parametrize(("width", "words"), [(1280, "Approve first…"), (390, "First…")])
def test_approve_first_says_its_name_at_each_width(page, planning, db_path, serve, width, words):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    page.set_viewport_size({"width": width, "height": 800})
    open_page(page, serve(), "/planning/f6/proposals/plan")
    fold = page.locator("#approve-first")
    assert fold.get_attribute("open") is None
    assert fold.locator("summary").inner_text().lower() == words.lower()


def test_on_a_phone_the_closed_dock_is_one_row_and_an_open_fold_takes_its_own(
    page, planning, db_path, serve
):
    """D5: Approve plan, First… and Reject… side by side in 390 px, nothing to scroll sideways;
    First… opened sits on a row under Approve plan, its button inside the page."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    row = _top(page, "#approve-plan")
    for summary in ("#approve-first > summary", "#reject > summary"):
        assert abs(_top(page, summary) - row) < 4, summary
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]
    page.click("#approve-first > summary")
    plan = page.locator("#approve-plan").bounding_box()
    assert plan
    assert _top(page, "#approve-first") >= plan["y"] + plan["height"]
    button = page.locator("#approve-first-button").bounding_box()
    assert button
    assert button["x"] >= 0 and button["x"] + button["width"] <= PHONE["width"]
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]


def test_a_comment_hides_approve_first_with_approve_plan(page, planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    assert page.locator("#approve-first").is_visible()
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "Not this.")
    assert not page.locator("#approve-plan").is_visible()
    assert not page.locator("#approve-first").is_visible()
    page.fill('textarea.comment[data-point="1"]', "")
    assert page.locator("#approve-first").is_visible()


def test_pressing_approve_first_posts_it_and_shows_on_its_way(page, planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#approve-first > summary")
    page.click("#approve-first-button")
    page.wait_for_selector("#review-status >> text=Asked")
    assert "on-its-way" in (page.locator("#actions").get_attribute("class") or "")
    assert not page.locator("#approve-first-button").is_visible()
    assert _asked(db_path, planning) == [("approve_plan", "f6", "first")]


def _f6_adr_plan_merge(db_path: Path, planning: int, checkout: Path) -> None:
    """F6's thread lists an ADR (Proposed on main), a plan and a merge into it."""
    adr = checkout / ".softfield" / "adr" / "20-planning-room.md"
    adr.parent.mkdir(parents=True)
    adr.write_text(ADR_ON_MAIN.format(status="Proposed"))
    for key in ("f6", "f9"):  # a merge whose cards left main asks nothing
        (checkout / ".softfield" / "cards").mkdir(exist_ok=True)
        (checkout / ".softfield" / "cards" / f"{key}-x.md").write_text(f"# Milestone {key}: x\n")
    merge = {**_REVIEW_MERGE, "into": "f6"}
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN, merge, _REVIEW_ADR))


def _f6_mockup_review(db_path: Path, planning: int, checkout: Path) -> None:
    """F6's thread lists a mock-up proposal whose file is on ``plan/f6``."""
    git(checkout, "checkout", "-q", "-b", "plan/f6")
    for rel, text in (
        (".softfield/cards/f6-mockup/index.html", "<p>the desk</p>"),
        (".softfield/adr/20-planning-room.md", ADR_ON_MAIN.format(status="Proposed")),
    ):
        (checkout / rel).parent.mkdir(parents=True, exist_ok=True)
        (checkout / rel).write_text(text)
    git(checkout, "add", "-A")
    git(checkout, "commit", "-q", "-m", "drafts")
    git(checkout, "checkout", "-q", "main")
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_MOCKUP))


def _box(db: sqlite3.Connection, card: str) -> Any:
    """A card's one box on the desk (F210 D1): its conversation and its proposals."""
    (item,) = [i for i in _group(db, "answers") if i.link == f"/planning/{card}"]
    return item


def _counted(db: sqlite3.Connection, card: str) -> int:
    """How many of the card's items the desk counts as waiting for the owner."""
    return len(
        [
            i
            for i in waiting_for_you(desk(db, PROJECT, NOW))
            if i.link.startswith(f"/planning/{card}")
        ]
    )


def test_a_cards_proposals_are_one_desk_item_counted_while_a_part_waits(
    planning, db_path, db, checkout
):
    """F51 D1, F210 D1: the card's box holds ADR first, then plan and merge, each linking to its
    page, and counts once until every part is on its way."""
    _f6_adr_plan_merge(db_path, planning, checkout)
    item = _box(db, "f6")
    assert item.title == "The planning room"  # the conversation's
    assert [(p.name, p.on_its_way, p.link, p.points) for p in item.parts] == [
        ("ADR 20", False, "/planning/f6/proposals/adr-20", 3),
        ("plan", False, "/planning/f6/proposals/plan", 1),
        ("merge F9", False, "/planning/f6/proposals/merge-f9", 1),
    ]
    assert item.words == "the lead replied 30 min ago · 5 key points · accept the ADR first"
    assert not item.on_its_way
    assert _counted(db, "f6") == 1

    _finished(db_path, planning, "accept_adr", "f6", "20", None)
    item = _box(db, "f6")
    assert (item.parts[0].name, item.parts[0].on_its_way) == ("ADR 20", True)
    assert item.words == "the lead replied 30 min ago · 5 key points"
    assert not item.on_its_way
    assert _counted(db, "f6") == 1

    _finished(db_path, planning, "approve_plan", "f6", None, None)
    item = _box(db, "f6")
    assert item.on_its_way
    assert all(p.on_its_way for p in item.parts)
    assert _counted(db, "f6") == 0


def test_a_plan_and_its_mockup_are_one_item_and_the_general_seeds_stay_two(planning, db_path, db):
    seeds = [{**_REVIEW_SEED, "id": "seed-1"}, {**_REVIEW_SEED, "id": "seed-2"}]
    _write(db_path, lambda conn: _review(conn, planning, "f7", _REVIEW_PLAN, _REVIEW_MOCKUP))
    _write(db_path, lambda conn: _review(conn, planning, "general", *seeds))
    item = _box(db, "f7")
    assert (item.title, [p.name for p in item.parts]) == ("Memory drift", ["mock-up", "plan"])
    items = _group(db, "answers")
    assert len([i for i in items if i.link.startswith("/planning/general/")]) == 2


def test_a_thread_with_an_open_plan_message_is_not_an_answer_wanted(planning, db_path, db):
    """F51 D4, F74: the owner answered; the lead's reply is on its way, so the thread's one box
    is dashed and no longer waits for them."""
    _lead_says(db_path, planning, "f7", "Which one?")

    def f7() -> list[tuple[str, bool]]:
        return [(i.link, i.on_its_way) for i in _group(db, "answers") if i.link == "/planning/f7"]

    assert f7() == [("/planning/f7", False)]
    _finished(db_path, planning, "plan_message", "f7", "The first.", None)
    assert f7() == [("/planning/f7", True)]


def test_answers_wanted_lists_the_leads_newest_reply_first(planning, db_path, db):
    """F185 D3: by the lead's latest reply, newest first, not by when a thread began; a thread
    the lead still owes a reply comes after every answered one (F84 D4)."""
    _lead_says(db_path, planning, "f7", "Which one?")
    _lead_says(db_path, planning, "f9", "Two developers?")
    _lead_says(db_path, planning, "f7", "Or the second?")
    _finished(db_path, planning, "plan_message", "f3", "And this one?", None)
    links = [i.link for i in _group(db, "answers")]
    shown = ("/planning/f7", "/planning/f9", "/planning/general", "/planning/f3")
    # general's reply is the fixture's, written before the test's; f3, not the ripe f1, whose
    # conversation is its row in To sign off (F65 D8)
    assert [link for link in links if link in shown] == list(shown)


def test_a_merge_the_lead_applied_asks_nothing(planning, db_path, db, serve):
    """F49 D1: the runner applied it after the job; no Approve, on the desk or its page."""
    applied = {**_REVIEW_MERGE, "applied": True}
    _write(db_path, lambda conn: _review(conn, planning, "f9", applied))
    assert _merges_on_the_desk(db) == [] and not _box(db, "f9").parts
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    assert 'id="approve-merge"' not in html and 'id="merged-by-lead"' in html
    assert 'id="reject"' not in html  # nothing left to reject


def test_the_mockup_route_serves_the_plan_branchs_mockup_and_nothing_else(
    planning, db_path, serve, checkout
):
    """The mock-up proposal's page frames its file, sandboxed; the route reads it from
    ``plan/f6`` and refuses any path outside a ``-mockup/`` folder, even a draft beside it."""
    git(checkout, "checkout", "-q", "-b", "plan/f6")
    for rel, text in (
        (".softfield/cards/f6-mockup/index.html", "<p>the desk</p>"),
        (".softfield/cards/f6-planning-room.md", "# F6"),
        (".softfield/adr/20-planning-room.md", ADR_ON_MAIN.format(status="Proposed")),
    ):
        (checkout / rel).parent.mkdir(parents=True, exist_ok=True)
        (checkout / rel).write_text(text)
    git(checkout, "add", "-A")
    git(checkout, "commit", "-q", "-m", "drafts")
    git(checkout, "checkout", "-q", "main")
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_MOCKUP))
    client = serve()
    html = _review_page(client, "/planning/f6/proposals/mockup")
    frame = re.search(r'<iframe id="mockup" src="([^"?]+)[^"]*" sandbox="allow-scripts" ', html)
    assert frame and frame[1] == "/planning/mockups/f6/.softfield/cards/f6-mockup/index.html"
    served = client.get(frame[1])
    assert (served.status_code, served.text) == (200, "<p>the desk</p>")
    # Opened on its own, outside the sandboxed frame, it still runs in an origin of its own,
    # so its scripts can't post to /requests as the dashboard (ADR 18 item 3)
    assert served.headers["content-security-policy"] == "sandbox allow-scripts"
    for refused in (
        ".softfield/cards/f6-planning-room.md",
        ".softfield/adr/20-planning-room.md",
        ".softfield/cards/f6-mockup/missing.html",
        ".softfield/cards/f6-mockup/",
    ):
        assert client.get(f"/planning/mockups/f6/{refused}").status_code == 404, refused


_MOCKUP_WITH_A_SCRIPT = """<p id="out">dead</p>
<script>
  var seen;
  try { seen = parent.document.title; } catch (e) { seen = "refused"; }
  document.getElementById("out").textContent = "alive " + window.origin + " " + seen;
</script>"""


def test_a_mockups_scripts_run_in_the_review_pages_frame_as_no_one(
    page, planning, db_path, serve, checkout
):
    """F104 D1, D2 (the owner, 2026-10-10: "Mockups act like I can interact with but I can't"):
    the frame lets the mock-up's scripts run and nothing else. Its origin is its own, so it
    can't read the page around it or post as the dashboard. Only the browser says what a
    sandbox allows, so this runs in Chromium."""
    git(checkout, "checkout", "-q", "-b", "plan/f6")
    mockup = checkout / ".softfield" / "cards" / "f6-mockup" / "index.html"
    mockup.parent.mkdir(parents=True, exist_ok=True)
    mockup.write_text(_MOCKUP_WITH_A_SCRIPT)
    git(checkout, "add", "-A")
    git(checkout, "commit", "-q", "-m", "drafts")
    git(checkout, "checkout", "-q", "main")
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_MOCKUP))
    page.set_viewport_size({"width": 1024, "height": 800})
    open_page(page, serve(), "/planning/f6/proposals/mockup")
    out = page.frame_locator("#mockup").locator("#out")
    out.filter(has_text="alive").wait_for(timeout=5000)
    assert out.inner_text() == "alive null refused"
    # exactly this: allow-same-origin would make a mock-up's script the dashboard itself
    assert page.locator("#mockup").get_attribute("sandbox") == "allow-scripts"


def test_a_mockup_gone_shows_its_message_and_no_frame(planning, db_path, serve, checkout):
    """A mock-up whose old path ``docs/milestones/f54-mockup/moves.html`` can't be read
    from either path: the page shows the gone message with the stored path and no iframe."""
    git(checkout, "checkout", "-q", "-b", "plan/f54")
    (checkout / ".softfield/cards/f54-mockup").mkdir(parents=True, exist_ok=True)
    # the mock-up file was never kept: only a placeholder so the branch exists
    (checkout / ".softfield/cards/f54-mockup/.gitkeep").write_text("")
    git(checkout, "add", "-A")
    git(checkout, "commit", "-q", "-m", "drafts")
    git(checkout, "checkout", "-q", "main")
    _gone_mockup = {
        "id": "mockup",
        "kind": "mockup",
        "title": "F54 mock-up",
        "path": "docs/milestones/f54-mockup/moves.html",
        "key_points": [],
    }
    _write(db_path, lambda conn: _review(conn, planning, "f54", _gone_mockup))
    client = serve()
    html = _review_page(client, "/planning/f54/proposals/mockup")
    assert 'id="mockup"' not in html
    gone = re.search(r'<div class="gone">(.*?)</div>', html, re.S)
    assert gone is not None
    assert "isn't in the repo any more" in gone[1]
    assert "docs/milestones/f54-mockup/moves.html" in gone[1]


def _changes(html: str) -> list[tuple[str, str, str | None]]:
    """Each row of "What approving changes": its path, its word and its text, if shown."""
    section = re.search(r'<section id="plan-changes".*?</section>', html, re.S)
    assert section, "no plan-changes section"
    rows = re.findall(r'<li class="plan-change"[^>]*>(.*?)</li>', section[0], re.S)
    found = []
    for row in rows:
        path = re.search(r'<code class="path"[^>]*>(.*?)</code>', row, re.S)
        word = re.search(r'<b class="word"[^>]*>(.*?)</b>', row, re.S)
        text = re.search(r"<pre[^>]*>(.*?)</pre>", row, re.S)
        assert path and word, row
        found.append((unescape(path[1]), word[1], unescape(text[1]) if text else None))
    return found


def _replanned(checkout: Path) -> None:
    """main holds f7-01-a and f7-02-b; ``plan/f7`` changes a, adds c and sets b aside."""
    a, b = ".softfield/tasks/ready/f7-01-a.md", ".softfield/tasks/ready/f7-02-b.md"
    for rel, text in ((a, "main's a"), (b, "<b>'s text")):
        (checkout / rel).parent.mkdir(parents=True, exist_ok=True)
        (checkout / rel).write_text(text)
    git(checkout, "add", "-A")
    git(checkout, "commit", "-q", "-m", "tickets")
    git(checkout, "checkout", "-q", "-b", "plan/f7")
    (checkout / a).write_text("the replan's a")
    (checkout / ".softfield/tasks/ready/f7-03-c.md").write_text("the replan's c")
    (checkout / ".softfield/tasks/later").mkdir()
    git(checkout, "mv", b, ".softfield/tasks/later/f7-02-b.md")
    git(checkout, "add", "-A")
    git(checkout, "commit", "-q", "-m", "replan")
    git(checkout, "checkout", "-q", "main")


def test_a_replan_shows_what_approving_changes_with_each_text(planning, db_path, serve, checkout):
    """f6-24: each ticket it changes, adds or sets aside, its text from the branch, escaped;
    main's copy never; and what approving a replan does at once."""
    _replanned(checkout)
    _write(db_path, lambda conn: _review(conn, planning, "f7", _REVIEW_REPLAN))
    html = _review_page(serve(), "/planning/f7/proposals/replan")
    assert _changes(html) == [
        (".softfield/tasks/ready/f7-01-a.md", "changed", "the replan's a"),
        (".softfield/tasks/ready/f7-02-b.md", "set aside", "<b>'s text"),
        (".softfield/tasks/ready/f7-03-c.md", "added", "the replan's c"),
    ]
    assert "main's a" not in html and "<b>'s text" not in html  # escaped
    colours = re.findall(r'class="word"[^>]*style="[^"]*--c:\s*var\((--[\w-]+)\)', html)
    assert colours == ["--a7", "--muted", "--good"]  # changed, set aside, added (F31 D8)
    assert "<details" in html.split('id="plan-changes"', 1)[1]
    steps = _text(html.split("What happens next", 1)[1].split("</ol>", 1)[0])
    assert "applies the ticket changes at once, even while paused, and resumes the line" in steps


def test_a_plan_without_its_branch_or_on_the_general_thread_shows_no_changes(
    planning, db_path, serve, checkout
):
    _replanned(checkout)
    plan = {**_REVIEW_PLAN, "id": "plan"}
    _write(db_path, lambda conn: _review(conn, planning, "f8", plan))
    _write(db_path, lambda conn: _review(conn, planning, "general", plan))
    client = serve()
    for thread in ("f8", "general"):
        html = _review_page(client, f"/planning/{thread}/proposals/plan")
        assert 'id="plan-changes"' not in html, thread
        assert "resumes the line" not in html, thread


def test_a_plan_with_its_branch_shows_its_changes_too(planning, db_path, serve, checkout):
    _replanned(checkout)
    _write(db_path, lambda conn: _review(conn, planning, "f7", _REVIEW_PLAN))
    html = _review_page(serve(), "/planning/f7/proposals/plan")
    assert [path for path, _, _ in _changes(html)] == [
        ".softfield/tasks/ready/f7-01-a.md",
        ".softfield/tasks/ready/f7-02-b.md",
        ".softfield/tasks/ready/f7-03-c.md",
    ]
    assert "resumes the line" not in html


def test_a_plan_that_clashes_with_main_says_what_to_press_instead_of_its_files(
    planning, db_path, serve, checkout
):
    """F139-F1: a clashing branch's diff is everything since it left main (2,137 files)."""
    _replanned(checkout)
    (checkout / ".softfield/tasks/ready/f7-01-a.md").write_text("main's a, changed again")
    git(checkout, "commit", "-q", "-am", "main moves on")
    _write(db_path, lambda conn: _review(conn, planning, "f7", _REVIEW_PLAN))
    html = _review_page(serve(), "/planning/f7/proposals/plan")
    section = html.split('id="plan-changes"', 1)[1].split("</section>", 1)[0]
    assert "plan/f7 clashes with main: press Refresh against main on its page" in _text(section)
    assert 'class="plan-change"' not in section and "softfield " not in section


# --- old-path resolved mockup (f165-01) -------------------------------------------------------


def test_an_old_path_mockup_shows_its_frame_and_serves_its_file(planning, db_path, serve, checkout):
    """A mock-up whose stored path is ``docs/milestones/f67-mockup/review.html`` but the file
    lives at ``.softfield/cards/f67-mockup/review.html`` on the plan branch: the frame's ``src``
    ends in the resolved path, there is no gone block, and the file is served."""
    git(checkout, "checkout", "-q", "-b", "plan/f67")
    (checkout / ".softfield/cards/f67-mockup").mkdir(parents=True, exist_ok=True)
    (checkout / ".softfield/cards/f67-mockup/review.html").write_text("<p>the desk</p>")
    git(checkout, "add", "-A")
    git(checkout, "commit", "-q", "-m", "drafts")
    git(checkout, "checkout", "-q", "main")
    _old_mockup = {
        "id": "mockup",
        "kind": "mockup",
        "title": "F67 mock-up",
        "path": "docs/milestones/f67-mockup/review.html",
        "key_points": [],
    }
    _write(db_path, lambda conn: _review(conn, planning, "f67", _old_mockup))
    client = serve()
    html = _review_page(client, "/planning/f67/proposals/mockup")
    frame = re.search(r'<iframe id="mockup" src="([^"?]+)[^"]*" sandbox="allow-scripts" ', html)
    assert frame and frame[1].endswith(".softfield/cards/f67-mockup/review.html")
    assert 'id="mockup"' in html
    gone = re.search(r'<div class="gone">', html)
    assert gone is None
    served = client.get(frame[1])
    assert (served.status_code, served.text) == (200, "<p>the desk</p>")


def test_a_plan_proposal_shows_no_frame_and_no_gone_block(planning, db_path, serve):
    """A ``plan`` proposal: no mockup iframe and no gone block."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    assert 'id="mockup"' not in html
    assert re.search(r'<div class="gone">', html) is None


def test_a_mockup_link_is_visible_on_a_phone(page, planning, db_path, serve, checkout):
    """At 390 px a mock-up review shows no iframe and an "Open the mock-up" link, at least
    44 px tall, whose href is the mock-up's route and which opens a new tab."""
    _f6_mockup_review(db_path, planning, checkout)
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/mockup")
    link = page.locator(".mockup-link")
    assert link.is_visible()
    assert link.evaluate("e => e.offsetHeight") >= 44
    href = link.get_attribute("href")
    assert href and "/planning/mockups/f6/.softfield/cards/f6-mockup/index.html" in href
    assert link.get_attribute("target") == "_blank"
    assert link.get_attribute("rel") == "noopener"


# --- Set aside, Refresh and the stale note (F73 D2, D4, D6) ----------------------------------


def _asked(db_path: Path, planning: int) -> list[tuple[str, str, str]]:
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE project_id = ?", (planning,))
        return [(r["kind"], r["subject"], r["value"]) for r in rows]
    finally:
        conn.close()


def test_an_open_plan_has_set_aside_and_refresh_posting_their_requests(planning, db_path, serve):
    """Set aside posts the thread's ``archive`` (the whole conversation, D2); Refresh posts
    Send back on the proposal with the fixed words and no comments (D6)."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    assert _posts(html, "set-aside-button") == {
        "kind": "archive",
        "project": PROJECT,
        "subject": "f6",
        "value": "on",
    }
    refresh = _posts(html, "refresh-button")
    assert {k: v for k, v in refresh.items() if k != "value"} == {
        "kind": "send_back",
        "project": PROJECT,
        "subject": "f6/plan",
    }
    assert json.loads(refresh["value"]) == {"text": REFRESH, "comments": {}}
    assert "It leaves your desk with its drafts kept." in _text(html)


def test_an_adr_has_set_aside_but_no_refresh_and_a_merge_neither_refresh(planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    client = serve()
    adr = _review_page(client, "/planning/f6/proposals/adr-20")
    assert 'id="set-aside-button"' in adr and 'id="refresh-button"' not in adr
    merge = _review_page(client, "/planning/f9/proposals/merge-f9")
    assert 'id="refresh-button"' not in merge


def test_an_approved_plan_and_an_archived_thread_have_no_set_aside(planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    client = serve()
    assert 'id="set-aside-button"' in _review_page(client, "/planning/f6/proposals/plan")
    _finished(db_path, planning, "approve_plan", "f6", None, "approved: 2 tickets queued")
    approved = _review_page(client, "/planning/f6/proposals/plan")
    assert 'id="settled"' in approved  # the plan's own state, not a page that failed to show
    assert 'id="set-aside-button"' not in approved

    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    assert 'id="set-aside-button"' in _review_page(client, "/planning/f9/proposals/merge-f9")

    def archive(conn: sqlite3.Connection) -> None:
        found = metrics.planner_thread(conn, planning, "f9", NOW.isoformat())["id"]
        metrics.set_thread_archived(conn, found, NOW.isoformat(), "by you")

    _write(db_path, archive)
    archived = _review_page(client, "/planning/f9/proposals/merge-f9")
    assert 'id="approve-merge"' in archived  # still open: only the Set aside button goes
    assert 'id="set-aside-button"' not in archived


def test_a_set_aside_on_its_way_shows_after_a_reload(planning, db_path, serve):
    """Pressed, then the page opened again before the runner's pick: on its way, no buttons."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    client = serve()
    assert 'id="setting-aside"' not in _review_page(client, "/planning/f6/proposals/plan")
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, "archive", "f6", "on", NOW.isoformat()),
    )
    html = _review_page(client, "/planning/f6/proposals/plan")
    assert "Setting aside at the runner's next pick" in _text(html)
    assert 'id="set-aside-button"' not in html and 'id="refresh-button"' not in html


def _drafted(db_path: Path, days: int) -> None:
    """The lead's last message on F6, ``days`` days before ``NOW``."""

    def write(conn: sqlite3.Connection) -> None:
        conn.execute(
            "UPDATE planner_messages SET at = ? WHERE id = (SELECT MAX(id) FROM planner_messages"
            " WHERE author = 'lead')",
            ((NOW - timedelta(days=days)).isoformat(),),
        )

    _write(db_path, write)


def test_a_plan_drafted_five_days_ago_says_so_and_one_from_today_doesnt(planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    client = serve()
    stale = "Refresh it before approving."
    assert stale not in _review_page(client, "/planning/f6/proposals/plan")
    _drafted(db_path, 2)
    assert stale not in _review_page(client, "/planning/f6/proposals/plan")
    _drafted(db_path, 5)
    html = _review_page(client, "/planning/f6/proposals/plan")
    assert "Drafted 5 days ago: the code may have moved. Refresh it before approving." in _text(
        html
    )


def test_set_aside_posts_one_archive_and_cant_be_pressed_again(page, planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#set-aside-button")
    page.wait_for_selector("#review-status >> text=Asked")
    assert "on-its-way" in (page.locator("#actions").get_attribute("class") or "")
    button = page.locator("#set-aside-button")
    assert button.is_disabled() and not button.is_visible()
    assert _asked(db_path, planning) == [("archive", "f6", "on")]


def test_refresh_posts_one_send_back_with_the_fixed_words(page, planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#refresh-button")
    page.wait_for_selector("#review-status >> text=Asked")
    assert not page.locator("#refresh-button").is_visible()
    [(kind, subject, value)] = _asked(db_path, planning)
    assert (kind, subject, json.loads(value)) == (
        "send_back",
        "f6/plan",
        {"text": REFRESH, "comments": {}},
    )


def test_on_a_phone_set_aside_is_a_thumbs_target_inside_the_page(page, planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    for button in ("#set-aside-button", "#refresh-button"):
        box = page.locator(button).bounding_box()
        assert box, button
        assert box["height"] >= 44, button
        assert box["x"] >= 0 and box["x"] + box["width"] <= PHONE["width"], button


def test_the_mockup_iframe_shows_at_display(page, planning, db_path, serve, checkout):
    """At 1024 px the iframe shows, at least 480 px tall, with the same link."""
    _f6_mockup_review(db_path, planning, checkout)
    page.set_viewport_size({"width": 1024, "height": 768})
    open_page(page, serve(), "/planning/f6/proposals/mockup")
    iframe = page.locator("#mockup")
    assert iframe.is_visible()
    height = iframe.evaluate("e => e.offsetHeight")
    assert height >= 480
    link = page.locator(".mockup-link")
    assert link.is_visible()


# --- old ADR paths (f196-01) --------------------------------------------------------------------


def test_old_path_adr_shows_accept_adr_when_file_exists_on_main(planning, db_path, serve, checkout):
    """A proposal whose stored path is ``docs/adr/27-the-lead-acts-when-asked.md`` and that file
    exists on main: Accept ADR posts its number."""
    adr = checkout / "docs" / "adr" / "27-the-lead-acts-when-asked.md"
    adr.parent.mkdir(parents=True)
    adr.write_text(ADR_ON_MAIN.format(status="Proposed"))
    old_adr = {
        "id": "adr-27",
        "kind": "adr",
        "title": "ADR 27: the lead acts when asked",
        "path": "docs/adr/27-the-lead-acts-when-asked.md",
        "key_points": [],
    }
    _write(db_path, lambda conn: _review(conn, planning, "f58", old_adr))
    html = _review_page(serve(), "/planning/f58/proposals/adr-27")
    assert _posts(html, "accept-adr") == {
        "kind": "accept_adr",
        "project": PROJECT,
        "subject": "f58",
        "value": "27",
    }


def test_old_path_adr_shows_no_accept_adr_when_file_missing_on_main(
    planning, db_path, serve, checkout
):
    """A proposal whose stored path is ``docs/adr/27-planning-beside-the-line.md`` but that file
    does not exist on main: no Accept ADR; Send back and Reject stay."""
    # Another ADR of number 27 exists on main, but not the one named in the proposal
    other = checkout / "docs" / "adr" / "27-another-adr.md"
    other.parent.mkdir(parents=True)
    other.write_text(ADR_ON_MAIN.format(status="Accepted"))
    old_adr = {
        "id": "adr-27",
        "kind": "adr",
        "title": "ADR 27: planning beside the line",
        "path": "docs/adr/27-planning-beside-the-line.md",
        "key_points": [],
    }
    _write(db_path, lambda conn: _review(conn, planning, "f27", old_adr))
    client = serve()
    html = _review_page(client, "/planning/f27/proposals/adr-27")
    assert 'id="accept-adr"' not in html
    assert 'id="send-back"' in html
    assert 'id="reject"' in html


# --- "In short" plate on the proposal page (F207) ----------------------------------------------


_TLDR = "Approving queues seven tickets: the desk first, then the threads."


def test_a_proposal_with_tldr_shows_the_plate_under_the_header(planning, db_path, serve):
    """F207 D5: a proposal with a ``tldr`` shows it in the In short plate right under the
    page's header, before the key points; the other proposal, without one, has no plate."""
    plan = {**_REVIEW_PLAN, "tldr": _TLDR}
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, plan))
    client = serve()
    html = _review_page(client, "/planning/f6/proposals/plan")
    [plate] = re.findall(r'<div class="in-short">(.*?)</div>', html, re.S)
    assert _text(plate) == f"In short {_TLDR}"
    after_header = html.split('<header class="card-head"', 1)[1].split("</header>", 1)[1]
    assert after_header.lstrip().startswith('<div class="in-short">')
    assert after_header.index("in-short") < after_header.index("Desk first")
    assert "in-short" not in _review_page(client, "/planning/f6/proposals/adr-20")


def test_a_mockups_plate_sits_above_its_frame(planning, db_path, serve, checkout):
    """F207 D5: on a mock-up's review the plate comes before the frame and its link."""
    _f6_mockup_review(db_path, planning, checkout)
    mockup = {**_REVIEW_MOCKUP, "tldr": "The desk, with the threads under it."}
    _write(db_path, lambda conn: _review(conn, planning, "f6", mockup))
    html = _review_page(serve(), "/planning/f6/proposals/mockup")
    assert 'id="mockup"' in html
    plate = html.index('<div class="in-short">')
    assert plate < html.index('class="mockup-link"') < html.index('<iframe id="mockup"')
    assert "The desk, with the threads under it." in html[plate : html.index('<iframe id="')]


def test_the_proposal_plate_stays_in_place_on_a_phone(page, planning, db_path, serve):
    """F207: on a phone (390 px) the plate stays in place while ▶ steps through the key
    points."""
    adr = {**_REVIEW_ADR, "tldr": _TLDR}
    _write(db_path, lambda conn: _review(conn, planning, "f6", adr))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/adr-20")
    plate = page.locator(".in-short")
    assert plate.inner_text().split() == f"IN SHORT {_TLDR}".split()
    # the nav comes before the first key point
    nav = page.locator(".deck-nav").first
    first_point = page.locator(".key-point:visible").first
    assert nav.bounding_box()["y"] < first_point.bounding_box()["y"]
    # the count says "Point 1 of M"
    count_text = page.locator(".deck-count").first.inner_text()
    assert "POINT 1 OF" in count_text

    def on_the_page() -> list[float]:
        # where the plate sits on the page, not in the viewport: pressing ▶ under the fold
        # scrolls the page (F210's strip sits above the plate)
        box: list[float] = plate.evaluate(
            "e => { const r = e.getBoundingClientRect();"
            " return [r.x, r.y + window.scrollY, r.width, r.height]; }"
        )
        return box

    before = on_the_page()
    assert before[0] >= 0 and before[0] + before[2] <= PHONE["width"]
    shown = page.locator(".key-point:visible")
    first = shown.inner_text()
    page.locator(".deck-arrows button").all()[1].click()
    assert shown.count() == 1 and shown.inner_text() != first
    assert "POINT 2 OF" in page.locator(".deck-count").first.inner_text()
    assert plate.is_visible() and on_the_page() == before


# --- typed comments wait in the tab (F210 D5, f210-05) ------------------------------------------


def _points_and_plan(conn: sqlite3.Connection, project_id: int) -> None:
    """On f6's thread, the lead's reply 30 min ago lists ``_SEVEN_POINTS`` and the plan."""
    f6 = metrics.planner_thread(conn, project_id, "f6", _at(timedelta(hours=5)))["id"]
    metrics.add_planner_message(
        conn,
        f6,
        "lead",
        _at(timedelta(minutes=30)),
        "Here's each point with my answer.",
        points=_SEVEN_POINTS,
        proposals=[_REVIEW_PLAN],
    )


def _points_and_plan_two(conn: sqlite3.Connection, project_id: int) -> None:
    """On f6's thread, the lead's reply lists ``_SEVEN_POINTS`` and a plan with 2 key points."""
    f6 = metrics.planner_thread(conn, project_id, "f6", _at(timedelta(hours=5)))["id"]
    plan_two = {
        **_REVIEW_PLAN,
        "key_points": [
            {"n": 1, "title": "Desk first", "text": "Then threads.", "flag": False},
            {"n": 2, "title": "Second point", "text": "Also this.", "flag": False},
        ],
    }
    metrics.add_planner_message(
        conn,
        f6,
        "lead",
        _at(timedelta(minutes=30)),
        "Here's each point with my answer.",
        points=_SEVEN_POINTS,
        proposals=[plan_two],
    )


def _hazard(page) -> str:
    return token_colour(page, "--hazard")


def _not_sent(page) -> list[tuple[str, str]]:
    """Each strip link that says comments wait: (its path, its words)."""
    found: list[tuple[str, str]] = page.evaluate(
        "() => Array.from(document.querySelectorAll('#card-steps a small.not-sent'),"
        " s => [new URL(s.closest('a').href).pathname, s.textContent])"
    )
    return [tuple(pair) for pair in found]  # type: ignore[misc]


def test_a_comment_on_a_proposal_page_waits_across_steps(page, planning, db_path, serve):
    """A comment typed on the plan's page: on the thread the strip's Plan says "1 comment not
    sent" in --hazard, the Conversation says nothing; back on the plan its box is open with the
    words, Send back shows and Approve plan is hidden."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    assert _not_sent(page) == []
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "Two tickets, not one.")
    assert _not_sent(page) == [("/planning/f6/proposals/plan", "1 comment not sent")]
    with page.expect_navigation():
        page.click("#card-steps li:first-child a")
    assert _not_sent(page) == [("/planning/f6/proposals/plan", "1 comment not sent")]
    note = page.locator('#card-steps a[href^="/planning/f6/proposals/plan"] small.not-sent')
    assert note.evaluate("e => getComputedStyle(e).color") == _hazard(page)
    assert (
        page.locator("li.point textarea.comment").evaluate_all("ts => ts.map(t => t.value)")
        == [""] * 7
    )
    with page.expect_navigation():
        page.click('#card-steps a[href^="/planning/f6/proposals/plan"]')
    box = page.locator('textarea.comment[data-point="1"]')
    assert box.is_visible() and box.input_value() == "Two tickets, not one."
    assert page.locator("#send-back").is_visible()
    assert page.locator("#send-back").inner_text().lower() == "send back"
    assert page.locator("#approve-noted").is_visible()
    assert page.locator("#approve-noted").inner_text().lower() == "approve with 1 change"
    assert not page.locator("#approve-plan").is_visible()


@pytest.mark.parametrize("button", ["#send-back", "#approve-noted"])
def test_a_sent_back_comment_goes_and_a_failed_one_stays(page, planning, db_path, serve, button):
    """Either button failing (500) keeps the comment, after a reload too; succeeding empties its
    box and the strip, and a reload brings nothing back."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "Two tickets, not one.")
    page.route(f"{ORIGIN}/requests", lambda route: route.fulfill(status=500, body="no"))
    with page.expect_response(f"{ORIGIN}/requests"):
        page.click(button)
    page.reload()
    box = page.locator('textarea.comment[data-point="1"]')
    assert box.is_visible() and box.input_value() == "Two tickets, not one."
    page.unroute(f"{ORIGIN}/requests")
    page.click(button)
    page.wait_for_selector("#sent")
    assert box.input_value() == ""
    assert _not_sent(page) == []
    page.reload()
    assert box.input_value() == "" and _not_sent(page) == []


def test_send_back_shows_what_was_sent_at_once(page, planning, db_path, serve):
    """F308 D1: with no reload by hand, the comment stands under its point and the note in the
    dock, dashed, with Add a note, and no empty comment box is left open."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "Two tickets, not one.")
    page.click("#note-btn")
    page.fill("#proposal-note", "Look at the limits.")
    page.click("#send-back")
    page.wait_for_selector("#sent")
    assert page.locator('.key-point[data-point="1"] .said.way p').inner_text() == (
        "Two tickets, not one."
    )
    assert page.locator("#sent .said.way p").all_inner_texts() == ["Look at the limits."]
    assert page.locator("#add-note button").is_visible()
    assert page.locator("textarea.comment:visible").count() == 0
    assert "Asked" in page.locator("#review-status").inner_text()


# --- a plan's poll enables Approve plan once Accept ADR is pressed (f210-04) -------------------


def _waiting_plan(checkout: Path, db_path: Path, planning: int) -> None:
    """f6's thread lists ADR 20, Proposed on main, and the plan: Approve plan waits for it."""
    adr = checkout / ".softfield" / "adr" / "20-planning-room.md"
    adr.parent.mkdir(parents=True)
    adr.write_text(ADR_ON_MAIN.format(status="Proposed"))
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))


def _accept_adr(db_path: Path, planning: int) -> None:
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "accept_adr", "f6", "20", "2026-10-28T10:00:00+00:00"
        ),
    )


def _approval(html: str) -> str:
    """The opening tag of the box holding Approve plan and Approve first."""
    found = re.search(r'<div id="approval"[^>]*>', html)
    assert found
    return found[0]


def test_the_plans_approval_polls_only_while_the_adr_waits(planning, db_path, serve, checkout):
    """F210 D7: with ADR 20 Proposed and no Accept ADR, the approval box polls its own page
    every 5 s, selecting itself; with an Accept ADR open, or the ADR Accepted, it doesn't, but
    the box is still there for the poll's last swap to find."""
    _waiting_plan(checkout, db_path, planning)
    client = serve()
    waiting = _approval(_review_page(client, "/planning/f6/proposals/plan"))
    assert (
        'hx-trigger="every 5s [window.liveIdle()], live-resume[window.liveIdle()] from:document"'
        in waiting
    )
    assert 'hx-get="/planning/f6/proposals/plan' in waiting
    assert 'hx-select="#approval"' in waiting
    _accept_adr(db_path, planning)
    assert "hx-trigger" not in _approval(_review_page(client, "/planning/f6/proposals/plan"))
    _write(
        db_path, lambda conn: conn.execute("UPDATE owner_requests SET done = ?", (NOW.isoformat(),))
    )
    adr = checkout / ".softfield" / "adr" / "20-planning-room.md"
    adr.write_text(ADR_ON_MAIN.format(status="Accepted"))
    assert "hx-trigger" not in _approval(_review_page(client, "/planning/f6/proposals/plan"))


def test_approve_plan_wakes_up_once_accept_adr_is_pressed(page, planning, db_path, serve, checkout):
    """F210 D7: the plan page open while ADR 20 waits, its Approve first fold open; Accept ADR
    pressed elsewhere: within the poll both buttons are enabled, the page says the acceptance is
    on its way, the fold is still open, and the poll stops."""
    _waiting_plan(checkout, db_path, planning)
    page.set_viewport_size({"width": 1024, "height": 800})
    page.clock.install()
    open_page(page, serve(), "/planning/f6/proposals/plan")
    assert page.locator("#approve-plan").is_disabled()
    page.click("#approve-first > summary")
    page.evaluate("() => window.getSelection().removeAllRanges()")
    assert page.locator("#approve-first-button").is_visible()
    _accept_adr(db_path, planning)
    poll(page)
    assert page.locator("#approve-plan").is_enabled()
    assert page.locator("#approve-plan").is_visible()
    assert page.locator("#approve-first-button").is_enabled()
    assert page.locator("#approve-first-button").is_visible()  # the fold stayed open
    assert "ADR 20's acceptance is on its way: the runner applies it first." in _text(
        page.locator("#primary").inner_html()
    )
    assert page.locator("#approval").get_attribute("hx-trigger") is None


def test_a_comment_typed_keeps_approve_hidden_across_the_approval_redraw(
    page, planning, db_path, serve, checkout
):
    """The poll waits while a comment is typed (liveIdle); should the approval box be redrawn
    all the same, Send back still shows and Approve plan and the Approve first fold stay
    hidden: the page's script finds the new nodes, not the ones it started with."""
    _waiting_plan(checkout, db_path, planning)
    page.set_viewport_size({"width": 1024, "height": 800})
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "Not this.")
    assert not page.locator("#approve-plan").is_visible()
    assert page.locator("#approve-noted").is_disabled()
    assert page.locator("#send-back").is_enabled()
    reason = page.locator("#noted-why")
    assert reason.is_visible()
    assert reason.inner_text() == "Accept the card's ADR first: the plan builds on it."
    _accept_adr(db_path, planning)
    with page.expect_response(lambda r: r.url.startswith(f"{ORIGIN}/planning/f6/proposals/plan")):
        page.evaluate(
            "() => htmx.ajax('GET', location.pathname,"
            " {target: '#approval', select: '#approval', swap: 'outerHTML'})"
        )
    page.wait_for_function("() => !document.querySelector('#approve-noted').disabled")
    page.wait_for_function("() => document.querySelector('#primary').hidden", timeout=2000)
    assert page.locator("#send-back").inner_text().lower() == "send back"
    assert page.locator("#approve-noted").is_visible()
    assert page.locator("#approve-noted").inner_text().lower() == "approve with 1 change"
    assert not page.locator("#approve-first").is_visible()


# --- a note box above Send back (F308 D2, f308-01) ------------------------------------------


def test_the_dock_has_a_note_box_above_send_back(page, planning, db_path, serve):
    """The dock has a Note button and a hidden note box labelled "A note for the lead, on the
    whole proposal" above Send back, as in the mock-up. Send back is hidden until there is a
    comment or a note."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    assert page.locator("#note-btn").is_visible()
    note_box = page.locator("#proposal-note").locator("..")
    assert not note_box.is_visible()
    assert not page.locator("#send-back").is_visible()
    assert not page.locator("#approve-noted").is_visible()
    assert page.locator("#approve-plan").is_visible()


def test_send_back_posts_the_note_text_alongside_comments(page, planning, db_path, serve):
    """Send back's value carries the note's trimmed words as text, beside comments."""
    _write(db_path, lambda conn: _points_and_plan_two(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "Disagree.")
    page.click('.change-btn[data-point="2"]')
    page.fill('textarea.comment[data-point="2"]', "Also this.")
    page.click("#note-btn")
    page.fill("#proposal-note", "Look at the limits.")
    assert page.locator("#send-back").is_visible()
    assert page.locator("#send-back").inner_text().lower() == "send back"
    assert page.locator("#approve-noted").is_visible()
    noted = page.locator("#approve-noted").inner_text().lower()
    assert noted == "approve with 2 changes and a note"
    assert not page.locator("#approve-first").is_visible()
    assert not page.locator("#accept-adr").is_visible()
    page.click("#send-back")
    page.wait_for_selector("#review-status >> text=Asked")
    [(kind, subject, value)] = _asked(db_path, planning)
    assert (kind, subject, json.loads(value)) == (
        "send_back",
        "f6/plan",
        {"text": "Look at the limits.", "comments": {"1": "Disagree.", "2": "Also this."}},
    )


def test_send_back_says_send_2_changes_back_label(page, planning, db_path, serve):
    """When there are two changes (no note), ``#approve-noted`` says "Approve with 2 changes"
    and Send back reads plain "Send back"."""
    _write(db_path, lambda conn: _points_and_plan_two(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "Disagree.")
    page.click('.change-btn[data-point="2"]')
    page.fill('textarea.comment[data-point="2"]', "Also this.")
    assert page.locator("#send-back").is_visible()
    assert page.locator("#send-back").inner_text().lower() == "send back"
    assert page.locator("#approve-noted").is_visible()
    assert page.locator("#approve-noted").inner_text().lower() == "approve with 2 changes"
    assert not page.locator("#approve-first").is_visible()
    assert not page.locator("#accept-adr").is_visible()


def test_the_note_box_shows_on_a_phone(page, planning, db_path, serve):
    """F308: the Note button is visible on mobile (390 px) and the note box opens when tapped."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    assert page.locator("#note-btn").is_visible()
    box = page.locator("#proposal-note").locator("..")
    assert not box.is_visible()
    page.click("#note-btn")
    assert box.is_visible()
    assert page.locator("#proposal-note").is_visible()
    assert page.locator("#proposal-note").evaluate("e => e.offsetWidth > 0")


def test_on_a_phone_the_opened_note_box_takes_a_row_of_its_own(page, planning, db_path, serve):
    """F308: at 390 px the opened box is as wide as the dock's buttons row, with every button
    under it, not squeezed beside them."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    row = page.locator(".action-buttons").bounding_box()
    box = page.locator("#proposal-note").locator("..").bounding_box()
    assert row and box
    assert box["width"] >= row["width"] - 1
    for button in ("#approve-plan", "#approve-first > summary", "#note-btn", "#reject > summary"):
        assert _top(page, button) >= box["y"] + box["height"], button
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]


def test_note_trims_whitespace_in_posted_text(page, planning, db_path, serve):
    """Whitespace around a note is trimmed before posting."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    page.fill("#proposal-note", "  Look at the limits.  ")
    page.click("#send-back")
    page.wait_for_selector("#review-status >> text=Asked")
    [(_, _, value)] = _asked(db_path, planning)
    assert json.loads(value)["text"] == "Look at the limits."


def test_a_note_typed_comes_back_after_a_reload_and_goes_after_send(page, planning, db_path, serve):
    """A note typed and not sent comes back after a reload, and is gone after a successful Send
    back."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    page.fill("#proposal-note", "A note only.")
    # Verify the note is saved to sessionStorage (deck.js keeps it like comments)
    saved = page.evaluate("() => JSON.parse(sessionStorage.getItem('softfield-comments') || '{}')")
    assert saved.get("/planning/f6/proposals/plan", {}).get("note") == "A note only."
    assert page.locator("#send-back").is_visible()
    assert page.locator("#send-back").inner_text().lower() == "send back"
    assert page.locator("#approve-noted").is_visible()
    assert page.locator("#approve-noted").inner_text().lower() == "approve with a note"
    assert not page.locator("#approve-plan").is_visible()
    page.reload()
    note = page.locator("#proposal-note")
    assert note.is_visible() and note.input_value() == "A note only."
    assert page.locator("#send-back").is_visible()
    # Verify sessionStorage is cleared after a successful send
    page.click("#send-back")
    page.wait_for_selector("#sent")
    cleared = page.evaluate(
        "() => JSON.parse(sessionStorage.getItem('softfield-comments') || '{}')"
    )
    assert "/planning/f6/proposals/plan" not in cleared
    # The runner refuses it: the proposal is open again, its note box folded and empty
    _write(
        db_path,
        lambda conn: conn.execute(
            "UPDATE owner_requests SET done = ?, result = 'no such proposal'", (NOW.isoformat(),)
        ),
    )
    page.reload()
    assert page.locator("#approve-plan").is_visible()
    assert note.is_hidden() and note.input_value() == ""


def test_refresh_against_main_still_sends_its_own_words(page, planning, db_path, serve):
    """Refresh against main still sends its own words."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    page.fill("#proposal-note", "My refresh note.")
    page.click("#refresh-button")
    page.wait_for_selector("#review-status >> text=Asked")
    [(kind, subject, value)] = _asked(db_path, planning)
    assert (kind, subject, json.loads(value)) == (
        "send_back",
        "f6/plan",
        {"text": REFRESH, "comments": {}},
    )


# --- the note behind a Note button (f308-06) ----------------------------------------------


def test_a_note_button_sits_between_approve_and_reject(planning, db_path, serve):
    """The dock shows a "Note…" button after Approve plan (or Accept ADR) and before Reject…,
    so Approve follows the count directly."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    approve = html.index('id="approve-plan"')
    note = html.index('id="note-btn"')
    reject = html.index('id="reject"')
    assert approve < note < reject
    assert "Note" in html.split('id="note-btn"', 1)[1].split("</button>", 1)[0]


def test_tapping_note_opens_the_box_and_focuses_its_textarea(page, planning, db_path, serve):
    """Tapping Note… opens the box on its own row, labelled, and focuses the textarea."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    box = page.locator("#proposal-note").locator("..")
    assert box.is_visible()
    assert "A note for the lead, on the whole proposal" in box.inner_text()
    assert page.locator("#proposal-note:focus").count() == 1


def test_a_folded_note_with_words_shows_its_mark(page, planning, db_path, serve):
    """A folded note with words shows the button as "Note" with the hazard mark, and
    Send back stays in Approve's place, labelled as today."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    page.fill("#proposal-note", "Check the phone layout.")
    page.click("#note-btn")
    button = page.locator("#note-btn")
    assert button.is_visible()
    assert button.inner_text().strip().upper() == "NOTE"  # "Note…" lost its dots
    mark = page.locator("#note-btn .dot")
    assert mark.is_visible()
    drawn = mark.bounding_box()
    assert drawn and drawn["width"] >= 8 and drawn["height"] >= 8
    assert mark.evaluate("e => getComputedStyle(e).backgroundColor") != "rgba(0, 0, 0, 0)"
    assert page.locator("#proposal-note").locator("..").is_hidden()
    send_back = page.locator("#send-back")
    assert send_back.is_visible()
    assert send_back.inner_text().lower() == "send back"
    assert not page.locator("#approve-plan").is_visible()
    assert not page.locator("#approve-first").is_visible()
    approve = page.locator("#approve-noted")
    assert approve.inner_text().lower() == "approve with a note"
    # where Approve plan was, Send back after it
    assert _top(page, "#approve-noted") < _top(page, "#send-back") < _top(page, "#note-btn")


def test_a_note_restored_from_the_tab_after_a_reload_opens_its_box(page, planning, db_path, serve):
    """A note restored from the tab after a reload opens its box, as today."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    page.fill("#proposal-note", "A note only.")
    page.reload()
    note = page.locator("#proposal-note")
    assert note.input_value() == "A note only."
    box = note.locator("..")
    assert box.is_visible()


def test_on_a_phone_the_note_box_shows_its_label_and_its_font_is_at_least_16px(
    page, planning, db_path, serve
):
    """At 390 px on ``/planning/f6/proposals/plan``, the opened box shows its label above it,
    the textarea's computed font size is at least 16 px, and the page has no ``layout_problems``."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    box = page.locator("#proposal-note").locator("..")
    assert box.is_visible()
    label = box.locator("span")
    assert label.is_visible()
    assert label.inner_text() == "A note for the lead, on the whole proposal"
    label_box = label.bounding_box()
    textarea_box = page.locator("#proposal-note").bounding_box()
    assert label_box and textarea_box
    assert label_box["y"] + label_box["height"] <= textarea_box["y"]
    # a row of its own, as wide as the dock's buttons row
    row = page.locator(".action-buttons").bounding_box()
    own = box.bounding_box()
    assert row and own
    assert own["width"] >= row["width"] - 1
    for button in ("#approve-plan", "#approve-first > summary", "#note-btn", "#reject > summary"):
        assert _top(page, button) >= own["y"] + own["height"], button
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]
    # the sticky dock lies over the points by design: check it where it sits in the page
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    assert layout_problems(page) == []
    font_size = page.locator("#proposal-note").evaluate(
        "e => parseFloat(getComputedStyle(e).fontSize)"
    )
    assert font_size >= 16
    page.fill("#proposal-note", "Check the phone layout.")
    page.locator("#proposal-note").dispatch_event("input")
    assert page.locator("#note-btn .dot").is_visible()


def test_on_a_phone_tapping_note_puts_dock_after_key_points(page, planning, db_path, serve):
    """At 390 px, tapping Note… puts the dock in the page after the key points: its top is at
    or below the bottom of ``#key-points``, and its computed position isn't sticky. The box has
    the focus and lies wholly inside the window."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    dock = page.locator(".dock")
    key_points = page.locator("#key-points")
    dock_box = dock.bounding_box()
    kp_box = key_points.bounding_box()
    assert dock_box and kp_box
    assert dock_box["y"] >= kp_box["y"] + kp_box["height"] - 2
    pos = dock.evaluate("e => getComputedStyle(e).position")
    assert pos != "sticky"
    note = page.locator("#proposal-note")
    assert note.is_visible()
    assert note.evaluate("e => e === document.activeElement")
    note_box = note.bounding_box()
    assert note_box
    assert note_box["y"] >= 0 and note_box["y"] + note_box["height"] <= PHONE["height"]


def test_with_three_lines_send_back_scrolls_inside_window(page, planning, db_path, serve):
    """With the window made 390 by 420 and three lines typed, ``#approve-noted`` and
    ``#send-back`` can be scrolled fully inside the window, together."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    page.set_viewport_size({"width": 390, "height": 420})
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    note = page.locator("#proposal-note")
    note.fill("line one\nline two\nline three")
    note.dispatch_event("input")
    page.evaluate("() => document.querySelector('.dock').scrollIntoView()")
    for button in ("#approve-noted", "#send-back"):
        box = page.locator(button).bounding_box()
        assert box, button
        assert box["y"] >= 0 and box["y"] + box["height"] <= 420, button


def test_tapping_note_again_folds_box_and_dock_sticks(page, planning, db_path, serve):
    """Tapping Note again folds the box, and the dock is stuck to the bottom of the window as
    before."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#note-btn")
    dock = page.locator(".dock")
    pos = dock.evaluate("e => getComputedStyle(e).position")
    assert pos != "sticky"
    page.click("#note-btn")
    note = page.locator("#proposal-note")
    assert not note.is_visible()
    pos2 = dock.evaluate("e => getComputedStyle(e).position")
    assert pos2 == "sticky"


def test_two_comments_folded_note_every_button_inside_at_390(page, planning, db_path, serve):
    """At 390 px with two comments and a folded note, ``#approve-noted`` reads ``"Approve with 2
    changes and a note"`` and every visible button of ``.action-buttons`` lies fully inside it."""
    _write(db_path, lambda conn: _points_and_plan_two(conn, planning))
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "First comment.")
    page.click(".deck-arrows button:last-of-type")
    page.click('.change-btn[data-point="2"]')
    page.fill('textarea.comment[data-point="2"]', "Second comment.")
    page.click("#note-btn")
    page.fill("#proposal-note", "A folded note.")
    page.click("#note-btn")
    approve_noted = page.locator("#approve-noted")
    assert "Approve with 2 changes and a note" in approve_noted.text_content()
    assert page.locator("#send-back").inner_text().lower() == "send back"
    assert _top(page, "#send-back") >= _top(page, "#approve-noted") + 44  # a row of its own
    # the sticky dock lies over the points by design: check it where it sits in the page
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    page.evaluate("() => window.scrollTo(0, 0)")  # out from under the sticky top bar
    assert layout_problems(page) == []
    page.evaluate("() => document.querySelector('.dock').style.position = ''")
    buttons = page.locator(".action-buttons .btn, .action-buttons summary")
    visible = [b for b in buttons.all() if b.is_visible()]
    action_box = page.locator(".action-buttons").bounding_box()
    assert action_box
    for btn in visible:
        box = btn.bounding_box()
        assert box
        assert box["x"] >= action_box["x"] - 1
        assert box["x"] + box["width"] <= action_box["x"] + action_box["width"] + 2
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    note = page.locator("#proposal-note")
    assert not note.is_visible()


def test_approve_noted_posts_send_back_with_approve_true(page, planning, db_path, serve):
    """Approve with a note posts a ``send_back`` request whose value holds ``"approve": true``.
    Send back posts the same without ``approve``."""
    _write(db_path, lambda conn: _points_and_plan_two(conn, planning))
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "Disagree.")
    page.click('.change-btn[data-point="2"]')
    page.fill('textarea.comment[data-point="2"]', "Also this.")
    page.click("#note-btn")
    page.fill("#proposal-note", "Look at the limits.")
    assert page.locator("#approve-noted").is_visible()
    page.click("#approve-noted")
    page.wait_for_selector("#review-status >> text=Asked")
    [(kind, subject, value)] = _asked(db_path, planning)
    assert (kind, subject, json.loads(value)) == (
        "send_back",
        "f6/plan",
        {
            "text": "Look at the limits.",
            "comments": {"1": "Disagree.", "2": "Also this."},
            "approve": True,
        },
    )
    page.reload()
    assert "Approved with 2 comments and a note" in page.locator("#sent").inner_text()
    assert not page.locator("#primary").is_visible()


def test_what_approving_with_a_note_does_is_said_on_a_computer_only(
    page, planning, db_path, serve, checkout
):
    """The mock-up's line sits under the button at 1024 px, not at 390 px, where the button has a
    row of its own; the reason it waits shows at both widths."""
    _waiting_plan(checkout, db_path, planning)
    page.set_viewport_size({"width": 1024, "height": 800})
    open_page(page, serve(), "/planning/f6/proposals/plan")
    then, why = page.locator("#noted-then"), page.locator("#noted-why")
    assert not then.is_visible() and not why.is_visible()
    page.click("#note-btn")
    page.fill("#proposal-note", "A note.")
    assert then.inner_text() == (
        "The lead works it into the plan, then its tickets are queued."
        " It won't ask you again unless it needs you."
    )
    assert _top(page, "#approve-noted") < _top(page, "#noted-then") < _top(page, "#send-back")
    assert why.is_visible()
    page.set_viewport_size(PHONE)
    assert not then.is_visible()
    assert why.is_visible()
    button = page.locator("#approve-noted").bounding_box()
    assert button
    assert _top(page, "#send-back") >= button["y"] + button["height"]
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    assert layout_problems(page) == []


def test_no_approve_noted_on_adr_merge_or_seed_page(planning, db_path, serve):
    """An ADR, a merge and a seed page have no ``#approve-noted`` and keep today's labels; only a
    plan's page tells of it in What happens next."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    told = "<li>Approve with a note:"
    assert told in _review_page(serve(), "/planning/f6/proposals/plan")
    html = _review_page(serve(), "/planning/f6/proposals/adr-20")
    assert told not in html
    assert 'id="approve-noted"' not in html
    assert 'id="accept-adr"' in html
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    assert 'id="approve-noted"' not in html
    assert 'id="approve-merge"' in html
    _write(db_path, lambda conn: _review(conn, planning, "general", _REVIEW_SEED))
    html = _review_page(serve(), "/planning/general/proposals/seed-1")
    assert 'id="approve-noted"' not in html
    assert 'id="plant"' in html


def test_no_comment_no_note_closed_dock_is_one_row_at_390(page, planning, db_path, serve):
    """With no comment and no note, the visible buttons of the closed dock share one row at
    390 px."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    dock = page.locator(".dock")
    row = dock.bounding_box()
    assert row
    assert row["height"] < 70
    buttons = page.locator(".action-buttons .btn, .action-buttons summary")
    visible = [b for b in buttons.all() if b.is_visible()]
    tops = set()
    for btn in visible:
        box = btn.bounding_box()
        if box:
            tops.add(round(box["y"], 1))
    assert len(tops) == 1


def test_at_1280_nothing_changes(page, planning, db_path, serve):
    """At 1280 px nothing changes: the dock is not sticky and the layout is normal."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    page.set_viewport_size({"width": 1280, "height": 800})
    open_page(page, serve(), "/planning/f6/proposals/plan")
    dock = page.locator(".dock")
    pos = dock.evaluate("e => getComputedStyle(e).position")
    assert pos != "sticky"
    page.click("#note-btn")
    note = page.locator("#proposal-note")
    assert note.is_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= 1280


# --- what was sent back stays on the page (F308 D1, f308-02) -------------------------------

# the message ``runner.threads._send_back`` writes at the runner's pick
_SENT_BACK_MESSAGE = sent_back(_REVIEW_ADR, "", {2: "One process is too few."})


def _ask(db_path: Path, project_id: int, kind: str, subject: str, value: object, ago: int) -> int:
    """A request ``ago`` minutes before ``NOW``, waiting for the runner's pick; its id."""
    found: list[int] = []
    words = json.dumps(value)
    _write(
        db_path,
        lambda conn: found.append(
            metrics.add_request(conn, project_id, kind, subject, words, _at(timedelta(minutes=ago)))
        ),
    )
    return found[0]


def _taken(db_path: Path, request_id: int) -> None:
    _write(
        db_path,
        lambda conn: metrics.finish_request(
            conn, request_id, NOW.isoformat(), "queued for the lead"
        ),
    )


def _said(html: str) -> dict[str, tuple[str, str, str]]:
    """What each key point shows under it: (dashed ``way`` or solid ``lead``, stamp, words)."""
    return {
        n: (look, stamp, unescape(words))
        for n, look, stamp, words in re.findall(
            r'<label class="comment-box" data-point="(\d+)"(?:(?!</label>).)*</label>\s*'
            r'<div class="said (\w+)">'
            r'<span class="stamp">([^<]*)</span><p>([^<]*)</p></div>',
            html,
            re.S,
        )
    }


def _dock_notes(html: str) -> list[tuple[str, str, str]]:
    """The notes in the dock's Sent back list, in the page's order: (look, stamp, words)."""
    sent = html.split('id="sent"', 1)[1].split('id="review-status"', 1)[0]
    found = re.findall(
        r'<div class="said (\w+)"><span class="stamp">([^<]*)</span><p>([^<]*)</p></div>', sent
    )
    return [(look, stamp, unescape(words)) for look, stamp, words in found]


def _hhmm(ago: int) -> str:
    return local(_at(timedelta(minutes=ago))).strftime("%H:%M")


def test_a_send_back_on_its_way_shows_each_comment_and_every_note_dashed(planning, db_path, serve):
    """Comments on points 1 and 3 and a note, waiting for the pick: each comment under its own
    point, point 2 bare; the dock's heading counts what was sent, and lists the send-back's
    note and the card's other notes since the lead's reply (not the one before it, not
    another card's, not a cancelled one), oldest first, each with its time."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    _ask(db_path, planning, "plan_message", "f6", {"text": "Before the reply.", "comments": {}}, 40)
    _ask(db_path, planning, "plan_message", "f6", {"text": "First, early.", "comments": {}}, 25)
    sent = {"text": "Look at the limits.", "comments": {"1": "Say when.", "3": "Too much."}}
    _ask(db_path, planning, "send_back", "f6/adr-20", sent, 20)
    _ask(db_path, planning, "plan_message", "f9", {"text": "Another card.", "comments": {}}, 15)
    gone = _ask(db_path, planning, "plan_message", "f6", {"text": "Cancelled.", "comments": {}}, 12)
    _write(db_path, lambda c: metrics.finish_request(c, gone, NOW.isoformat(), "cancelled by you"))
    _ask(db_path, planning, "plan_message", "f6", {"text": "And the tests.", "comments": {}}, 10)
    html = _review_page(serve(), "/planning/f6/proposals/adr-20")
    assert _said(html) == {
        "1": ("way", "You said · on its way", "Say when."),
        "3": ("way", "You said · on its way", "Too much."),
    }
    assert f"Sent back {_hhmm(20)} · 2 comments and a note" in _text(html)
    assert _dock_notes(html) == [
        ("way", f"Your note · {_hhmm(25)}", "First, early."),
        ("way", f"Your note · {_hhmm(20)}", "Look at the limits."),
        ("way", f"Your note · {_hhmm(10)}", "And the tests."),
    ]
    assert re.search(r'id="actions" class="on-its-way"', html)


def test_a_taken_send_back_shows_the_same_words_solid_without_its_own_message(
    planning, db_path, serve
):
    """Taken: the comment stamped "with the lead", solid; a note sent since and still waiting
    stays dashed; the message the send-back became never shows as a note; no note, so the
    heading counts the one comment alone."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    sent = {"text": "", "comments": {"2": "One process is too few."}}
    _taken(db_path, _ask(db_path, planning, "send_back", "f6/adr-20", sent, 20))
    became = {"text": _SENT_BACK_MESSAGE, "comments": {}}
    _taken(db_path, _ask(db_path, planning, "plan_message", "f6", became, 19))
    _ask(db_path, planning, "plan_message", "f6", {"text": "Also: the tests.", "comments": {}}, 5)
    html = _review_page(serve(), "/planning/f6/proposals/adr-20")
    assert _said(html) == {"2": ("lead", "You said · with the lead", "One process is too few.")}
    assert re.findall(r'<span class="aside mono">(Sent back [^<]*)</span>', html) == [
        f"Sent back {_hhmm(20)} · 1 comment"
    ]
    assert _dock_notes(html) == [("way", f"Your note · {_hhmm(5)}", "Also: the tests.")]
    assert re.search(r'id="actions" class=""', html)
    assert "I sent back your proposal" not in html


def test_nothing_shows_with_no_send_back_or_once_the_lead_has_written_since(
    planning, db_path, serve
):
    """Open with only a note: none of it. A send-back the lead's plain reply has answered:
    none of it. One whose proposal a newer reply replaced: none of it either."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    _ask(db_path, planning, "plan_message", "f6", {"text": "A thought.", "comments": {}}, 25)
    client = serve()
    html = _review_page(client, "/planning/f6/proposals/adr-20")
    assert 'class="said' not in html and 'id="sent"' not in html
    sent = {"text": "Look again.", "comments": {"1": "Say when."}}
    _taken(db_path, _ask(db_path, planning, "send_back", "f6/adr-20", sent, 20))
    assert 'id="sent"' in _review_page(client, "/planning/f6/proposals/adr-20")  # the check bites
    _lead_says(db_path, planning, "f6", "Reading it now.")  # one minute ago, no proposals
    plain = _review_page(client, "/planning/f6/proposals/adr-20")
    assert 'class="said' not in plain and 'id="sent"' not in plain
    assert re.search(r'id="settled">Sent back<', plain)  # still sent back, only not shown

    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    keep = {"text": "", "comments": {"1": "Keep both."}}
    _ask(db_path, planning, "send_back", "f9/merge-f9", keep, 20)
    assert 'id="sent"' in _review_page(client, "/planning/f9/proposals/merge-f9")

    def newer(conn: sqlite3.Connection) -> None:
        found = metrics.planner_thread(conn, planning, "f9", _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(
            conn, found, "lead", _at(timedelta(minutes=1)), "New.", proposals=[_REVIEW_SEED]
        )

    _write(db_path, newer)
    replaced = _review_page(client, "/planning/f9/proposals/merge-f9")
    assert 'class="said' not in replaced and 'id="sent"' not in replaced
    assert "Replaced by a newer reply" in _text(replaced)


# --- add a note while it waits (F308 D3, f308-03) ---------------------------------------------

_SENT = {"text": "Look at the limits.", "comments": {"1": "Say when."}}
_WITH_THIS = (
    "the lead reads it with this",
    "It goes with this send-back, in the same reply.",
)


def _send_back(db_path: Path, planning: int, taken: bool = False) -> None:
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    asked = _ask(db_path, planning, "send_back", "f6/adr-20", _SENT, 20)
    if taken:
        _taken(db_path, asked)


@pytest.mark.parametrize(
    ("card", "taken", "plate", "label"),
    [
        ("f85", False, *_WITH_THIS),  # waiting for the runner's pick
        ("f85", True, *_WITH_THIS),  # taken, in line behind F84's reply: a note still joins it
        ("f84", True, "after this reply", "The lead reads it after this reply."),  # being written
    ],
)
def test_a_sent_back_proposal_has_an_add_a_note_box(
    planning, db_path, serve, card, taken, plate, label
):
    """Its words say which reply the note gets: this one until the lead starts writing it
    (F267 D2), which can be hours after the runner took the send-back."""
    client = _line(serve, db_path, planning)
    _write(db_path, lambda conn: _review(conn, planning, card, _REVIEW_ADR))
    asked = _ask(db_path, planning, "send_back", f"{card}/adr-20", _SENT, 20)
    if taken:
        _taken(db_path, asked)
    html = _review_page(client, f"/planning/{card}/proposals/adr-20")
    form = html.split('<form id="add-note"', 1)[1].split("</form>", 1)[0]
    assert f"<b>Add a note</b><i></i><span>{plate}</span>" in form
    said = form.split("<label>", 1)[1].split("<textarea", 1)[0].strip()
    assert said == f"Anything you forgot? {label}"
    assert re.search(r">Add note</button>", form)


def test_no_add_a_note_box_unless_a_send_back_waits_for_the_lead(planning, db_path, serve):
    """Open, its approval on its way, rejected, replaced, or answered by the lead: none."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    client = serve()
    page_of = "/planning/f6/proposals/adr-20"
    assert 'id="add-note"' not in _review_page(client, page_of)  # open
    approval = _ask(db_path, planning, "accept_adr", "f6", "20", 30)
    assert 'id="add-note"' not in _review_page(client, page_of)  # on its way, not sent back
    _taken(db_path, approval)
    _taken(db_path, _ask(db_path, planning, "send_back", "f6/adr-20", _SENT, 20))
    assert 'id="add-note"' in _review_page(client, page_of)  # the check bites
    _lead_says(db_path, planning, "f6", "Reading it now.")
    assert 'id="add-note"' not in _review_page(client, page_of)

    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    _ask(db_path, planning, "reject", "f9/merge-f9", None, 20)
    assert 'id="add-note"' not in _review_page(client, "/planning/f9/proposals/merge-f9")

    def newer(conn: sqlite3.Connection) -> None:
        found = metrics.planner_thread(conn, planning, "f6", _at(timedelta(hours=5)))["id"]
        metrics.add_planner_message(
            conn, found, "lead", _at(timedelta(seconds=30)), "New.", proposals=[_REVIEW_SEED]
        )

    _write(db_path, newer)
    assert 'id="add-note"' not in _review_page(client, page_of)  # replaced


def test_add_note_posts_a_plan_message_and_shows_it_at_once(page, planning, db_path, serve):
    """Twice, a status poll between: each note posts, shows dashed at the end of the notes and
    empties the box; an empty box sends nothing; a reload shows the same notes."""
    _send_back(db_path, planning)
    page.clock.install()
    open_page(page, serve(), "/planning/f6/proposals/adr-20")
    posts: list[str] = []
    page.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
    button = page.locator("#add-note button")
    box = page.locator("#add-note textarea")
    assert button.is_visible()

    box.fill("   ")
    button.click()
    page.wait_for_timeout(200)
    assert posts == []
    assert button.inner_text().lower() == "add note" and button.is_enabled()

    notes = page.locator("#sent .said.way p")
    for n, words in enumerate(("And the tests.", "One more <b>thing</b>."), start=2):
        box.fill(words)
        button.click()
        page.wait_for_selector("#note-status >> text=Asked")
        assert notes.nth(n - 1).inner_text() == words
        assert notes.count() == n
        assert box.input_value() == ""
        with page.expect_response(re.compile(r"/requests/\d+")):
            poll(page)
    assert len(posts) == 2
    assert [(k, s, json.loads(v)) for k, s, v in _asked(db_path, planning)[-2:]] == [
        ("plan_message", "f6", {"text": "And the tests.", "comments": {}}),
        ("plan_message", "f6", {"text": "One more <b>thing</b>.", "comments": {}}),
    ]
    page.reload()
    assert notes.all_inner_texts() == [
        "Look at the limits.",
        "And the tests.",
        "One more <b>thing</b>.",
    ]


def test_a_failed_add_note_keeps_the_words_and_says_so(page, planning, db_path, serve):
    _send_back(db_path, planning, taken=True)
    open_page(page, serve(), "/planning/f6/proposals/adr-20")
    page.route(f"{ORIGIN}/requests", lambda route: route.fulfill(status=500, body="no"))
    page.fill("#add-note textarea", "Keep these words.")
    with page.expect_response(f"{ORIGIN}/requests"):
        page.click("#add-note button")
    page.wait_for_selector("#note-status >> text=Didn't hear back")
    assert page.input_value("#add-note textarea") == "Keep these words."
    assert page.locator("#sent .said p").all_inner_texts() == ["Look at the limits."]


@pytest.mark.parametrize("taken", [False, True])
def test_on_a_phone_add_note_stacks_under_what_was_sent(page, planning, db_path, serve, taken):
    _send_back(db_path, planning, taken)
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/adr-20")
    assert page.locator("#add-note button").is_visible()
    assert _top(page, "#add-note") > _top(page, "#sent")
    # it doesn't stick over the points, and its corner ticks stay on it, not on the page's edge
    assert page.locator(".dock").evaluate("e => getComputedStyle(e).position") == "relative"
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]
    assert layout_problems(page) == []


# --- key points by kind (F67 D2, D3, D4) -------------------------------------------------------


def _option(label: str) -> dict[str, str]:
    return {"label": label, "text": f"What {label} means."}


# Out of order on purpose: the page sorts by kind, then by n
_KINDS_PLAN: dict[str, Any] = {
    **_REVIEW_PLAN,
    "key_points": [
        {
            "n": 6,
            "title": "Which thread?",
            "text": "Either works.",
            "flag": False,
            "kind": "choice",
            "options": [_option("Later"), _option('Now, "here" <b>'), _option("Never")],
            "pick": 1,
        },
        {"n": 5, "title": "The icon goes", "text": "Words.", "flag": True, "kind": "attention"},
        {"n": 4, "title": "An old one", "text": "No kind.", "flag": False},
        {"n": 3, "title": "One more round", "text": "Slow.", "flag": False, "kind": "attention"},
        {"n": 2, "title": "No codes", "text": "Plain words.", "flag": False, "kind": "info"},
        {"n": 1, "title": "Three kinds", "text": "Each says.", "flag": False, "kind": "info"},
    ],
}
_PICK, _OTHER = 1, 2  # the lead's option, and "Never"


def _kinds_page(page, planning: int, db_path: Path, serve, size: dict[str, int]) -> None:
    _write(db_path, lambda conn: _review(conn, planning, "f6", _KINDS_PLAN))
    page.set_viewport_size(size)
    open_page(page, serve(), "/planning/f6/proposals/plan")


def _pressed(page) -> list[str | None]:
    return [o.get_attribute("aria-pressed") for o in page.locator(".choice-option").all()]


def _token(page, name: str) -> str:
    """A colour token as the browser computes it."""
    colour: str = page.evaluate(
        "(name) => { const p = document.createElement('p'); p.style.color = `var(${name})`;"
        " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; }",
        name,
    )
    return colour


_WIDE = {"width": 1440, "height": 900}


def test_key_points_show_by_kind_information_first(page, planning, db_path, serve):
    """At 1440 px: information with a grey edge, then the boxes that need a look (a point without
    a kind among them, as a plain box), then the choices, under a key to the colours."""
    _kinds_page(page, planning, db_path, serve, _WIDE)
    points = page.locator(".key-point")
    assert [p.get_attribute("data-point") for p in points.all()] == ["1", "2", "3", "4", "5", "6"]
    tops = [p.bounding_box()["y"] for p in points.all()]
    assert tops == sorted(tops) and len(set(tops)) == 6
    assert page.locator(".kind-head").all_inner_texts() == [
        "FOR YOUR INFORMATION",
        "NEEDS A LOOK",
        "YOUR CHOICES",
    ]
    assert page.locator(".kinds-key").count() == 0
    content = page.content()
    assert "Information first" not in content
    assert "Every key point" not in content
    assert "grey edge" not in content
    assert "yellow edge" not in content
    assert "orange edge" not in content

    def edge(n: int) -> tuple[str, str]:
        found = page.locator(f'.key-point[data-point="{n}"]').evaluate(
            "e => { const s = getComputedStyle(e); return [s.borderLeftWidth, s.borderLeftColor]; }"
        )
        return found[0], found[1]

    assert edge(1) == ("6px", _token(page, "--muted"))
    assert edge(3) == ("6px", _token(page, "--hazard"))
    assert edge(4) == ("1px", _token(page, "--rule"))
    assert edge(6) == ("6px", _token(page, "--opus"))
    line = page.locator('.key-point[data-point="1"] > div > span')
    assert line.evaluate("e => getComputedStyle(e).color") == _token(page, "--ink-2")

    tags = {
        n: page.locator(f'.key-point[data-point="{n}"] .tag').all_inner_texts() for n in "13456"
    }
    assert tags == {
        "1": ["FOR YOUR INFORMATION"],
        "3": ["NEEDS A LOOK"],
        "4": [],
        "5": ["NEEDS A LOOK", "CHANGES AN EARLIER DECISION"],
        "6": ["YOUR CHOICE"],
    }
    assert "⚑" not in page.content()
    assert layout_problems(page) == []


def _style(page, selector: str, *names: str) -> list[str]:
    """What the browser computes for the one element *selector* finds, and its drawn height."""
    found: list[str] = page.locator(selector).evaluate(
        "(e, names) => [...names.map(n => getComputedStyle(e)[n]), `${e.offsetHeight}px high`]",
        list(names),
    )
    return found


def test_information_has_the_box_button_and_comment_box_of_the_others(
    page, planning, db_path, serve
):
    """D7: only the edge's colour and the tag tell an information point from the others, with
    every comment box open."""
    _kinds_page(page, planning, db_path, serve, _WIDE)
    box = ("backgroundColor", "padding", "borderTop", "borderLeftWidth", "alignItems")
    button = ("font", "color", "border", "padding", "backgroundColor")
    info, look, choice = (f'.key-point[data-point="{n}"]' for n in (1, 3, 6))
    assert _style(page, info, *box) == _style(page, look, *box)
    assert _style(page, f"{info} .change-btn", *button) == _style(
        page, f"{look} .change-btn", *button
    )

    page.click(f"{info} .change-btn")
    page.click(f"{look} .change-btn")
    page.locator(".choice-option").nth(_OTHER).click()
    words = ("fontSize", "padding", "border", "width", "color", "backgroundColor")
    drawn = [
        _style(page, area, *words)
        for area in (f"{info} textarea.comment", f"{look} textarea.comment", ".choice-words")
    ]
    assert drawn[0] == drawn[1] == drawn[2]
    assert drawn[0][:2] == ["16px", "8px"]
    assert drawn[0][2] == f"1px solid {_token(page, '--hazard')}"
    for point in (info, look, choice):  # its label stays small, as the mock-up has it
        assert _style(page, f"{point} .comment-box", "fontSize")[0] == "13px"
    page.evaluate("() => window.scrollTo(0, 0)")  # out from under the sticky top bar
    assert layout_problems(page) == []


def test_on_a_phone_the_kinds_step_in_order_and_the_layout_holds(page, planning, db_path, serve):
    """At 390 px ▶ steps through the points in the page's order; each passes the layout check,
    and every option is a thumb's target, wrapped inside the page."""
    _kinds_page(page, planning, db_path, serve, PHONE)
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    following = page.locator(".deck-arrows button").nth(1)
    shown = page.locator(".key-point:visible")
    title_at = set()  # where a point's box and its title start: the same at every step (D7)
    for n in range(1, 7):
        assert shown.count() == 1 and shown.get_attribute("data-point") == str(n)
        assert layout_problems(page) == [], n
        if n != 4:  # the one without a kind has no 6 px edge
            box, title = shown.bounding_box(), shown.locator("> div > b").bounding_box()
            title_at.add((box["x"], box["width"], title["x"]))
        if n < 6:
            following.click()
    assert len(title_at) == 1
    page.locator(".choice-option").nth(_OTHER).click()  # its words box open
    assert page.locator(".choice-words").is_visible()
    page.evaluate("() => window.scrollTo(0, 0)")  # out from under the sticky top bar
    assert layout_problems(page) == []
    boxes = [o.bounding_box() for o in page.locator(".choice-option").all()]
    assert all(b["height"] >= 44 and b["x"] + b["width"] <= PHONE["width"] for b in boxes)
    assert len({b["y"] for b in boxes}) > 1
    assert "commented" in page.locator(".deck-dots span").nth(5).get_attribute("class")


def test_another_option_sends_chose_and_the_pick_brings_approve_back(
    page, planning, db_path, serve
):
    """D4: the lead's pick is pressed on load and Approve shows; another option is one change;
    the pick again is none; sent, it is the point's comment, and shows under the choice."""
    _kinds_page(page, planning, db_path, serve, _WIDE)
    approve, send = page.locator("#approve-plan"), page.locator("#send-back")
    noted = page.locator("#approve-noted")
    options = page.locator(".choice-option")
    assert _pressed(page) == ["false", "true", "false"]
    assert options.nth(_PICK).locator(".leads-pick").inner_text() == "Lead's pick"
    assert page.locator(".leads-pick").count() == 1
    assert approve.is_visible() and not send.is_visible()
    assert not page.locator(".choice-words").is_visible()

    options.nth(_OTHER).click()
    assert _pressed(page) == ["false", "false", "true"]
    assert send.inner_text().lower() == "send back" and not approve.is_visible()
    assert noted.inner_text().lower() == "approve with 1 change"
    assert page.locator("#review-count").inner_text() == "5 agreed · 1 to change"

    page.fill(".choice-words", "Not worth it.")
    options.nth(_PICK).click()
    assert _pressed(page) == ["false", "true", "false"]
    assert approve.is_visible() and not send.is_visible()
    assert page.locator("#review-count").inner_text() == "6 agreed · 0 to change"
    assert not page.locator(".choice-words").is_visible()

    options.nth(_OTHER).click()
    page.fill(".choice-words", "")
    send.click()
    page.wait_for_selector("#sent")
    [(kind, subject, value)] = _asked(db_path, planning)
    assert (kind, subject) == ("send_back", "f6/plan")
    assert json.loads(value) == {"text": "", "comments": {"6": "Chose: Never"}}
    assert page.locator('.key-point[data-point="6"] .said p').inner_text() == "Chose: Never"
    assert _pressed(page) == ["false"] * 3  # the lead's pick isn't what the owner chose
    assert all(o.is_disabled() for o in options.all())


def test_a_choice_waits_in_the_tab_and_sends_what_the_owner_added(page, planning, db_path, serve):
    """The option and the words typed after it come back after a reload, as a comment does, and
    go in the same comment, beside one on another point."""
    _kinds_page(page, planning, db_path, serve, _WIDE)
    page.locator(".choice-option").nth(_OTHER).click()
    page.fill(".choice-words", "Not worth it.")
    page.click('.change-btn[data-point="1"]')
    page.fill('textarea.comment[data-point="1"]', "Say more.")
    page.reload()
    assert _pressed(page) == ["false", "false", "true"]
    assert page.locator(".choice-words").input_value() == "Not worth it."
    assert page.locator(".choice-words").is_visible()
    assert page.locator("#send-back").inner_text().lower() == "send back"
    assert page.locator("#approve-noted").is_visible()
    assert page.locator("#approve-noted").inner_text().lower() == "approve with 2 changes"
    page.click("#send-back")
    page.wait_for_selector("#sent")
    [(_, _, value)] = _asked(db_path, planning)
    assert json.loads(value)["comments"] == {"1": "Say more.", "6": "Chose: Never\nNot worth it."}


@pytest.mark.parametrize(
    "waited", ["Chose: Gone\nMy words.", "A comment.", 'Chose: Now, "here" <b>']
)
def test_a_choice_kept_from_an_earlier_draft_is_never_sent_unseen(
    page, planning, db_path, serve, waited
):
    """The tab kept a comment this draft's options don't hold (or its pick now): the pick is
    pressed, Approve shows and nothing waits; another point's comment still comes back."""
    _kinds_page(page, planning, db_path, serve, _WIDE)
    keep = (
        "(comments) => sessionStorage.setItem('softfield-comments',"
        " JSON.stringify({[location.pathname]: {latest: '', comments, note: ''}}))"
    )
    page.evaluate(keep, [["6", waited]])
    page.reload()
    assert _pressed(page) == ["false", "true", "false"]
    assert page.locator('textarea.comment[data-point="6"]').input_value() == ""
    assert page.locator("#approve-plan").is_visible()
    assert not page.locator("#send-back").is_visible()
    assert page.evaluate("() => sessionStorage.getItem('softfield-comments')") == "{}"

    page.evaluate(keep, [["1", "Say more."], ["6", waited]])
    page.reload()
    assert page.locator('textarea.comment[data-point="1"]').input_value() == "Say more."
    assert page.locator("#send-back").inner_text().lower() == "send back"
    assert page.locator("#approve-noted").is_visible()
    assert page.locator("#approve-noted").inner_text().lower() == "approve with 1 change"


def test_a_settled_proposal_never_shows_an_unsent_option_as_chosen(page, planning, db_path, serve):
    """Another option tapped and not sent, then the plan approved: the tab still keeps it, but
    the page shows the pick, which is what was approved, and no words box."""
    _kinds_page(page, planning, db_path, serve, _WIDE)
    page.locator(".choice-option").nth(_OTHER).click()
    page.fill(".choice-words", "Not worth it.")
    _finished(db_path, planning, "approve_plan", "f6", None, "approved: 2 tickets queued")
    page.reload()
    assert page.locator("#settled").is_visible()
    assert _pressed(page) == ["false", "true", "false"]
    assert not page.locator(".choice-words").is_visible()


def test_an_option_is_escaped(planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f6", _KINDS_PLAN))
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    options = html.split('class="choice-options"', 1)[1].split("</div>", 1)[0]
    assert '"here" <b>' not in options
    assert 'data-label="Now, &#34;here&#34; &lt;b&gt;"' in options


def test_redrawing_key_points_and_tapping_an_option_works(page, planning, db_path, serve):
    """The choice script works after #key-points is redrawn in place: the option is pressed
    and Send back shows."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _KINDS_PLAN))
    page.set_viewport_size(_WIDE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    kp = page.locator("#key-points")
    html = kp.evaluate("e => e.innerHTML")
    kp.evaluate("e => e.innerHTML = ''")
    page.wait_for_timeout(50)
    kp.evaluate(f"e => e.innerHTML = `{html}`")
    page.locator(".choice-option").nth(_OTHER).click()
    assert _pressed(page) == ["false", "false", "true"]
    assert page.locator("#send-back").is_visible()


def test_key_points_without_a_kind_show_as_before(planning, db_path, serve):
    """An older proposal: the same boxes in the lead's order, no key, heading, word or option."""
    old = {**_REVIEW_ADR, "key_points": _REVIEW_ADR["key_points"][::-1]}
    _write(db_path, lambda conn: _review(conn, planning, "f6", old))
    html = _review_page(serve(), "/planning/f6/proposals/adr-20")
    assert [line.split()[0] for line in _key_points(html)] == ["3", "2", "1"]
    for new in ("kinds-key", "kind-head", 'class="tags"', 'choice-option"'):
        assert new not in html, new
    assert "Every key point" not in html


def test_one_get_builds_one_desk(planning, db_path, serve, monkeypatch):
    """F324 D8: one GET of /planning/<card>/proposals/<id> builds one desk: the page passes its
    planning_count to render, so top_bar builds no second desk."""
    from factory_dashboard.planning import desk as desk_func

    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_ADR, _REVIEW_PLAN))
    desk_calls: list[int] = []

    def counting_desk(*args: Any, **kwargs: Any) -> Any:
        desk_calls.append(1)
        return desk_func(*args, **kwargs)

    monkeypatch.setattr("factory_dashboard.proposal.desk", counting_desk)
    monkeypatch.setattr("factory_dashboard.planning.desk", counting_desk)  # top_bar's

    assert serve().get("/planning/f6/proposals/adr-20").status_code == 200
    assert len(desk_calls) == 1


@pytest.mark.parametrize("result", [None, "queued for the lead"])
@pytest.mark.parametrize(
    ("text", "comments", "counts"),
    [
        ("Look at the limits.", {}, "a note"),
        ("", {"1": "Keep both.", "2": "Log it."}, "2 comments"),
        ("Look at the limits.", {"1": "Keep both.", "2": "Log it."}, "2 comments and a note"),
    ],
)
def test_a_plan_approved_with_a_note_never_says_sent_back(
    planning, db_path, serve, result, text, comments, counts
):
    """While the request waits and once the lead has it (F450 D6)."""
    _write(db_path, lambda conn: _points_and_plan(conn, planning))
    said = json.dumps({"text": text, "comments": comments, "approve": True})
    _finished(db_path, planning, "send_back", "f6/plan", said, result)
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    assert re.search(rf"Approved with {counts} \d\d:\d\d<", html)
    assert "The lead works it in, then the tickets are queued." in html
    assert "Sent back" not in html and ">sent back<" not in html
    assert html.count("Look at the limits.") == (1 if text else 0)
    assert html.count("Keep both.") == (1 if comments else 0)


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


def test_a_proposals_in_short_links_and_names_as_its_key_points_do(
    planning, db_path, serve, checkout
):
    """F207 D5 and F37 D3: a bare card number in the ``tldr`` is a link with its title; any
    markup in it shows as text."""
    _proposal_with_numbers(db_path, planning, checkout)
    plan = {**_REVIEW_PLAN, "tldr": f"{_NUMBERS_TEXT} <b>Risk</b>"}
    _write(db_path, lambda conn: _review(conn, planning, "f6", plan))
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    plate = html.split('<div class="in-short">', 1)[1].split("</div>", 1)[0]
    for named in (_F42_LINK, _F15_LINK, _F50_LINK, _TICKET_LINK, _SHORT_LINK, _ADR_NAMED):
        assert named in plate, named
    assert "&lt;b&gt;Risk&lt;/b&gt;" in plate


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


def test_a_refused_press_with_a_long_reason_wraps_at_390_px(page, planning, db_path, serve):
    """F448: at 390 px a long reason wraps and nothing is cut, and the buttons can still be
    reached: the page does not scroll sideways, the whole reason is drawn, and Approve plan is
    on the page."""
    why = "f6-01-a: referenced path does not exist: " + "a" * 200
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    _finished(db_path, planning, "approve_plan", "f6", None, why)
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f6/proposals/plan")
    plate = page.locator(".press-refused")
    assert plate.is_visible()
    assert plate.locator(".why").inner_text().endswith(why)
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]
    assert page.locator("#approve-plan").is_visible()
    assert layout_problems(page) == []
