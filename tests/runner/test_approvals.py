"""The owner approves a plan, a replan or an ADR, and a card is merged into another."""

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from factory_dashboard.board import built_cards
from runner import (
    approvals,
    card_docs,
    dispatch,
    metrics,
    notify,
    planner,
    planner_job,
    prompts,
    requests,
    session,
    setup,
    threads,
)
from runner.gitops import Git, GitError
from runner.state import State
from runner.tasks import append_footer
from tests.runner.conftest import git
from tests.runner.test_requests import (
    BUG,
    CARD,
    DUPLICATE,
    KEPT,
    KEPT_PLANNED,
    MERGE,
    NOW,
    ORDER,
    _apply,
    _archived,
    _ask,
    _board,
    _card,
    _card_state,
    _changed,
    _db,
    _duplicates,
    _item,
    _items,
    _kept_gone,
    _later,
    _listed,
    _main_unchanged,
    _merged_with_summary,
    _message,
    _owner_said,
    _pauses,
    _plan,
    _projects_pause,
    _queued,
    _request,
    _stored_order,
    _thread,
    _ticket,
    _with,
    clashing_plan,
)

# --- `approve_plan`, `accept_adr`, `send_back`: the owner approves (ADR 20 items 6–7) -------

ADR = "# ADR 23: Parallel planners\n\n- **Status:** Proposed\n- **Date:** 2026-10-06\n"


def test_approving_a_plan_merges_its_drafts_queues_its_tickets_and_readies_the_card(repo):
    _card(repo)
    _plan(
        repo,
        {
            ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"),
            ".softfield/tasks/later/f7-02-b.md": _ticket("f7-02-b"),
            ".softfield/cards/f7-one-queue.md": CARD + "- The plan, drafted.\n",
            ".softfield/cards/f7-mockup/index.html": "<p>queue</p>\n",
        },
    )
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7-one-queue")
    result = "approved plan/f7: queued f7-01-a, f7-02-b; F7 goes last on the board"
    assert _apply(repo) == [f"approve_plan f7-one-queue: {result}"]
    assert _request(repo, asked) == (NOW.isoformat(), result)
    ready = sorted(p.name for p in (repo / ".softfield" / "tasks" / "ready").glob("*.md"))
    assert ready == ["f7-01-a.md", "f7-02-b.md"]
    later = sorted(p.name for p in (repo / ".softfield" / "tasks" / "later").glob("*.md"))
    assert later == ["f3-09-old.md"]  # set aside by the owner: not this plan's to queue
    doc = (repo / ".softfield" / "cards" / "f7-one-queue.md").read_text()
    assert card_docs.card("f7-one-queue", doc).state == "ready"
    assert "- The plan, drafted." in doc and "**Priority:**" not in doc
    assert (repo / ".softfield" / "cards" / "f7-mockup" / "index.html").is_file()
    # one commit on main, by the owner's request; the branch is gone, its drafts merged
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s").strip() == "F7 plan approved"
    assert git(repo, "log", "-1", "--format=%an").strip() == "Test"  # the owner's (F312 D3)
    assert "Co-Authored-By" not in git(repo, "log", "-1", "--format=%B")
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "branch", "--list", "plan/f7") == ""
    assert _apply(repo) == []  # finished once


def test_a_project_on_master_has_its_adr_accepted_and_its_plan_approved_there(on_master):
    """F121 D1: the drafts reach the project's main branch, whatever its name."""
    repo = on_master
    _card(repo)
    git(repo, "checkout", "-q", "-b", "plan/f7")
    for rel, text in {
        ".softfield/adr/23-parallel-planners.md": ADR,
        ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"),
    }.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "drafts")
    accepted = _ask(repo, "accept_adr", "f7", "23")
    _apply(repo)  # the repo is on the plan branch: it waits
    assert _request(repo, accepted)[0] is None
    assert requests._waits(repo, "accept_adr") == "waits for the repo to be on master"
    git(repo, "checkout", "-q", "master")
    _apply(repo)
    assert str(_request(repo, accepted)[1]).startswith("accepted .softfield/adr/23-")
    assert "ADR 23 accepted on master" in git(repo, "log", "-1", "--format=%s", "plan/f7")
    approved = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert str(_request(repo, approved)[1]).startswith("approved plan/f7: queued f7-01-a")
    assert "Accepted" in git(repo, "show", "master:.softfield/adr/23-parallel-planners.md")
    assert git(repo, "ls-tree", "--name-only", "master", ".softfield/tasks/ready/f7-01-a.md")
    assert git(repo, "branch", "--format=%(refname:short)").split() == ["master"]
    assert git(repo, "status", "--porcelain") == ""


def test_a_plan_that_clashes_with_master_says_so(on_master):
    repo = on_master
    _card(repo)
    card = repo / ".softfield" / "cards" / "f7-one-queue.md"
    git(repo, "checkout", "-q", "-b", "plan/f7")
    card.write_text(CARD.replace("one queue", "the plan's"))
    git(repo, "commit", "-qam", "drafts")
    git(repo, "checkout", "-q", "master")
    card.write_text(CARD.replace("one queue", "master's"))
    git(repo, "commit", "-qam", "renamed")
    said = "plan/f7 clashes with master: press Refresh against main on its page"
    assert approvals.plan_clash(repo, "f7") == said
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == said
    assert git(repo, "branch", "--show-current").strip() == "master"


@pytest.mark.parametrize("was", ["planning", "idea"])
def test_a_first_plans_approval_puts_its_card_last_in_the_one_commit(repo, was):
    _card(repo)
    if was != "planning":  # F222 D2: a seed approved straight from idea enters the line too
        card = repo / ".softfield" / "cards" / "f7-one-queue.md"
        card.write_text(CARD.replace("planning", was))
        git(repo, "add", ".softfield")
    _board(repo, {"f8": 100, "f9": 100}, bug=True)
    head = _listed(repo, "f9\nf8\n")  # f7 and the bug are not on it
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    result = "approved plan/f7: queued f7-01-a; F7 goes last on the board"
    assert _request(repo, asked) == (NOW.isoformat(), result)
    assert (repo / ORDER).read_text() == f"f9\nf8\n{BUG}\nf7\n"
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert ORDER in _changed(repo)
    assert ".softfield/tasks/ready/f7-01-a.md" in _changed(repo)
    assert git(repo, "status", "--porcelain") == ""
    assert _stored_order(repo) == ["f9", "f8", BUG, "f7"]


@pytest.mark.parametrize("how", ["second plan", "building", "no ticket"])
def test_an_approval_that_isnt_a_first_plan_with_tickets_moves_nothing(repo, how):
    _card(repo)
    _board(repo, {"f8": 100})
    card = repo / ".softfield" / "cards" / "f7-one-queue.md"
    doc = CARD
    if how in ("second plan", "building"):
        doc = CARD.replace("planning", "ready" if how == "second plan" else "building")
        card.write_text(doc)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "the card")
    _listed(repo, "f7\nf8\n")
    drafts = {".softfield/cards/f7-one-queue.md": doc + "- more.\n"}
    if how != "no ticket":
        drafts[".softfield/tasks/later/f7-01-a.md"] = _ticket("f7-01-a")
    _plan(repo, drafts)
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    _, result = _request(repo, asked)
    assert "goes last" not in str(result)
    assert (repo / ORDER).read_text() == "f7\nf8\n"
    assert ORDER not in _changed(repo)


def _doc(repo: Path) -> str:
    return (repo / ".softfield" / "cards" / "f7-one-queue.md").read_text()


FIRST_WORDS = "approved plan/f7: queued f7-01-a; F7 goes first on the board, in the fast lane"


def test_approving_first_puts_the_card_first_and_in_the_fast_lane_in_one_commit(repo):
    _card(repo)
    _board(repo, {"f8": 100, "f9": 100}, bug=True)
    head = _listed(repo, "f9\nf8\n")
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    asked = _ask(repo, "approve_plan", "f7", "first")
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), FIRST_WORDS)
    assert (repo / ORDER).read_text() == f"f7\nf9\nf8\n{BUG}\n"
    assert _stored_order(repo) == ["f7", "f9", "f8", BUG]
    card = card_docs.card("f7-one-queue", _doc(repo))
    assert card.state == "ready" and card.reserve
    assert _doc(repo).count("**Fast lane:** yes") == 1
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert {ORDER, ".softfield/cards/f7-one-queue.md"} <= set(_changed(repo))
    assert git(repo, "status", "--porcelain") == ""


def test_two_approvals_first_in_one_pick_leave_the_later_press_first(repo):
    """F224 Done when: Approve first on two cards, the later press stands first."""
    _card(repo)
    _board(repo, {"f8": 100, "f9": 100})
    _listed(repo, "f9\nf8\n")
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    later = _ticket("f8-02-b").replace("milestone: f7", "milestone: f8")
    _plan(repo, {".softfield/tasks/later/f8-02-b.md": later}, card="f8")
    _ask(repo, "approve_plan", "f7", "first")
    _ask(repo, "approve_plan", "f8", "first")
    _apply(repo)
    assert (repo / ORDER).read_text() == "f8\nf7\nf9\n"
    assert _stored_order(repo) == ["f8", "f7", "f9"]


