"""The planner's and the setup's jobs (`runner/planner_job.py`): where the work stands, a
merged ticket's minutes, and a plan's clash both sides added. Planner jobs the queue runs are
in `test_loop.py`."""

import json
import re
import sqlite3
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from runner import claude, metrics, notify, planner, planner_job
from runner.agents import JobResult
from runner.state import State
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_loop import (  # noqa: F401 - fake_model is a fixture
    _ask_from_the_dashboard,
    _config,
    _milestone_doc,
    _rows,
    _run,
    fake_model,
)


def _work_in_two_cards(repo: Path) -> None:
    """M1 (building, second in the queue) with three ready tickets, one waiting on another; M2
    (ready, first) with a lead ticket; M3 an idea with none, not on the list; M4 building,
    last."""
    _milestone_doc(repo, "m1-first", "> **State:** building")
    _milestone_doc(repo, "m2", "> **State:** ready")
    _milestone_doc(repo, "m3", "> **State:** idea")
    _milestone_doc(repo, "m4", "> **State:** building")
    (repo / ".softfield" / "order.txt").write_text("m2\nm4\nm1\n")
    ready = repo / ".softfield" / "tasks" / "ready"
    write_task(ready, "m1-01-a")
    write_task(ready, "m1-02-b", "[m1-01-a]")
    write_task(ready, "m1-03-d")
    path = write_task(ready, "m2-01-c")
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: 2\nagent: lead\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "two cards")


def test_where_the_work_stands_is_the_runners_own_order_and_reading_it_changes_nothing(repo):
    """F21 D1: the ticket in flight, then the others as `run_order` sorts them (the card's
    place first), each with its milestone and who does it; every card in the queue's order,
    without a number (F222 D7); nothing written."""
    _work_in_two_cards(repo)
    cfg = _config(repo)
    state = State(in_flight={"kind": "local", "ticket": "m1-01-a", "agent": "local-qwen"})
    block = planner_job.work_stands(cfg, state, [12.0, 20.0, 31.0])
    lines = block.splitlines()
    flying = "In flight: m1-01-a (m1-first, developer), now with local-qwen."
    listed = [
        "1. m2-01-c (m2, lead)",
        "2. m1-02-b (m1-first, developer): waits for m1-01-a",
        "3. m1-03-d (m1-first, developer)",
    ]
    assert [line for line in lines if re.match(r"\d+\. ", line)] == listed
    assert lines.index(flying) < lines.index(listed[0])
    assert {"- building: M4, M1", "- ready: M2", "- idea: M3"} <= set(lines)
    assert "priority" not in block
    assert any("about 20 minutes" in line for line in lines)
    assert git(repo, "status", "--porcelain", "--ignored") == ""  # no state.json, no database
    assert state == State(in_flight={"kind": "local", "ticket": "m1-01-a", "agent": "local-qwen"})


def test_a_ticket_behind_its_direction_says_so_where_the_work_stands(repo):
    _work_in_two_cards(repo)
    behind = {"m1-03-d": "waits for its direction"}
    block = planner_job.work_stands(_config(repo), State(), [], behind)
    assert "In flight: nothing." in block and "No ticket has merged yet" in block
    assert "m1-03-d (m1-first, developer): waits for its direction" in block
    assert "2. m1-01-a (m1-first, developer)\n" in block  # not in flight: listed


def _merged_ticket(
    conn: sqlite3.Connection, project: int, run: int, n: int, minutes: list[int], state: str
) -> None:
    """A ticket whose jobs each took ``minutes``, the last ending ``n`` hours after THURSDAY."""
    ticket = metrics.upsert_ticket(conn, project, f"m1-{n:02}-t", state=state)
    end = THURSDAY + timedelta(hours=n)
    for attempt, took in enumerate(minutes, 1):
        job = metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=None,
            role="developer",
            agent="local-qwen",
            attempt=attempt,
            started=(end - timedelta(minutes=took)).isoformat(),
        )
        metrics.finish_job(conn, job, ended=end.isoformat(), outcome="passed")


