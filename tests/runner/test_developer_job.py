"""A developer ticket's job (`runner/developer_job.py`): its log folders, its prompts, when it
earns a direction and how check-all runs. The tests that run a ticket end to end drive
`work_queue`, and stay in `tests/runner/test_loop.py` (F290 D6)."""

import json
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from runner import (
    checks,
    claude,
    claude_job,
    developer_job,
    local_model,
    loop,
    procs,
    prompts,
    session,
    waits,
)
from runner.agents import JobResult
from runner.claude import LoginExpired, UsageLimited
from runner.config import Checks
from runner.gates import GateResult
from runner.local_model import (
    STOP_LOST,
    STOP_NO_EDIT,
    STOP_REPEATING,
    OpencodeRun,
    StreamFacts,
    TokenTotals,
)
from runner.report import SessionReport
from runner.state import save_state
from runner.tasks import parse_task
from tests.runner.conftest import git, write_task
from tests.runner.test_loop import (  # noqa: F401 - fake_model is a fixture
    _activity,
    _add_task,
    _claude_alone,
    _config,
    _implement,
    _implement_other,
    _real_turn,
    _rows,
    _run,
    _run_last_try,
    _sonnet_finishes,
    _state,
    _stray,
    _undo_and_implement,
    fake_model,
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
    s = session.open_session(_config(repo))
    assert developer_job._last_attempt_hold(s) is None  # `[roles] last-attempt`: local only
    s.cfg = replace(s.cfg, roles={**s.cfg.roles, "last-attempt": ("claude-sonnet", "local-m")})
    parked = developer_job._last_attempt_hold(s)
    assert parked is not None and parked.resets_at == until
    monkeypatch.setattr(developer_job, "claude_hold", lambda s, at: None)
    assert developer_job._last_attempt_hold(s) is None
    session.close_session(s)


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
    fake_model,  # noqa: F811 - the fixture imported above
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
    fake_model,  # noqa: F811 - the fixture imported above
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
    fake_model,  # noqa: F811 - the fixture imported above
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
    fake_model,  # noqa: F811 - the fixture imported above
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
    s = session.open_session(_claude_alone(repo))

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
    session.close_session(s)


def test_an_expired_login_hands_the_last_attempt_to_the_local_model(
    repo,
    fake_model,  # noqa: F811 - the fixture imported above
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
    s = session.open_session(cfg)
    loop.work_queue(s, reviews=True, wait=False)
    assert [(t.result, t.attempts) for t in s.report.tasks] == [("done", 3)]
    assert [kind for kind, _, _ in calls] == ["last-attempt"]
    # a refused attempt's rerun on another agent takes the next number, as ever
    assert [job["attempt"] for job in _rows(repo, "jobs")] == [1, 2, 3, 4]
    session.close_session(s)


def test_an_error_that_only_looks_like_a_limit_is_judged_as_an_attempt(
    repo,
    fake_model,  # noqa: F811 - the fixture imported above
    fake_clock,
    monkeypatch,
):
    """As `call_claude` does, an unsure limit is not waited for forever."""
    _add_task(repo, "m1-01-thing")
    _sonnet(monkeypatch, UsageLimited(None, certain=False), _implement)
    [task] = _run_alone(repo).tasks
    assert (task.result, task.attempts, task.gate_failures) == ("done", 2, ["no-changes"])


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


def test_a_skipped_attempt_lets_the_next_ticket_go_then_keeps_its_number(
    repo,
    fake_model,  # noqa: F811 - the fixture imported above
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
    assert (skipped["outcome"], skipped["note"]) == ("failed", session.SKIPPED_BY_YOU)
    assert (other_job["outcome"], again["outcome"]) == ("passed", "passed")
    assert any(session.SKIPPED_BY_YOU in note for note in report.notes)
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
    s = session.open_session(_config(repo))
    session.settle_skip(s, skippable=True)
    task = parse_task(repo / ".softfield/tasks/ready/m1-01-thing.md", 150)
    with pytest.raises(procs.Skipped):
        developer_job.run_task(s, task)
    session.put_away_skipped(s)
    s.state.skipped = None
    save_state(s.state, s.state_path)
    session._finish_run(s, "done")
    assert _state(repo).skipped_sessions["m1-01-thing"]["session_id"] == "ses_1"
    return calls


def test_a_stopped_attempt_goes_on_in_its_conversation_after_a_restart(
    repo,
    fake_model,  # noqa: F811 - the fixture imported above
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
    fake_model,  # noqa: F811 - the fixture imported above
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
    fake_model,  # noqa: F811 - the fixture imported above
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
    fake_model,  # noqa: F811 - the fixture imported above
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
    fake_model,  # noqa: F811 - the fixture imported above
    monkeypatch,
):
    calls = _stopped_ticket(repo, monkeypatch, _stray, _undo_and_implement)
    [task] = _run(repo).tasks
    assert (task.result, task.attempts) == ("done", 2)
    assert [resumed for resumed, _ in calls] == [None, "ses_1", None]
    assert WHOLE in calls[2][1] and "protected-paths" in calls[2][1]


def test_in_softfield_runs_round_the_next_ticket_goes_after_a_skip(
    repo,
    fake_model,  # noqa: F811 - the fixture imported above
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
    s = session.open_session(_config(repo))
    assert loop.project_round([s], _real_turn) == (False, True)
    assert loop.project_round([s], _real_turn) == (False, True)
    assert ran == ["m1-01-thing", "m1-02-other"]
    assert s.state.skipped is None
    session.close_session(s)


def test_a_skipped_last_attempt_goes_on_as_the_last_attempt(
    repo,
    fake_model,  # noqa: F811 - the fixture imported above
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
    fake_model,  # noqa: F811 - the fixture imported above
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