def test_approving_first_on_a_card_already_in_the_lane_marks_it_once_and_moves_it(repo):
    _card(repo)
    card = repo / ".softfield" / "cards" / "f7-one-queue.md"
    card.write_text(CARD.replace("planning", "planning · **Fast lane:** yes"))
    _board(repo, {"f8": 100})
    _listed(repo, "f8\n")
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    _ask(repo, "approve_plan", "f7", "first")
    _apply(repo)
    assert _doc(repo).count("**Fast lane:** yes") == 1
    assert (repo / ORDER).read_text() == "f7\nf8\n"


def test_approving_first_on_a_replan_moves_the_card_first_and_keeps_the_rest(repo):
    _running(repo)
    _board(repo, {"f8": 100})
    _listed(repo, "f8\nf7\n")
    _plan(repo, {".softfield/tasks/ready/f7-01-a.md": LESS})
    state = _paused(repo)
    asked = _ask(repo, "approve_plan", "f7", "first")
    _apply(repo, state, LATER_ON)
    assert _request(repo, asked)[1] == (
        "approved plan/f7: queued nothing; changed f7-01-a;"
        " F7 goes first on the board, in the fast lane"
    )
    assert (repo / ORDER).read_text().splitlines()[0] == "f7"
    card = card_docs.card("f7-one-queue", _doc(repo))
    assert card.state == "building" and card.reserve
    assert state.owner_pause == NOW.isoformat()  # ADR 54 item 5: the approval keeps the pause


def test_approving_first_frees_the_cards_parked_tickets(repo):
    _card(repo)
    _board(repo, {"f8": 100})
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    state = State()
    state.parked["f7-01-a"] = {"kind": session.RESERVE_KIND}
    _ask(repo, "approve_plan", "f7", "first")
    _apply(repo, state)
    assert state.parked["f7-01-a"][session.RETRY] is True


def test_approving_first_with_no_ticket_in_ready_is_approved_as_plain(repo):
    _card(repo)
    _board(repo, {"f8": 100})
    _listed(repo, "f8\n")
    _plan(repo, {".softfield/cards/f7-one-queue.md": CARD + "- more.\n"})
    asked = _ask(repo, "approve_plan", "f7", "first")
    _apply(repo)
    result = str(_request(repo, asked)[1])
    assert result.startswith("approved") and "nothing goes first" in result
    assert "goes first on the board" not in result
    assert "Fast lane" not in _doc(repo)
    assert (repo / ORDER).read_text() == "f8\n"


def test_an_approval_with_another_value_is_refused_before_anything_changes(repo):
    _card(repo)
    _board(repo, {"f8": 100})
    head = _listed(repo, "f8\n")
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    asked = _ask(repo, "approve_plan", "f7", "last")
    _apply(repo)
    assert _request(repo, asked)[1] == "an approval is plain or first, not 'last'"
    assert git(repo, "rev-parse", "HEAD") == head
    assert (repo / ORDER).read_text() == "f8\n"
    assert git(repo, "branch", "--list", "plan/f7").strip() == "plan/f7"


def test_a_refused_first_approval_leaves_the_list_and_the_card_as_they_were(repo):
    _card(repo)
    _board(repo, {"f8": 100})
    head = _listed(repo, "f8\n")
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"), "runner/loop.py": "x\n"})
    asked = _ask(repo, "approve_plan", "f7", "first")
    _apply(repo)
    assert "not approved" in str(_request(repo, asked)[1])
    assert git(repo, "rev-parse", "HEAD") == head
    assert (repo / ORDER).read_text() == "f8\n"
    assert "Fast lane" not in _doc(repo)
    assert git(repo, "status", "--porcelain") == ""


def _open_planning(repo: Path) -> list[str]:
    conn = metrics.open_db(_db(repo))
    try:
        rows = metrics.open_owner_items(conn, metrics.upsert_project(conn, repo.name))
        return [str(r["text"]) for r in rows if r["kind"] == planner.PLANNING]
    finally:
        conn.close()


def test_a_build_approval_approves_as_plain_and_says_so_on_the_thread(repo, monkeypatch):
    """ADR 57 items 1 and 4, F321 D4: the runner's own approval, nothing on the desk."""
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(notify, "to_owner", lambda *a: sent.append(a))
    _card(repo)
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    asked = _ask(repo, "approve_plan", "f7", "build")
    _apply(repo)
    result = "approved plan/f7: queued f7-01-a; F7 goes last on the board"
    assert _request(repo, asked) == (NOW.isoformat(), result)
    assert (repo / ".softfield" / "tasks" / "ready" / "f7-01-a.md").is_file()
    assert "Fast lane" not in _doc(repo)
    runners = [m["text"] for m in _thread(repo, "f7") if m["author"] == planner.RUNNER]
    assert runners[-1] == "Approved on its own: you planted it to build"
    assert sent == []  # F470 D1
    assert _open_planning(repo) == []


def test_a_refused_build_approval_leaves_main_and_puts_why_on_the_desk(repo, monkeypatch):
    """F321 D4: a ticket failing pre-flight holds the plan for the owner's Approve."""
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(notify, "to_owner", lambda *a: sent.append(a))
    _card(repo)
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a", "Fix `conftest.py`.")})
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7", "build")
    _apply(repo)
    refused = "not approved: f7-01-a: referenced path does not exist: conftest.py"
    assert _request(repo, asked)[1] == refused
    _main_unchanged(repo, head)
    assert git(repo, "branch", "--list", "plan/f7").strip() == "plan/f7"
    assert _open_planning(repo) == [
        f"The lead planned F7 · held for you: approving it on its own didn't go through: {refused}"
    ]
    assert sent == [(repo.name, "The lead answered you", "/planning/f7")]  # F470 D2
    assert [m for m in _thread(repo, "f7") if m["author"] == planner.RUNNER] == []


def test_a_build_approval_git_fails_on_waits_on_the_desk_and_tells_the_phone(repo, monkeypatch):
    """F470's review: with no notification for an approval, a failure must not be silent."""
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(notify, "to_owner", lambda *a: sent.append(a))
    _card(repo)
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    head = git(repo, "rev-parse", "HEAD")

    def no_commit(*_: object) -> None:
        raise GitError("no commit today")

    monkeypatch.setattr(Git, "commit_all", no_commit)
    asked = _ask(repo, "approve_plan", "f7", "build")
    _apply(repo)
    assert _request(repo, asked)[1] == "GitError: no commit today"
    _main_unchanged(repo, head)
    [item] = _open_planning(repo)
    assert item.endswith("didn't go through: GitError: no commit today")
    assert sent == [(repo.name, "The lead answered you", "/planning/f7")]


def test_a_build_approval_with_no_plan_branch_puts_why_on_the_desk(repo):
    _card(repo)
    asked = _ask(repo, "approve_plan", "f7", "build")
    _apply(repo)
    assert _request(repo, asked)[1] == "there is no plan/f7 to approve"
    assert _open_planning(repo) == [
        "The lead planned F7 · held for you: approving it on its own didn't go through:"
        " there is no plan/f7 to approve"
    ]


def test_a_build_first_approval_goes_first_in_the_lane_and_says_so_on_the_thread(repo, monkeypatch):
    """ADR 62 item 1, F380 D4: F224's Approve first, run on its own."""
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(notify, "to_owner", lambda *a: sent.append(a))
    _card(repo)
    _board(repo, {"f8": 100, "f9": 100})
    _listed(repo, "f9\nf8\n")
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    asked = _ask(repo, "approve_plan", "f7", "build-first")
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), FIRST_WORDS)
    assert (repo / ORDER).read_text() == "f7\nf9\nf8\n"
    assert _doc(repo).count("**Fast lane:** yes") == 1
    runners = [m["text"] for m in _thread(repo, "f7") if m["author"] == planner.RUNNER]
    assert runners[-1] == "Approved on its own: you planted it to build; in the fast lane"
    assert runners[-1].startswith(approvals.BUILT)
    assert sent == []  # F470 D1
    assert _open_planning(repo) == []
    assert git(repo, "status", "--porcelain") == ""


def test_a_refused_build_first_approval_says_on_the_desk_approve_first_puts_it_there(
    repo, monkeypatch
):
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(notify, "to_owner", lambda *a: sent.append(a))
    _card(repo)
    asked = _ask(repo, "approve_plan", "f7", "build-first")
    _apply(repo)
    assert _request(repo, asked)[1] == "there is no plan/f7 to approve"
    assert _open_planning(repo) == [
        "The lead planned F7 · held for you: approving it on its own didn't go through:"
        " there is no plan/f7 to approve."
        " You planted it for the fast lane: Approve first puts it there."
    ]
    assert sent == [(repo.name, "The lead answered you", "/planning/f7")]


def test_an_approval_with_a_note_approves_as_plain_and_says_so_on_the_thread(repo, monkeypatch):
    """ADR 67 items 1 and 6, F450 D4: the card last, nothing on the desk, not marked built."""
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(notify, "to_owner", lambda *a: sent.append(a))
    _card(repo)
    _board(repo, {"f8": 100, "f9": 100})
    _listed(repo, "f9\nf8\n")
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    asked = _ask(repo, "approve_plan", "f7", "with-note")
    _apply(repo)
    result = "approved plan/f7: queued f7-01-a; F7 goes last on the board"
    assert _request(repo, asked) == (NOW.isoformat(), result)
    assert (repo / ".softfield" / "tasks" / "ready" / "f7-01-a.md").is_file()
    assert (repo / ORDER).read_text() == "f9\nf8\nf7\n"
    assert "Fast lane" not in _doc(repo)
    runners = [m["text"] for m in _thread(repo, "f7") if m["author"] == planner.RUNNER]
    assert runners == ["Approved with your note"] == [approvals.NOTED]
    conn = metrics.open_db(_db(repo))
    try:
        assert built_cards(conn, repo.name) == set()  # never "planted to build"
    finally:
        conn.close()
    assert sent == [(repo.name, "The plan you approved with a note is queued", "/planning/f7")]
    assert _open_planning(repo) == []
    assert git(repo, "status", "--porcelain") == ""


