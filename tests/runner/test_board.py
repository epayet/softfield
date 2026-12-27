"""What the owner's requests do to the board: the order sent whole, and a card in or out of
the fast lane."""

import json
from pathlib import Path

import pytest

from runner import board, card_docs, dispatch, metrics, pick, requests, switches
from runner.state import State
from runner.tasks import load_dir
from tests.runner.conftest import git
from tests.runner.test_requests import (
    BUG,
    NOW,
    ORDER,
    _apply,
    _ask,
    _board,
    _bug,
    _card,
    _changed,
    _db,
    _item,
    _items,
    _request,
    _stored_order,
    _ticket,
)

# --- `reserve` on a card: it may use Claude's reserve (F172 D2, D4) ----------------------------

MARKED = "f142-reserve"
MARKED_CARD = (
    "# Milestone F142: reserve\n\n> **State:** ready · **Priority:** 1 · **Area:** factory\n"
    "> Planted by the owner on 2026-10-22.\n\n## Notes\nSoon.\n"
)


def _marked_doc(repo: Path) -> str:
    return (repo / ".softfield" / "cards" / f"{MARKED}.md").read_text()


def _reserve_card(repo: Path, card: str = MARKED_CARD) -> str:
    """F142's card on main with two ready tickets, F9's with one; main's head."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / f"{MARKED}.md").write_text(card)
    (docs / "f9-other.md").write_text(card.replace("F142", "F9"))
    ready = repo / ".softfield" / "tasks" / "ready"
    ready.mkdir(parents=True, exist_ok=True)
    for task_id, key in (("f142-01-a", MARKED), ("f142-02-b", MARKED), ("f9-01-c", "f9-other")):
        text = _ticket(task_id).replace("milestone: f7", f"milestone: {key}")
        (ready / f"{task_id}.md").write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    return git(repo, "rev-parse", "HEAD")


def test_a_reserve_request_on_a_card_marks_its_header_and_commits_it(repo):
    head = _reserve_card(repo)
    asked = _ask(repo, "reserve", "f142", "on")
    assert _apply(repo) == ["reserve f142: F142 in the fast lane"]
    assert _request(repo, asked) == (NOW.isoformat(), "F142 in the fast lane")
    doc = _marked_doc(repo)
    assert doc == MARKED_CARD.replace("**Area:** factory", "**Area:** factory · **Fast lane:** yes")
    assert card_docs.card(MARKED, doc).reserve
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s").strip() == "F142 in the fast lane"
    assert git(repo, "show", "--name-only", "--format=", "HEAD").split() == [
        f".softfield/cards/{MARKED}.md"
    ]
    assert git(repo, "status", "--porcelain") == ""
    _ask(repo, "reserve", "f142", "off")
    assert _apply(repo) == ["reserve f142: F142 out of the fast lane"]
    assert _marked_doc(repo) == MARKED_CARD
    assert git(repo, "log", "-1", "--format=%s").strip() == ("F142 out of the fast lane")


def test_taking_a_card_out_of_the_lane_removes_the_old_mark_too(repo):
    old = MARKED_CARD.replace("**Area:** factory", "**Area:** factory · **Reserve:** yes")
    _reserve_card(repo, old)
    _ask(repo, "reserve", "f142", "off")
    assert _apply(repo) == ["reserve f142: F142 out of the fast lane"]
    assert _marked_doc(repo) == MARKED_CARD


@pytest.mark.parametrize("value", ["on", "off"])
def test_a_reserve_request_on_a_card_already_so_commits_nothing(repo, value):
    card = MARKED_CARD
    if value == "on":
        card = card.replace("**Area:** factory", "**Area:** factory · **Fast lane:** yes")
    head = _reserve_card(repo, card)
    _ask(repo, "reserve", "f142", value)
    said = "is in the fast lane" if value == "on" else "is not in the fast lane"
    assert _apply(repo) == [f"reserve f142: F142 {said} already"]
    assert git(repo, "rev-parse", "HEAD") == head
    assert _marked_doc(repo) == card


def test_a_planted_card_has_no_area_and_takes_the_fast_lane_mark_in_its_header(repo):
    """F133 D4: the header has no Area, so the mark goes after its State."""
    _ask(repo, "plant", None, json.dumps({"title": "Ducks", "area": "product"}))
    _apply(repo)
    [path] = (repo / ".softfield" / "cards").glob("*-ducks.md")
    doc = path.read_text()
    assert "**Area:**" not in doc
    path.write_text(doc.replace("**State:** idea", "**State:** ready"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "planned")
    _ask(repo, "reserve", path.stem.partition("-")[0], "on")
    _apply(repo)
    assert "\n> **State:** ready · **Fast lane:** yes · **Origin:** owner\n" in path.read_text()


def test_a_card_without_an_area_is_marked_after_its_state(repo):
    """A card carries no number any more (ADR 45): an old one left is passed over."""
    card = MARKED_CARD.replace(" · **Area:** factory", "")
    _reserve_card(repo, card)
    _ask(repo, "reserve", "f142", "on")
    _apply(repo)
    assert _marked_doc(repo) == card.replace("ready", "ready · **Fast lane:** yes", 1)


@pytest.mark.parametrize(
    ("card", "subject", "value", "error"),
    [
        (MARKED_CARD, "f143", "on", "F143 has no card in .softfield/cards/: not marked"),
        (
            MARKED_CARD.replace("ready", "idea"),
            "f142",
            "on",
            "F142 is idea: only a planted card goes in the fast lane",
        ),
        (
            MARKED_CARD.replace("ready", "done"),
            "f142",
            "on",
            "F142 is done: only a planted card goes in the fast lane",
        ),
        (MARKED_CARD, "f142", "yes", "a card's reserve is turned on or off, not 'yes'"),
        (
            MARKED_CARD,
            "../f142",
            "on",
            "a reserve request names week, five_hour or a card, not '../f142'",
        ),
        (MARKED_CARD, None, "on", "a reserve request names week, five_hour or a card, not None"),
    ],
)
def test_a_reserve_request_the_runner_cant_apply_to_a_card_is_refused(
    repo, card, subject, value, error
):
    head = _reserve_card(repo, card)
    asked = _ask(repo, "reserve", subject, value)
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


def test_marking_a_card_frees_its_tickets_parked_at_either_reserve(repo):
    """F172 D4: as a switch turned on does, for the card's tickets alone."""
    _reserve_card(repo)
    for kind, subject in (
        ("reserve", "f142-01-a"),
        ("five-hour", "f142-02-b"),
        ("reserve", "f9-01-c"),
        ("reserve", "week"),
    ):
        _item(repo, kind, subject)
    state = State(
        parked={
            "f142-01-a": {"kind": "reserve"},
            "f142-02-b": {"kind": "five-hour", "five_hour": True},
            "f9-01-c": {"kind": "reserve"},
        }
    )
    _ask(repo, "reserve", "f142", "on")
    _apply(repo, state)
    assert state.parked == {
        "f142-01-a": {"kind": "reserve", "retry": True},
        "f142-02-b": {"kind": "five-hour", "five_hour": True, "retry": True},
        "f9-01-c": {"kind": "reserve"},
    }
    resolved = {(kind, subject) for kind, subject, _, open_ in _items(repo) if not open_}
    assert resolved == {("reserve", "f142-01-a"), ("five-hour", "f142-02-b")}
    assert state.switches == {}


