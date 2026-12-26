"""The owner's requests from the dashboard (ADR 18 item 2, f5 D2): applied as the console
commands would, each finished once with its result."""

import json
import os
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from runner import (
    cli,
    config,
    dispatch,
    loop,
    memory,
    metrics,
    milestone,
    notify,
    planner,
    planner_job,
    prompts,
    requests,
    session,
    setup,
)
from runner.gitops import Git, GitError
from runner.state import State, load_state, save_state
from runner.tasks import append_footer, load_dir
from tests.runner.conftest import git, write_task
from tests.runner.test_cli import in_repo  # noqa: F401 - a fixture
from tests.runner.test_owner import _milestone

NOW = datetime(2026, 10, 1, 12, 0, tzinfo=UTC)


def _db(repo: Path) -> Path:
    return repo / "var" / "factory-metrics.sqlite"


def _ask(repo: Path, kind: str, subject: str | None = None, value: str | None = None) -> int:
    """The dashboard's write: one request row for this repo's project."""
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        return metrics.add_request(conn, project, kind, subject, value, NOW.isoformat())
    finally:
        conn.close()


def _request(repo: Path, request_id: int) -> tuple[object, object]:
    conn = metrics.open_db(_db(repo))
    try:
        row = conn.execute(
            "SELECT done, result FROM owner_requests WHERE id = ?", (request_id,)
        ).fetchone()
        return row["done"], row["result"]
    finally:
        conn.close()


def _apply(repo: Path, state: State | None = None, at: datetime = NOW) -> list[str]:
    return requests.apply_requests(repo, _db(repo), at, State() if state is None else state)


def _items(repo: Path) -> list[tuple[object, object, object, object]]:
    """The owner items: kind, subject, command, and whether they are still open."""
    conn = metrics.open_db(_db(repo))
    try:
        rows = conn.execute("SELECT * FROM owner_items ORDER BY id").fetchall()
        return [(r["kind"], r["subject"], r["command"], r["resolved"] is None) for r in rows]
    finally:
        conn.close()


def _item(repo: Path, kind: str, subject: str) -> None:
    """A Needs-you item a parked ticket raised (`at_reserve`, `at_five_hour`)."""
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.upsert_owner_item(
            conn, project, kind, subject, text="waits", command="x", created=NOW.isoformat()
        )
    finally:
        conn.close()


def _later(repo: Path, *ids: str) -> None:
    for task_id in ids:
        write_task(repo / ".softfield" / "tasks" / "later", task_id)
    git(repo, "add", ".softfield/tasks")
    git(repo, "commit", "-q", "-m", "set aside")


def test_requests_read_once_are_one_projects_and_answer_as_a_fresh_read(tmp_path):
    """F324 D4: ``read_asked`` holds one project's requests, never another's, each with its time
    parsed; ``_latest`` handed them answers as when it reads them itself."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    mine = metrics.upsert_project(conn, "coucou")
    theirs = metrics.upsert_project(conn, "other")
    early, later = NOW - timedelta(hours=2), NOW
    metrics.add_request(conn, mine, "approve_plan", "f6", None, early.isoformat())
    asked = metrics.add_request(conn, mine, "approve_plan", "f6", None, later.isoformat())
    metrics.add_request(conn, theirs, "reject", "f6/plan", None, later.isoformat())
    thread = metrics.planner_thread(conn, mine, "f6", early.isoformat())["id"]
    at = (NOW - timedelta(hours=1)).isoformat()
    plan = {"id": "plan", "kind": "plan"}
    metrics.add_planner_message(conn, thread, "lead", at, "Here.", proposals=[plan])

    read = requests.read_asked(conn, mine)
    assert [(when, row["project_id"]) for when, row in read] == [(early, mine), (later, mine)]
    listed, since = requests._latest(conn, mine, thread, read)
    assert [row["id"] for row in since] == [asked]
    fresh = requests._latest(conn, mine, thread)
    assert (listed, [row["id"] for row in since]) == (fresh[0], [row["id"] for row in fresh[1]])
    conn.close()


def test_a_signoff_request_signs_off_as_the_command_does(repo):
    _milestone(repo)
    asked = _ask(repo, "signoff", "m1")
    assert _apply(repo) == ["signoff m1: signed off m1"]
    assert git(repo, "tag").split() == ["m1-done"]
    assert git(repo, "log", "-1", "--format=%s").strip() == "M1 signed off"
    assert "Status: done." in (repo / ".softfield" / "cards" / "m1.md").read_text()
    assert _request(repo, asked) == (NOW.isoformat(), "signed off m1")
    assert _apply(repo) == []  # finished once


def test_apply_requests_clears_items_of_a_signed_off_milestone(repo):
    """F186 D3: F142's sign-off item was reopened by a late verdict and nothing closed it."""
    _milestone(repo)
    _ask(repo, "signoff", "m1")
    _apply(repo)
    _item(repo, "signoff", "m1")  # reopened after the sign-off
    _item(repo, "review-stop", "m2")  # a milestone not signed off
    _apply(repo)
    assert [(k, s, open_) for k, s, _, open_ in _items(repo)] == [
        ("signoff", "m1", False),
        ("review-stop", "m2", True),
    ]
    conn = metrics.open_db(_db(repo))
    try:
        status = conn.execute("SELECT status FROM milestones WHERE key = 'm1'").fetchone()[0]
    finally:
        conn.close()
    assert status == "done"


def test_a_signoff_request_with_work_left_is_finished_with_the_commands_error(repo):
    _milestone(repo)
    write_task(repo / ".softfield" / "tasks" / "escalated", "m1-02-photos")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "escalated")
    head = git(repo, "rev-parse", "HEAD")
    doc = (repo / ".softfield" / "cards" / "m1.md").read_text()
    asked = _ask(repo, "signoff", "m1")
    error = "work is left: m1-02-photos (escalated). Finish it, or sign off with --force."
    assert _apply(repo) == [f"signoff m1: {error}"]
    assert _request(repo, asked) == (NOW.isoformat(), error)
    # Nothing changed: no commit, no tag, the doc as it was, a clean tree.
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "tag") == "" and git(repo, "status", "--porcelain") == ""
    assert (repo / ".softfield" / "cards" / "m1.md").read_text() == doc
    assert _apply(repo) == []  # never retried


def test_a_signoff_request_for_a_bad_key_is_refused_before_any_file_is_read(repo):
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "signoff", "../../etc/passwd")
    [line] = _apply(repo)
    assert "must be a number or a key like f1" in line
    assert _request(repo, asked)[1] == line.split(": ", 1)[1]
    assert git(repo, "rev-parse", "HEAD") == head and git(repo, "tag") == ""


def test_a_queue_request_moves_the_ticket_and_commits_as_the_command_does(repo):
    _later(repo, "m4-12-send-recovers", "f3-01-other")
    asked = _ask(repo, "queue", "m4-12-send-recovers")
    assert _apply(repo) == ["queue m4-12-send-recovers: queued m4-12-send-recovers"]
    assert (repo / ".softfield" / "tasks" / "ready" / "m4-12-send-recovers.md").is_file()
    assert not (repo / ".softfield" / "tasks" / "later" / "m4-12-send-recovers.md").exists()
    assert (
        repo / ".softfield" / "tasks" / "later" / "f3-01-other.md"
    ).is_file()  # only the one asked for
    assert git(repo, "log", "-1", "--format=%s").strip() == ("queue m4-12-send-recovers")
    changed = git(repo, "show", "--name-only", "--no-renames", "--format=", "HEAD").split()
    assert sorted(changed) == [
        ".softfield/tasks/later/m4-12-send-recovers.md",
        ".softfield/tasks/ready/m4-12-send-recovers.md",
    ]
    assert git(repo, "status", "--porcelain") == ""
    assert _request(repo, asked) == (NOW.isoformat(), "queued m4-12-send-recovers")


def test_a_queue_request_for_a_missing_ticket_is_finished_with_the_error(repo):
    _later(repo, "m4-12-a")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "queue", "m9-01-nothing")
    [line] = _apply(repo)
    error = "m9-01-nothing matches no ticket in .softfield/tasks/later/. Choices: m4-12-a"
    assert line == f"queue m9-01-nothing: {error}"
    assert _request(repo, asked)[1] == line.split(": ", 1)[1]
    assert git(repo, "rev-parse", "HEAD") == head
    assert _apply(repo) == []


# --- a blocked ticket brought back: tried again, or set aside (F106 D3) -----------------------


def _blocked(repo: Path, task_id: str, work: str | None = None) -> None:
    """A ticket the runner blocked: in blocked/ with its footer, its item open, and its work on
    ``task/<id>`` when ``work`` is given."""
    if work is not None:
        git(repo, "checkout", "-q", "-b", f"task/{task_id}")
        (repo / "work.txt").write_text(work)
        git(repo, "add", "work.txt")
        git(repo, "commit", "-q", "-m", f"wip {task_id}")
        git(repo, "checkout", "-q", "main")
    path = write_task(repo / ".softfield" / "tasks" / "blocked", task_id)
    append_footer(path, {"result": "blocked", "reason": "check-all failed"})
    git(repo, "add", ".softfield/tasks")
    git(repo, "commit", "-q", "-m", f"runner: {task_id} blocked")
    _item(repo, "blocked", task_id)


def _moved_alone(repo: Path, task_id: str, src: str, dst: str) -> None:
    changed = git(repo, "show", "--name-only", "--no-renames", "--format=", "HEAD").split()
    assert sorted(changed) == sorted(
        [f".softfield/tasks/{src}/{task_id}.md", f".softfield/tasks/{dst}/{task_id}.md"]
    )
    assert git(repo, "status", "--porcelain") == ""
    moved = (repo / ".softfield" / "tasks" / dst / f"{task_id}.md").read_text()
    assert "result: blocked" in moved and "reason: check-all failed" in moved  # footers kept


def test_a_queue_request_tries_a_blocked_ticket_again_keeping_its_failed_work(repo):
    _blocked(repo, "f9-01-lead", work="first try")
    held = git(repo, "rev-parse", "task/f9-01-lead").strip()
    asked = _ask(repo, "queue", "f9-01-lead")
    assert _apply(repo) == ["queue f9-01-lead: queued f9-01-lead"]
    assert (repo / ".softfield" / "tasks" / "ready" / "f9-01-lead.md").is_file()
    assert not (repo / ".softfield" / "tasks" / "blocked" / "f9-01-lead.md").exists()
    assert git(repo, "log", "-1", "--format=%s").strip() == "queue f9-01-lead"
    _moved_alone(repo, "f9-01-lead", "blocked", "ready")
    assert git(repo, "rev-parse", "blocked/f9-01-lead").strip() == held
    assert _items(repo) == [("blocked", "f9-01-lead", "x", False)]
    assert _request(repo, asked) == (NOW.isoformat(), "queued f9-01-lead")


def test_a_second_try_replaces_the_older_copy_of_the_failed_work(repo):
    _blocked(repo, "f9-01-lead", work="first try")
    git(repo, "branch", "blocked/f9-01-lead", "main")  # an older copy, from an earlier try
    held = git(repo, "rev-parse", "task/f9-01-lead").strip()
    _ask(repo, "queue", "f9-01-lead")
    assert _apply(repo) == ["queue f9-01-lead: queued f9-01-lead"]
    assert git(repo, "rev-parse", "blocked/f9-01-lead").strip() == held


def test_a_blocked_ticket_with_no_branch_is_tried_again_and_makes_none(repo):
    _blocked(repo, "f9-01-lead")
    _ask(repo, "queue", "f9-01-lead")
    assert _apply(repo) == ["queue f9-01-lead: queued f9-01-lead"]
    assert git(repo, "branch", "--list", "blocked/*") == ""


def test_a_queue_request_takes_later_first(repo):
    _later(repo, "f9-01-lead")
    _blocked(repo, "f9-01-lead-again")
    _ask(repo, "queue", "f9-01-lead")
    assert _apply(repo) == ["queue f9-01-lead: queued f9-01-lead"]
    assert (repo / ".softfield" / "tasks" / "blocked" / "f9-01-lead-again.md").is_file()
    assert _items(repo) == [("blocked", "f9-01-lead-again", "x", True)]


def test_a_set_aside_request_moves_a_blocked_ticket_to_later_alone(repo):
    _blocked(repo, "f9-01-lead", work="first try")
    _blocked(repo, "f9-02-other")
    held = git(repo, "rev-parse", "task/f9-01-lead").strip()
    asked = _ask(repo, "set_aside", "f9-01-lead")
    assert _apply(repo) == ["set_aside f9-01-lead: set aside f9-01-lead"]
    assert (repo / ".softfield" / "tasks" / "later" / "f9-01-lead.md").is_file()
    assert not (repo / ".softfield" / "tasks" / "blocked" / "f9-01-lead.md").exists()
    assert git(repo, "log", "-1", "--format=%s").strip() == "set aside f9-01-lead"
    _moved_alone(repo, "f9-01-lead", "blocked", "later")
    assert _items(repo) == [
        ("blocked", "f9-01-lead", "x", False),
        ("blocked", "f9-02-other", "x", True),
    ]
    assert "task/f9-01-lead" in git(repo, "branch")  # the work stays where it was
    # and is copied, for a queue from later/ that starts the lead ticket again from main
    assert git(repo, "rev-parse", "blocked/f9-01-lead").strip() == held
    assert _request(repo, asked) == (NOW.isoformat(), "set aside f9-01-lead")


@pytest.mark.parametrize(
    ("folder", "subject", "said"),
    [
        ("ready", "f9-03-ticket", "isn't in .softfield/tasks/blocked/"),
        ("done", "f9-03-ticket", "isn't in .softfield/tasks/blocked/"),
        (None, "f9-09-nothing", "matches no ticket in .softfield/tasks/blocked/"),
        (None, "", "a set_aside request names its ticket"),
        (None, None, "a set_aside request names its ticket"),
    ],
)
def test_a_set_aside_request_for_a_ticket_not_blocked_is_refused_and_moves_nothing(
    repo, folder, subject, said
):
    _blocked(repo, "f9-01-lead")
    if folder is not None:
        write_task(repo / ".softfield" / "tasks" / folder, "f9-03-ticket")
        git(repo, "add", ".softfield/tasks")
        git(repo, "commit", "-q", "-m", folder)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "set_aside", subject)
    [line] = _apply(repo)
    assert said in line
    assert _request(repo, asked)[1] == line.split(": ", 1)[1]
    assert git(repo, "rev-parse", "HEAD") == head and git(repo, "status", "--porcelain") == ""
    assert (repo / ".softfield" / "tasks" / "blocked" / "f9-01-lead.md").is_file()
    assert _items(repo) == [("blocked", "f9-01-lead", "x", True)]


# --- a review round dropped: a card's waiting tickets set aside (F65 D6) ----------------------


def _round_tickets(repo: Path, folder: str, *ids: str) -> None:
    for task_id in ids:
        path = write_task(repo / ".softfield" / "tasks" / folder, task_id)
        key = task_id.partition("-")[0]
        path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {key}\n"))
    git(repo, "add", ".softfield/tasks")
    git(repo, "commit", "-q", "-m", f"{folder} tickets")


def _reviewed_f38(repo: Path) -> State:
    """F38 built and reviewed, then more work approved."""
    _round_tickets(repo, "done", "f38-01-a")
    for subject in ("review F38 round 1", "F38 plan approved"):
        git(repo, "commit", "-q", "--allow-empty", "-m", subject)
    return State(review_counts={"f38": [0]}, review_stop={"f38": "clean"})


def _in(repo: Path, folder: str) -> list[str]:
    return sorted(p.stem for p in (repo / ".softfield" / "tasks" / folder).glob("*.md"))


def test_a_round_drop_sets_the_cards_waiting_tickets_aside_in_one_commit(repo):
    state = _reviewed_f38(repo)
    _round_tickets(repo, "ready", "f38-02-note", "f3-02-other", "f380-01-other")
    _blocked(repo, "f38-03-stuck", work="first try")
    held = git(repo, "rev-parse", "task/f38-03-stuck").strip()
    head = git(repo, "rev-parse", "HEAD").strip()
    asked = _ask(repo, "set_aside", "f38", "round")
    result = "set aside f38-02-note, f38-03-stuck: F38 is back for your sign-off"
    assert _apply(repo, state) == [f"set_aside f38: {result}"]
    assert _request(repo, asked) == (NOW.isoformat(), result)
    assert _in(repo, "later") == ["f38-02-note", "f38-03-stuck"]
    assert _in(repo, "ready") == ["f3-02-other", "f380-01-other"]
    assert _in(repo, "blocked") == []
    assert git(repo, "rev-parse", "HEAD~1").strip() == head  # one commit
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "rev-parse", "blocked/f38-03-stuck").strip() == held
    assert _items(repo) == [("blocked", "f38-03-stuck", "x", False)]


def test_a_round_drop_leaves_the_running_ticket_to_finish(repo):
    state = _reviewed_f38(repo)
    state.in_flight = {"ticket": "f38-02-running"}
    _round_tickets(repo, "ready", "f38-02-running", "f38-03-waits")
    _ask(repo, "set_aside", "f38", "round")
    result = "set aside f38-03-waits: f38-02-running will finish, and a review of it comes first"
    assert _apply(repo, state) == [f"set_aside f38: {result}"]
    assert _in(repo, "ready") == ["f38-02-running"]
    assert _in(repo, "later") == ["f38-03-waits"]


def test_a_round_drop_with_a_ticket_merged_says_that_part_is_reviewed_first(repo):
    state = _reviewed_f38(repo)
    git(
        repo,
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "F38: work\n\nTask: f38-02-merged",
    )
    _round_tickets(repo, "done", "f38-02-merged")
    _round_tickets(repo, "ready", "f38-03-waits")
    _ask(repo, "set_aside", "f38", "round")
    result = "set aside f38-03-waits: a review of the merged part of F38 comes first"
    assert _apply(repo, state) == [f"set_aside f38: {result}"]
    assert _in(repo, "later") == ["f38-03-waits"]


def test_an_approval_then_a_round_drop_in_one_pick_leaves_the_new_tickets_in_later(repo):
    _card(repo)
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    _ask(repo, "approve_plan", "f7")
    dropped = _ask(repo, "set_aside", "f7", "round")
    assert len(_apply(repo)) == 2
    assert _request(repo, dropped)[1] == "set aside f7-01-a: F7 is back for your sign-off"
    assert _in(repo, "ready") == []
    assert _in(repo, "later") == ["f3-09-old", "f7-01-a"]


def test_a_round_drop_waits_with_the_approval_for_a_clean_main(repo):
    _card(repo)
    _plan(repo, {".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a")})
    approved = _ask(repo, "approve_plan", "f7")
    dropped = _ask(repo, "set_aside", "f7", "round")
    (repo / "scratch.txt").write_text("the owner's")
    _apply(repo)
    assert _request(repo, approved) == (None, None) and _request(repo, dropped) == (None, None)
    (repo / "scratch.txt").unlink()
    _apply(repo)
    assert _in(repo, "later") == ["f3-09-old", "f7-01-a"]


@pytest.mark.parametrize(
    ("subject", "said"),
    [
        ("f38", "F38 has no ticket waiting: nothing set aside"),
        ("*", "a round is dropped by its card's key, not '*'"),
        ("f38-03-stuck", "a round is dropped by its card's key, not 'f38-03-stuck'"),
        (None, "a round is dropped by its card's key, not None"),
    ],
)
def test_a_round_drop_with_nothing_to_drop_changes_nothing(repo, subject, said):
    _round_tickets(repo, "later", "f38-02-aside")
    _round_tickets(repo, "ready", "f3-02-other")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "set_aside", subject, "round")
    _apply(repo)
    assert _request(repo, asked)[1] == said
    assert git(repo, "rev-parse", "HEAD") == head and git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize("switch", ["week", "five_hour"])
def test_a_reserve_request_turns_its_switch_on_for_24_hours_and_off(repo, switch):
    """ADR 22 item 4, f8 D4: the switch is kept in state.json, with the time it went on."""
    state = State()
    asked = _ask(repo, "reserve", switch, "on")
    [line] = _apply(repo, state)
    assert line.startswith(f"reserve {switch}: ") and "on until Fri 12:00" in line
    assert state.switches == {switch: NOW.isoformat()}
    assert _request(repo, asked) == (NOW.isoformat(), line.split(": ", 1)[1])
    assert session.switch_on(state, switch, NOW + timedelta(hours=23, minutes=59))
    assert not session.switch_on(state, switch, NOW + timedelta(hours=24))
    other = {"week": "five_hour", "five_hour": "week"}[switch]
    assert not session.switch_on(state, other, NOW)  # one switch per window
    _ask(repo, "reserve", switch, "off")
    [line] = _apply(repo, state)
    assert line.endswith("is off") and state.switches == {}


def test_turning_a_switch_on_again_starts_its_24_hours_again(repo):
    state = State(switches={"week": (NOW - timedelta(hours=20)).isoformat()})
    _ask(repo, "reserve", "week", "on")
    _apply(repo, state)
    assert state.switches == {"week": NOW.isoformat()}


def test_an_old_5_hour_answer_is_an_unknown_request_and_sets_no_switch(repo):
    """f8-10: the reserve switches replace f5-10's Yes and No; one still open is finished."""
    asked = _ask(repo, "five_hour", value="yes")
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        assert requests.take_switches(conn, project, State(), NOW) == []  # not a switch now
    finally:
        conn.close()
    state = State()
    assert _apply(repo, state) == ["five_hour yes: unknown request: five_hour"]
    assert _request(repo, asked) == (NOW.isoformat(), "unknown request: five_hour")
    assert state.switches == {}