def test_a_refused_approval_with_a_note_leaves_main_and_puts_why_on_the_desk(repo, monkeypatch):
    """ADR 67 item 2: every check of an approval holds."""
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(notify, "to_owner", lambda *a: sent.append(a))
    _card(repo)
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a", "Fix `conftest.py`.")})
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7", "with-note")
    _apply(repo)
    refused = "not approved: f7-01-a: referenced path does not exist: conftest.py"
    assert _request(repo, asked)[1] == refused
    _main_unchanged(repo, head)
    assert git(repo, "branch", "--list", "plan/f7").strip() == "plan/f7"
    [text] = _open_planning(repo)
    assert text.startswith(planner.NOTE_ITEM)
    assert text == (
        "The lead worked your note into F7 · held for you: approving it didn't go through:"
        f" {refused}"
    )
    assert [m for m in _thread(repo, "f7") if m["author"] == planner.RUNNER] == []
    assert sent == [(repo.name, "The lead answered you", "/planning/f7")]  # F470 D2


@pytest.mark.parametrize(
    ("stray", "text", "why"),
    [
        ("runner/loop.py", "x = 1\n", "outside docs/"),
        (".softfield/adr/23-parallel-planners.md", ADR, "relies on ADR 23, still Proposed"),
        (
            ".softfield/adr/23-parallel-planners.md",
            ADR.replace("Proposed", "Accepted"),
            "which only the owner sets",
        ),
    ],
)
def test_an_approval_with_a_note_lets_through_nothing_a_plain_one_refuses(
    repo, monkeypatch, stray, text, why
):
    """ADR 67: code, an ADR still Proposed, or one the lead accepted itself never reach main."""
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(notify, "to_owner", lambda *a: sent.append(a))
    _card(repo)
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"), stray: text})
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7", "with-note")
    _apply(repo)
    result = str(_request(repo, asked)[1])
    assert why in result and "not approved" in result
    _main_unchanged(repo, head)
    [item] = _open_planning(repo)
    assert item.startswith(planner.NOTE_ITEM) and why in item
    assert sent == [(repo.name, "The lead answered you", "/planning/f7")]


def test_a_refused_approval_leaves_the_list_as_it_was(repo):
    _card(repo)
    _board(repo, {"f8": 100})
    head = _listed(repo, "f8\n")
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"), "runner/loop.py": "x\n"})
    _apply_after = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert "not approved" in str(_request(repo, _apply_after)[1])
    assert git(repo, "rev-parse", "HEAD") == head
    assert (repo / ORDER).read_text() == "f8\n"
    assert git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize(
    "stray", ["runner/loop.py", ".softfield/tasks/done/f7-09-sneak.md", "AGENTS.md"]
)
def test_a_plan_touching_anything_but_drafts_is_refused_and_main_is_unchanged(repo, stray):
    _card(repo)
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"), stray: "x = 1\n"})
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7")
    [line] = _apply(repo)
    _, result = _request(repo, asked)
    assert line == f"approve_plan f7: {result}"
    assert result == (
        f"plan/f7 changes {stray}, outside docs/, .softfield/cards/, .softfield/adr/"
        " and .softfield/tasks/later/: not approved"
    )
    _main_unchanged(repo, head)
    assert not (repo / ".softfield" / "tasks" / "later" / "f7-01-a.md").exists()
    assert git(repo, "branch", "--list", "plan/f7").strip() == "plan/f7"  # kept, to fix


ACCEPTED = ADR.replace("Proposed", "Accepted (by the owner, 2026-10-06)")


@pytest.mark.parametrize(
    ("on_main", "drafted", "gone"),
    [
        ({}, {".softfield/adr/23-parallel-planners.md": ACCEPTED}, ()),  # a new ADR, accepted
        (
            {".softfield/adr/23-parallel-planners.md": ADR},
            {".softfield/adr/23-parallel-planners.md": ACCEPTED},
            (),
        ),  # a Proposed one accepted
        (
            {".softfield/adr/23-parallel-planners.md": ACCEPTED},
            {".softfield/adr/23-parallel-planners.md": ACCEPTED.replace("Accepted", "Superseded")},
            (),
        ),
        (
            {".softfield/adr/23-parallel-planners.md": ACCEPTED},
            {},
            (".softfield/adr/23-parallel-planners.md",),
        ),
        (
            {},
            {
                ".softfield/cards/f7-one-queue.md": CARD.replace(
                    "> **State:** planning", "> **State:** done"
                )
            },
            (),
        ),  # signed off
    ],
)
def test_a_plan_setting_what_only_the_owner_sets_is_refused(
    repo: Path, on_main: dict[str, str], drafted: dict[str, str], gone: tuple[str, ...]
) -> None:
    """An ADR's status changes only at accept_adr, and a card is done only at its sign-off."""
    _card(repo)
    for rel, text in on_main.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "on main")
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"), **drafted}, gone=gone)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    [path] = [*drafted, *gone]
    assert _request(repo, asked)[1] == (
        f"plan/f7 changes {path}, which only the owner sets (accept_adr, signoff): not approved"
    )
    _main_unchanged(repo, head)
    assert git(repo, "branch", "--list", "plan/f7").strip() == "plan/f7"


def test_a_plan_editing_an_adr_but_not_its_status_is_approved(repo):
    _card(repo)
    (repo / ".softfield" / "adr").mkdir()
    (repo / ".softfield" / "adr" / "23-parallel-planners.md").write_text(ACCEPTED)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "adr")
    _plan(repo, {".softfield/adr/23-parallel-planners.md": ACCEPTED + "\nAs built: one planner.\n"})
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved plan/f7: queued nothing"


def test_a_plan_of_docs_alone_leaves_a_card_with_no_ticket_as_it_was(repo):
    _card(repo)
    _plan(repo, {".softfield/cards/f7-mockup/index.html": "<p>queue</p>\n"})
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved plan/f7: queued nothing"
    assert (repo / ".softfield" / "cards" / "f7-mockup" / "index.html").is_file()
    assert "**State:** planning" in (repo / ".softfield" / "cards" / "f7-one-queue.md").read_text()


def test_a_plan_of_docs_alone_readies_a_card_that_already_has_a_ticket(repo):
    _card(repo)
    _later(repo, "f7-01-a")
    _plan(repo, {".softfield/cards/f7-mockup/index.html": "<p>queue</p>\n"})
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved plan/f7: queued nothing; F7 goes last on the board"
    assert "**State:** ready" in (repo / ".softfield" / "cards" / "f7-one-queue.md").read_text()


def test_a_plan_with_a_symlink_is_refused(repo):
    """A link in docs/ would let a later edit reach outside the drafts."""
    _card(repo)
    git(repo, "checkout", "-q", "-b", "plan/f7", "main")
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "link.md").symlink_to("../runner/loop.py")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "drafts")
    git(repo, "checkout", "-q", "main")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert (
        _request(repo, asked)[1] == "plan/f7 changes docs/link.md, not a plain file: not approved"
    )
    _main_unchanged(repo, head)


def test_a_plan_that_clashes_with_main_is_refused_and_main_is_unchanged(repo):
    _card(repo)
    _plan(
        repo,
        {
            ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"),
            ".softfield/cards/f7-one-queue.md": CARD.replace("one queue", "two queues"),
        },
    )
    (repo / ".softfield" / "cards" / "f7-one-queue.md").write_text(CARD.replace("one", "a"))
    git(repo, "commit", "-q", "-am", "the owner's edit")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == CLASHES
    _main_unchanged(repo, head)
    assert not (repo / ".softfield" / "tasks" / "later" / "f7-01-a.md").exists()
    assert not Path(repo, git(repo, "rev-parse", "--git-path", "SQUASH_MSG").strip()).exists()


CLASHES = "plan/f7 clashes with main: press Refresh against main on its page"


def _planner_job_starts(repo: Path) -> list[str]:
    """``planner_job._plan_branch``, as a planner job on F7 starts; its session report's notes."""
    report = SimpleNamespace(notes=[])
    planner_job._plan_branch(
        cast(session.Session, SimpleNamespace(git=Git(repo), report=report)), "plan/f7"
    )
    git(repo, "checkout", "-q", "main")
    return list(report.notes)