def test_a_card_reserve_waits_for_main_and_isnt_taken_by_a_wait(repo):
    _reserve_card(repo)
    asked = _ask(repo, "reserve", "f142", "on")
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        assert switches.take_switches(conn, project, State(), NOW) == []  # it commits
    finally:
        conn.close()
    git(repo, "checkout", "-q", "-b", "elsewhere")
    assert _apply(repo) == ["reserve f142: waits for the repo to be on main"]
    assert _request(repo, asked) == (None, None)


# --- `priority`: f6-18's request, gone with the number (ADR 45, F222 D8) ----------------------


def _pick_order(repo: Path) -> list[str]:
    """The ready tickets in the order `dispatch.plan` runs them, as the run builds them."""
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 400)
    tickets = pick._dispatch_tickets(repo, ready, set(), set(), {}, NOW)
    return [line.pick.subject for line in dispatch.plan([], tickets, dispatch.Windows(), NOW)]


@pytest.mark.parametrize(("subject", "value"), [("bug-01-a", "4"), ("f7", "0"), (None, None)])
def test_a_priority_request_still_waiting_is_refused_and_changes_nothing(repo, subject, value):
    """A request the dashboard sent before the number went: answered at once, on any branch,
    saying the board orders the work; no file and no commit."""
    _card(repo)
    _bug(repo, "ready", "bug-01-a")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a card and a bug")
    git(repo, "checkout", "-q", "-b", "elsewhere")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "priority", subject, value)
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), requests.NO_PRIORITY)
    assert "the board orders the work" in requests.NO_PRIORITY
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