@pytest.mark.parametrize(
    ("kind", "subject", "value", "error"),
    [
        (
            "reserve",
            "month",
            "on",
            "a reserve request names week, five_hour or a card, not 'month'",
        ),
        ("reserve", "week", "yes", "a reserve switch is turned on or off, not 'yes'"),
        ("reboot", "now", None, "unknown request: reboot"),
    ],
)
def test_a_request_the_runner_cant_read_is_finished_with_why(repo, kind, subject, value, error):
    asked = _ask(repo, kind, subject, value)
    state = State()
    _apply(repo, state)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    assert state.switches == {}


def test_a_switch_on_for_24_hours_reads_off_and_asks_nothing(repo):
    """F97 D7: on lasts 24 hours, then it turns off quietly: no item, no notification."""
    _ask(repo, "queue", "m4-12-none")  # the project, and a request that isn't a switch
    state = State(
        switches={"week": (NOW - timedelta(hours=24)).isoformat(), "five_hour": NOW.isoformat()}
    )
    assert not session.switch_on(state, "week", NOW)
    lines = _apply(repo, state)
    assert "Claude's reserve: the week's switch went off after 24 hours" in lines[0]
    assert state.switches == {"five_hour": NOW.isoformat()}  # the other one stays on
    assert _items(repo) == []
    _apply(repo, state)
    assert _items(repo) == []


@pytest.mark.parametrize(
    ("switch", "answered"),
    [
        ("week", {("reserve", "m1-01-lead"), ("reserve", "week")}),
        ("five_hour", {("five-hour", "m1-02-lead"), ("reserve", "five_hour")}),
    ],
)
def test_turning_a_switch_on_answers_the_items_that_wait_for_it(repo, switch, answered):
    """ADR 22 item 4: each ticket's item names the switch that lets it run."""
    for kind, subject in (
        ("reserve", "m1-01-lead"),
        ("reserve", "week"),
        ("five-hour", "m1-02-lead"),
        ("reserve", "five_hour"),
    ):
        _item(repo, kind, subject)
    parked = State(parked={"m1-01-lead": {"kind": "reserve"}, "m1-02-lead": {"kind": "five-hour"}})
    _ask(repo, "reserve", switch, "on")
    _apply(repo, parked)
    resolved = {(kind, subject) for kind, subject, _, open_ in _items(repo) if not open_}
    assert resolved == answered


def test_a_tickets_wait_item_goes_once_the_ticket_is_no_longer_parked(repo):
    """A ticket's reserve item stayed in Needs you a day after the ticket merged (f8-03,
    2026-10-06): an item about a ticket that no longer waits for it is answered."""
    for kind, subject in (
        ("reserve", "m1-01-lead"),
        ("five-hour", "m1-02-lead"),
        ("reserve", "m1-03-lead"),
        ("reserve", "week"),
    ):
        _item(repo, kind, subject)
    _apply(repo, State(parked={"m1-03-lead": {"kind": "reserve"}}))
    still = {(kind, subject) for kind, subject, _, open_ in _items(repo) if open_}
    assert still == {("reserve", "m1-03-lead"), ("reserve", "week")}


def test_another_projects_requests_are_left_alone(repo):
    _later(repo, "m4-12-a")
    conn = metrics.open_db(_db(repo))
    other = metrics.upsert_project(conn, "elsewhere")
    theirs = metrics.add_request(conn, other, "queue", "m4-12-a", None, NOW.isoformat())
    conn.close()
    assert _apply(repo) == []
    assert _request(repo, theirs) == (None, None)
    assert (repo / ".softfield" / "tasks" / "later" / "m4-12-a.md").is_file()


def test_without_a_database_there_is_nothing_to_apply_and_none_is_made(repo):
    assert _apply(repo) == []
    assert not _db(repo).exists()


def test_a_wait_takes_only_the_switches_and_leaves_the_rest_for_the_pick(repo):
    """While the run sleeps for the owner's 25% it takes the switches alone: a queue or a
    sign-off commits, and waits for the pick."""
    asked = _ask(repo, "reserve", "five_hour", "on")
    _ask(repo, "queue", "m4-12-a")
    conn = metrics.open_db(_db(repo))
    project = metrics.find_project(conn, repo.name)
    assert project is not None
    state = State()
    try:
        [line] = requests.take_switches(conn, project, state, NOW)
        assert requests.take_switches(conn, project, state, NOW) == []
        assert [r["kind"] for r in metrics.open_requests(conn, project)] == ["queue"]
    finally:
        conn.close()
    assert _request(repo, asked) == (NOW.isoformat(), line.split(": ", 1)[1])
    assert session.switch_on(state, "five_hour", NOW)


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
    assert milestone.card(MARKED, doc).reserve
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
        assert requests.take_switches(conn, project, State(), NOW) == []  # it commits
    finally:
        conn.close()
    git(repo, "checkout", "-q", "-b", "elsewhere")
    assert _apply(repo) == ["reserve f142: waits for the repo to be on main"]
    assert _request(repo, asked) == (None, None)


# --- `plan_message`: the owner's message to the lead (ADR 20 items 3 and 9, f6 D1) ------------


def _message(text: str, **comments: str) -> str:
    return json.dumps({"text": text, "comments": {n.lstrip("p"): c for n, c in comments.items()}})


def _queued(repo: Path) -> list[tuple[object, object, object, object]]:
    conn = metrics.open_db(_db(repo))
    try:
        rows = conn.execute("SELECT * FROM work_queue ORDER BY id").fetchall()
        return [(r["kind"], r["subject"], r["reason"], r["done"]) for r in rows]
    finally:
        conn.close()


def _archived(repo: Path, card: str) -> bool:
    conn = metrics.open_db(_db(repo))
    try:
        row = conn.execute(
            "SELECT archived FROM planner_threads WHERE card = ?", (card,)
        ).fetchone()
        return row is not None and row["archived"] is not None
    finally:
        conn.close()


def _thread(repo: Path, card: str) -> list[dict[str, object]]:
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        thread = metrics.planner_thread(conn, project, card, NOW.isoformat())
        return [dict(row) for row in metrics.planner_messages(conn, thread["id"])]
    finally:
        conn.close()


def test_two_messages_on_one_thread_make_two_planner_rows_each_with_its_reason(repo):
    """ADR 22 item 1: one open row per kind and subject, so each message has its own."""
    first = _ask(repo, "plan_message", "f7", _message("Why one queue?"))
    second = _ask(repo, "plan_message", "f7-one-queue", _message("And the switches?"))
    general = _ask(repo, "plan_message", "general", _message("An idea."))
    assert _apply(repo) == [
        "plan_message f7: queued for the lead",
        "plan_message f7-one-queue: queued for the lead",
        "plan_message general: queued for the lead",
    ]
    assert _queued(repo) == [
        ("planner", f"f7#{first}", "your message on F7", None),
        ("planner", f"f7#{second}", "your message on F7", None),
        ("planner", f"general#{general}", "your message on the general thread", None),
    ]
    assert _request(repo, first) == (NOW.isoformat(), "queued for the lead")
    assert [(m["author"], m["text"]) for m in _thread(repo, "f7")] == [
        ("owner", "Why one queue?"),
        ("owner", "And the switches?"),
    ]
    assert _apply(repo) == []  # finished once: no second row


def test_a_message_on_a_project_being_set_up_queues_its_setup_not_a_planner(repo):
    """F122 D3, ADR 48 item 5: while a project started from the Projects page is set up, the
    owner's answer on its thread is another round of its setup; once it runs, a planner's."""
    first = _ask(repo, "plan_message", "m1", _message("Use SQLite."))
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    assert _apply(repo) == ["plan_message m1: queued for the lead"]
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, None)
    finally:
        conn.close()
    second = _ask(repo, "plan_message", "m1", _message("Plan it."))
    _apply(repo)
    assert _queued(repo) == [
        (dispatch.SETUP, f"m1#{first}", "your message on M1", None),
        ("planner", f"m1#{second}", "your message on M1", None),
    ]
    assert [(m["author"], m["text"]) for m in _thread(repo, "m1")] == [
        ("owner", "Use SQLite."),
        ("owner", "Plan it."),
    ]


def test_a_message_on_another_card_of_a_project_being_set_up_waits_for_a_planner(repo):
    """bug-66: only M1's thread talks to the setup (ADR 48 item 5); a message on another card
    or the general thread is a planner's, which the runner holds until the project joins the
    factory (`loop.py` gives a project being set up nothing but its setup rows)."""
    other = _ask(repo, "plan_message", "f2", _message("Also a dark mode."))
    general = _ask(repo, "plan_message", "general", _message("And later?"))
    first = _ask(repo, "plan_message", "m1", _message("Use SQLite."))
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    _apply(repo)
    assert _queued(repo) == [
        ("planner", f"f2#{other}", "your message on F2", None),
        ("planner", f"general#{general}", "your message on the general thread", None),
        (dispatch.SETUP, f"m1#{first}", "your message on M1", None),
    ]
    assert [(m["author"], m["text"]) for m in _thread(repo, "f2")] == [
        ("owner", "Also a dark mode.")
    ]


def test_a_setting_up_projects_own_series_is_the_card_that_talks_to_its_setup(repo):
    """F133 D3: with `series = "b"` the setup listens on B1, and M1 is a card like another."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[project]\nseries = "b"\n\n' + toml.read_text())
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "series b")
    other = _ask(repo, "plan_message", "m1", _message("Also a dark mode."))
    first = _ask(repo, "plan_message", "b1", _message("Use SQLite."))
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    _apply(repo)
    assert _queued(repo) == [
        ("planner", f"m1#{other}", "your message on M1", None),
        (dispatch.SETUP, f"b1#{first}", "your message on B1", None),
    ]


def test_a_messages_comments_are_kept_with_it_by_point(repo):
    _ask(repo, "plan_message", "f7", _message("Agreed otherwise.", p2="Why first?"))
    _apply(repo)
    [message] = _thread(repo, "f7")
    assert json.loads(str(message["points"])) == [{"n": 2, "comment": "Why first?"}]


def test_sending_answers_on_a_thread_resolves_its_planning_item(repo):
    """ADR 20 item 9: the lead's reply waits for the owner until they answer on that thread."""
    _item(repo, "planning", "f7")
    _item(repo, "planning", "f8")
    _ask(repo, "plan_message", "f7", _message("Thanks."))
    _apply(repo)
    assert {(kind, subject, open_) for kind, subject, _, open_ in _items(repo)} == {
        ("planning", "f7", False),
        ("planning", "f8", True),
    }


@pytest.mark.parametrize(
    ("subject", "value", "error"),
    [
        ("../x", _message("Hi."), "a thread is a card's key or general, not '../x'"),
        (None, _message("Hi."), "a thread is a card's key or general, not None"),
        ("f7", "Hi.", "a message is JSON with its text and comments"),
        ("general", _message(""), "a message has words or comments"),
    ],
)
def test_a_message_the_runner_cant_read_is_finished_with_why_and_queues_nothing(
    repo, subject, value, error
):
    asked = _ask(repo, "plan_message", subject, value)
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    assert _queued(repo) == []


def test_an_empty_first_message_on_a_card_asks_the_lead_to_plan_it(repo):
    """The owner, 2026-10-15: the box says the lead reads the card too, so an empty Send on a
    card's new thread was meant as "plan it", not refused. Later, empty is refused again."""
    first = _ask(repo, "plan_message", "f7", _message("  "))
    assert _apply(repo) == ["plan_message f7: queued for the lead"]
    assert _queued(repo) == [("planner", f"f7#{first}", "your message on F7", None)]
    assert [(m["author"], m["text"]) for m in _thread(repo, "f7")] == [("owner", "Plan this card.")]
    conn = metrics.open_db(_db(repo))  # the planner job reads the same words
    try:
        assert (
            json.loads(
                conn.execute("SELECT value FROM owner_requests WHERE id = ?", (first,)).fetchone()[
                    "value"
                ]
            )["text"]
            == "Plan this card."
        )
    finally:
        conn.close()
    again = _ask(repo, "plan_message", "f7", _message(""))
    _apply(repo)
    assert _request(repo, again) == (NOW.isoformat(), "a message has words or comments")


# --- `approve_plan`, `accept_adr`, `send_back`: the owner approves (ADR 20 items 6–7) -------

CARD = "# Milestone F7: one queue\n\n> **State:** planning\n\n## Outcome\n"
TICKET = """\
---
id: {id}
milestone: f7
depends_on: []
files:
  - coucou/thing.py
tests:
  - tests/unit/test_thing.py
---

### Goal
Make the thing work.

### Context
{context}

### Done when
Tests pass.
"""
ADR = "# ADR 23: Parallel planners\n\n- **Status:** Proposed\n- **Date:** 2026-10-06\n"


def _card(repo: Path) -> None:
    """F7's card on main, and a ticket set aside for another milestone."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f7-one-queue.md").write_text(CARD)
    git(repo, "add", ".softfield")
    _later(repo, "f3-09-old")


def _ticket(task_id: str, context: str = "`coucou/thing.py` has `def thing() -> int`.") -> str:
    return TICKET.format(id=task_id, context=context)


def _plan(repo: Path, files: dict[str, str], card: str = "f7", gone: tuple[str, ...] = ()) -> None:
    """The planner's drafts, committed on the card's plan branch (``gone`` removed); back on
    main."""
    git(repo, "checkout", "-q", "-b", f"plan/{card}", "main")
    for rel in gone:
        git(repo, "rm", "-q", "--", rel)
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "drafts")
    git(repo, "checkout", "-q", "main")


def _main_unchanged(repo: Path, head: str) -> None:
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert sorted(p.name for p in (repo / ".softfield" / "tasks" / "ready").glob("*.md")) == []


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
    assert milestone.card("f7-one-queue", doc).state == "ready"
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
    assert requests.plan_clash(repo, "f7") == said
    asked = _ask(repo, "approve_plan", "f7")
    _apply(repo)
    assert _request(repo, asked)[1] == said
    assert git(repo, "branch", "--show-current").strip() == "master"


def _bug(repo: Path, folder: str, bug_id: str) -> None:
    text = _ticket(bug_id).replace("milestone: f7", "milestone: bugs\narea: factory")
    path = repo / ".softfield" / "tasks" / folder / f"{bug_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _listed(repo: Path, keys: str) -> str:
    """The queue's list on main, with the line written; main's head."""
    (repo / ORDER).write_text(keys)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the list")
    return git(repo, "rev-parse", "HEAD")


def _stored_order(repo: Path) -> list[str]:
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        return metrics.board_order(conn, project)
    finally:
        conn.close()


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
    card = milestone.card("f7-one-queue", _doc(repo))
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
    card = milestone.card("f7-one-queue", _doc(repo))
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
    assert sent == [(repo.name, "A plan you planted to build was approved", "/planning/f7")]
    assert _open_planning(repo) == []


def test_a_refused_build_approval_leaves_main_and_puts_why_on_the_desk(repo, monkeypatch):
    """F321 D4: a ticket failing pre-flight holds the plan for the owner's Approve."""
    monkeypatch.setattr(notify, "to_owner", lambda *a: pytest.fail("sent"))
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
    assert [m for m in _thread(repo, "f7") if m["author"] == planner.RUNNER] == []


def test_a_build_approval_with_no_plan_branch_puts_why_on_the_desk(repo):
    _card(repo)
    asked = _ask(repo, "approve_plan", "f7", "build")
    _apply(repo)
    assert _request(repo, asked)[1] == "there is no plan/f7 to approve"
    assert _open_planning(repo) == [
        "The lead planned F7 · held for you: approving it on its own didn't go through:"
        " there is no plan/f7 to approve"
    ]


def test_a_plant_to_build_queues_its_first_message_with_build(repo):
    """F321 D1: the plant asks the lead, and its message carries build for the planner job."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[project]\nseries = "f"\n\n' + toml.read_text())
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a factory")
    planted = _ask(repo, "plant", None, json.dumps({"text": "Blue ducks", "build": True}))
    _apply(repo)
    assert _request(repo, planted)[1] == (
        "planted .softfield/cards/f1-blue-ducks.md, queued for the lead"
    )
    conn = metrics.open_db(_db(repo))
    try:
        [message] = conn.execute(
            "SELECT value FROM owner_requests WHERE kind = 'plan_message'"
        ).fetchall()
    finally:
        conn.close()
    assert json.loads(message["value"]) == {"text": "Blue ducks", "comments": {}, "build": True}
    assert planner.builds(message["value"])
    assert [m["text"] for m in _thread(repo, "f1")] == ["Blue ducks"]


def _factory(repo: Path) -> None:
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[project]\nseries = "f"\n\n' + toml.read_text())
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a factory")


def _plan_messages(repo: Path) -> list[dict[str, object]]:
    conn = metrics.open_db(_db(repo))
    try:
        rows = conn.execute("SELECT value FROM owner_requests WHERE kind = 'plan_message'")
        return [json.loads(row["value"]) for row in rows.fetchall()]
    finally:
        conn.close()


@pytest.mark.parametrize("way", ["build", "ask"])
def test_a_lane_plant_queues_its_message_with_the_lane_and_stars_its_thread(repo, way):
    """ADR 62 items 1, 2 and 4, F380 D2 and D3: the lane rides with ask or build, and the
    thread is starred when the owner asked, so its reply goes first among the replies."""
    _factory(repo)
    value = {"text": "Blue ducks", way: True, "lane": True}
    planted = _ask(repo, "plant", None, json.dumps(value))
    _apply(repo, at=LATER_TIME)
    assert _request(repo, planted)[1] == (
        "planted .softfield/cards/f1-blue-ducks.md, queued for the lead"
    )
    words = {"text": "Blue ducks", "comments": {}, "lane": True}
    assert _plan_messages(repo) == [{**words, "build": True} if way == "build" else words]
    assert _starred(repo, "f1") == NOW.isoformat()


def test_a_lane_plant_with_neither_ask_nor_build_plants_a_seed_and_says_the_lane_was_left_out(
    repo,
):
    """ADR 62 item 4: never refused; nothing runs, so there is no lane."""
    _factory(repo)
    planted = _ask(repo, "plant", None, json.dumps({"text": "Blue ducks", "lane": True}))
    _apply(repo)
    assert _request(repo, planted)[1] == (
        "planted .softfield/cards/f1-blue-ducks.md;"
        " the fast lane left out: it is for Ask the lead or Build"
    )
    assert _plan_messages(repo) == []
    assert _starred(repo, "f1") == "no thread"


def test_a_plain_plant_to_build_stars_nothing(repo):
    _factory(repo)
    _ask(repo, "plant", None, json.dumps({"text": "Blue ducks", "build": True}))
    _apply(repo)
    assert _starred(repo, "f1") is None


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
    assert runners[-1].startswith(requests.BUILT)
    assert sent == [(repo.name, "A plan you planted to build was approved", "/planning/f7")]
    assert _open_planning(repo) == []
    assert git(repo, "status", "--porcelain") == ""


def test_a_refused_build_first_approval_says_on_the_desk_approve_first_puts_it_there(repo):
    _card(repo)
    asked = _ask(repo, "approve_plan", "f7", "build-first")
    _apply(repo)
    assert _request(repo, asked)[1] == "there is no plan/f7 to approve"
    assert _open_planning(repo) == [
        "The lead planned F7 · held for you: approving it on its own didn't go through:"
        " there is no plan/f7 to approve."
        " You planted it for the fast lane: Approve first puts it there."
    ]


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


def test_queueing_a_bug_from_later_puts_it_last_but_trying_a_blocked_one_again_doesnt(repo):
    _board(repo, {"f8": 100, "f9": 100})
    _bug(repo, "later", "bug-08-late")
    _bug(repo, "blocked", "bug-09-stuck")
    _listed(repo, "bug-09-stuck\nbug-08-late\nf8\nf9\n")
    _ask(repo, "queue", "bug-08-late")
    _apply(repo)
    assert (repo / ORDER).read_text() == "bug-09-stuck\nf8\nf9\nbug-08-late\n"
    assert _stored_order(repo) == ["bug-09-stuck", "f8", "f9", "bug-08-late"]
    assert (repo / ".softfield" / "tasks" / "ready" / "bug-08-late.md").is_file()
    assert git(repo, "status", "--porcelain") == ""
    head = git(repo, "rev-parse", "HEAD")
    _ask(repo, "queue", "bug-09-stuck")
    _apply(repo)
    assert (repo / ORDER).read_text() == "bug-09-stuck\nf8\nf9\nbug-08-late\n"
    assert git(repo, "rev-parse", "HEAD~1") == head  # the move alone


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
F139_MOVE = "F139: this branch's folder moves to .softfield"
DRAFTED_CARD = CARD + "- The plan, drafted.\n"


def _move(repo: Path, moves: dict[str, str], subject: str) -> None:
    for old, new in moves.items():
        (repo / new).parent.mkdir(parents=True, exist_ok=True)
        git(repo, "mv", old, new)
    git(repo, "commit", "-q", "-m", subject)


def clashing_plan(repo: Path, *, replayable: bool = True) -> None:
    """F7's plan branch as plan/f133 was on 2026-11-03: a draft commit under .factory/, then
    F139's move as one commit, while main moved the folder too, finished a ticket the branch's
    move put in ready/, and changed the card (``replayable``) or removed it. Back on main."""
    old = {
        ".factory/cards/f7-one-queue.md": CARD,
        ".factory/tasks/ready/f5-01-x.md": _ticket("f5-01-x"),
        ".factory/tasks/later/f3-09-old.md": _ticket("f3-09-old"),
    }
    for rel, text in old.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the factory's folder, before F139")
    moved = {rel: rel.replace(".factory/", ".softfield/") for rel in old}
    git(repo, "checkout", "-q", "-b", "plan/f7")
    (repo / ".factory" / "cards" / "f7-one-queue.md").write_text(DRAFTED_CARD)
    (repo / ".factory" / "tasks" / "later" / "f7-01-a.md").write_text(_ticket("f7-01-a"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "planner f7#1: drafts (by Claude)")
    _move(
        repo,
        {**moved, ".factory/tasks/later/f7-01-a.md": ".softfield/tasks/later/f7-01-a.md"},
        F139_MOVE,
    )
    git(repo, "checkout", "-q", "main")
    _move(repo, moved, "F139: the factory's folder moves to .softfield")
    ready = ".softfield/tasks/ready/f5-01-x.md"
    _move(repo, {ready: ready.replace("/ready/", "/done/")}, "f5-01-x done")
    card = repo / ".softfield" / "cards" / "f7-one-queue.md"
    if replayable:
        card.write_text(CARD.replace("one queue", "one queue, kept"))
        git(repo, "commit", "-q", "-am", "the owner's edit")
    else:
        git(repo, "rm", "-q", "--", str(card.relative_to(repo)))
        git(repo, "commit", "-q", "-m", "F7's card goes")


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
    assert requests.plan_clash(repo, "f7") == CLASHES


def test_a_clashing_plan_its_planner_job_rebuilt_is_approved(repo):
    clashing_plan(repo)
    assert "rebuilt" in " ".join(_planner_job_starts(repo))
    assert requests.plan_clash(repo, "f7") is None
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
    assert milestone.card("f7-one-queue", text).state == "ready"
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


def _projects_pause(repo: Path) -> object:
    conn = metrics.open_db(_db(repo))
    try:
        state = metrics.project_state(conn, repo.name)
    finally:
        conn.close()
    return None if state is None else state[1]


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
    assert (requests.SETUP_STOPPED, stopped) in items
    failing.clear()
    _ask(repo, "accept_adr", "m1", "0")
    _apply(repo)
    assert _projects_pause(repo) is None
    assert not [i for i in _items(repo) if i[0] == requests.SETUP_STOPPED and i[3]]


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


def _proposed(repo: Path) -> None:
    """The lead's reply on F7, with its ADR proposal."""
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        thread = metrics.planner_thread(conn, project, "f7", NOW.isoformat())
        proposal = {
            "id": "adr-23",
            "kind": "adr",
            "title": "Parallel planners",
            "path": ".softfield/adr/23-parallel-planners.md",
            "key_points": [
                {"n": 1, "title": "Two at once", "text": "Beside developers.", "flag": False},
                {"n": 2, "title": "One branch", "text": "Each card's own.", "flag": False},
            ],
        }
        metrics.add_planner_message(
            conn, thread["id"], "lead", NOW.isoformat(), "My plan.", proposals=[proposal]
        )
    finally:
        conn.close()