def test_a_clashing_plan_is_refused_before_its_files_are_listed(repo):
    """Its diff falls back to everything since it left main: thousands of files on F133."""
    clashing_plan(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == CLASHES
    assert git(repo, "rev-parse", "HEAD") == head
    assert approvals.plan_clash(repo, "f7") == CLASHES


def test_a_clashing_plan_its_planner_job_rebuilt_is_approved(repo):
    clashing_plan(repo)
    assert "rebuilt" in " ".join(_planner_job_starts(repo))
    assert approvals.plan_clash(repo, "f7") is None
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved plan/f7: queued f7-01-a; F7 goes last on the board"
    assert (repo / ".softfield" / "tasks" / "ready" / "f7-01-a.md").is_file()
    card = (repo / ".softfield" / "cards" / "f7-one-queue.md").read_text()
    assert "one queue, kept" in card and "- The plan, drafted." in card
    assert git(repo, "ls-files", ".factory") == ""  # nothing at the old folder's paths


def test_a_note_main_merged_into_the_card_while_its_plan_was_drafted_is_kept_and_approved(repo):
    """2026-11-09: F237's note was merged into F235's card on main while F235's plan added its
    sections at the same place, the doc's end, and every Approve was refused as a clash (F210,
    F211 and F231 too). Both are kept, main's note first, and the plan is approved."""
    _card(repo)
    doc = repo / ".softfield" / "cards" / "f7-one-queue.md"
    _plan(
        repo,
        {
            ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"),
            ".softfield/cards/f7-one-queue.md": CARD + "\n## Decisions\n- D1 one queue.\n",
        },
    )
    doc.write_text(CARD + "\n### From F9: two queues (merged by the lead)\nWhy two?\n")
    git(repo, "commit", "-q", "-am", "F9 merged into F7 by the lead")
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved plan/f7: queued f7-01-a; F7 goes last on the board"
    text = doc.read_text()
    assert "<<<<<<<" not in text and "|||||||" not in text and ">>>>>>>" not in text
    assert text.index("Why two?") < text.index("- D1 one queue.")
    assert card_docs.card("f7-one-queue", text).state == "ready"
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "branch", "--list", "plan/f7") == ""


def test_a_card_line_both_sides_changed_still_clashes_and_leaves_the_branch_as_it_was(repo):
    _card(repo)
    doc = repo / ".softfield" / "cards" / "f7-one-queue.md"
    _plan(repo, {".softfield/cards/f7-one-queue.md": CARD.replace("one queue", "two queues")})
    tip = git(repo, "rev-parse", "plan/f7")
    doc.write_text(CARD.replace("one queue", "a queue") + "\nA note.\n")
    git(repo, "commit", "-q", "-am", "the owner's edit")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == CLASHES
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "rev-parse", "plan/f7") == tip
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""


def test_both_added_keeps_each_sides_added_lines_ours_first():
    text = "a\n<<<<<<< ours\nnote\n||||||| base\n=======\nplan\n>>>>>>> theirs\nb\n"
    assert approvals.both_added(text) == "a\nnote\nplan\nb\n"


def test_both_added_refuses_a_conflict_on_a_line_the_base_held():
    text = "<<<<<<< ours\na queue\n||||||| base\none queue\n=======\ntwo queues\n>>>>>>> theirs\n"
    assert approvals.both_added(text) is None


def test_both_added_refuses_an_unfinished_conflict():
    assert approvals.both_added("<<<<<<< ours\nnote\n||||||| base\n=======\nplan\n") is None


def test_both_added_puts_theirs_first_when_asked():
    text = "<<<<<<< plan\nplan\n||||||| base\n=======\nnote\n>>>>>>> main\n"
    assert approvals.both_added(text, theirs_first=True) == "note\nplan\n"


def test_a_ticket_with_a_bare_path_refuses_the_approval_with_the_problem_named(repo):
    _card(repo)
    _plan(
        repo,
        {
            ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a", "Fix `conftest.py`."),
            ".softfield/tasks/later/f7-02-b.md": _ticket("f7-02-b"),
            ".softfield/tasks/later/f7-03-c.md": "no frontmatter\n",
        },
    )
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == (
        "not approved: f7-01-a: referenced path does not exist: conftest.py;"
        " f7-03-c: task file must start with YAML frontmatter (---)"
    )
    _main_unchanged(repo, head)
    assert not (repo / ".softfield" / "tasks" / "later" / "f7-02-b.md").exists()  # nothing merged
    assert git(repo, "branch", "--list", "plan/f7").strip() == "plan/f7"


def test_accept_adr_merges_the_draft_and_the_plan_waits_for_it(repo):
    _card(repo)
    relies = "Build on `.softfield/adr/23-parallel-planners.md`."
    _plan(
        repo,
        {
            ".softfield/adr/23-parallel-planners.md": ADR,
            ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a", relies),
        },
    )
    head = git(repo, "rev-parse", "HEAD")
    first = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, first)[1] == (
        "not approved: f7-01-a: relies on ADR 23, still Proposed: accept it first"
    )
    _main_unchanged(repo, head)

    accepted = _ask(repo, "accept_adr", "f7", "23")
    assert _apply(repo) == ["accept_adr f7: accepted .softfield/adr/23-parallel-planners.md"]
    assert _request(repo, accepted)[1] == "accepted .softfield/adr/23-parallel-planners.md"
    adr = repo / ".softfield" / "adr" / "23-parallel-planners.md"
    assert "- **Status:** Accepted (by the owner, 2026-10-01)\n" in adr.read_text()
    assert git(repo, "log", "-1", "--format=%s").strip() == "ADR 23 accepted"
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert not (repo / ".softfield" / "tasks" / "later" / "f7-01-a.md").exists()  # the ADR alone
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""

    second = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert (
        _request(repo, second)[1] == "approved plan/f7: queued f7-01-a; F7 goes last on the board"
    )
    assert (repo / ".softfield" / "tasks" / "ready" / "f7-01-a.md").is_file()
    assert "Accepted (by the owner, 2026-10-01)" in adr.read_text()


def test_a_plan_whose_adr_is_still_proposed_is_refused_and_main_is_unchanged(repo):
    _card(repo)
    _plan(repo, {".softfield/adr/23-parallel-planners.md": ADR})
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert (
        _request(repo, asked)[1]
        == "not approved: relies on ADR 23, still Proposed: accept it first"
    )
    _main_unchanged(repo, head)
    assert git(repo, "branch", "--list", "plan/f7").strip() == "plan/f7"


def test_a_plan_may_edit_an_adr_main_already_holds_as_proposed(repo):
    """F51 D3 holds for an ADR the branch drafted, not one on main the owner reviews later."""
    _card(repo)
    adr = repo / ".softfield" / "adr" / "23-parallel-planners.md"
    adr.parent.mkdir(parents=True)
    adr.write_text(ADR)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "ADR 23, for later")
    _plan(repo, {str(adr.relative_to(repo)): ADR + "\nA note from F7's plan.\n"})
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved plan/f7: queued nothing"
    assert "A note from F7's plan." in adr.read_text()


def test_accept_then_approve_in_one_pick_accepts_the_adr_and_merges_the_plan(repo):
    _card(repo)
    relies = "Build on `.softfield/adr/23-parallel-planners.md`."
    _plan(
        repo,
        {
            ".softfield/adr/23-parallel-planners.md": ADR,
            ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a", relies),
        },
    )
    accepted = _ask(repo, "accept_adr", "f7", "23")
    approved = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, accepted)[1] == "accepted .softfield/adr/23-parallel-planners.md"
    assert (
        _request(repo, approved)[1] == "approved plan/f7: queued f7-01-a; F7 goes last on the board"
    )
    adr = repo / ".softfield" / "adr" / "23-parallel-planners.md"
    assert "Accepted (by the owner, 2026-10-01)" in adr.read_text()
    assert (repo / ".softfield" / "tasks" / "ready" / "f7-01-a.md").is_file()


def test_accept_adr_resolves_the_owner_items_that_ask_about_it(repo):
    _card(repo)
    _plan(repo, {".softfield/adr/23-parallel-planners.md": ADR})
    _item(repo, "adr", ".softfield/adr/23-parallel-planners.md")
    _ask(repo, "accept_adr", "f7", "23")
    _apply(repo)
    assert _items(repo)[0][3] is False


def _main_adr(repo, name: str, text: str = ADR) -> None:
    (repo / ".softfield" / "adr").mkdir(exist_ok=True)
    (repo / ".softfield" / "adr" / name).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", name)


def test_accept_adr_takes_the_branchs_own_draft_when_main_has_that_number(repo):
    """2026-11-02: F85's Accept of its ADR 39 marked another ADR 39, first in name order."""
    _card(repo)
    _plan(
        repo,
        {
            ".softfield/adr/23-parallel-planners.md": ADR,
            ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a", "Builds on ADR 23."),
        },
    )
    _main_adr(repo, "23-another.md")
    asked = _ask(repo, "accept_adr", "f7", "23")
    _apply(repo)
    result = _request(repo, asked)[1]
    assert result == (
        "accepted .softfield/adr/24-parallel-planners.md (number 23 was taken, so it is ADR 24)"
    )
    adr = repo / ".softfield" / "adr"
    assert "Proposed" in (adr / "23-another.md").read_text()
    assert not (adr / "23-parallel-planners.md").exists()
    moved = (adr / "24-parallel-planners.md").read_text()
    assert moved.startswith("# ADR 24:") and "Accepted (by the owner" in moved

    git(repo, "checkout", "-q", "plan/f7")
    assert "ADR 24" in (repo / ".softfield" / "tasks" / "later" / "f7-01-a.md").read_text()
    assert not (adr / "23-parallel-planners.md").exists()
    git(repo, "checkout", "-q", "main")
    second = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert (
        _request(repo, second)[1] == "approved plan/f7: queued f7-01-a; F7 goes last on the board"
    )