def test_a_merged_tickets_minutes_are_its_jobs_added_up_for_the_last_twenty(repo):
    """F21 D1: the duration behind the median: every job of a done ticket (attempts, a
    direction), latest merged first; a ticket not merged, or a job still running, counts
    for nothing."""
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    assert planner_job.ticket_minutes(conn, project) == []
    run = metrics.upsert_run(conn, project, "earlier")
    _merged_ticket(conn, project, run, 1, [10, 20], "done")
    _merged_ticket(conn, project, run, 2, [500], "ready")
    _merged_ticket(conn, project, run, 3, [7], "done")
    running = metrics.upsert_ticket(conn, project, "m1-04-t", state="done")
    metrics.start_job(
        conn,
        run,
        ticket_id=running,
        milestone_id=None,
        role="developer",
        agent="local-qwen",
        attempt=1,
        started=THURSDAY.isoformat(),
    )
    other = metrics.upsert_project(conn, "another")
    _merged_ticket(conn, other, metrics.upsert_run(conn, other, "its"), 9, [99], "done")
    assert planner_job.ticket_minutes(conn, project) == [7.0, 30.0]
    for n in range(10, 31):
        _merged_ticket(conn, project, run, n, [n], "done")
    assert planner_job.ticket_minutes(conn, project) == [float(n) for n in range(30, 10, -1)]
    conn.close()


def _scored_job(
    conn: sqlite3.Connection,
    project: int,
    run: int,
    ticket: str,
    difficulty: int | None,
    agent: str,
    *,
    role: str = "developer",
    attempt: int = 1,
    days_ago: int = 1,
    outcome: str = "passed",
    cost: float | None = None,
    note: str | None = None,
) -> None:
    row = metrics.upsert_ticket(conn, project, ticket, difficulty=difficulty)
    at = (THURSDAY - timedelta(days=days_ago)).isoformat()
    job = metrics.start_job(
        conn,
        run,
        ticket_id=row,
        milestone_id=None,
        role=role,
        agent=agent,
        attempt=attempt,
        started=at,
    )
    metrics.finish_job(conn, job, ended=at, outcome=outcome, cost_usd=cost, note=note)


def test_the_scores_count_the_last_sixty_days_first_attempts_and_lead_jobs(repo):
    """F351 D2: the local developer's first attempts and every lead-ticket job, started in the
    last 60 days, of this project; a refused, parked or running job isn't a first attempt, and
    a ticket with no difficulty has no band."""
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    run = metrics.upsert_run(conn, project, "earlier")
    lead: dict[str, Any] = {"role": "lead-ticket"}
    qwen = "local-qwen3.6-35b-a3b"  # the live developer's id
    _scored_job(conn, project, run, "m1-01-in", 2, qwen)
    _scored_job(conn, project, run, "m1-02-failed", 2, qwen, outcome="failed")
    _scored_job(conn, project, run, "m1-03-old", 2, qwen, days_ago=61)
    _scored_job(conn, project, run, "m1-04-second", 2, qwen, attempt=2)
    _scored_job(conn, project, run, "m1-05-other", 2, "claude-sonnet")
    _scored_job(conn, project, run, "m1-06-parked", 2, qwen, note="parked")
    _scored_job(conn, project, run, "m1-07-refused", 2, qwen, outcome="refused")
    _scored_job(conn, project, run, "m1-08-unscored", None, qwen)
    _scored_job(conn, project, run, "m1-09-lead", 5, "claude-opus", cost=3.0, **lead)
    _scored_job(conn, project, run, "m1-10-lead", 5, "claude-opus", cost=1.0, **lead)
    _scored_job(conn, project, run, "m1-11-lead", 5, "claude-sonnet", **lead)
    _scored_job(conn, project, run, "m1-12-lead", 5, "claude-opus", days_ago=61, cost=50, **lead)
    other = metrics.upsert_project(conn, "another")
    _scored_job(conn, other, metrics.upsert_run(conn, other, "its"), "m1-13-x", 2, qwen)
    scores = planner_job.scores_played(conn, project, qwen, THURSDAY)
    block = planner.where_it_stands(None, [], [], [], scores)
    assert block.splitlines()[-3:] == [
        "How the scores played out (last 60 days):",
        "Developer, Qwen3.6-35b-a3b's first attempt: 1–2 50% of 2",
        "Lead: 5–6 Opus $1.33 a ticket (3)",  # two of Opus's to one of Sonnet's
    ]
    conn.close()