def test_sending_a_proposal_back_becomes_a_message_to_the_lead(repo):
    _proposed(repo)
    asked = _ask(repo, "send_back", "f7/adr-23", _message("Nearly.", p2="Why not one?"))
    assert _apply(repo) == ["send_back f7/adr-23: queued for the lead"]
    assert _request(repo, asked) == (NOW.isoformat(), "queued for the lead")
    [(kind, subject, reason, done)] = _queued(repo)
    assert (kind, reason, done) == ("planner", "your message on F7", None)
    thread, request_id = planner.request_of(str(subject))
    assert thread == "f7"
    conn = metrics.open_db(_db(repo))
    try:
        message = metrics.find_request(conn, request_id)
    finally:
        conn.close()
    assert message is not None and message["kind"] == "plan_message"
    text, comments = planner.message(message["value"])
    assert comments == {}  # on the proposal's key points, not the reply's
    assert text == (
        "I sent back your proposal “Parallel planners” (adr-23).\n"
        "- On its key point 2 (One branch): Why not one?\n\nNearly."
    )
    [(_, owners)] = [
        (m["author"], m["text"]) for m in _thread(repo, "f7") if m["author"] == "owner"
    ]
    assert owners == text


# --- a `merge`: one card repeats another, closed once the owner approves (f6-12) --------------

KEPT = "# Milestone F10: one queue\n\n> **State:** idea\n\n## Notes\nOne queue for all.\n"
KEPT_PLANNED = "# Milestone F10: one queue\n\n> **State:** planning\n\n## Outcome\n- One.\n"
DUPLICATE = (
    "# Milestone F12: queue once\n\n> **State:** idea\n\n## Notes\nA single line.\n"
    "> **Status: done.**\n"
)
MERGE = {
    "id": "merge-f12",
    "kind": "merge",
    "title": "One queue, said twice",
    "path": ".softfield/cards/f12-queue-once.md",
    "into": "f10",
    "key_points": [{"n": 1, "title": "Notes", "text": "F12's notes go to F10.", "flag": False}],
}


def _duplicates(repo: Path, kept: str = KEPT, thread: str = "f12") -> str:
    """F10 and F12 on main, the lead's reply on ``thread`` proposing the merge, and F12's
    Needs-you item for that reply; main's head."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True)
    (docs / "f10-one-queue.md").write_text(kept)
    (docs / "f12-queue-once.md").write_text(DUPLICATE)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        found = metrics.planner_thread(conn, project, thread, NOW.isoformat())
        metrics.add_planner_message(
            conn, found["id"], "lead", NOW.isoformat(), "Same idea.", proposals=[MERGE]
        )
        metrics.upsert_owner_item(
            conn, project, planner.PLANNING, thread, text="answers", created=NOW.isoformat()
        )
    finally:
        conn.close()
    return git(repo, "rev-parse", "HEAD")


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
    assert milestone.card("f10-one-queue", doc).state == milestone.card("f10", kept).state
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
    assert milestone.card("f10-one-queue", doc).state == "ready" and "From F12" in doc
    assert not (repo / ".softfield" / "cards" / "f12-queue-once.md").exists()
    assert "/planning/f10" in str(_thread(repo, "f12")[-1]["text"])  # a thread made for it
    # F31 D1: its plan and its merge, all the reply proposed, are settled: the thread closes
    assert _items(repo) == [(planner.PLANNING, "f10", None, False)]
    assert _archived(repo, "f10")
    line = _thread(repo, "f10")[-1]["text"]
    assert line == f"Approved by the owner on 2026-10-01: {_request(repo, asked)[1]}"
    assert requests.SETTLED_NOTE.match(line)  # how the desk tells it from a reply (F406)


def test_a_merge_proposed_on_the_general_thread_is_approved_there(repo):
    _duplicates(repo, thread="general")
    asked = _ask(repo, "approve_plan", "general")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved: merged F12 into F10"
    assert not (repo / ".softfield" / "cards" / "f12-queue-once.md").exists()
    # F12 had no thread: nothing to export; the kept thread's line names it by its title
    assert not (repo / ".softfield" / "planning").exists()
    assert "Merged F12 here: queue once" in [m["text"] for m in _thread(repo, "f10")]


def _merged_with_summary(repo: Path) -> None:
    """F12's thread says more, then the lead's merge carries its summary (F49 D3) and is
    applied as the planner job's would be."""
    _duplicates(repo)
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        found = metrics.planner_thread(conn, project, "f12", NOW.isoformat())
        metrics.add_planner_message(conn, found["id"], "owner", NOW.isoformat(), "Is it F10?")
        summary = {**MERGE, "summary": "Asked if it was F10. Open: nothing."}
        assert requests.auto_merge(repo, conn, project, NOW, summary, "f12") is None
    finally:
        conn.close()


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
            requests.auto_merge(repo, conn, project, NOW, MERGE, "f12")
    finally:
        conn.close()
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


def _with(repo: Path, rel: str, text: str) -> None:
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / rel).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", rel)


def _kept_gone(repo: Path) -> None:
    git(repo, "rm", "-q", ".softfield/cards/f10-one-queue.md")
    git(repo, "commit", "-q", "-m", "gone")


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


def _card_state(repo: Path, key: str) -> object:
    conn = metrics.open_db(_db(repo))
    try:
        row = conn.execute("SELECT state FROM milestones WHERE key = ?", (key,)).fetchone()
        return None if row is None else row["state"]
    finally:
        conn.close()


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


# --- `drop_seed`: the owner removes a seed they no longer want (f6-17) ------------------------

SEED_CARD = (
    "# Milestone F11: a test\n\n> **State:** idea · **Area:** factory\n\n## Notes\nA test.\n"
)


def _seeded(repo: Path, card: str = SEED_CARD) -> str:
    """F11's card on main and on the board, a thread with a pending message and a reply the
    owner hasn't answered; main's head."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "f11-test.md").write_text(card)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a seed")
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.upsert_milestone(conn, project, "f11-test", title="a test", state="idea")
        found = metrics.planner_thread(conn, project, "f11", NOW.isoformat())
        metrics.add_planner_message(conn, found["id"], "lead", NOW.isoformat(), "Noted.")
        for thread in ("f11", "f7"):
            metrics.queue_job(conn, project, "planner", f"{thread}#1", "a message", NOW.isoformat())
            metrics.upsert_owner_item(
                conn, project, planner.PLANNING, thread, text="answers", created=NOW.isoformat()
            )
    finally:
        conn.close()
    return git(repo, "rev-parse", "HEAD")


def _seeded_with_a_ticket(repo: Path) -> None:
    _seeded(repo)
    _later(repo, "f11-01-a")


def test_dropping_a_seed_removes_its_card_in_one_commit_and_closes_its_thread(repo):
    head = _seeded(repo)
    asked = _ask(repo, "drop_seed", "f11")
    assert _apply(repo) == ["drop_seed f11: removed .softfield/cards/f11-test.md"]
    assert _request(repo, asked) == (NOW.isoformat(), "removed .softfield/cards/f11-test.md")
    assert not (repo / ".softfield" / "cards" / "f11-test.md").exists()
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s").strip() == "F11 removed"
    changed = git(repo, "show", "--name-status", "--format=", "HEAD").split("\n")
    assert list(filter(None, changed)) == ["D\t.softfield/cards/f11-test.md"]
    assert git(repo, "status", "--porcelain") == ""
    assert [(m["author"], m["text"]) for m in _thread(repo, "f11")][-1] == (
        "lead",
        "Removed by the owner on 2026-10-01.",
    )
    # its planner row closes and its Needs-you item is answered; F7's stay open
    assert [(subject, done is None) for _, subject, _, done in _queued(repo)] == [
        ("f11#1", False),
        ("f7#1", True),
    ]
    assert [(subject, open_) for _, subject, _, open_ in _items(repo)] == [
        ("f11", False),
        ("f7", True),
    ]
    assert _card_state(repo, "f11-test") == "removed"
    assert _apply(repo) == []  # finished once


def test_dropping_a_seed_with_no_thread_makes_none(repo):
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f11-test.md").write_text(SEED_CARD)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a seed")
    asked = _ask(repo, "drop_seed", "f11-test")
    _apply(repo)
    assert _request(repo, asked)[1] == "removed .softfield/cards/f11-test.md"
    conn = metrics.open_db(_db(repo))
    try:
        assert conn.execute("SELECT count(*) FROM planner_threads").fetchone()[0] == 0
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("before", "subject", "error"),
    [
        (
            lambda repo: _seeded(repo, SEED_CARD.replace("idea", "building")),
            "f11",
            "F11 is building, not an idea: not removed",
        ),
        (
            _seeded_with_a_ticket,
            "f11",
            "F11 has tickets (.softfield/tasks/later/f11-01-a.md): not removed",
        ),
        (_seeded, "f13", "F13 has no card in .softfield/cards/: not removed"),
        (_seeded, "general", "the general thread is not a seed: not removed"),
        (_seeded, "../x", "a thread is a card's key or general, not '../x'"),
    ],
)
def test_a_drop_the_runner_cant_apply_is_refused_and_main_is_unchanged(
    repo, before, subject, error
):
    before(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "drop_seed", subject)
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert (repo / ".softfield" / "cards" / "f11-test.md").is_file()
    assert [m["text"] for m in _thread(repo, "f11")] == ["Noted."]
    assert all(done is None for *_, done in _queued(repo))
    assert _card_state(repo, "f11-test") == "idea"


def test_a_drop_waits_for_main(repo):
    _seeded(repo)
    git(repo, "checkout", "-q", "-b", "elsewhere")
    asked = _ask(repo, "drop_seed", "f11")
    assert _apply(repo) == ["drop_seed f11: waits for the repo to be on main"]
    assert _request(repo, asked) == (None, None)


def test_sending_a_merge_back_works_as_for_any_proposal(repo):
    head = _duplicates(repo)
    asked = _ask(repo, "send_back", "f12/merge-f12", _message("Keep F12.", p1="Not the same."))
    assert _apply(repo) == ["send_back f12/merge-f12: queued for the lead"]
    assert _request(repo, asked)[1] == "queued for the lead"
    owners = [m["text"] for m in _thread(repo, "f12") if m["author"] == "owner"]
    assert owners == [
        "I sent back your proposal “One queue, said twice” (merge-f12).\n"
        "- On its key point 1 (Notes): Not the same.\n\nKeep F12."
    ]
    assert git(repo, "rev-parse", "HEAD") == head
    assert (repo / ".softfield" / "cards" / "f12-queue-once.md").is_file()


# --- `priority`: f6-18's request, gone with the number (ADR 45, F222 D8) ----------------------


def _pick_order(repo: Path) -> list[str]:
    """The ready tickets in the order `dispatch.plan` runs them, as the run builds them."""
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 400)
    tickets = loop._dispatch_tickets(repo, ready, set(), set(), {}, NOW)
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

BUG = "bug-07-queue-order"
ORDER = ".softfield/order.txt"


def _board(repo: Path, cards: dict[str, object], bug: bool = False) -> str:
    """Each card on main with its priority and one ready ticket (or its state alone, for one
    not open), with a ready bug ticket when asked; main's head."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True, exist_ok=True)
    ready = repo / ".softfield" / "tasks" / "ready"
    ready.mkdir(parents=True, exist_ok=True)
    for key, priority in cards.items():
        header = f"**State:** ready · **Priority:** {priority}"
        if isinstance(priority, str):
            header = f"**State:** {priority}"
        else:
            ticket = _ticket(f"{key}-01-a").replace("milestone: f7", f"milestone: {key}")
            (ready / f"{key}-01-a.md").write_text(ticket)
        (docs / f"{key}-card.md").write_text(
            f"# Milestone {key.upper()}: a card\n\n> {header}\n\n## Outcome\n"
        )
    if bug:
        text = _ticket(BUG).replace("milestone: f7", "milestone: bugs\narea: factory")
        (ready / f"{BUG}.md").write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the board")
    return git(repo, "rev-parse", "HEAD")


def _moved(repo: Path, cards: dict[str, object], bug: bool = False) -> str:
    """`_board`, then the project's move to its list (F222 D4): the list in the numbers' order,
    and the numbers gone from the files (D8); main's head."""
    _board(repo, cards, bug)
    requests.move_to_list(repo)
    return git(repo, "rev-parse", "HEAD")


def _changed(repo: Path) -> list[str]:
    return sorted(git(repo, "show", "--name-only", "--format=", "HEAD").split())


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


# --- pause and resume (ADR 22 item 5, f5-18) --------------------------------------------------


def _pauses(repo: Path) -> list[tuple[object, object]]:
    """The runner's pause usage events: since, and until (None while it holds)."""
    conn = metrics.open_db(_db(repo))
    try:
        rows = conn.execute("SELECT * FROM usage_events WHERE kind = 'pause' ORDER BY id")
        return [(r["at"], r["resets_at"]) for r in rows]
    finally:
        conn.close()


def test_a_pause_stored_in_utc_answers_in_local_time(repo, paris):
    state = State()
    _ask(repo, "pause")
    _apply(repo, state, datetime(2026, 10, 29, 8, 0, tzinfo=UTC))
    _ask(repo, "pause")
    again = datetime(2026, 10, 29, 8, 5, tzinfo=UTC)
    assert _apply(repo, state, again) == ["pause: already paused, since 09:00"]
    assert state.owner_pause == "2026-10-29T08:00:00+00:00"


def test_a_pause_request_holds_the_runner_until_a_resume_request(repo):
    state = State()
    paused = _ask(repo, "pause")
    assert _apply(repo, state) == ["pause: paused: nothing runs until you resume"]
    assert state.owner_pause == NOW.isoformat() and state.paused_until is None
    assert _request(repo, paused) == (NOW.isoformat(), "paused: nothing runs until you resume")
    # Paused again: still since the first, which is when the line stopped.
    _ask(repo, "pause")
    later = NOW + timedelta(minutes=5)
    assert _apply(repo, state, later) == ["pause: already paused, since 12:00"]
    assert state.owner_pause == NOW.isoformat()
    assert _pauses(repo) == [(NOW.isoformat(), None)]  # open: "Stopped for you" while it holds
    resumed = _ask(repo, "resume")
    end = NOW + timedelta(minutes=20)
    assert _apply(repo, state, end) == ["resume: resumed"]
    assert state.owner_pause is None
    assert _request(repo, resumed) == (end.isoformat(), "resumed")
    assert _pauses(repo) == [(NOW.isoformat(), end.isoformat())]
    _ask(repo, "resume")
    assert _apply(repo, state, end) == ["resume: not paused"]
    assert _pauses(repo) == [(NOW.isoformat(), end.isoformat())]


def test_the_pause_is_the_factorys_whichever_project_takes_the_request(repo):
    """2026-11-16 and 2026-11-18: the top bar sends Pause and Resume with the project on screen.
    The pause sat in travel-companion's state while Softfield's direction ran, and three resumes
    sent from coaster-ranker answered "not paused". The open pause event is the factory's."""
    here, elsewhere = State(), State()  # two projects' states, one metrics database
    _ask(repo, "pause")
    _apply(repo, here)
    _ask(repo, "pause")
    later = NOW + timedelta(minutes=5)
    assert _apply(repo, elsewhere, later) == ["pause: already paused, since 12:00"]
    assert elsewhere.owner_pause == NOW.isoformat()
    _ask(repo, "resume")
    end = NOW + timedelta(minutes=20)
    assert _apply(repo, State(), end) == ["resume: resumed"]  # a third project's
    assert _pauses(repo) == [(NOW.isoformat(), end.isoformat())]


def test_a_pause_outlives_the_state_files_reload(repo):
    """A restart reads state.json again: the pause is in it, so the runner stays paused."""
    path = repo / ".softfield" / "var" / "runs" / "state.json"
    state = load_state(path)
    _ask(repo, "pause")
    _apply(repo, state)
    save_state(state, path)
    assert load_state(path).owner_pause == NOW.isoformat()


def test_the_pause_and_resume_requests_are_taken_during_a_wait(repo):
    """`take_switches`: a wait applies a resume as it does a switch; the rest waits for the
    pick, which may commit."""
    state = State(owner_pause=NOW.isoformat())
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.add_request(conn, project, "queue", "m4-12", None, NOW.isoformat())
        metrics.add_request(conn, project, "resume", None, None, NOW.isoformat())
        assert requests.take_switches(conn, project, state, NOW) == ["resume: resumed"]
        assert state.owner_pause is None
        assert [r["kind"] for r in metrics.open_requests(conn, project)] == ["queue"]
    finally:
        conn.close()


def test_the_newest_pause_or_resume_of_the_projects_is_the_one_taken(repo):
    """ADR 64: whichever project's row it is on; other requests, and other projects', wait."""
    state = State()
    conn = metrics.open_db(_db(repo))
    try:
        here, there, far = (
            metrics.upsert_project(conn, name) for name in (repo.name, "elsewhere", "far")
        )
        at = NOW.isoformat()
        for project, kind in (
            (there, "pause"),
            (here, "resume"),
            (there, "pause"),
            (far, "resume"),
        ):
            metrics.add_request(conn, project, kind, None, None, at)
        metrics.add_request(conn, here, "queue", "m4-12", None, at)
        assert requests.take_pauses(conn, {here, there}, state, NOW) == [
            f"pause: {requests.SENT_SINCE}",
            f"resume: {requests.SENT_SINCE}",
            "pause: paused: nothing runs until you resume",
        ]
        assert state.owner_pause == at and metrics.open_pause(conn) == at
        assert [r["kind"] for r in metrics.open_requests(conn, here)] == ["queue"]
        assert [r["kind"] for r in metrics.open_requests(conn, far)] == ["resume"]
    finally:
        conn.close()


def test_a_skip_still_open_at_a_pick_finds_its_job_had_ended(repo):
    """F381 D1: a skip is taken while the job runs; at a pick no job is in hand, so the one it
    named had ended, and nothing changes."""
    state = State()
    asked = _ask(repo, requests.SKIP, "m1-01-thing")
    assert _apply(repo, state) == ["skip m1-01-thing: it had ended"]
    assert _request(repo, asked) == (NOW.isoformat(), "it had ended")
    assert state == State()


def test_the_dashboard_may_send_a_skip():
    from factory_dashboard import requests as dashboard

    assert requests.SKIP == "skip" and requests.SKIP in dashboard.KINDS


def test_a_run_now_stays_open_until_the_pick_that_starts_its_row(repo):
    """F415 D1: the open request is what the runner remembers; applying the others leaves it."""
    asked = _ask(repo, requests.RUN_NOW, "m1-01-thing")
    skip = _ask(repo, requests.SKIP, "m1-02-other")
    state = State()
    assert _apply(repo, state) == ["skip m1-02-other: it had ended"]
    assert _request(repo, asked) == (None, None)
    assert _request(repo, skip)[1] == "it had ended"
    assert state == State()


def test_the_dashboard_may_send_a_run_now():
    from factory_dashboard import requests as dashboard

    assert requests.RUN_NOW == "run_now" and requests.RUN_NOW in dashboard.KINDS


# --- one project paused alone (F124 D2, D3) ---------------------------------------------------