def test_accepting_an_adr_on_a_card_with_no_tickets_asks_its_lead_for_the_plan(repo):
    _card(repo)
    _plan(repo, {".softfield/adr/23-parallel-planners.md": ADR})
    _ask(repo, "accept_adr", "f7", "23")
    _apply(repo)
    conn = metrics.open_db(_db(repo))
    try:
        thread = conn.execute("SELECT id FROM planner_threads WHERE card = 'f7'").fetchone()
        said = [m["text"] for m in metrics.planner_messages(conn, thread["id"])]
        queued = conn.execute(
            "SELECT COUNT(*) FROM work_queue WHERE kind = 'planner' AND subject LIKE 'f7%'"
        ).fetchone()[0]
    finally:
        conn.close()
    assert any("ADR 23 is accepted" in text and "no tickets" in text for text in said)
    assert queued == 1


def test_accepting_an_adr_on_a_card_with_tickets_asks_nothing(repo):
    _card(repo)
    _plan(
        repo,
        {
            ".softfield/adr/23-parallel-planners.md": ADR,
            ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"),
        },
    )
    _ask(repo, "accept_adr", "f7", "23")
    _apply(repo)
    conn = metrics.open_db(_db(repo))
    try:
        found = conn.execute("SELECT id FROM planner_threads WHERE card = 'f7'").fetchone()
    finally:
        conn.close()
    assert found is None


def test_accept_adr_of_an_adr_already_on_main_accepts_it(repo):
    _card(repo)
    (repo / ".softfield" / "adr").mkdir()
    (repo / ".softfield" / "adr" / "23-parallel-planners.md").write_text(ADR)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "adr")
    asked = _ask(repo, "accept_adr", "f7", "23")
    _apply(repo)
    assert _request(repo, asked)[1] == "accepted .softfield/adr/23-parallel-planners.md"


ADR_00 = "# ADR 00: Initial decisions\n\n- **Status:** Proposed\n- **Date:** 2026-10-01\n"
M1 = "# Milestone M1: First version of bird log\n\n- **State:** idea\n- **Area:** product\n"


def _being_set_up(repo: Path, monkeypatch, failing: list[str]) -> list[str]:
    """A project from the Projects page with ADR 00 on main, still paused setting up; `create`'s
    checks stubbed (they run `check-all` in its folder), failing on ``failing``'s words, which
    the test changes between approvals. Returns that list."""
    (repo / ".softfield" / "cards").mkdir(exist_ok=True)
    (repo / ".softfield" / "cards" / "m1-first-version.md").write_text(M1)
    _main_adr(repo, "00-initial.md", ADR_00)
    _ask(repo, "plan_message", "m1", _message("Use SQLite."))
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    _apply(repo)  # the thread has begun

    def doctor(folder, db, **_):
        assert folder == repo
        return [setup.Finding(True, "ADR 00 accepted")] + [
            setup.Finding(False, what) for what in failing
        ]

    monkeypatch.setattr(setup, "doctor", doctor)
    return failing


def test_approving_adr_00_of_a_project_being_set_up_adds_it_once_its_checks_pass(repo, monkeypatch):
    """F122 D4, ADR 48 item 6: `create`'s checks pass, so the project is unpaused, its cards on
    its board, and "Plan this card." goes to M1 though its thread has begun."""
    _being_set_up(repo, monkeypatch, [])
    asked = _ask(repo, "accept_adr", "m1", "0")
    _apply(repo)
    said = f"{repo.name} is in the factory; the lead is asked to plan its first card"
    assert _request(repo, asked)[1] == f"accepted .softfield/adr/00-initial.md; {said}"
    assert _projects_pause(repo) is None
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        cards = conn.execute("SELECT key FROM milestones WHERE project_id = ?", (project,))
        assert [row["key"] for row in cards] == ["m1-first-version"]
    finally:
        conn.close()
    _apply(repo)  # the runner's next round takes the message
    planners = [(k, s) for k, s, _, _ in _queued(repo) if k == planner.PLANNER]
    assert len(planners) == 1 and str(planners[0][1]).startswith("m1#")
    # only the setup the owner's "Use SQLite." queued before the approval
    assert len([k for k, *_ in _queued(repo) if k == dispatch.SETUP]) == 1


def test_approving_adr_00_from_b1s_thread_asks_for_b1s_plan(repo, monkeypatch):
    """F133 D3: the first card is in the project's series."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[project]\nseries = "b"\n\n' + toml.read_text())
    (repo / ".softfield" / "cards").mkdir()
    (repo / ".softfield" / "cards" / "b1-first-version.md").write_text(M1.replace("M1", "B1"))
    _main_adr(repo, "00-initial.md", ADR_00)
    conn = metrics.open_db(_db(repo))
    try:
        metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    monkeypatch.setattr(setup, "doctor", lambda *a, **k: [])
    _ask(repo, "accept_adr", "b1", "0")
    _apply(repo)
    assert _projects_pause(repo) is None
    _apply(repo)  # the runner's next round takes the message
    planners = [str(s) for k, s, _, _ in _queued(repo) if k == planner.PLANNER]
    assert len(planners) == 1 and planners[0].startswith("b1#")


def test_a_failed_check_after_adr_00_accepted_off_a_card_is_said_on_the_first_card(
    repo, monkeypatch
):
    """F133 D3: accepted from the general thread, the failure goes to B1, not M1."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[project]\nseries = "b"\n\n' + toml.read_text())
    _main_adr(repo, "00-initial.md", ADR_00)
    conn = metrics.open_db(_db(repo))
    try:
        metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    monkeypatch.setattr(setup, "doctor", lambda *a, **k: [setup.Finding(False, "tests")])
    _ask(repo, "accept_adr", "general", "0")
    _apply(repo)
    assert [m["author"] for m in _thread(repo, "b1")] == [planner.RUNNER]
    assert str(_queued(repo)[-1][1]).startswith("b1#m")


def test_a_failed_check_after_adr_00_sends_the_setup_back_with_the_findings(repo, monkeypatch):
    """F122 D4: the project stays setting up, and a setup job waits on the runner's message that
    lists what failed."""
    _being_set_up(repo, monkeypatch, ["softfield check-all passes: tests failed"])
    asked = _ask(repo, "accept_adr", "m1", "0")
    _apply(repo)
    assert "the setup goes back to the lead: softfield check-all passes" in str(
        _request(repo, asked)[1]
    )
    assert _projects_pause(repo) == metrics.SETTING_UP
    runners = [m for m in _thread(repo, "m1") if m["author"] == planner.RUNNER]
    assert len(runners) == 1
    assert "- softfield check-all passes: tests failed" in str(runners[0]["text"])
    assert _queued(repo)[-1][:2] == (dispatch.SETUP, f"m1#m{runners[0]['id']}")
    assert not [k for k, *_ in _queued(repo) if k == planner.PLANNER]


def test_a_third_failure_in_a_row_stops_the_setup_on_the_desk_until_an_approval_passes(
    repo, monkeypatch
):
    """F122 D4: two setup jobs at most, then an owner item, cleared when a later approval
    passes."""
    failing = _being_set_up(repo, monkeypatch, ["a one-line description in [project]"])
    for _ in range(3):
        _ask(repo, "accept_adr", "m1", "0")
        _apply(repo)
    setups = [s for k, s, _, _ in _queued(repo) if k == dispatch.SETUP and "#m" in str(s)]
    assert len(setups) == 2  # the third failure queued none
    stopped = f"{repo.name}'s setup stopped at: a one-line description in [project]"
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        items = [(i["kind"], i["text"]) for i in metrics.open_owner_items(conn, project)]
    finally:
        conn.close()
    assert (approvals.SETUP_STOPPED, stopped) in items
    failing.clear()
    _ask(repo, "accept_adr", "m1", "0")
    _apply(repo)
    assert _projects_pause(repo) is None
    assert not [i for i in _items(repo) if i[0] == approvals.SETUP_STOPPED and i[3]]


def test_approving_an_adr_00_on_a_project_in_the_factory_runs_no_setup_check(repo, monkeypatch):
    """F122 D4 only ends a setup: a live project's ADR 00 asks for its card's plan, as before."""
    (repo / ".softfield" / "cards").mkdir()
    (repo / ".softfield" / "cards" / "m1-first-version.md").write_text(M1)
    _main_adr(repo, "00-initial.md", ADR_00)
    monkeypatch.setattr(setup, "doctor", lambda *a, **k: pytest.fail("no checks run"))
    asked = _ask(repo, "accept_adr", "m1", "0")
    _apply(repo)
    assert _request(repo, asked)[1] == "accepted .softfield/adr/00-initial.md"
    assert [k for k, *_ in _queued(repo)] == [planner.PLANNER]


@pytest.mark.parametrize(
    ("kind", "subject", "value", "error"),
    [
        ("approve_plan", "general", None, "the general thread has no plan to approve"),
        ("approve_plan", "f9", None, "there is no plan/f9 to approve"),
        ("approve_plan", "../x", None, "a thread is a card's key or general, not '../x'"),
        ("accept_adr", "f7", "x", "an ADR is named by its number, not 'x'"),
        ("accept_adr", "f7", "99", "ADR 99 not found in .softfield/adr/"),
        ("send_back", "f7/nothing", _message("Hi."), "F7 has no proposal nothing"),
        ("send_back", "f7", _message("Hi."), "a proposal is <thread>/<id>, not 'f7'"),
    ],
)
def test_an_approval_the_runner_cant_apply_is_finished_with_why(repo, kind, subject, value, error):
    _card(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, kind, subject, value)
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    _main_unchanged(repo, head)