# --- `reorder`: the board's whole order, sent once (F15 D3, D5, D10) ---------------------------


def _moved(repo: Path, cards: dict[str, object], bug: bool = False) -> str:
    """`_board`, then the project's move to its list (F222 D4): the list in the numbers' order,
    and the numbers gone from the files (D8); main's head."""
    _board(repo, cards, bug)
    board.move_to_list(repo)
    return git(repo, "rev-parse", "HEAD")


def _docs(repo: Path) -> dict[str, str]:
    return {p.name: p.read_text() for p in sorted((repo / ".softfield").rglob("*.md"))}


def test_a_reorder_writes_the_list_alone_in_one_commit_and_the_pick_follows(repo):
    head = _moved(repo, {"f7": 100, "f8": 100, "f9": 2})
    assert _pick_order(repo) == ["f9-01-a", "f7-01-a", "f8-01-a"]
    docs = _docs(repo)
    asked = _ask(repo, "reorder", None, '["f8", "f9", "f7"]')
    assert _apply(repo) == ["reorder: reordered: 3 cards changed place"]
    assert _request(repo, asked) == (NOW.isoformat(), "reordered: 3 cards changed place")
    assert _pick_order(repo) == ["f8-01-a", "f9-01-a", "f7-01-a"]
    # one commit by the runner, of the list alone: no card or ticket carries a number
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s").strip() == "the board's order"
    assert git(repo, "log", "-1", "--format=%an").strip() == "Test"  # the owner's (F312 D3)
    assert "Co-Authored-By" not in git(repo, "log", "-1", "--format=%B")
    assert _changed(repo) == [ORDER]
    assert (repo / ORDER).read_text() == "f8\nf9\nf7\n"  # F222 D1: the list, as sent
    assert _docs(repo) == docs
    assert _stored_order(repo) == ["f8", "f9", "f7"]  # the board's copy, at once
    assert git(repo, "status", "--porcelain") == ""
    assert _apply(repo) == []  # finished once


def test_a_reorder_to_the_order_the_cards_have_changes_nothing(repo):
    head = _moved(repo, {"f7": 100, "f8": 100, "f9": 2}, bug=True)
    asked = _ask(repo, "reorder", None, json.dumps(["f9", BUG, "f7", "f8"]))
    assert _apply(repo) == ["reorder: reordered: 0 cards changed place"]
    assert _request(repo, asked)[1] == "reordered: 0 cards changed place"
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain") == ""


def test_a_reorder_places_a_bug_ticket_and_a_cards_tickets_follow_the_card(repo):
    """F173: a feature ticket's own number, left from before, orders nothing."""
    _moved(repo, {"f7": 3, "f8": 5}, bug=True)
    own = repo / ".softfield" / "tasks" / "ready" / "f8-01-a.md"
    own.write_text(own.read_text().replace("depends_on", "priority: 0\ndepends_on"))
    git(repo, "commit", "-q", "-am", "its own priority")
    assert _pick_order(repo) == ["f7-01-a", "f8-01-a", BUG]
    _ask(repo, "reorder", None, json.dumps([BUG, "f8", "f7"]))
    assert _apply(repo) == ["reorder: reordered: 2 cards changed place"]  # F8 stays second
    assert _changed(repo) == [ORDER]
    assert "priority: 0" in own.read_text()  # not touched; its card's place orders it
    assert _pick_order(repo) == [BUG, "f8-01-a", "f7-01-a"]