def test_a_project_pauses_alone_and_resumes_by_request_without_a_clean_main(repo):
    """F124 D3: the project's own pause, kept in `projects.paused` as the time it took; the
    factory's pause (state.json, its usage event) is left alone. It changes the database only,
    so a branch other than main doesn't hold it."""
    git(repo, "checkout", "-q", "-b", "elsewhere")
    head = git(repo, "rev-parse", "HEAD")
    state = State()
    paused = _ask(repo, "pause_project")
    said = "paused by you: its tickets wait until you resume it"
    assert _apply(repo, state) == [f"pause_project: {said}"]
    assert _request(repo, paused) == (NOW.isoformat(), said)
    assert _projects_pause(repo) == NOW.isoformat()
    assert state.owner_pause is None and _pauses(repo) == []
    _ask(repo, "pause_project")
    later = NOW + timedelta(minutes=5)
    assert _apply(repo, state, later) == ["pause_project: already paused, since 12:00"]
    assert _projects_pause(repo) == NOW.isoformat()
    _ask(repo, "resume_project")
    assert _apply(repo, state, later) == ["resume_project: resumed"]
    assert _projects_pause(repo) is None
    _ask(repo, "resume_project")
    assert _apply(repo, state, later) == ["resume_project: not paused"]
    assert git(repo, "rev-parse", "HEAD") == head


def test_a_project_being_set_up_is_neither_paused_nor_resumed_by_request(repo):
    """F124 D3: "setting up" is ADR 00's approval's to release, never turned into a pause."""
    _ask(repo, "pause_project")
    _ask(repo, "resume_project")
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    said = "being set up: it joins the factory once its ADR 00 is approved"
    assert _apply(repo) == [f"pause_project: {said}", f"resume_project: {said}"]
    assert _projects_pause(repo) == metrics.SETTING_UP


def test_paused_by_you_reads_a_time_only():
    """F124 D2: nothing else parses the column."""
    assert metrics.paused_by_you(NOW.isoformat()) == NOW.isoformat()
    for other in (None, metrics.SETTING_UP, metrics.FORGOTTEN, ""):
        assert metrics.paused_by_you(other) is None


def test_the_dashboard_sends_a_projects_pause_and_resume():
    from factory_dashboard.requests import KINDS

    assert {requests.PAUSE_PROJECT, requests.RESUME_PROJECT} <= set(KINDS)


# --- a project archived (F262 D1-D3) ----------------------------------------------------------


def test_a_project_is_archived_and_unarchived_by_request(repo):
    """F262 D1, D2: `projects.paused` says "archived"; a paused project is archived too."""
    _ask(repo, "pause_project")
    _apply(repo)
    _ask(repo, "archive_project")
    assert _apply(repo) == ["archive_project: archived: off the picker, its tickets wait"]
    assert _projects_pause(repo) == "archived"
    _ask(repo, "archive_project")
    assert _apply(repo) == ["archive_project: already archived"]
    _ask(repo, "unarchive_project")
    assert _apply(repo) == ["unarchive_project: unarchived: back in the list, last"]
    assert _projects_pause(repo) is None
    _ask(repo, "unarchive_project")
    assert _apply(repo) == ["unarchive_project: not archived"]


def test_an_unarchived_project_comes_back_last_though_no_order_moved_it(repo):
    """F262 D5: archived first, with no new order sent while archived, Unarchive still puts it
    last, as its result says (live: waifu-gallery archived in place 3 kept it)."""
    _ask(repo, "archive_project")
    conn = metrics.open_db(_db(repo))
    try:
        metrics.upsert_project(conn, "coucou")
        metrics.set_project_order(conn, [repo.name, "coucou"])
    finally:
        conn.close()
    _apply(repo)
    _ask(repo, "unarchive_project")
    assert _apply(repo) == ["unarchive_project: unarchived: back in the list, last"]
    conn = metrics.open_db(_db(repo))
    try:
        assert [p.name for p in metrics.projects_in_order(conn)] == ["coucou", repo.name]
    finally:
        conn.close()


def test_a_project_being_set_up_is_not_archived_by_request(repo):
    _ask(repo, "archive_project")
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    said = "being set up: it joins the factory once its ADR 00 is approved"
    assert _apply(repo) == [f"archive_project: {said}"]
    assert _projects_pause(repo) == metrics.SETTING_UP


def test_is_archived_is_true_for_archived_only():
    rows = [metrics.ProjectRow("a", None, None, 1, p) for p in (None, "archived", "x")]
    assert [metrics.is_archived(r) for r in rows] == [False, True, False]
    assert metrics.paused_by_you(metrics.ARCHIVED) is None


def test_projects_in_order_still_returns_an_archived_project(repo):
    _ask(repo, "archive_project")
    _apply(repo)
    conn = metrics.open_db(_db(repo))
    try:
        assert [p.name for p in metrics.projects_in_order(conn)] == [repo.name]
    finally:
        conn.close()


def test_the_dashboard_sends_an_archive_and_unarchive():
    from factory_dashboard.requests import KINDS

    assert {requests.ARCHIVE_PROJECT, requests.UNARCHIVE_PROJECT} <= set(KINDS)


# --- a thread starred (F333 D1, D3) -----------------------------------------------------------

LATER_TIME = NOW + timedelta(minutes=5)


def _starred(repo: Path, card: str) -> object:
    """The thread's ``starred``, or "no thread" when the card has none."""
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        found = None if project is None else metrics.find_thread(conn, project, card)
        return "no thread" if found is None else found["starred"]
    finally:
        conn.close()


def _star_card(repo: Path, name: str = "f333-star-it") -> None:
    (repo / ".softfield" / "cards").mkdir(parents=True, exist_ok=True)
    (repo / ".softfield" / "cards" / f"{name}.md").write_text("# Milestone F333: Star it\n")


def test_a_star_request_stars_a_card_with_no_thread_yet_at_the_requests_time(repo):
    """D1: the thread row is made, as a plant's is; starred holds when the owner asked."""
    _star_card(repo)
    assert _starred(repo, "f333") == "no thread"
    asked = _ask(repo, "star", "f333", "on")
    assert _apply(repo, at=LATER_TIME) == ["star f333: starred F333"]
    assert _starred(repo, "f333") == NOW.isoformat()
    assert _request(repo, asked) == (LATER_TIME.isoformat(), "starred F333")
    _ask(repo, "star", "f333-star-it", "on")
    assert _apply(repo, at=LATER_TIME) == ["star f333-star-it: F333 is starred already"]
    assert _starred(repo, "f333") == NOW.isoformat()


def test_a_star_request_off_unstars_the_thread(repo):
    _star_card(repo)
    _ask(repo, "star", "f333", "on")
    _ask(repo, "star", "f333", "off")
    assert _apply(repo) == ["star f333: starred F333", "star f333: unstarred F333"]
    assert _starred(repo, "f333") is None
    _ask(repo, "star", "f333", "off")
    assert _apply(repo) == ["star f333: F333 is not starred"]


def test_a_star_request_is_refused_with_a_plain_reason(repo):
    """D3: on or off only; a card the project doesn't have, or no card, is refused and no
    thread is made."""
    _star_card(repo)
    _ask(repo, "star", "f333", "yes")
    _ask(repo, "star", "f404", "on")
    _ask(repo, "star", "general", "on")
    _ask(repo, "star", "../etc", "on")
    assert _apply(repo) == [
        "star f333: star is on or off, not 'yes'",
        "star f404: this project has no card F404",
        "star general: only a card's thread is starred, not the general one",
        "star ../etc: a thread is a card's key or general, not '../etc'",
    ]
    assert _starred(repo, "f333") == "no thread"
    assert _starred(repo, "f404") == "no thread"
    assert _starred(repo, "general") == "no thread"


def test_the_dashboard_sends_a_star():
    from factory_dashboard.requests import KINDS

    assert requests.STAR in KINDS


# --- a project forgotten (F273 D1-D4) ----------------------------------------------------------


def _count_rows(repo: Path) -> dict[str, int]:
    conn = metrics.open_db(_db(repo))
    try:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        counts = "SELECT COUNT(*) FROM "  # the names come from sqlite_master
        return {t: conn.execute(counts + f'"{t}"').fetchone()[0] for t in tables}
    finally:
        conn.close()


def test_an_archived_project_is_forgotten_by_request(repo):
    _ask(repo, "archive_project")
    _apply(repo)
    before = _count_rows(repo)
    _ask(repo, "forget_project")
    [said] = _apply(repo)
    assert said == (
        "forget_project: forgotten: off every page; `softfield create` in its folder brings it back"
    )
    assert _projects_pause(repo) == metrics.FORGOTTEN
    after = _count_rows(repo)
    assert after.pop("owner_requests") >= before.pop("owner_requests")
    assert {t: n for t, n in after.items() if t in before and n < before[t]} == {}
    _ask(repo, "forget_project")
    assert _apply(repo) == ["forget_project: already forgotten"]


def test_a_project_not_archived_is_not_forgotten_by_request(repo):
    _ask(repo, "forget_project")
    assert _apply(repo) == ["forget_project: archive it first"]
    assert _projects_pause(repo) is None
    _ask(repo, "pause_project")
    _apply(repo)
    paused = _projects_pause(repo)
    _ask(repo, "forget_project")
    assert _apply(repo) == ["forget_project: archive it first"]
    assert _projects_pause(repo) == paused
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    _ask(repo, "forget_project")
    assert _apply(repo) == ["forget_project: archive it first"]
    assert _projects_pause(repo) == metrics.SETTING_UP


def test_a_project_whose_app_runs_is_not_forgotten(repo, monkeypatch):
    from runner import stacks

    stack = stacks.Stack(project="p", repo=repo, service="web")
    monkeypatch.setattr(stacks, "stack_for", lambda r: stack)
    word = {"w": stacks.RUNNING}
    monkeypatch.setattr(stacks, "state", lambda s: stacks.StackState(word["w"]))
    _ask(repo, "archive_project")
    _apply(repo)
    busy = (stacks.STOPPING, stacks.UPDATING)  # not down yet, or the old app still answers
    for up in (stacks.RUNNING, stacks.STARTING, stacks.UPDATE_FAILED, *busy):
        word["w"] = up
        _ask(repo, "forget_project")
        assert _apply(repo) == ["forget_project: its app is running: stop it first"], up
        assert _projects_pause(repo) == metrics.ARCHIVED
    word["w"] = stacks.STOPPED
    _ask(repo, "forget_project")
    assert _apply(repo)[0].startswith("forget_project: forgotten")
    assert _projects_pause(repo) == metrics.FORGOTTEN


def test_the_dashboard_sends_a_forget():
    from factory_dashboard.requests import KINDS

    assert requests.FORGET_PROJECT in KINDS


# --- the owner's words a request refused, until they dismiss them (F31 D9) -------------------

BAD_PLANT = json.dumps({"title": "Ducks\nagain", "thoughts": "Rubber ones."})  # two lines


def _row(repo: Path, request_id: int) -> sqlite3.Row:
    conn = metrics.open_db(_db(repo))
    try:
        row = metrics.find_request(conn, request_id)
        assert row is not None
        return row
    finally:
        conn.close()


def test_a_refused_plant_is_dismissed_once_and_keeps_its_words(repo):
    planted = _ask(repo, "plant", None, BAD_PLANT)
    _apply(repo)
    row = _row(repo, planted)
    assert requests.refused(row)
    assert requests.owners_words(row) == requests.Words("Ducks\nagain", "Rubber ones.")
    later = NOW + timedelta(minutes=5)
    dismissed = _ask(repo, "dismiss", str(planted))
    assert _apply(repo, at=later) == [f"dismiss {planted}: dismissed request {planted}"]
    assert _request(repo, dismissed) == (later.isoformat(), f"dismissed request {planted}")
    row = _row(repo, planted)
    assert row["dismissed"] == later.isoformat()
    assert row["value"] == BAD_PLANT and not requests.refused(row)  # its words stay
    _ask(repo, "dismiss", str(planted))
    assert _apply(repo) == [f"dismiss {planted}: request {planted} is dismissed already"]


@pytest.mark.parametrize(
    ("kind", "subject", "value", "result", "error"),
    [
        # worked: nothing to dismiss
        ("plan_message", "f7", _message("Go."), "queued for the lead", "wasn't refused"),
        ("plant", None, BAD_PLANT, "planted .softfield/cards/f12-ducks.md", "wasn't refused"),
        # not done yet
        ("plant", None, BAD_PLANT, None, "wasn't refused"),
        # refused, but no words of the owner's: they show elsewhere
        ("approve_plan", "f7", None, "there is no plan/f7 to approve", "carries no words"),
        ("pause", None, None, "already paused, since 12:00", "carries no words"),
        ("plant", "general/seed-1", None, "the general thread has no proposal", "no words"),
    ],
)
def test_dismiss_refuses_a_request_not_refused_or_without_words(
    repo, kind, subject, value, result, error
):
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        target = metrics.add_request(conn, project, kind, subject, value, NOW.isoformat())
        if result is not None:
            metrics.finish_request(conn, target, NOW.isoformat(), result)
    finally:
        conn.close()
    if result is None:  # off main, the plant waits: the dismiss alone is applied
        git(repo, "checkout", "-q", "-b", "elsewhere")
    asked = _ask(repo, "dismiss", str(target))
    _apply(repo)
    done, said = _request(repo, asked)
    assert done == NOW.isoformat() and error in str(said)
    assert _row(repo, target)["dismissed"] is None


@pytest.mark.parametrize("subject", [None, "", "x", "12a", "99", "1" * 40])
def test_dismiss_names_a_request_by_its_id(repo, subject):
    asked = _ask(repo, "dismiss", subject)
    _apply(repo)
    done, said = _request(repo, asked)
    assert done == NOW.isoformat() and "request" in str(said)
    assert not str(said).startswith("dismissed")


def test_another_projects_refused_request_isnt_dismissed(repo):
    conn = metrics.open_db(_db(repo))
    try:
        other = metrics.upsert_project(conn, "elsewhere")
        target = metrics.add_request(conn, other, "plant", None, BAD_PLANT, NOW.isoformat())
        metrics.finish_request(conn, target, NOW.isoformat(), "an idea has a title, …")
    finally:
        conn.close()
    asked = _ask(repo, "dismiss", str(target))
    _apply(repo)
    assert _request(repo, asked)[1] == f"there is no request {target}"
    assert _row(repo, target)["dismissed"] is None


@pytest.mark.parametrize(
    ("kind", "subject", "value", "words"),
    [
        ("plant", None, BAD_PLANT, ("Ducks\nagain", "Rubber ones.")),
        ("plant", None, '{"title": "  Ducks  "}', ("Ducks", "")),
        # read leniently: words the runner couldn't read are still the owner's
        ("plant", None, "Ducks, rubber ones", ("", "Ducks, rubber ones")),
        ("plant", None, '{"title": ["Ducks"]}', ("", '{"title": ["Ducks"]}')),
        ("plan_message", "f7", _message("Go.", p2="Shorter."), ("", "Go.\n\nOn point 2: Shorter.")),
        ("send_back", "f7/adr-23", _message("", p1="No."), ("", "On point 1: No.")),
        ("plan_message", "f7", "not json", ("", "not json")),
        ("save_memory", "you", '{"text": "  # Mine\\n", "base": "0a"}', ("", "  # Mine\n")),
        ("save_memory", "you", "not json", ("", "not json")),
        ("save_memory", "you", '{"text": "a \\ud83d"}', ("", "a ?")),  # a page can show it
        # no words
        ("save_memory", "you", '{"text": " \\n", "base": "0a"}', None),
        ("plant", "general/seed-1", None, None),
        ("plant", None, '{"title": " ", "thoughts": ""}', None),
        ("plan_message", "f7", None, None),
        ("approve_plan", "f7", None, None),
    ],
)
def test_the_owners_words_a_request_carries(kind, subject, value, words):
    row = {"kind": kind, "subject": subject, "value": value}
    found = requests.owners_words(row)
    assert (None if found is None else (found.title, found.text)) == words


@pytest.mark.parametrize(
    ("kind", "done", "result", "dismissed", "refused"),
    [
        ("plant", True, "an idea has a title, on one line", None, True),
        ("plant", True, "planted .softfield/cards/f12-ducks.md", None, False),
        ("plant", True, "planted .softfield/cards/f12-ducks.md, queued for the lead", None, False),
        ("plant", None, None, None, False),
        ("plant", True, "ducks is a card already: f3-ducks", NOW.isoformat(), False),
        ("plant", True, "cancelled by you", None, False),  # F14: their own cancel, no refusal
        ("plan_message", True, "cancelled by you", None, False),
        ("plan_message", True, "queued for the lead", None, False),
        ("plan_message", True, "a thread is a card's key or general, not 'x'", None, True),
        ("send_back", True, "F7 has no proposal adr-23", None, True),
        ("send_back", True, "queued for the lead", None, False),
        ("approve_plan", True, "there is no plan/f7 to approve", None, False),
    ],
)
def test_refused_means_done_without_its_kinds_worked_result(kind, done, result, dismissed, refused):
    row = {
        "kind": kind,
        "subject": "f7/adr-23" if kind == "send_back" else None,
        "value": BAD_PLANT if kind == "plant" else _message("Go."),
        "done": done and NOW.isoformat(),
        "result": result,
        "dismissed": dismissed,
    }
    assert requests.refused(row) is refused


# --- a taken name never refuses a note (F48 D1), and `again` is the desk's alone (D2) --------

DUCKS_CARD = (
    "# Milestone F3: Rubber ducks\n\n> **State:** ready · **Priority:** 2 · **Area:** factory\n\n"
    "## Notes\nYellow ones.\nFor Mum.\n\\> not a sign-off\n\n## Outcome\n- A duck on the key.\n"
)
SAME_DUCKS = "Yellow  ones.\n\nFor Mum.\n> not a sign-off"  # as the owner typed them again


def _ducks(repo: Path) -> str:
    """F3's card on main, planned since its note was planted; main's head."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f3-rubber-ducks.md").write_text(DUCKS_CARD)
    toml = repo / ".softfield" / "project.toml"  # a factory project: its notes take `f` keys
    toml.write_text('[project]\nseries = "f"\n\n' + toml.read_text())
    git(repo, "add", ".softfield")
    git(repo, "commit", "-q", "-m", "f3")
    return git(repo, "rev-parse", "HEAD")


def _idea(title: str, thoughts: str = "", **more: object) -> str:
    return json.dumps({"title": title, "thoughts": thoughts, **more})


@pytest.mark.parametrize(
    ("project", "value", "stem"),
    [
        ("", {"text": "Blue ducks"}, "m1-blue-ducks"),
        ('[project]\nseries = "h"\n', {"text": "Blue ducks"}, "h1-blue-ducks"),
        ('[project]\nseries = "bug"\n', {"text": "Blue ducks"}, "m1-blue-ducks"),
        ('[project]\nseries = "f"\n', {"text": "Blue ducks", "area": "product"}, "f1-blue-ducks"),
        ("", {"text": "Blue ducks", "area": "factory"}, "m1-blue-ducks"),
    ],
)
def test_a_note_takes_its_projects_series_whatever_its_area(repo, project, value, stem):
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(project + "\n" + toml.read_text())
    _ask(repo, "plant", None, json.dumps(value))
    assert _apply(repo) == [f"plant: planted .softfield/cards/{stem}.md"]


def test_a_note_whose_slug_a_card_has_with_other_words_plants_a_second_card(repo):
    """Two notes that only start alike: each its own card, `-2` then `-3`, asked about too."""
    _ducks(repo)
    second = _ask(repo, "plant", None, _idea("Rubber ducks", "Blue ones this time."))
    third = _ask(repo, "plant", None, _idea("Rubber ducks", "And a red one?", ask=True))
    _apply(repo)
    assert _request(repo, second)[1] == "planted .softfield/cards/f4-rubber-ducks-2.md"
    assert _request(repo, third)[1] == (
        "planted .softfield/cards/f5-rubber-ducks-3.md, queued for the lead"
    )
    assert not requests.refused(_row(repo, second)) and not requests.refused(_row(repo, third))
    milestones = repo / ".softfield" / "cards"
    assert (milestones / "f3-rubber-ducks.md").read_text() == DUCKS_CARD  # the taken card stays
    assert (
        (milestones / "f4-rubber-ducks-2.md")
        .read_text()
        .endswith("## Notes\nBlue ones this time.\n")
    )
    assert (milestones / "f5-rubber-ducks-3.md").read_text().endswith("## Notes\nAnd a red one?\n")
    assert [m["text"] for m in _thread(repo, "f5")] == ["Rubber ducks\n\nAnd a red one?"]
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


@pytest.mark.parametrize(
    ("value", "stem"),
    [
        (_idea("Rubber ducks", SAME_DUCKS, ask=True), "f3-rubber-ducks"),
        (_idea("Rubber ducks"), "f3-rubber-ducks"),  # a title alone, and the card holds it
        (_idea("Rubber ducks", "Blue ones this time."), "f4-rubber-ducks-2"),  # the second card's
    ],
)
def test_the_same_words_again_are_planted_already_and_write_nothing(repo, value, stem):
    """A retried note that was planted in the meantime: its card is named, nothing is written,
    no message is sent, and the result is a worked one, so it never lands on the desk."""
    _ducks(repo)
    _ask(repo, "plant", None, _idea("Rubber ducks", "Blue ones this time."))
    _apply(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "plant", None, value)
    assert _apply(repo) == [f"plant: planted already: .softfield/cards/{stem}.md"]
    assert _request(repo, asked) == (
        NOW.isoformat(),
        f"planted already: .softfield/cards/{stem}.md",
    )
    assert not requests.refused(_row(repo, asked))
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert sorted(p.name for p in (repo / ".softfield" / "cards").glob("*.md")) == [
        "f3-rubber-ducks.md",
        "f4-rubber-ducks-2.md",
    ]
    assert _queued(repo) == []


def test_a_one_box_note_cut_for_its_heading_is_planted_already_under_another_title(repo):
    """F31 D7: the lead names the card, so the cut heading is gone from it; the note's words
    under Notes still say it is the same note."""
    note = "The didnt go through cards try again " + "and again " * 8 + "until they are dismissed."
    _ducks(repo)
    _ask(repo, "plant", None, json.dumps({"text": note}))
    [line] = _apply(repo)
    rel = line.removeprefix("plant: planted ")
    doc = (repo / rel).read_text()
    title = doc.splitlines()[0]
    assert title.endswith("…")
    (repo / rel).write_text(doc.replace(title, "# Milestone F4: Try again plants a note, once"))
    git(repo, "commit", "-q", "-am", "the lead names the card")
    asked = _ask(repo, "plant", None, json.dumps({"text": note, "again": "1"}))
    _apply(repo)
    assert _request(repo, asked)[1] == f"planted already: {rel}"


def test_the_runner_reads_nothing_from_again(repo):
    """F48 D2: the retried request's id rides in the value for the desk; a plant and a message
    carrying it are applied as any other."""
    _ducks(repo)
    planted = _ask(repo, "plant", None, _idea("Parallel planners", again="7"))
    said = _ask(repo, "plan_message", "f3", json.dumps({"text": "Go.", "again": "8"}))
    _apply(repo)
    assert _request(repo, planted)[1] == "planted .softfield/cards/f4-parallel-planners.md"
    assert _request(repo, said)[1] == "queued for the lead"
    assert [m["text"] for m in _thread(repo, "f3")] == ["Go."]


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
    assert milestone.card("f7-one-queue", doc).state == "building"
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


# --- `runner reserve` and `runner run --use-reserve` (ADR 22 item 4, f8 D4) ------------------


@pytest.fixture
def at_now(monkeypatch):
    monkeypatch.setattr(session, "now", lambda: NOW)


def _switches(repo: Path) -> dict[str, str]:
    return load_state(repo / ".softfield" / "var" / "runs" / "state.json").switches


def test_runner_reserve_records_the_same_as_the_request(in_repo, at_now, capsys):  # noqa: F811
    _ask(in_repo, "reserve", "week", "on")
    assert cli.main(["accept", "99"]) == 1  # any command applies the dashboard's request
    by_request = _switches(in_repo)
    (in_repo / ".softfield" / "var" / "runs" / "state.json").unlink()
    assert cli.main(["reserve", "week", "on"]) == 0
    assert _switches(in_repo) == by_request == {"week": NOW.isoformat()}
    assert "on until Fri 12:00" in capsys.readouterr().out
    assert cli.main(["reserve", "five-hour", "on"]) == 0
    assert cli.main(["reserve", "week", "off"]) == 0
    assert _switches(in_repo) == {"five_hour": NOW.isoformat()}


def test_runner_reserve_during_a_live_run_leaves_it_to_the_run(in_repo, at_now, capsys):  # noqa: F811
    """The run is state.json's writer while it lives: it takes the switch at its next pick."""
    conn = metrics.open_db(_db(in_repo))
    project = metrics.upsert_project(conn, in_repo.name)
    beat = (NOW - timedelta(seconds=30)).isoformat()
    metrics.upsert_run(conn, project, "20261001-115900", started=beat, heartbeat=beat)
    conn.close()
    assert cli.main(["reserve", "five-hour", "on"]) == 0
    assert _switches(in_repo) == {}
    conn = metrics.open_db(_db(in_repo))
    [row] = metrics.open_requests(conn, project)
    conn.close()
    assert (row["kind"], row["subject"], row["value"]) == ("reserve", "five_hour", "on")
    assert "the run turns it on at its next pick" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("flag", "expected"),
    [
        (["--use-reserve"], {"week", "five_hour"}),
        (["--use-reserve", "week"], {"week"}),
        (["--use-reserve", "five-hour"], {"five_hour"}),
        ([], set()),
    ],
)
def test_use_reserve_turns_the_switches_on_for_24_hours(
    in_repo,  # noqa: F811
    at_now,
    monkeypatch,
    flag,
    expected,
):
    seen: list[set[str]] = []

    def run_session(cfg, *, once, dry_run, escalate):
        state = load_state(cfg.runs_dir / "state.json")
        seen.append({s for s in ("week", "five_hour") if session.switch_on(state, s, NOW)})
        return None

    monkeypatch.setattr(cli, "run_session", run_session)
    assert cli.main(["run", "--here", *flag]) == 0
    assert seen == [expected]
    assert set(_switches(in_repo)) == expected
    assert all(on == NOW.isoformat() for on in _switches(in_repo).values())