@pytest.mark.parametrize("kind", ["approve_plan", "accept_adr"])
def test_an_approval_waits_for_a_clean_main(repo, kind):
    _card(repo)
    _plan(repo, {".softfield/adr/23-parallel-planners.md": ADR})
    asked = _ask(repo, kind, "f7", "23")
    (repo / "coucou" / "thing.py").write_text("# the owner's edit\n")
    assert _apply(repo) == [f"{kind} f7: waits for a clean main: an approval commits on it"]
    git(repo, "checkout", "-q", "--", "coucou/thing.py")
    git(repo, "checkout", "-q", "plan/f7")
    assert _apply(repo) == [f"{kind} f7: waits for the repo to be on main"]
    assert _request(repo, asked) == (None, None)


# --- a `merge`: one card repeats another, closed once the owner approves (f6-12) --------------
def test_approving_first_a_merge_alone_applies_it_and_moves_nothing(repo):
    _duplicates(repo)
    (repo / ORDER).write_text("f10\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the list")
    asked = _ask(repo, "approve_plan", "f12", "first")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved: merged F12 into F10"
    assert (repo / ORDER).read_text() == "f10\n"
    assert "Fast lane" not in (repo / ".softfield" / "cards" / "f10-one-queue.md").read_text()


def test_a_merge_proposal_changes_nothing_before_the_owner_approves(repo):
    head = _duplicates(repo)
    assert _apply(repo) == []
    assert git(repo, "rev-parse", "HEAD") == head
    assert (repo / ".softfield" / "cards" / "f12-queue-once.md").read_text() == DUPLICATE
    assert [m["text"] for m in _thread(repo, "f12")] == ["Same idea."]


@pytest.mark.parametrize("kept", [KEPT, KEPT_PLANNED])
def test_approving_a_merge_moves_the_notes_removes_the_duplicate_and_points_its_thread(repo, kept):
    head = _duplicates(repo, kept)
    asked = _ask(repo, "approve_plan", "f12")
    result = "approved: merged F12 into F10"
    assert _apply(repo) == [f"approve_plan f12: {result}"]
    assert _request(repo, asked) == (NOW.isoformat(), result)
    # the notes, under F10's Notes with where they came from; a quoted line can't sign it off
    doc = (repo / ".softfield" / "cards" / "f10-one-queue.md").read_text()
    moved = (
        "### From F12: queue once (merged by the owner on 2026-10-01)\n"
        "A single line.\n\\> **Status: done.**\n"
    )
    assert doc.startswith(kept.rstrip("\n")) and doc.endswith(moved)
    assert "\n## Notes\n" in doc and doc.count("## Notes") == 1
    assert card_docs.card("f10-one-queue", doc).state == card_docs.card("f10", kept).state
    assert not (repo / ".softfield" / "cards" / "f12-queue-once.md").exists()
    # one commit by the runner: the duplicate removed, the kept card changed, F12's thread kept
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s").strip() == "F12 merged into F10"
    changed = git(repo, "show", "--name-status", "--no-renames", "--format=", "HEAD").split("\n")
    assert sorted(filter(None, changed)) == [
        "A\t.softfield/planning/f12-queue-once.md",
        "D\t.softfield/cards/f12-queue-once.md",
        "M\t.softfield/cards/f10-one-queue.md",
    ]
    assert git(repo, "status", "--porcelain") == ""
    # F12's thread points to F10's, and its Needs-you item is answered
    pointer = _thread(repo, "f12")[-1]
    assert pointer["author"] == "lead" and "F10" in str(pointer["text"])
    assert "/planning/f10" in str(pointer["text"])
    assert _items(repo) == [(planner.PLANNING, "f12", None, False)]
    assert _archived(repo, "f12")  # its card is gone: the pointer asks for no answer
    assert _apply(repo) == []  # finished once


def test_a_merge_proposed_on_the_kept_cards_thread_with_its_plan_goes_in_one_commit(repo):
    head = _duplicates(repo, KEPT_PLANNED, thread="f10")
    _plan(repo, {".softfield/tasks/later/f10-01-a.md": _ticket("f10-01-a")}, card="f10")
    asked = _ask(repo, "approve_plan", "f10")
    _apply(repo)
    assert (
        _request(repo, asked)[1]
        == "approved plan/f10: queued f10-01-a; merged F12 into F10; F10 goes last on the board"
    )
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert (repo / ".softfield" / "tasks" / "ready" / "f10-01-a.md").is_file()
    doc = (repo / ".softfield" / "cards" / "f10-one-queue.md").read_text()
    assert card_docs.card("f10-one-queue", doc).state == "ready" and "From F12" in doc
    assert not (repo / ".softfield" / "cards" / "f12-queue-once.md").exists()
    assert "/planning/f10" in str(_thread(repo, "f12")[-1]["text"])  # a thread made for it
    # F31 D1: its plan and its merge, all the reply proposed, are settled: the thread closes
    assert _items(repo) == [(planner.PLANNING, "f10", None, False)]
    assert _archived(repo, "f10")
    line = _thread(repo, "f10")[-1]["text"]
    assert line == f"Approved by the owner on 2026-10-01: {_request(repo, asked)[1]}"
    assert threads.SETTLED_NOTE.match(line)  # how the desk tells it from a reply (F406)


def test_a_merge_proposed_on_the_general_thread_is_approved_there(repo):
    _duplicates(repo, thread="general")
    asked = _ask(repo, "approve_plan", "general")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved: merged F12 into F10"
    assert not (repo / ".softfield" / "cards" / "f12-queue-once.md").exists()
    # F12 had no thread: nothing to export; the kept thread's line names it by its title
    assert not (repo / ".softfield" / "planning").exists()
    assert "Merged F12 here: queue once" in [m["text"] for m in _thread(repo, "f10")]


def test_a_merge_keeps_the_duplicates_words_then_the_leads_summary_of_its_thread(repo):
    """F49 D3, D4: F12's notes as they were, then what was said on its thread; its whole
    thread in .softfield/planning/, in the merge's commit; a line on F10's thread."""
    _merged_with_summary(repo)
    doc = (repo / ".softfield" / "cards" / "f10-one-queue.md").read_text()
    assert doc.endswith(
        "### From F12: queue once (merged by the lead on 2026-10-01)\n"
        "A single line.\n\\> **Status: done.**\n\n"
        "What was said on F12's thread:\nAsked if it was F10. Open: nothing.\n"
    )
    assert git(repo, "log", "-1", "--format=%s").strip() == "F12 merged into F10"
    changed = git(repo, "show", "--name-only", "--format=", "HEAD").split()
    assert ".softfield/planning/f12-queue-once.md" in changed
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    export = (repo / ".softfield" / "planning" / "f12-queue-once.md").read_text()
    assert export.startswith("# F12: queue once\n")
    assert "merged into F10" in export
    assert export.index("> Same idea.") < export.index("> Is it F10?")
    said = [m["text"] for m in _thread(repo, "f10") if m["author"] == "lead"]
    assert said[0] == "Merged F12 here: Asked if it was F10. Open: nothing."


def test_a_merge_whose_commit_fails_leaves_no_export(repo, monkeypatch):
    _duplicates(repo)
    head = git(repo, "rev-parse", "HEAD")

    def fails(*_: object, **__: object) -> None:
        raise GitError("no commit")

    monkeypatch.setattr(Git, "commit_all", fails)
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        with pytest.raises(GitError):
            approvals.auto_merge(repo, conn, project, NOW, MERGE, "f12")
    finally:
        conn.close()
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


@pytest.mark.parametrize(
    ("before", "error"),
    [
        (
            lambda repo: _with(repo, ".softfield/tasks/later/f12-01-a.md", _ticket("f12-01-a")),
            "F12 has tickets (.softfield/tasks/later/f12-01-a.md): it can't be merged away",
        ),
        (_kept_gone, "F10 has no card in .softfield/cards/: not merged"),
        (
            lambda repo: _plan(repo, {".softfield/cards/f12-queue-once.md": KEPT}, card="f12"),
            "plan/f12 has drafts for F12, which merges into F10: send it back",
        ),
    ],
)
def test_a_merge_the_runner_cant_apply_is_refused_and_main_is_unchanged(repo, before, error):
    _duplicates(repo)
    before(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f12")
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert [m["text"] for m in _thread(repo, "f12")] == ["Same idea."]
    assert _items(repo)[0][3] is True


def test_approving_a_merge_whose_duplicate_is_gone_already_settles_it(repo):
    """F24, F45 and F47 (2026-10-08): merged once, their threads' Approve was refused as "has
    no card" at every press, and they stayed on Needs you."""
    _duplicates(repo)
    git(repo, "rm", "-q", ".softfield/cards/f12-queue-once.md")
    git(repo, "commit", "-q", "-m", "F12 merged into F10 by the owner")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "approve_plan", "f12")
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), "approved: F12 merged already")
    assert git(repo, "rev-parse", "HEAD") == head
    assert _items(repo) == [(planner.PLANNING, "f12", None, False)]


def test_a_merge_takes_the_duplicate_off_the_board_at_once(repo):
    """f6-17: the desk had F12 as a seed until the next session's sync."""
    _duplicates(repo)
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.upsert_milestone(conn, project, "f12-queue-once", state="idea")
    finally:
        conn.close()
    _ask(repo, "approve_plan", "f12")
    _apply(repo)
    assert _card_state(repo, "f12-queue-once") == "removed"


