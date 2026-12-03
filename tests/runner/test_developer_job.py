"""A developer ticket's job (`runner/developer_job.py`): its log folders, its prompts, when it
earns a direction and how check-all runs. The tests that run a ticket end to end drive
`work_queue`, and stay in `tests/runner/test_loop.py` (F290 D6)."""

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest

from runner import checks, developer_job, prompts, session, waits
from runner.gates import GateResult
from runner.local_model import STOP_LOST, STOP_NO_EDIT, STOP_REPEATING
from runner.tasks import parse_task
from tests.runner.conftest import write_task
from tests.runner.test_loop import (
    _activity,
    _config,
)


def test_a_requeued_task_gets_its_own_log_folder(tmp_path):
    first = developer_job._logs_dir(tmp_path, "m1-01-thing")
    (first / "opencode-1.jsonl").write_text("first run")
    second = developer_job._logs_dir(tmp_path, "m1-01-thing")
    assert first == tmp_path / "m1-01-thing"
    assert second == tmp_path / "m1-01-thing-run2"
    assert (first / "opencode-1.jsonl").read_text() == "first run"


def test_retry_prompt_ends_with_the_gate_output(repo: Path):
    task = parse_task(write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-thing"), 150)
    first = developer_job._prompt(task, None)
    assert "softfield check-all --fix --task m1-01-thing" in first
    retry = developer_job._prompt(
        task, GateResult("ruff", False, ".softfield/tasks/ready/m1-01-thing.md")
    )
    assert retry.index("### Goal") < retry.index("IMPORTANT")
    assert "uv run ruff check --fix" in retry  # the gate's hint
    assert retry.rstrip().endswith(".softfield/tasks/ready/m1-01-thing.md\n```")
    assert "CATEGORY: needs-file" in retry


def _whole_read(path: Path, total: int) -> str:
    state = {
        "status": "completed",
        "input": {"filePath": str(path)},
        "metadata": {"display": {"totalLines": total}},
    }
    return json.dumps({"type": "tool_use", "part": {"tool": "read", "state": state}})


def test_a_retry_after_lost_reading_names_the_files_read_whole(tmp_path):
    """F338 D2: what filled the room, and how to read it this time."""
    log = tmp_path / "opencode-1.jsonl"
    reads = [
        _whole_read(tmp_path / "milestones.py", 1212),
        _whole_read(tmp_path / "idea.html", 36),
        _whole_read(tmp_path / "test_thread.py", 2336),
    ]
    log.write_text("\n".join([*reads, f"--- {STOP_LOST} ---", ""]))
    output = developer_job.stopped_output(STOP_LOST, log, tmp_path)
    assert STOP_LOST in output
    assert "milestones.py (1212 lines)" in output and "test_thread.py (2336 lines)" in output
    assert "idea.html" not in output
    assert (
        "read only the parts you need: Grep for a name, then Read with offset and limit" in output
    )
    assert "starting now" not in output


def test_a_retry_after_lost_reading_with_no_long_file_still_says_how_to_read(tmp_path):
    log = tmp_path / "opencode-1.jsonl"
    log.write_text("")
    output = developer_job.stopped_output(STOP_LOST, log, tmp_path)
    assert "read only the parts you need" in output and "whole" not in output


@pytest.mark.parametrize("why", [STOP_NO_EDIT, STOP_REPEATING])
def test_the_other_stops_keep_their_words(tmp_path, why):
    log = tmp_path / "opencode-1.jsonl"
    log.write_text(_whole_read(tmp_path / "milestones.py", 1212))
    assert developer_job.stopped_output(why, log, tmp_path) == (
        f"The attempt was stopped early ({why}): it was getting nowhere. Its"
        " changes so far are committed on this branch. Make one small edit at a time, starting now,"
        " and don't plan the whole change before the first."
    )


def test_mechanical_failures_get_no_direction():
    assert not developer_job.needs_direction(["ruff", "translations"], [False, False])
    assert developer_job.needs_direction(["ruff", "ruff"], [False, False])  # the same gate twice
    assert developer_job.needs_direction(["ruff", "task-tests"], [False, False])
    assert developer_job.needs_direction(["ruff", "mypy"], [True, False])  # a timeout
    assert developer_job.needs_direction(["no-changes", "no-changes"], [False, False])
    assert not developer_job.needs_direction(["no-changes", "ruff"], [False, False])


def test_a_directions_reset_line_is_split_off():
    """Kept for Copilot's direction (F294 D3), though no run asks for a direction now."""
    assert developer_job.split_reset("reset: true\nStart over.") == ("Start over.", True)
    assert developer_job.split_reset("Keep it.") == ("Keep it.", False)


def test_copilots_direction_is_asked_in_its_reply_and_writes_no_file():
    """F294 D4: a read-only Copilot answers in its reply, 3–8 lines; the runner keeps it."""
    text = prompts.DIRECTION
    assert "in your reply" in text and "3-8 lines" in text
    assert "Write no file" in text
    assert "direction.md" not in text and "note.md" not in text
    assert "reset: true" in text
    filled = text.format(
        id="m1-01-thing",
        task=".softfield/tasks/ready/m1-01-thing.md",
        logs=".softfield/runs/x/m1-01-thing",
        thinking="none",
        timeouts=0,
    )
    assert "m1-01-thing" in filled


def test_a_last_attempt_waits_for_claude_only_when_a_claude_agent_takes_it(
    repo, monkeypatch, fake_clock
):
    """ADR 58 item 4: held while Claude is, as the direction was; Qwen alone never waits."""
    until = fake_clock[0] + timedelta(hours=1)
    hold = waits.Hold(until, "Claude is limited", False)
    monkeypatch.setattr(developer_job, "claude_hold", lambda s, at: hold)
    s = session.open_session(_config(repo))
    assert developer_job._last_attempt_hold(s) is None  # `[roles] last-attempt`: local only
    s.cfg = replace(s.cfg, roles={**s.cfg.roles, "last-attempt": ("claude-sonnet", "local-m")})
    parked = developer_job._last_attempt_hold(s)
    assert parked is not None and parked.resets_at == until
    monkeypatch.setattr(developer_job, "claude_hold", lambda s, at: None)
    assert developer_job._last_attempt_hold(s) is None
    session.close_session(s)


def test_the_run_names_check_all_while_it_runs(repo, monkeypatch, tmp_path):
    seen: list[object] = []

    def check_all(repo_, timeout, *, task_id=None, fix=False):
        seen.append(_activity(repo)[0])
        return [checks.Check("tests", True, "")]

    monkeypatch.setattr(checks, "check_all", check_all)
    s = session.open_session(_config(repo))
    before = _activity(repo)
    assert developer_job._check_all(s, "m1-01-lead", tmp_path, "check-all.txt")
    assert developer_job._check_all(s, None, tmp_path, "check-all.txt")
    assert seen == ["check-all · m1-01-lead", "check-all on main"]
    assert _activity(repo) == before == ("picking the next ticket", None)