def test_a_reorder_puts_an_unlisted_card_last_and_names_what_it_skipped(repo):
    _moved(repo, {"f7": 100, "f8": 100, "f9": 2, "f11": "done"})
    done = (repo / ".softfield" / "cards" / "f11-card.md").read_text()
    value = json.dumps(["f8", "f11", "general", "f13", "../x", "f7"])
    _ask(repo, "reorder", None, value)
    result = "reordered: 2 cards changed place, skipped F11, general, F13, ../x"
    assert _apply(repo) == [f"reorder: {result}"]
    assert _pick_order(repo) == ["f8-01-a", "f7-01-a", "f9-01-a"]
    assert (repo / ".softfield" / "cards" / "f11-card.md").read_text() == done
    assert _changed(repo) == [ORDER]
    assert (repo / ORDER).read_text() == "f8\nf7\nf9\n"  # open keys only
    assert git(repo, "status", "--porcelain") == ""


def test_a_reorder_needs_no_room_between_numbers(repo):
    _moved(repo, {"f7": 0, "f8": 0, "f9": 1})
    _ask(repo, "reorder", None, '["f9", "f8", "f7"]')
    assert _apply(repo) == ["reorder: reordered: 2 cards changed place"]
    assert _pick_order(repo) == ["f9-01-a", "f8-01-a", "f7-01-a"]


def test_a_reorder_skips_the_running_bug_ticket(repo):
    head = _moved(repo, {"f7": 3}, bug=True)
    _ask(repo, "reorder", None, json.dumps([BUG, "f7"]))
    lines = _apply(repo, State(in_flight={"ticket": BUG}))
    assert lines == [f"reorder: reordered: 0 cards changed place, skipped {BUG}"]
    assert git(repo, "rev-parse", "HEAD") == head
    assert (repo / ORDER).read_text() == f"f7\n{BUG}\n"  # the running one keeps its line


def test_a_later_reorder_replaces_an_earlier_one_still_open(repo):
    head = _moved(repo, {"f7": 100, "f8": 100, "f9": 2})
    first = _ask(repo, "reorder", None, '["f7", "f8", "f9"]')
    second = _ask(repo, "reorder", None, '["f8", "f9", "f7"]')
    assert _apply(repo) == [
        "reorder: replaced by a later order",
        "reorder: reordered: 3 cards changed place",
    ]
    assert _request(repo, first) == (NOW.isoformat(), "replaced by a later order")
    assert _request(repo, second)[1] == "reordered: 3 cards changed place"
    assert _pick_order(repo) == ["f8-01-a", "f9-01-a", "f7-01-a"]
    assert git(repo, "rev-parse", "HEAD~1") == head  # one commit, the later order's


_REORDER_VALUE = "a reorder is a JSON list of card keys and bug ticket ids, first in line first"


@pytest.mark.parametrize(
    ("value", "error"),
    [
        (None, _REORDER_VALUE),
        ("f8, f9", _REORDER_VALUE),
        ('{"f8": 1}', _REORDER_VALUE),
        ('"f8"', _REORDER_VALUE),
        ('["f8", 9]', _REORDER_VALUE),
        ('["f8", ["f9"]]', _REORDER_VALUE),
        ('["f8", "f9", "f8"]', "a reorder names each card once: f8 is there twice"),
    ],
)
def test_a_reorder_the_runner_cant_read_is_refused_and_main_is_unchanged(repo, value, error):
    head = _moved(repo, {"f7": 100, "f8": 100, "f9": 2})
    asked = _ask(repo, "reorder", None, value)
    assert _apply(repo) == [f"reorder: {error}"]
    assert _request(repo, asked) == (NOW.isoformat(), error)
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert (repo / ORDER).read_text() == "f9\nf7\nf8\n"


def test_a_reorder_waits_for_main(repo):
    _moved(repo, {"f7": 100, "f8": 100, "f9": 2})
    git(repo, "checkout", "-q", "-b", "elsewhere")
    asked = _ask(repo, "reorder", None, '["f8", "f9", "f7"]')
    assert _apply(repo) == ["reorder: waits for the repo to be on main"]
    assert _request(repo, asked) == (None, None)
    assert (repo / ORDER).read_text() == "f9\nf7\nf8\n"