# --- a `replan` edits its running milestone's ready tickets (f6-13) ----------------------------

BUILDING = CARD.replace("planning", "building")
REPLAN = {
    "id": "replan-1",
    "kind": "replan",
    "title": "Redirect F7",
    "path": None,
    "key_points": [{"n": 1, "title": "Less", "text": "f7-01-a does less.", "flag": False}],
}
LESS = _ticket("f7-01-a").replace("Make the thing work.", "Make less of the thing work.")
LATER_ON = NOW + timedelta(minutes=30)


def _running(repo: Path, kind: str = "replan") -> str:
    """F7 building on main with f7-01-a and f7-02-b ready, and f5-01-x of another milestone;
    the lead's reply on F7 proposing a ``kind``; main's head."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True)
    (docs / "f7-one-queue.md").write_text(BUILDING)
    (repo / ".softfield" / "tasks" / "ready").mkdir(parents=True, exist_ok=True)
    for task_id in ("f7-01-a", "f7-02-b", "f5-01-x"):
        (repo / ".softfield" / "tasks" / "ready" / f"{task_id}.md").write_text(_ticket(task_id))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "F7 running")
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        thread = metrics.planner_thread(conn, project, "f7", NOW.isoformat())
        proposal = {**REPLAN, "kind": kind}
        metrics.add_planner_message(
            conn, thread["id"], "lead", NOW.isoformat(), "Redirect it.", proposals=[proposal]
        )
    finally:
        conn.close()
    return git(repo, "rev-parse", "HEAD")


def _paused(repo: Path) -> State:
    state = State()
    _ask(repo, "pause")
    _apply(repo, state)
    return state


def _ready(repo: Path) -> dict[str, str]:
    return {
        p.stem: p.read_text()
        for p in sorted((repo / ".softfield" / "tasks" / "ready").glob("*.md"))
    }


def test_approving_a_replan_changes_its_ready_tickets_on_main_and_keeps_the_pause(repo):
    """f6-13; ADR 54 item 5: the approval no longer lifts the owner's pause (it is applied
    after their resume in the run, and leaves a pause as it is here)."""
    head = _running(repo)
    _plan(
        repo,
        {
            ".softfield/tasks/ready/f7-01-a.md": LESS,
            ".softfield/tasks/ready/f7-04-d.md": _ticket("f7-04-d"),
            ".softfield/tasks/later/f7-03-c.md": _ticket("f7-03-c"),
        },
    )
    state = _paused(repo)
    asked = _ask(repo, "approve_plan", "f7")
    result = "approved plan/f7: queued f7-03-c, f7-04-d; changed f7-01-a"
    assert _apply(repo, state, LATER_ON) == [f"approve_plan f7: {result}"]
    assert _request(repo, asked) == (LATER_ON.isoformat(), result)
    ready = _ready(repo)
    assert sorted(ready) == ["f5-01-x", "f7-01-a", "f7-02-b", "f7-03-c", "f7-04-d"]
    assert ready["f7-01-a"] == LESS
    # the card keeps building: a replan redirects it, it doesn't start it again
    doc = (repo / ".softfield" / "cards" / "f7-one-queue.md").read_text()
    assert card_docs.card("f7-one-queue", doc).state == "building"
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s").strip() == "F7 plan approved"
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "branch", "--list", "plan/f7") == ""
    # the owner's pause is as it was: only their resume ends it
    assert state.owner_pause == NOW.isoformat()
    assert _pauses(repo) == [(NOW.isoformat(), None)]


def test_the_planner_no_longer_suggests_a_pause_before_a_replan():
    """ADR 54 item 5: nothing is approved during a pause, so the lead never asks for one."""
    assert "pause" not in prompts.PLANNER.lower()
    assert "move the card down the board or set the tickets aside" in prompts.PLANNER


def test_a_replan_approved_without_a_pause_still_applies(repo):
    _running(repo)
    _plan(repo, {".softfield/tasks/ready/f7-01-a.md": LESS})
    state = State()
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, state)
    assert _request(repo, asked)[1] == "approved plan/f7: queued nothing; changed f7-01-a"
    assert _ready(repo)["f7-01-a"] == LESS
    assert state.owner_pause is None and _pauses(repo) == []


def test_a_plan_behind_a_change_main_also_made_is_approved(repo):
    """F139's folder move, on main and on a plan branch that hadn't caught up: it isn't the plan's,
    so it isn't refused as outside the drafts, and the approval changes only the plan's files."""
    _running(repo)
    (repo / "runner.py").write_text("in old/\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "code")
    _plan(repo, {".softfield/tasks/ready/f7-01-a.md": LESS})
    for branch in ("plan/f7", "main"):
        git(repo, "checkout", "-q", branch)
        (repo / "runner.py").write_text("in new/\n")
        git(repo, "commit", "-q", "-am", "the move")
    head = git(repo, "rev-parse", "HEAD").strip()
    state = State()
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, state)
    assert _request(repo, asked)[1] == "approved plan/f7: queued nothing; changed f7-01-a"
    assert _ready(repo)["f7-01-a"] == LESS
    assert git(repo, "diff", "--name-only", head, "HEAD", "--", "runner.py") == ""


def test_a_plan_on_a_file_main_renamed_is_approved_at_the_new_name(repo):
    """The merge carries the plan's edit over to the new name, which the branch doesn't have."""
    _running(repo)
    lines = "".join(f"line {n}\n" for n in range(40))
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "old.md").write_text(lines)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a doc")
    _plan(repo, {"docs/old.md": f"{lines}the plan's line\n"})
    git(repo, "mv", "docs/old.md", "docs/new.md")
    git(repo, "commit", "-q", "-m", "main renames it")
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, State())
    assert _request(repo, asked)[1] == "approved plan/f7: queued nothing"
    assert (repo / "docs" / "new.md").read_text().endswith("the plan's line\n")


def test_a_replan_sets_a_ready_ticket_aside_in_later(repo):
    _running(repo)
    _plan(
        repo,
        {".softfield/tasks/later/f7-02-b.md": _ticket("f7-02-b")},
        gone=(".softfield/tasks/ready/f7-02-b.md",),
    )
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved plan/f7: queued nothing; set aside f7-02-b"
    assert sorted(_ready(repo)) == ["f5-01-x", "f7-01-a"]
    assert (repo / ".softfield" / "tasks" / "later" / "f7-02-b.md").is_file()


def _replan_refused(repo: Path, head: str, state: State, asked: int) -> str:
    """Main as it was, the ready tickets untouched, the pause still held; the result."""
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert _ready(repo) == {t: _ticket(t) for t in ("f5-01-x", "f7-01-a", "f7-02-b")}
    assert state.owner_pause == NOW.isoformat()
    assert git(repo, "branch", "--list", "plan/f7").strip() == "plan/f7"  # kept, to fix
    return str(_request(repo, asked)[1])


@pytest.mark.parametrize(
    ("files", "gone", "kind", "error"),
    [
        (
            {".softfield/tasks/ready/f5-01-x.md": LESS},
            (),
            "replan",
            "plan/f7 changes .softfield/tasks/ready/f5-01-x.md, another milestone's ticket:"
            " not approved",
        ),
        (
            {".softfield/tasks/ready/f7-01-a.md": LESS},
            (),
            "replan",
            "plan/f7 changes .softfield/tasks/ready/f7-01-a.md, the running ticket: not approved",
        ),
        (
            {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")},
            (".softfield/tasks/ready/f7-01-a.md",),
            "replan",
            "plan/f7 changes .softfield/tasks/ready/f7-01-a.md, the running ticket: not approved",
        ),
        (
            {},
            (".softfield/tasks/ready/f7-02-b.md",),
            "replan",
            "plan/f7 changes .softfield/tasks/ready/f7-02-b.md,"
            " a ready ticket removed, not set aside in .softfield/tasks/later/: not approved",
        ),
        (
            {".softfield/tasks/ready/f7-02-b.md": LESS},
            (),
            "plan",
            "plan/f7 changes .softfield/tasks/ready/f7-02-b.md,"
            " a ready ticket only a replan changes: not approved",
        ),
        (
            {".softfield/tasks/done/f7-00-z.md": LESS},
            (),
            "replan",
            "plan/f7 changes .softfield/tasks/done/f7-00-z.md, outside docs/, .softfield/cards/,"
            " .softfield/adr/ and .softfield/tasks/later/: not approved",
        ),
    ],
)
def test_a_replan_reaching_past_its_milestones_waiting_tickets_is_refused(
    repo, files, gone, kind, error
):
    head = _running(repo, kind)
    _plan(repo, files, gone=gone)
    state = _paused(repo)
    state.in_flight = {"kind": "local", "ticket": "f7-01-a", "branch": "task/f7-01-a"}
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, state, LATER_ON)
    assert _replan_refused(repo, head, state, asked) == error


def test_a_changed_ticket_failing_pre_flight_refuses_the_replan(repo):
    head = _running(repo)
    _plan(
        repo,
        {
            ".softfield/tasks/ready/f7-01-a.md": _ticket("f7-01-a", "Fix `conftest.py`."),
            ".softfield/tasks/later/f7-03-c.md": _ticket("f7-03-c"),
        },
    )
    state = _paused(repo)
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, state, LATER_ON)
    assert _replan_refused(repo, head, state, asked) == (
        "not approved: f7-01-a: referenced path does not exist: conftest.py"
    )
    assert not (repo / ".softfield" / "tasks" / "later" / "f7-03-c.md").exists()


# --- a replan brings back its card's blocked tickets (ADR 29 item 3, f106-05) ----------------

BLOCKED_C = ".softfield/tasks/blocked/f7-03-c.md"
REWORKED = _ticket("f7-03-c").replace("Make the thing work.", "Make the thing work, smaller.")


def _blocked_too(repo: Path, kind: str = "replan") -> str:
    """F7 running (``_running``, the lead proposing a ``kind``), with f7-03-c and f5-02-y
    blocked, their items open; main's head."""
    _running(repo, kind)
    for task_id in ("f7-03-c", "f5-02-y"):
        path = repo / ".softfield" / "tasks" / "blocked" / f"{task_id}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_ticket(task_id))
        append_footer(path, {"result": "blocked", "reason": "check-all failed"})
        _item(repo, "blocked", task_id)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "runner: blocked")
    return git(repo, "rev-parse", "HEAD")


