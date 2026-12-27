"""A ticket's file moved to ready/ or later/ in a commit of its own, its failed work kept, as the
owner's ``queue`` and ``set_aside`` requests ask."""

from pathlib import Path

import pytest

from tests.runner.conftest import git, write_task
from tests.runner.test_requests import NOW, _apply, _ask, _blocked, _items, _later, _request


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