def test_a_restart_doesnt_turn_the_switches_on_again(in_repo, at_now, monkeypatch):  # noqa: F811
    """A restart runs the same arguments: `--use-reserve` keeps its first 24 hours."""
    state_path = in_repo / ".softfield" / "var" / "runs" / "state.json"
    save_state(State(switches={"week": (NOW - timedelta(hours=10)).isoformat()}), state_path)
    monkeypatch.setattr(cli, "run_session", lambda cfg, **kw: None)
    monkeypatch.setenv(cli.RESTARTED_ENV, "1")
    assert cli.main(["run", "--here", "--use-reserve"]) == 0
    assert load_state(state_path).switches == {"week": (NOW - timedelta(hours=10)).isoformat()}
    assert cli.RESTARTED_ENV not in os.environ


# --- at the start of every command (f5 D2) --------------------------------------------------


def test_a_request_made_while_nothing_runs_is_applied_by_the_next_command(in_repo, capsys):  # noqa: F811
    _later(in_repo, "m4-12-a", "m4-13-b")
    asked = _ask(in_repo, "queue", "m4-12-a")
    assert cli.main(["queue", "m4-13"]) == 0
    assert (in_repo / ".softfield" / "tasks" / "ready" / "m4-12-a.md").is_file()
    assert (in_repo / ".softfield" / "tasks" / "ready" / "m4-13-b.md").is_file()
    subjects = git(in_repo, "log", "-2", "--format=%s").splitlines()
    assert subjects == ["queue m4-13-b", "queue m4-12-a"]
    assert _request(in_repo, asked)[1] == "queued m4-12-a"
    assert "queued m4-12-a" in capsys.readouterr().out


def test_a_live_run_applies_its_own_requests_not_another_command(in_repo):  # noqa: F811
    _later(in_repo, "m4-12-a")
    asked = _ask(in_repo, "queue", "m4-12-a")
    conn = metrics.open_db(_db(in_repo))
    project = metrics.upsert_project(conn, in_repo.name)
    beat = (datetime.now(UTC) - timedelta(seconds=30)).isoformat()
    metrics.upsert_run(conn, project, "20261003-120000", started=beat, heartbeat=beat)
    conn.close()
    assert cli.main(["accept", "99"]) == 1  # any command; this one changes nothing
    assert _request(in_repo, asked) == (None, None)
    assert (in_repo / ".softfield" / "tasks" / "later" / "m4-12-a.md").is_file()


def test_a_live_bench_doesnt_hold_the_requests_back(in_repo):  # noqa: F811
    """A bench runs beside the runner (2026-10-04) and never applies requests."""
    _later(in_repo, "m4-12-a")
    asked = _ask(in_repo, "queue", "m4-12-a")
    conn = metrics.open_db(_db(in_repo))
    project = metrics.upsert_project(conn, in_repo.name)
    beat = (datetime.now(UTC) - timedelta(seconds=30)).isoformat()
    metrics.upsert_run(
        conn, project, "bench-20261003-120000", command="bench", started=beat, heartbeat=beat
    )
    conn.close()
    cli.main(["accept", "99"])
    assert (in_repo / ".softfield" / "tasks" / "ready" / "m4-12-a.md").is_file()
    assert _request(in_repo, asked)[1] == "queued m4-12-a"


def test_the_checks_never_apply_requests(in_repo):  # noqa: F811
    """check-all runs inside jobs and as the pre-commit hook: a commit there would land on a
    task branch, or in the middle of the owner's own."""
    _later(in_repo, "m4-12-a")
    asked = _ask(in_repo, "queue", "m4-12-a")
    cli.main(["check-layout"])
    assert _request(in_repo, asked) == (None, None)


# --- reject: "won't do" (F31 D2) ---------------------------------------------------------------

ADR_30: dict[str, Any] = {
    "id": "adr-30",
    "kind": "adr",
    "title": "One queue",
    "path": ".softfield/adr/30-one-queue.md",
}
PLAN_F7: dict[str, Any] = {"id": "plan-f7", "kind": "plan", "title": "F7 plan", "path": None}
REPLAN_F7: dict[str, Any] = {
    "id": "replan-f7",
    "kind": "replan",
    "title": "F7 redirected",
    "path": None,
}


def _reply(repo: Path, thread: str, *proposals: dict[str, Any]) -> None:
    """The lead's reply on ``thread`` listing ``proposals``, waiting for the owner's answers."""
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        found = metrics.planner_thread(conn, project, thread, NOW.isoformat())
        metrics.add_planner_message(
            conn, found["id"], "lead", NOW.isoformat(), "Here.", proposals=list(proposals)
        )
        metrics.upsert_owner_item(
            conn, project, planner.PLANNING, thread, text="answers", created=NOW.isoformat()
        )
    finally:
        conn.close()


def _why(repo: Path, card: str) -> object:
    conn = metrics.open_db(_db(repo))
    try:
        row = conn.execute(
            "SELECT archived_why FROM planner_threads WHERE card = ?", (card,)
        ).fetchone()
        return None if row is None else row["archived_why"]
    finally:
        conn.close()


def test_rejecting_a_plan_drops_its_drafts_and_an_unbuilt_card(repo):
    """F7 is planning with no ticket: its branch goes (the ADR drafted on it with the plan),
    its doc is removed in a commit of its own, and the thread closes as rejected."""
    _card(repo)
    _plan(
        repo,
        {
            ".softfield/adr/30-one-queue.md": "# ADR 30\n",
            ".softfield/tasks/later/f7-01-a.md": _ticket("f7-01-a"),
        },
    )
    _reply(repo, "f7", ADR_30, PLAN_F7)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "reject", "f7/plan-f7")
    _apply(repo)
    result = _request(repo, asked)[1]
    assert result == "rejected the drafts on plan/f7 (adr-30, plan-f7); F7 removed"
    assert git(repo, "branch", "--list", "plan/f7") == ""
    assert not (repo / ".softfield" / "cards" / "f7-one-queue.md").exists()
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s").strip() == "F7 rejected"
    assert git(repo, "status", "--porcelain") == ""
    assert _archived(repo, "f7") and _why(repo, "f7") == "rejected"
    assert _thread(repo, "f7")[-1]["text"] == "Rejected by the owner on 2026-10-01: won't do"
    assert _items(repo) == [(planner.PLANNING, "f7", None, False)]


def test_rejecting_a_replan_keeps_a_building_card_and_its_tickets(repo):
    _card(repo)
    doc = repo / ".softfield" / "cards" / "f7-one-queue.md"
    doc.write_text(CARD.replace("planning", "building"))
    write_task(repo / ".softfield" / "tasks" / "ready", "f7-01-a")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "building")
    _plan(repo, {".softfield/tasks/ready/f7-01-a.md": "changed\n"})
    _reply(repo, "f7", REPLAN_F7)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "reject", "f7/replan-f7")
    _apply(repo)
    assert _request(repo, asked)[1] == "rejected the drafts on plan/f7 (replan-f7)"
    assert git(repo, "branch", "--list", "plan/f7") == ""
    assert git(repo, "rev-parse", "HEAD") == head  # nothing committed
    assert doc.is_file() and (repo / ".softfield" / "tasks" / "ready" / "f7-01-a.md").is_file()
    assert _why(repo, "f7") == "rejected"


def test_rejecting_a_merge_commits_nothing_and_settles_it(repo):
    head = _duplicates(repo)
    asked = _ask(repo, "reject", "f12/merge-f12")
    _apply(repo)
    assert _request(repo, asked)[1] == "rejected merge-f12"
    assert git(repo, "rev-parse", "HEAD") == head
    assert (repo / ".softfield" / "cards" / "f12-queue-once.md").read_text() == DUPLICATE
    assert _why(repo, "f12") == "rejected"


@pytest.mark.parametrize(
    ("subject", "result"),
    [
        ("f12/nope", "F12's latest reply has no proposal nope: not rejected"),
        ("f12", "a reject names <thread>/<proposal id>, not 'f12'"),
        ("f12/merge-f12", "merge-f12 is settled already: not rejected"),
    ],
)
def test_a_reject_the_runner_cant_apply_changes_nothing(repo, subject, result):
    head = _duplicates(repo)
    if subject == "f12/merge-f12":  # rejected once already
        _ask(repo, "reject", "f12/merge-f12")
        _apply(repo)
        conn = metrics.open_db(_db(repo))
        try:  # open again, so only the reject's settling is left to refuse it
            conn.execute("UPDATE planner_threads SET archived = NULL WHERE card = 'f12'")
        finally:
            conn.close()
    asked = _ask(repo, "reject", subject)
    _apply(repo)
    assert _request(repo, asked)[1] == result
    assert git(repo, "rev-parse", "HEAD") == head


def test_one_proposal_approved_and_one_rejected_closes_as_approved(repo):
    """The general thread lists a merge and a seed: approving the merge leaves the seed open;
    rejecting the seed closes the thread, as approved since something was."""
    _duplicates(repo, thread="general")
    seed: dict[str, Any] = {
        "id": "seed-1",
        "kind": "seed",
        "title": "Ducks",
        "path": None,
        "key_points": [],
    }
    _reply(repo, "general", MERGE, seed)
    _ask(repo, "approve_plan", "general")
    _apply(repo)
    assert not _archived(repo, "general")
    asked = _ask(repo, "reject", "general/seed-1")
    _apply(repo)
    assert _request(repo, asked)[1] == "rejected seed-1"
    assert _archived(repo, "general") and _why(repo, "general") == "approved"
    # the closing line doesn't call the reject an approval
    assert _thread(repo, "general")[-1]["text"] == (
        "Settled by the owner on 2026-10-01: rejected seed-1"
    )


def test_planting_the_last_open_seed_of_a_card_thread_closes_it(repo):
    """f303-05: a card thread's seed settles on that thread, as approving a plan does."""
    _duplicates(repo)
    seed: dict[str, Any] = {
        "id": "seed-1",
        "kind": "seed",
        "title": "Ducks",
        "path": None,
        "key_points": [],
    }
    _reply(repo, "f12", seed, {**seed, "id": "seed-2", "title": "Geese"})
    _ask(repo, "plant", "f12/seed-1", None)
    _apply(repo)
    assert not _archived(repo, "f12")  # seed-2 is still open
    asked = _ask(repo, "plant", "f12/seed-2", None)
    _apply(repo)
    result = _request(repo, asked)[1]
    assert str(result).startswith("planted ")
    assert _archived(repo, "f12") and _why(repo, "f12") == "approved"
    assert _thread(repo, "f12")[-1]["text"] == f"Approved by the owner on 2026-10-01: {result}"


def test_approving_a_plan_leaves_a_rejected_merge_alone(repo):
    """Won't do (F31 D2) holds: a later Approve plan on the thread doesn't merge the cards
    the owner rejected the merge of. F12 keeps its card."""
    head = _duplicates(repo)
    _ask(repo, "reject", "f12/merge-f12")
    _apply(repo)
    asked = _ask(repo, "approve_plan", "f12")
    _apply(repo)
    assert _request(repo, asked)[1] == "there is no plan/f12 to approve"
    assert git(repo, "rev-parse", "HEAD") == head
    assert (repo / ".softfield" / "cards" / "f12-queue-once.md").read_text() == DUPLICATE


def test_approving_a_plan_still_applies_the_merges_not_rejected(repo):
    """The general thread lists two merges: the rejected one stays, the other is applied."""
    _duplicates(repo, thread="general")
    docs = repo / ".softfield" / "cards"
    (docs / "f13-queue-twice.md").write_text(DUPLICATE.replace("F12: queue once", "F13: twice"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "f13")
    other = {**MERGE, "id": "merge-f13", "path": ".softfield/cards/f13-queue-twice.md"}
    _reply(repo, "general", MERGE, other)
    _ask(repo, "reject", "general/merge-f12")
    asked = _ask(repo, "approve_plan", "general")
    _apply(repo)
    assert _request(repo, asked)[1] == "approved: merged F13 into F10"
    assert (docs / "f12-queue-once.md").read_text() == DUPLICATE
    assert not (docs / "f13-queue-twice.md").exists()


def _say(repo: Path, thread: str, text: str) -> int:
    return _ask(repo, "plan_message", thread, json.dumps({"text": text, "comments": {}}))


def _owner_said(repo: Path, card: str) -> list[str]:
    return [str(m["text"]) for m in _thread(repo, card) if m["author"] == "owner"]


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


def _merged_away(repo: Path) -> None:
    """F12 merged into F10 and the lead's job on F10 done: nothing queued."""
    _duplicates(repo)
    _ask(repo, "approve_plan", "f12")
    _apply(repo)
    conn = metrics.open_db(_db(repo))
    try:
        conn.execute("UPDATE work_queue SET done = ?", (NOW.isoformat(),))
        conn.commit()
    finally:
        conn.close()


def test_a_message_on_a_merged_away_thread_goes_to_the_kept_card(repo):
    """The owner wrote "Go" on F107, whose card was merged away, and the lead could only
    answer "F107 has no card" (2026-10-13): the message is the kept thread's, and the old
    thread says where it went."""
    _merged_away(repo)
    asked = _say(repo, "f12", "Go.")
    _apply(repo)
    assert _request(repo, asked)[1] == "queued for the lead on F10, where F12 was merged"
    assert _owner_said(repo, "f10")[-1] == "Go."
    assert _owner_said(repo, "f12") == []
    pointer = _thread(repo, "f12")[-1]
    assert pointer["author"] == "lead" and "/planning/f10" in str(pointer["text"])
    assert "Your message went to F10" in str(pointer["text"])
    assert _archived(repo, "f12") and not _archived(repo, "f10")
    [subject] = [s for kind, s, _, done in _queued(repo) if kind == "planner" and done is None]
    assert str(subject).startswith("f10#")


def test_a_message_on_a_key_merged_into_two_cards_or_planted_again_stays_there(repo):
    """Before f109-02 a key was reused (F64, F73, F107): with two kept cards the runner can't
    tell which the owner means, and a key with a card again is that card's thread."""
    _merged_away(repo)
    docs = repo / ".softfield" / "cards"
    other = planner.merged_card(
        KEPT.replace("F10", "F11"), "x", "From F12: y (merged by the lead on 2026-10-02)"
    )
    (docs / "f11-other.md").write_text(other)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a second merge of F12")
    asked = _say(repo, "f12", "Which one?")
    _apply(repo)
    assert _request(repo, asked)[1] == "queued for the lead"
    assert _owner_said(repo, "f12") == ["Which one?"]
    (docs / "f11-other.md").unlink()
    (docs / "f12-again.md").write_text(DUPLICATE)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "F12 planted again")
    asked = _say(repo, "f12", "And now?")
    _apply(repo)
    assert _request(repo, asked)[1] == "queued for the lead"
    assert _owner_said(repo, "f12")[-1] == "And now?"


def test_the_merges_a_card_holds_are_read_from_the_headings_merged_card_writes():
    doc = planner.merged_card(KEPT, "a", "From F12: queue once (merged by the lead on 2026-10-01)")
    doc = planner.merged_card(doc, "b", "From F64: again (merged by the owner on 2026-10-02)")
    moved = planner.merged_card(
        KEPT, planner.card_notes(doc), "From F10: one (merged by the lead on 2026-10-03)"
    )
    assert planner.merged_keys(doc) == ["f12", "f64"]
    assert planner.merged_keys(moved) == ["f10", "f12", "f64"]  # a chain: headings moved down
    assert planner.merged_keys(KEPT) == []
    assert (
        planner.merged_keys(
            "## Notes\nFrom F12: said in a line (merged by the lead on 2026-10-01)\n"
        )
        == []
    )


# --- `split`: a card merged away comes back as its own card (f311-02, D2) ----------------------

CARD_10 = ".softfield/cards/f10-one-queue.md"
CARD_12 = ".softfield/cards/f12-queue-once.md"
EXPORT_12 = ".softfield/planning/f12-queue-once.md"
SPLIT_12 = f"F12 is its own card again, split back out of F10: {CARD_12}"


def _unread(repo: Path, card: str) -> list[str]:
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        return metrics.unread_merges(
            conn, metrics.planner_thread(conn, project, card, NOW.isoformat())["id"]
        )
    finally:
        conn.close()


def _open_rows(repo: Path) -> list[object]:
    return [subject for _, subject, _, done in _queued(repo) if done is None]


@pytest.mark.parametrize("kept", [KEPT, KEPT_PLANNED, KEPT + "\n## Outcome\n- One.\n"])
def test_a_split_brings_a_merged_card_back_as_it_was_in_one_commit(repo, kept):
    _duplicates(repo, kept)
    _ask(repo, "approve_plan", "f12")
    _apply(repo)
    head = git(repo, "rev-parse", "HEAD")
    assert (repo / EXPORT_12).is_file() and _unread(repo, "f10") == ["f12"]
    rows = _queued(repo)
    asked = _ask(repo, requests.SPLIT, "f12")
    assert _apply(repo) == [f"split f12: {SPLIT_12}"]
    assert _request(repo, asked) == (NOW.isoformat(), SPLIT_12)
    assert (repo / CARD_12).read_bytes() == DUPLICATE.encode()
    assert (repo / CARD_10).read_text() == kept
    assert not (repo / EXPORT_12).exists()
    assert git(repo, "rev-parse", "HEAD~1") == head
    subject = git(repo, "log", "-1", "--format=%s").strip()
    assert subject == "F12 split back out of F10 by the owner"
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    # the board, both threads and what F10's next job reads
    assert _card_state(repo, "f12-queue-once") == "idea"
    assert not _archived(repo, "f12")
    last = [
        [m for m in _thread(repo, card) if m["author"] == "lead"][-1] for card in ("f12", "f10")
    ]
    assert [m["text"] for m in last] == [
        "Split back out of F10: this is its own card again",
        "F12 split back out: its notes are on its own card again",
    ]
    assert _unread(repo, "f10") == []
    assert _queued(repo) == rows  # no drafts on plan/f10: no job
    assert _apply(repo) == []  # finished once