@pytest.mark.parametrize("gone", [(), (BLOCKED_C,)])
def test_approving_a_replan_brings_a_reworked_blocked_ticket_back_to_ready(repo, gone):
    """The planner writes the reworked ticket in ready/; the approval removes the blocked copy
    (or applies the branch's removal), keeping its footers on the ticket."""
    _blocked_too(repo)
    _plan(repo, {".softfield/tasks/ready/f7-03-c.md": REWORKED}, gone=gone)
    state = _paused(repo)
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, state, LATER_ON)
    assert _request(repo, asked)[1] == "approved plan/f7: queued f7-03-c"
    back = _ready(repo)["f7-03-c"]
    assert back.startswith(REWORKED.rstrip("\n"))
    assert "result: blocked" in back and "reason: check-all failed" in back  # its old footers
    assert not (repo / BLOCKED_C).exists()
    assert (repo / ".softfield" / "tasks" / "blocked" / "f5-02-y.md").is_file()
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert _items(repo) == [
        ("blocked", "f7-03-c", "x", False),
        ("blocked", "f5-02-y", "x", True),
    ]
    assert state.owner_pause == NOW.isoformat()  # ADR 54 item 5


def _tried_again(repo: Path) -> None:
    """The owner's Try again on f7-03-c, after the replan's branch was drafted: its blocked copy
    moved to ready/ on main."""
    ready = repo / ".softfield" / "tasks" / "ready" / "f7-03-c.md"
    git(repo, "mv", BLOCKED_C, str(ready.relative_to(repo)))
    git(repo, "commit", "-q", "-m", "Try again f7-03-c")


@pytest.mark.parametrize("place", ["ready", "later"])
def test_a_replan_replaces_the_ticket_try_again_put_back(repo, place):
    _blocked_too(repo)
    _plan(repo, {f".softfield/tasks/{place}/f7-03-c.md": REWORKED})
    _tried_again(repo)
    state = _paused(repo)
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, state, LATER_ON)
    result = _request(repo, asked)[1]
    assert str(result).startswith("approved plan/f7")
    assert "f7-03-c: the lead's fix replaced the ticket Try again put back" in str(result)
    later = repo / ".softfield" / "tasks" / "later" / "f7-03-c.md"
    text = _ready(repo).get("f7-03-c") if place == "ready" else later.read_text()
    assert text is not None and text.startswith(REWORKED.rstrip("\n"))
    assert text.count("result: blocked") == 1
    assert (place == "later") == ("f7-03-c" not in _ready(repo))
    assert later.exists() == (place == "later")
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


def test_a_replan_cannot_replace_the_running_ticket_try_again_put_back(repo):
    _blocked_too(repo)
    _plan(repo, {".softfield/tasks/ready/f7-03-c.md": REWORKED})
    _tried_again(repo)
    head = git(repo, "rev-parse", "HEAD")
    state = _paused(repo)
    state.in_flight = {"ticket": "f7-03-c"}
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, state, LATER_ON)
    assert _request(repo, asked)[1] == CLASHES  # a clash `_settle_clash` won't take
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


def test_a_blocked_ticket_brought_back_keeps_its_failed_work(repo):
    """Its ``task/<id>`` copied to ``blocked/<id>``, as a Try again does: the reworked lead
    ticket starts again from main."""
    _blocked_too(repo)
    git(repo, "checkout", "-q", "-b", "task/f7-03-c")
    (repo / "work.txt").write_text("first try")
    git(repo, "add", "work.txt")
    git(repo, "commit", "-q", "-m", "wip f7-03-c")
    git(repo, "checkout", "-q", "main")
    held = git(repo, "rev-parse", "task/f7-03-c").strip()
    _plan(repo, {".softfield/tasks/ready/f7-03-c.md": REWORKED})
    state = _paused(repo)
    _ask(repo, "approve_plan", "f7")
    _apply(repo, state, LATER_ON)
    assert "f7-03-c" in _ready(repo)
    assert git(repo, "rev-parse", "blocked/f7-03-c").strip() == held


def test_approving_a_replan_sets_a_blocked_ticket_aside_in_later(repo):
    _blocked_too(repo)
    _plan(repo, {".softfield/tasks/later/f7-03-c.md": REWORKED})
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved plan/f7: queued nothing; set aside f7-03-c"
    aside = (repo / ".softfield" / "tasks" / "later" / "f7-03-c.md").read_text()
    assert aside.startswith(REWORKED.rstrip("\n")) and "result: blocked" in aside
    assert "f7-03-c" not in _ready(repo)
    assert not (repo / BLOCKED_C).exists()
    assert _items(repo)[0] == ("blocked", "f7-03-c", "x", False)


def _blocked_kept(repo: Path, head: str, state: State, asked: int) -> str:
    """``_replan_refused``, the blocked tickets and their items as they were too."""
    for task_id in ("f7-03-c", "f5-02-y"):
        assert (repo / ".softfield" / "tasks" / "blocked" / f"{task_id}.md").is_file()
    assert _items(repo) == [("blocked", "f7-03-c", "x", True), ("blocked", "f5-02-y", "x", True)]
    return _replan_refused(repo, head, state, asked)


@pytest.mark.parametrize(
    ("files", "gone", "kind", "error"),
    [
        (
            {".softfield/tasks/later/f5-02-y.md": _ticket("f5-02-y")},
            (".softfield/tasks/blocked/f5-02-y.md",),
            "replan",
            "plan/f7 changes .softfield/tasks/blocked/f5-02-y.md, another card's blocked ticket:"
            " not approved",
        ),
        (
            {},
            (BLOCKED_C,),
            "replan",
            f"plan/f7 changes {BLOCKED_C}, a blocked ticket removed and put nowhere: not approved",
        ),
        (
            {BLOCKED_C: REWORKED},
            (),
            "replan",
            f"plan/f7 changes {BLOCKED_C}, a blocked ticket edited but left in"
            " .softfield/tasks/blocked/: not approved",
        ),
        (
            {".softfield/tasks/later/f7-03-c.md": REWORKED},
            (BLOCKED_C,),
            "plan",
            f"plan/f7 changes {BLOCKED_C}, a blocked ticket only a replan brings back:"
            " not approved",
        ),
    ],
)
def test_a_replan_reaching_past_its_cards_blocked_tickets_is_refused(
    repo, files, gone, kind, error
):
    head = _blocked_too(repo, kind)
    _plan(repo, files, gone=gone)
    state = _paused(repo)
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, state, LATER_ON)
    assert _blocked_kept(repo, head, state, asked) == error


def test_a_reworked_blocked_ticket_failing_pre_flight_refuses_the_replan(repo):
    head = _blocked_too(repo)
    _plan(repo, {".softfield/tasks/ready/f7-03-c.md": _ticket("f7-03-c", "Fix `conftest.py`.")})
    state = _paused(repo)
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo, state, LATER_ON)
    assert _blocked_kept(repo, head, state, asked) == (
        "not approved: f7-03-c: referenced path does not exist: conftest.py"
    )


def test_after_a_merge_the_lead_carries_on_on_the_kept_card(repo):
    """f49-03 (the owner, 2026-10-13, after F107): the duplicate's note is the kept thread's
    next message from the owner and a planner job is queued there, so the answer and the plan
    come on the kept card with no "go" to write on another page."""
    _duplicates(repo)
    _ask(repo, "approve_plan", "f12")
    _apply(repo)
    [said] = _owner_said(repo, "f10")
    assert said.startswith("From F12, merged here:") and "A single line." in said
    [(kind, subject, reason, done)] = _queued(repo)
    assert (kind, reason, done) == ("planner", "your message on F10", None)
    assert str(subject).startswith("f10#")
    assert not _archived(repo, "f10")
    assert _owner_said(repo, "f12") == []  # the duplicate's thread only points on


def test_a_merge_proposed_on_the_kept_cards_thread_queues_nothing_more(repo):
    """f49-03: the lead is already on the kept card, with the plan the owner approved."""
    _duplicates(repo, KEPT_PLANNED, thread="f10")
    _plan(repo, {".softfield/tasks/later/f10-01-a.md": _ticket("f10-01-a")}, card="f10")
    _ask(repo, "approve_plan", "f10")
    _apply(repo)
    assert _queued(repo) == [] and _owner_said(repo, "f10") == []
