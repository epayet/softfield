"""A developer ticket's job (`runner/developer_job.py`): its prompts, when it earns a
direction and how its attempts go, from its first attempt to its merge, a red main included. Most
run a ticket end to end through `work_queue` (F446 D3)."""

import json
import sqlite3
import urllib.error
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from email.message import Message
from http.client import BadStatusLine, RemoteDisconnected
from pathlib import Path
from typing import Any

import pytest

from runner import (
    checks,
    claude,
    claude_job,
    developer_job,
    gates,
    local_model,
    loop,
    metrics,
    procs,
    prompts,
    router,
    runs,
    session,
    ticket_checks,
    waits,
)
from runner.agents import Agent, JobResult, JobSpec
from runner.claude import LoginExpired, UsageLimited
from runner.config import Checks, Config
from runner.gates import GateResult
from runner.gitops import Git
from runner.local_model import (
    STOP_LOST,
    STOP_REPEATING,
    OpencodeRun,
    StreamFacts,
    TokenTotals,
)
from runner.report import SessionReport, sessions_dir
from runner.state import State, load_state, save_state
from runner.tasks import load_dir, parse_task
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_lead_job import _HIDDEN, _STRUCTURE, GUIDE, _back_on_master
from tests.runner.test_loop import (
    COPILOT,
    LAST_TRY,
    MONDAY,
    ROLES,
    _activity,
    _add_task,
    _claude_alone,
    _claude_at,
    _closed_by,
    _config,
    _earlier_run,
    _fake_copilot,
    _implement,
    _implement_other,
    _lead_implements,
    _lead_task,
    _lead_writes,
    _passes,
    _queue,
    _readings_at,
    _real_turn,
    _rows,
    _run,
    _state,
    _stray,
    _undo_and_implement,
)
from tests.runner.test_waits import LINE_47, _alone, _claude_developer