def test_a_split_undoes_the_leads_own_merge_with_its_summary(repo):
    _merged_with_summary(repo)
    asked = _ask(repo, requests.SPLIT, "f12-queue-once")
    _apply(repo)
    assert _request(repo, asked)[1] == SPLIT_12
    assert (repo / CARD_10).read_text() == KEPT
    assert (repo / CARD_12).read_text() == DUPLICATE


def test_a_split_finds_a_merge_from_before_the_cards_moved_and_named_with_who_did_it(repo):
    """The older commits say "by the lead", and removed the doc from the folder of the time."""
    _with(repo, "docs/milestones/f12-queue-once.md", DUPLICATE)
    notes, source = planner.card_notes(DUPLICATE), "From F12: x (merged by the lead on 2026-09-30)"
    git(repo, "rm", "-q", "docs/milestones/f12-queue-once.md")
    (repo / CARD_10).parent.mkdir(parents=True)
    (repo / CARD_10).write_text(planner.merged_card(KEPT, notes, source))
    git(repo, "add", "-A")
    git(
        repo, "commit", "-q", "-m", "F9 plan approved by the owner; F12 merged into F10 by the lead"
    )
    asked = _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    assert _request(repo, asked)[1] == SPLIT_12
    assert (repo / CARD_12).read_text() == DUPLICATE
    assert (repo / CARD_10).read_text() == KEPT
    assert not (repo / "docs" / "milestones" / "f12-queue-once.md").exists()


@pytest.mark.parametrize(
    ("value", "there", "back"),
    [
        ("f10", "F10", "f12-first.md"),
        ("f11", "F11", "f12-second.md"),
        (None, "F11", "f12-second.md"),
        ("f9", "F11", "f12-second.md"),  # a chain: F9 holds the notes, F12 never joined it
    ],
)
def test_a_split_undoes_the_merge_into_the_card_it_names(repo, value, there, back):
    """A key planted and merged twice before f109-02, as F107 was into F73, then into F95."""
    docs = {"F10": KEPT, "F11": KEPT.replace("F10", "F11")}
    cards = repo / ".softfield" / "cards"
    for name, doc in docs.items():
        _with(repo, f".softfield/cards/{name.lower()}-kept.md", doc)
    for name, was in (("F10", "f12-first.md"), ("F11", "f12-second.md")):
        text = DUPLICATE.replace("A single line.", was)
        _with(repo, f".softfield/cards/{was}", text)
        source = "From F12: queue once (merged by the lead on 2026-10-13)"
        merged = planner.merged_card(docs[name], planner.card_notes(text), source)
        git(repo, "rm", "-q", f".softfield/cards/{was}")
        (cards / f"{name.lower()}-kept.md").write_text(merged)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", f"F12 merged into {name} by the lead")
    asked = _ask(repo, requests.SPLIT, "f12", value)
    _apply(repo)
    said = f"F12 is its own card again, split back out of {there}: .softfield/cards/{back}"
    assert _request(repo, asked)[1] == said
    assert [p.name for p in cards.glob("f12-*.md")] == [back]
    assert (cards / back).read_text() == DUPLICATE.replace("A single line.", back)
    for name, doc in docs.items():
        assert ((cards / f"{name.lower()}-kept.md").read_text() == doc) == (name == there)


def test_a_message_after_a_split_stays_on_the_cards_own_thread(repo):
    _merged_away(repo)
    _ask(repo, requests.SPLIT, "f12")
    asked = _say(repo, "f12", "Explore it more.")
    _apply(repo)
    assert _request(repo, asked)[1] == "queued for the lead"
    assert _owner_said(repo, "f12") == ["Explore it more."]
    [subject] = _open_rows(repo)
    assert str(subject).startswith("f12#")


def test_a_split_asks_the_lead_to_check_the_kept_cards_drafts(repo):
    _merged_away(repo)
    _plan(repo, {".softfield/tasks/later/f10-01-a.md": _ticket("f10-01-a")}, card="f10")
    _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    [subject] = _open_rows(repo)
    assert str(subject).startswith("f10#")
    assert _owner_said(repo, "f10")[-1] == (
        "F12 was split back out of this card: check this card's drafts still fit without its notes."
    )


def test_a_split_queues_nothing_for_a_plan_branch_with_no_drafts(repo):
    _merged_away(repo)
    git(repo, "branch", "plan/f10")
    _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    assert _open_rows(repo) == []


def test_a_split_whose_section_was_edited_away_still_brings_the_card_back(repo):
    _merged_away(repo)
    _with(repo, CARD_10, KEPT + "\nThe owner's own words now.\n")
    asked = _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    said = f"{SPLIT_12}; its section wasn't found in F10's notes: nothing removed there"
    assert _request(repo, asked)[1] == said
    assert (repo / CARD_12).read_text() == DUPLICATE
    assert (repo / CARD_10).read_text() == KEPT + "\nThe owner's own words now.\n"


def test_a_split_whose_kept_card_is_gone_still_brings_the_card_back(repo):
    _merged_away(repo)
    _plan(repo, {".softfield/tasks/later/f10-01-a.md": _ticket("f10-01-a")}, card="f10")
    _kept_gone(repo)
    asked = _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    said = f"{SPLIT_12}; F10 has no card any more: nothing removed there"
    assert _request(repo, asked)[1] == said
    assert (repo / CARD_12).read_text() == DUPLICATE
    assert _open_rows(repo) == []  # no card there to check


@pytest.mark.parametrize(
    ("subject", "error"),
    [
        ("f12", f"F12 has its card already ({CARD_12}): not split"),
        ("f13", "no merge of F13 into another card was found: not split"),
        ("f1", "no merge of F1 into another card was found: not split"),
        ("general", "the general thread is not a card: not split"),
        ("../x", "a thread is a card's key or general, not '../x'"),
    ],
)
def test_a_split_the_runner_cant_apply_is_refused_and_nothing_changes(repo, subject, error):
    _duplicates(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, requests.SPLIT, subject)
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    _main_unchanged(repo, head)
    assert [m["text"] for m in _thread(repo, "f12")] == ["Same idea."]
    assert _thread(repo, "f10") == [] and _queued(repo) == []


def test_a_split_whose_commit_fails_leaves_main_and_the_threads_as_they_were(repo, monkeypatch):
    _merged_away(repo)
    head = git(repo, "rev-parse", "HEAD")
    threads = [_thread(repo, card) for card in ("f10", "f12")]

    def fails(*_: object, **__: object) -> None:
        raise GitError("no commit")

    monkeypatch.setattr(Git, "commit_all", fails)
    asked = _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    assert _request(repo, asked)[1] == "GitError: no commit"
    _main_unchanged(repo, head)
    assert not (repo / CARD_12).exists() and (repo / EXPORT_12).is_file()
    assert [_thread(repo, card) for card in ("f10", "f12")] == threads
    assert _archived(repo, "f12")


def test_a_split_waits_for_a_clean_main_and_keeps_the_owners_edit(repo):
    _merged_away(repo)
    asked = _ask(repo, requests.SPLIT, "f12")
    (repo / "coucou" / "thing.py").write_text("# the owner's edit\n")
    assert _apply(repo) == ["split f12: waits for a clean main: a split commits on it"]
    assert (repo / "coucou" / "thing.py").read_text() == "# the owner's edit\n"
    git(repo, "checkout", "-q", "--", "coucou/thing.py")
    git(repo, "checkout", "-q", "-b", "elsewhere")
    assert _apply(repo) == ["split f12: waits for the repo to be on main"]
    assert _request(repo, asked) == (None, None)


def test_a_split_leaves_another_projects_card_of_the_same_key_alone(repo):
    _merged_away(repo)
    at = NOW.isoformat()
    conn = metrics.open_db(_db(repo))
    try:
        other = metrics.upsert_project(conn, "other", repo="/elsewhere")
        metrics.upsert_milestone(conn, other, "f12-queue-once", title="x", state="removed")
        ids = [metrics.planner_thread(conn, other, card, at)["id"] for card in ("f10", "f12")]
        metrics.set_unread_merges(conn, ids[0], ["f12"])
        metrics.set_thread_archived(conn, ids[1], at, planner.APPROVED)
    finally:
        conn.close()
    _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    conn = metrics.open_db(_db(repo))
    try:
        assert metrics.unread_merges(conn, ids[0]) == ["f12"]
        assert [list(metrics.planner_messages(conn, i)) for i in ids] == [[], []]
        there = metrics.find_thread(conn, other, "f12")
        assert there is not None and there["archived"] == at
        state = conn.execute("SELECT state FROM milestones WHERE project_id = ?", (other,))
        assert state.fetchone()["state"] == "removed"
    finally:
        conn.close()


def test_taking_a_merge_out_of_a_card_leaves_the_other_merges_and_sections():
    """The inverse of ``merged_card``, whatever the order, with a note whose own top heading
    ``card_notes`` moved down to the level of a merge's."""
    notes = planner.card_notes("# M\n\n## Notes\nOne.\n# A heading\nTwo.\n")
    source = "From F12: queue once (merged by the lead on 2026-10-01)"
    other = "From F64: again (merged by the owner on 2026-10-02)"
    for doc in (KEPT, KEPT_PLANNED, KEPT + "\n## Outcome\n- One.\n"):
        only = planner.merged_card(doc, "b", other)
        first = planner.merged_card(planner.merged_card(doc, notes, source), "b", other)
        last = planner.merged_card(only, notes, source, summary="Said.\n# Loud")
        assert planner.without_merged(first, "f12", notes) == only
        assert planner.without_merged(last, "f12", notes) == only
        assert planner.without_merged(only, "f64", "b") == doc
    assert planner.without_merged(KEPT, "f12", notes) is None
    assert planner.without_merged(planner.merged_card(KEPT, "b", source), "f1", "b") is None


# --- change: a waiting plant or message edited or cancelled before the pick (F14 D1 to D4) ----

CANCEL = json.dumps({"cancel": True})


def _cards(repo: Path) -> list[str]:
    return sorted(p.name for p in (repo / ".softfield" / "cards").glob("*.md"))


def test_cancelling_a_waiting_plant_makes_no_card_no_commit_and_no_planner_row(repo):
    """D2: the change was asked after the plant and still goes first."""
    head = _ducks(repo)
    plant = _ask(repo, "plant", None, _idea("Blue ducks", "For the bath.", ask=True))
    change = _ask(repo, "change", str(plant), CANCEL)
    assert _apply(repo) == [f"change {plant}: cancelled"]
    assert _request(repo, plant) == (NOW.isoformat(), "cancelled by you")
    assert _request(repo, change) == (NOW.isoformat(), "cancelled")
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert _cards(repo) == ["f3-rubber-ducks.md"]
    assert _queued(repo) == []
    assert not requests.refused(_row(repo, plant))  # their own cancel: not on the desk
    assert _apply(repo) == []


@pytest.mark.parametrize(
    ("before", "after", "stem", "said"),
    [
        (
            _idea("Blue ducks", "For the bath.", area="factory", ask=True),
            {"title": "Red ducks", "thoughts": "For the key."},
            "f4-red-ducks",
            "Red ducks\n\nFor the key.",
        ),
        # a one-box note (F31 D7) edited as one box, and as a title with its thoughts
        (
            json.dumps({"text": "Blue ducks: for the bath.", "ask": True}),
            {"text": "Red ducks: for the key."},
            "f4-red-ducks-for-the-key",
            "Red ducks: for the key.",
        ),
        (
            json.dumps({"text": "Blue ducks: for the bath.", "ask": True}),
            {"title": "Red ducks", "thoughts": "For the key."},
            "f4-red-ducks",
            "Red ducks\n\nFor the key.",
        ),
    ],
)
def test_an_edited_plant_is_planted_with_the_new_words_in_the_same_pick(
    repo, before, after, stem, said
):
    """The words are replaced; what else the plant said (its area, "ask the lead") stays."""
    _ducks(repo)
    plant = _ask(repo, "plant", None, before)
    change = _ask(repo, "change", str(plant), json.dumps(after))
    planted = f"planted .softfield/cards/{stem}.md, queued for the lead"
    assert _apply(repo) == [f"change {plant}: changed", f"plant: {planted}"]
    assert _request(repo, change) == (NOW.isoformat(), "changed")
    assert _request(repo, plant) == (NOW.isoformat(), planted)
    assert _cards(repo) == ["f3-rubber-ducks.md", f"{stem}.md"]
    doc = (repo / ".softfield" / "cards" / f"{stem}.md").read_text()
    assert "Blue" not in doc and "bath" not in doc
    assert [m["text"] for m in _thread(repo, "f4")] == [said]
    assert json.loads(_row(repo, plant)["value"])["ask"] is True


@pytest.mark.parametrize(("words", "edited"), [("Red ducks", "yes"), ("Blue ducks", "no")])
def test_a_review_s_idea_reworded_while_it_waits_says_edited(repo, words, edited):
    """F299 D2: Edit on the desk, not only on the review's plate; the same words are no edit."""
    _ducks(repo)
    plant = _ask(repo, "plant", None, json.dumps({"text": "Blue ducks", "from": "f3/1"}))
    _ask(repo, "change", str(plant), json.dumps({"text": words}))
    _apply(repo)
    [path] = (repo / ".softfield" / "cards").glob("f4-*.md")
    assert f"**Origin:** review · **From:** F3 · **Edited:** {edited}\n" in path.read_text()


def test_an_edited_message_is_sent_with_the_new_words_in_the_same_pick(repo):
    message = _ask(repo, "plan_message", "f7", _message("Why one queue?", p1="Old."))
    _ask(repo, "change", str(message), _message("Why two queues?", p2="New."))
    assert _apply(repo) == [
        f"change {message}: changed",
        "plan_message f7: queued for the lead",
    ]
    [said] = _thread(repo, "f7")
    assert said["text"] == "Why two queues?"
    assert json.loads(str(said["points"])) == [{"n": 2, "comment": "New."}]
    assert _queued(repo) == [("planner", f"f7#{message}", "your message on F7", None)]


def test_cancelling_a_waiting_message_adds_no_thread_message_and_no_planner_row(repo):
    message = _ask(repo, "plan_message", "f7", _message("Why one queue?"))
    change = _ask(repo, "change", str(message), CANCEL)
    assert _apply(repo) == [f"change {message}: cancelled"]
    assert _request(repo, message) == (NOW.isoformat(), "cancelled by you")
    assert _request(repo, change) == (NOW.isoformat(), "cancelled")
    assert _queued(repo) == []
    conn = metrics.open_db(_db(repo))
    try:
        assert conn.execute("SELECT count(*) FROM planner_messages").fetchone()[0] == 0
    finally:
        conn.close()
    assert not requests.refused(_row(repo, message))


@pytest.mark.parametrize(
    ("kind", "subject", "value", "change", "result"),
    [
        ("plant", None, _idea("Blue ducks"), CANCEL, "too late: already planted"),
        ("plant", None, _idea("Blue ducks"), _idea("Red ducks"), "too late: already planted"),
        ("plan_message", "f7", _message("Go."), CANCEL, "too late: already sent"),
        ("plan_message", "f7", _message("Go."), _message("No."), "too late: already sent"),
    ],
)
def test_a_change_that_comes_after_the_pick_is_too_late_and_changes_nothing(
    repo, kind, subject, value, change, result
):
    _ducks(repo)
    target = _ask(repo, kind, subject, value)
    _apply(repo)
    before = tuple(_row(repo, target))
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "change", str(target), change)
    later = NOW + timedelta(minutes=5)
    assert _apply(repo, at=later) == [f"change {target}: {result}"]
    assert _request(repo, asked) == (later.isoformat(), result)
    assert tuple(_row(repo, target)) == before
    assert git(repo, "rev-parse", "HEAD") == head


@pytest.mark.parametrize("subject", [None, "", "x", "12a", "99", "1" * 40])
def test_a_change_names_a_request_by_its_id(repo, subject):
    asked = _ask(repo, "change", subject, _idea("Red ducks"))
    [line] = _apply(repo)
    done, said = _request(repo, asked)
    assert done == NOW.isoformat() and "request" in str(said)
    assert "Red ducks" not in line  # the owner's words stay off the console


@pytest.mark.parametrize(
    ("kind", "subject", "value", "why"),
    [
        ("signoff", "f9-nothing", None, "is a signoff"),
        ("pause", None, None, "is a pause"),
        ("send_back", "f7/adr-23", _message("No."), "is a send_back"),
    ],
)
def test_a_change_on_another_kind_of_request_changes_nothing(repo, kind, subject, value, why):
    """D3: plants and messages only; the request is applied as it was asked."""
    target = _ask(repo, kind, subject, value)
    asked = _ask(repo, "change", str(target), CANCEL)
    _apply(repo)
    assert why in str(_request(repo, asked)[1])
    done, result = _request(repo, target)
    assert done == NOW.isoformat() and result != "cancelled by you"
    assert _row(repo, target)["value"] == value


def test_a_change_on_another_projects_request_changes_nothing(repo):
    conn = metrics.open_db(_db(repo))
    try:
        other = metrics.upsert_project(conn, "elsewhere")
        target = metrics.add_request(conn, other, "plant", None, BAD_PLANT, NOW.isoformat())
    finally:
        conn.close()
    asked = _ask(repo, "change", str(target), CANCEL)
    _apply(repo)
    assert _request(repo, asked)[1] == f"there is no request {target}"
    assert _request(repo, target) == (None, None)


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "not json",
        "[]",
        "{}",
        '{"cancel": false}',
        '{"cancel": "yes"}',
        '{"cancel": true, "title": "Red ducks"}',  # which of the two?
        '{"area": "product"}',  # no words
        '{"title": ""}',
        '{"title": "Red\\nducks"}',
        '{"title": ["Red ducks"]}',
        '{"text": " "}',
    ],
)
def test_a_change_with_a_bad_value_says_why_and_the_plant_goes_as_it_was(repo, value):
    _ducks(repo)
    words = _idea("Blue ducks", "For the bath.")
    plant = _ask(repo, "plant", None, words)
    asked = _ask(repo, "change", str(plant), value)
    lines = _apply(repo)
    done, said = _request(repo, asked)
    assert done == NOW.isoformat() and said not in (None, "", "changed", "cancelled")
    assert lines == [f"change {plant}: {said}", "plant: planted .softfield/cards/f4-blue-ducks.md"]
    assert _row(repo, plant)["value"] == words


@pytest.mark.parametrize(
    "value", ["not json", "{}", '{"text": 3}', '{"text": " "}', '{"text": "x", "comments": []}']
)
def test_a_change_with_a_bad_value_leaves_the_message_as_it_was(repo, value):
    words = _message("Why one queue?")
    message = _ask(repo, "plan_message", "f7", words)
    asked = _ask(repo, "change", str(message), value)
    _apply(repo)
    assert _request(repo, asked)[1] not in (None, "", "changed", "cancelled")
    assert _row(repo, message)["value"] == words
    assert [m["text"] for m in _thread(repo, "f7")] == ["Why one queue?"]


def test_two_edits_apply_oldest_first_and_the_last_wins(repo):
    _ducks(repo)
    plant = _ask(repo, "plant", None, _idea("Blue ducks"))
    _ask(repo, "change", str(plant), _idea("Red ducks"))
    _ask(repo, "change", str(plant), _idea("Green ducks"))
    assert _apply(repo) == [
        f"change {plant}: changed",
        f"change {plant}: changed",
        "plant: planted .softfield/cards/f4-green-ducks.md",
    ]
    assert _cards(repo) == ["f3-rubber-ducks.md", "f4-green-ducks.md"]


def test_an_edit_after_a_cancel_is_too_late(repo):
    _ducks(repo)
    plant = _ask(repo, "plant", None, _idea("Blue ducks"))
    _ask(repo, "change", str(plant), CANCEL)
    _ask(repo, "change", str(plant), _idea("Red ducks"))
    assert _apply(repo) == [
        f"change {plant}: cancelled",
        f"change {plant}: too late: already cancelled",
    ]
    assert _row(repo, plant)["value"] == _idea("Blue ducks")
    assert _cards(repo) == ["f3-rubber-ducks.md"]


def test_a_plant_waiting_for_main_is_cancelled_on_another_branch(repo):
    """A change commits nothing, so it never waits for main."""
    _ducks(repo)
    git(repo, "checkout", "-q", "-b", "task/x")
    plant = _ask(repo, "plant", None, _idea("Blue ducks"))
    assert _apply(repo) == ["plant: waits for the repo to be on main"]
    _ask(repo, "change", str(plant), CANCEL)
    assert _apply(repo) == [f"change {plant}: cancelled"]
    assert _request(repo, plant) == (NOW.isoformat(), "cancelled by you")
    git(repo, "checkout", "-q", "main")
    assert _apply(repo) == [] and _cards(repo) == ["f3-rubber-ducks.md"]


def test_an_approved_seeds_plant_is_cancelled_but_not_edited(repo):
    """Its words are the lead's proposal's: there are none of the owner's to replace."""
    seed = _ask(repo, "plant", "general/seed-1", None)
    edit = _ask(repo, "change", str(seed), _idea("Red ducks"))
    cancel = _ask(repo, "change", str(seed), CANCEL)
    _apply(repo)
    assert "only be cancelled" in str(_request(repo, edit)[1])
    assert _request(repo, cancel)[1] == "cancelled"
    assert _row(repo, seed)["value"] is None
    assert _request(repo, seed)[1] == "cancelled by you"


def test_a_wait_leaves_a_change_for_the_pick(repo):
    plant = _ask(repo, "plant", None, _idea("Blue ducks"))
    change = _ask(repo, "change", str(plant), CANCEL)
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        assert requests.take_switches(conn, project, State(), NOW) == []
    finally:
        conn.close()
    assert _request(repo, change) == (None, None) and _request(repo, plant) == (None, None)


