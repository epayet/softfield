"""The planner's and the setup's jobs (`runner/planner_job.py`): where the work stands, a
merged ticket's minutes, a build's plan approved or held, and the planner's, the setup's and the
weekly report's jobs as the queue runs them."""

import json
import re
import sqlite3
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from runner import (
    claude,
    config,
    loop,
    metrics,
    notify,
    planner,
    planner_job,
    prompts,
    session,
    waits,
)
from runner.agents import JobResult
from runner.claude import ClaudeJob, UsageLimited
from runner.procs import Skipped
from runner.prompts import PLANNER_APPROVED, PLANNER_BUILD
from runner.state import State
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_claude_job import OWNER_MD, _headings, _lead_docs
from tests.runner.test_lead_job import _back_on_master
from tests.runner.test_loop import (
    IDEA,
    LOOK,
    ROLES,
    _ask_from_the_dashboard,
    _claude_at,
    _config,
    _lead_task,
    _lead_writes,
    _messages,
    _milestone_doc,
    _passes,
    _plan_message,
    _rows,
    _run,
    _started_from_the_page,
    _state,
)
from tests.runner.test_requests import clashing_plan

YES = 'Yes.\n```json\n{"points": []}\n```'  # a reply that reads, so nothing is asked again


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
        if drafts and resume is None:  # a resend edits nothing (F480 D8)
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
    assert sent == []  # F470 D1: not the approval's, nor "The lead answered you"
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


# --- "Approve with a note" (ADR 67, F450 D3): worked in, then approved, or held --------------

NOTE = {"text": "Make it blue.", "comments": {}, "approve": True}


@pytest.mark.usefixtures("fake_model")
def test_a_plan_approved_with_a_note_is_approved_after_the_reply(repo, monkeypatch):
    """Through the loop: the reply adds the approval, the next pick applies it."""
    sent: list[str] = []
    monkeypatch.setattr(notify, "to_owner", lambda name, words, path: sent.append(words))
    _built(repo, monkeypatch, {"points": [INFO], "proposals": [PLAN]}, NOTE)
    assert _approvals(repo) == [("f7", "with-note")]
    assert _planning(repo) == []
    assert sent == [notify.NOTED]
    assert "- The plan." in (repo / ".softfield" / "cards" / "f7-one-queue.md").read_text()
    said = [(m["author"], m["text"]) for m in _rows(repo, "planner_messages")]
    assert ("runner", "Approved with your note") in said
    [thread] = _rows(repo, "planner_threads")
    assert thread["archived"] is not None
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
        ({"points": [INFO], "proposals": [PLAN, MERGE]}, True, "it repeats another card: merge F7"),
        ("{not json", True, "its points weren't read (the reply's json block was not read: "),
    ],
)
@pytest.mark.usefixtures("fake_model")
def test_a_plan_approved_with_a_note_that_needs_the_owner_waits_with_why(
    repo, monkeypatch, block, drafts, why
):
    """ADR 67 item 2: `build_hold`'s reasons."""
    monkeypatch.setattr(planner_job, "auto_merge", lambda *a: "F7 has drafts on plan/f7")
    _built(repo, monkeypatch, block, NOTE, drafts=drafts)
    assert _approvals(repo) == []
    [item] = _planning(repo)
    assert item["resolved"] is None
    text = str(item["text"])
    assert text.startswith(planner.NOTE_ITEM)
    head = "The lead worked your note into F7: your answers are wanted. · held for you: "
    assert text.startswith(head + why)