@pytest.mark.usefixtures("fake_model")
def test_a_planner_jobs_block_ends_with_how_the_scores_played_out(repo, monkeypatch):
    _build_card(repo)
    _ask_from_the_dashboard(repo, "plan_message", "f7", json.dumps({"text": "How?"}))
    prompts: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append(job.prompt)
        return JobResult(ok=True, text="Yes.", duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _run(repo)
    assert "How the scores played out (last 60 days): no job in them.\n" in prompts[0]


# --- "Plant and build" (ADR 57, F321 D3): the reply's plan approved on its own, or held ------

PLAN = {
    "id": "plan",
    "kind": "plan",
    "title": "The plan",
    "path": ".softfield/cards/f7-one-queue.md",
    "key_points": [{"n": 1, "title": "One", "text": "Done.", "flag": False}],
}
ADR = {**PLAN, "id": "adr-23", "kind": "adr", "path": ".softfield/adr/23-queues.md"}
MERGE = {**PLAN, "id": "merge", "kind": "merge", "path": ".softfield/cards/f7-one-queue.md"}
MERGE["into"] = "f3"
INFO = {"n": 1, "title": "The queue", "answer": "One.", "action": "A ticket", "outcome": "info"}
QUESTION = {**INFO, "n": 2, "outcome": "question"}


def _build_card(repo: Path) -> None:
    _milestone_doc(repo, "f7-one-queue", "> **State:** idea")
    _milestone_doc(repo, "f3-ducks", "> **State:** idea")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "two cards")


def _drafts_on_plan(repo: Path) -> None:
    git(repo, "checkout", "-q", "-b", "plan/f7", "main")
    card = repo / ".softfield" / "cards" / "f7-one-queue.md"
    card.write_text(card.read_text() + "- The plan.\n")
    git(repo, "commit", "-q", "-am", "drafts")
    git(repo, "checkout", "-q", "main")


@pytest.mark.parametrize(
    ("reply", "drafts", "hold"),
    [
        (planner.Reply("Plan.", (INFO,), (PLAN,)), True, None),
        (planner.Reply("x", note="the reply has no json block"), True, "its points weren't read"),
        (planner.Reply("Plan.", (INFO,), (PLAN, MERGE)), True, "it repeats another card"),
        (planner.Reply("Plan.", (INFO,), (ADR, PLAN)), True, "it drafts ADR 23, which only you"),
        (
            planner.Reply("Plan.", (INFO, QUESTION), (PLAN,)),
            True,
            "it asks you a question (point 2)",
        ),
        (planner.Reply("Plan.", (INFO,), (PLAN,)), False, "nothing is on plan/f7"),
        # in F321 D3's order: a merge before an ADR, an ADR before a question
        (planner.Reply("Plan.", (QUESTION,), (ADR, MERGE)), True, "it repeats another card"),
        (planner.Reply("Plan.", (QUESTION,), (ADR,)), False, "it drafts ADR 23"),
    ],
)
def test_a_build_replys_plan_holds_for_the_owner_when_it_needs_them(repo, reply, drafts, hold):
    _build_card(repo)
    if drafts:
        _drafts_on_plan(repo)
    found = planner_job.build_hold(repo, "f7", reply)
    assert (found is None) if hold is None else (found is not None and found.startswith(hold))