def test_a_requests_value_is_changed_only_while_it_is_open(repo):
    plant = _ask(repo, "plant", None, _idea("Blue ducks"))
    conn = metrics.open_db(_db(repo))
    try:
        assert metrics.change_request(conn, plant, _idea("Red ducks"))
        assert metrics.finish_request(conn, plant, NOW.isoformat(), "planted x")
        assert not metrics.change_request(conn, plant, _idea("Green ducks"))
    finally:
        conn.close()
    assert _row(repo, plant)["value"] == _idea("Red ducks")


# --- an edit that didn't go through waits on the desk until dismissed (f14-04) ---------------


@pytest.mark.parametrize(
    ("value", "words"),
    [
        (_idea("Red ducks", "For the key."), ("Red ducks", "For the key.")),
        ('{"title": "  Red ducks  "}', ("Red ducks", "")),
        ('{"text": "Red ducks: for the key."}', ("", "Red ducks: for the key.")),
        (_message("No.", p2="Shorter."), ("", "No.\n\nOn point 2: Shorter.")),
        # read leniently: words the runner couldn't read are still the owner's
        ("not json", ("", "not json")),
        ('{"title": ["Red ducks"]}', ("", '{"title": ["Red ducks"]}')),
        ('{"text": "x", "comments": 3}', ("", '{"text": "x", "comments": 3}')),
        ('{"cancel": true, "title": "Red ducks"}', ("Red ducks", "")),
        # a cancel, or a value with no words
        (CANCEL, None),
        ('{"cancel": false}', None),
        ('{"area": "product"}', None),
        ('{"text": " "}', None),
        ("{}", None),
        (None, None),
    ],
)
def test_an_edits_words_are_its_values_and_a_cancel_carries_none(value, words):
    row = {"kind": "change", "subject": "3", "value": value}
    found = requests.owners_words(row)
    assert (None if found is None else (found.title, found.text)) == words


@pytest.mark.parametrize(
    ("value", "done", "result", "dismissed", "refused"),
    [
        (_idea("Red ducks"), True, "too late: already planted", None, True),
        (_message("No."), True, "too late: already sent", None, True),
        (_idea("Red ducks"), True, "too late: already cancelled", None, True),
        (_idea("Red\nducks"), True, "an idea has a title, on one line", None, True),
        (_idea("Red ducks"), True, "there is no request 3", None, True),
        (_idea("Red ducks"), True, "changed", None, False),
        (_idea("Red ducks"), None, None, None, False),
        (_idea("Red ducks"), True, "too late: already planted", NOW.isoformat(), False),
        # a cancel is never shown there, whatever its result
        (CANCEL, True, "cancelled", None, False),
        (CANCEL, True, "too late: already planted", None, False),
        (CANCEL, True, "too late: already sent", None, False),
        (CANCEL, True, "there is no request 3", None, False),
    ],
)
def test_an_edit_is_refused_when_done_without_changed_and_a_cancel_never(
    value, done, result, dismissed, refused
):
    row = {
        "kind": "change",
        "subject": "3",
        "value": value,
        "done": done and NOW.isoformat(),
        "result": result,
        "dismissed": dismissed,
    }
    assert requests.refused(row) is refused


@pytest.mark.parametrize(
    ("kind", "subject", "value", "edit", "result"),
    [
        ("plant", None, _idea("Blue ducks"), _idea("Red ducks"), "too late: already planted"),
        ("plan_message", "f7", _message("Go."), _message("No."), "too late: already sent"),
    ],
)
def test_an_edit_that_came_too_late_is_dismissed_once_and_keeps_its_words(
    repo, kind, subject, value, edit, result
):
    _ducks(repo)
    target = _ask(repo, kind, subject, value)
    _apply(repo)
    change = _ask(repo, "change", str(target), edit)
    _apply(repo)
    row = _row(repo, change)
    assert row["result"] == result and requests.refused(row)
    later = NOW + timedelta(minutes=5)
    dismissed = _ask(repo, "dismiss", str(change))
    assert _apply(repo, at=later) == [f"dismiss {change}: dismissed request {change}"]
    assert _request(repo, dismissed) == (later.isoformat(), f"dismissed request {change}")
    row = _row(repo, change)
    assert row["dismissed"] == later.isoformat()
    assert row["value"] == edit and not requests.refused(row)  # its words stay
    assert _row(repo, target)["dismissed"] is None  # the plant or message it named is as it was
    _ask(repo, "dismiss", str(change))
    assert _apply(repo) == [f"dismiss {change}: request {change} is dismissed already"]


def test_an_edit_the_runner_refused_for_its_words_is_dismissed(repo):
    _ducks(repo)
    plant = _ask(repo, "plant", None, _idea("Blue ducks"))
    change = _ask(repo, "change", str(plant), _idea("Red\nducks"))
    _apply(repo)
    row = _row(repo, change)
    assert row["result"] not in ("changed", "cancelled") and requests.refused(row)
    assert requests.owners_words(row) == requests.Words("Red\nducks", "")
    _ask(repo, "dismiss", str(change))
    assert _apply(repo) == [f"dismiss {change}: dismissed request {change}"]


@pytest.mark.parametrize(
    ("change", "taken", "error"),
    [
        (_idea("Red ducks"), False, "wasn't refused"),  # it worked: "changed"
        (CANCEL, False, "carries no words"),  # "cancelled"
        (CANCEL, True, "carries no words"),  # "too late: already planted"
    ],
)
def test_dismiss_refuses_an_edit_that_worked_and_any_cancel(repo, change, taken, error):
    _ducks(repo)
    plant = _ask(repo, "plant", None, _idea("Blue ducks"))
    if taken:
        _apply(repo)
    asked = _ask(repo, "change", str(plant), change)
    _apply(repo)
    dismiss = _ask(repo, "dismiss", str(asked))
    _apply(repo)
    assert error in str(_request(repo, dismiss)[1])
    assert _row(repo, asked)["dismissed"] is None


def _projects_root(tmp_path_factory, monkeypatch) -> Path:
    """The machine's `[projects] root`, in a home of the test's own, apart from the repo."""
    home: Path = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(home))
    machine = home / "factory.toml"
    machine.write_text('[projects]\nroot = "~/code"\n', encoding="utf-8")
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))
    return home / "code"


def _new_project(name: str, idea: str) -> str:
    return json.dumps({"name": name, "idea": idea, "built_with": "", "app": False})


def test_a_new_project_request_makes_the_project_and_queues_its_setup_on_its_first_card(
    repo, tmp_path_factory, monkeypatch
):
    """F122 D2, ADR 48 items 1 to 3: on Softfield's own row, as the Projects page's order is; the
    runner makes the folder and the card, and a `setup` job waits on B1's thread (F133 D3).
    Nothing in Softfield's own repo changes, so another branch doesn't hold it."""
    root = _projects_root(tmp_path_factory, monkeypatch)
    git(repo, "checkout", "-q", "-b", "elsewhere")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "new_project", value=_new_project("Bird log", "Birds I see."))
    said = "set up in ~/code/bird-log; its setup comes on B1's thread"
    assert _apply(repo) == [f"new_project: {said}"]
    assert _request(repo, asked) == (NOW.isoformat(), said)
    assert (root / "bird-log" / ".softfield/cards/b1-first-version.md").is_file()
    assert git(repo, "rev-parse", "HEAD") == head
    conn = metrics.open_db(_db(repo))
    try:
        assert metrics.project_state(conn, "bird-log") == (
            str(root / "bird-log"),
            metrics.SETTING_UP,
        )
        project = metrics.find_project(conn, "bird-log")
        assert project is not None
        jobs = [(j["kind"], j["subject"]) for j in metrics.open_jobs(conn, project)]
    finally:
        conn.close()
    assert jobs == [(dispatch.SETUP, "b1")]


def test_a_new_project_without_its_idea_is_refused_and_nothing_is_made(
    repo, tmp_path_factory, monkeypatch
):
    """F122 D2: only an empty idea is refused, with words its status shows."""
    root = _projects_root(tmp_path_factory, monkeypatch)
    asked = _ask(repo, "new_project", value=_new_project("Bird log", "  "))
    unsaid = _ask(repo, "new_project", value='{"name": "Bird log"}')
    _apply(repo)
    assert "needs its idea" in str(_request(repo, asked)[1])
    assert "needs its idea" in str(_request(repo, unsaid)[1])
    assert not root.exists()


def test_a_refused_new_project_keeps_its_words_for_the_desk_until_dismissed(
    repo, tmp_path_factory, monkeypatch
):
    """F122 review: the Projects page's plate goes once the request is done, so a new project
    the runner refused waits on the desk as the owner's words do (F31 D9); one made doesn't."""
    _projects_root(tmp_path_factory, monkeypatch)
    made = _ask(repo, "new_project", value=_new_project("Bird log", "Birds I see."))
    empty = _ask(repo, "new_project", value=_new_project("Bird log", " "))
    _apply(repo)
    conn = metrics.open_db(_db(repo))
    try:
        made_row, empty_row = metrics.find_request(conn, made), metrics.find_request(conn, empty)
    finally:
        conn.close()
    assert made_row is not None and empty_row is not None
    assert not requests.refused(made_row)
    assert requests.refused(empty_row)
    assert requests.owners_words(empty_row) == requests.Words("Bird log", "")
    dismiss = _ask(repo, "dismiss", str(empty))
    _apply(repo)
    assert _request(repo, dismiss)[1] == f"dismissed request {empty}"


def test_a_new_projects_words_not_as_the_page_writes_them_are_its_idea(
    repo, tmp_path_factory, monkeypatch
):
    """The owner's words are never refused for their form: a value that isn't the page's JSON
    is the idea itself, its folder named from its first words."""
    root = _projects_root(tmp_path_factory, monkeypatch)
    _ask(repo, "new_project", value="Bird log, for the garden")
    _apply(repo)
    seed = (root / "bird-log-for-the" / ".softfield/seed.md").read_text(encoding="utf-8")
    assert seed.endswith("Bird log, for the garden\n")


def test_the_projects_page_order_is_applied_at_the_next_pick_without_a_commit(repo):
    """ADR 30 item 6: the Projects page sends the whole order; the runner works in it from its
    next pick. It touches no file, so a dirty tree or another branch doesn't hold it."""
    conn = metrics.open_db(_db(repo))
    try:
        metrics.upsert_project(conn, "coucou", repo="/r/coucou")
    finally:
        conn.close()
    git(repo, "checkout", "-q", "-b", "elsewhere")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "project_order", value=json.dumps(["coucou", repo.name, "nope"]))
    bad = _ask(repo, "project_order", value="coucou first")
    assert _apply(repo) == [
        f"project_order: the projects' order: coucou, {repo.name} (no project nope)",
        "project_order: a projects' order is a JSON list of project names, first first",
    ]
    assert _request(repo, asked)[1] == f"the projects' order: coucou, {repo.name} (no project nope)"
    assert _request(repo, bad)[0] is not None
    assert git(repo, "rev-parse", "HEAD") == head


def test_a_review_again_request_forgets_a_stopped_review_so_it_is_due_from_round_1(repo):
    """F97 (2026-11-24): the owner starts a stopped review again from Needs you. Its stop and
    its rounds are forgotten, so the next pick finds it due; its item leaves the page."""
    from tests.runner.test_milestone import milestone_ticket

    milestone_ticket(repo, "done", "f9-01-a", "f9")
    state = State(review_counts={"f9": [2]}, review_stop={"f9": "review output unusable: x"})
    _item(repo, "review-stop", "f9")
    _item(repo, "review-stop", "f8")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "review_again", "f9")
    assert _apply(repo, state) == [
        "review_again f9: f9's review runs again from round 1 at the next pick"
    ]
    assert state.review_stop == {} and state.review_counts == {"f9": []}
    assert milestone.due_reviews(repo, state) == ["f9"]
    assert _items(repo) == [("review-stop", "f9", "x", False), ("review-stop", "f8", "x", True)]
    assert _request(repo, asked)[0] == NOW.isoformat()
    assert git(repo, "rev-parse", "HEAD") == head  # nothing in git changes


@pytest.mark.parametrize(
    ("subject", "said"),
    [
        ("f9", "f9: its review has not stopped"),
        (None, "a review_again request names its milestone"),
    ],
)
def test_a_review_again_request_for_no_stopped_review_changes_nothing(repo, subject, said):
    state = State(review_counts={"f9": [1]})
    _ask(repo, "review_again", subject)
    [line] = _apply(repo, state)
    assert said in line
    assert state.review_counts == {"f9": [1]} and state.review_stop == {}


# --- read_report: a weekly report the owner opened leaves the desk (F59 D14) ------------------


def test_a_read_report_request_resolves_that_weeks_item_alone(repo):
    """It touches no file, so another branch doesn't hold it."""
    _item(repo, "report", "2026-12-07")
    _item(repo, "report", "2026-11-30")
    _item(repo, "planning", "2026-12-07")  # another kind of the same subject
    git(repo, "checkout", "-q", "-b", "elsewhere")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "read_report", "2026-12-07")
    said = "the report of 2026-12-07 is read"
    assert _apply(repo) == [f"read_report 2026-12-07: {said}"]
    assert [(k, s, open_) for k, s, _, open_ in _items(repo)] == [
        ("report", "2026-12-07", False),
        ("report", "2026-11-30", True),
        ("planning", "2026-12-07", True),
    ]
    assert _request(repo, asked) == (NOW.isoformat(), said)
    assert git(repo, "rev-parse", "HEAD") == head
    again = _ask(repo, "read_report", "2026-12-07")  # no open item: done, nothing to do
    _apply(repo)
    assert _request(repo, again) == (
        NOW.isoformat(),
        "the report of 2026-12-07 isn't on the desk: nothing to do",
    )


@pytest.mark.parametrize("subject", ["not-a-date", "2026-13-01", "", None])
def test_a_read_report_request_names_its_week_by_a_date(repo, subject):
    _item(repo, "report", "2026-12-07")
    asked = _ask(repo, "read_report", subject)
    _apply(repo)
    assert _request(repo, asked) == (
        NOW.isoformat(),
        f"a read_report names its week by its Monday's date, not {subject!r}",
    )
    assert _items(repo) == [("report", "2026-12-07", "x", True)]


def test_a_read_report_request_leaves_another_projects_item(repo):
    conn = metrics.open_db(_db(repo))
    try:
        other = metrics.upsert_project(conn, "coucou", repo="/r/coucou")
        metrics.upsert_owner_item(conn, other, "report", "2026-12-07", created=NOW.isoformat())
    finally:
        conn.close()
    _ask(repo, "read_report", "2026-12-07")
    _apply(repo)
    assert _items(repo) == [("report", "2026-12-07", None, True)]


# --- remember: a kept memory line written by the runner (F180 D3, ADR 59 item 3) -------------


def _keep(verb: str, scope: str, text: str = "", old: str = "", keep: bool = True) -> str:
    return json.dumps({"keep": keep, "verb": verb, "scope": scope, "text": text, "old": old})


def _machine(tmp_path_factory, monkeypatch) -> Path:
    """The machine folder of the test's own, apart from the repo, and the package's default
    owner.md and engineering.md in the test's Softfield home."""
    folder: Path = tmp_path_factory.mktemp("machine")
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(folder / "factory.toml"))
    author = config.HOME / "runner" / "instructions" / "author"
    author.mkdir(parents=True, exist_ok=True)
    (author / "owner.md").write_text("# The author's owner.md\n\n- Phone first\n")
    (author / "engineering.md").write_text("# The author's engineering.md\n\n- Low ceremony\n")
    return folder


def _project_md(repo: Path, text: str) -> None:
    (repo / ".softfield" / "project.md").write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "project.md")


def test_keeping_a_remember_writes_the_projects_file_and_commits_it_alone(repo):
    _project_md(repo, "# Coucou\n\n- Blue buttons\n")
    (repo / "coucou" / "thing.py").write_text("# the owner's own edit\n")
    asked = _ask(repo, "remember", "f290/r1", _keep("remember", repo.name, "Green links"))
    _apply(repo)
    said = _request(repo, asked)[1]
    assert str(said).startswith(memory.KEPT)
    assert (repo / ".softfield" / "project.md").read_text() == (
        "# Coucou\n\n- Blue buttons\n\n## Remembered\n\n"
        "- Green links (owner, 2026-10-01, from F290's review)\n"
    )
    assert git(repo, "log", "-1", "--format=%s") == "Memory: remember f290/r1\n"
    assert git(repo, "show", "--name-only", "--format=", "HEAD") == ".softfield/project.md\n"
    assert git(repo, "status", "--porcelain") == " M coucou/thing.py\n"


def test_keeping_a_forget_or_a_change_acts_on_its_one_line(repo):
    _project_md(repo, "# Coucou\n\n- Blue buttons\n- Phone first\n")
    _ask(repo, "remember", "f290/r1", _keep("forget", repo.name, old="Blue"))
    _ask(repo, "remember", "f290/r2", _keep("change", repo.name, "Desk first", "- Phone"))
    _apply(repo)
    assert (repo / ".softfield" / "project.md").read_text() == "# Coucou\n\n- Desk first\n"
    log = git(repo, "log", "-2", "--format=%s").splitlines()
    assert log == ["Memory: change f290/r2", "Memory: forget f290/r1"]


def test_a_forget_or_change_with_no_line_or_several_changes_nothing_and_says_which(repo):
    _project_md(repo, "- Blue buttons\n- Blue links\n")
    head = git(repo, "rev-parse", "HEAD")
    none = _ask(repo, "remember", "f290/r1", _keep("forget", repo.name, old="Red"))
    two = _ask(repo, "remember", "f290/r2", _keep("change", repo.name, "x", "Blue"))
    _apply(repo)
    assert _request(repo, none)[1] == 'no line starts with "Red"'
    assert _request(repo, two)[1] == '2 lines start with "Blue"'
    assert (repo / ".softfield" / "project.md").read_text() == "- Blue buttons\n- Blue links\n"
    assert git(repo, "rev-parse", "HEAD") == head


def test_drop_changes_no_file(repo, tmp_path_factory, monkeypatch):
    folder = _machine(tmp_path_factory, monkeypatch)
    _project_md(repo, "- Blue buttons\n")
    head = git(repo, "rev-parse", "HEAD")
    dropped = [
        _ask(repo, "remember", "f290/r1", _keep("forget", repo.name, old="Blue", keep=False)),
        _ask(repo, "remember", "f290/r2", _keep("remember", "you", "x", keep=False)),
    ]
    _apply(repo)
    assert [_request(repo, d)[1] for d in dropped] == ["dropped", "dropped"]
    assert (repo / ".softfield" / "project.md").read_text() == "- Blue buttons\n"
    assert git(repo, "rev-parse", "HEAD") == head
    assert not (folder / "owner.md").exists()


def test_a_scope_naming_no_registered_project_is_refused_with_its_name(repo):
    asked = _ask(repo, "remember", "f290/r1", _keep("remember", "bird-log", "Green"))
    _apply(repo)
    assert "bird-log" in str(_request(repo, asked)[1])
    assert not str(_request(repo, asked)[1]).startswith(memory.KEPT)


@pytest.mark.parametrize(
    ("scope", "name"), [("you", "owner.md"), ("engineering", "engineering.md")]
)
def test_keeping_a_line_of_yours_starts_your_file_from_the_default(
    repo, tmp_path_factory, monkeypatch, scope, name
):
    """ADR 59 item 1: the first Keep copies the package's default to the machine folder, then
    applies the line; the package's copy is never written, and nothing is committed anywhere
    while the machine folder is no git repo."""
    folder = _machine(tmp_path_factory, monkeypatch)
    default = config.HOME / "runner" / "instructions" / "author" / name
    shipped = default.read_text()
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "remember", "backfill/r3", _keep("remember", scope, "Plain words"))
    _apply(repo)
    assert str(_request(repo, asked)[1]).startswith(memory.KEPT)
    assert (folder / name).read_text() == (
        f"{shipped}\n## Remembered\n\n- Plain words (owner, 2026-10-01, from the backfill)\n"
    )
    assert default.read_text() == shipped
    assert git(repo, "rev-parse", "HEAD") == head
    assert not (folder / ".git").exists()


def test_a_line_of_yours_is_committed_alone_when_the_machine_folder_is_a_git_repo(
    repo, tmp_path_factory, monkeypatch
):
    folder = _machine(tmp_path_factory, monkeypatch)
    git(folder, "init", "-q", "-b", "main")
    git(folder, "config", "user.email", "t@example.com")
    git(folder, "config", "user.name", "Test")
    (folder / "owner.md").write_text("# Mine\n\n- Phone first\n")
    (folder / "factory.toml").write_text("")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "mine")
    (folder / "factory.toml").write_text("# an edit of the owner's\n")
    asked = _ask(repo, "remember", "f290/r1", _keep("forget", "you", old="Phone"))
    _apply(repo)
    assert str(_request(repo, asked)[1]).startswith(memory.KEPT)
    assert (folder / "owner.md").read_text() == "# Mine\n\n"
    assert git(folder, "log", "-1", "--format=%s") == "Memory: forget f290/r1\n"
    assert git(folder, "show", "--name-only", "--format=", "HEAD") == "owner.md\n"
    assert git(folder, "status", "--porcelain") == " M factory.toml\n"


# --- save_memory: a memory file saved whole from its page (F401 D2, D3, D5) ---------------------


def _save(text: object, opened: str) -> str:
    return json.dumps({"text": text, "base": memory.fingerprint(opened)})


def test_a_save_writes_the_projects_file_and_commits_it_alone(repo):
    _project_md(repo, "# Coucou\n\n- Blue buttons\n")
    (repo / "coucou" / "thing.py").write_text("# the owner's own edit\n")
    value = _save("# Coucou\n\n- Vert é\n\n\n", "# Coucou\n\n- Blue buttons\n")
    asked = _ask(repo, "save_memory", repo.name, value)
    _apply(repo)
    path = repo / ".softfield" / "project.md"
    assert _request(repo, asked)[1] == f"saved in {path}"
    assert path.read_text(encoding="utf-8") == "# Coucou\n\n- Vert é\n"  # one newline at the end
    assert git(repo, "log", "-1", "--format=%s") == "Memory: save project.md\n"
    assert git(repo, "show", "--name-only", "--format=", "HEAD") == ".softfield/project.md\n"
    assert git(repo, "status", "--porcelain") == " M coucou/thing.py\n"
    assert not requests.refused(_row(repo, asked))