def _answers(repo: Path, monkeypatch, *, ok: bool = True) -> list[str]:
    """The lead answers each job with F7's plan, drafted anew; the prompts it was given."""
    prompts: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append(job.prompt)
        card = repo_ / ".softfield" / "cards" / "f7-one-queue.md"
        card.write_text(card.read_text() + f"- Plan {len(prompts)}.\n")
        block = json.dumps({"points": [INFO], "proposals": [PLAN]})
        text = f"Planned.\n```json\n{block}\n```" if ok else "it broke"
        return JobResult(ok=ok, text=text, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(notify, "to_owner", lambda name, words, path: None)
    return prompts


@pytest.mark.usefixtures("fake_model")
def test_a_later_message_on_the_thread_waits_for_approve_again(repo, monkeypatch):
    """ADR 67 item 4: the trust is for that press only."""
    _build_card(repo)
    prompts = _answers(repo, monkeypatch)
    _ask_from_the_dashboard(repo, "plan_message", "f7", json.dumps(NOTE))
    _run(repo)
    _ask_from_the_dashboard(repo, "plan_message", "f7", json.dumps({"text": "And bigger."}))
    _run(repo)
    approvals = [r for r in _rows(repo, "owner_requests") if r["kind"] == "approve_plan"]
    assert [r["value"] for r in approvals] == ["with-note"]
    assert [PLANNER_APPROVED in prompt for prompt in prompts] == [True, False]
    [item] = _planning(repo)
    assert item["text"] == "The lead answered your message on F7: your answers are wanted."


@pytest.mark.usefixtures("fake_model")
def test_a_failed_job_approves_nothing_and_the_desk_says_send_it_again(repo, monkeypatch):
    _build_card(repo)
    _answers(repo, monkeypatch, ok=False)
    _ask_from_the_dashboard(repo, "plan_message", "f7", json.dumps(NOTE))
    _run(repo)
    assert _approvals(repo) == []
    [item] = _planning(repo)
    assert item["text"] == "The lead couldn't answer your message on F7: send it again."


@pytest.mark.usefixtures("fake_model")
def test_a_note_answered_with_a_build_message_approves_as_the_note(repo, monkeypatch):
    """F450 D3: one reply, one approval."""
    _build_card(repo)
    prompts = _answers(repo, monkeypatch)
    build = {"text": "Ducks", "comments": {}, "build": True}
    _ask_from_the_dashboard(repo, "plan_message", "f7", json.dumps(build))
    _ask_from_the_dashboard(repo, "plan_message", "f7", json.dumps(NOTE))
    _run(repo)
    approvals = [r for r in _rows(repo, "owner_requests") if r["kind"] == "approve_plan"]
    assert [r["value"] for r in approvals] == ["with-note"]
    assert len(prompts) == 1 and PLANNER_APPROVED in prompts[0]
    assert PLANNER_BUILD not in prompts[0]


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


# --- the planning room: the owner's messages go first (ADR 20 items 1–3, f6-01) -------------

POINTS = [{"n": 1, "title": "One queue", "answer": "Yes, visible.", "action": "A ticket"}]


def _sent_while_writing(monkeypatch, repo: Path, *messages: tuple[str, str]) -> None:
    """Messages, each (thread, text), the owner sends while the lead writes its first reply:
    they wait for a later job, where ones queued before it starts share its reply (F267 D2).
    Call it after the fake Claude is in place."""
    inner = claude.run_claude
    waiting = list(messages)

    def run_claude(job, *args, **kwargs):
        while waiting and job.kind == "planner":
            _plan_message(repo, *waiting.pop(0))
        return inner(job, *args, **kwargs)

    monkeypatch.setattr(claude, "run_claude", run_claude)


def _planner_replies(
    monkeypatch,
    replies: list[str],
    events: list[tuple[str, str | None, datetime]],
    limited: datetime | None = None,
) -> None:
    """Headless Claude: a planner job answers with the next reply, in session s1 (a limit
    first, with ``limited``); a lead ticket writes its file."""

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        events.append((job.kind, resume, session.now()))
        if job.kind == "lead-ticket":
            _lead_writes(repo_, "lead")
            return JobResult(ok=True, text="", duration_s=1.0)
        if limited is not None and resume is None:
            raise UsageLimited(limited, session_id="s1")
        return JobResult(ok=True, text=replies.pop(0), duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)


def test_a_thread_with_replies_but_no_session_gives_the_lead_its_history(
    repo, fake_model, monkeypatch
):
    """Lead replies written outside a job (2026-10-07): the thread has no session, so the job
    is a new one whose prompt carries what was said up to the lead's last reply."""
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    thread = metrics.planner_thread(conn, project, "f7", THURSDAY.isoformat())["id"]
    metrics.add_planner_message(conn, thread, "owner", THURSDAY.isoformat(), "When is it?")
    metrics.add_planner_message(
        conn, thread, "lead", THURSDAY.isoformat(), "After F5.", points=POINTS
    )
    conn.commit()
    conn.close()
    _plan_message(repo, "f7", "Why so late?")
    prompts: list[tuple[str | None, str]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append((resume, job.prompt))
        return JobResult(ok=True, text=YES, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _sent_while_writing(monkeypatch, repo, ("f7", "And then?"))
    _run(repo)
    [(resume, first), (again, second)] = prompts
    assert resume is None and "When is it?" in first and "1. One queue: Yes, visible." in first
    assert "And then?" not in first  # queued after, not history
    assert first.count("Why so late?") == 1
    # F177 D2: the next reply starts fresh too, from the thread's history
    assert again is None and "When is it?" in second and "Why so late?" in second


def test_a_planner_jobs_prompt_says_where_the_work_stands(repo, fake_model, monkeypatch):
    """F21 D1: built by the runner as the job starts, for a new session and a resumed one."""
    _milestone_doc(repo, "f7-one-queue", "> **State:** planning · **Priority:** 3")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a card")
    _plan_message(repo, "f7", "When will the board be done?")
    prompts: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append(job.prompt)
        return JobResult(ok=True, text=YES, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _sent_while_writing(monkeypatch, repo, ("f7", "And then?"))
    _run(repo)
    assert len(prompts) == 2
    for prompt in prompts:
        assert "Where the work stands" in prompt and "In flight: nothing." in prompt
        assert "Ready: no ticket." in prompt and "- planning: F7\n" in prompt
        assert "No ticket has merged yet" in prompt
    assert prompts[0].index("Where the work stands") < prompts[0].index("When will the board")


def test_the_owners_messages_go_before_a_lead_ticket_and_continue_one_session(
    repo, fake_model, monkeypatch
):
    """f6-01's Done when: two messages, the second sent while the first is answered, and a
    ready lead ticket; each message has its job, and each reply is stored for the dashboard."""
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    _plan_message(repo, "f7", "Why one queue?")
    events: list[tuple[str, str | None, datetime]] = []
    good = f'My answer.\n\n```json\n{{"points": {json.dumps(POINTS)}}}\n```'
    _planner_replies(monkeypatch, [good, "Sorry, no block.", "Still none."], events)
    _sent_while_writing(monkeypatch, repo, ("f7", "And the switches?"))
    report = _run(repo)
    assert [(kind, resume) for kind, resume, _ in events] == [
        ("planner", None),  # a new thread starts a session
        ("planner", None),  # F177 D2: the next message starts fresh, never resumes
        ("planner", "s1"),  # F480 D8: the one with no block is asked for again
        ("lead-ticket", None),
    ]
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-lead", "done")]
    [thread] = _rows(repo, "planner_threads")
    assert (thread["card"], thread["session_id"]) == ("f7", "s1")
    owner_1, reply, owner_2, broken = _messages(repo)
    assert [m["author"] for m in (owner_1, reply, owner_2, broken)] == [
        "owner",
        "lead",
        "owner",
        "lead",
    ]
    assert reply["text"] == "My answer." and json.loads(str(reply["points"])) == POINTS
    assert json.loads(str(reply["proposals"])) == []
    assert broken["points"] is None and broken["proposals"] is None
    assert str(broken["text"]).startswith("Sorry, no block.\n\n")
    assert "no json block" in str(broken["text"])
    *planner_jobs, resent = [j for j in _rows(repo, "jobs") if j["role"] == "planner"]
    assert [reply["job_id"], broken["job_id"]] == [j["id"] for j in planner_jobs]
    rows = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert [r["reason"] for r in rows] == ["your message on F7"] * 2
    assert all(r["done"] is not None for r in rows)
    # the second row shows as being written while its reply is asked for again
    assert [r["started_job"] for r in rows] == [planner_jobs[0]["id"], resent["id"]]
    # Each reply waits for the owner's answers (ADR 20 item 9)
    [item] = [i for i in _rows(repo, "owner_items") if i["kind"] == "planning"]
    assert (item["subject"], item["resolved"]) == ("f7", None)
    assert "F7" in str(item["text"])


def test_at_80_percent_a_planner_job_and_a_lead_ticket_both_run_at_once(
    repo, fake_model, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 20 item 2, ADR 50 item 3: the 5-hour mark holds neither."""
    _claude_at(repo, 0.80)
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    _plan_message(repo, "general", "An idea for the line.")
    events: list[tuple[str, str | None, datetime]] = []
    _planner_replies(monkeypatch, ['Noted.\n```json\n{"points": []}\n```'], events)
    report = _run(repo)
    [(planner_kind, _, planned_at), (lead_kind, _, led_at)] = events
    assert (planner_kind, lead_kind) == ("planner", "lead-ticket")
    assert planned_at == THURSDAY  # at once, at 80%
    assert led_at == THURSDAY  # no park at the mark
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-lead", "done")]
    [thread] = _rows(repo, "planner_threads")
    assert thread["card"] == "general"
    [planner_job] = [j for j in _rows(repo, "jobs") if j["role"] == "planner"]
    assert planner_job["milestone_id"] is None  # the general thread is no milestone


def test_a_planner_job_at_a_hard_limit_parks_its_row_and_the_message_waits(
    repo, fake_model, fake_clock, monkeypatch
):
    resets = THURSDAY + timedelta(hours=1)
    _plan_message(repo, "f7", "Why one queue?")
    events: list[tuple[str, str | None, datetime]] = []
    _planner_replies(monkeypatch, ['Here.\n```json\n{"points": []}\n```'], events, limited=resets)
    _run(repo)
    assert [(kind, resume, at > resets) for kind, resume, at in events] == [
        ("planner", None, False),
        ("planner", "s1", True),  # after the reset, in the session the limit stopped
    ]
    [first, second] = [j for j in _rows(repo, "jobs") if j["role"] == "planner"]
    assert (first["outcome"], first["note"]) == ("failed", "parked")
    [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert row["done"] is not None and row["started_job"] == second["id"]
    assert [m["author"] for m in _messages(repo)] == ["owner", "lead"]  # one reply
    assert _state(repo).queued == {} and _state(repo).interrupted == {}


def test_a_planner_jobs_drafts_land_on_the_cards_plan_branch_never_on_main(
    repo, fake_model, monkeypatch
):
    """f6-02's Done when (f6 D4): the job drafts on plan/<card>, the runner commits it there
    and goes back to main; what it wrote outside the drafts' folders is dropped. The next job
    finds its drafts there; the general thread gets no branch."""
    _plan_message(repo, "f7", "Draft the room.")
    main_before = git(repo, "rev-parse", "main").strip()
    seen: list[tuple[str, tuple[str, ...]]] = []
    proposal = {
        "id": "f7-adr",
        "kind": "adr",
        "title": "The room",
        "path": ".softfield/adr/21-room.md",
        "key_points": [{"n": 1, "title": "One room", "text": "Async.", "flag": False}],
    }
    block = json.dumps({"points": POINTS, "proposals": [proposal]})

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        on = git(repo_, "branch", "--show-current").strip()
        seen.append((on, job.allowed_tools))
        if "Now the tickets." not in job.prompt and "Draft the room." in job.prompt:
            (repo_ / ".softfield" / "adr").mkdir(parents=True, exist_ok=True)
            (repo_ / ".softfield" / "adr" / "21-room.md").write_text("# ADR 21: The room\n")
            (repo_ / "coucou" / "thing.py").write_text("changed outside the drafts\n")
            (repo_ / "stray.py").write_text("STRAY = 1\n")
            (repo_ / ".softfield" / "tasks" / "ready").mkdir(parents=True, exist_ok=True)
            (repo_ / ".softfield" / "tasks" / "ready" / "f5-01-other.md").write_text("another's\n")
        elif job.prompt.count("Now the tickets."):
            assert (repo_ / ".softfield" / "adr" / "21-room.md").is_file()  # its earlier drafts
            later = repo_ / ".softfield" / "tasks" / "later"
            later.mkdir(parents=True, exist_ok=True)
            (later / "f7-01-room.md").write_text("a ticket\n")
            # A replan's edit to its card's own ready ticket is a draft too (f6-13)
            (repo_ / ".softfield" / "tasks" / "ready" / "f7-02-ready.md").write_text(
                "a ready ticket\n"
            )
        reply = f"Drafted.\n```json\n{block}\n```"
        return JobResult(ok=True, text=reply, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _sent_while_writing(monkeypatch, repo, ("f7", "Now the tickets."), ("general", "An idea."))
    report = _run(repo)
    # ADR 33: no `git diff`, whose --no-index reads any file, beside the web
    reads = ("Bash(git log:*)", "Bash(git show:*)")
    edits = tuple(
        f"Edit({glob})"
        for glob in (
            "docs/**",
            ".softfield/cards/**",
            ".softfield/adr/**",
            ".softfield/tasks/later/**",
            ".softfield/tasks/ready/f7-*",
        )
    )
    # the check Approve runs, for the drafts' tickets (2026-10-12: F75's approval was refused
    # twice and F71's would have been, for tickets the planner had no way to check)
    check = "Bash(softfield check-tickets:*)"
    # ADR 28: every planner job may look at the database and the dashboard's pages, read-only
    drafts = (*edits, *reads, LOOK, check, "Bash(git checkout plan/f7:*)")
    assert [(on, tools[-len(drafts) :]) for on, tools in seen[:2]] == [("plan/f7", drafts)] * 2
    [(on, general)] = seen[2:]
    talks = (*reads, LOOK)
    assert on == "main" and general[-len(talks) :] == talks  # the general thread only talks
    assert not [tool for tool in general if tool.startswith(("Edit", "Write", "Bash(git checkout"))]
    assert check not in general
    # ADR 33: every planner job has the web, and reads scoped instead of anywhere
    for _, tools in seen:
        assert {"WebSearch", "WebFetch"} <= set(tools)
        assert not {"Read", "Glob", "Grep"} & set(tools)
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    # Main has none of it; the plan branch has the drafts and nothing else
    assert not (repo / ".softfield" / "adr" / "21-room.md").exists()
    assert not (repo / ".softfield" / "tasks" / "later" / "f7-01-room.md").exists()
    assert not (repo / "stray.py").exists()
    touched = git(
        repo, "log", "--format=%H", f"{main_before}..main", "--", ".softfield/adr", "tasks"
    )
    assert touched == ""
    changed = git(repo, "diff", "--name-only", "main...plan/f7").split()
    assert changed == [
        ".softfield/adr/21-room.md",
        ".softfield/tasks/later/f7-01-room.md",
        ".softfield/tasks/ready/f7-02-ready.md",
    ]
    assert git(repo, "show", "plan/f7:.softfield/adr/21-room.md") == "# ADR 21: The room\n"
    # Committed by the runner, one commit per job, on Claude's behalf
    commits = git(repo, "log", "--format=%s|%(trailers:key=Agent,valueonly)", "main..plan/f7")
    subjects = [line for line in commits.splitlines() if line.strip()]
    assert [line.split("|")[1] for line in subjects] == ["claude-headless"] * 2
    assert all(line.startswith("planner F7 drafts|") for line in subjects)  # F312 D1
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    [note] = [n for n in report.notes if "outside its drafts" in n]
    assert "coucou/thing.py" in note and "stray.py" in note and "f5-01-other.md" in note
    assert git(repo, "branch", "--list", "plan/general") == ""
    [reply, *_] = [m for m in _messages(repo) if m["author"] == "lead"]
    assert json.loads(str(reply["proposals"])) == [proposal]


def test_a_planner_job_rebuilds_a_plan_branch_that_clashes_with_main(repo, fake_model, monkeypatch):
    """F139-F1: plan/f133 and four others left main before F139's move and got it as one
    commit; merged with main they clashed, so nothing could repair or approve them."""
    clashing_plan(repo)
    old_tip = git(repo, "rev-parse", "plan/f7").strip()
    _plan_message(repo, "f7", "Refresh it.")
    _planner_replies(monkeypatch, ['Here.\n```json\n{"points": []}\n```'], [])
    report = _run(repo)
    assert git(repo, "rev-parse", "superseded/plan-f7").strip() == old_tip
    assert planner.merged_tree(repo, "plan/f7") is not None  # merges cleanly with main
    assert [(c.path, c.word) for c in planner.plan_changes(repo, "f7")] == [
        (".softfield/cards/f7-one-queue.md", "changed"),
        (".softfield/tasks/later/f7-01-a.md", "added"),
    ]
    subjects = git(repo, "log", "--format=%s", "main..plan/f7").splitlines()
    assert subjects == ["planner f7#1: drafts (by Claude)"]  # F139's commit left out
    assert [n for n in report.notes if "plan/f7" in n and "rebuilt" in n]
    assert git(repo, "branch", "--show-current").strip() == "main"


def test_a_plan_branch_that_wont_replay_is_left_as_it_was(repo, fake_model, monkeypatch):
    clashing_plan(repo, replayable=False)
    tips = {ref: git(repo, "rev-parse", ref).strip() for ref in ("plan/f7", "main")}
    _plan_message(repo, "f7", "Refresh it.")
    _planner_replies(monkeypatch, ['Here.\n```json\n{"points": []}\n```'], [])
    report = _run(repo)
    assert git(repo, "rev-parse", "plan/f7").strip() == tips["plan/f7"]
    # main only gained the runner's own commits: none of the replayed draft
    assert not (repo / ".softfield" / "tasks" / "later" / "f7-01-a.md").exists()
    assert git(repo, "merge-base", "--is-ancestor", tips["main"], "main") == ""
    assert git(repo, "branch", "--list", "superseded/*") == ""
    assert "plan/f7 clashes with main: the planner drafted on it as it is." in report.notes
    assert git(repo, "status", "--porcelain") == ""


def test_a_card_job_that_drafts_nothing_leaves_no_plan_branch(repo, fake_model, monkeypatch):
    """D4: the branch is made at the thread's first proposal, not at its first message."""
    _plan_message(repo, "f7", "Why one queue?")
    _planner_replies(monkeypatch, ['Here.\n```json\n{"points": []}\n```'], [])
    _run(repo)
    assert git(repo, "branch", "--list", "plan/*") == ""
    assert git(repo, "branch", "--show-current").strip() == "main"


def test_a_planners_jobs_carry_the_sections_as_their_system_prompt(repo, fake_model, monkeypatch):
    """owner.md, then Authority, Plan, Planning room and Tickets, in the system prompt of every
    run of the session, never in its messages (ADR 41 item 2)."""
    _lead_docs(repo, monkeypatch)
    _plan_message(repo, "f7", "Why one queue?")
    seen: list[tuple[str | None, str, str]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        seen.append((resume, job.system, job.prompt))
        return JobResult(ok=True, text=YES, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _sent_while_writing(monkeypatch, repo, ("f7", "And the switches?"))
    _run(repo)
    [(new, system, first), (resumed, again, second)] = seen
    assert new is None and system.startswith(OWNER_MD) and again == system
    assert _headings(system) == ["Authority", "Plan", "Planning room", "Tickets"]
    assert "Why one queue?" in first and _headings(first) == []
    assert resumed is None and "And the switches?" in second  # F177 D2: fresh, never resumed
    assert _headings(second) == [] and "Low ceremony" not in second


def test_a_project_on_master_has_its_plans_drafted_from_it(on_master, fake_model, monkeypatch):
    repo = on_master
    _plan_message(repo, "f7", "Draft the room.")
    seen: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        on = git(repo_, "branch", "--show-current").strip()
        seen.append(on)
        assert git(repo_, "merge-base", "--is-ancestor", "master", "HEAD") == ""  # caught up
        if on == "plan/f7":
            adr = repo_ / ".softfield" / "adr" / f"2{len(seen)}-room.md"
            adr.parent.mkdir(parents=True, exist_ok=True)
            adr.write_text("# ADR: The room\n")
        text = 'Here.\n```json\n{"points": []}\n```'
        return JobResult(ok=True, text=text, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _sent_while_writing(monkeypatch, repo, ("f7", "Now again."), ("f8", "Only a question."))
    _run(repo)
    assert seen == ["plan/f7", "plan/f7", "plan/f8"]
    drafts = [".softfield/adr/21-room.md", ".softfield/adr/22-room.md"]
    assert git(repo, "diff", "--name-only", "master...plan/f7").split() == drafts
    assert [c.path for c in planner.plan_changes(repo, "f7")] == drafts
    assert planner.draft(repo, "f7", drafts[0]) == b"# ADR: The room\n"
    assert git(repo, "branch", "--list", "plan/f8") == ""  # it drafted nothing
    assert not (repo / drafts[0]).exists()
    _back_on_master(repo)


def test_a_mockup_a_planner_job_drew_without_listing_it_reaches_the_reply(
    repo, fake_model, monkeypatch
):
    """F152: the runner lists each mock-up page the job's drafts commit added or changed and
    no proposal names; not one it removed, nor a .css beside it, nor one already listed."""
    _plan_message(repo, "f7", "Draw it.")
    folder = repo / ".softfield" / "cards" / "f7-mockup"
    named = {
        "id": "b",
        "kind": "mockup",
        "title": "Its own",
        "path": ".softfield/cards/f7-mockup/b.html",
        "key_points": [{"n": 1, "title": "One page", "text": "Drawn.", "flag": False}],
    }

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if "Again." not in job.prompt:
            folder.mkdir(parents=True)
            (folder / "a.html").write_text("<title>The board</title>")
            (folder / "b.html").write_text("<title>Listed</title>")
            (folder / "a.css").write_text("body {}")
            block = json.dumps({"points": POINTS, "proposals": [named]})
        else:
            (folder / "a.html").write_text("<title>The board, again</title>")
            (folder / "b.html").unlink()
            block = json.dumps({"points": POINTS})
        reply = f"Drawn.\n```json\n{block}\n```"
        return JobResult(ok=True, text=reply, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _sent_while_writing(monkeypatch, repo, ("f7", "Again."))
    _run(repo)
    first, second = [
        json.loads(str(m["proposals"])) for m in _messages(repo) if m["author"] == "lead"
    ]
    a = ".softfield/cards/f7-mockup/a.html"
    assert [(p["path"], p["title"]) for p in first] == [
        (named["path"], "Its own"),
        (a, "The board"),
    ]
    assert [(p["kind"], p["path"], p["title"]) for p in second] == [
        ("mockup", a, "The board, again")
    ]


MERGE_F12 = {
    "id": "merge-f12",
    "kind": "merge",
    "title": "One queue, said twice",
    "path": ".softfield/cards/f12-queue-once.md",
    "into": "f10",
    "key_points": [{"n": 1, "title": "Notes", "text": "F12's notes go to F10.", "flag": False}],
}


def _twin_cards(repo: Path, ticket: bool = False) -> None:
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "f10-one-queue.md").write_text(
        "# Milestone F10: one queue\n\n> **State:** idea\n\n## Notes\nOne queue for all.\n"
    )
    (docs / "f12-queue-once.md").write_text(
        "# Milestone F12: queue once\n\n> **State:** idea\n\n## Notes\nA single line.\n"
    )
    if ticket:
        write_task(repo / ".softfield" / "tasks" / "later", "f12-01-a")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")


@pytest.mark.parametrize("thread", ["f12", "general"])
def test_a_merge_in_a_planner_reply_is_applied_at_once_by_the_lead(
    repo, fake_model, monkeypatch, thread
):
    """F49 D1: no Approve for a merge. One commit on main, by the lead; the stored proposal is
    applied, so the desk asks nothing."""
    _twin_cards(repo)
    head = git(repo, "rev-parse", "main").strip()
    _plan_message(repo, thread, "Same as F10?")
    block = json.dumps({"points": POINTS, "proposals": [MERGE_F12]})
    carried = 'On F10.\n```json\n{"points": []}\n```'
    events: list[tuple[str, str | None, datetime]] = []
    _planner_replies(monkeypatch, [f"Yes.\n```json\n{block}\n```", carried], events)
    _run(repo)
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    assert not (repo / ".softfield" / "cards" / "f12-queue-once.md").exists()
    # f49-03: the lead carries on on F10's thread with F12's note, in the same run
    assert [kind for kind, _, _ in events] == ["planner", "planner"]
    [kept] = [t for t in _rows(repo, "planner_threads") if t["card"] == "f10"]
    said = [(m["author"], m["text"]) for m in _messages(repo) if m["thread_id"] == kept["id"]]
    assert said == [
        ("lead", "Merged F12 here: queue once"),
        ("owner", "From F12, merged here:\nA single line."),
        ("lead", "On F10."),
    ]
    doc = (repo / ".softfield" / "cards" / "f10-one-queue.md").read_text()
    assert "### From F12: queue once (merged by the lead on " in doc and "A single line." in doc
    log = git(repo, "log", "--format=%s|%(trailers:key=Agent,valueonly)", f"{head}..main")
    merges = [line for line in log.splitlines() if "merged into" in line]
    assert merges == ["F12 merged into F10|claude-headless"]
    [reply] = [m for m in _messages(repo) if m["text"] == "Yes."]
    assert json.loads(str(reply["proposals"])) == [{**MERGE_F12, "applied": True}]
    pointer = [m for m in _messages(repo) if "The lead merged F12 into F10" in str(m["text"])]
    assert len(pointer) == 1
    # F63 (2026-10-08): the owner hasn't read the answer yet, so the thread stays on the desk
    [found] = [t for t in _rows(repo, "planner_threads") if t["card"] == thread]
    assert found["archived"] is None
    assert [m["text"] for m in _messages(repo) if m["thread_id"] == found["id"]][-1] == "Yes."


def test_the_kept_threads_next_jobs_read_the_duplicates_thread(repo, fake_model, monkeypatch):
    """F49 D4: F10's next prompt holds F12's history once; F177 D2: no session remembers it,
    so the one after holds it too."""
    _twin_cards(repo)
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    kept = metrics.planner_thread(conn, project, "f10", THURSDAY.isoformat())["id"]
    metrics.add_planner_message(conn, kept, "owner", THURSDAY.isoformat(), "One queue?")
    metrics.add_planner_message(conn, kept, "lead", THURSDAY.isoformat(), "Yes.")
    metrics.set_thread_session(conn, kept, "s0")
    conn.commit()
    conn.close()
    _plan_message(repo, "f12", "The queue, said once more")
    merge = {**MERGE_F12, "summary": "Asked for one queue."}
    block = json.dumps({"points": POINTS, "proposals": [merge]})
    replies = [f"Same.\n```json\n{block}\n```", YES, YES]
    prompts: list[tuple[str | None, str]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append((resume, job.prompt))
        session = "s1" if resume is None else resume
        return JobResult(ok=True, text=replies.pop(0), duration_s=1.0, session_id=session)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _run(repo)
    _plan_message(repo, "f10", "And then?")
    _run(repo)
    [(_, on_f12), (resumed, carried), (again, later)] = prompts
    assert "From F12's thread, merged here:" not in on_f12
    assert resumed is None and carried.count("From F12's thread, merged here:") == 1
    assert "One queue?" in carried  # F177 D2: the thread's own history, no resume
    assert carried.count("The queue, said once more") == 1  # the history, not this message
    assert carried.index("From F12's thread") < carried.index("From F12, merged here:")
    assert again is None and later.count("From F12's thread, merged here:") == 1
    assert later.count("The queue, said once more") == 1


def test_a_merge_the_runner_cant_apply_waits_for_the_owner(repo, fake_model, monkeypatch):
    """F49 D2: the duplicate has a ticket, so it isn't merged away; the reply says why."""
    _twin_cards(repo, ticket=True)
    head = git(repo, "rev-parse", "main").strip()
    _plan_message(repo, "general", "Same as F10?")
    block = json.dumps({"points": POINTS, "proposals": [MERGE_F12]})
    _planner_replies(monkeypatch, [f"Yes.\n```json\n{block}\n```"], [])
    _run(repo)
    assert "merged into" not in git(repo, "log", "--format=%s", f"{head}..main")
    assert (repo / ".softfield" / "cards" / "f12-queue-once.md").is_file()
    [reply] = [m for m in _messages(repo) if m["author"] == "lead"]
    assert json.loads(str(reply["proposals"])) == [MERGE_F12]
    # F207 D2: the text is the lead's short summary, so the runner's word is a point, not text
    *_, said = json.loads(str(reply["points"]))
    assert said["n"] == len(POINTS) + 1 and said["title"].startswith("The runner didn't apply")
    assert "F12 has tickets" in said["answer"] and "waits for your Approve" in said["action"]
    assert "F12 has tickets" not in str(reply["text"])


F12_DOC = ".softfield/cards/f12-queue-once.md"


def _titled(title: object) -> str:
    return f"Here.\n```json\n{json.dumps({'points': POINTS, 'title': title})}\n```"


def _naming_commits(repo: Path, head: str) -> list[str]:
    log = git(repo, "log", "--format=%H|%s|%(trailers:key=Agent,valueonly)", f"{head}..main")
    lines = [line.split("|") for line in log.splitlines()]  # a trailer's value adds blank lines
    return ["|".join(parts) for parts in lines if parts[1:2] and parts[1].endswith(" named")]


def test_a_title_in_the_reply_names_an_idea_card_in_a_commit_of_its_own(
    repo, fake_model, monkeypatch
):
    """F31 D7: the lead's `title` rewrites the card's heading on main and its board row; the
    file and the key stay, and the heading is the only line of main that changes."""
    _twin_cards(repo)
    before = (repo / F12_DOC).read_text()
    head = git(repo, "rev-parse", "main").strip()
    _plan_message(repo, "f12", "What about it?")
    _planner_replies(monkeypatch, [_titled("The queue, shown once")], [])
    report = _run(repo)
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    doc = (repo / F12_DOC).read_text()
    assert doc == before.replace(
        "# Milestone F12: queue once\n", "# Milestone F12: The queue, shown once\n"
    )
    assert sorted(p.name for p in (repo / ".softfield" / "cards").glob("f12*")) == [
        "f12-queue-once.md"
    ]
    [commit] = _naming_commits(repo, head)
    sha, subject, agent = commit.split("|")
    assert (subject, agent) == ("F12 named", "claude-headless")  # F312 D1: the trailer says who
    assert git(repo, "show", "--format=", "--name-only", sha).split() == [F12_DOC]
    assert git(repo, "show", "--format=", "--numstat", sha).split() == ["1", "1", F12_DOC]
    # No other card moved
    cards = git(repo, "diff", "--name-only", head, "main", "--", ".softfield/cards")
    assert cards.split() == [F12_DOC]
    [row] = [m for m in _rows(repo, "milestones") if m["key"] == "f12-queue-once"]
    assert row["title"] == "The queue, shown once"
    assert not [m for m in _rows(repo, "milestones") if m["key"] == "f12"]  # the key stays
    assert not [n for n in report.notes if "title" in n]
    [reply] = [m for m in _messages(repo) if m["author"] == "lead"]
    assert json.loads(str(reply["points"])) == POINTS and reply["text"] == "Here."


@pytest.mark.parametrize(
    ("state", "title", "note"),
    [
        ("ready", "The queue, shown once", None),  # not an idea: ignored
        ("planning", "The queue, shown once", None),
        ("idea", "x" * 81, "at most 80 characters"),
        ("idea", "Once\nand again", "one line"),
        # A title can't set the card: its state, what it waits for
        ("idea", "**State:** done", "can't be F12's heading"),
        ("idea", "After: f10 signed off", "can't be F12's heading"),
    ],
)
def test_a_title_changes_nothing_on_another_card_or_when_it_cant_be_a_heading(
    repo, fake_model, monkeypatch, state, title, note
):
    _twin_cards(repo)
    path = repo / F12_DOC
    path.write_text(path.read_text().replace("**State:** idea", f"**State:** {state}"))
    git(repo, "commit", "-q", "--allow-empty", "-am", "state")
    before = path.read_text()
    head = git(repo, "rev-parse", "main").strip()
    _plan_message(repo, "f12", "What about it?")
    _planner_replies(monkeypatch, [_titled(title)], [])
    report = _run(repo)
    assert path.read_text() == before
    assert _naming_commits(repo, head) == []
    assert git(repo, "status", "--porcelain") == ""
    assert not [m for m in _rows(repo, "milestones") if m["title"] == title]
    said = [n for n in report.notes if "title" in n]
    assert (said == []) if note is None else (len(said) == 1 and note in said[0])
    # The reply is read all the same: a title never costs the owner their points
    [reply] = [m for m in _messages(repo) if m["author"] == "lead"]
    assert json.loads(str(reply["points"])) == POINTS


def test_a_title_on_the_general_thread_or_a_card_without_a_doc_is_ignored(
    repo, fake_model, monkeypatch
):
    _twin_cards(repo)
    head = git(repo, "rev-parse", "main").strip()
    _plan_message(repo, "general", "An idea.")
    _plan_message(repo, "f7", "And this one?")
    _planner_replies(monkeypatch, [_titled("A title"), _titled("A title")], [])
    _run(repo)
    assert _naming_commits(repo, head) == []
    assert git(repo, "diff", "--name-only", head, "main", "--", ".softfield/cards") == ""


def test_a_reply_that_merges_its_card_away_names_nothing(repo, fake_model, monkeypatch):
    """The merge removes the duplicate first: there is no heading left to rewrite."""
    _twin_cards(repo)
    head = git(repo, "rev-parse", "main").strip()
    _plan_message(repo, "f12", "Same as F10?")
    block = json.dumps({"points": POINTS, "proposals": [MERGE_F12], "title": "Queue once"})
    carried = 'On F10.\n```json\n{"points": []}\n```'  # f49-03: the lead carries on there
    _planner_replies(monkeypatch, [f"Yes.\n```json\n{block}\n```", carried], [])
    _run(repo)
    assert not (repo / F12_DOC).exists()
    assert _naming_commits(repo, head) == []
    assert (
        "# Milestone F10: one queue\n"
        in (repo / ".softfield" / "cards" / "f10-one-queue.md").read_text()
    )


# --- one job answers every message waiting on its thread (F267 D2) ------------------------


def _commented_message(repo: Path, thread: str, text: str, comment: str) -> None:
    value = json.dumps({"text": text, "comments": {"1": comment}})
    _ask_from_the_dashboard(repo, "plan_message", thread, value)


def _planner_rows(repo: Path) -> dict[str, dict[str, object]]:
    """The planner rows by thread and request number, ``f7#1``."""
    return {str(r["subject"]): r for r in _rows(repo, "work_queue") if r["kind"] == "planner"}


def _prompts(monkeypatch, *, ok: bool = True) -> list[str]:
    """A headless Claude that keeps each planner job's prompt."""
    said: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        said.append(job.prompt)
        text = 'Yes.\n```json\n{"points": []}\n```' if ok else "timed out"
        return JobResult(ok=ok, text=text, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return said


def test_every_message_waiting_on_a_thread_gets_one_reply(repo, fake_model, monkeypatch):
    for n, word in enumerate(("first", "second", "third"), 1):
        _commented_message(repo, "f7", f"The {word} note.", f"comment {n}")
    said = _prompts(monkeypatch)
    _run(repo)
    [prompt] = said
    wanted = [
        "3 messages, in the order sent",
        "The first note.",
        "On your point 1: comment 1",
        "The second note.",
        "On your point 1: comment 2",
        "The third note.",
        "On your point 1: comment 3",
    ]
    places = [prompt.index(words) for words in wanted]
    assert places == sorted(places)
    assert [m["author"] for m in _messages(repo)] == ["owner"] * 3 + ["lead"]
    rows = _planner_rows(repo)
    assert len(rows) == 3 and all(r["done"] is not None for r in rows.values())
    assert _state(repo).queued == {}


def test_a_look_and_another_threads_message_stay_queued(repo, fake_model, monkeypatch):
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    thread = metrics.planner_thread(conn, project, "f7", THURSDAY.isoformat())["id"]
    message = metrics.add_planner_message(
        conn, thread, "runner", THURSDAY.isoformat(), "f7-01-x blocked."
    )
    look = planner.look_subject("f7", message)
    _plan_message(repo, "f7", "Mine.")
    _plan_message(repo, "f8", "Elsewhere-9.")
    metrics.queue_job(conn, project, "planner", look, "a look", session.now().isoformat())
    conn.commit()
    conn.close()
    said = _prompts(monkeypatch)
    _run(repo)
    assert len(said) == 3  # a job each
    assert not [p for p in said if "messages, in the order sent" in p]
    asked = [p.split("The owner's message:")[1] for p in said]
    [mine] = [words for words in asked if "Mine." in words]
    assert "Elsewhere-9." not in mine and "f7-01-x blocked." not in mine


@pytest.mark.parametrize("how", ["started", "held"])
def test_a_row_already_started_or_held_for_a_limit_isnt_joined(
    repo, fake_model, fake_clock, monkeypatch, how
):
    _plan_message(repo, "f7", "The first.")
    said = _prompts(monkeypatch)
    _run(repo)
    [first_job] = [j for j in _rows(repo, "jobs") if j["role"] == "planner"]
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    held_until = session.now() + timedelta(hours=1)
    for text in ("Fresh.", "Set aside."):  # the newer one is the one set aside
        value = json.dumps({"text": text, "comments": {}})
        asked = metrics.add_request(
            conn, project, "plan_message", "f7", value, session.now().isoformat()
        )
        metrics.finish_request(conn, asked, session.now().isoformat(), "queued for the lead")
        subject = planner.row_subject("f7", asked)
        row = metrics.queue_job(conn, project, "planner", subject, text, session.now().isoformat())
    if how == "started":  # ``row`` is the set-aside one's
        conn.execute("UPDATE work_queue SET started_job = ? WHERE id = ?", (first_job["id"], row))
    else:
        until = held_until.isoformat()
        conn.execute("UPDATE work_queue SET not_before = ? WHERE id = ?", (until, row))
    conn.commit()
    conn.close()
    del said[:]
    # a restart tries every parked row again at once: keep the held one held; and a parked row
    # holds every job for Claude, so the hold is off here for the other one to run beside it
    monkeypatch.setattr(session, "_queue_parked", lambda s, at: None)
    monkeypatch.setattr(planner_job, "claude_hold", lambda s, at: None)
    _run(repo)
    fresh = said[0].split("The owner's message:")[1]
    assert "Fresh." in fresh and "Set aside." not in fresh


def test_a_failed_job_says_send_again_once_and_closes_the_joined_rows(
    repo, fake_model, monkeypatch
):
    _plan_message(repo, "f7", "One?")
    _plan_message(repo, "f7", "Two?")
    said = _prompts(monkeypatch, ok=False)
    _run(repo)
    assert len(said) == 1
    [reply] = [m for m in _messages(repo) if m["author"] == "lead"]
    assert "send the message again" in str(reply["text"])
    assert all(r["done"] is not None for r in _planner_rows(repo).values())


def test_a_resumed_job_closes_only_the_messages_its_session_saw(
    repo, fake_model, fake_clock, monkeypatch
):
    """A limit stops the job mid-way: its session resumes with another prompt, so a note added
    meanwhile is answered by a job of its own."""
    resets = THURSDAY + timedelta(hours=1)
    _plan_message(repo, "f7", "One?")
    _plan_message(repo, "f7", "Two?")
    runs: list[tuple[str | None, str]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        runs.append((resume, job.prompt))
        if len(runs) == 1:
            _plan_message(repo, "f7", "Late?")
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text='Yes.\n```json\n{"points": []}\n```', duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _run(repo)
    [(_, first), (resumed, _), (fresh, late)] = runs
    assert "One?" in first and "Two?" in first and "Late?" not in first
    assert resumed == "s1" and fresh is None
    assert "Late?" in late.split("The owner's message:")[1]
    assert "Two?" not in late.split("The owner's message:")[1]
    assert [m["author"] for m in _messages(repo)].count("lead") == 2
    assert all(r["done"] is not None for r in _planner_rows(repo).values())
    assert _state(repo).queued == {}


def test_a_skipped_reply_keeps_the_messages_it_joined(repo, fake_model, monkeypatch):
    """The owner skips a reply to two messages (F381): the other thread goes first, and the
    second message waits with the first instead of taking a job, and a reply, of its own."""
    _plan_message(repo, "f7", "One?")
    _plan_message(repo, "f7", "Two?")
    _plan_message(repo, "f8", "Elsewhere?")
    runs: list[tuple[str | None, str]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        runs.append((resume, log_path.name.split("-")[2].split(".")[0]))
        if len(runs) == 1:
            log_path.write_text('{"type": "system", "subtype": "init", "session_id": "s1"}\n')
            raise Skipped
        return JobResult(ok=True, text='Yes.\n```json\n{"points": []}\n```', duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _run(repo)
    assert runs == [(None, "f7#1"), (None, "f8#3"), ("s1", "f7#1")]
    assert [m["author"] for m in _messages(repo)].count("lead") == 2  # one a thread
    assert all(r["done"] is not None for r in _planner_rows(repo).values())
    assert _state(repo).queued == {}


def test_a_failed_planner_job_says_so_on_the_thread(repo, fake_model, monkeypatch):
    _plan_message(repo, "f7", "Why one queue?")

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        return JobResult(ok=False, text="timed out", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _run(repo)
    _, reply = _messages(repo)
    assert reply["author"] == "lead" and reply["points"] is None
    assert reply["text"] == "(the lead's job failed (timed out): send the message again.)"
    [thread] = _rows(repo, "planner_threads")
    assert thread["session_id"] is None  # nothing to resume
    [item] = [i for i in _rows(repo, "owner_items") if i["kind"] == "planning"]
    assert item["text"] == "The lead couldn't answer your message on F7: send it again."


# --- a reply the runner can't read is asked for once more (F480 D8) --------------------------


def _block(**block: object) -> str:
    return f"Here.\n```json\n{json.dumps(block)}\n```"


RESENT = _block(points=[INFO], proposals=[PLAN], title="One queue")
NOT_JSON = 'Here.\n```json\n{"points": [],}\n```'
NO_KEY_POINTS = _block(points=[INFO], proposals=[{**PLAN, "key_points": None}])


def _says(
    repo: Path, monkeypatch, *replies: str | JobResult | Exception, session_id: str | None = "s1"
) -> list[tuple[ClaudeJob, str | None, str]]:
    """The lead says ``replies`` in turn, the last one from then on; each job it was given, its
    resumed session and the branch it ran on."""
    jobs: list[tuple[ClaudeJob, str | None, str]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        jobs.append((job, resume, git(repo_, "branch", "--show-current").strip()))
        said = replies[min(len(jobs), len(replies)) - 1]
        if isinstance(said, Exception):
            raise said
        if isinstance(said, JobResult):
            return said
        return JobResult(ok=True, text=said, duration_s=1.0, session_id=session_id)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return jobs


def _session_notes(repo: Path) -> str:
    reports = (repo / ".softfield/var/sessions").glob("*.md")
    return "".join(r.read_text(encoding="utf-8") for r in reports)


@pytest.mark.parametrize(
    ("broken", "fault"),
    [
        (NOT_JSON, "it is not JSON"),
        (NO_KEY_POINTS, "proposal plan has no list of key_points"),
        ("All words, no block.", "the reply has no json block"),
    ],
)
@pytest.mark.usefixtures("fake_model")
def test_a_reply_that_cant_be_read_is_asked_for_again_and_the_second_is_stored(
    repo, monkeypatch, broken, fault
):
    _build_card(repo)
    card = repo / ".softfield/cards/f7-one-queue.md"
    card.write_text("# Milestone F7: A queue\n\n> **State:** idea\n", encoding="utf-8")
    git(repo, "commit", "-q", "-am", "its heading")
    _plan_message(repo, "f7", "Why one queue?")
    jobs = _says(repo, monkeypatch, broken, RESENT)
    _run(repo)
    [(first, fresh, on_plan), (again, resumed, on_main)] = jobs
    assert (fresh, resumed) == (None, "s1")
    assert (on_plan, on_main) == ("plan/f7", "main")
    assert fault in again.prompt and "nothing else changed" in again.prompt
    assert again.model == first.model
    # it may read, and nothing else: no edit, no command, no web
    assert {tool.partition("(")[0] for tool in again.allowed_tools} <= {"Read", "Glob", "Grep"}
    [_, reply] = _messages(repo)
    assert reply["text"] == "Here."
    assert json.loads(str(reply["points"])) == [INFO]
    assert json.loads(str(reply["proposals"])) == [PLAN]
    assert "# Milestone F7: One queue\n" in card.read_text(encoding="utf-8")
    [written, _] = [j for j in _rows(repo, "jobs") if j["role"] == "planner"]
    assert reply["job_id"] == written["id"]
    assert "The planner's reply on f7#1 was asked for again: " in _session_notes(repo)
    assert fault in _session_notes(repo)
    assert git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize(
    "second",
    [
        "Still no block.",
        JobResult(ok=False, text="timed out", duration_s=1.0),
        UsageLimited(THURSDAY + timedelta(hours=1), session_id="s1"),
        UsageLimited(None, session_id="s1", certain=False),
    ],
    ids=["broken", "failed", "limit", "what looks like one"],
)
@pytest.mark.usefixtures("fake_model")
def test_a_second_reply_that_cant_be_used_leaves_the_first_with_its_note(
    repo, fake_clock, monkeypatch, second
):
    _build_card(repo)
    _plan_message(repo, "f7", "Why one queue?")
    jobs = _says(repo, monkeypatch, NOT_JSON, second)
    _run(repo)
    assert len(jobs) == 2  # no third turn, and no wait for a limit
    [_, reply] = _messages(repo)
    assert reply["points"] is None and reply["proposals"] is None
    assert str(reply["text"]).startswith(NOT_JSON)
    assert "the reply's json block was not read: it is not JSON" in str(reply["text"])


@pytest.mark.parametrize(("said", "session_id"), [(RESENT, "s1"), (NOT_JSON, None)])
@pytest.mark.usefixtures("fake_model")
def test_a_reply_that_reads_or_has_no_session_gets_no_second_turn(
    repo, monkeypatch, said, session_id
):
    _build_card(repo)
    _plan_message(repo, "f7", "Why one queue?")
    jobs = _says(repo, monkeypatch, said, session_id=session_id)
    _run(repo)
    assert len(jobs) == 1
    assert "asked for again" not in _session_notes(repo)


@pytest.mark.usefixtures("fake_model")
def test_a_build_message_whose_second_reply_reads_is_approved_as_the_first_would_be(
    repo, monkeypatch
):
    monkeypatch.setattr(notify, "to_owner", lambda name, words, path: None)
    first = {"text": "Ducks", "comments": {}, "build": True}
    _build_card(repo)
    _ask_from_the_dashboard(repo, "plan_message", "f7", json.dumps(first))

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if resume is None:
            card = repo_ / ".softfield" / "cards" / "f7-one-queue.md"
            card.write_text(card.read_text() + "- The plan.\n")
        text = NOT_JSON if resume is None else RESENT
        return JobResult(ok=True, text=text, duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _run(repo)
    assert _approvals(repo) == [("f7", "build")]
    assert _planning(repo) == []


def test_a_setups_reply_that_cant_be_read_is_asked_for_again(repo, fake_model, monkeypatch):
    _started_from_the_page(repo)
    jobs = _says(repo, monkeypatch, "Done, no block.", SETUP_REPLY, session_id="s9")
    _run(repo)
    [_, (again, resumed, branch)] = jobs
    assert (again.kind, resumed, branch) == ("setup", "s9", "main")
    assert {tool.partition("(")[0] for tool in again.allowed_tools} <= {"Read", "Glob", "Grep"}
    [reply] = _messages(repo)
    assert reply["text"] == "ADR 00 is drafted."
    assert [p["title"] for p in json.loads(str(reply["points"]))] == ["Flask"]
    assert "The setup's reply on m1 was asked for again: " in _session_notes(repo)


# --- a project started from the Projects page is set up by the lead (F122 D3, ADR 48) -------

ROOT = Path(__file__).resolve().parents[2]  # Softfield's own checkout, for the real guide
SETUP_TOOLS = (
    "Read",
    "Glob",
    "Grep",
    "Edit",
    "Write",
    *(
        f"Bash({c}:*)"
        for c in (
            "uv",
            "git status",
            "git diff",
            "git log",
            "git add",
            "git commit",
            "softfield check-all",
            "softfield doctor",
            "ss -ltn",
            "npm",
            "npx",
        )
    ),
)
SETUP_REPLY = (
    "ADR 00 is drafted.\n\n```json\n"
    + json.dumps(
        {
            "points": [
                {
                    "n": 1,
                    "title": "Flask",
                    "answer": "As you said.",
                    "action": "ADR 00 item 1",
                    "outcome": "info",
                    "proposal": "adr-00",
                }
            ],
            "proposals": [
                {
                    "id": "adr-00",
                    "kind": "adr",
                    "title": "ADR 00: Initial decisions",
                    "path": ".softfield/adr/00-initial.md",
                    "key_points": [{"n": 1, "title": "Flask", "text": "Built with Flask."}],
                }
            ],
        }
    )
    + "\n```"
)


SetupJobs = list[tuple[ClaudeJob, Path, str | None]]  # each job, its folder, its resumed session


def _sets_up(monkeypatch, jobs: SetupJobs, reply=SETUP_REPLY):
    """Headless Claude as the setup: it writes ADR 00 and the skeleton, commits, and replies."""

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        jobs.append((job, repo_, resume))
        (repo_ / ".softfield/adr").mkdir(exist_ok=True)
        (repo_ / ".softfield/adr/00-initial.md").write_text(f"# ADR 00\n\n{len(jobs)}\n")
        git(repo_, "add", "-A")
        git(repo_, "commit", "-q", "-m", "ADR 00 and the skeleton")
        return JobResult(ok=True, text=reply, duration_s=1.0, session_id="s9")

    monkeypatch.setattr(claude, "run_claude", run_claude)


def test_a_queued_setup_runs_the_lead_in_the_projects_folder_and_replies_on_m1(
    repo, fake_model, monkeypatch
):
    """F122 D3's Done when: Claude in the project's folder on main, with `prompts.SETUP` (the
    guide and the form's values) and ADR 48 item 4's tools exactly, on the planner's Opus; its
    reply is the lead's message on M1's thread, points and ADR 00's proposal, for the owner."""
    project = _started_from_the_page(repo)
    _lead_docs(repo, monkeypatch)
    guide = config.HOME / prompts.BOOTSTRAP_DOC
    guide.parent.mkdir(parents=True, exist_ok=True)
    guide.write_text((ROOT / prompts.BOOTSTRAP_DOC).read_text(encoding="utf-8"), encoding="utf-8")
    _lead_task(repo, "m1-01-lead")  # a being-set-up project runs nothing else
    jobs: SetupJobs = []
    _sets_up(monkeypatch, jobs)
    _run(repo)
    [(job, folder, resume)] = jobs
    assert (job.kind, job.model, folder, resume) == ("setup", "opus", repo, None)
    assert job.allowed_tools == SETUP_TOOLS
    for never in ("docker", "softfield accept", "softfield create"):
        assert never not in str(job.allowed_tools)
    assert "- Name: Bird log\n" in job.prompt and "- What it's built with: Flask\n" in job.prompt
    assert "- An app opened in a browser: yes\n" in job.prompt and IDEA in job.prompt
    assert "## From the Projects page" in job.prompt  # bootstrap.md, pasted in
    assert "first card's thread, this round" not in job.prompt  # the first round: no message
    assert "## ADRs" in job.system and "## Authority" in job.system
    [thread] = _rows(repo, "planner_threads")
    assert (thread["project_id"], thread["card"], thread["session_id"]) == (project, "m1", "s9")
    [reply] = _messages(repo)
    assert (reply["author"], reply["text"]) == ("lead", "ADR 00 is drafted.")
    assert [p["title"] for p in json.loads(str(reply["points"]))] == ["Flask"]
    [adr] = json.loads(str(reply["proposals"]))
    assert (adr["kind"], adr["path"]) == ("adr", ".softfield/adr/00-initial.md")
    [setup_job] = [j for j in _rows(repo, "jobs") if j["role"] == "setup"]
    assert reply["job_id"] == setup_job["id"]
    assert all(r["done"] is not None for r in _rows(repo, "work_queue"))
    [item] = [i for i in _rows(repo, "owner_items") if i["kind"] == "planning"]
    assert (item["subject"], item["resolved"]) == ("m1", None)
    assert "ADR 00 waits for your yes" in str(item["text"])
    assert (repo / ".softfield/tasks/ready/m1-01-lead.md").is_file()  # not run
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""


def test_the_owners_message_on_a_setting_up_project_runs_the_setup_again_with_it(
    repo, fake_model, monkeypatch
):
    """ADR 48 item 5: their answer is another round of the setup, in its session, carrying
    their words and comments; and a reply that isn't the JSON is kept as run_planner keeps one."""
    _started_from_the_page(repo)
    jobs: SetupJobs = []
    _sets_up(monkeypatch, jobs)
    _run(repo)
    _ask_from_the_dashboard(
        repo, "plan_message", "m1", json.dumps({"text": "Use SQLite.", "comments": {"1": "ok"}})
    )
    _sets_up(monkeypatch, jobs, reply="Done, no block.")
    _run(repo)
    [_, (job, _, resume), (again, _, resumed)] = jobs  # the last asks for the reply again
    assert job.kind == "setup" and resume == "s9"
    assert (again.kind, resumed) == ("setup", "s9") and "no json block" in again.prompt
    said = "The owner's message on the first card's thread, this round:\n\nUse SQLite."
    assert said in job.prompt
    assert "- On your point 1: ok" in job.prompt
    kinds = [(r["kind"], r["reason"]) for r in _rows(repo, "work_queue")]
    assert kinds == [("setup", "its setup"), ("setup", "your message on M1")]
    broken = _messages(repo)[-1]
    assert broken["author"] == "lead" and broken["points"] is None
    assert str(broken["text"]).startswith("Done, no block.") and "no json block" in str(
        broken["text"]
    )


def test_a_setups_reply_keeps_its_points_and_says_what_it_could_not_use(
    repo, fake_model, monkeypatch
):
    """F459 D2: a question's bad options cost only the buttons, and the session report says why,
    on a setup's reply as on a planner's."""
    _started_from_the_page(repo)
    point = {"n": 1, "title": "Which?", "answer": "Either.", "action": "Pick one."}
    asks = {**point, "outcome": "question", "options": [], "pick": 0}
    _sets_up(monkeypatch, [], reply=f"Hi.\n```json\n{json.dumps({'points': [asks]})}\n```")
    _run(repo)
    [reply] = _messages(repo)
    [kept] = json.loads(str(reply["points"]))
    assert kept["answer"] == "Either. (Its options couldn't be read.)"
    reports = (repo / ".softfield/var/sessions").glob("*.md")
    said = "".join(r.read_text(encoding="utf-8") for r in reports)
    assert "The setup's reply on m1: point 1's options are 2 to 4 of a label and a text." in said


def test_a_setups_message_with_a_file_tells_the_lead_to_open_it(repo, fake_model, monkeypatch):
    """F268 D6: a project being set up answers through its setup, which opens files too."""
    _started_from_the_page(repo)
    jobs: SetupJobs = []
    _sets_up(monkeypatch, jobs)
    _run(repo)
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        project = metrics.find_project(conn, _config(repo).project_name)
        assert project is not None
        file = metrics.OwnerFile("a.png", "image/png", b"\x89PNG")
        words = {"text": "Like this.", "comments": {}}
        asked = metrics.add_request_with_files(
            conn, project, "plan_message", "m1", words, [file], "2026-10-01T12:00:00+00:00"
        )
    finally:
        conn.close()
    _run(repo)
    [_, (job, _, _)] = jobs
    assert job.kind == "setup"
    assert "Like this.\n\nThe owner attached 1 file:\n" in job.prompt
    assert f"- .softfield/var/files/m1/{asked}-1-a.png (image/png, 4 bytes)\n" in job.prompt


def test_a_setup_that_left_work_uncommitted_or_its_adr_unlisted_is_settled_by_the_runner(
    repo, fake_model, monkeypatch
):
    """The folder stays a clean main, and ADR 00 always reaches the owner with its Approve."""
    _started_from_the_page(repo)
    unlisted = 'Here.\n```json\n{"points": []}\n```'

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        (repo_ / ".softfield/adr").mkdir(exist_ok=True)
        (repo_ / ".softfield/adr/00-initial.md").write_text("# ADR 00\n", encoding="utf-8")
        return JobResult(ok=True, text=unlisted, duration_s=1.0, session_id="s9")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _run(repo)
    assert git(repo, "status", "--porcelain") == ""
    assert "setup: what the lead left uncommitted" in git(repo, "log", "--format=%s")
    [reply] = _messages(repo)
    [adr] = json.loads(str(reply["proposals"]))
    assert (adr["id"], adr["kind"], adr["path"]) == (
        "adr-00",
        "adr",
        ".softfield/adr/00-initial.md",
    )


def test_a_setup_row_on_a_project_already_in_the_factory_is_done_without_a_job(
    repo, fake_model, monkeypatch
):
    """Only a project being set up runs setup jobs: the setup's tools (any edit, `uv`, a
    commit on main) never reach a live project's main; its late row is done, and said."""
    _started_from_the_page(repo, paused=None)
    jobs: SetupJobs = []
    _sets_up(monkeypatch, jobs)
    report = _run(repo)
    assert jobs == [] and _messages(repo) == []
    assert all(r["done"] is not None for r in _rows(repo, "work_queue"))
    assert any("isn't being set up" in note for note in report.notes)


# --- the weekly report (F59 D5, D6) ----------------------------------------------------------

WEDNESDAY = datetime(2026, 11, 4, 12, 0, tzinfo=UTC)  # the week of 2 Nov
NEXT_RESET = datetime(2026, 11, 9, 16, 0, tzinfo=UTC)  # the window that began on 2 Nov 16:00
REPORT_FILE = ".softfield/reports/2026-10-26.md"


def _the_factorys_own(repo: Path) -> None:
    """The repo is Softfield's: it holds runner/loop.py and factory_dashboard/app.py (F164 D2)."""
    for path in ("runner/loop.py", "factory_dashboard/app.py"):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the factory")


def _seven_day_read(repo: Path, at: datetime, resets_at: datetime, used: float = 0.02) -> None:
    """A reading of Claude's seven-day window, taken ``at``."""
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.add_usage_event(
            conn,
            "claude-opus",
            at.isoformat(),
            "reading",
            window="seven_day",
            value=used,
            resets_at=resets_at.isoformat(),
        )
    finally:
        conn.close()


def _writes_the_report(monkeypatch, jobs: list[ClaudeJob], text: str = "## The whole factory\n"):
    """Headless Claude as the report's lead: it writes the week's file (nothing, with no text)."""

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        jobs.append(job)
        if text:
            (repo_ / ".softfield/reports").mkdir(parents=True, exist_ok=True)
            (repo_ / REPORT_FILE).write_text(text)
        return JobResult(ok=True, text="Written.", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)


def _report_commit(repo: Path) -> list[str]:
    """The report's commit's files (the session's report may be committed after it)."""
    found = git(repo, "log", "--format=%H", "--grep=^Report for the week of 26 Oct$").split()
    assert len(found) == 1
    return git(repo, "show", "--name-only", "--format=", found[0]).split()


def _report_rows(repo: Path) -> list[dict[str, object]]:
    return [r for r in _rows(repo, "work_queue") if r["kind"] == "report"]


def _on_wednesday(repo: Path, monkeypatch) -> None:
    monkeypatch.setattr(session, "now", lambda: WEDNESDAY)
    _the_factorys_own(repo)
    _seven_day_read(repo, WEDNESDAY, NEXT_RESET)


def test_the_first_pick_after_the_weeks_reset_writes_the_week_before_once(
    repo, fake_model, monkeypatch
):
    """F59 D5, D6: the window reset after Monday 2 Nov and no report for 26 Oct: one `report`
    job, on the first agent `[roles] review` names, that may write only the reports' folder;
    the runner commits its file on main. A second pick that week, a restart's, queues nothing."""
    _on_wednesday(repo, monkeypatch)
    jobs: list[ClaudeJob] = []
    _writes_the_report(monkeypatch, jobs)
    _run(repo)
    [job] = jobs
    assert (job.kind, job.model) == ("report", "opus")  # no `[roles] report`: review's first
    assert [t for t in job.allowed_tools if t.startswith(("Edit", "Write"))] == [
        "Edit(.softfield/reports/*)"
    ]
    assert LOOK in job.allowed_tools
    assert REPORT_FILE in job.prompt and "### Numbers: The whole factory" in job.prompt
    assert "- `you`: " in job.prompt and "words of 4,000" in job.prompt  # f180-08
    [row] = _report_rows(repo)
    assert (row["subject"], row["done"] is not None) == ("2026-10-26", True)
    assert _report_commit(repo) == [REPORT_FILE]
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    [done] = [j for j in _rows(repo, "jobs") if j["role"] == "report"]
    assert done["outcome"] == "passed"
    _run(repo)  # the same week, a new session
    assert len(jobs) == 1 and len(_report_rows(repo)) == 1


@pytest.mark.parametrize("case", ["not reset yet", "written already", "another project"])
def test_no_report_is_queued_before_the_reset_once_written_or_outside_the_factory(
    repo, fake_model, monkeypatch, case
):
    at, resets = WEDNESDAY, NEXT_RESET
    if case == "not reset yet":  # Monday 2 Nov, before 16:00 UTC: the window of 26 Oct still
        at, resets = datetime(2026, 11, 2, 15, 0, tzinfo=UTC), datetime(2026, 11, 2, 16, tzinfo=UTC)
    monkeypatch.setattr(session, "now", lambda: at)
    if case != "another project":
        _the_factorys_own(repo)
    if case == "written already":
        (repo / ".softfield/reports").mkdir()
        (repo / REPORT_FILE).write_text("## The whole factory\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "the report")
    _seven_day_read(repo, at, resets)
    jobs: list[ClaudeJob] = []
    _writes_the_report(monkeypatch, jobs)
    _run(repo)
    assert jobs == [] and _report_rows(repo) == []


def test_a_report_job_that_wrote_nothing_commits_nothing_fails_and_isnt_queued_again(
    repo, fake_model, monkeypatch
):
    _on_wednesday(repo, monkeypatch)
    jobs: list[ClaudeJob] = []
    _writes_the_report(monkeypatch, jobs, text="")
    report = _run(repo)
    assert len(jobs) == 1 and "Report for" not in git(repo, "log", "--format=%s")
    [failed] = [j for j in _rows(repo, "jobs") if j["role"] == "report"]
    assert failed["outcome"] == "failed"
    assert any("wrote no report" in note for note in report.notes)
    _run(repo)  # once a week, even when it failed
    assert len(jobs) == 1 and len(_report_rows(repo)) == 1


def test_a_report_job_changes_nothing_but_its_file(repo, fake_model, monkeypatch):
    """Its tools allow only the reports' folder; what it left anywhere else is dropped."""
    _on_wednesday(repo, monkeypatch)
    jobs: list[ClaudeJob] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        jobs.append(job)
        (repo_ / ".softfield/reports").mkdir(parents=True, exist_ok=True)
        (repo_ / REPORT_FILE).write_text("## The whole factory\n")
        (repo_ / ".softfield/reports/2026-10-19.md").write_text("another week\n")
        (repo_ / "coucou" / "thing.py").write_text("x = 1\n")
        return JobResult(ok=True, text="Written.", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    report = _run(repo)
    assert _report_commit(repo) == [REPORT_FILE]
    assert git(repo, "status", "--porcelain") == ""
    assert not (repo / ".softfield/reports/2026-10-19.md").exists()
    assert any("outside its file" in note for note in report.notes)
    assert "NotImplementedError" in (repo / "coucou" / "thing.py").read_text()


def test_the_report_runs_on_the_agent_roles_report_names(repo, fake_model, monkeypatch):
    _on_wednesday(repo, monkeypatch)
    jobs: list[ClaudeJob] = []
    _writes_the_report(monkeypatch, jobs)
    cfg = replace(_config(repo), roles={**ROLES, "report": ("claude-sonnet",)})
    loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    [job] = jobs
    assert (job.kind, job.model) == ("report", "sonnet")


def test_the_report_runs_on_claudes_reserve(repo, fake_model, monkeypatch):
    """As a planner job (ADR 20 item 2): the week's reserve doesn't hold it."""
    _on_wednesday(repo, monkeypatch)
    _seven_day_read(repo, WEDNESDAY, NEXT_RESET, used=0.97)
    jobs: list[ClaudeJob] = []
    _writes_the_report(monkeypatch, jobs)
    _run(repo)
    assert len(jobs) == 1 and _report_rows(repo)[0]["done"] is not None


def test_a_report_parks_at_a_limit_and_runs_after_it(repo, fake_model, fake_clock, monkeypatch):
    """As a planner job: Claude's hold parks its row, and the queue runs it at the reset."""
    fake_clock[0] = WEDNESDAY
    _the_factorys_own(repo)
    _seven_day_read(repo, WEDNESDAY, NEXT_RESET)
    jobs: list[ClaudeJob] = []
    _writes_the_report(monkeypatch, jobs)
    holds = [waits.Hold(WEDNESDAY + timedelta(hours=3), "Claude is limited", False)]
    monkeypatch.setattr(planner_job, "claude_hold", lambda s, at: holds.pop() if holds else None)
    report = _run(repo)
    assert "Parked the report of 2026-10-26: Claude is limited." in report.notes
    assert fake_clock[0] >= WEDNESDAY + timedelta(hours=3)  # it waited for the hold to end
    assert len(jobs) == 1 and _report_rows(repo)[0]["done"] is not None