def _built(
    repo: Path,
    monkeypatch,
    block: dict[str, object] | str,
    value: dict[str, object],
    *,
    drafts: bool = True,
) -> None:
    """The plant's first message on F7, and the lead's reply drafting the plan (none without
    ``drafts``); a ``block`` given as text is the reply's block as written."""
    _build_card(repo)
    _ask_from_the_dashboard(repo, "plan_message", "f7", json.dumps(value))

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if drafts:
            card = repo_ / ".softfield" / "cards" / "f7-one-queue.md"
            card.write_text(card.read_text() + "- The plan.\n")
        written = block if isinstance(block, str) else json.dumps(block)
        text = f"Planned.\n```json\n{written}\n```"
        return JobResult(ok=True, text=text, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _run(repo)


def _approvals(repo: Path) -> list[tuple[object, object]]:
    return [(r["subject"], r["value"]) for r in _rows(repo, "owner_requests")[1:]]


def _planning(repo: Path) -> list[dict[str, object]]:
    return [i for i in _rows(repo, "owner_items") if i["kind"] == "planning"]


@pytest.mark.usefixtures("fake_model")
def test_a_build_messages_plan_is_approved_on_its_own_with_nothing_on_the_desk(repo, monkeypatch):
    """F321 D3 and D4, through the loop: the reply adds the approval, the next pick applies it."""
    sent: list[str] = []
    monkeypatch.setattr(notify, "to_owner", lambda name, words, path: sent.append(words))
    first = {"text": "Ducks", "comments": {}, "build": True}
    _built(repo, monkeypatch, {"points": [INFO], "proposals": [PLAN]}, first)
    assert sent == [notify.BUILT]  # one ping, the approval's: not "The lead answered you" too
    assert _approvals(repo) == [("f7", "build")]
    assert _planning(repo) == []
    assert "- The plan." in (repo / ".softfield" / "cards" / "f7-one-queue.md").read_text()
    said = [(m["author"], m["text"]) for m in _rows(repo, "planner_messages")]
    assert ("runner", "Approved on its own: you planted it to build") in said
    assert git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize(
    ("block", "drafts", "why"),
    [
        (
            {"points": [INFO], "proposals": [ADR, PLAN]},
            True,
            "it drafts ADR 23, which only you accept",
        ),
        (
            {"points": [INFO, QUESTION], "proposals": [PLAN]},
            True,
            "it asks you a question (point 2)",
        ),
        ({"points": [INFO], "proposals": [PLAN]}, False, "nothing is on plan/f7"),
        ("{not json", True, "its points weren't read (the reply's json block was not read: "),
    ],
)
@pytest.mark.usefixtures("fake_model")
def test_a_build_reply_that_needs_the_owner_waits_on_the_desk_with_why(
    repo, monkeypatch, block, drafts, why
):
    """ADR 57 item 2 (a merge's hold is read above: the job applies a merge itself)."""
    first = {"text": "Ducks", "comments": {}, "build": True}
    _built(repo, monkeypatch, block, first, drafts=drafts)
    assert _approvals(repo) == []
    [item] = _planning(repo)
    assert item["resolved"] is None
    text = str(item["text"])
    assert text.startswith("The lead answered your message on F7: your answers are wanted.")
    assert f" · held for you: {why}" in text and text.index(" · held for you: ") > 0


LANE_WORDS = " You planted it for the fast lane: Approve first puts it there."


@pytest.mark.usefixtures("fake_model")
def test_a_lane_build_messages_plan_is_approved_first_on_its_own(repo, monkeypatch):
    """ADR 62 item 1, F380 D4: the approval is ``build-first``; the next pick applies it. This
    plan has no ticket, so F224 approves it as plain and the runner's line tells of no lane
    (the lane itself: `test_approvals`)."""
    monkeypatch.setattr(notify, "to_owner", lambda name, words, path: None)
    first = {"text": "Ducks", "comments": {}, "build": True, "lane": True}
    _built(repo, monkeypatch, {"points": [INFO], "proposals": [PLAN]}, first)
    assert _approvals(repo) == [("f7", "build-first")]
    assert _planning(repo) == []
    said = [(m["author"], m["text"]) for m in _rows(repo, "planner_messages")]
    assert ("runner", "Approved on its own: you planted it to build") in said
    [approved] = [r["result"] for r in _rows(repo, "owner_requests") if r["kind"] == "approve_plan"]
    assert "nothing goes first" in str(approved)


@pytest.mark.usefixtures("fake_model")
def test_a_held_lane_build_plan_says_approve_first_puts_it_in_the_lane(repo, monkeypatch):
    """ADR 62 item 3."""
    first = {"text": "Ducks", "comments": {}, "build": True, "lane": True}
    _built(repo, monkeypatch, {"points": [INFO], "proposals": [ADR, PLAN]}, first)
    assert _approvals(repo) == []
    [item] = _planning(repo)
    assert item["text"] == (
        "The lead answered your message on F7: your answers are wanted."
        " · held for you: it drafts ADR 23, which only you accept." + LANE_WORDS
    )


@pytest.mark.usefixtures("fake_model")
def test_an_asked_lane_plan_waits_for_the_owner_saying_approve_first_puts_it_there(
    repo, monkeypatch
):
    """ADR 62 item 4: nothing is approved on its own."""
    first = {"text": "Ducks", "comments": {}, "lane": True}
    _built(repo, monkeypatch, {"points": [INFO], "proposals": [PLAN]}, first)
    assert _approvals(repo) == []
    [item] = _planning(repo)
    assert item["text"] == (
        "The lead answered your message on F7: your answers are wanted." + LANE_WORDS
    )


@pytest.mark.usefixtures("fake_model")
def test_a_plain_message_with_a_plan_adds_no_approval(repo, monkeypatch):
    """ADR 57 item 3: trust covers the plant's first reply; a later message waits as today."""
    _built(repo, monkeypatch, {"points": [INFO], "proposals": [PLAN]}, {"text": "More."})
    assert _approvals(repo) == []
    [item] = _planning(repo)
    assert "held for you" not in str(item["text"])


@pytest.mark.usefixtures("fake_model")
@pytest.mark.parametrize(
    ("states", "status", "sheet", "waits"),
    [
        (("done", "done"), "in progress", {"changed": "- Photos show."}, True),
        (("done", "later", metrics.REMOVED), "in progress", {"changed": "- Photos show."}, True),
        (("done", "ready"), "in progress", {"changed": "- Photos show."}, False),
        (("done", "blocked"), "in progress", {"changed": "- Photos show."}, False),
        (("done", "done"), "in progress", None, False),  # no review yet
        (("done", "done"), "done", {"changed": "- Photos show."}, False),  # signed off
        ((), "in progress", {"changed": "- Photos show."}, False),
    ],
)
def test_a_message_on_a_card_waiting_for_sign_off_reaches_the_lead_as_feedback(
    repo, monkeypatch, states, status, sheet, waits
):
    """F65 D4: waiting for sign-off is what the dashboard's field calls ripe."""
    _build_card(repo)
    for n, state in enumerate(states, 1):
        if state in ("ready", "blocked"):  # the run reads an unfinished ticket from its file
            folder = repo / ".softfield" / "tasks" / state
            path = write_task(folder, f"f7-{n:02}-a", "[f7-99-never]")  # nothing runs it
            own = path.read_text().replace("milestone: 1\n", "milestone: f7-one-queue\n")
            path.write_text(own)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "the tickets")
    _ask_from_the_dashboard(repo, "plan_message", "f7", json.dumps({"text": "Bigger."}))
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, _config(repo).project_name, repo=str(repo))
    card = metrics.upsert_milestone(conn, project, "f7-one-queue", status=status, signoff=sheet)
    for n, state in enumerate(states, 1):
        metrics.upsert_ticket(conn, project, f"f7-{n:02}-a", milestone_id=card, state=state)
    conn.close()
    prompts: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append(job.prompt)
        return JobResult(ok=True, text="Yes.", duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _run(repo, once=True)  # the planner's job only, not the ready ticket after it
    assert ("waits for the owner's sign-off" in " ".join(prompts[0].split())) is waits
    assert ("> - Photos show." in prompts[0]) is waits


def test_both_added_keeps_each_sides_added_lines_ours_first():
    text = "a\n<<<<<<< ours\nnote\n||||||| base\n=======\nplan\n>>>>>>> theirs\nb\n"
    assert planner_job.both_added(text) == "a\nnote\nplan\nb\n"


def test_both_added_refuses_a_conflict_on_a_line_the_base_held():
    text = "<<<<<<< ours\na queue\n||||||| base\none queue\n=======\ntwo queues\n>>>>>>> theirs\n"
    assert planner_job.both_added(text) is None


def test_both_added_refuses_an_unfinished_conflict():
    assert planner_job.both_added("<<<<<<< ours\nnote\n||||||| base\n=======\nplan\n") is None


def test_both_added_puts_theirs_first_when_asked():
    text = "<<<<<<< plan\nplan\n||||||| base\n=======\nnote\n>>>>>>> main\n"
    assert planner_job.both_added(text, theirs_first=True) == "note\nplan\n"