@pytest.mark.parametrize(
    ("key", "name"),
    [("you", "owner.md"), ("engineering", "engineering.md"), ("known-range", "known-range.md")],
)
def test_saving_the_authors_default_makes_the_file_yours(
    repo, tmp_path_factory, monkeypatch, key, name
):
    folder = _machine(tmp_path_factory, monkeypatch)
    default = config.HOME / "runner" / "instructions" / "author" / name
    default.write_text("# The author's\n")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "save_memory", key, _save("# Mine", "# The author's\n"))
    _apply(repo)
    assert _request(repo, asked)[1] == f"saved in {folder / name}"
    assert (folder / name).read_text() == "# Mine\n"
    assert default.read_text() == "# The author's\n"
    assert git(repo, "rev-parse", "HEAD") == head and not (folder / ".git").exists()


def test_a_save_of_yours_is_committed_alone_when_the_machine_folder_is_a_git_repo(
    repo, tmp_path_factory, monkeypatch
):
    folder = _machine(tmp_path_factory, monkeypatch)
    git(folder, "init", "-q", "-b", "main")
    (folder / "factory.toml").write_text("")
    _ask(repo, "save_memory", "you", _save("# Mine", "# The author's owner.md\n\n- Phone first\n"))
    _apply(repo)
    assert git(folder, "log", "--format=%s") == "Memory: save owner.md\n"
    assert git(folder, "show", "--name-only", "--format=", "HEAD") == "owner.md\n"
    assert git(folder, "status", "--porcelain") == "?? factory.toml\n"


def test_a_save_of_a_file_changed_since_it_was_opened_is_refused_with_its_words_kept(
    repo, tmp_path_factory, monkeypatch
):
    """The clash of D4: a line kept, or an edit by hand, after the page was opened stays."""
    folder = _machine(tmp_path_factory, monkeypatch)
    (folder / "owner.md").write_text("# Mine\n")
    _project_md(repo, "- Blue\n")
    kept = _ask(repo, "remember", "f290/r1", _keep("remember", "you", "Green"))
    mine = _ask(repo, "save_memory", "you", _save("# Tidied\n", "# Mine\n"))
    theirs = _ask(repo, "save_memory", repo.name, _save("- Red\n", "- Older\n"))
    head = git(repo, "rev-parse", "HEAD")
    _apply(repo)
    assert str(_request(repo, kept)[1]).startswith(memory.KEPT)
    assert _request(repo, mine)[1] == "not saved: owner.md changed after you opened it"
    assert _request(repo, theirs)[1] == "not saved: project.md changed after you opened it"
    assert "Green" in (folder / "owner.md").read_text()
    assert (repo / ".softfield" / "project.md").read_text() == "- Blue\n"
    assert git(repo, "rev-parse", "HEAD") == head
    row = _row(repo, mine)
    assert requests.refused(row)
    assert requests.owners_words(row) == requests.Words("", "# Tidied\n")
    dismiss = _ask(repo, "dismiss", str(mine))
    _apply(repo)
    assert _request(repo, dismiss)[1] == f"dismissed request {mine}"


@pytest.mark.parametrize(
    ("value", "said"),
    [
        (None, "a save_memory request is JSON"),
        ("# Mine", "a save_memory request is JSON"),
        ('["# Mine"]', "a save_memory request is JSON"),
        ('{"text": "# Mine"}', "a save_memory request is JSON"),
        (_save(3, "- Blue\n"), "a save_memory request is JSON"),
        (_save("half a character \ud83d", "- Blue\n"), "a save_memory request is JSON"),
        (_save(" \n\n", "- Blue\n"), "an empty file isn't saved"),
    ],
)
def test_a_save_that_cant_be_read_or_is_empty_changes_nothing(repo, value, said):
    _project_md(repo, "- Blue\n")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "save_memory", repo.name, value)
    _apply(repo)
    assert said in str(_request(repo, asked)[1])
    assert (repo / ".softfield" / "project.md").read_text() == "- Blue\n"
    assert git(repo, "rev-parse", "HEAD") == head


@pytest.mark.parametrize("key", [None, "nowhere", "lead.md", "../elsewhere", "elsewhere"])
def test_a_save_reaches_no_file_but_yours_and_this_projects(repo, tmp_path_factory, key):
    """Isolation: another project's file is written from its own requests only, and a key that
    names no memory file names no path."""
    other = tmp_path_factory.mktemp("other")
    (other / ".softfield").mkdir()
    (other / ".softfield" / "project.md").write_text("- Theirs\n")
    conn = metrics.open_db(_db(repo))
    try:
        metrics.upsert_project(conn, "elsewhere", repo=str(other))
    finally:
        conn.close()
    asked = _ask(repo, "save_memory", key, _save("- Mine\n", "- Theirs\n"))
    lines = _apply(repo)
    said = str(_request(repo, asked)[1])
    assert "elsewhere's own requests" in said if key == "elsewhere" else "no project named" in said
    assert (other / ".softfield" / "project.md").read_text() == "- Theirs\n"
    assert not any("- Mine" in line for line in lines)  # the console never prints the file


def test_a_save_never_writes_through_a_link(repo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "secret.md"
    outside.write_text("- Blue\n")
    (repo / ".softfield" / "project.md").unlink(missing_ok=True)
    (repo / ".softfield" / "project.md").symlink_to(outside)
    asked = _ask(repo, "save_memory", repo.name, _save("- Red\n", "- Blue\n"))
    _apply(repo)
    assert "is a link: not written" in str(_request(repo, asked)[1])
    assert outside.read_text() == "- Blue\n"


def test_a_save_whose_commit_fails_leaves_the_projects_file_as_it_was(repo, monkeypatch):
    _project_md(repo, "- Blue\n")

    def fails(*_: object) -> None:
        raise GitError("no commit today")

    monkeypatch.setattr(requests, "_commit_alone", fails)
    asked = _ask(repo, "save_memory", repo.name, _save("- Red\n", "- Blue\n"))
    _apply(repo)
    assert "no commit today" in str(_request(repo, asked)[1])
    assert (repo / ".softfield" / "project.md").read_text() == "- Blue\n"
    assert git(repo, "status", "--porcelain") == ""
    assert requests.refused(_row(repo, asked))


def test_a_save_that_changes_nothing_is_saved_without_a_commit(repo):
    _project_md(repo, "- Blue\n")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "save_memory", repo.name, _save("- Blue", "- Blue\n"))
    _apply(repo)
    assert str(_request(repo, asked)[1]).startswith("saved in ")
    assert git(repo, "rev-parse", "HEAD") == head


def test_a_save_waits_for_main(repo):
    _project_md(repo, "- Blue\n")
    git(repo, "checkout", "-q", "-b", "elsewhere")
    asked = _ask(repo, "save_memory", repo.name, _save("- Red\n", "- Blue\n"))
    _apply(repo)
    assert _request(repo, asked)[0] is None
    assert (repo / ".softfield" / "project.md").read_text() == "- Blue\n"


def test_the_dashboard_takes_a_save_and_the_queue_shows_it_on_its_way(repo):
    from factory_dashboard.queue import pending
    from factory_dashboard.requests import KINDS

    assert requests.SAVE_MEMORY == "save_memory" and requests.SAVE_MEMORY in KINDS
    _ask(repo, "save_memory", "known-range", _save("a", "b"))
    conn = metrics.open_db(_db(repo))
    try:
        [row] = pending(conn)
    finally:
        conn.close()
    assert (row.what, row.joins) == ("Memory file · known-range", False)


# --- save_memory: a project's README, saved as written (F424 D1, D3, D4) ------------------------


def _readme(repo: Path, data: bytes) -> None:
    (repo / "README.md").write_bytes(data)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "readme")


def test_a_save_writes_the_readme_as_written_and_commits_it_alone(repo):
    """D4: nothing checks what it says: a command that isn't one and a broken link are saved."""
    _readme(repo, b"# Coucou\n")
    (repo / "coucou" / "thing.py").write_text("# the owner's own edit\n")
    said = "# Coucou\n\nRun `softfield made-up`, see [gone](nowhere.md).\n"
    asked = _ask(repo, "save_memory", f"{repo.name}/README.md", _save(said, "# Coucou\n"))
    _apply(repo)
    assert _request(repo, asked)[1] == f"saved in {repo / 'README.md'}"
    assert (repo / "README.md").read_text() == said
    assert git(repo, "log", "-1", "--format=%s") == "Memory: save README.md\n"
    assert git(repo, "show", "--name-only", "--format=", "HEAD") == "README.md\n"
    assert git(repo, "status", "--porcelain") == " M coucou/thing.py\n"
    assert not requests.refused(_row(repo, asked))


def test_a_save_creates_a_readme_that_is_not_there(repo):
    (repo / "README.md").unlink(missing_ok=True)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "no readme")
    asked = _ask(repo, "save_memory", f"{repo.name}/README.md", _save("# New", ""))
    _apply(repo)
    assert str(_request(repo, asked)[1]).startswith("saved in ")
    assert (repo / "README.md").read_text() == "# New\n"
    assert git(repo, "show", "--name-only", "--format=", "HEAD") == "README.md\n"
    assert git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize("old", [b"# Old\r\nas it was\r\n", None])
def test_a_readme_save_whose_commit_fails_leaves_it_as_it_was(repo, monkeypatch, old):
    if old is None:
        (repo / "README.md").unlink(missing_ok=True)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "--allow-empty", "-m", "no readme")
    else:
        _readme(repo, old)

    def fails(*_: object) -> None:
        raise GitError("no commit today")

    monkeypatch.setattr(requests, "_commit_alone", fails)
    opened = "" if old is None else "# Old\nas it was\n"
    asked = _ask(repo, "save_memory", f"{repo.name}/README.md", _save("# New", opened))
    _apply(repo)
    assert "no commit today" in str(_request(repo, asked)[1])
    path = repo / "README.md"
    assert (path.read_bytes() if path.exists() else None) == old
    assert git(repo, "status", "--porcelain") == ""


def test_a_save_never_writes_through_a_readme_that_is_a_link(repo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "secret.md"
    outside.write_text("- Blue\n")
    (repo / "README.md").unlink(missing_ok=True)
    (repo / "README.md").symlink_to(outside)
    asked = _ask(repo, "save_memory", f"{repo.name}/README.md", _save("- Red\n", "- Blue\n"))
    _apply(repo)
    assert _request(repo, asked)[1] == "README.md is a link: not written"
    assert outside.read_text() == "- Blue\n"


@pytest.mark.parametrize(
    ("key", "said"),
    [
        ("elsewhere/README.md", "saved on elsewhere's own requests"),
        ("nowhere/README.md", "no project named nowhere"),
        ("elsewhere/AGENTS.md", "no project named"),
        ("../README.md", "no project named"),
    ],
)
def test_a_readme_save_reaches_no_other_projects_file(repo, tmp_path_factory, key, said):
    """Isolation: a README is written from its own project's requests only."""
    other = tmp_path_factory.mktemp("other")
    (other / "README.md").write_text("- Theirs\n")
    (other / "AGENTS.md").write_text("- Theirs\n")
    conn = metrics.open_db(_db(repo))
    try:
        metrics.upsert_project(conn, "elsewhere", repo=str(other))
    finally:
        conn.close()
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "save_memory", key, _save("- Mine\n", "- Theirs\n"))
    _apply(repo)
    assert said in str(_request(repo, asked)[1])
    assert (other / "README.md").read_text() == "- Theirs\n"
    assert (other / "AGENTS.md").read_text() == "- Theirs\n"
    assert git(repo, "rev-parse", "HEAD") == head


# --- a planted card says where its idea came from (F299 D2) -----------------------------------


@pytest.mark.parametrize(
    ("more", "fields"),
    [
        ({}, "owner"),
        ({"from": "f286/3"}, "review · **From:** F286 · **Edited:** no"),
        ({"from": "f286/3", "edited": True}, "review · **From:** F286 · **Edited:** yes"),
        ({"from": "projects", "ask": True}, "projects · **Edited:** no"),
        ({"from": "somewhere"}, "owner"),
    ],
)
def test_a_planted_cards_header_says_where_its_idea_came_from(repo, more, fields):
    _factory(repo)
    asked = _ask(repo, "plant", None, json.dumps({"text": "Count the ducks", **more}))
    _apply(repo)
    rel = ".softfield/cards/f1-count-the-ducks.md"
    assert str(_request(repo, asked)[1]).startswith(f"planted {rel}")
    doc = (repo / rel).read_text()
    assert f"\n> **State:** idea · **Origin:** {fields}\n> Planted by the owner on " in doc
    assert doc.endswith("## Notes\nCount the ducks\n")


def test_a_clean_up_card_says_the_review_its_first_line_came_from(repo):
    _factory(repo)
    _simpler(repo, "Simpler: drop one helper.", **{"from": "f50/1"})
    doc = (repo / CLEAN_UPS).read_text()
    assert "**Origin:** review · **From:** F50 · **Edited:** no\n" in doc


# --- Simpler: lines gather on one clean-up card (F398 D1 to D4) --------------------------------

ONE = "Simpler: in `a.py`, drop one helper. From M50's review."
TWO = "Simpler: in `b.py`, merge two loops. From M50's review."
THREE = "Simpler: in `c.py`, share one fixture. From M51's review."
FOUR = "Simpler: in `d.py`, drop a branch. From M52's review."
CLEAN_UPS = ".softfield/cards/f1-clean-ups-from-reviews.md"
CLEAN_UPS_2 = ".softfield/cards/f2-clean-ups-from-reviews-2.md"


def _simpler(repo: Path, text: str, **more: object) -> object:
    """The text planted as the dashboard sends it, applied; its result."""
    asked = _ask(repo, "plant", None, json.dumps({"text": text, "area": "factory", **more}))
    _apply(repo)
    return _request(repo, asked)[1]


@pytest.mark.parametrize("more", [{}, {"ask": True}, {"build": True}])
def test_a_first_simpler_line_starts_the_clean_up_card_and_queues_nothing(repo, more):
    _factory(repo)
    assert _simpler(repo, ONE, **more) == f"planted {CLEAN_UPS}"
    doc = (repo / CLEAN_UPS).read_text()
    assert doc.startswith("# Milestone F1: Clean-ups from reviews\n")
    assert doc.endswith(f"## Notes\n- {ONE}\n")
    assert _card_state(repo, "f1-clean-ups-from-reviews") == "idea"
    assert git(repo, "log", "-1", "--format=%s") == "F1 planted\n"
    assert _queued(repo) == [] and _plan_messages(repo) == []


def test_a_second_simpler_line_joins_the_card_in_a_commit_of_its_own(repo):
    _factory(repo)
    _simpler(repo, ONE)
    head = git(repo, "rev-parse", "HEAD")
    assert _simpler(repo, TWO, build=True) == f"planted {CLEAN_UPS}"
    assert (repo / CLEAN_UPS).read_text().endswith(f"## Notes\n- {ONE}\n- {TWO}\n")
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s") == "F1 gathers a clean-up\n"
    assert git(repo, "show", "--name-only", "--format=", "HEAD") == f"{CLEAN_UPS}\n"
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert _queued(repo) == [] and _plan_messages(repo) == []


def test_the_third_line_sends_the_card_to_be_planned_and_built_and_the_fourth_starts_anew(repo):
    _factory(repo)
    _simpler(repo, ONE)
    _simpler(repo, TWO)
    assert _simpler(repo, THREE) == f"planted {CLEAN_UPS}, queued for the lead"
    [message] = _plan_messages(repo)
    assert message == {"text": planner.GATHERED_WORDS, "comments": {}, "build": True}
    assert "three clean-ups" in planner.GATHERED_WORDS
    [(kind, subject, _, done)] = _queued(repo)
    assert (kind, done) == ("planner", None) and str(subject).startswith("f1#")
    assert _simpler(repo, FOUR) == f"planted {CLEAN_UPS_2}"
    assert (repo / CLEAN_UPS_2).read_text().endswith(f"## Notes\n- {FOUR}\n")
    assert len(_plan_messages(repo)) == 1


def test_a_lane_line_says_the_lane_was_left_out_until_the_card_is_sent(repo):
    _factory(repo)
    left = f"; {requests.LANE_LEFT_OUT}"
    assert _simpler(repo, ONE, build=True, lane=True) == f"planted {CLEAN_UPS}{left}"
    assert _simpler(repo, TWO, lane=True) == f"planted {CLEAN_UPS}{left}"
    _simpler(repo, THREE, lane=True)
    [message] = _plan_messages(repo)
    assert message["lane"] is True and message["build"] is True
    assert _starred(repo, "f1") == NOW.isoformat()


def test_a_card_with_a_planner_thread_gathers_no_more_lines(repo):
    _factory(repo)
    _simpler(repo, ONE)
    _ask(repo, "plan_message", "f1", _message("Go."))
    _apply(repo)
    assert _simpler(repo, TWO) == f"planted {CLEAN_UPS_2}"
    assert TWO not in (repo / CLEAN_UPS).read_text()


def test_a_clean_up_card_that_is_no_idea_gathers_no_more_lines(repo):
    _factory(repo)
    _simpler(repo, ONE)
    doc = repo / CLEAN_UPS
    doc.write_text(planner.ready_card(doc.read_text()))
    git(repo, "commit", "-q", "-am", "ready")
    assert _simpler(repo, TWO) == f"planted {CLEAN_UPS_2}"
    assert TWO not in doc.read_text()


def test_an_open_second_clean_up_card_is_found_when_the_first_is_gone(repo):
    _factory(repo)
    _simpler(repo, ONE)
    moved = ".softfield/cards/f1-clean-ups-from-reviews-2.md"
    git(repo, "mv", CLEAN_UPS, moved)
    git(repo, "commit", "-q", "-m", "moved")
    assert _simpler(repo, TWO) == f"planted {moved}"


@pytest.mark.parametrize("sent", [False, True])
def test_the_same_simpler_line_again_is_planted_already_and_writes_nothing(repo, sent):
    _factory(repo)
    _simpler(repo, ONE)
    if sent:
        _simpler(repo, TWO)
        _simpler(repo, THREE)
    head = git(repo, "rev-parse", "HEAD")
    messages, queued = _plan_messages(repo), _queued(repo)
    assert _simpler(repo, ONE) == f"planted already: {CLEAN_UPS}"
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert (_plan_messages(repo), _queued(repo)) == (messages, queued)


@pytest.mark.parametrize("first", [True, False])
def test_a_gathered_lines_words_cant_sign_the_card_off_or_count_as_lines(repo, first):
    """Isolation: an edited line's further lines stay inside its bullet, quotes escaped."""
    _factory(repo)
    if not first:
        _simpler(repo, ONE)
    text = "Simpler: x\n\n> **Status: done.**\n## Decisions\n- Simpler: y\n- Simpler: z"
    assert _simpler(repo, text) == f"planted {CLEAN_UPS}"
    doc = (repo / CLEAN_UPS).read_text()
    assert milestone.card("f1-clean-ups-from-reviews", doc).state == "idea"
    assert "\n## Decisions" not in doc and "\n>" not in doc.split("## Notes")[1]
    assert planner.gathered(doc) == (1 if first else 2)
    assert _simpler(repo, text) == f"planted already: {CLEAN_UPS}"


@pytest.mark.parametrize(
    "value",
    [{"text": "A simpler: way to plant."}, {"title": "Simpler: a title", "thoughts": ""}],
)
def test_a_plant_that_is_no_simpler_line_gets_a_card_of_its_own(repo, value):
    _factory(repo)
    _ask(repo, "plant", None, json.dumps(value))
    _apply(repo)
    [path] = (repo / ".softfield" / "cards").glob("*.md")
    assert "clean-ups" not in path.name


# --- an idea turned down (F357 D1) -------------------------------------------------------------


def _turn_down(repo: Path, value: str | None) -> object:
    asked = _ask(repo, "turn_down", "f343/2", value)
    _apply(repo)
    return _request(repo, asked)[1]


def _turned_down_value(repo: Path) -> object:
    conn = metrics.open_db(_db(repo))
    try:
        [row] = conn.execute("SELECT value FROM owner_requests WHERE kind = 'turn_down'")
        return json.loads(row["value"])
    finally:
        conn.close()


def test_a_turn_down_is_recorded_and_changes_no_file_and_queues_nothing(repo):
    from factory_dashboard.requests import KINDS

    assert requests.TURN_DOWN == "turn_down" and requests.TURN_DOWN in KINDS
    head = git(repo, "rev-parse", "HEAD")
    tree = git(repo, "status", "--porcelain")
    value = {"text": "A gate.", "why": "not another gate"}
    assert _turn_down(repo, json.dumps(value)) == "turned down"
    assert _turned_down_value(repo) == value
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain") == tree
    assert _queued(repo) == []


def test_a_turn_down_waits_for_no_clean_main(repo):
    git(repo, "checkout", "-q", "-b", "task/x")
    assert _turn_down(repo, json.dumps({"text": "x"})) == "turned down"


@pytest.mark.parametrize(
    "value", [None, "", "not json", "[1]", '"x"', "{}", '{"text": 1}', '{"why": "no"}']
)
def test_a_turn_down_with_no_text_is_refused_with_why(repo, value):
    assert _turn_down(repo, value) == requests._TURN_DOWN_VALUE


def test_a_long_why_is_cut_not_refused(repo):
    value = json.dumps({"text": "x", "why": "a" * 500 + "b"})
    assert _turn_down(repo, value) == "turned down"
    assert _turned_down_value(repo) == {"text": "x", "why": "a" * 500}