def test_retry_prompt_ends_with_the_gate_output(repo: Path):
    task = parse_task(write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-thing"), 150)
    first = developer_job._prompt(task, None)
    assert "softfield check-all --fix --task m1-01-thing" in first
    retry = developer_job._prompt(
        task, GateResult("lint", False, ".softfield/tasks/ready/m1-01-thing.md")
    )
    assert retry.index("### Goal") < retry.index("IMPORTANT")
    assert "uv run ruff check --fix" in retry  # the gate's hint
    assert retry.rstrip().endswith(".softfield/tasks/ready/m1-01-thing.md\n```")
    assert "CATEGORY: needs-file" in retry
    own = Checks(fix=(("npx", "prettier", "--write"),))  # F121 D3: the project's, not ruff
    retry = developer_job._prompt(task, GateResult("lint", False, "bad"), project=own)
    assert "npx prettier --write" in retry and "ruff" not in retry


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


def test_the_other_stop_keeps_its_words(tmp_path):
    log = tmp_path / "opencode-1.jsonl"
    log.write_text(_whole_read(tmp_path / "milestones.py", 1212))
    assert developer_job.stopped_output(STOP_REPEATING, log, tmp_path) == (
        f"The attempt was stopped early ({STOP_REPEATING}): it was getting nowhere. Its"
        " changes so far are committed on this branch. Make one small edit at a time, starting now,"
        " and don't plan the whole change before the first."
    )


def test_mechanical_failures_get_no_direction():
    assert not developer_job.needs_direction(["lint", "translations"], [False, False])
    assert developer_job.needs_direction(["lint", "lint"], [False, False])  # the same gate twice
    assert developer_job.needs_direction(["lint", "task-tests"], [False, False])
    assert developer_job.needs_direction(["lint", "mypy"], [True, False])  # a timeout
    assert developer_job.needs_direction(["no-changes", "no-changes"], [False, False])
    assert not developer_job.needs_direction(["no-changes", "lint"], [False, False])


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
    s = runs.open_session(_config(repo))
    assert developer_job._last_attempt_hold(s) is None  # `[roles] last-attempt`: local only
    s.cfg = replace(s.cfg, roles={**s.cfg.roles, "last-attempt": ("claude-sonnet", "local-m")})
    parked = developer_job._last_attempt_hold(s)
    assert parked is not None and parked.resets_at == until
    monkeypatch.setattr(developer_job, "claude_hold", lambda s, at: None)
    assert developer_job._last_attempt_hold(s) is None
    runs.close_session(s)


def _run_alone(repo: Path) -> SessionReport:
    report = loop.run_session(_claude_alone(repo), once=False, dry_run=False, escalate=False)
    assert report is not None
    return report


def _sonnet(monkeypatch, *steps) -> list[tuple[str, str, datetime]]:
    """Headless Claude's runs, scripted: each call's role, prompt and time. A step that is an
    exception is raised; any other works on the repo, then may raise."""
    calls: list[tuple[str, str, datetime]] = []
    left = list(steps)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((job.kind, job.prompt, session.now()))
        log_path.write_text("")  # as the real one does
        step = left.pop(0)
        if isinstance(step, Exception):
            raise step
        step(repo_, job.prompt)
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return calls


def _refused_part_way(resets: datetime):
    def step(repo_: Path, prompt: str) -> None:
        (repo_ / "coucou" / "helper.py").write_text("HELP = 1\n")
        raise UsageLimited(resets, session_id="s1")

    return step


def test_a_refused_attempt_with_no_other_developer_waits_for_the_reset_and_costs_none(
    repo,
    fake_model,
    fake_clock,
    monkeypatch,
):
    """F204 D5: three refusals used up the ticket's three attempts. Refused more often than it
    has attempts, it still merges at its first, its partial work kept."""
    _add_task(repo, "m1-01-thing")
    resets = [fake_clock[0] + timedelta(hours=5 * n) for n in range(1, 5)]
    calls = _sonnet(
        monkeypatch,
        _refused_part_way(resets[0]),
        *(UsageLimited(at) for at in resets[1:]),
        _implement,
    )
    [task] = _run_alone(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 1, [])
    assert [at > reset for (_, _, at), reset in zip(calls[1:], resets, strict=True)] == [True] * 4
    assert "coucou/helper.py" in calls[-1][1]
    assert (repo / "coucou" / "helper.py").is_file()
    jobs = _rows(repo, "jobs")
    assert [(j["outcome"], j["note"]) for j in jobs] == [
        *[("failed", "refused")] * 4,
        ("passed", None),
    ]
    assert len({j["log_path"] for j in jobs}) == 5  # each keeps its own log
    state = _state(repo)
    assert state.parked == {} and state.in_flight is None
    assert git(repo, "status", "--porcelain") == ""


def test_a_second_attempt_refused_keeps_its_number_and_the_gate_output_across_a_restart(
    repo,
    fake_model,
    fake_clock,
    monkeypatch,
):
    _add_task(repo, "m1-01-thing")
    resets = fake_clock[0] + timedelta(hours=3)
    monkeypatch.setattr(loop, "_wait_for_reset", lambda s, ready, rows: False)
    _sonnet(monkeypatch, _stray, UsageLimited(resets))
    assert _run_alone(repo).tasks == []
    parked = _state(repo).parked["m1-01-thing"]
    assert (parked["kind"], parked["resets_at"]) == ("developer", resets.isoformat())
    fake_clock[0] = resets + timedelta(minutes=1)
    calls = _sonnet(monkeypatch, _undo_and_implement)
    [task] = _run_alone(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["protected-paths"])
    assert "your previous attempt failed the `protected-paths` gate" in calls[0][1]


def test_a_refused_last_attempt_waits_as_the_last_attempt_and_is_not_tried_before_the_reset(
    repo,
    fake_model,
    fake_clock,
    monkeypatch,
):
    """ADR 58 item 4's last resort is the local model's: with none, the line waits instead of
    asking Claude again."""
    _add_task(repo, "m1-01-thing")
    resets = fake_clock[0] + timedelta(hours=3)
    calls = _sonnet(monkeypatch, _stray, _stray, UsageLimited(resets), _undo_and_implement)
    [task] = _run_alone(repo).tasks
    assert (task.result, task.attempts) == ("done", 3)
    assert [kind for kind, _, _ in calls] == ["developer"] * 2 + ["last-attempt"] * 2
    assert calls[3][2] > resets
    assert "your previous attempt failed the `protected-paths` gate" in calls[3][1]
    assert _state(repo).directions == {"m1-01-thing": 1}
    rows = [row for row in _rows(repo, "work_queue") if row["kind"] == "last-attempt"]
    assert rows and all(row["done"] is not None for row in rows)


@pytest.mark.parametrize("before", [0, 2], ids=["first attempt", "last attempt"])
def test_an_expired_login_with_no_other_developer_asks_the_owner_and_costs_no_attempt(
    repo,
    fake_model,
    fake_clock,
    monkeypatch,
    before,
):
    """F204 D5: a login that ran out used up all three attempts in seconds, ticket after ticket."""
    _add_task(repo, "m1-01-thing")
    told: list[str] = []
    monkeypatch.setattr(session, "_notify", lambda s, words, path: told.append(words))
    expired = LoginExpired("Failed to authenticate")
    works = _undo_and_implement if before else _implement
    calls = _sonnet(monkeypatch, *[_stray] * before, expired, works)
    login = [False]
    probed = lambda *a: JobResult(ok=login[0], text="", duration_s=0)  # noqa: E731
    monkeypatch.setattr(waits, "probe", probed)
    s = runs.open_session(_claude_alone(repo))

    loop.work_queue(s, reviews=True, wait=False)
    fake_clock[0] += claude_job.LOGIN_CHECK
    loop.work_queue(s, reviews=True, wait=False)  # still out: it isn't tried again
    assert len(calls) == before + 1 and len(told) == 1
    assert (repo / ".softfield/tasks/ready/m1-01-thing.md").is_file()
    [item] = _rows(repo, "owner_items")
    assert (item["kind"], item["resolved"]) == (claude_job.LOGIN_KIND, None)

    login[0] = True
    fake_clock[0] += claude_job.LOGIN_CHECK
    loop.work_queue(s, reviews=True, wait=False)
    [task] = s.report.tasks
    assert (task.result, task.attempts) == ("done", before + 1)
    assert task.gate_failures == ["protected-paths"] * before
    assert _state(repo).parked == {} and len(told) == 1
    runs.close_session(s)


def test_an_expired_login_hands_the_last_attempt_to_the_local_model(
    repo,
    fake_model,
    fake_clock,
    monkeypatch,
):
    """With another developer left, a lost login is skipped as a limit is."""
    _add_task(repo, "m1-01-thing")
    fake_model += [_stray, _stray, _undo_and_implement]
    calls = _sonnet(monkeypatch, LoginExpired("Failed to authenticate"))
    monkeypatch.setattr(session, "_notify", lambda *a: None)
    cfg = _config(repo)
    cfg = replace(cfg, roles={**cfg.roles, "last-attempt": ("claude-sonnet", "local-m")})
    s = runs.open_session(cfg)
    loop.work_queue(s, reviews=True, wait=False)
    assert [(t.result, t.attempts) for t in s.report.tasks] == [("done", 3)]
    assert [kind for kind, _, _ in calls] == ["last-attempt"]
    # a refused attempt's rerun on another agent takes the next number, as ever
    assert [job["attempt"] for job in _rows(repo, "jobs")] == [1, 2, 3, 4]
    runs.close_session(s)


def test_an_error_that_only_looks_like_a_limit_is_judged_as_an_attempt(
    repo,
    fake_model,
    fake_clock,
    monkeypatch,
):
    """As `call_claude` does, an unsure limit is not waited for forever."""
    _add_task(repo, "m1-01-thing")
    _sonnet(monkeypatch, UsageLimited(None, certain=False), _implement)
    [task] = _run_alone(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["no-changes"])


def test_a_skipped_attempt_lets_the_next_ticket_go_then_keeps_its_number(
    repo,
    fake_model,
):
    """F381's Done when: the attempt stops, its work kept on its branch; the next ticket in line
    runs in the same run; then the skipped one goes on as the same attempt, told it was paused,
    not that it failed or ran out of time."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-other")

    def edit_then_skipped(repo_: Path, prompt: str) -> None:
        (repo_ / "coucou" / "helper.py").write_text("HELP = 1\n")
        raise procs.Skipped  # the heartbeat's stop (`procs.cut`), as the attempt's thread sees it

    def other(repo_: Path, prompt: str) -> None:
        assert "--task m1-02-other" in prompt
        _implement_other(repo_, prompt)

    def carry_on(repo_: Path, prompt: str) -> None:
        assert "--task m1-01-thing" in prompt
        assert "paused part-way to let other work go first" in prompt
        assert "coucou/helper.py" in prompt and (repo_ / "coucou" / "helper.py").is_file()
        assert "ran out of time" not in prompt
        _implement(repo_, prompt)

    fake_model.extend([edit_then_skipped, other, carry_on])
    report = _run(repo)
    assert [(t.id, t.result, t.attempts, t.timeouts) for t in report.tasks] == [
        ("m1-02-other", "done", 1, 0),
        ("m1-01-thing", "done", 1, 0),
    ]
    state = _state(repo)
    assert state.skipped is None and state.skipped_attempts == {} and state.timed_out == {}
    skipped, other_job, again = _rows(repo, "jobs")
    assert (skipped["outcome"], skipped["note"]) == ("failed", runs.SKIPPED_BY_YOU)
    assert (other_job["outcome"], again["outcome"]) == ("passed", "passed")
    assert any(runs.SKIPPED_BY_YOU in note for note in report.notes)
    # it goes on under the number it had, beside the stopped job's row and log
    assert (skipped["attempt"], other_job["attempt"], again["attempt"]) == (1, 1, 1)
    assert skipped["log_path"] != again["log_path"]
    [run] = _rows(repo, "runs")  # one run all along: no restart
    assert run["verdict"] is not None


# --- a stopped attempt goes on in its conversation (F420 D7) --------------------------------

STREAM = json.dumps({"type": "step_start", "sessionID": "ses_1"}) + "\n"
WHOLE = "### Goal"  # only the whole ticket says it
CARRIED = "Carry on with the task from where you stopped"


def _conversations(monkeypatch, *steps) -> list[tuple[str | None, str]]:
    """OpenCode scripted: each call's resumed session and prompt. A step works on the repo; one
    that raises ``Skipped`` had streamed its session; one that returns a run ends as it says."""
    calls: list[tuple[str | None, str]] = []
    left = list(steps)

    def run_opencode(repo_, model, title, prompt, timeout, log_path, resume=None, **live):
        calls.append((resume, prompt))
        log_path.write_text(STREAM)
        run = left.pop(0)(repo_, prompt)
        return run or OpencodeRun(0, 1.0, TokenTotals(1000, 50, 10, 2), StreamFacts("ses_1"))

    monkeypatch.setattr(local_model, "run_opencode", run_opencode)
    return calls


def _edit_then_stopped(repo_: Path, prompt: str) -> None:
    (repo_ / "coucou" / "helper.py").write_text("HELP = 1\n")
    raise procs.Skipped


def _no_session(repo_: Path, prompt: str) -> OpencodeRun:
    return OpencodeRun(1, 0.5, TokenTotals(), stderr="Error: Session not found")


def _stopped_ticket(repo: Path, monkeypatch, *steps) -> list[tuple[str | None, str]]:
    """m1-01 stopped mid-attempt in a run of its own; ``steps`` are what the next one plays."""
    _add_task(repo, "m1-01-thing")
    calls = _conversations(monkeypatch, _edit_then_stopped, *steps)
    s = runs.open_session(_config(repo))
    runs.settle_skip(s, skippable=True)
    task = parse_task(repo / ".softfield/tasks/ready/m1-01-thing.md", 150)
    with pytest.raises(procs.Skipped):
        developer_job.run_task(s, task)
    runs.put_away_skipped(s)
    s.state.skipped = None
    save_state(s.state, s.state_path)
    runs._finish_run(s, "done")
    assert _state(repo).skipped_sessions["m1-01-thing"]["session_id"] == "ses_1"
    return calls


def test_a_stopped_attempt_goes_on_in_its_conversation_after_a_restart(
    repo,
    fake_model,
    monkeypatch,
):
    calls = _stopped_ticket(repo, monkeypatch, _implement)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts, task.timeouts) == ("done", 1, 0)
    (first, whole), (resumed, short) = calls
    assert first is None and WHOLE in whole
    assert resumed == "ses_1" and WHOLE not in short
    assert CARRIED in short and "The owner paused this task" in short
    assert "coucou/helper.py" in short and "--task m1-01-thing" in short
    stopped, again = _rows(repo, "jobs")
    assert (stopped["session_id"], again["session_id"]) == ("ses_1", "ses_1")
    assert (stopped["attempt"], again["attempt"]) == (1, 1)
    assert _state(repo).skipped_sessions == {}


def test_an_attempt_stopped_twice_keeps_its_conversation(
    repo,
    fake_model,
    monkeypatch,
):
    calls = _stopped_ticket(repo, monkeypatch, _edit_then_stopped, _implement)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts) == ("done", 1)
    assert [resumed for resumed, _ in calls] == [None, "ses_1", "ses_1"]


def _edit_ticket(repo: Path) -> None:
    ticket = repo / ".softfield/tasks/ready/m1-01-thing.md"
    ticket.write_text(ticket.read_text().replace("Make the thing work.", "Make it sing."))
    git(repo, "commit", "-qam", "the ticket says more")


def _clash(repo: Path) -> None:
    (repo / "coucou" / "helper.py").write_text("HELP = 2\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "main has its own helper")


def _drop_branch(repo: Path) -> None:
    git(repo, "branch", "-D", "task/m1-01-thing")


def _other_agent(repo: Path) -> None:
    state = _state(repo)
    state.skipped_sessions["m1-01-thing"]["agent"] = "ollama-gone"
    save_state(state, _config(repo).runs_dir / "state.json")


def _forget(repo: Path) -> None:
    state = _state(repo)
    state.skipped_sessions.clear()
    save_state(state, _config(repo).runs_dir / "state.json")


@pytest.mark.parametrize("change", [_edit_ticket, _clash, _drop_branch, _other_agent, _forget])
def test_a_stopped_attempt_starts_a_new_conversation_when_the_old_one_no_longer_fits(
    repo,
    fake_model,
    monkeypatch,
    change,
):
    calls = _stopped_ticket(repo, monkeypatch, _implement)
    change(repo)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts) == ("done", 1)
    resumed, prompt = calls[1]
    assert resumed is None and WHOLE in prompt and CARRIED not in prompt
    assert "paused part-way to let other work go first" in prompt
    assert _state(repo).skipped_sessions == {}


def test_a_session_opencode_lost_falls_back_to_a_new_conversation_in_the_same_attempt(
    repo,
    fake_model,
    monkeypatch,
):
    calls = _stopped_ticket(repo, monkeypatch, _no_session, _implement)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 1, [])
    assert [resumed for resumed, _ in calls] == [None, "ses_1", None]
    assert WHOLE in calls[2][1] and "paused part-way" in calls[2][1]
    _, again = _rows(repo, "jobs")  # one row for the attempt, whose log is the new conversation's
    assert again["outcome"] == "passed"
    log = repo / str(again["log_path"])
    assert log.is_file() and log.with_name(f"{log.stem}-resume.jsonl").is_file()


def test_the_attempt_after_a_resumed_one_that_failed_starts_a_new_conversation(
    repo,
    fake_model,
    monkeypatch,
):
    calls = _stopped_ticket(repo, monkeypatch, _stray, _undo_and_implement)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts) == ("done", 2)
    assert [resumed for resumed, _ in calls] == [None, "ses_1", None]
    assert WHOLE in calls[2][1] and "protected-paths" in calls[2][1]


def test_in_softfield_runs_round_the_next_ticket_goes_after_a_skip(
    repo,
    fake_model,
):
    """F381 D4 under `softfield run`, whose ticket turn ends after one ticket: the pick that ends
    the turn starts nothing, so it doesn't use the skip up, and the next round passes it over."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-other")
    ran: list[str] = []

    def skipped(repo_: Path, prompt: str) -> None:
        ran.append("m1-01-thing" if "--task m1-01-thing" in prompt else "m1-02-other")
        raise procs.Skipped

    def merges(repo_: Path, prompt: str) -> None:
        ran.append("m1-01-thing" if "--task m1-01-thing" in prompt else "m1-02-other")
        _implement_other(repo_, prompt)

    fake_model.extend([skipped, merges])
    s = runs.open_session(_config(repo))
    assert loop.project_round([s], _real_turn) == (False, True)
    assert loop.project_round([s], _real_turn) == (False, True)
    assert ran == ["m1-01-thing", "m1-02-other"]
    assert s.state.skipped is None
    runs.close_session(s)


def test_a_skipped_last_attempt_goes_on_as_the_last_attempt(
    repo,
    fake_model,
    monkeypatch,
):
    """F381 D3: its queued row comes back, so attempt 3 is still the last attempt's agent's, with
    the gate output it has to mend, not a plain developer's."""
    _add_task(repo, "m1-01-thing")
    calls: list[tuple[str, str, str]] = []
    finishes = _sonnet_finishes(calls)

    def run_claude(job, *args, **kwargs):
        if not calls:
            calls.append((job.kind, job.model, job.prompt))
            raise procs.Skipped
        return finishes(job, *args, **kwargs)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.extend([_stray, _stray])
    [task] = _run_last_try(repo).tasks
    assert (task.result, task.attempts) == ("done", 3)
    assert [(kind, model) for kind, model, _ in calls] == [("last-attempt", "sonnet")] * 2
    again = calls[1][2]
    assert "paused part-way to let other work go first" in again
    assert "failed the `protected-paths` gate" in again
    rows = [row for row in _rows(repo, "work_queue") if row["kind"] == "last-attempt"]
    assert [row["done"] is not None for row in rows] == [True, True]
    assert _state(repo).skipped_attempts == {}
    # an ordinary second attempt is numbered 2; the stopped last one and its next go both 3
    assert [job["attempt"] for job in _rows(repo, "jobs")] == [1, 2, 3, 3]


def test_a_skipped_local_last_attempt_keeps_the_stopped_ones_log(
    repo,
    fake_model,
):
    """It goes on in the same logs folder, with the same number: the stopped log stays."""
    _add_task(repo, "m1-01-thing")

    def skipped(repo_: Path, prompt: str) -> None:
        raise procs.Skipped

    fake_model.extend([_stray, _stray, skipped, _undo_and_implement])
    [task] = _run(repo).tasks
    assert (task.result, task.attempts) == ("done", 3)
    jobs = _rows(repo, "jobs")
    assert [job["attempt"] for job in jobs] == [1, 2, 3, 3]
    stopped, again = (repo / str(job["log_path"]) for job in jobs[2:])
    assert stopped != again
    assert "paused part-way" not in stopped.read_text() and "paused part-way" in again.read_text()


# --- a ticket end to end: its attempts, its gates, its merge ----------------------------------


def test_task_merges_on_first_attempt(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    done = repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md"
    assert "result: done" in done.read_text()
    assert "task/m1-01-thing" not in git(repo, "branch")
    assert list(sessions_dir(repo).glob("*.md"))
    assert git(repo, "status", "--porcelain") == ""
    # Who did what is visible in the log (ADR 00 A4): the owner authors every commit, the
    # model that did the work is its co-author (F312 D3)
    merge = report.tasks[0].commit
    assert git(repo, "log", "-1", "--format=%an", merge).strip() == "Test"
    assert (
        git(repo, "log", "-1", "--format=%B", merge)
        .rstrip()
        .endswith(
            "Agent: local-model\nTask: m1-01-thing\nModel: m\nAttempts: 1\n"
            "Co-Authored-By: m (local) <local-m@softfield.invalid>"
        )
    )
    # F453 D3: a run that ends makes no commit of its own
    assert git(repo, "rev-parse", "HEAD").strip() == merge
    # The session report is a summary (f1-06); the commits are on the run's dashboard page.
    session = next(sessions_dir(repo).glob("*.md")).read_text()
    assert "`m1-01-thing`" in session and "/runs/" in session
    body = git(repo, "log", "-1", "--format=%B", merge)
    assert body.startswith("M1: thing\n\nMake the thing work.\n\n1 attempt; model ")  # F312 D2
    assert "Changed:" not in body and "Defined by:" not in body
    assert "Spec: .softfield/tasks/done/m1-01-thing.md" in body
    [found] = Git(repo).local_model_commits(f"{merge}~1")  # `softfield commits` reads trailers
    assert (found.sha, found.task, found.attempts) == (merge, "m1-01-thing", "1")
    _closed_by(repo, "m1-01-thing", merge, "ready")


def test_retry_gets_gate_output_and_a_hint_and_can_recover(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def stray(repo, prompt):
        (repo / "coucou" / "secret.py").write_text("X = 1\n")

    def fix(repo, prompt):
        assert "protected-paths" in prompt and "coucou/secret.py" in prompt
        assert "Undo your changes to the protected files" in prompt  # the gate's hint
        (repo / "coucou" / "secret.py").unlink()
        _implement(repo, prompt)

    fake_model.extend([stray, fix])
    report = _run(repo, once=True)
    task = report.tasks[0]
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["protected-paths"])
    assert not (repo / "coucou" / "secret.py").exists()


def _structure_checked(repo: Path, monkeypatch, setting: str) -> None:
    """The project turns a structure check on, and its gates run."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[checks]\n", f"[checks]\n{setting}\n"))
    git(repo, "commit", "-qam", "a structure check")
    monkeypatch.setattr(gates, "GATES", (*gates.GATES, gates.gate_size, gates.gate_imports))


def _assert_blocked_for(repo: Path, gate: str, reason: str, report: SessionReport) -> None:
    [task] = report.tasks
    assert (task.result, task.attempts, task.gate_failures) == ("stopped", 1, [gate])
    blocked = repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md"
    assert f"reason: {reason}" in blocked.read_text()
    queued = {row["kind"] for row in _rows(repo, "work_queue")}
    assert not queued & {"direction", "escalation", "last-attempt"}
    assert git(repo, "branch", "--show-current").strip() == "main"


@pytest.mark.parametrize(("setting", "written", "gate", "reason"), _STRUCTURE)
def test_a_structure_failure_blocks_the_ticket_at_once(
    repo, fake_model, fake_lead, monkeypatch, setting, written, gate, reason
):
    """ADR 55 item 6: no retry, direction or escalation; the branch keeps the work."""
    _structure_checked(repo, monkeypatch, setting)
    _add_task(repo, "m1-01-thing")
    fake_model.append(lambda repo, prompt: (repo / "coucou" / "thing.py").write_text(written))
    report = loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert report is not None
    _assert_blocked_for(repo, gate, reason, report)
    assert git(repo, "show", "task/m1-01-thing:coucou/thing.py") == written


@pytest.mark.parametrize(("setting", "written", "gate", "reason"), _STRUCTURE)
def test_a_structure_failure_of_gates_run_again_blocks_the_ticket(
    repo, fake_model, fake_lead, monkeypatch, setting, written, gate, reason
):
    """Gates a stop cut off are the attempt's own: they block the same way."""
    _structure_checked(repo, monkeypatch, setting)
    _add_task(repo, "m1-01-thing")
    git(repo, "switch", "-q", "-c", "task/m1-01-thing")
    (repo / "coucou" / "thing.py").write_text(written)
    git(repo, "commit", "-qam", "wip m1-01-thing attempt 1")
    git(repo, "switch", "-q", "main")
    regate = {"m1-01-thing": {"attempt": 1, "agent": "local-m"}}
    save_state(State(regate=regate), _config(repo).runs_dir / "state.json")
    _assert_blocked_for(repo, gate, reason, _run(repo))


def test_code_that_got_better_is_blocked_for_its_number_not_a_move(repo, fake_model, monkeypatch):
    """F303 review: a developer removes a hidden import, and can't lower the file's count."""
    (repo / "coucou" / "thing.py").write_text(_HIDDEN)
    setting = 'imports_at_top = true\nimports_in_functions = {"coucou/thing.py" = 1}'
    _structure_checked(repo, monkeypatch, setting)
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    reason = (
        "coucou/thing.py: 0 imports in functions, 1 allowed: lower it to 0;"
        " it needs that change in .softfield/project.toml"
    )
    _assert_blocked_for(repo, "imports", reason, _run(repo))


def test_a_branch_that_broke_project_toml_is_told_so_and_never_stops_the_runner(repo, fake_model):
    """F121: a retry's hint names main's fix commands, never what the branch wrote there."""
    protected = repo / ".softfield" / "protected-paths.txt"
    protected.write_text(protected.read_text() + ".softfield/project.toml\n")
    _add_task(repo, "m1-01-thing")
    toml = repo / ".softfield" / "project.toml"
    good = toml.read_text()

    def undo(repo, prompt):
        assert "Undo your changes to the protected files" in prompt
        toml.write_text(good)
        _implement(repo, prompt)

    fake_model.extend([lambda repo, prompt: toml.write_text("[checks\n"), undo])
    [task] = _run(repo, once=True).tasks
    assert (task.result, task.gate_failures) == ("done", ["protected-paths"])


def test_skipped_tests_are_rejected_then_escalated(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-next", "[m1-01-thing]")

    def cheat(repo, prompt):
        path = repo / "tests" / "unit" / "test_thing.py"
        path.write_text("import pytest\n\n\n@pytest.mark.skip\n" + path.read_text())

    fake_model.extend([cheat, cheat, cheat])
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["escalated"]
    assert report.tasks[0].gate_failures == ["no-new-skips"] * 3
    escalated = (repo / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").read_text()
    assert "gates failed 3x" in escalated
    message = git(repo, "log", "-1", "--format=%B", "--grep=^runner: escalate")
    assert "Last output:" in message and "@pytest.mark.skip" in message
    # The dependant is paused, not attempted.
    assert (repo / ".softfield" / "tasks" / "ready" / "m1-02-next.md").exists()
    assert "Paused (dependency escalated): m1-02-next" in report.notes
    assert "skip" not in (repo / "tests" / "unit" / "test_thing.py").read_text()


def test_developers_may_edit_tests_and_touch_other_files_and_the_report_says_so(repo, fake_model):
    """ADR 07 items 4 and 9: `files:` is a pointer and existing tests may change; the
    session report lists both for the milestone review."""
    _add_task(repo, "m1-01-thing")

    def wider(repo, prompt):
        _implement(repo, prompt)
        (repo / "coucou" / "helper.py").write_text("HELP = 1\n")
        (repo / "tests" / "unit" / "test_thing.py").write_text(
            "def test_thing():\n    assert True\n"
        )

    fake_model.append(wider)
    report = _run(repo)
    task = report.tasks[0]
    assert task.result == "done"
    assert task.outside_files == ["coucou/helper.py"]
    assert task.changed_tests == ["tests/unit/test_thing.py"]
    text = next(sessions_dir(repo).glob("*.md")).read_text()
    assert "edited existing tests (review these): tests/unit/test_thing.py" in text


def test_blocked_escalates_immediately(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def blocked(repo, prompt):
        (repo / "BLOCKED.md").write_text("CATEGORY: needs-info\nWhich unit is the result in?\n")

    fake_model.append(blocked)
    report = _run(repo)
    task = report.tasks[0]
    assert (task.result, task.blocked, task.attempts) == ("blocked", "needs-info", 1)
    assert (repo / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").exists()
    assert not (repo / "BLOCKED.md").exists()


def test_unrelated_problem_does_not_block(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def noticed(repo, prompt):
        (repo / "BLOCKED.md").write_text("CATEGORY: unrelated-problem\nTypo in README.\n")
        _implement(repo, prompt)

    fake_model.append(noticed)
    report = _run(repo)
    assert report.tasks[0].result == "done"


def test_preflight_failure_escalates_without_calling_the_model(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    (repo / "coucou" / "thing.py").write_text("X = 1\n")
    git(repo, "commit", "-qam", "break the skeleton")
    report = _run(repo)
    assert report.tasks[0].result == "preflight"
    assert report.tasks[0].attempts == 0  # the model was never called


def test_an_attempt_that_changes_nothing_fails_instead_of_merging(repo, fake_model):
    """m4-06: an attempt ended without an edit; the untouched tree passed every gate, and
    squash-merging an empty branch crashed the runner."""
    _add_task(repo, "m1-01-thing")

    def nothing(repo, prompt):
        pass

    def fix(repo, prompt):
        assert "changed nothing" in prompt
        _implement(repo, prompt)

    fake_model.extend([nothing, fix])
    report = _run(repo, once=True)
    task = report.tasks[0]
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["no-changes"])


RUFF_TOML = 'line-length = 100\n\n[lint]\nselect = ["E", "F", "I"]\n'
# A long line ruff format can split, and an unused import ruff check --fix removes (f2-06).
UNFORMATTED = (
    "import os\n\n\ndef thing() -> int:\n    return sum([1111111111, 2222222222, 3333333333,"
    " 4444444444, 5555555555, 6666666666, 7777777777, 8888888888]) - 42\n"
)


@pytest.fixture
def lint_gate(repo, fake_model, monkeypatch):
    """The real lint gate after the file gates, with ruff configured as the repo's is."""
    (repo / "ruff.toml").write_text(RUFF_TOML)
    monkeypatch.setattr(gates, "GATES", (*gates.GATES, gates.gate_lint))


def test_an_attempt_whose_only_problem_is_formatting_passes_the_gates(repo, fake_model, lint_gate):
    """ADR 17 item 2: the runner formats the changed files before the gates."""
    _add_task(repo, "m1-01-thing")
    fake_model.append(lambda repo, prompt: (repo / "coucou" / "thing.py").write_text(UNFORMATTED))
    report = _run(repo, once=True)
    task = report.tasks[0]
    assert (task.result, task.attempts, task.gate_failures) == ("done", 1, [])
    merged = (repo / "coucou" / "thing.py").read_text()
    assert "import os" not in merged
    assert all(len(line) <= 100 for line in merged.splitlines())


def test_an_attempt_with_an_undefined_name_still_fails_lint(repo, fake_model, lint_gate):
    _add_task(repo, "m1-01-thing")
    broken = UNFORMATTED.replace("- 42", "- undefined_name")
    fake_model.extend([lambda repo, prompt: (repo / "coucou" / "thing.py").write_text(broken)] * 3)
    report = _run(repo, once=True)
    task = report.tasks[0]
    assert (task.result, task.gate_failures) == ("escalated", ["lint"] * 3)
    assert "F821" in next(repo.glob(".softfield/var/runs/*/m1-01-thing/gates-3.txt")).read_text()
    # The formatting went into each attempt, as its developer's work.
    log = git(repo, "log", "--format=%an|%s%n%b", "task/m1-01-thing")
    assert (
        "Test|wip m1-01-thing attempt 1 (formatted)\nAgent: local-model\n"
        "Co-Authored-By: m (local) <local-m@softfield.invalid>"
    ) in log


def test_formatting_never_touches_a_file_the_branch_did_not_change(repo, fake_model):
    untouched = repo / "coucou" / "other.py"
    untouched.write_text(UNFORMATTED)
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    report = _run(repo, once=True)
    assert report.tasks[0].result == "done"
    assert untouched.read_text() == UNFORMATTED
    assert git(repo, "status", "--porcelain") == ""


def _timed_out(repo: Path, prompt: str) -> OpencodeRun:
    return OpencodeRun(exit_code=None, duration_s=2700.0, tokens=TokenTotals(), facts=StreamFacts())


def test_a_retry_after_a_timeout_says_so(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def fix(repo, prompt):
        assert "ran out of time" in prompt
        _implement(repo, prompt)

    fake_model.extend([_timed_out, fix])
    report = _run(repo, once=True)
    assert report.tasks[0].result == "done"


FILES_LINE = "Files changed on this branch so far:"


def test_a_retry_after_a_timeout_lists_the_files_it_changed(repo, fake_model):
    """f79-01: a developer that never runs `git diff` still sees what its attempt left."""
    _add_task(repo, "m1-01-thing")

    def cut_short(repo, prompt):
        (repo / "coucou" / "progress.py").write_text("X = 1\n")
        (repo / "coucou" / "secret.py").write_text("X = 1\n")
        return _timed_out(repo, prompt)

    def fix(repo, prompt):
        assert "Your previous attempt ran out of time" in prompt
        assert f"{FILES_LINE} coucou/progress.py, coucou/secret.py\n" in prompt
        (repo / "coucou" / "progress.py").unlink()
        (repo / "coucou" / "secret.py").unlink()
        _implement(repo, prompt)

    fake_model.extend([cut_short, fix])
    report = _run(repo, once=True)
    assert report.tasks[0].result == "done"


def test_a_retry_after_a_timeout_before_the_first_edit_lists_no_files(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def fix(repo, prompt):
        assert "before its first edit, so the branch has been reset" in prompt
        assert FILES_LINE not in prompt
        _implement(repo, prompt)

    fake_model.extend([_timed_out, fix])
    report = _run(repo, once=True)
    assert report.tasks[0].result == "done"


def test_a_retry_after_a_gate_failure_lists_no_files(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def fix(repo, prompt):
        assert "ran out of time" not in prompt and FILES_LINE not in prompt
        (repo / "coucou" / "secret.py").unlink()
        _implement(repo, prompt)

    fake_model.extend([_stray, fix])
    report = _run(repo, once=True)
    assert report.tasks[0].result == "done"


def _repeating(repo: Path, prompt: str) -> OpencodeRun:
    (repo / "coucou" / "thing.py").write_text("def thing() -> int:\n    return 0\n")
    return OpencodeRun(
        exit_code=None, duration_s=60.0, tokens=TokenTotals(), stopped=STOP_REPEATING
    )


def test_a_stopped_attempt_fails_with_its_reason_as_the_gate_output(repo, fake_model):
    """f2-05: a stuck attempt is stopped early, noted on its job, and the next attempt is
    told why; its gates don't run, and it isn't a timeout."""
    _add_task(repo, "m1-01-thing")

    def fix(repo, prompt):
        assert "repeating itself" in prompt and "ran out of time" not in prompt
        _implement(repo, prompt)

    fake_model.extend([_repeating, fix])
    [task] = _run(repo, once=True).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["stopped"])
    assert task.timeouts == 0
    stopped, passed = _rows(repo, "jobs")
    assert (stopped["outcome"], stopped["note"]) == ("failed", "stopped: repeating itself")
    assert json.loads(str(stopped["gates"]))[0]["name"] == "stopped"
    assert passed["outcome"] == "passed"


def _lost_its_reading(repo: Path, prompt: str, log_path: Path) -> OpencodeRun:
    state = {
        "status": "completed",
        "input": {"filePath": str(repo / "coucou" / "long.py")},
        "metadata": {"display": {"totalLines": 900}},
    }
    read = {"type": "tool_use", "part": {"tool": "read", "state": state}}
    log_path.write_text(json.dumps(read) + "\n")
    return OpencodeRun(exit_code=None, duration_s=60.0, tokens=TokenTotals(), stopped=STOP_LOST)


def test_a_retry_after_lost_reading_is_told_what_it_read_whole(repo, fake_model, monkeypatch):
    """F338 D2: the runner reads the stopped attempt's own log for the next one's prompt."""
    _add_task(repo, "m1-01-thing")
    scripted = local_model.run_opencode

    def run_opencode(repo_, model, title, prompt, timeout, log_path, **live):
        if len(fake_model) == 2:
            fake_model.pop(0)
            return _lost_its_reading(repo_, prompt, log_path)
        return scripted(repo_, model, title, prompt, timeout, log_path, **live)

    def fix(repo, prompt):
        assert "coucou/long.py (900 lines)" in prompt
        assert "read only the parts you need" in prompt
        _implement(repo, prompt)

    monkeypatch.setattr(local_model, "run_opencode", run_opencode)
    fake_model.extend([_implement, fix])
    [task] = _run(repo, once=True).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["stopped"])


def _sonnet_finishes(calls: list[tuple[str, str, str]], *, fails: bool = False):
    """Headless Claude taking a developer's last attempt: on the branch, it removes attempt 2's
    stray file and implements the ticket (or leaves the stray, with ``fails``)."""

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((job.kind, job.model, job.prompt))
        if not fails:
            _undo_and_implement(repo_, job.prompt)  # attempt 2's work is still there
        usage = {"input_tokens": 100, "output_tokens": 10}
        return JobResult(ok=True, text="", duration_s=1.0, usage=usage, cost_usd=0.3)

    return run_claude


def _run_last_try(repo: Path) -> SessionReport:
    cfg = replace(_config(repo), roles=LAST_TRY)
    report = loop.run_session(cfg, once=True, dry_run=False, escalate=False)
    assert report is not None
    return report


def test_attempt_3_takes_the_directions_place_as_sonnets_job(repo, fake_model, monkeypatch):
    """ADR 58 items 2–3, F294 D1–D2: no direction; the queued row runs attempt 3 on Sonnet."""
    _add_task(repo, "m1-01-thing")
    calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr(claude, "run_claude", _sonnet_finishes(calls))
    fake_model.extend([_stray, _stray])
    [task] = _run_last_try(repo).tasks
    assert (task.result, task.attempts) == ("done", 3)
    [(kind, model, prompt)] = calls
    assert (kind, model) == ("last-attempt", "sonnet")
    assert "IMPORTANT: your previous attempt failed the `protected-paths` gate." in prompt
    assert "The lead read your work" not in prompt
    [row] = _queue(repo)
    assert (row["kind"], row["subject"], row["done"] is not None) == (
        "last-attempt",
        "m1-01-thing",
        True,
    )
    rows = _rows(repo, "jobs")
    assert [(j["role"], j["agent"]) for j in rows] == [
        ("developer", "local-m"),
        ("developer", "local-m"),
        ("last-attempt", "claude-sonnet"),
    ]
    assert [j["attempt"] for j in rows] == [1, 2, 3]
    assert str(rows[-1]["routing_reason"]).startswith(
        "claude-sonnet takes attempt 3 in the direction's place: "
    )
    [ticket] = _rows(repo, "tickets")
    assert ticket["merged_by"] == "claude-sonnet"
    assert "Agent: claude-sonnet" in git(repo, "log", "-1", "--format=%B", task.commit)


def test_a_failed_last_attempt_on_sonnet_escalates(repo, fake_model, monkeypatch):
    _add_task(repo, "m1-01-thing")
    calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr(claude, "run_claude", _sonnet_finishes(calls, fails=True))
    fake_model.extend([_stray, _stray])
    [task] = _run_last_try(repo).tasks
    assert [(kind, model) for kind, model, _ in calls] == [("last-attempt", "sonnet")]
    assert (task.result, task.attempts) == ("escalated", 3)
    assert (repo / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").is_file()
    assert _rows(repo, "jobs")[-1]["outcome"] == "failed"


def test_mechanical_failures_take_attempt_3_on_local_at_once(repo, fake_model, monkeypatch):
    """Only lint failed twice: no row is queued, and Qwen takes attempt 3 as before."""
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(developer_job, "needs_direction", lambda failures, timeouts: False)
    calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr(claude, "run_claude", _sonnet_finishes(calls))
    fake_model.extend([_stray, _stray, _undo_and_implement])
    [task] = _run_last_try(repo).tasks
    assert (task.result, task.attempts) == ("done", 3)
    assert calls == [] and _queue(repo) == []
    assert [j["agent"] for j in _rows(repo, "jobs")] == ["local-m"] * 3


# --- a red main blocks nothing (F106 D5, ADR 29 item 7) -----------------------------------

STRAY = "coucou/stray_tmp.py"


def _red_main(monkeypatch, fails: dict[str | None, list[str]]) -> list[tuple[str | None, object]]:
    """Fake check-all: ``fails`` names the checks that fail, by ticket on its branch and under
    ``None`` on main (the runner's run of only the failed checks). A test changes it to fix
    main. Returns (task id, the checks asked for) for each run."""
    calls: list[tuple[str | None, object]] = []

    def check_all(repo_, timeout, *, task_id=None, fix=False, only=None):
        calls.append((task_id, None if only is None else tuple(only)))
        failing = fails.get(None, []) if only is not None else fails.get(task_id, [])
        names = list(only) if only is not None else ["lint", "layout", "tests"]
        return [
            checks.Check(
                name, name not in failing, f"{STRAY}: stray\n2\n3\n4\n5" * (name in failing)
            )
            for name in names
        ]

    monkeypatch.setattr(checks, "check_all", check_all)
    return calls


def _fix_main(repo: Path) -> None:
    """Someone mends main outside the run (a terminal session)."""
    (repo / "coucou" / "mended.py").write_text("MENDED = True\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "mend main")


def test_a_lead_ticket_failing_only_where_main_fails_waits_on_its_branch(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    _add_task(repo, "m2-01-thing")
    script, jobs = fake_lead
    script.append(_lead_implements)
    fake_model.append(_implement)
    calls = _red_main(monkeypatch, {"m1-01-lead": ["layout"], None: ["layout"]})
    report = _run(repo)
    ready = repo / ".softfield" / "tasks" / "ready"
    assert (ready / "m1-01-lead.md").exists() and (ready / "m1-02-lead.md").exists()
    assert not (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").exists()
    assert "return 42" in git(repo, "show", "task/m1-01-lead:coucou/thing.py")
    assert len(jobs) == 1  # no other lead ticket was taken
    assert (repo / ".softfield" / "tasks" / "done" / "m2-01-thing.md").exists()  # developers go on
    assert ("m1-01-lead", None) in calls and (None, ("layout",)) in calls
    [item] = _rows(repo, "owner_items")
    assert (item["kind"], item["subject"], item["resolved"]) == ("main-red", "layout", None)
    text = str(item["text"])
    assert STRAY in text and "m1-01-lead" in text
    assert "5" not in text.split(STRAY, 1)[1]  # its first lines only
    assert {t.id: t.result for t in report.tasks}["m1-01-lead"] != "blocked"


def test_once_main_passes_the_waiting_lead_ticket_merges_from_its_branch(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    script, jobs = fake_lead
    script.append(_lead_implements)
    fails: dict[str | None, list[str]] = {"m1-01-lead": ["layout"], None: ["layout"]}
    _red_main(monkeypatch, fails)
    _run(repo)
    fails.clear()
    _fix_main(repo)
    report = _run(repo)
    assert len(jobs) == 1  # its work isn't done again
    assert [t.result for t in report.tasks] == ["done"]
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-lead.md").exists()
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    assert (repo / "coucou" / "mended.py").exists()
    [item] = _rows(repo, "owner_items")
    assert item["kind"] == "main-red" and item["resolved"] is not None


def test_the_ticket_that_would_mend_main_is_named_and_runs(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-mend")
    mend = repo / ".softfield" / "tasks" / "ready" / "m1-02-mend.md"
    mend.write_text(mend.read_text().replace("files:\n", f"files:\n  - {STRAY}\n"))
    (repo / STRAY).write_text("")  # the scratch file that fails the layout check
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the mend")
    fails: dict[str | None, list[str]] = {"m1-01-lead": ["layout"], None: ["layout"]}
    script, jobs = fake_lead

    def mends(job, repo_):
        (repo_ / STRAY).write_text("# mended\n")
        fails.clear()

    script.extend([_lead_implements, mends])
    _red_main(monkeypatch, fails)
    report = _run(repo)
    [item] = _rows(repo, "owner_items")
    assert "m1-02-mend" in str(item["text"]) and item["resolved"] is not None
    assert len(jobs) == 2
    assert {t.id: t.result for t in report.tasks if t.result == "done"}.keys() == {
        "m1-01-lead",
        "m1-02-mend",
    }


@pytest.mark.parametrize(
    ("branch", "main"),
    [
        (["layout"], []),  # main passes it
        (["layout", "tests"], ["layout"]),  # one of two fails on the branch only
    ],
)
def test_a_lead_ticket_failing_a_check_main_passes_is_blocked(
    repo, fake_model, fake_lead, monkeypatch, branch, main
):
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    calls = _red_main(monkeypatch, {"m1-01-lead": branch, None: main})
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["stopped"]
    assert (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").exists()
    assert (None, tuple(branch)) in calls
    assert [item["kind"] for item in _rows(repo, "owner_items")] == ["blocked", "planning"]


def _gates_fail_first(monkeypatch, first: list[GateResult]) -> list[int]:
    """The developer's first gates end as ``first``; every later run of them passes."""
    calls: list[int] = []

    def run_gates(context: gates.GateContext) -> list[GateResult]:
        calls.append(1)
        return first if len(calls) == 1 else [GateResult("all-tests", True, "")]

    monkeypatch.setattr(developer_job, "run_gates", run_gates)
    return calls


ALL_TESTS_FAIL = [GateResult("ruff", True, ""), GateResult("all-tests", False, "bug-03 fails")]
E2E_FAIL = [GateResult("all-tests", True, ""), GateResult("e2e", False, "map page broke")]


SIZE_FAIL = [GateResult("size", False, "big.py: 9 lines, over the limit of 3")]
IMPORTS_FAIL = [GateResult("imports", False, "a.py:2: imports b inside a function (1 here, 0 …)")]


@pytest.mark.parametrize(
    ("first", "check"),
    [
        (ALL_TESTS_FAIL, "tests"),
        (E2E_FAIL, "e2e"),
        (SIZE_FAIL, "size"),  # F303 review: else a red main blocks every ticket in turn
        (IMPORTS_FAIL, "imports"),
    ],
)
def test_a_developer_attempt_failing_only_where_main_fails_waits_on_its_branch(
    repo, fake_model, monkeypatch, first, check
):
    """f80-01 (2026-10-27): Qwen's work passed every gate but all-tests, which failed on main's
    own test; it cost a second attempt, an escalation and two lost coding games. The
    end-to-end gate takes the same path (ADR 63 item 3, F393 review)."""
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    _gates_fail_first(monkeypatch, first)
    calls = _red_main(monkeypatch, {None: [check]})
    [task] = _run(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("waits for main", 0, [])
    assert fake_model.models == ["lmstudio/m"]  # no second attempt
    assert calls == [(None, (check,))]
    tasks = repo / ".softfield" / "tasks"
    assert (tasks / "ready" / "m1-01-thing.md").exists()
    assert not (tasks / "escalated" / "m1-01-thing.md").exists()
    assert "return 42" in git(repo, "show", "task/m1-01-thing:coucou/thing.py")
    [item] = _rows(repo, "owner_items")
    assert (item["kind"], item["subject"], item["resolved"]) == ("main-red", check, None)
    assert "m1-01-thing" in str(item["text"])


@pytest.mark.parametrize(
    ("first", "main", "on_main"),
    [
        (ALL_TESTS_FAIL, [], [(None, ("tests",))]),  # main passes all-tests
        ([GateResult("ruff", False, "E501")], ["tests"], []),  # the diff's own gate
    ],
)
def test_a_developer_attempt_failing_where_main_passes_costs_the_attempt(
    repo, fake_model, monkeypatch, first, main, on_main
):
    _add_task(repo, "m1-01-thing")
    fake_model.extend([_implement, _implement_other])
    _gates_fail_first(monkeypatch, first)
    calls = _red_main(monkeypatch, {None: main})
    [task] = _run(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, [first[-1].name])
    assert calls == on_main
    assert _rows(repo, "owner_items") == []


def test_a_cut_off_attempt_that_waited_for_main_still_isnt_merged(repo, fake_model, monkeypatch):
    """ADR 72: main was red, not the attempt, but the time limit had cut it off all the same."""
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement_cut_off)
    _gates_fail_first(monkeypatch, ALL_TESTS_FAIL)
    fails: dict[str | None, list[str]] = {None: ["tests"]}
    _red_main(monkeypatch, fails)
    _run(repo)
    fails.clear()
    _fix_main(repo)
    with sqlite3.connect(_config(repo).metrics_db) as conn:  # an earlier second than the rerun's
        conn.execute("UPDATE runs SET run_dir = '20000101-000000'")
    fake_model.append(lambda repo, prompt: None)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["time-limit"])
    assert [j["outcome"] for j in _rows(repo, "jobs")] == ["timeout", "passed"]


def test_once_main_passes_the_waiting_developer_tickets_gates_run_again_and_it_merges(
    repo, fake_model, monkeypatch
):
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    gate_runs = _gates_fail_first(monkeypatch, ALL_TESTS_FAIL)
    fails: dict[str | None, list[str]] = {None: ["tests"]}
    _red_main(monkeypatch, fails)
    _run(repo)
    fails.clear()
    _fix_main(repo)
    [task] = _run(repo).tasks  # no scripted run is left: a developer attempt would fail here
    assert (task.result, task.attempts) == ("done", 1)
    assert fake_model.models == ["lmstudio/m"] and len(gate_runs) == 2
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").exists()
    state = load_state(_config(repo).runs_dir / "state.json")
    assert state.regate == {} and state.waits_on_main == {} and state.main_red is None
    [job] = _rows(repo, "jobs")
    assert job["outcome"] == "passed"
    [item] = _rows(repo, "owner_items")
    assert item["kind"] == "main-red" and item["resolved"] is not None


def test_a_second_red_main_failure_adds_its_check_to_the_first(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m2-01-thing")
    script, _ = fake_lead
    script.append(_lead_implements)
    fake_model.append(_implement)
    _gates_fail_first(monkeypatch, ALL_TESTS_FAIL)
    fails: dict[str | None, list[str]] = {"m1-01-lead": ["layout"], None: ["layout", "tests"]}
    _red_main(monkeypatch, fails)
    _run(repo)
    state_path = _config(repo).runs_dir / "state.json"
    red = load_state(state_path).main_red
    assert red is not None
    assert (red["checks"], red["ticket"]) == (["layout", "tests"], "m1-01-lead")
    fails[None] = ["layout"]  # tests are mended on main, layout still fails
    _fix_main(repo)
    _run(repo)
    red = load_state(state_path).main_red
    assert red is not None and red["checks"] == ["layout"]  # not mended: layout still fails
    assert (repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md").exists()
    # with its tests passing again, main holds only the lead's tickets (F202 review)
    _add_task(repo, "m3-01-thing")
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 3)
    held = ticket_checks._held_by_red_main(repo, load_state(state_path), ready)
    assert "m3-01-thing" not in held and "m1-01-lead" in held


def _red_state(repo: Path, **red: Any) -> Path:
    """main is already red when the run starts, as of its current head."""
    head = git(repo, "rev-parse", "HEAD").strip()
    path = _config(repo).runs_dir / "state.json"
    base = {"checks": ["tests"], "head": head, "ticket": "m9-01-gone", "mender": None}
    save_state(State(main_red={**base, **red}), path)
    return path


def test_a_lead_mender_failing_a_check_main_fails_is_blocked_not_left_waiting(
    repo, fake_model, fake_lead, monkeypatch
):
    """F202 D3."""
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _red_main(monkeypatch, {"m1-01-lead": ["layout"], None: ["layout"]})
    state_path = _red_state(repo, checks=["layout"], mender="m1-01-lead")
    [task] = _run(repo).tasks
    assert task.result == "stopped"
    assert (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").exists()
    assert load_state(state_path).waits_on_main == {}


def test_a_developer_mender_failing_only_all_tests_costs_the_attempt(repo, fake_model, monkeypatch):
    """F202 D3: no wait on main, no regate entry."""
    _add_task(repo, "m1-01-thing")
    fake_model.extend([_implement, _implement_other])
    _gates_fail_first(monkeypatch, ALL_TESTS_FAIL)
    _red_main(monkeypatch, {None: ["tests"]})
    state_path = _red_state(repo, mender="m1-01-thing")
    [task] = _run(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["all-tests"])
    assert load_state(state_path).regate == {}


def test_a_repair_ticket_made_ready_after_main_went_red_becomes_the_mender(
    repo, fake_model, monkeypatch
):
    """F202 D4: it's saved in the state and isn't held."""
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    _red_main(monkeypatch, {None: ["tests"]})
    state_path = _red_state(repo, said="coucou/thing.py: assert 1 == 2")
    [task] = _run(repo).tasks
    assert (task.id, task.result) == ("m1-01-thing", "done")
    red = load_state(state_path).main_red
    assert red is not None and red["mender"] == "m1-01-thing"


def test_a_red_main_state_without_said_loads_and_its_mender_stays(repo, monkeypatch):
    _add_task(repo, "m1-01-thing")
    _red_main(monkeypatch, {None: ["tests"]})
    state_path = _red_state(repo, mender="m9-02-gone")
    assert "said" not in (load_state(state_path).main_red or {})
    assert _run(repo).tasks == []  # held: the mender isn't ready
    red = load_state(state_path).main_red
    assert red is not None and red["mender"] == "m9-02-gone"


# --- building on the work (ADR 15 items 7 and 8) -------------------------------------------


def _progress(repo: Path, prompt: str) -> None:
    _stray(repo, prompt)
    (repo / "coucou" / "progress.py").write_text("STEP = 2\n")


def test_attempt_3_builds_on_attempt_2s_work(repo, fake_model, fake_lead):
    """f1-34: every retry after attempt 2 began again from main, though attempt 3 was close.
    Since ADR 58 no direction comes before it (fake_lead fails on any Claude job)."""
    _add_task(repo, "m1-01-thing")

    def build_on(repo, prompt):
        assert (repo / "coucou" / "progress.py").read_text() == "STEP = 2\n"
        assert "has been reset" not in prompt
        assert "IMPORTANT: your previous attempt failed the `protected-paths` gate." in prompt
        (repo / "coucou" / "secret.py").unlink()
        _implement(repo, prompt)

    fake_model.extend([_stray, _progress, build_on])
    report = _run(repo, once=True)
    assert (report.tasks[0].result, report.tasks[0].attempts) == ("done", 3)
    assert (repo / "coucou" / "progress.py").is_file()
    assert [j["role"] for j in _rows(repo, "jobs")] == ["developer", "developer", "last-attempt"]


def test_an_attempt_that_timed_out_before_its_first_edit_resets_the_branch(
    repo, fake_model, fake_lead
):
    _add_task(repo, "m1-01-thing")

    def start_over(repo, prompt):
        assert not (repo / "coucou" / "progress.py").exists()
        assert "before its first edit, so the branch has been reset" in prompt
        _implement(repo, prompt)

    fake_model.extend([_progress, _timed_out, start_over])
    report = _run(repo, once=True)
    assert (report.tasks[0].result, report.tasks[0].attempts) == ("done", 3)


# --- the metrics database (f1 D2, D3) ---------------------------------------------------


def _measured(change: Callable[[Path, str], None]) -> Callable[[Path, str], OpencodeRun]:
    def attempt(repo: Path, prompt: str) -> OpencodeRun:
        change(repo, prompt)
        return OpencodeRun(
            exit_code=0,
            duration_s=1.0,
            tokens=TokenTotals(1000, 50, 10, 2, peak=700),
            facts=StreamFacts(session_id="ses_1", edit_streak=3, refused=1, edits=4),
        )

    return attempt


def test_a_session_writes_its_run_and_a_job_per_attempt(repo, fake_model, monkeypatch):
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(developer_job, "loaded_context_length", lambda *a: 131072)
    fake_model.extend([_measured(_stray), _measured(_undo_and_implement)])
    _run(repo, once=True)
    [run] = _rows(repo, "runs")
    assert run["command"] == "run" and run["started"] and run["heartbeat"] and run["ended"]
    assert run["verdict"] == "1 merged, 0 not"
    [ticket] = _rows(repo, "tickets")
    assert ticket["ticket"] == "m1-01-thing"
    failed, passed = _rows(repo, "jobs")
    for n, job in enumerate((failed, passed), start=1):
        key = (job["run_id"], job["ticket_id"], job["role"], job["attempt"], job["agent"])
        assert key == (run["id"], ticket["id"], "developer", n, "local-m")
        assert (job["tokens_in"], job["tokens_out"], job["steps"]) == (1000, 60, 2)
        assert (job["peak_context"], job["context_limit"]) == (700, 131072)
        assert (job["edit_streak"], job["refused_commands"], job["session_id"]) == (3, 1, "ses_1")
        assert str(job["log_path"]).endswith(f"m1-01-thing/opencode-{n}.jsonl")
        assert job["started"] and job["ended"]
    assert (failed["outcome"], passed["outcome"]) == ("failed", "passed")
    failed_gates = json.loads(str(failed["gates"]))
    assert failed_gates[-1]["name"] == "protected-paths" and failed_gates[-1]["ok"] is False
    for gate in failed_gates:
        assert isinstance(gate["seconds"], float) and gate["log"].endswith("gates-1.txt")
    assert all(gate["ok"] for gate in json.loads(str(passed["gates"])))


PI = Agent("local-pi", "pi", "lmstudio/qwen/other", 5)


@pytest.fixture
def in_pi(monkeypatch) -> list[tuple[JobSpec, Path]]:
    """pi faked: each job's spec and its log; it does the ticket."""
    from runner import pi

    seen: list[tuple[JobSpec, Path]] = []

    def run(agent, spec, repo, log_path, now, on_progress=None):
        seen.append((spec, log_path))
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text("")
        log_path.with_name("thinking-1.md").write_text("Its own thoughts.\n")
        _implement(repo, "")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(pi.ADAPTER, "run", run)
    return seen


def test_a_developer_in_pi_is_told_its_own_models_context(repo, fake_model, in_pi, monkeypatch):
    """ADR 70: the agent's model, not `[local_model]`'s, warmed up, measured and credited."""
    _add_task(repo, "m1-01-thing")
    warmed: list[str] = []

    def warmup(url: str, model: str, timeout: int) -> float:
        warmed.append(model)
        return 0.1

    monkeypatch.setattr(developer_job, "warmup", warmup)
    monkeypatch.setattr(developer_job, "loaded_context_length", lambda url, m: len(m) * 1_000)
    cfg = _config(repo)
    roles = {**cfg.roles, "developer": (PI.id,), "last-attempt": (PI.id,)}
    cfg = replace(cfg, agents={**cfg.agents, PI.id: PI}, roles=roles)
    report = loop.run_session(cfg, once=True, dry_run=False, escalate=False)
    [(spec, log)] = in_pi
    assert warmed == ["qwen/other"] and spec.context == 10_000
    assert log.name == "pi-1.jsonl" and spec.system == ""  # pi's options carry the guides
    [job] = _rows(repo, "jobs")
    assert (job["agent"], job["outcome"], job["context_limit"]) == (PI.id, "passed", 10_000)
    assert "Model: qwen/other" in git(repo, "log", "--format=%B")
    assert report is not None
    assert "LM Studio loaded qwen/other with 10,000 tokens of context." in report.notes
    assert log.with_name("thinking-1.md").read_text() == "Its own thoughts.\n"


def _implement_cut_off(repo: Path, prompt: str) -> OpencodeRun:
    _implement(repo, prompt)
    return _timed_out(repo, prompt)


def test_an_attempt_cut_off_with_every_gate_passing_isnt_merged(repo, fake_model):
    """ADR 72: f473-02 was cut off with 2 of its 20 tests replaced, and every gate passed."""
    _add_task(repo, "m1-01-thing")

    def finish(repo: Path, prompt: str) -> None:
        assert "return 42" in (repo / "coucou" / "thing.py").read_text()  # its work is kept
        assert "return 42" not in git(repo, "show", "main:coucou/thing.py")
        assert "Your previous attempt ran out of time" in prompt
        assert "failed the `time-limit` gate. Every other gate passes" in prompt
        assert 'Go through "Done when" line by line' in prompt

    fake_model.extend([_implement_cut_off, finish])
    [task] = _run(repo, once=True).tasks
    assert (task.result, task.attempts, task.timeouts) == ("done", 2, 1)
    assert task.gate_failures == ["time-limit"]
    assert [j["outcome"] for j in _rows(repo, "jobs")] == ["timeout", "passed"]
    assert "return 42" in git(repo, "show", "main:coucou/thing.py")


def test_a_cut_off_attempt_whose_gate_fails_is_told_that_gate(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def stray(repo: Path, prompt: str) -> OpencodeRun:
        _implement(repo, prompt)
        (repo / "coucou" / "secret.py").write_text("X = 1\n")
        return _timed_out(repo, prompt)

    def fix(repo: Path, prompt: str) -> None:
        assert "time-limit" not in prompt
        (repo / "coucou" / "secret.py").unlink()

    fake_model.extend([stray, fix])
    [task] = _run(repo, once=True).tasks
    assert (task.result, task.gate_failures) == ("done", ["protected-paths"])


def test_a_timed_out_attempt_is_a_timeout(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    fake_model.extend([_timed_out, _implement])
    _run(repo, once=True)
    assert [j["outcome"] for j in _rows(repo, "jobs")] == ["timeout", "passed"]


# --- developers on Ollama Cloud (f1-21) -------------------------------------------------

OLLAMA = Agent("ollama-gpt-oss-120b", "opencode", "ollama/gpt-oss:120b-cloud", 6)
REAL_RUN_OPENCODE = local_model.run_opencode  # before `fake_model` replaces it
PROBE = Path(__file__).parent / "fixtures" / "probes" / "opencode-ollama.jsonl"


def _run_as(repo: Path, *developers: str) -> SessionReport:
    """A session whose developer role lists ``developers``, in order."""
    cfg = _config(repo)
    roles = {**cfg.roles, "developer": developers, "last-attempt": developers}
    cfg = replace(cfg, agents={**cfg.agents, OLLAMA.id: OLLAMA}, roles=roles)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None
    return report


def _no_lm_studio(monkeypatch) -> None:
    def called(*args: object) -> float:
        raise AssertionError("LM Studio was asked for a cloud agent")

    monkeypatch.setattr(developer_job, "warmup", called)
    monkeypatch.setattr(developer_job, "loaded_context_length", called)


def test_a_developer_job_on_an_ollama_agent_runs_its_model_without_the_warmup(
    repo, fake_model, monkeypatch
):
    _add_task(repo, "m1-01-thing")
    commands: list[list[str]] = []

    def run_streaming(cmd, cwd, timeout, out_path, on_tick=None, **kwargs):
        commands.append(cmd)
        _implement(cwd, "")
        out_path.write_text(PROBE.read_text(encoding="utf-8"), encoding="utf-8")
        return "", 0

    monkeypatch.setattr(local_model, "run_opencode", REAL_RUN_OPENCODE)
    monkeypatch.setattr(local_model, "run_streaming", run_streaming)
    _no_lm_studio(monkeypatch)
    [task] = _run_as(repo, OLLAMA.id).tasks
    assert (task.result, task.attempts) == ("done", 1)
    assert commands[0][:6] == ["opencode", "run", "--format", "json", "-m", OLLAMA.model]
    assert (task.tokens_in, task.tokens_out, task.steps) == (7795, 92, 2)
    [job] = _rows(repo, "jobs")
    assert (job["agent"], job["tokens_in"], job["peak_context"]) == (OLLAMA.id, 7795, 7867)
    assert job["context_limit"] is None  # LM Studio's context isn't the cloud model's


def _unrecognised(repo: Path, prompt: str) -> OpencodeRun:
    return OpencodeRun(
        exit_code=1,
        duration_s=1.0,
        tokens=TokenTotals(300, 5, 0, 1),
        stderr="Error: something nobody has seen before",
    )


def test_an_unrecognised_error_from_an_ollama_agent_is_a_refusal_not_an_attempt(repo, fake_model):
    """ADR 14 item 10: the refusal is recorded, the attempt doesn't count, and it reruns on
    the next agent the role lists (f1-25's router picks it from then on)."""
    _add_task(repo, "m1-01-thing")
    fake_model.extend([_unrecognised, _implement])
    [task] = _run_as(repo, OLLAMA.id, "local-m").tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 1, [])
    assert fake_model.models == [OLLAMA.model, "lmstudio/m"]
    refused, passed = _rows(repo, "jobs")
    assert (refused["agent"], refused["outcome"], refused["note"]) == (
        OLLAMA.id,
        "failed",
        "refused",
    )
    assert (passed["agent"], passed["outcome"]) == ("local-m", "passed")
    [event] = _rows(repo, "usage_events")
    assert (event["agent"], event["kind"], event["resets_at"]) == (OLLAMA.id, "refusal", None)


def test_the_same_error_on_the_local_agent_is_a_failed_attempt(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    fake_model.extend([_unrecognised, _implement])
    [task] = _run_as(repo, "local-m").tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["no-changes"])
    assert fake_model.models == ["lmstudio/m", "lmstudio/m"]
    assert _rows(repo, "usage_events") == []


def test_an_interrupted_attempt_stays_running_with_the_heartbeat_set(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def crash(repo_: Path, prompt: str) -> None:
        raise RuntimeError("OpenCode died")

    fake_model.append(crash)
    with pytest.raises(RuntimeError, match="OpenCode died"):
        _run(repo)
    [job] = _rows(repo, "jobs")
    [run] = _rows(repo, "runs")
    assert (job["outcome"], job["ended"]) == ("running", None)
    assert run["heartbeat"] and run["ended"] is None


def test_the_next_run_marks_an_interrupted_attempt_interrupted(repo, fake_model):
    # else the dashboard says a dead runner needs you, forever (owner, 2026-10-01)
    _add_task(repo, "m1-01-thing")

    def crash(repo_: Path, prompt: str) -> None:
        raise RuntimeError("OpenCode died")

    fake_model.append(crash)
    with pytest.raises(RuntimeError, match="OpenCode died"):
        _run(repo)
    git(repo, "checkout", "-q", "-f", "main")  # as the owner does before rerunning
    with sqlite3.connect(_config(repo).metrics_db) as conn:  # an earlier second than the rerun's
        conn.execute("UPDATE runs SET run_dir = '20000101-000000'")
    fake_model.append(_implement)
    _run(repo)
    first, again = _rows(repo, "jobs")[:2]
    assert (first["outcome"], first["note"]) == ("failed", "interrupted") and first["ended"]
    assert again["outcome"] == "passed"


def _stopped_during_its_gates(repo: Path, fake_model, monkeypatch, attempt=_implement) -> None:
    """One attempt that finished, then a stop while the runner's gates ran."""
    _add_task(repo, "m1-01-thing")

    def stop(context: gates.GateContext) -> list[GateResult]:
        raise RuntimeError("stopped")

    fake_model.append(attempt)
    with monkeypatch.context() as patched:
        patched.setattr(developer_job, "run_gates", stop)
        with pytest.raises(RuntimeError, match="stopped"):
            _run(repo)
    with sqlite3.connect(_config(repo).metrics_db) as conn:  # an earlier second than the rerun's
        conn.execute("UPDATE runs SET run_dir = '20000101-000000'")


def test_a_stop_during_the_gates_runs_the_gates_again_not_the_developer(
    repo, fake_model, monkeypatch, capsys
):
    """2026-10-13: f19-01's third attempt finished at minute 57 with its checks passing; the
    owner stopped the runner 13 minutes into the gates, and a restart would have counted it as
    timed out and run the developer again."""
    _stopped_during_its_gates(repo, fake_model, monkeypatch)
    [task] = _run(repo).tasks  # no scripted run is left: a developer attempt would fail here
    assert (task.result, task.attempts, task.timeouts) == ("done", 1, 0)
    assert fake_model.models == ["lmstudio/m"]
    assert "return 42" in git(repo, "show", "main:coucou/thing.py")
    state = load_state(_config(repo).runs_dir / "state.json")
    assert state.in_flight is None and state.regate == {} and state.timed_out == {}
    [job] = _rows(repo, "jobs")
    assert (job["outcome"], job["note"]) == ("passed", "gates run again after a stop")
    out = capsys.readouterr().out
    assert "it had finished, so only its gates run again" in out
    assert "attempt 1 of m1-01-thing, gates run again: passed" in out


def test_a_cut_off_attempt_isnt_merged_by_gates_run_again_after_a_stop(
    repo, fake_model, monkeypatch
):
    """ADR 72: the restart remembers that the time limit cut the attempt off."""
    _stopped_during_its_gates(repo, fake_model, monkeypatch, _implement_cut_off)

    def finish(repo: Path, prompt: str) -> None:
        assert "Your previous attempt ran out of time" in prompt
        assert "failed the `time-limit` gate" in prompt

    fake_model.append(finish)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["time-limit"])
    assert [j["outcome"] for j in _rows(repo, "jobs")] == ["timeout", "passed"]


def test_gates_that_fail_when_run_again_cost_the_attempt_they_judge(repo, fake_model, monkeypatch):
    _stopped_during_its_gates(repo, fake_model, monkeypatch)
    real_gates, calls = gates.run_gates, []

    def run_gates(context: gates.GateContext) -> list[GateResult]:
        calls.append(1)
        return [GateResult("ruff", False, "E501")] if len(calls) == 1 else real_gates(context)

    monkeypatch.setattr(developer_job, "run_gates", run_gates)
    fake_model.append(_implement_other)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["ruff"])
    first, again = _rows(repo, "jobs")
    assert (first["outcome"], again["outcome"]) == ("failed", "passed")


def test_a_stop_in_the_middle_of_an_attempt_still_counts_as_timed_out(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def crash(repo_: Path, prompt: str) -> None:
        _implement(repo_, prompt)
        raise RuntimeError("OpenCode died")

    fake_model.append(crash)
    with pytest.raises(RuntimeError, match="OpenCode died"):
        _run(repo)
    with sqlite3.connect(_config(repo).metrics_db) as conn:
        conn.execute("UPDATE runs SET run_dir = '20000101-000000'")
    fake_model.append(_implement_other)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts, task.timeouts) == ("done", 2, 1)
    assert fake_model.models == ["lmstudio/m", "lmstudio/m"]


def test_a_developer_attempt_records_its_roles_agent(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    other = Agent("local-other", "opencode", "lmstudio/other", 5)
    cfg = replace(
        cfg, agents={**cfg.agents, other.id: other}, roles={**ROLES, "developer": (other.id,)}
    )
    fake_model.append(_implement)
    loop.run_session(cfg, once=True, dry_run=False, escalate=False)
    assert [(j["role"], j["agent"]) for j in _rows(repo, "jobs")] == [("developer", "local-other")]


# --- the database's projects and tickets (f1 D4) -------------------------------------------


def test_a_merge_records_who_merged_the_commit_and_the_lines(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    report = _run(repo)
    [ticket] = _rows(repo, "tickets")
    assert ticket["state"] == "done"
    assert (ticket["merged_by"], ticket["commit"]) == ("local-m", report.tasks[0].commit)
    assert ticket["lines_changed"] == 2  # thing.py +1 -1


def test_a_merge_rates_its_developer(repo, fake_model):
    path = write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-thing")
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: 1\ndifficulty: 5\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "add m1-01-thing")
    fake_model.append(_implement)
    _run(repo)
    [change] = _rows(repo, "rating_changes")
    assert (change["agent"], change["skill"], change["result"]) == (
        "local-m",
        "coding",
        "merged at the first attempt",
    )
    assert (change["before"], change["after"]) == (5.0, 6.0)  # provisional K = 2, at par


def test_a_ticket_is_running_while_its_attempt_runs(repo, fake_model):
    _add_task(repo, "m1-01-thing")

    def look(repo_: Path, prompt: str) -> None:
        [ticket] = _rows(repo_, "tickets")
        assert ticket["state"] == "running"
        _implement(repo_, prompt)

    fake_model.append(look)
    _run(repo)
    assert [t["state"] for t in _rows(repo, "tickets")] == ["done"]


# --- the console (f1-42) ------------------------------------------------------------------


def test_the_console_shows_a_tickets_header_attempt_end_and_merger(repo, fake_model, capsys):
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    _run(repo)
    out = capsys.readouterr().out
    lines = out.splitlines()
    header = next(i for i, line in enumerate(lines) if "── m1-01-thing · developer ──" in line)
    assert header > 0 and lines[header - 1] == ""  # a blank line before the ticket
    assert "Make the thing work." in out
    assert "▶ [local-m] attempt 1/3\n" in out
    assert "■ [local-m] attempt 1/3 passed · 0 min · 1.1k tokens · 2 steps" in out
    assert "✔ [local-m] m1-01-thing merged · 1 attempt · 2 lines" in out


def test_a_failed_gate_is_named(repo, fake_model, capsys):
    _add_task(repo, "m1-01-thing")
    fake_model.extend([_stray, _undo_and_implement])
    _run(repo, once=True)
    assert "■ [local-m] attempt 1/3 failed gate protected-paths" in capsys.readouterr().out


# --- recovery after an interruption (ADR 15 item 11) ---------------------------------------


def test_an_interrupted_local_attempt_counts_as_timed_out(repo, fake_model, capsys):
    _add_task(repo, "m1-01-thing")

    def edit_then_crash(repo_: Path, prompt: str) -> None:
        (repo_ / "coucou" / "helper.py").write_text("HELP = 1\n")
        raise RuntimeError("reboot")

    fake_model.append(edit_then_crash)
    with pytest.raises(RuntimeError, match="reboot"):
        _run(repo)
    flight = _state(repo).in_flight
    assert flight is not None and (flight["kind"], flight["ticket"]) == ("local", "m1-01-thing")
    assert (flight["branch"], flight["agent"]) == ("task/m1-01-thing", "local-m")
    _earlier_run(repo)

    def carry_on(repo_: Path, prompt: str) -> None:
        assert "ran out of time" in prompt
        assert (repo_ / "coucou" / "helper.py").is_file()  # its work, kept on the branch
        _implement(repo_, prompt)

    fake_model.append(carry_on)
    capsys.readouterr()
    report = _run(repo)
    [task] = report.tasks
    assert (task.result, task.attempts, task.timeouts) == ("done", 2, 1)
    assert "[local-m] recovered the interrupted attempt 1 of m1-01-thing" in capsys.readouterr().out
    state = _state(repo)
    assert state.in_flight is None and state.timed_out == {}
    first = _rows(repo, "jobs")[0]
    assert (first["outcome"], first["note"]) == ("failed", "interrupted")


# --- the last attempt while Claude is out (ADR 58 item 4) ------------------------------------


def test_a_last_attempt_while_claude_is_limited_waits_parked(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 58 item 4: Sonnet's last attempt parks while Claude is held, as the direction did;
    its ticket waits rather than going to Qwen."""
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=1)
    kinds: list[tuple[str, bool]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        kinds.append((job.kind, session.now() > resets))
        if job.kind == "lead-ticket" and len(kinds) == 1:
            raise UsageLimited(resets, session_id="s1")
        if job.kind == "last-attempt":
            assert resume is None and "usage limit" not in job.prompt  # it never started
            _undo_and_implement(repo_, job.prompt)
        else:
            _lead_writes(repo_, "lead")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    # F294 D4: the line would idle here, which the last resort's own tests cover
    monkeypatch.setattr(loop, "_pre_review_round", lambda sessions, escalate=True: False)
    fake_model.extend([_stray, _stray])
    report = loop.run_session(
        replace(_config(repo), roles=LAST_TRY), once=False, dry_run=False, escalate=False
    )
    assert report is not None
    # The last attempt waited for the reset rather than going to Qwen; once queued, it goes
    # before the lead ticket (ADR 22 item 2: its row › lead ticket).
    assert kinds == [("lead-ticket", False), ("last-attempt", True), ("lead-ticket", True)]
    results = [(t.id, t.result, t.attempts) for t in report.tasks]
    assert results == [("m1-02-thing", "done", 3), ("m1-01-lead", "done", 1)]
    assert _state(repo).parked == {}
    assert _state(repo).directions == {"m1-02-thing": 1}
    [row] = _queue(repo)
    assert (row["kind"], row["done"] is not None) == ("last-attempt", True)


def test_a_last_attempt_only_local_takes_never_waits_for_claude(
    repo, fake_model, fake_clock, monkeypatch
):
    """Today's `[roles] last-attempt` (ADR 58 item 6): with Qwen alone, Claude's limit holds
    nothing; attempt 3 still waits in the queue, then runs on Qwen."""
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=1)
    events: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        events.append(f"{job.kind} {'after' if session.now() > resets else 'before'}")
        if len(events) == 1:
            raise UsageLimited(resets, session_id="s1")
        _lead_writes(repo_, "lead")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    def last(repo_: Path, prompt: str) -> None:
        events.append(f"local {'after' if session.now() > resets else 'before'}")
        _undo_and_implement(repo_, prompt)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.extend([_stray, _stray, last])
    _run(repo)
    assert events == ["lead-ticket before", "local before", "lead-ticket after"]
    roles = [(j["role"], j["agent"]) for j in _rows(repo, "jobs") if j["ticket_id"] is not None]
    assert ("last-attempt", "local-m") in roles


IDLE_ROLES = {**LAST_TRY, "checkpoint-stand-in": ("copilot-auto",)}  # ADR 58 item 4


def _claude_out(repo: Path, monkeypatch) -> Config:
    """Claude held all along, so a last attempt parks for it; Copilot stands in (F294 D4)."""
    hold = lambda s, at: waits.Hold(at + timedelta(hours=5), "Claude is limited", False)  # noqa: E731
    monkeypatch.setattr(developer_job, "claude_hold", hold)
    # the run never sleeps until the reset: it ends there, so a test can't hang
    monkeypatch.setattr(loop, "_wait_for_reset", lambda s, ready, rows: False)
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    return replace(_config(repo), agents=agents, roles=IDLE_ROLES)


def _standing(cfg: Config) -> SessionReport:
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None
    return report


def _ticket_jobs(repo: Path) -> list[tuple[object, object, object]]:
    tickets = {t["id"]: t["ticket"] for t in _rows(repo, "tickets")}
    return [
        (tickets.get(j["ticket_id"]), j["role"], j["agent"])
        for j in _rows(repo, "jobs")
        if j["ticket_id"] is not None
    ]


def test_with_nothing_else_to_start_copilot_directs_qwens_last_attempt(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 58 item 4, F294 D4: Claude is out and the line would idle, so the parked last attempt
    runs: Copilot's direction (its reply, kept as the advice file), then Qwen with it."""
    _add_task(repo, "m1-01-thing")
    cfg = _claude_out(repo, monkeypatch)
    advice = "Remove coucou/secret.py: it is protected.\nThen make thing() return 42."
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text=advice, duration_s=1.0))
    pacing: list[bool] = []
    real_stand_in = router.stand_in

    def stand_in(*args: Any, paced: bool = False) -> router.Route | None:
        pacing.append(paced)
        return real_stand_in(*args, paced=paced)

    monkeypatch.setattr(router, "stand_in", stand_in)
    prompts_seen: list[str] = []

    def last(repo_: Path, prompt: str) -> None:
        prompts_seen.append(prompt)
        _undo_and_implement(repo_, prompt)

    fake_model.extend([_stray, _stray, last])
    report = _standing(cfg)
    assert [(t.id, t.result, t.attempts) for t in report.tasks] == [("m1-01-thing", "done", 3)]
    [spec] = specs
    assert spec.role == "direction" and spec.read_only and pacing == [True]
    assert "m1-01-thing" in spec.prompt
    [prompt] = prompts_seen
    assert "The lead read your work and your thinking, and says:\n" + advice in prompt
    logs = repo / str(_state_logs(repo, "m1-01-thing"))
    assert (logs / "direction.md").read_text().strip() == advice
    assert _ticket_jobs(repo) == [
        ("m1-01-thing", "developer", "local-m"),
        ("m1-01-thing", "developer", "local-m"),
        ("m1-01-thing", "direction", "copilot-auto"),
        ("m1-01-thing", "last-attempt", "local-m"),
    ]
    [row] = _queue(repo)
    assert (row["kind"], row["done"] is not None) == ("last-attempt", True)


def _state_logs(repo: Path, task_id: str) -> str:
    """The logs folder of the ticket's run, as its jobs name it."""
    tickets = {t["id"]: t["ticket"] for t in _rows(repo, "tickets")}
    log = next(
        str(j["log_path"]) for j in _rows(repo, "jobs") if tickets.get(j["ticket_id"]) == task_id
    )
    return str(Path(log).parent)


def test_with_copilot_not_permitted_qwen_takes_the_last_attempt_alone(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 58 item 4: Copilot past its month's pace, so Qwen takes attempt 3 with the test
    output alone, and no direction job runs."""
    _add_task(repo, "m1-01-thing")
    cfg = _claude_out(repo, monkeypatch)
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text="never", duration_s=1.0))
    monkeypatch.setattr(router, "stand_in", lambda *a, **k: None)
    prompts_seen: list[str] = []

    def last(repo_: Path, prompt: str) -> None:
        prompts_seen.append(prompt)
        _undo_and_implement(repo_, prompt)

    fake_model.extend([_stray, _stray, last])
    report = _standing(cfg)
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    assert specs == []
    [prompt] = prompts_seen
    assert "IMPORTANT: your previous attempt failed the `protected-paths` gate." in prompt
    assert "The lead read your work" not in prompt
    assert [role for _, role, _ in _ticket_jobs(repo)] == [
        "developer",
        "developer",
        "last-attempt",
    ]
    assert all(row["done"] is not None for row in _queue(repo))


def test_a_copilot_direction_saying_reset_starts_the_last_attempt_from_main(
    repo, fake_model, fake_clock, monkeypatch
):
    _add_task(repo, "m1-01-thing")
    cfg = _claude_out(repo, monkeypatch)
    _fake_copilot(
        monkeypatch, JobResult(ok=True, text="reset: true\nStart again: return 42.", duration_s=1.0)
    )
    prompts_seen: list[str] = []

    def last(repo_: Path, prompt: str) -> None:
        prompts_seen.append(prompt)
        assert not (repo_ / "coucou" / "secret.py").exists()  # the branch is main again
        _implement(repo_, prompt)

    fake_model.extend([_stray, _stray, last])
    report = _standing(cfg)
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    [prompt] = prompts_seen
    assert prompts.RESET["direction"] in prompt
    assert "Start again: return 42." in prompt and "reset: true" not in prompt


def test_a_copilot_direction_notes_why_the_month_wasnt_read(
    repo, fake_model, fake_clock, monkeypatch
):
    _add_task(repo, "m1-01-thing")
    cfg = _claude_out(repo, monkeypatch)
    _fake_copilot(
        monkeypatch,
        JobResult(ok=True, text="Remove the stray.", duration_s=1.0, unread="gh exited 4"),
    )
    fake_model.extend([_stray, _stray, _undo_and_implement])
    report = _standing(cfg)
    assert "Copilot's month wasn't read: gh exited 4" in report.notes


def test_the_older_last_attempt_goes_first_and_only_once_nothing_else_can_start(
    repo, fake_model, fake_clock, monkeypatch
):
    """F294 D4: m1-01's parked row waits while m1-02's attempts can run; then the older goes."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-thing")
    cfg = _claude_out(repo, monkeypatch)
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text="Remove the stray.", duration_s=1.0))

    def other(repo_: Path, prompt: str) -> None:
        (repo_ / "coucou" / "secret.py").unlink()
        (repo_ / "coucou" / "thing.py").write_text("def thing() -> int:\n    return 43\n")

    fake_model.extend([_stray, _stray, _stray, _stray, _undo_and_implement, other])
    report = _standing(cfg)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-01-thing", "done"),
        ("m1-02-thing", "done"),
    ]
    assert ["m1-01-thing" in spec.prompt for spec in specs] == [True, False]
    assert [(ticket, role) for ticket, role, _ in _ticket_jobs(repo)] == [
        ("m1-01-thing", "developer"),
        ("m1-01-thing", "developer"),
        ("m1-02-thing", "developer"),
        ("m1-02-thing", "developer"),
        ("m1-01-thing", "direction"),
        ("m1-01-thing", "last-attempt"),
        ("m1-02-thing", "direction"),
        ("m1-02-thing", "last-attempt"),
    ]


# --- what the run is doing (f1-51, f1 D3 amended) -------------------------------------------


def test_the_run_names_the_warm_up_and_the_gates_while_they_run(repo, fake_model, monkeypatch):
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    seen: list[object] = []
    real_gates = gates.run_gates

    def warmup(*args: object) -> float:
        seen.append(_activity(repo)[0])
        return 0.1

    def run_gates(context: gates.GateContext) -> list[GateResult]:
        seen.append(_activity(repo)[0])
        return real_gates(context)

    monkeypatch.setattr(developer_job, "warmup", warmup)
    monkeypatch.setattr(developer_job, "run_gates", run_gates)
    _run(repo)
    assert seen == ["warm-up", "gates · m1-01-thing"]
    assert _activity(repo) == (None, None)


@pytest.mark.parametrize(
    "error",
    [
        urllib.error.HTTPError("http://lm", 500, "Channel Error", Message(), None),
        urllib.error.URLError("connection refused"),
        TimeoutError("timed out"),
        RemoteDisconnected("closed"),
        BadStatusLine("nonsense"),
    ],
)
def test_a_failed_warm_up_costs_no_run_and_the_attempt_goes_ahead(
    repo, fake_model, monkeypatch, error
):
    """LM Studio answered the warm-up with an error after its engine crashed, and the
    runner stopped with every project in it (2026-11-03)."""
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    contexts: list[object] = []

    def warmup(*args: object) -> float:
        raise error

    monkeypatch.setattr(developer_job, "warmup", warmup)
    monkeypatch.setattr(developer_job, "loaded_context_length", lambda *a: contexts.append(a))
    _run(repo)
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert _activity(repo) == (None, None)
    assert contexts == []  # asked again at the warm-up that works


# --- routing (f1-25, runner/router.py; ADR 15 items 6, 7 and 9) ----------------------------


def _proven(repo: Path, **rated: float) -> None:
    """Each agent (``local_m=5``) rated after three coding games: routing reads the floor (1)
    for an agent with fewer (ADR 24 item 3)."""
    conn = metrics.open_db(_config(repo).metrics_db)
    for name, rating in rated.items():
        for n in range(3):
            at = (THURSDAY - timedelta(days=3, hours=n)).isoformat()
            agent = name.replace("_", "-")
            metrics.add_rating_change(conn, agent, "coding", rating, rating, at=at, result="x")
    conn.close()


def _routed(repo: Path) -> SessionReport:
    """A session with Sonnet as a developer after local, and Opus to check Sonnet's merges;
    local proven at 5 and Sonnet at 7."""
    _proven(repo, local_m=5, claude_sonnet=7)
    roles = {
        **ROLES,
        "developer": ("local-m", "claude-sonnet"),
        "checkpoint": ("claude-sonnet", "claude-opus"),
    }
    cfg = replace(_config(repo), roles=roles)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None
    return report


def _difficulty(repo: Path, task_id: str, difficulty: int) -> None:
    path = write_task(repo / ".softfield" / "tasks" / "ready", task_id)
    text = path.read_text().replace("milestone: 1\n", f"milestone: 1\ndifficulty: {difficulty}\n")
    path.write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"add {task_id}")


def test_a_cloud_developers_refusal_reruns_the_same_attempt_on_local(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 14 item 10: a refusal doesn't count; local never refuses, so work never stops."""
    _readings_at(repo, 0.20)  # under Thursday's pace line of 38%: Sonnet first
    _add_task(repo, "m1-01-thing")
    resets = THURSDAY + timedelta(hours=3)
    kinds: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        kinds.append(job.kind)
        raise UsageLimited(resets, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(_implement)
    [task] = _routed(repo).tasks
    assert kinds == ["developer"]
    assert fake_model.models == ["lmstudio/m"]
    assert (task.result, task.attempts, task.gate_failures) == ("done", 1, [])
    refused, passed = _rows(repo, "jobs")
    assert (refused["agent"], refused["outcome"], refused["note"]) == (
        "claude-sonnet",
        "failed",
        "refused",
    )
    assert (passed["agent"], passed["outcome"]) == ("local-m", "passed")
    # Each row says why its agent was chosen.
    assert refused["routing_reason"] == (
        "claude-sonnet (rated 7) covers difficulty ?, the best permitted:"
        " claude-sonnet: week 20% used, under its pace line of 38%"
    )
    assert passed["routing_reason"] == "local-m, the floor: claude-sonnet refused this attempt"
    [event] = [e for e in _rows(repo, "usage_events") if e["kind"] == "refusal"]
    assert (event["agent"], event["resets_at"]) == ("claude-sonnet", resets.isoformat())
    assert "Agent: local-model" in git(repo, "log", "-1", "--format=%B", task.commit)


def test_local_takes_the_ticket_when_claudes_pace_is_spent(repo, fake_model, fake_clock):
    _readings_at(repo, 0.41)
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    [task] = _routed(repo).tasks
    assert task.result == "done"
    [job] = _rows(repo, "jobs")
    assert (job["agent"], job["routing_reason"]) == (
        "local-m",
        "local-m, the floor: claude-sonnet: week 41% used, over its pace line of 38%",
    )


def test_a_failed_attempt_steps_up_to_sonnet_which_builds_on_the_branch(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 15 item 7: local (5) fails; Sonnet (7) is 2 points above it and permitted."""
    _readings_at(repo, 0.20)
    _difficulty(repo, "m1-01-thing", 8)  # past every rating: local first
    kinds: list[str] = []
    monkeypatch.setattr(claude, "run_claude", _claude_developer(kinds))
    fake_model.append(_stray)
    [task] = _routed(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["protected-paths"])
    assert kinds == ["developer sonnet"]
    first, second = _rows(repo, "jobs")
    assert (first["agent"], first["routing_reason"]) == (
        "local-m",
        "local-m, the floor: no cloud agent rated 8 or more",
    )
    assert (second["agent"], second["outcome"], second["cost_usd"]) == (
        "claude-sonnet",
        "passed",
        0.4,
    )
    assert second["routing_reason"] == (
        "step up from local-m (rated 5) to claude-sonnet (rated 7):"
        " claude-sonnet: week 20% used, under its pace line of 38%"
    )
    [ticket] = _rows(repo, "tickets")
    assert ticket["merged_by"] == "claude-sonnet"
    message = git(repo, "log", "-1", "--format=%B", task.commit)
    assert "Agent: claude-sonnet" in message and "Model: sonnet" in message


def test_a_developer_ticket_touching_protected_paths_is_the_leads(
    repo, fake_model, fake_lead, monkeypatch
):
    """ADR 14 item 11: protected work never routes to a developer."""
    path = write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-secret")
    path.write_text(path.read_text().replace("coucou/thing.py\n", "coucou/secret.py\n", 1))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "add m1-01-secret")
    script, jobs = fake_lead
    script.append(lambda job, repo_: _lead_writes(repo_, "secret"))
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert [job.kind for job in jobs] == ["lead-ticket"]
    assert fake_model.models == []
    assert "m1-01-secret touches protected paths: the lead does it." in report.notes


# --- room to spare (ADR 66) ------------------------------------------------------------------


def _room_at(repo: Path, clock: list[datetime], week: float = 0.11) -> None:
    """The clock at a pace line of 47%, Claude's week at ``week`` and its 5-hour window at 59%.
    The latest reading counts, so a second call moves the week on."""
    if clock[0] < LINE_47:
        clock[0] = LINE_47
    conn = metrics.open_db(_config(repo).metrics_db)
    soon = LINE_47 + timedelta(hours=2)
    for window, value, resets in (("five_hour", 0.59, soon), ("seven_day", week, MONDAY)):
        metrics.add_usage_event(
            conn,
            "claude-sonnet",
            clock[0].isoformat(),
            "reading",
            window=window,
            value=value,
            resets_at=resets.isoformat(),
        )
    conn.close()


def _sonnet_steps(monkeypatch, *steps: Callable[[Path, str], object]) -> list[tuple[str, str]]:
    """Headless Claude running ``steps`` in turn; returns each call's kind and model."""
    left, calls = list(steps), []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((job.kind, job.model))
        left.pop(0)(repo_, job.prompt)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return calls


def _who(repo: Path) -> list[tuple[object, object]]:
    return [(j["role"], j["agent"]) for j in _rows(repo, "jobs")]


def test_with_room_sonnet_takes_a_first_attempt_with_a_lead_ticket_ready(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 66 item 2: the recorded role stays the developer's, and the reason says why."""
    _room_at(repo, fake_clock)
    _add_task(repo, "m1-01-thing")
    _lead_task(repo, "m1-02-lead")
    calls = _sonnet_steps(monkeypatch, _implement)
    [task] = _run_last_try(repo).tasks
    assert (task.id, task.result, task.attempts) == ("m1-01-thing", "done", 1)
    assert calls == [("developer", "sonnet")] and fake_model.models == []
    [job] = _rows(repo, "jobs")
    assert (job["role"], job["agent"]) == ("developer", "claude-sonnet")
    reason = str(job["routing_reason"])
    assert "Claude has room" in reason and "36 points under today's pace" in reason
    assert "direction" not in reason


def test_14_points_under_the_line_qwen_takes_the_attempt_as_before(
    repo, fake_model, fake_clock, monkeypatch
):
    _room_at(repo, fake_clock, week=0.33)
    _add_task(repo, "m1-01-thing")
    calls = _sonnet_steps(monkeypatch)
    fake_model.append(_implement)
    [task] = _run_last_try(repo).tasks
    assert task.result == "done" and calls == []
    [job] = _rows(repo, "jobs")
    assert (job["agent"], job["routing_reason"]) == (
        "local-m",
        "local-m, the floor: no cloud agent listed",
    )


def test_attempt_2_goes_to_sonnet_once_there_is_room_though_qwen_failed_the_first(
    repo, fake_model, fake_clock, monkeypatch
):
    """The runner asks before each attempt (ADR 66 item 4)."""
    _room_at(repo, fake_clock, week=0.40)
    _add_task(repo, "m1-01-thing")

    def stray_then_room(repo_: Path, prompt: str) -> None:
        _stray(repo_, prompt)
        fake_clock[0] += timedelta(minutes=30)
        _room_at(repo_, fake_clock)

    fake_model.append(stray_then_room)
    _sonnet_steps(monkeypatch, _undo_and_implement)
    [task] = _run_last_try(repo).tasks
    assert (task.result, task.attempts) == ("done", 2)
    assert _who(repo) == [("developer", "local-m"), ("developer", "claude-sonnet")]


@pytest.mark.parametrize(
    ("directed", "third"),
    [(True, ("last-attempt", "claude-sonnet")), (False, ("developer", "local-m"))],
)
def test_with_room_attempt_3_is_routed_as_before(
    repo, fake_model, fake_clock, monkeypatch, directed, third
):
    """Sonnet fails twice: the last attempt is queued in the direction's place, or after
    mechanical failures alone it is the developer's."""
    _room_at(repo, fake_clock)
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(developer_job, "needs_direction", lambda failures, timeouts: directed)
    _sonnet_steps(monkeypatch, _stray, _stray, _undo_and_implement)
    fake_model.append(_undo_and_implement)
    [task] = _run_last_try(repo).tasks
    assert (task.result, task.attempts) == ("done", 3)
    assert _who(repo) == [("developer", "claude-sonnet")] * 2 + [third]
    reasons = [str(j["routing_reason"]) for j in _rows(repo, "jobs")]
    assert "Claude has room" in reasons[1] and "Claude has room" not in reasons[2]


def test_with_room_an_attempt_sonnets_limit_refuses_is_qwens(
    repo, fake_model, fake_clock, monkeypatch
):
    _room_at(repo, fake_clock)
    _add_task(repo, "m1-01-thing")

    def refuse(repo_: Path, prompt: str) -> None:
        raise UsageLimited(LINE_47 + timedelta(hours=2))

    _sonnet_steps(monkeypatch, refuse)
    fake_model.append(_implement)
    [task] = _run_last_try(repo).tasks
    assert (task.result, task.attempts) == ("done", 1)
    assert _who(repo) == [("developer", "claude-sonnet"), ("developer", "local-m")]
    assert [j["note"] for j in _rows(repo, "jobs")] == ["refused", None]
    assert _state(repo).parked == {}


def test_with_only_sonnet_listed_for_the_last_attempt_a_refused_one_is_still_the_developers(
    repo, fake_model, fake_clock, monkeypatch
):
    """An unsure refusal rests no window for certain: the room may stand, with no agent left."""
    _room_at(repo, fake_clock)
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(waits, "claude_room", lambda *a: waits.Room(0.36, "36 points"))

    def refuse(repo_: Path, prompt: str) -> None:
        raise UsageLimited(LINE_47 + timedelta(hours=2))

    _sonnet_steps(monkeypatch, refuse)
    fake_model.append(_implement)
    cfg = replace(_config(repo), roles={**ROLES, "last-attempt": ("claude-sonnet",)})
    report = loop.run_session(cfg, once=True, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["done"]
    assert _who(repo) == [("developer", "claude-sonnet"), ("developer", "local-m")]


# --- support jobs are queued before they run (ADR 22 item 1, f8-03) --------------------------


def test_a_direction_queued_before_adr_58_runs_as_the_last_attempt(repo, fake_model, monkeypatch):
    """F294 D1: a `direction` row and its needs, from before the change, are read as the
    ticket's last attempt: no direction runs, Sonnet takes attempt 3."""
    _add_task(repo, "m1-01-thing")
    logs = _config(repo).runs_dir / "earlier" / "m1-01-thing"
    logs.mkdir(parents=True)
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    reason = "m1-01-thing failed: tests, then tests"
    metrics.queue_job(conn, project, "direction", "m1-01-thing", reason, THURSDAY.isoformat())
    conn.close()
    state_path = _config(repo).runs_dir / "state.json"
    state = load_state(state_path)
    state.queued["direction:m1-01-thing"] = {
        "logs": logs.relative_to(repo).as_posix(),
        "gate": "tests",
        "output": "1 failed",
        "gate_failures": ["tests", "tests"],
        "timeouts": [False, False],
        "reset": "",
    }
    save_state(state, state_path)
    calls: list[tuple[str, str, str]] = []

    def implement(job, repo_, timeout, log_path, now, resume=None):
        calls.append((job.kind, job.model, job.prompt))
        _implement(repo_, job.prompt)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", implement)
    [task] = _run_last_try(repo).tasks
    assert (task.result, task.attempts) == ("done", 3)
    [(kind, model, prompt)] = calls
    assert (kind, model) == ("last-attempt", "sonnet") and "1 failed" in prompt
    [row] = _queue(repo)
    assert (row["kind"], row["done"] is not None) == ("direction", True)
    assert _state(repo).queued == {}


# --- a project whose main branch isn't called main (F121 D1) --------------------------------


def test_a_project_on_master_has_its_tickets_developed_on_it(on_master, fake_model):
    """Branched from master, caught up with it, gated on its diff from it, merged into it."""
    repo = on_master
    _add_task(repo, "m1-01-thing")
    bases: list[str] = []

    def stray(repo_, prompt):
        bases.append(git(repo_, "merge-base", "HEAD", "master"))
        assert git(repo_, "branch", "--show-current").strip() == "task/m1-01-thing"
        _stray(repo_, prompt)

    def fix(repo_, prompt):
        assert "coucou/secret.py" in prompt  # the gate read the diff from master
        _undo_and_implement(repo_, prompt)

    fake_model.extend([stray, fix])
    before = git(repo, "rev-parse", "master")
    report = _run(repo, once=True)
    [task] = report.tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["protected-paths"])
    assert bases == [before]
    assert git(repo, "show", "master:coucou/thing.py").endswith("return 42\n")
    assert git(repo, "merge-base", "--is-ancestor", task.commit, "master") == ""
    _back_on_master(repo)


# --- a guide per language (F121 D7) ------------------------------------------------------


def test_claude_as_developer_reads_the_projects_language_guide(
    repo, fake_model, fake_clock, monkeypatch
):
    """With Claude alone it is the only developer there is."""
    monkeypatch.setattr("runner.config.HOME", Path(prompts.__file__).parents[1])
    _claude_at(repo, 0.20)
    _add_task(repo, "m1-01-thing")
    seen: list[str] = []
    developing = _claude_developer([])

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if job.kind == "developer":
            seen.append(job.system)
        return developing(job, repo_, timeout, log_path, now, resume)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _alone(repo)
    assert GUIDE.read_text(encoding="utf-8").strip() in seen[0]
