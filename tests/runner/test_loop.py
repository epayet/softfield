"""The whole task loop on a real temporary git repo, with the model and command gates faked."""

import argparse
import json
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import urllib.error
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from email.message import Message
from http.client import BadStatusLine, RemoteDisconnected
from pathlib import Path
from typing import Any

import pytest

from runner import (
    checks,
    claude,
    cli,
    config,
    developer_job,
    dispatch,
    gates,
    local_model,
    loop,
    metrics,
    planner,
    planner_job,
    procs,
    prompts,
    review_job,
    router,
    session,
    waits,
)
from runner.agents import Agent, JobResult, JobSpec, Reading, Refusal
from runner.claude import ClaudeJob, LoginExpired, TransientError, UsageLimited
from runner.config import Config
from runner.gates import GateResult
from runner.gitops import Git
from runner.local_model import STOP_LOST, STOP_REPEATING, OpencodeRun, StreamFacts, TokenTotals
from runner.procs import Skipped
from runner.report import SessionReport, TaskRecord
from runner.state import State, load_state, save_state
from runner.tasks import load_dir, milestone_order, parse_task
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_requests import _new_project, _projects_root, clashing_plan


def _config(repo: Path) -> Config:
    return Config(
        repo=repo,
        max_attempts=3,
        directions_per_task=1,
        escalations_per_task=2,
        checkpoint_every=2,
        review_rounds=3,
        default_max_diff=150,
        warmup_timeout=1,
        opencode_timeout=1,
        claude_timeout=1,
        gate_timeout=60,
        lm_base_url="http://x",
        lm_model="m",
        backoff_min=1,
        backoff_max=2,
        narrative=False,
        metrics_db=repo / "var" / "factory-metrics.sqlite",  # never the real one
        agents={a.id: a for a in AGENTS},
        roles=ROLES,
    )


AGENTS = (
    Agent("local-m", "opencode", "lmstudio/m", 5),
    Agent("claude-opus", "claude", "opus", 9),
    Agent("claude-sonnet", "claude", "sonnet", 7),
)
LOOK = "Bash(softfield look:*)"  # ADR 28: the planner's and the review's, nobody else's
ROLES = {
    "developer": ("local-m",),
    "last-attempt": ("local-m",),
    "checkpoint": ("claude-sonnet",),
    **{
        role: ("claude-opus",)
        for role in ("direction", "escalation", "lead-ticket", "review", "narrative", "planner")
    },
}


def _claude_alone(repo: Path) -> Config:
    """A machine with Claude and no local model (F204 D4): Sonnet is the only developer."""
    cfg = _config(repo)
    sonnet = ("claude-sonnet",)
    return replace(
        cfg,
        lm_base_url="",
        lm_model="",
        agents={a.id: a for a in AGENTS if a.id != "local-m"},
        roles={
            **ROLES,
            "developer": sonnet,
            "last-attempt": sonnet,
            "checkpoint": ("claude-opus",),
        },
    )


REAL_FRESH_READING = waits.fresh_reading  # conftest's `_no_probe` stubs it for every test


class Script(list[Callable[[Path, str], object]]):
    """The scripted runs, in order, and the model each call asked for."""

    def __init__(self) -> None:
        super().__init__()
        self.models: list[str] = []


REAL_RUN_OPENCODE = local_model.run_opencode


@pytest.fixture
def fake_model(monkeypatch):
    """Scripted 'model': each call runs the next function against the repo."""
    script = Script()

    def run_opencode(repo, model, title, prompt, timeout, log_path, **live):
        script.models.append(model)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(prompt)
        run = script.pop(0)(repo, prompt)
        if isinstance(run, OpencodeRun):
            return run
        return OpencodeRun(exit_code=0, duration_s=1.0, tokens=TokenTotals(1000, 50, 10, 2))

    monkeypatch.setattr(local_model, "run_opencode", run_opencode)
    monkeypatch.setattr(developer_job, "warmup", lambda *a: 0.1)
    monkeypatch.setattr(developer_job, "loaded_context_length", lambda *a: None)
    file_gates = tuple(
        g
        for g in gates.GATES
        if g.__name__
        in {
            "gate_protected",
            "gate_no_new_skips",
            "gate_dependencies",
            "gate_diff_size",
            "gate_layout",
        }
    )
    monkeypatch.setattr(gates, "GATES", file_gates)
    return script


def _run(repo: Path, once: bool = False) -> SessionReport:
    report = loop.run_session(_config(repo), once=once, dry_run=False, escalate=False)
    assert report is not None
    return report


def _implement(repo: Path, prompt: str) -> None:
    (repo / "coucou" / "thing.py").write_text("def thing() -> int:\n    return 42\n")


def _add_task(repo: Path, task_id: str, deps: str = "[]") -> None:
    write_task(repo / ".softfield" / "tasks" / "ready", task_id, deps)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"add {task_id}")


def test_task_merges_on_first_attempt(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    done = repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md"
    assert "result: done" in done.read_text()
    assert "task/m1-01-thing" not in git(repo, "branch")
    assert list((repo / ".softfield" / "sessions").glob("*.md"))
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
    # the runner's bookkeeping: the owner's, with no co-author
    report_commit = git(repo, "log", "-1", "--format=%an%n%B")
    assert report_commit.startswith("Test\nrunner: session")
    assert "Co-Authored-By" not in report_commit
    # The session report is a summary (f1-06); the commits are on the run's dashboard page.
    session = next((repo / ".softfield" / "sessions").glob("*.md")).read_text()
    assert "`m1-01-thing`" in session and "/runs/" in session
    body = git(repo, "log", "-1", "--format=%B", merge)
    assert body.startswith("M1: thing\n\nMake the thing work.\n\n1 attempt; model ")  # F312 D2
    assert "Changed:" not in body and "Defined by:" not in body
    assert "Spec: .softfield/tasks/done/m1-01-thing.md" in body
    [found] = Git(repo).local_model_commits(f"{merge}~1")  # `softfield commits` reads trailers
    assert (found.sha, found.task, found.attempts) == (merge, "m1-01-thing", "1")
    _closed_by(repo, "m1-01-thing", merge, "ready")


def _closed_by(repo: Path, task_id: str, merge: str, folder: str) -> None:
    """F453 D1: the merge itself moved the ticket to done/ with its footer, in one commit."""
    done = f".softfield/tasks/done/{task_id}.md"
    assert git(repo, "log", "--format=%H", "main", "--", done).split() == [merge]
    assert "# --- runner ---" in git(repo, "show", f"{merge}:{done}")
    was = f".softfield/tasks/{folder}/{task_id}.md"
    assert git(repo, "ls-tree", "--name-only", merge, "--", was) == ""
    assert git(repo, "log", "--format=%s", "--grep=^runner: .* done, ") == ""
    assert git(repo, "status", "--porcelain") == ""


def test_a_named_milestones_queue_takes_tickets_written_with_either_key(repo, monkeypatch):
    """ADR 16 item 6: frontmatter may give `f3` or `f3-factory-line`. With no doc to resolve
    `f3`, the command's full key (from the other ticket) still runs both (f2 review)."""
    for task_id, key in (("f3-01-a", "f3-factory-line"), ("f3-02-b", "f3")):
        path = write_task(repo / ".softfield" / "tasks" / "ready", task_id)
        path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {key}\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    ran: list[str] = []

    def run_task(s, task):
        ran.append(task.id)
        task.path.rename(repo / ".softfield" / "tasks" / "done" / task.path.name)
        return TaskRecord(id=task.id, milestone=task.milestone, result="done")

    monkeypatch.setattr(loop, "run_task", run_task)
    s = session.open_session(_config(repo), None)
    assert loop.work_queue(s, milestone="f3-factory-line") is False
    assert ran == ["f3-01-a", "f3-02-b"]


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


_LONG = "".join(f"X{n} = {n}\n" for n in range(25))
_HIDDEN = "def thing() -> int:\n    import coucou\n\n    return 42 if coucou else 0\n"
_STRUCTURE = [
    pytest.param(
        "max_lines = 20",
        _LONG,
        "size",
        "coucou/thing.py: 25 lines, over the limit of 20; it needs a planned split",
        id="size",
    ),
    pytest.param(
        "imports_at_top = true",
        _HIDDEN,
        "imports",
        "coucou/thing.py:2: imports coucou inside a function (1 here, 0 allowed);"
        " it needs a planned move of the shared code",
        id="imports",
    ),
]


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
    text = next((repo / ".softfield" / "sessions").glob("*.md")).read_text()
    assert "edited existing tests (review these): tests/unit/test_thing.py" in text


def test_dry_run_shows_preflight_problems(repo, capsys):
    _add_task(repo, "m1-01-thing")
    task = repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
    task.write_text(
        task.read_text().replace(
            "### Pattern to follow\n`coucou/thing.py`", "### Pattern to follow\n`render.js`"
        )
    )
    git(repo, "commit", "-qam", "bare name")
    assert loop.run_session(_config(repo), once=False, dry_run=True, escalate=False) is None
    out = capsys.readouterr().out
    assert "-> m1-01-thing: runnable" in out
    assert "pre-flight: referenced path does not exist: render.js" in out


def test_dry_run_works_on_a_dirty_branch_and_creates_nothing(repo, capsys):
    """f1-33: the replans run `--dry-run` on their own branch, mid-edit."""
    _add_task(repo, "m1-01-thing")
    git(repo, "checkout", "-q", "-b", "task/m1-00-replan")
    (repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").write_text(
        (repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").read_text() + "\nEdited.\n"
    )
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-02-new", "[m1-01-thing]")  # untracked
    cfg = _config(repo)
    assert loop.run_session(cfg, once=False, dry_run=True, escalate=False) is None
    out = capsys.readouterr().out
    assert "-> m1-01-thing: runnable" in out
    assert "m1-02-new: waiting on m1-01-thing" in out
    assert not cfg.runs_dir.exists()
    assert not cfg.metrics_db.exists()


def test_dry_run_never_lists_a_ticket_set_aside_for_later(repo, capsys):
    """ADR 17 item 3: .softfield/tasks/later/ waits aside."""
    _add_task(repo, "m1-01-thing")
    write_task(repo / ".softfield" / "tasks" / "later", "m1-02-aside")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "aside")
    assert loop.run_session(_config(repo), once=False, dry_run=True, escalate=False) is None
    out = capsys.readouterr().out
    assert "m1-01-thing" in out
    assert "m1-02-aside" not in out


def _milestone_doc(repo: Path, key: str, header: str) -> None:
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / f"{key}.md").write_text(
        f"# Milestone {key.upper()}: a theme\n\n{header}\n\n## Outcome\n"
    )


def _waiting_milestones(repo: Path) -> None:
    """m2 waits for m1's sign-off (ADR 17 item 4); m3 waits for nothing."""
    _milestone_doc(repo, "m1-first", "> **Status: planned** (2026-10-02).")
    _milestone_doc(
        repo, "m2", "> **Status: planned** (2026-10-02).\n> **After:** m1-first signed off"
    )
    _milestone_doc(repo, "m3", "> **Status: planned** (2026-10-02).")
    for task_id in ("m2-01-held", "m3-01-free"):
        path = write_task(repo / ".softfield" / "tasks" / "ready", task_id)
        path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {task_id[1]}\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "milestones")


def _dry_run(repo: Path, capsys) -> str:
    assert loop.run_session(_config(repo), once=False, dry_run=True, escalate=False) is None
    out: str = capsys.readouterr().out
    return out


def test_dry_run_names_a_milestone_waiting_for_a_sign_off(repo, capsys):
    _waiting_milestones(repo)
    out = _dry_run(repo, capsys)
    assert "   m2-01-held: waits for m1-first's sign-off" in out
    assert "-> m3-01-free: runnable" in out


def test_dry_run_picks_by_the_lists_place_and_prints_each(repo, capsys):
    """F222 D7: m3's card, first on the queue's list, goes before m1's ticket (not on it), and
    the dry run says each one's place, not a number."""
    _milestone_doc(repo, "m3", "> **State:** ready")
    (repo / ".softfield" / "order.txt").write_text("m3\n")
    _add_task(repo, "m1-01-thing")
    path = write_task(repo / ".softfield" / "tasks" / "ready", "m3-01-first")
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: 3\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    out = _dry_run(repo, capsys)
    assert "-> m3-01-first: runnable, place 1" in out
    assert "   m1-01-thing: runnable, place 2" in out
    assert "priority" not in out
    assert out.index("m3-01-first") < out.index("m1-01-thing")
    assert "next: m3-01-first" in out


_PLACES: dict[Path, dict[str, int]] = {}  # each test repo's cards and where `_placed` put them


def _placed(repo: Path, key: str, place: int) -> None:
    """``key``'s card at ``place`` on the board: the queue's list rewritten with every card
    placed so far, lower first, ties by card number (ADR 45: the list is the only order)."""
    places = _PLACES.setdefault(repo, {})
    places[key] = place
    line = sorted(places, key=lambda k: (places[k], milestone_order(k)))
    (repo / ".softfield" / "order.txt").write_text("".join(f"{k}\n" for k in line))


def _on_card(repo: Path, task_id: str, place: int, deps: str = "[]", agent: str = "") -> None:
    """A ticket of the card ``task_id`` names, that card at ``place`` on the board."""
    key = task_id.split("-")[0]
    _milestone_doc(repo, key, "> **State:** ready")
    _placed(repo, key, place)
    path = write_task(repo / ".softfield" / "tasks" / "ready", task_id, deps)
    extra = f"agent: {agent}\n" if agent else ""
    path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {key}\n{extra}"))


def test_dry_run_runs_what_a_higher_ticket_waits_for_in_its_place_and_says_so(repo, capsys):
    """F173 D6, D7: f15-06 (at 4) waits for f63-01 (at 14), so f63-01 goes before F132 (at 5)."""
    _on_card(repo, "f15-06-card-actions", 4, deps="[f63-01-desk-order]")
    _on_card(repo, "f63-01-desk-order", 14)
    _on_card(repo, "f132-01-one", 5)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    out = _dry_run(repo, capsys)
    assert "-> f63-01-desk-order: runnable, early for f15-06-card-actions, developer ticket" in out
    assert "   f132-01-one: runnable, place 2, developer ticket" in out
    assert out.index("f63-01-desk-order:") < out.index("f132-01-one:")
    assert "next: f63-01-desk-order" in out


def test_a_developer_ticket_a_lead_ticket_waits_for_is_pulled_in_the_developer_pick(
    repo, fake_clock
):
    """F173 D6: with the lead's held, `_next_task` picks among the developers' tickets alone, with
    the pulls of the whole ready list: f9-01 is pulled to f2-01's place, before f5-01."""
    _readings_at(repo, 0.79)
    _on_card(repo, "f1-01-first", 1, agent="lead")
    _on_card(repo, "f2-01-waits", 2, deps="[f9-01-pulled]", agent="lead")
    _on_card(repo, "f9-01-pulled", 9)
    _on_card(repo, "f5-01-other", 5)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    s = session.open_session(_config(repo))
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 150)
    task = loop._next_task(s, ready, set(), set())
    assert task is not None and task.id == "f9-01-pulled"
    session.close_session(s)


def _claude_limited(monkeypatch, limited: bool) -> None:
    """A job is parked for a Claude limit, its reset ahead."""
    if limited:

        def ahead(s: session.Session, at: datetime) -> dispatch.Windows:
            return dispatch.Windows(limited_until=at + timedelta(hours=1))

        monkeypatch.setattr(waits, "_windows_now", ahead)


def _regate_session(repo: Path, monkeypatch, *, limited: bool = False, **tickets: str):
    """A session with f9-01 (a developer's) waiting only for its gates, f1-01 (better place) and
    f2-01 (lead) ready too. ``tickets`` overrides f9-01's ``deps``."""
    _on_card(repo, "f1-01-first", 1)
    _on_card(repo, "f2-01-lead", 2, agent="lead")
    _on_card(repo, "f9-01-gates", 9, **tickets)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    s = session.open_session(_config(repo), None)
    s.state.regate["f9-01-gates"] = {"attempt": 1, "agent": "local"}
    _claude_limited(monkeypatch, limited)
    return s, load_dir(repo / ".softfield" / "tasks" / "ready", 150)


def test_a_ticket_waiting_only_for_its_gates_is_picked_before_better_tickets(repo, monkeypatch):
    """bug-04: f19-01's finished attempt waited five hours behind five tickets, main moved, and
    its work was thrown away."""
    s, ready = _regate_session(repo, monkeypatch)
    task = loop._next_task(s, ready, set(), set())
    assert task is not None and task.id == "f9-01-gates"
    assert loop._dispatch_ticket(s, task, ready).regate
    other = next(t for t in ready if t.id == "f1-01-first")
    assert not loop._dispatch_ticket(s, other, ready).regate
    session.close_session(s)


def test_a_regate_ticket_is_picked_while_claude_is_limited_or_at_its_reserve(repo, monkeypatch):
    s, ready = _regate_session(repo, monkeypatch, limited=True)
    task = loop._next_task(s, ready, set(), set())
    assert task is not None and task.id == "f9-01-gates"
    session.close_session(s)


def test_a_regate_ticket_that_waits_waits_as_today(repo, monkeypatch):
    s, ready = _regate_session(repo, monkeypatch, deps="[f8-01-missing]")
    task = loop._next_task(s, ready, set(), set())
    assert task is not None and task.id == "f1-01-first"
    s.state.regate["f9-01-gates"] = {"attempt": 1, "agent": "local"}
    task = loop._next_task(s, ready, {"f8-01-missing"}, {"f9-01-gates"})  # paused
    assert task is not None and task.id == "f1-01-first"
    session.close_session(s)


def _fast_lane(repo: Path, key: str, place: int) -> None:
    """The owner put ``key``'s card, at ``place`` on the board, in the fast lane (ADR 35)."""
    _milestone_doc(repo, key, "> **State:** ready · **Fast lane:** yes")
    _placed(repo, key, place)


def _lane_session(repo: Path, monkeypatch, *, limited: bool = False):
    """f1-01 (a developer's, first on the board), f2-01 parked with its reset passed, and the
    lane's f9-01 (lead), which waits for f20-01 (a developer's, last on the board)."""
    _on_card(repo, "f1-01-first", 1)
    _on_card(repo, "f2-01-parked", 2)
    _on_card(repo, "f9-01-lane", 9, deps="[f20-01-dep]", agent="lead")
    _fast_lane(repo, "f9", 9)
    _on_card(repo, "f20-01-dep", 20)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    s = session.open_session(_config(repo), None)
    s.state.parked["f2-01-parked"] = {
        "kind": "limit",
        "branch": "",
        "session_id": "",
        "resets_at": "2026-01-01T00:00:00+00:00",
    }
    _claude_limited(monkeypatch, limited)
    return s, load_dir(repo / ".softfield" / "tasks" / "ready", 150)


def test_the_fast_lane_goes_before_a_due_parked_ticket_and_the_board(repo, monkeypatch):
    """ADR 35 item 2: what the lane waits for first, then the lane's own ticket."""
    s, ready = _lane_session(repo, monkeypatch)
    task = loop._next_task(s, ready, set(), set())
    assert task is not None and task.id == "f20-01-dep"
    rest = [t for t in ready if t.id != "f20-01-dep"]
    task = loop._next_task(s, rest, {"f20-01-dep"}, set())
    assert task is not None and task.id == "f9-01-lane"
    session.close_session(s)


def test_with_claude_limited_the_line_goes_on_while_the_lanes_lead_ticket_waits(repo, monkeypatch):
    """ADR 35 item 5: a real limit holds the lane, and the next job is picked."""
    s, ready = _lane_session(repo, monkeypatch, limited=True)
    del s.state.parked["f2-01-parked"]
    rest = [t for t in ready if t.id != "f20-01-dep"]
    task = loop._next_task(s, rest, {"f20-01-dep"}, set())
    assert task is not None and task.id == "f1-01-first"
    session.close_session(s)


def _review_fix_session(repo: Path, monkeypatch, *, agent: str = ""):
    """`_lane_session`'s tickets, with F30 between two review rounds and its fix f30-05 last on
    the board."""
    s, _ = _lane_session(repo, monkeypatch)
    _on_card(repo, "f30-05-fix", 30, agent=agent)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the review's fix")
    s.state.review_counts["f30"] = [2]
    return s, load_dir(repo / ".softfield" / "tasks" / "ready", 150)


def test_a_reviews_fix_goes_after_the_lane_and_the_due_parks_before_the_board(repo, monkeypatch):
    """F191 D7: the review handed its fix to the main queue; it goes first among tickets but
    the fast lane's and those already begun whose reset has passed."""
    s, ready = _review_fix_session(repo, monkeypatch)
    assert review_job.under_review(s.state) == {"f30"}
    task = loop._next_task(s, ready, set(), set())
    assert task is not None and task.id == "f20-01-dep"  # the lane's
    rest = [t for t in ready if t.id not in {"f20-01-dep", "f9-01-lane"}]
    task = loop._next_task(s, rest, set(), set())
    assert task is not None and task.id == "f2-01-parked"  # begun, its reset passed
    rest = [t for t in rest if t.id != "f2-01-parked"]
    task = loop._next_task(s, rest, set(), set())
    assert task is not None and task.id == "f30-05-fix"  # before f1-01-first, first on the board
    s.state.review_stop["f30"] = "clean"  # a last round's fixes go in the board's order
    task = loop._next_task(s, rest, set(), set())
    assert task is not None and task.id == "f1-01-first"
    session.close_session(s)


def test_a_reviews_lead_fix_is_held_by_the_weeks_pace_line_as_any(repo, monkeypatch):
    s, ready = _review_fix_session(repo, monkeypatch, agent="lead")
    rest = [t for t in ready if t.id in {"f1-01-first", "f30-05-fix"}]
    task = loop._next_task(s, rest, set(), set())
    assert task is not None and task.id == "f30-05-fix"
    monkeypatch.setattr(waits, "_passed_over", lambda *a: "over the week's pace line")
    task = loop._next_task(s, rest, set(), set())
    assert task is not None and task.id == "f1-01-first"
    session.close_session(s)


def test_dry_run_names_a_reviews_fix_next(repo, capsys):
    _on_card(repo, "f1-01-first", 1)
    _on_card(repo, "f30-05-fix", 30)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    state_path = _config(repo).runs_dir / "state.json"
    state = load_state(state_path)
    state.review_counts["f30"] = [2]
    save_state(state, state_path)
    assert "next: f30-05-fix" in _dry_run(repo, capsys)


def test_dry_run_lists_the_fast_lane_first(repo, capsys):
    _on_card(repo, "f1-01-first", 1)
    _on_card(repo, "f9-01-lane", 9)
    _fast_lane(repo, "f9", 9)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    out = _dry_run(repo, capsys)
    assert "-> f9-01-lane: runnable, fast lane, place 2, developer ticket" in out
    assert out.index("f9-01-lane:") < out.index("f1-01-first:")
    assert "next: f9-01-lane" in out


def test_a_signed_off_milestone_releases_the_tickets_waiting_for_it(repo, capsys):
    _waiting_milestones(repo)
    (repo / ".softfield" / "cards" / "m1-first.md").write_text(
        "# Milestone M1: a theme\n\n> **Status: done.** Signed off by the owner on 2026-10-03.\n"
    )
    out = _dry_run(repo, capsys)
    assert "-> m2-01-held: runnable" in out


def test_the_done_tag_releases_them_too(repo, capsys):
    _waiting_milestones(repo)
    git(repo, "tag", "m1-first-done")
    assert "-> m2-01-held: runnable" in _dry_run(repo, capsys)


def test_the_queue_goes_on_with_other_milestones_while_one_waits(repo, monkeypatch):
    _waiting_milestones(repo)
    ran: list[str] = []

    def run_task(s, task):
        ran.append(task.id)
        task.path.rename(repo / ".softfield" / "tasks" / "done" / task.path.name)
        return TaskRecord(id=task.id, milestone=task.milestone, result="done")

    monkeypatch.setattr(loop, "run_task", run_task)
    s = session.open_session(_config(repo), None)
    assert loop.work_queue(s) is False
    assert ran == ["m3-01-free"]
    assert "Waiting: m2-01-held waits for m1-first's sign-off" in s.report.notes


def test_a_ready_ticket_that_does_not_parse_is_set_aside_and_the_queue_goes_on(repo, monkeypatch):
    """F6's review wrote a ticket whose `tests:` didn't parse: every read of ready/ raised and
    the run died at each start (2026-10-22). Now `tests: []` parses (ADR 61), so `tests:` is
    left out here."""
    tasks = repo / ".softfield" / "tasks"
    write_task(tasks / "ready", "m1-01-good")
    broken = write_task(tasks / "ready", "m1-02-broken")
    broken.write_text(re.sub(r"tests:\n(  - .*\n)+", "", broken.read_text()))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))
    s = session.open_session(_config(repo), None)
    assert loop.work_queue(s) is False
    assert ran == ["m1-01-good"]
    assert (tasks / "later" / "m1-02-broken.md").is_file()
    assert any("Set aside m1-02-broken" in note and "'tests'" in note for note in s.report.notes)
    assert git(repo, "status", "--porcelain") == ""  # the move is committed


def _two_milestones(repo: Path) -> None:
    """F9's last ticket is ready, F10 has one too (f4-20)."""
    for folder, task_id in (
        ("done", "f9-01-first"),
        ("ready", "f9-02-last"),
        ("ready", "f10-01-next"),
    ):
        path = write_task(repo / ".softfield" / "tasks" / folder, task_id)
        key = task_id.split("-")[0]
        path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {key}\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")


def _merge_any(repo: Path, ran: list[str]) -> Callable[[session.Session, object], TaskRecord]:
    def run_task(s, task):
        ran.append(task.id)
        git(
            repo,
            "mv",
            f".softfield/tasks/ready/{task.path.name}",
            f".softfield/tasks/done/{task.path.name}",
        )
        git(repo, "commit", "-q", "-m", f"{task.id} done")
        return TaskRecord(id=task.id, milestone=task.milestone, result="done")

    return run_task


def test_the_queue_stops_for_a_milestone_whose_tickets_are_all_done(repo, monkeypatch):
    """f4-20: `runner run` never started a review; F4 would have ended with none."""
    _two_milestones(repo)
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))
    s = session.open_session(_config(repo))
    assert loop.work_queue(s, reviews=True) is False
    assert ran == ["f9-02-last"]
    assert s.report.review == "f9"
    session.close_session(s)
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        status = conn.execute("SELECT status FROM milestones WHERE key = 'f9'").fetchone()[0]
    finally:
        conn.close()
    assert status == metrics.REVIEW_DUE  # the line's queue shows it (f4-20)


def test_a_milestone_queue_starts_no_review_of_its_own(repo, monkeypatch):
    _two_milestones(repo)
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))
    s = session.open_session(_config(repo), None)
    assert loop.work_queue(s) is False
    assert ran == ["f9-02-last", "f10-01-next"]
    assert s.report.review is None


def test_dry_run_lists_a_due_review_first(repo, capsys):
    _two_milestones(repo)
    git(repo, "mv", ".softfield/tasks/ready/f9-02-last.md", ".softfield/tasks/done/f9-02-last.md")
    git(repo, "commit", "-q", "-m", "f9 done")
    out = _dry_run(repo, capsys)
    assert "-> review F9: runnable, F9's tickets are all done" in out
    assert "   f10-01-next: runnable, place 1, developer ticket" in out
    assert "next: review F9" in out


def test_dry_run_prints_the_pickers_list_with_reasons_and_until_when(repo, capsys):
    """f8-02: queued jobs (f8 D1) and tickets in `dispatch.plan`'s order; a row whose
    `not_before` is ahead is skipped, and says until when."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    at = session.now()
    later = at + timedelta(hours=3)
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name)
        for kind, subject, reason, not_before in (
            ("checkpoint", "m1", "after m1-01 and m1-02 merged", None),
            ("escalation", "m1-03", "m1-03: tests still failing", later.isoformat()),
        ):
            metrics.queue_job(conn, project, kind, subject, reason, at.isoformat(), not_before)
    finally:
        conn.close()
    out = _dry_run(repo, capsys)
    until = later.astimezone(at.tzinfo)
    assert (
        f"   escalation m1-03: waits until {until:%a} {until.day} {until:%b %H:%M},"
        " m1-03: tests still failing"
    ) in out
    assert "-> checkpoint m1: runnable, after m1-01 and m1-02 merged" in out
    assert "   m1-01-thing: runnable, place 1, developer ticket" in out
    assert out.index("escalation m1-03") < out.index("checkpoint m1") < out.index("m1-01-thing")
    assert "next: checkpoint m1" in out


def test_a_job_in_waits_keeps_its_place_in_the_factorys_plan(repo):
    """F355 D1: it is shown with what waits, and keeps its order and number."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    at = session.now()
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name)
        later = (at + timedelta(hours=3)).isoformat()
        metrics.queue_job(conn, project, "escalation", "m1-03", "why", at.isoformat(), later)
    finally:
        conn.close()
    lines = loop.factory_plan([cfg], at).lines
    assert [(line.subject, line.group) for line in lines] == [
        ("m1-03", dispatch.WAITS),
        ("m1-01-thing", dispatch.GO),
    ]


def test_dry_run_lists_a_parked_escalation_first_once_its_reset_has_passed(repo, capsys):
    """Today's order (ADR 22, Risk): `_resume_support` before any ticket."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    state = load_state(cfg.runs_dir / "state.json")
    past = (session.now() - timedelta(minutes=5)).isoformat()
    state.parked["escalation:m1-00-old"] = {"kind": "escalation", "resets_at": past}
    save_state(state, cfg.runs_dir / "state.json")
    out = _dry_run(repo, capsys)
    assert "-> escalation m1-00-old: runnable, parked for a Claude limit" in out
    assert "   m1-01-thing: runnable" in out


def test_dry_run_shows_every_line_paused_by_the_owner(repo, capsys):
    """f5-18: pause is a state of the pick (ADR 22 item 5)."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    save_state(State(owner_pause=session.now().isoformat()), cfg.runs_dir / "state.json")
    out = _dry_run(repo, capsys)
    assert "   m1-01-thing: paused by you, place 1, developer ticket" in out
    assert "next: nothing" in out


def _pause_project(repo: Path, since: str | None) -> None:
    """The owner's ``pause_project``, as the runner applied it (F124 D2)."""
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.set_project_paused(conn, repo.name, since)
    finally:
        conn.close()


def test_dry_run_says_a_project_paused_by_you_holds_its_tickets(repo, capsys):
    """F124 D4: the project's own pause is the factory's wait, for it alone."""
    _add_task(repo, "m1-01-thing")
    _pause_project(repo, session.now().isoformat())
    out = _dry_run(repo, capsys)
    assert "   m1-01-thing: paused by you, place 1, developer ticket" in out
    assert "next: nothing" in out


def test_dry_run_shows_the_planner_waiting_for_the_resume(repo, capsys):
    """ADR 54 items 1 and 4: the owner's message to the lead waits for their resume too."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    save_state(State(owner_pause=session.now().isoformat()), cfg.runs_dir / "state.json")
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name)
        metrics.queue_job(
            conn, project, "planner", "f7#1", "your message on F7", session.now().isoformat()
        )
    finally:
        conn.close()
    out = _dry_run(repo, capsys)
    assert "planner f7#1: waits for your resume, your message on F7" in out
    assert "   m1-01-thing: paused by you, place 1, developer ticket" in out
    assert "next: nothing" in out


def test_dry_run_lists_a_starred_threads_reply_first(repo, capsys):
    """F333 D2: the plan the Queue page shows is the runner's, a starred thread's reply first."""
    cfg = _config(repo)
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name)
        at = session.now().isoformat()
        metrics.queue_job(conn, project, "planner", "f7#1", "your message on F7", at)
        metrics.queue_job(conn, project, "planner", "f8#2", "your message on F8", at)
        metrics.set_thread_starred(conn, metrics.planner_thread(conn, project, "f8", at)["id"], at)
    finally:
        conn.close()
    out = _dry_run(repo, capsys)
    assert out.index("planner f8#2") < out.index("planner f7#1")


def test_dry_run_lists_no_review_once_its_done(repo, capsys):
    _two_milestones(repo)
    git(repo, "mv", ".softfield/tasks/ready/f9-02-last.md", ".softfield/tasks/done/f9-02-last.md")
    git(repo, "commit", "-q", "-m", "f9 done")
    cfg = _config(repo)
    save_state(
        replace(load_state(cfg.runs_dir / "state.json"), review_stop={"f9": "clean"}),
        cfg.runs_dir / "state.json",
    )
    out = _dry_run(repo, capsys)
    assert "review F9" not in out  # each line names its project, here the test's folder
    assert "-> f10-01-next: runnable" in out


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


def test_session_stops_when_an_escalation_changes_the_runner(repo, fake_model, monkeypatch):
    """m4-07: an escalation fixed runner/tasks.py and requeued the task, but the running
    session still had the old module loaded and failed the task again."""
    _add_task(repo, "m1-01-thing")
    (repo / "coucou" / "thing.py").write_text("X = 1\n")  # pre-flight fails
    git(repo, "commit", "-qam", "break the skeleton")
    calls: list[str] = []

    def fix_runner_and_requeue(s, task, logs, reason):
        assert not calls, "the session ran the requeued task with stale runner code"
        calls.append(task.id)
        (repo / "runner").mkdir(exist_ok=True)
        (repo / "runner" / "tasks.py").write_text("# fixed\n")
        git(
            repo,
            "mv",
            ".softfield/tasks/escalated/m1-01-thing.md",
            ".softfield/tasks/ready/m1-01-thing.md",
        )
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "escalation: requeue")

    monkeypatch.setattr(loop, "handle_escalation", fix_runner_and_requeue)
    activities = _activities(monkeypatch)
    report = loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert report is not None
    assert calls == ["m1-01-thing"]
    assert activities[-1] == "restarting after a runner change"  # until the run ends
    assert loop.RESTART_NOTE in report.notes
    assert "a lead ticket or an escalation" in loop.RESTART_NOTE


def test_refuses_to_start_on_a_dirty_tree(repo, fake_model):
    (repo / "dirty.txt").write_text("x")
    with pytest.raises(session.RunnerError, match="clean main"):
        loop.run_session(_config(repo), once=False, dry_run=False, escalate=False)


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


def _stray(repo: Path, prompt: str) -> None:
    (repo / "coucou" / "secret.py").write_text("X = 1\n")


def _timed_out(repo: Path, prompt: str) -> OpencodeRun:
    return OpencodeRun(exit_code=None, duration_s=2700.0, tokens=TokenTotals(), facts=StreamFacts())


@pytest.fixture
def fake_lead(monkeypatch):
    """Scripted headless Claude: each call runs the next function with the job and the repo.
    The lead's look at a ticket the runner blocked (f106-04) isn't scripted: it answers
    nothing and isn't listed."""
    script: list[Callable[[ClaudeJob, Path], None]] = []
    jobs: list[ClaudeJob] = []

    def run_claude(job, repo, timeout, log_path, now, resume=None):
        if job.kind == "planner" and "This message is the runner's" in job.prompt:
            return JobResult(ok=True, text="", duration_s=1.0)
        jobs.append(job)
        script.pop(0)(job, repo)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return script, jobs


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


LAST_TRY = {**ROLES, "last-attempt": ("claude-sonnet", "local-m")}  # ADR 58 item 6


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


def _passes(monkeypatch, ok: bool = True) -> list[str | None]:
    """Fake check-all; returns the task ids it was run for."""
    calls: list[str | None] = []

    def check_all(repo, timeout, *, task_id=None, fix=False, only=None):
        if only is not None:  # the failed checks again, on main: main passes them
            return [checks.Check(name, True) for name in only]
        calls.append(task_id)
        return [checks.Check("tests", ok, "" if ok else "1 failed")]

    monkeypatch.setattr(checks, "check_all", check_all)
    return calls


def _lead_task(repo: Path, task_id: str) -> None:
    path = write_task(repo / ".softfield" / "tasks" / "ready", task_id)
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: 1\nagent: lead\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"add {task_id}")


def _lead_implements(job, repo_):
    assert job.kind == "lead-ticket" and "Bash(softfield check-all:*)" in job.allowed_tools
    _implement(repo_, "")


def test_a_lead_ticket_runs_headless_and_merges_when_check_all_passes(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    calls = _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert calls == ["m1-01-lead"]
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-lead.md").exists()
    message = git(repo, "log", "-1", "--format=%B", report.tasks[0].commit)
    assert "Agent: claude-headless" in message
    assert message.startswith("M1: lead\n\nMake the thing work.\n\n")  # F312 D2


def test_a_lead_tickets_commands_join_its_tools(repo, fake_model, fake_lead, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    ticket = repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md"
    ticket.write_text(
        ticket.read_text().replace("agent: lead\n", "agent: lead\ncommands: [gh api]\n")
    )
    git(repo, "commit", "-qam", "probe")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    assert "Bash(gh api:*)" in jobs[0].allowed_tools


def test_a_lead_tickets_job_may_run_the_projects_own_checks(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    toml = repo / ".softfield" / "project.toml"
    vitest = '[checks]\ntest = ["npx", "vitest", "run"]\n'
    toml.write_text(toml.read_text().replace("[checks]\n", vitest))
    git(repo, "commit", "-qam", "vitest")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    assert "Bash(npx vitest:*)" in jobs[0].allowed_tools
    assert "Bash(uv run pytest:*)" not in jobs[0].allowed_tools


def test_a_lead_ticket_that_fails_check_all_is_blocked_with_its_branch_kept(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-after", "[m1-01-lead]")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch, ok=False)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["stopped"]
    assert (
        "check-all failed"
        in (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").read_text()
    )
    assert "task/m1-01-lead" in git(repo, "branch")
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    assert (repo / ".softfield" / "tasks" / "ready" / "m1-02-after.md").exists()  # paused, not run


@pytest.mark.parametrize(
    ("after", "said"),
    [
        (2, " · 2 tickets wait behind it"),
        (1, " · 1 ticket waits behind it"),
        (0, ""),
    ],
)
def test_a_blocked_lead_ticket_is_on_the_owners_desk_at_once(
    repo, fake_model, fake_lead, monkeypatch, after, said
):
    """F106 D1: ``block`` stores the item itself, not only a milestone's verdict."""
    _lead_task(repo, "m1-01-lead")
    if after:
        _add_task(repo, "m1-02-after", "[m1-01-lead]")
    if after > 1:
        _add_task(repo, "m1-03-later", "[m1-02-after]")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch, ok=False)
    _run(repo)
    [item, look] = _rows(repo, "owner_items")
    assert look["kind"] == "planning"  # the lead's look waits for the owner (f106-04)
    assert (item["kind"], item["subject"]) == ("blocked", "m1-01-lead")
    reason = "check-all failed; the work is on task/m1-01-lead"
    assert item["text"] == f"m1-01-lead blocked: {reason}{said}"
    assert not item["command"] and item["resolved"] is None


# --- the lead looks at a blocked ticket (ADR 29 items 1, 2, 4–6, f106-04) --------------------

LOOKED = 'It failed its tests.\n\n```json\n{"points": [{"n": 1, "title": "Rework it", "answer":'
LOOKED += ' "The test needs the fixture.", "action": "A replan", "outcome": "question"}]}\n```'


def _blocks_then_looks(
    monkeypatch, prompts: list[str], limited: datetime | None = None
) -> list[tuple[str, str | None]]:
    """Headless Claude: a lead ticket writes its file; a planner job (a look) answers with
    ``LOOKED``, after a limit first with ``limited``. Returns (kind, resume) for each job."""
    calls: list[tuple[str, str | None]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((job.kind, resume))
        if job.kind == "lead-ticket":
            _implement(repo_, "")
            return JobResult(ok=True, text="", duration_s=1.0)
        prompts.append(job.prompt)
        if limited is not None and resume is None:
            raise UsageLimited(limited, session_id="s1")
        return JobResult(ok=True, text=LOOKED, duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return calls


def test_a_blocked_lead_ticket_of_a_card_gets_one_look_on_its_thread(repo, fake_model, monkeypatch):
    """The runner's message on M1's thread names the ticket, the reason, the branch and the
    logs; one planner row for it; the lead's reply then waits for the owner's answers."""
    _lead_task(repo, "m1-01-lead")
    prompts: list[str] = []
    calls = _blocks_then_looks(monkeypatch, prompts)
    _passes(monkeypatch, ok=False)
    _run(repo)
    assert calls == [("lead-ticket", None), ("planner", None)]
    [thread] = _rows(repo, "planner_threads")
    assert thread["card"] == "m1"
    look, reply = _messages(repo)
    assert (look["author"], reply["author"]) == ("runner", "lead")
    said = str(look["text"])
    assert "m1-01-lead" in said and "check-all failed" in said and "task/m1-01-lead" in said
    assert ".softfield/var/runs/" in said and "/m1-01-lead" in said  # its log folder
    [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert row["subject"] == f"m1#m{look['id']}" and row["done"] is not None
    [prompt] = prompts
    assert said in prompt and "the runner's" in prompt  # what a look is
    assert reply["text"] == "It failed its tests." and reply["points"]
    [item] = [i for i in _rows(repo, "owner_items") if i["kind"] == "planning"]
    assert (item["subject"], item["resolved"]) == ("m1", None)
    assert (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").is_file()


def test_a_look_at_a_limit_parks_and_runs_after_the_reset(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 29 item 5: a look is a planner job like any other."""
    resets = THURSDAY + timedelta(hours=1)
    _lead_task(repo, "m1-01-lead")
    prompts: list[str] = []
    calls = _blocks_then_looks(monkeypatch, prompts, limited=resets)
    _passes(monkeypatch, ok=False)
    _run(repo)
    assert calls == [("lead-ticket", None), ("planner", None), ("planner", "s1")]
    assert [m["author"] for m in _messages(repo)] == ["runner", "lead"]  # one look, one reply
    [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert row["done"] is not None


def test_a_blocked_bug_ticket_gets_no_look(repo, fake_model, monkeypatch):
    """ADR 29 item 6: a bug has no card, so no thread."""
    _add_bug(repo, "bug-01-thing")
    path = repo / ".softfield" / "tasks" / "ready" / "bug-01-thing.md"
    path.write_text(path.read_text().replace("milestone: bugs\n", "milestone: bugs\nagent: lead\n"))
    git(repo, "commit", "-qam", "the bug is the lead's")
    prompts: list[str] = []
    calls = _blocks_then_looks(monkeypatch, prompts)
    _passes(monkeypatch, ok=False)
    _run(repo)
    assert calls == [("lead-ticket", None)]
    assert (repo / ".softfield" / "tasks" / "blocked" / "bug-01-thing.md").is_file()
    assert _messages(repo) == [] and _rows(repo, "planner_threads") == []
    assert [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"] == []


def test_with_no_metrics_database_a_ticket_is_still_blocked(repo, fake_model, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    (repo / "var").mkdir()
    (repo / "var" / "a-file").write_text("")
    cfg = replace(_config(repo), metrics_db=repo / "var" / "a-file" / "metrics.sqlite")
    prompts: list[str] = []
    calls = _blocks_then_looks(monkeypatch, prompts)
    _passes(monkeypatch, ok=False)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["stopped"]
    assert calls == [("lead-ticket", None)]
    assert (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").is_file()


def test_a_look_opens_an_archived_thread_again(repo, fake_model, monkeypatch):
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    thread = metrics.planner_thread(conn, project, "m1", THURSDAY.isoformat())["id"]
    metrics.add_planner_message(conn, thread, "lead", THURSDAY.isoformat(), "Planned.")
    metrics.set_thread_archived(conn, thread, THURSDAY.isoformat(), "approved")
    conn.close()
    _lead_task(repo, "m1-01-lead")
    prompts: list[str] = []
    _blocks_then_looks(monkeypatch, prompts)
    _passes(monkeypatch, ok=False)
    _run(repo)
    [row] = _rows(repo, "planner_threads")
    assert row["archived"] is None
    assert [m["author"] for m in _messages(repo)] == ["lead", "runner", "lead"]
    [prompt] = prompts
    assert "Planned." in prompt  # the thread's history, up to the lead's last reply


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


def test_main_failing_tests_holds_every_ready_ticket_but_the_mender(repo):
    """ADR 47 item 1, F202 D1."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-mend")
    _lead_task(repo, "m1-03-lead")
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 3)
    red = {"checks": ["tests"], "head": "h", "ticket": "m1-01-thing", "mender": "m1-02-mend"}
    held = developer_job._held_by_red_main(repo, State(main_red=red), ready)
    assert held == {"m1-01-thing", "m1-03-lead"}
    red["checks"] = ["layout", "tests"]
    assert developer_job._held_by_red_main(repo, State(main_red=red), ready) == held


def test_main_failing_only_a_diff_check_holds_the_lead_and_the_waiting_only(repo):
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-waits")
    _lead_task(repo, "m1-03-lead")
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 3)
    red = {"checks": ["layout"], "head": "h", "ticket": "m1-03-lead", "mender": None}
    state = State(main_red=red, waits_on_main={"m1-02-waits": "task/m1-02-waits"})
    held = developer_job._held_by_red_main(repo, state, ready)
    assert held == {"m1-02-waits", "m1-03-lead"}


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
    held = developer_job._held_by_red_main(repo, load_state(state_path), ready)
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


@pytest.mark.parametrize(
    ("names", "mender", "words", "end"),
    [
        (
            ["tests"],
            "m1-02-mend",
            "no other ticket runs until main passes",
            "m1-02-mend would mend it",
        ),
        (
            ["layout"],
            None,
            "no other lead ticket runs until main passes",
            "nothing would mend it yet",
        ),
        (
            ["layout", "tests"],
            None,
            "no other ticket runs until main passes",
            "nothing would mend it yet",
        ),
    ],
)
def test_the_red_main_item_says_what_is_held(names, mender, words, end):
    failing = checks.Check(names[-1], False, "boom")
    text = developer_job.red_main_text(failing, "m1-01-thing", "task/m1-01-thing", mender, names)
    assert words in text and text.endswith(end)


def test_a_checkpoint_runs_after_every_two_developer_merges(repo, fake_model, fake_lead):
    for n in (1, 2, 3):
        _add_task(repo, f"m1-0{n}-thing")
    script, jobs = fake_lead

    def change(n: int):
        def run(repo, prompt):
            (repo / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    def review(job, repo_):
        out = job.prompt.split("Write ", 1)[1].split(":", 1)[0]
        (repo_ / out).parent.mkdir(parents=True, exist_ok=True)
        (repo_ / out).write_text("Sound. Tightened m1-03.")

    fake_model.extend([change(1), change(2), change(3)])
    script.append(review)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"] * 3
    assert [j.kind for j in jobs] == ["checkpoint"]
    assert "m1-01-thing" in jobs[0].prompt and "m1-02-thing" in jobs[0].prompt
    assert "m1-03-thing" not in jobs[0].prompt
    assert jobs[0].model == "sonnet"
    # f1-36, f1-37: a checkpoint queued bare file names; its commit skips the hook, so it
    # must be able to run the pre-flight test itself.
    assert "Bash(uv run pytest:*)" in jobs[0].allowed_tools
    assert "Edit(.softfield/developer.md)" in jobs[0].allowed_tools  # ADR 14 item 1
    assert LOOK not in jobs[0].allowed_tools  # ADR 28 item 4: planner and review jobs only
    assert "Bash(softfield check-tickets:*)" in jobs[0].allowed_tools  # any project, not ours
    assert "softfield check-tickets <its files>" in jobs[0].prompt
    assert "Checkpoint: Sound. Tightened m1-03." in report.notes


def _checkpoint_files_a_fix(job, repo_):
    """Travel companion's f3-07: a checkpoint copied a fix ticket and put its finding's key in
    `milestone:`, and the runner stopped at its next pick on that ticket."""
    fix = write_task(repo_ / ".softfield" / "tasks" / "ready", "m1-03-fix")
    fix.write_text(fix.read_text().replace("milestone: 1\n", "milestone: m1-C12-2\n"))


@pytest.mark.parametrize("repaired", [True, False])
def test_a_ticket_the_checkpoint_wrote_failing_to_parse_gets_one_repair_turn(
    repo, fake_model, monkeypatch, repaired
):
    for n in (1, 2):
        _add_task(repo, f"m1-0{n}-thing")
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    script, calls = _lead_sessions(monkeypatch)

    def repair(job, repo_):
        if repaired:
            fix = repo_ / ".softfield" / "tasks" / "ready" / "m1-03-fix.md"
            fix.write_text(fix.read_text().replace("milestone: m1-C12-2", "milestone: 1"))

    def change(n: int):
        def run(repo_, prompt):
            (repo_ / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    fake_model.extend([change(1), change(2), *([change(3)] if repaired else [])])
    script.extend([_checkpoint_files_a_fix, repair])
    report = _run(repo)
    (_, _), (fix_turn, resumed) = calls
    assert (fix_turn.kind, resumed) == ("checkpoint", "s1")  # the checkpoint's own session
    assert "m1-C12-2" in fix_turn.prompt and "finding's key" in fix_turn.prompt
    assert "Edit(.softfield/tasks/ready/m1-03-fix.md)" in fix_turn.allowed_tools
    tasks = repo / ".softfield" / "tasks"
    if repaired:
        assert [t.result for t in report.tasks] == ["done", "done", "done"]
    else:
        assert [t.result for t in report.tasks] == ["done", "done"]
        assert "m1-C12-2" in (tasks / "blocked" / "m1-03-fix.md").read_text()
        assert not (tasks / "ready" / "m1-03-fix.md").exists()
    assert git(repo, "status", "--porcelain") == ""


def _add_bug(repo: Path, task_id: str, area: str = "factory") -> None:
    path = write_task(repo / ".softfield" / "tasks" / "ready", task_id)
    path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: bugs\narea: {area}\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"add {task_id}")


def test_bug_tickets_run_under_runner_run_and_a_checkpoint_counts_them(repo, fake_model, fake_lead):
    """ADR 19 item 2: a bug is done when it merges. Its merges count towards a checkpoint like
    any developer merge, and no review of `bugs` ever stops the queue."""
    _add_bug(repo, "bug-01-thing")
    _add_bug(repo, "bug-02-other", area="product")
    script, jobs = fake_lead

    def change(n: int):
        def run(repo, prompt):
            (repo / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    def review(job, repo_):
        out = job.prompt.split("Write ", 1)[1].split(":", 1)[0]
        (repo_ / out).parent.mkdir(parents=True, exist_ok=True)
        (repo_ / out).write_text("Sound.")

    fake_model.extend([change(1), change(2)])
    script.append(review)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("bug-01-thing", "done"),
        ("bug-02-other", "done"),
    ]
    assert report.review is None
    assert [j.kind for j in jobs] == ["checkpoint"]
    assert "bug-01-thing" in jobs[0].prompt and "bug-02-other" in jobs[0].prompt
    tickets = {row["ticket"]: row for row in _rows(repo, "tickets")}
    assert (tickets["bug-01-thing"]["area"], tickets["bug-02-other"]["area"]) == (None, None)
    [bugs] = [
        m for m in _rows(repo, "milestones") if m["id"] == tickets["bug-01-thing"]["milestone_id"]
    ]
    assert bugs["key"] == "bugs"


def test_a_bug_without_an_area_passes_preflight_and_runs(repo, fake_model):
    path = write_task(repo / ".softfield" / "tasks" / "ready", "bug-01-thing")
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: bugs\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a bug")
    fake_model.append(_implement)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]


def _checkpoint_writes(text: str) -> Callable[[ClaudeJob, Path], None]:
    """A checkpoint that writes its note and ``text`` as its findings file."""

    def review(job, repo_):
        out = job.prompt.split("Write ", 1)[1].split(":", 1)[0]
        (repo_ / out).write_text("Found one leak.")
        found = re.search(r"(.softfield/var/runs/\S+/checkpoint-\d+\.json)", job.prompt)
        assert found
        (repo_ / found[1]).write_text(text)

    return review


def _two_merges(repo: Path, fake_model) -> None:
    for n in (1, 2):
        _add_task(repo, f"m1-0{n}-thing")
    # a third that never runs keeps the milestone building: a finished one's review reads these
    # merges, and has no checkpoint (ADR 38)
    _add_task(repo, "m1-03-later", "[m1-99-never]")

    def change(n: int):
        def run(repo, prompt):
            (repo / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    fake_model.extend([change(1), change(2)])


def test_a_checkpoints_findings_become_rows_on_its_job(repo, fake_model, fake_lead):
    """f1-23 (ADR 14 item 13): judging the checkpoints needs their findings recorded."""
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    finding = {
        "severity": "should-fix",
        "file": "coucou/part1.py",
        "line": 1,
        "summary": "A leak",
        "detail": "PART is global.",
        "route": "local",
        "ticket": "m1-01-thing",
    }
    script.append(_checkpoint_writes(json.dumps({"findings": [finding]})))
    _run(repo)
    [job] = [j for j in _rows(repo, "jobs") if j["role"] == "checkpoint"]
    [row] = _rows(repo, "findings")
    tickets = {t["ticket"]: t["id"] for t in _rows(repo, "tickets")}
    assert row["key"] == f"m1-C{job['id']}-1" and row["job_id"] == job["id"]
    assert (row["severity"], row["route"], row["file"], row["line"]) == (
        "should-fix",
        "local",
        "coucou/part1.py",
        1,
    )
    assert (row["summary"], row["detail"]) == ("A leak", "PART is global.")
    assert (row["ticket_id"], row["agent"]) == (tickets["m1-01-thing"], "claude-sonnet")


def test_a_malformed_checkpoint_file_is_noted_not_fatal(repo, fake_model, fake_lead):
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    script.append(_checkpoint_writes("{not json"))
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    assert _rows(repo, "findings") == []
    assert any(n.startswith("Checkpoint findings unusable:") for n in report.notes)


# --- the checkpoint's shadow (f1-26, ADR 14 item 12) --------------------------------------

COPILOT = Agent("copilot-auto", "copilot", "auto", 6)
COPILOT_RESETS = datetime(2026, 11, 1, tzinfo=UTC)


def _shadowed(repo: Path) -> Config:
    roles = {**ROLES, "checkpoint-shadow": ("copilot-auto",)}
    return replace(_config(repo), agents={**_config(repo).agents, COPILOT.id: COPILOT}, roles=roles)


def _fake_copilot(monkeypatch, result: JobResult, act=None) -> list[JobSpec]:
    """Copilot's adapter, scripted: every job's spec is kept; ``act`` runs against the repo."""
    from runner import copilot

    specs: list[JobSpec] = []

    class Fake:
        def run(self, agent, spec, repo, log_path, now):
            specs.append(spec)
            log_path.write_text(result.text)
            if act is not None:
                act(repo)
            return result

    monkeypatch.setattr(copilot, "ADAPTER", Fake())
    return specs


def _checkpoint_changes(text: str) -> Callable[[ClaudeJob, Path], None]:
    """A checkpoint that writes its findings and a line in developer.md."""
    write = _checkpoint_writes(text)

    def review(job, repo_):
        write(job, repo_)
        notes = repo_ / "docs" / "agents" / "developer.md"
        notes.parent.mkdir(parents=True, exist_ok=True)
        notes.write_text("- Check content, not presence.\n")

    return review


SHADOW_FINDING = {
    "severity": "blocking",
    "file": "coucou/part2.py",
    "line": 1,
    "summary": "PART is reassigned",
    "detail": "Two modules share a name.",
    "route": "backlog",
    "ticket": "m1-02-thing",
}


def test_a_shadow_reviews_the_same_merges_and_only_the_checkpoint_acts(
    repo, fake_model, fake_lead, monkeypatch, capsys
):
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    finding = {**SHADOW_FINDING, "severity": "nit", "summary": "A nit", "ticket": "m1-01-thing"}
    script.append(_checkpoint_changes(json.dumps({"findings": [finding]})))
    answer = "One problem.\n```json\n" + json.dumps({"findings": [SHADOW_FINDING]}) + "\n```\n"
    reading = Reading("month", 0.0015, COPILOT_RESETS)
    result = JobResult(ok=True, text=answer, duration_s=1.0, num_turns=1, readings=(reading,))

    def stray(repo_):  # a write the deny rules would stop; the runner drops it anyway
        (repo_ / "coucou" / "shadow.py").write_text("X = 1\n")

    specs = _fake_copilot(monkeypatch, result, stray)
    report = loop.run_session(_shadowed(repo), once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["done", "done"]
    # One short read-only prompt over the same merges, naming what each changed
    [spec] = specs
    assert spec.role == "checkpoint-shadow" and spec.read_only
    for name in ("m1-01-thing", "m1-02-thing", "coucou/part1.py", "coucou/part2.py"):
        assert name in spec.prompt
    assert '"findings"' in spec.prompt
    # Two jobs, two sets of findings, each on its own job and agent
    jobs = {j["role"]: j for j in _rows(repo, "jobs") if j["ticket_id"] is None}
    checkpoint, shadow = jobs["checkpoint"], jobs["checkpoint-shadow"]
    assert (shadow["agent"], shadow["outcome"]) == ("copilot-auto", "passed")
    assert str(shadow["routing_reason"]).startswith("copilot-auto, a shadow: copilot-auto: ")
    [start] = [x for x in capsys.readouterr().out.splitlines() if "▶ [copilot-auto]" in x]
    assert "▶ [copilot-auto] checkpoint-shadow · a shadow: " in start  # F345 D1
    assert start.endswith("; reviews merges by local-m") and start.count("copilot-auto") == 1
    found = {f["key"]: f for f in _rows(repo, "findings")}
    assert set(found) == {f"m1-C{checkpoint['id']}-1", f"m1-S{shadow['id']}-1"}
    mine = found[f"m1-S{shadow['id']}-1"]
    assert (mine["job_id"], mine["agent"], mine["severity"]) == (
        shadow["id"],
        "copilot-auto",
        "blocking",
    )
    assert found[f"m1-C{checkpoint['id']}-1"]["agent"] == "claude-sonnet"
    # Its reading of the month's credits is kept for the allowance
    [event] = [e for e in _rows(repo, "usage_events") if e["agent"] == "copilot-auto"]
    assert (event["kind"], event["window"], event["value"]) == ("reading", "month", 0.0015)
    # Only the checkpoint's changes reach the repo; nothing is acted on for the shadow
    assert (repo / "docs" / "agents" / "developer.md").is_file()
    assert not (repo / "coucou" / "shadow.py").exists()
    assert git(repo, "status", "--porcelain") == ""
    tracked = git(repo, "log", "--all", "--name-only", "--format=")
    assert "coucou/shadow.py" not in tracked


@pytest.mark.parametrize(
    ("result", "outcome"),
    [
        (
            JobResult(
                ok=False,
                text="You've hit your monthly limit.",
                duration_s=1.0,
                refusal=Refusal(None, None),
            ),
            "refused",
        ),
        (JobResult(ok=False, text="something broke", duration_s=1.0), "failed"),
    ],
)
def test_a_shadow_that_refuses_or_fails_is_recorded_and_the_run_goes_on(
    repo, fake_model, fake_lead, monkeypatch, result, outcome
):
    _two_merges(repo, fake_model)
    _add_task(repo, "m1-03-thing")
    fake_model.append(lambda repo_, prompt: (repo_ / "coucou" / "part3.py").write_text("P = 3\n"))
    script, _ = fake_lead
    script.append(_checkpoint_writes("{}"))
    _fake_copilot(monkeypatch, result)
    report = loop.run_session(_shadowed(repo), once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["done"] * 3
    [shadow] = [j for j in _rows(repo, "jobs") if j["role"] == "checkpoint-shadow"]
    assert (shadow["agent"], shadow["outcome"]) == ("copilot-auto", outcome)
    assert result.text in str(shadow["note"])
    assert _rows(repo, "findings") == []
    refusals = [e for e in _rows(repo, "usage_events") if e["kind"] == "refusal"]
    assert [e["agent"] for e in refusals] == (["copilot-auto"] if outcome == "refused" else [])
    assert any("copilot-auto" in n and "shadow" in n for n in report.notes)


def test_a_shadow_over_its_pace_is_skipped(repo, fake_model, fake_lead, monkeypatch):
    """runner/allowance.py paces a shadow like any agent: one resting after a refusal waits."""
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    script.append(_checkpoint_writes("{}"))
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text="{}", duration_s=1.0))
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(conn, "copilot-auto", session.now().isoformat(), "refusal")
    conn.close()
    report = loop.run_session(_shadowed(repo), once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["done", "done"]
    assert specs == []
    assert [j["role"] for j in _rows(repo, "jobs") if j["ticket_id"] is None] == ["checkpoint"]
    assert any("copilot-auto" in n and "shadow" in n for n in report.notes)


def test_an_escalations_process_note_lands_on_its_job(repo, fake_model, fake_lead):
    """f1-23 (ADR 14 item 13): a short, descriptive note on how the developer worked. The
    direction wrote one too, until ADR 58."""
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def escalate(job, repo_):
        assert "/note.md" in job.prompt
        logs = repo_ / _logs_of(job)
        (logs / "note.md").write_text("Followed the ticket.\nNever ran its checks.\n")
        (logs / "decision.json").write_text('{"outcome": "requeue"}')

    script.append(escalate)
    loop.run_session(_config(repo), once=True, dry_run=False, escalate=True)
    [job] = [j for j in _rows(repo, "jobs") if j["role"] == "escalation"]
    assert job["note"] == "Followed the ticket.\nNever ran its checks."


def test_an_escalation_does_not_take_a_note_left_before_it(repo, fake_model, fake_lead):
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-after", "[m1-01-thing]")

    def stray_with_a_note(repo_: Path, prompt: str) -> None:
        _stray(repo_, prompt)
        [logs] = (repo_ / ".softfield" / "var" / "runs").glob("*/m1-01-thing")
        (logs / "note.md").write_text("Went round in circles.")

    fake_model.extend([_stray, _stray, stray_with_a_note])
    script, _ = fake_lead

    def escalate(job, repo_):
        assert "/note.md" in job.prompt
        (repo_ / _logs_of(job) / "decision.json").write_text('{"outcome": "requeue"}')

    script.append(escalate)
    loop.run_session(_config(repo), once=True, dry_run=False, escalate=True)
    notes = {j["role"]: j["note"] for j in _rows(repo, "jobs")}
    assert notes["escalation"] is None


def _escalate_on_protected(repo, fake_model) -> None:
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-after", "[m1-01-thing]")
    fake_model.extend([_stray, _stray, _stray])


def _after(repo: Path, prompt: str) -> None:
    """m1-02-after's work, once m1-01-thing is done."""
    (repo / "coucou" / "after.py").write_text("")


def test_escalations_past_the_limit_block_the_task_without_calling_claude(
    repo, fake_model, fake_lead
):
    _escalate_on_protected(repo, fake_model)
    _, jobs = fake_lead
    state = load_state(repo / ".softfield" / "var" / "runs" / "state.json")
    state.escalations["m1-01-thing"] = 2
    save_state(state, repo / ".softfield" / "var" / "runs" / "state.json")
    report = loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert report is not None
    assert [j.kind for j in jobs] == []
    blocked = (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    assert "2 escalations used" in blocked
    assert any(n.startswith("Blocked m1-01-thing") for n in report.notes)


def test_an_escalation_whose_work_fails_check_all_stays_off_main(
    repo, fake_model, fake_lead, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def breaks_code(job, repo_):
        (repo_ / "coucou" / "thing.py").write_text("def thing() -> int:\n    return 'x'\n")
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (logs / "decision.json").write_text('{"outcome": "implemented"}')

    script.append(breaks_code)
    _passes(monkeypatch, ok=False)
    report = loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert report is not None
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    assert "return 'x'" in git(repo, "show", "escalation/m1-01-thing:coucou/thing.py")
    assert (
        "failed check-all"
        in (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    )
    assert git(repo, "status", "--porcelain") == ""
    [look] = [m for m in _messages(repo) if m["author"] == "runner"]
    assert "Its work is on escalation/m1-01-thing" in str(look["text"])


def test_an_escalation_with_no_decision_keeps_its_work_off_main(
    repo, fake_model, fake_lead, monkeypatch
):
    """Cut off before it decided, its edits may be half a change: never check-alled onto main."""
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead
    script.append(lambda job, repo_: _implement(repo_, ""))
    calls = _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert calls == []
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    assert "return 42" in git(repo, "show", "escalation/m1-01-thing:coucou/thing.py")
    blocked = (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    assert "no decision; its work is on escalation/m1-01-thing" in blocked
    assert git(repo, "status", "--porcelain") == ""


def _decides(outcome: str) -> Callable[[ClaudeJob, Path], None]:
    def decide(job: ClaudeJob, repo_: Path) -> None:
        _implement(repo_, "")
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (logs / "decision.json").write_text(f'{{"outcome": "{outcome}"}}')

    return decide


def test_an_escalation_stopped_during_its_check_all_is_kept_and_resumed_uncounted(
    repo, fake_model, fake_lead, monkeypatch
):
    """f17-01 (2026-10-16): stopped during the runner's check-all of its escalation, the
    finished work was left on a dirty main with nothing in flight, so the runner wouldn't start;
    and the queued escalation, the ticket's last, would have blocked it."""
    _escalate_on_protected(repo, fake_model)
    state_path = _config(repo).runs_dir / "state.json"
    state = load_state(state_path)
    state.escalations["m1-01-thing"] = 1
    save_state(state, state_path)
    script, jobs = fake_lead
    script.append(_decides("implemented"))

    def stopped(repo_, timeout, *, task_id=None, fix=False):
        raise RuntimeError("Ctrl-C")

    monkeypatch.setattr(checks, "check_all", stopped)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    flight = _state(repo).in_flight
    assert flight is not None
    assert (flight["kind"], flight["ticket"], flight["branch"]) == (
        "escalation",
        "m1-01-thing",
        "main",
    )
    _earlier_run(repo)

    script.append(_decides("implemented"))
    script.extend([lambda job, repo_: None] * 3)  # a checkpoint, if one comes
    fake_model.append(_after)
    _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    escalations = [j for j in jobs if j.kind == "escalation"]
    assert len(escalations) == 2 and "interrupted/escalation-m1-01-thing" in escalations[1].prompt
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    state = _state(repo)
    assert state.escalations["m1-01-thing"] == 2 and state.in_flight is None
    assert git(repo, "status", "--porcelain") == ""


def test_a_lead_ticket_stopped_during_its_check_all_keeps_its_branch(repo, monkeypatch):
    _lead_task(repo, "m1-01-lead")

    def implement(job, repo_, timeout, log_path, now, resume=None):
        _implement(repo_, "")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    def stopped(repo_, timeout, *, task_id=None, fix=False):
        raise RuntimeError("Ctrl-C")

    monkeypatch.setattr(claude, "run_claude", implement)
    monkeypatch.setattr(checks, "check_all", stopped)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        _run(repo)
    s = session.open_session(_config(repo), None)
    assert s.git.current_branch() == "main" and s.git.is_clean()
    assert s.state.interrupted == {
        "lead-ticket:m1-01-lead": {
            "session_id": "s1",
            "branch": "task/m1-01-lead",
            "agent": "claude-opus",
        }
    }
    assert "return 42" in git(repo, "show", "task/m1-01-lead:coucou/thing.py")
    assert "its changes are on task/m1-01-lead;" in s.report.notes[-1]


def test_a_requeued_ticket_keeps_its_escalated_footer(repo, fake_model, fake_lead):
    """f0: the escalation rewrote the ticket, so its done/ file lost the 3 failed attempts
    and their tokens, and the metrics said "escalated: 0"."""
    _escalate_on_protected(repo, fake_model)
    fake_model.extend([_undo_and_implement, _after])  # the requeue continues the branch
    script, _ = fake_lead
    clean = (repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").read_text()

    def requeue(job, repo_):
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (repo_ / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").write_text(clean)
        (logs / "decision.json").write_text('{"outcome": "requeue"}')

    script.extend([requeue, lambda job, repo_: None])  # + checkpoint
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    done = (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").read_text()
    assert done.count("# --- runner ---") == 2
    assert done.index("result: escalated") < done.index("result: done")


@pytest.mark.parametrize("outcome", ["implemented", "requeue"])
def test_only_an_implemented_escalation_commits_with_the_task_trailer(
    repo, fake_model, fake_lead, monkeypatch, outcome
):
    """f4-24's escalation implemented it with only `Agent:`, so the bench couldn't find it."""
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def decide(job, repo_):
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (logs / "decision.json").write_text(f'{{"outcome": "{outcome}"}}')

    script.append(decide)
    _passes(monkeypatch)
    loop.run_session(_config(repo), once=True, dry_run=False, escalate=True)
    body = git(repo, "log", "-1", "--format=%B", f"--grep=^escalation m1-01-thing: {outcome}")
    assert "Agent: claude-headless" in body
    assert ("Task: m1-01-thing" in body) == (outcome == "implemented")


def test_a_decision_for_the_owner_is_recorded(repo, fake_model, fake_lead):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def needs_owner(job, repo_):
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (logs / "decision.json").write_text(
            '{"outcome": "owner", "adr": ".softfield/adr/14-x.md", "question": "Keep originals?"}'
        )

    script.append(needs_owner)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    state = load_state(repo / ".softfield" / "var" / "runs" / "state.json")
    assert state.owner == {
        "m1-01-thing": {"adr": ".softfield/adr/14-x.md", "question": "Keep originals?"}
    }
    assert (repo / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").exists()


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


def _logs_of(job: ClaudeJob) -> str:
    return job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]


def test_an_escalation_can_finish_the_work_on_the_branch(repo, fake_model, fake_lead, monkeypatch):
    _escalate_on_protected(repo, fake_model)
    fake_model.append(_after)
    script, jobs = fake_lead

    def finish(job, repo_):
        assert "Bash(git checkout task/m1-01-thing:*)" in job.allowed_tools
        assert LOOK not in job.allowed_tools  # ADR 28 item 4
        assert job.prompt.index("finish") < job.prompt.index("requeue")
        git(repo_, "checkout", "-q", "task/m1-01-thing")
        # The branch has caught up with main: the escalated ticket is there.
        assert (repo_ / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").is_file()
        (repo_ / "coucou" / "secret.py").unlink()
        _implement(repo_, "")
        (repo_ / _logs_of(job) / "decision.json").write_text('{"outcome": "finish"}')

    script.append(finish)
    calls = _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert calls[0] == "m1-01-thing"  # check-all --task on the branch
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    assert not (repo / "coucou" / "secret.py").exists()
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert not (repo / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").exists()
    assert "task/m1-01-thing" not in git(repo, "branch")
    merge = git(repo, "log", "--format=%H", "--grep=^M1: thing$").split()[0]
    body = git(repo, "log", "-1", "--format=%B", merge)
    assert "Agent: claude-headless" in body and "Developer: local-model" in body
    assert "Changed:" not in body  # F312 D2
    assert "Task: m1-01-thing" in body
    rows = {t["ticket"]: t for t in _rows(repo, "tickets")}
    assert (rows["m1-01-thing"]["state"], rows["m1-01-thing"]["merged_by"]) == (
        "done",
        "claude-opus",
    )
    assert rows["m1-01-thing"]["commit"] == merge
    assert rows["m1-01-thing"]["lines_changed"] == Git(repo).commit_size(merge) == 2
    _closed_by(repo, "m1-01-thing", merge, "escalated")
    assert (
        repo / ".softfield" / "tasks" / "done" / "m1-02-after.md"
    ).is_file()  # its dependant ran
    assert [j.kind for j in jobs] == ["escalation"]


def test_a_finish_that_fails_check_all_is_blocked_with_the_branch_kept(
    repo, fake_model, fake_lead, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def finish(job, repo_):
        git(repo_, "checkout", "-q", "task/m1-01-thing")
        _implement(repo_, "")
        (repo_ / _logs_of(job) / "decision.json").write_text('{"outcome": "finish"}')

    script.append(finish)
    _passes(monkeypatch, ok=False)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    assert "return 42" in git(repo, "show", "task/m1-01-thing:coucou/thing.py")
    assert (
        "task/m1-01-thing"
        in (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    )


def _requeue(reset: bool) -> Callable[[ClaudeJob, Path], None]:
    def requeue(job, repo_):
        clean = (repo_ / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").read_text()
        ticket = clean.split("\n# --- runner ---", 1)[0].replace("Make the thing", "Requeued")
        (repo_ / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").write_text(ticket + "\n")
        decision = {"outcome": "requeue", **({"reset": True} if reset else {})}
        (repo_ / _logs_of(job) / "decision.json").write_text(json.dumps(decision))

    return requeue


def test_a_requeued_ticket_continues_its_branch(repo, fake_model, fake_lead):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def build_on(repo_, prompt):
        assert (repo_ / "coucou" / "secret.py").is_file()  # the earlier run's work
        assert "Requeued work." in prompt  # the requeued ticket, not the branch's old copy
        assert "already holds an earlier run's work" in prompt and "coucou/secret.py" in prompt
        (repo_ / "coucou" / "secret.py").unlink()
        _implement(repo_, prompt)

    fake_model.extend([build_on, _after])
    script.extend([_requeue(False), lambda job, repo_: None])
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    assert not (repo / "coucou" / "secret.py").exists()
    assert git(repo, "status", "--porcelain") == ""


def test_a_clean_requeue_gets_no_repair_turn(repo, fake_model, fake_lead):
    _escalate_on_protected(repo, fake_model)
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    fake_model.extend([_undo_and_implement, _after])
    script, jobs = fake_lead
    script.extend([_requeue(False), lambda job, repo_: None])
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert [j.kind for j in jobs] == ["escalation", "checkpoint"]
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()


def _lead_sessions(monkeypatch):
    """Scripted headless Claude that hands out session ids and records what each job resumed.
    As in ``fake_lead``, the lead's look at a blocked ticket isn't scripted."""
    script: list[Callable[[ClaudeJob, Path], None]] = []
    calls: list[tuple[ClaudeJob, str | None]] = []

    def run_claude(job, repo, timeout, log_path, now, resume=None):
        if job.kind == "planner" and "This message is the runner's" in job.prompt:
            return JobResult(ok=True, text="", duration_s=1.0)
        calls.append((job, resume))
        script.pop(0)(job, repo)
        return JobResult(ok=True, text="", duration_s=1.0, session_id=f"s{len(calls)}")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return script, calls


def _requeue_naming(path: str) -> Callable[[ClaudeJob, Path], None]:
    """f1-36, f1-15, f2-06: a requeue whose Context names a bare path."""

    def requeue(job, repo_):
        _requeue(False)(job, repo_)
        ready = repo_ / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
        ready.write_text(
            ready.read_text().replace(
                "### Pattern to follow", f"See `{path}`.\n\n### Pattern to follow"
            )
        )

    return requeue


def _repair_to(path: str) -> Callable[[ClaudeJob, Path], None]:
    def repair(job, repo_):
        ready = repo_ / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
        ready.write_text(ready.read_text().replace("`conftest.py`", f"`{path}`"))

    return repair


def test_a_requeue_naming_a_missing_path_gets_one_repair_turn_and_runs(
    repo, fake_model, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    fake_model.extend([_undo_and_implement, _after])
    script, calls = _lead_sessions(monkeypatch)
    script.extend(
        [
            _requeue_naming("conftest.py"),
            _repair_to("coucou/thing.py"),
            lambda job, repo_: None,  # the checkpoint
        ]
    )
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    (escalation, _), (repair, resumed), _ = calls
    assert resumed == "s1"  # the escalation's own session
    assert "referenced path does not exist: conftest.py" in repair.prompt
    assert ".softfield/tasks/ready/m1-01-thing.md" in repair.prompt
    assert repair.allowed_tools != escalation.allowed_tools
    assert "Edit(.softfield/tasks/ready/m1-01-thing.md)" in repair.allowed_tools
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert "Requeued" in (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").read_text()
    assert git(repo, "status", "--porcelain") == ""


def test_a_requeue_still_failing_pre_flight_is_blocked_with_its_problems(
    repo, fake_model, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    script, calls = _lead_sessions(monkeypatch)
    script.extend([_requeue_naming("conftest.py"), _repair_to("x.py")])
    report = loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert report is not None and len(calls) == 2  # one repair turn, no more
    blocked = (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    assert "Requeued" in blocked  # the lead's rewrite, with its earlier runs' footers
    assert "result: escalated" in blocked
    assert "referenced path does not exist: x.py" in blocked.split("result: blocked", 1)[1]
    assert not (repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").exists()
    assert not (repo / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").exists()
    assert not (
        repo / ".softfield" / "tasks" / "done" / "m1-02-after.md"
    ).exists()  # its dependant waits
    assert git(repo, "status", "--porcelain") == ""


def test_a_requeue_that_says_reset_starts_from_main(repo, fake_model, fake_lead):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def fresh(repo_, prompt):
        assert not (repo_ / "coucou" / "secret.py").exists()
        assert "earlier run's work" not in prompt
        _implement(repo_, prompt)

    fake_model.extend([fresh, _after])
    script.extend([_requeue(True), lambda job, repo_: None])
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()


def _limited_then(monkeypatch, *outcomes):
    """Fake run_claude: each outcome is an exception to raise or a result to return."""
    calls: list[tuple[str, str | None]] = []

    def run_claude(job, repo, timeout, log_path, now, resume=None):
        calls.append((job.system + job.prompt, resume))
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    return calls


def _job() -> JobSpec:
    return JobSpec("lead-ticket", "Do the ticket.", timeout=1)


OWNER_MD = "# The owner\n\n- Low ceremony.\n"
# lead.md's `## ` headings, as the real one has them
LEAD_HEADINGS = (
    "The owner",
    "Authority",
    "Phases: plan, then one command",
    "Plan",
    "Planning room",
    "Tickets",
    "Known range",
    "Your own work",
    "Escalations (headless or interactive)",
    "Review",
    "Sign-off sheet",
    "Reporting",
    "Developers' notes",
    "ADRs",
)
ESCALATIONS = "Escalations (headless or interactive)"
ROLE_SECTIONS = {
    "planner": ["Authority", "Plan", "Planning room", "Tickets"],
    "lead-ticket": ["Your own work", "Tickets"],
    "escalation": ["Known range", ESCALATIONS, "Your own work"],
    "checkpoint": ["Review", "Sign-off sheet", "Reporting"],
    "review": ["Review", "Sign-off sheet", "Reporting"],
}


def _lead_docs(repo: Path, monkeypatch, without: str | None = None) -> None:
    """The factory's files, under a stand-in Softfield: the owner's preferences and a lead.md
    with every real heading (but ``without``)."""
    home = Path(tempfile.mkdtemp(dir=repo.parent))
    (home / prompts.OWNER_DOC).parent.mkdir(parents=True)
    (home / prompts.OWNER_DOC).write_text(OWNER_MD)
    body = "".join(f"## {h}\nWhat {h} says.\n\n" for h in LEAD_HEADINGS if h != without)
    (home / prompts.LEAD_DOC).write_text("# The lead\n\nThe model.\n\n" + body)
    monkeypatch.setattr("runner.config.HOME", home)


def _headings(prompt: str) -> list[str]:
    return re.findall(r"^## (.+)$", prompt, re.MULTILINE)


def test_a_lead_tickets_prompt_starts_with_the_brief_then_names_its_ticket(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_docs(repo, monkeypatch)
    _lead_task(repo, "m1-01-lead")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    system, prompt = jobs[0].system, jobs[0].prompt
    assert system.startswith(OWNER_MD) and _headings(system) == ROLE_SECTIONS["lead-ticket"]
    assert _headings(prompt) == [] and OWNER_MD not in prompt  # ADR 41 item 2: not the message
    assert ".softfield/tasks/ready/m1-01-lead.md" in prompt and '"Your own work" above' in prompt


def test_a_planners_jobs_carry_the_sections_as_their_system_prompt(repo, fake_model, monkeypatch):
    """owner.md, then Authority, Plan, Planning room and Tickets, in the system prompt of every
    run of the session, never in its messages (ADR 41 item 2)."""
    _lead_docs(repo, monkeypatch)
    _plan_message(repo, "f7", "Why one queue?")
    seen: list[tuple[str | None, str, str]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        seen.append((resume, job.system, job.prompt))
        return JobResult(ok=True, text="Yes.", duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _sent_while_writing(monkeypatch, repo, ("f7", "And the switches?"))
    _run(repo)
    [(new, system, first), (resumed, again, second)] = seen
    assert new is None and system.startswith(OWNER_MD) and again == system
    assert _headings(system) == ["Authority", "Plan", "Planning room", "Tickets"]
    assert "Why one queue?" in first and _headings(first) == []
    assert resumed is None and "And the switches?" in second  # F177 D2: fresh, never resumed
    assert _headings(second) == [] and "Low ceremony" not in second


# --- the metrics database (f1 D2, D3) ---------------------------------------------------


def _rows(repo: Path, table: str) -> list[dict[str, object]]:
    conn = sqlite3.connect(_config(repo).metrics_db)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY id")]  # noqa: S608
    finally:
        conn.close()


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


def _undo_and_implement(repo: Path, prompt: str) -> None:
    (repo / "coucou" / "secret.py").unlink()
    _implement(repo, prompt)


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


def test_a_timed_out_attempt_is_a_timeout(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    fake_model.extend([_timed_out, _implement])
    _run(repo, once=True)
    assert [j["outcome"] for j in _rows(repo, "jobs")] == ["timeout", "passed"]


# --- developers on Ollama Cloud (f1-21) -------------------------------------------------

OLLAMA = Agent("ollama-gpt-oss-120b", "opencode", "ollama/gpt-oss:120b-cloud", 6)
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


def _stopped_during_its_gates(repo: Path, fake_model, monkeypatch) -> None:
    """One attempt that finished, then a stop while the runner's gates ran."""
    _add_task(repo, "m1-01-thing")

    def stop(context: gates.GateContext) -> list[GateResult]:
        raise RuntimeError("stopped")

    fake_model.append(_implement)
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


def test_a_database_that_cant_be_opened_does_not_stop_the_session(repo, fake_model):
    _add_task(repo, "m1-01-thing")
    (repo / "var").mkdir()
    (repo / "var" / "a-file").write_text("")
    cfg = replace(_config(repo), metrics_db=repo / "var" / "a-file" / "metrics.sqlite")
    fake_model.append(_implement)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None
    assert [t.result for t in report.tasks] == ["done"]
    assert len([n for n in report.notes if "metrics database" in n]) == 1


# --- the database's projects and tickets (f1 D4) -------------------------------------------


def test_a_session_records_its_project_and_every_ticket_with_its_folder(repo, fake_model):
    lead = write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-lead", "[m1-00-missing]")
    lead.write_text(
        lead.read_text()
        .replace("milestone: 1\n", "milestone: 1\nagent: lead\ndifficulty: 6\n")
        .replace("difficulty: 6\n", "difficulty: 6\ndifficulty_corrected: 7\n")
    )
    write_task(repo / ".softfield" / "tasks" / "done", "m1-00-old")
    stuck = write_task(repo / ".softfield" / "tasks" / "blocked", "f1-02-stuck")
    stuck.write_text(stuck.read_text().replace("milestone: 1\n", "milestone: f1\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    cfg = replace(_config(repo), project_description="Photos for Mum.")
    loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    [project] = _rows(repo, "projects")
    assert (project["name"], project["repo"]) == (repo.name, str(repo))
    assert project["description"] == "Photos for Mum."
    tickets = {t["ticket"]: t for t in _rows(repo, "tickets")}
    assert {k: t["state"] for k, t in tickets.items()} == {
        "m1-00-old": "done",
        "m1-01-lead": "ready",
        "f1-02-stuck": "blocked",
    }
    lead_row = tickets["m1-01-lead"]
    assert (lead_row["title"], lead_row["kind"], lead_row["difficulty"]) == (
        "Make the thing work.",
        "lead",
        6,
    )
    assert lead_row["difficulty_corrected"] == 7
    assert lead_row["body"] == lead.read_text()
    assert json.loads(str(lead_row["depends_on"])) == ["m1-00-missing"]
    assert json.loads(str(lead_row["files"])) == ["coucou/thing.py"]
    assert (
        tickets["m1-00-old"]["kind"] == "developer" and tickets["m1-00-old"]["difficulty"] is None
    )
    milestones = {m["id"]: m["key"] for m in _rows(repo, "milestones")}
    assert milestones[lead_row["milestone_id"]] == "m1"
    assert milestones[tickets["f1-02-stuck"]["milestone_id"]] == "f1"


def test_the_same_session_twice_leaves_the_same_ticket_rows(repo, fake_model):
    _add_task(repo, "m1-01-thing", "[m1-00-missing]")
    write_task(repo / ".softfield" / "tasks" / "done", "m1-00-old")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    _run(repo)
    first = (_rows(repo, "projects"), _rows(repo, "milestones"), _rows(repo, "tickets"))
    _run(repo)
    assert (_rows(repo, "projects"), _rows(repo, "milestones"), _rows(repo, "tickets")) == first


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


def test_a_merged_lead_ticket_is_merged_by_claude(repo, fake_model, fake_lead, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    report = _run(repo)
    [ticket] = _rows(repo, "tickets")
    assert (ticket["state"], ticket["merged_by"]) == ("done", "claude-opus")
    assert (ticket["commit"], ticket["lines_changed"]) == (report.tasks[0].commit, 2)
    _closed_by(repo, "m1-01-lead", report.tasks[0].commit, "ready")


@pytest.mark.parametrize(
    ("difficulty", "agent", "model"), [(3, "claude-sonnet", "sonnet"), (6, "claude-opus", "opus")]
)
def test_a_lead_ticket_runs_on_the_agent_its_difficulty_routes_to(
    repo, fake_model, fake_lead, monkeypatch, capsys, difficulty, agent, model
):
    """ADR 32 items 1 and 4 (F153 D1, D4): the job, the ticket's record and the merged line
    name the routed agent; the commit trailer stays claude-headless."""
    _lead_task(repo, "m1-01-lead")
    path = repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md"
    path.write_text(
        path.read_text().replace("agent: lead\n", f"agent: lead\ndifficulty: {difficulty}\n")
    )
    git(repo, "commit", "-qam", "difficulty")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    roles = {**ROLES, "lead-ticket": ("claude-sonnet", "claude-opus")}
    cfg = replace(_config(repo), roles=roles, lead_first_up_to=4)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["done"]
    assert jobs[0].model == model
    [ticket] = _rows(repo, "tickets")
    assert ticket["merged_by"] == agent
    [job] = [j for j in _rows(repo, "jobs") if j["role"] == "lead-ticket"]
    assert job["agent"] == agent and f"difficulty {difficulty}" in str(job["routing_reason"])
    assert f"✔ [{agent}] m1-01-lead merged" in capsys.readouterr().out
    merge = git(repo, "log", "-1", "--format=%an%n%B", report.tasks[0].commit)
    assert "Agent: claude-headless" in merge
    # F312 D3: authored by the owner, co-authored by the agent that ran it
    name = model.capitalize()
    assert merge.startswith("Test\n")
    assert merge.rstrip().endswith(f"Co-Authored-By: Claude {name} <noreply@anthropic.com>")


def test_an_interrupted_lead_ticket_resumes_on_the_agent_whose_session_it_was(
    repo, fake_model, fake_lead, monkeypatch
):
    """Its difficulty 3 routes to Sonnet now, but Opus's session resumes, on Opus."""
    _lead_task(repo, "m1-01-lead")
    path = repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md"
    path.write_text(path.read_text().replace("agent: lead\n", "agent: lead\ndifficulty: 3\n"))
    git(repo, "commit", "-qam", "difficulty")
    roles = {**ROLES, "lead-ticket": ("claude-sonnet", "claude-opus")}
    cfg = replace(_config(repo), roles=roles, lead_first_up_to=4)
    entry = {"session_id": "s1", "branch": "", "agent": "claude-opus"}
    save_state(State(interrupted={"lead-ticket:m1-01-lead": entry}), cfg.runs_dir / "state.json")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert jobs[0].model == "opus"
    [ticket] = _rows(repo, "tickets")
    assert ticket["merged_by"] == "claude-opus"


def _two_lead_agents(repo: Path, difficulty: int) -> Config:
    """Sonnet then Opus for lead tickets, Sonnet up to 4; the ticket's difficulty set."""
    path = repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md"
    path.write_text(
        path.read_text().replace("agent: lead\n", f"agent: lead\ndifficulty: {difficulty}\n")
    )
    git(repo, "commit", "-qam", "difficulty")
    roles = {**ROLES, "lead-ticket": ("claude-sonnet", "claude-opus")}
    return replace(_config(repo), roles=roles, lead_first_up_to=4)


def _check_all_says(monkeypatch, *oks: bool) -> list[str | None]:
    """Fake check-all passing or failing in turn; main passes the failed checks again."""
    said, calls = list(oks), list[str | None]()

    def check_all(repo, timeout, *, task_id=None, fix=False, only=None):
        if only is not None:
            return [checks.Check(name, True) for name in only]
        calls.append(task_id)
        ok = said.pop(0)
        return [checks.Check("tests", ok, "" if ok else "1 failed")]

    monkeypatch.setattr(checks, "check_all", check_all)
    return calls


@pytest.mark.parametrize(("second", "result"), [(True, "done"), (False, "stopped")])
def test_a_sonnet_lead_ticket_that_fails_check_all_steps_up_to_opus_on_its_branch(
    repo, fake_model, fake_lead, monkeypatch, second, result
):
    """ADR 32 items 2 and 3 (F153 D2, D3): one fresh Opus job on Sonnet's branch, told of the
    earlier work and its check-all; merged by Opus, else blocked with the branch kept. Neither
    merge is checkpointed."""
    _lead_task(repo, "m1-01-lead")
    cfg = _two_lead_agents(repo, 3)
    script, jobs = fake_lead

    def opus_builds_on_it(job, repo_):
        assert "return 42" in (repo_ / "coucou" / "thing.py").read_text()  # not reset
        (repo_ / "coucou" / "more.py").write_text("X = 1\n")

    script.extend([_lead_implements, opus_builds_on_it])
    calls = _check_all_says(monkeypatch, False, second)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == [result]
    assert calls == ["m1-01-lead", "m1-01-lead"]
    assert [j.model for j in jobs] == ["sonnet", "opus"]
    assert jobs[1].kind == "lead-ticket" and "task/m1-01-lead" in jobs[1].prompt
    assert "m1-01-lead/check-all.txt" in jobs[1].prompt
    lead_jobs = [j for j in _rows(repo, "jobs") if j["role"] == "lead-ticket"]
    assert [j["agent"] for j in lead_jobs] == ["claude-sonnet", "claude-opus"]
    assert "steps up" in str(lead_jobs[1]["routing_reason"])
    [ticket] = _rows(repo, "tickets")
    if second:
        assert (ticket["state"], ticket["merged_by"]) == ("done", "claude-opus")
        assert (repo / "coucou" / "more.py").exists()
    else:
        assert ticket["state"] == "blocked"
        blocked = repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md"
        assert "check-all failed" in blocked.read_text()
        assert "task/m1-01-lead" in git(repo, "branch")
        assert "more.py" in git(repo, "show", "--stat", "task/m1-01-lead")
    assert load_state(cfg.runs_dir / "state.json").unchecked == []


def test_a_lead_ticket_the_last_agent_did_is_blocked_at_once(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    cfg = _two_lead_agents(repo, 6)
    script, jobs = fake_lead
    script.append(_lead_implements)
    _check_all_says(monkeypatch, False)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["stopped"]
    assert [j.model for j in jobs] == ["opus"]
    assert (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").exists()


@pytest.mark.parametrize(("setting", "written", "gate", "reason"), _STRUCTURE)
def test_a_structure_failure_blocks_a_lead_ticket_at_once(
    repo, fake_model, fake_lead, monkeypatch, setting, written, gate, reason
):
    """ADR 55 item 6: no step-up, whatever else failed; the branch keeps the work."""
    _lead_task(repo, "m1-01-lead")
    cfg = _two_lead_agents(repo, 3)  # Sonnet's: Opus is there to step up to
    script, jobs = fake_lead
    script.append(_lead_implements)
    said = reason.rsplit("; it needs ", 1)[0]

    def check_all(repo, timeout, *, task_id=None, fix=False, only=None):
        if only is not None:  # main passes them
            return [checks.Check(name, True) for name in only]
        return [
            checks.Check(gate, False, f"{said}\nmore"),
            checks.Check("tests", False, "1 failed"),
        ]

    monkeypatch.setattr(checks, "check_all", check_all)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=True)
    assert report is not None and [t.result for t in report.tasks] == ["stopped"]
    assert [j.model for j in jobs] == ["sonnet"]
    blocked = repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md"
    assert f"reason: {reason}" in blocked.read_text()
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert "return 42" in git(repo, "show", "task/m1-01-lead:coucou/thing.py")


def test_a_sonnet_lead_merge_is_not_checkpointed(repo, fake_model, fake_lead, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    cfg = _two_lead_agents(repo, 3)
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert load_state(cfg.runs_dir / "state.json").unchecked == []


def test_escalated_and_blocked_tickets_get_their_state(repo, fake_model, fake_lead, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m2-01-thing")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch, ok=False)
    fake_model.extend([_stray, _stray, _stray])
    _run(repo)
    states = {t["ticket"]: t["state"] for t in _rows(repo, "tickets")}
    assert states == {"m1-01-lead": "blocked", "m2-01-thing": "escalated"}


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


def test_a_blocked_lead_ticket_warns_with_whats_waiting_before_anything_else_runs(
    repo, fake_model, fake_lead, monkeypatch, capsys
):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-after", "[m1-01-lead]")
    _add_task(repo, "m2-01-other")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch, ok=False)
    fake_model.append(_implement)
    _run(repo)
    out = capsys.readouterr().out
    warning = "⚠ [runner] m1-01-lead blocked: check-all failed; the work is on task/m1-01-lead"
    assert warning in out
    assert "1 ticket waits behind it" in out.split(warning, 1)[1].splitlines()[0]
    assert out.index(warning) < out.index("── m2-01-other")


def test_a_failing_write_is_noted_once_and_the_run_goes_on(repo, fake_model, monkeypatch):
    _add_task(repo, "m1-01-thing")

    def broken(*args: object, **kwargs: object) -> None:
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(metrics, "finish_job", broken)
    fake_model.extend([_stray, _undo_and_implement])
    report = _run(repo, once=True)
    assert [t.result for t in report.tasks] == ["done"]
    notes = [n for n in report.notes if "metrics database" in n]
    assert len(notes) == 1 and "disk I/O error" in notes[0]


# --- recovery after an interruption (ADR 15 item 11) ---------------------------------------


def _state(repo: Path):
    return load_state(_config(repo).runs_dir / "state.json")


def _earlier_run(repo: Path) -> None:
    """Give the interrupted run an earlier folder than the rerun's, which may start the same
    second (the rows are keyed by it)."""
    with sqlite3.connect(_config(repo).metrics_db) as conn:
        conn.execute("UPDATE runs SET run_dir = '20000101-000000'")


def test_an_interrupted_lead_ticket_is_committed_to_its_branch_and_resumed(
    repo, fake_model, monkeypatch, capsys
):
    """2026-10-01: a Ctrl-C left a dirty main and a `running` row, and the next run refused."""
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    outcomes = [TransientError("Connection error.", session_id="s1"), RuntimeError("Ctrl-C")]

    def write_then_blip(job, repo_, timeout, log_path, now, resume=None):
        _implement(repo_, "")
        raise outcomes.pop(0)

    monkeypatch.setattr(claude, "run_claude", write_then_blip)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        _run(repo)
    flight = _state(repo).in_flight
    assert flight is not None
    assert (flight["kind"], flight["ticket"], flight["branch"]) == (
        "lead-ticket",
        "m1-01-lead",
        "task/m1-01-lead",
    )
    assert (flight["agent"], flight["session_id"]) == ("claude-opus", "s1")
    assert isinstance(flight["job_id"], int) and flight["started"]
    assert git(repo, "status", "--porcelain")  # the dirty tree the Ctrl-C left
    _earlier_run(repo)

    resumed: list[tuple[str | None, str, str, str]] = []

    def carry_on(job, repo_, timeout, log_path, now, resume=None):
        branch = git(repo_, "rev-parse", "--abbrev-ref", "HEAD").strip()
        last = git(repo_, "log", "-1", "--format=%s").strip()
        resumed.append((resume, job.prompt, branch, last))
        assert "return 42" in (repo_ / "coucou" / "thing.py").read_text()
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", carry_on)
    capsys.readouterr()
    report = _run(repo)
    [(resume, prompt, branch, last)] = resumed
    assert resume == "s1" and "interrupted" in prompt
    assert (branch, last) == ("task/m1-01-lead", "wip m1-01-lead (interrupted)")
    assert [t.result for t in report.tasks] == ["done"]
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    state = _state(repo)
    assert state.in_flight is None and state.interrupted == {}
    out = capsys.readouterr().out
    assert "[claude-opus] recovered the interrupted lead-ticket m1-01-lead" in out
    first = _rows(repo, "jobs")[0]
    assert (first["outcome"], first["note"]) == ("failed", "interrupted") and first["ended"]
    old = _rows(repo, "runs")[0]
    assert old["verdict"] == "interrupted" and old["ended"]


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


# --- parking and the reserve (ADR 15 items 4, 5 and 10) ------------------------------------


MONDAY = datetime(2026, 10, 5, 16, 0, tzinfo=UTC)  # the week's reset in `_readings_at`


def test_fake_clock_stands_during_subprocess(fake_clock):
    """subprocess calls time.sleep too (first delay 1 ms); it must not move the fake clock."""
    subprocess.run(["sleep", "0.05"], timeout=5)
    assert fake_clock[0] == THURSDAY


def test_subprocess_keeps_the_real_sleep(monkeypatch):
    """A plain counter for ``time.sleep`` must not be touched by ``subprocess.run`` (F399)."""
    calls = 0

    def count_sleep(seconds: float) -> None:
        nonlocal calls
        calls += 1

    monkeypatch.setattr("time.sleep", count_sleep)
    subprocess.run(["sleep", "0.05"], timeout=5)
    assert calls == 0


def _lead_writes(repo_: Path, name: str) -> None:
    (repo_ / "coucou" / f"{name}.py").write_text(f"NAME = {name!r}\n")


def test_a_limited_lead_ticket_parks_a_local_ticket_runs_and_it_resumes_after_the_reset(
    repo, fake_model, fake_clock, monkeypatch, capsys
):
    """f1-03, 2026-09-30: a limit pause idled the GPU for 15 min (ADR 15 item 10)."""
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=1)
    events: list[str] = []
    resumed: list[tuple[str | None, str, str, str]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if not events:
            events.append("lead limited")
            _lead_writes(repo_, "lead")
            raise UsageLimited(resets, session_id="s1")
        events.append("lead resumed")
        branch = git(repo_, "rev-parse", "--abbrev-ref", "HEAD").strip()
        last = git(repo_, "log", "-1", "--format=%s").strip()
        resumed.append((resume, job.prompt, branch, last))
        assert (repo_ / "coucou" / "lead.py").is_file()  # its work, kept on its branch
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    def local(repo_: Path, prompt: str) -> None:
        events.append("local ran")
        assert session.now() < resets  # while the lead ticket waits
        _implement(repo_, prompt)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(local)
    report = _run(repo)
    assert events == ["lead limited", "local ran", "lead resumed"]
    [(resume, prompt, branch, last)] = resumed
    assert resume == "s1" and "usage limit" in prompt
    assert (branch, last) == ("task/m1-01-lead", "wip m1-01-lead (parked)")
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-02-thing", "done"),
        ("m1-01-lead", "done"),
    ]
    assert fake_clock[0] > resets  # it slept until the reset, with nothing else to run
    state = _state(repo)
    assert state.parked == {} and state.interrupted == {} and state.in_flight is None
    assert git(repo, "status", "--porcelain") == ""
    first = _rows(repo, "jobs")[0]
    assert (first["role"], first["outcome"], first["note"]) == ("lead-ticket", "failed", "parked")
    out = capsys.readouterr().out
    assert "⏸ [claude-opus] Claude usage limit, m1-01-lead parked · resumes 13:00" in out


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


def _parked_last_attempt(cfg: Config, subject: str, created: datetime) -> None:
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, cfg.project_name, repo=str(cfg.repo))
        row = metrics.queue_job(
            conn, project, "last-attempt", subject, "failed", created.isoformat()
        )
        later = (session.now() + timedelta(hours=3)).isoformat()
        conn.execute("UPDATE work_queue SET not_before = ? WHERE id = ?", (later, row))
        conn.commit()
    finally:
        conn.close()


def test_the_plan_names_the_older_last_resort_next_before_any_pre_review(
    repo, fake_clock, monkeypatch
):
    """F294 D4: with nothing that can go, "Next:" names the older parked last attempt, not the
    pre-review; with a ticket that can go, that ticket."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-thing")
    cfg = replace(_config(repo), roles=IDLE_ROLES)
    monkeypatch.setattr(loop, "pre_review_pick", lambda *a: "m1")
    _parked_last_attempt(cfg, "m1-02-thing", session.now() - timedelta(hours=2))
    _parked_last_attempt(cfg, "m1-01-thing", session.now() - timedelta(hours=1))
    plan = loop.factory_plan([cfg], session.now())
    assert plan.picked is None
    assert plan.next_up == "m1-02-thing's last attempt: Copilot's direction, then the local model"
    assert plan.facts[-1] == f"Next: {plan.next_up} ({cfg.project_name})"
    _add_task(repo, "m1-03-thing")
    goes = loop.factory_plan([cfg], session.now())
    assert goes.next_up == "m1-03-thing"


def test_the_plan_lists_the_pre_review_as_a_job_that_goes_when_nothing_else_can(
    repo, fake_clock, monkeypatch
):
    """F279 D12: with a pre-review due, its row is in group `jobs`; it is the pick with nothing
    else to start, and is in `waits`, its place kept, when a ticket can go (F355 D1)."""
    cfg = replace(_config(repo), roles=IDLE_ROLES)
    monkeypatch.setattr(loop, "pre_review_pick", lambda *a: "m1")
    metrics.open_db(cfg.metrics_db).close()
    plan = loop.factory_plan([cfg], session.now())
    [line] = [line for line in plan.lines if line.kind == "pre-review"]
    assert (line.subject, line.group, line.who, line.waits) == ("m1", dispatch.JOBS, None, None)
    assert line.reason == "Copilot reads it while Claude is out"
    assert plan.lines[plan.picked or 0] is line
    _add_task(repo, "m1-01-thing")
    busy = loop.factory_plan([cfg], session.now())
    [line] = [line for line in busy.lines if line.kind == "pre-review"]
    assert (line.group, line.waits) == (dispatch.WAITS, "goes when nothing else can start")
    assert [line.subject for line in busy.lines] == ["m1", "m1-01-thing"]
    assert busy.lines[busy.picked or 0].subject == "m1-01-thing"


def test_the_plan_has_no_pre_review_line_when_none_is_due(repo, fake_clock, monkeypatch):
    cfg = replace(_config(repo), roles=IDLE_ROLES)
    monkeypatch.setattr(loop, "pre_review_pick", lambda *a: None)
    plan = loop.factory_plan([cfg], session.now())
    assert [line for line in plan.lines if line.kind == "pre-review"] == []


def _readings_at(repo: Path, week_used: float) -> None:
    """Claude's latest readings, as f1-44 records them: the week resets on Monday."""
    conn = metrics.open_db(_config(repo).metrics_db)
    at = (THURSDAY - timedelta(hours=2)).isoformat()
    monday = MONDAY.isoformat()
    soon = (THURSDAY + timedelta(hours=2)).isoformat()
    for window, value, resets in (("five_hour", 0.07, soon), ("seven_day", week_used, monday)):
        metrics.add_usage_event(
            conn, "claude-sonnet", at, "reading", window=window, value=value, resets_at=resets
        )
    conn.close()


def _switch_on(repo: Path, *switches: str, at: datetime = THURSDAY) -> None:
    """The owner turned ``switches`` on at ``at`` (`runner reserve … on`, f8 D4)."""
    path = _config(repo).runs_dir / "state.json"
    state = load_state(path)
    state.switches.update({switch: at.isoformat() for switch in switches})
    save_state(state, path)


def test_with_the_week_switch_on_a_lead_ticket_at_the_reserve_runs(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch, capsys
):
    _readings_at(repo, 0.79)
    _switch_on(repo, "week")
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    script, _ = fake_lead
    script.extend([_lead_implements, lambda job, repo_: _lead_writes(repo_, "second")])
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    assert "[y/N]" not in capsys.readouterr().out and fake_clock[0] == THURSDAY
    assert _rows(repo, "owner_items") == []


def test_with_the_week_switch_off_a_lead_ticket_at_the_reserve_goes_after_the_developers(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch, capsys
):
    """ADR 50 item 2: no park and no desk item; the developer's ticket goes first, and the lead
    ticket fills the gap after it."""
    _readings_at(repo, 0.79)
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    script, _ = fake_lead
    script.append(lambda job, repo_: _lead_writes(repo_, "lead"))
    _passes(monkeypatch)
    fake_model.append(_implement)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-02-thing", "done"),
        ("m1-01-lead", "done"),
    ]
    assert _state(repo).parked == {}
    assert _rows(repo, "owner_items") == []
    assert "[y/N]" not in capsys.readouterr().out
    assert fake_clock[0] == THURSDAY  # it didn't sleep till Monday for the owner


def test_past_the_mark_lead_tickets_with_nothing_else_to_run_all_go_with_no_switch(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 50 item 2: with no developer ticket free, past the week's mark, the lead tickets fill
    the gap in the board's order, the switch off, and no desk item asks."""
    _readings_at(repo, 0.79)
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    script, _ = fake_lead
    script.extend([_lead_implements, lambda job, repo_: _lead_writes(repo_, "second")])
    _passes(monkeypatch)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-01-lead", "done"),
        ("m1-02-lead", "done"),
    ]
    assert _state(repo).parked == {}
    assert _rows(repo, "owner_items") == []
    assert [run["reserve"] for run in _rows(repo, "runs")] == [0]


def test_a_switch_turned_on_24_hours_ago_reads_off_and_asks_nothing(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """The owner, 2026-10-04: on lasts 24 hours; then it is off, quietly (F97 D7). The
    lead ticket goes as a gap filler all the same (ADR 50)."""
    _readings_at(repo, 0.79)
    _switch_on(repo, "week", at=THURSDAY - timedelta(hours=24))
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    assert _state(repo).switches == {}
    assert [i for i in _rows(repo, "owner_items") if i["kind"] == "reserve"] == []


@pytest.mark.parametrize("week_used", [0.1, 0.38])
def test_a_lead_ticket_under_the_weeks_pace_line_runs_with_the_switch_off(
    repo, fake_model, fake_lead, fake_clock, monkeypatch, week_used
):
    """ADR 44 item 1: Thursday's line is 38%."""
    _readings_at(repo, week_used)
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert _rows(repo, "owner_items") == []


def test_a_lead_ticket_over_the_line_and_short_of_the_reserve_goes_when_nothing_else_can(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """ADR 50 item 2: 0.5 on a Thursday is past the week's pace line; the line orders only."""
    _readings_at(repo, 0.5)
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert _state(repo).parked == {} and _rows(repo, "owner_items") == []


def _week_read(
    repo: Path, used: float, resets: datetime, five_hour: float = 0.07, age: float = 2
) -> None:
    """Claude's latest readings: the week ``used`` until ``resets``."""
    conn = metrics.open_db(_config(repo).metrics_db)
    at = (THURSDAY - timedelta(hours=age)).isoformat()
    for window, value, ends in (
        ("five_hour", five_hour, THURSDAY + timedelta(hours=2)),
        ("seven_day", used, resets),
    ):
        metrics.add_usage_event(
            conn,
            "claude-sonnet",
            at,
            "reading",
            window=window,
            value=value,
            resets_at=ends.isoformat(),
        )
    conn.close()


LINE_33 = THURSDAY + timedelta(hours=112.8)  # the week's reset with its pace line at 33% now
LAST_10 = THURSDAY + timedelta(hours=16)  # the week's reset, with its last 10% begun


def _both_choose(repo: Path, capsys) -> tuple[str | None, str | None]:
    """The next ticket, by the runner's pick and by the dry run, from the same state."""
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    capsys.readouterr()
    s = session.open_session(_config(repo))
    ready = load_dir(s.tasks_dir("ready"), 150)
    task = loop._next_task(s, ready, set(), set())
    session.close_session(s)
    capsys.readouterr()
    last = _dry_run(repo, capsys).strip().splitlines()[-1]
    dry = last.removeprefix("next: ")
    return (task.id if task else None), (None if dry == "nothing" else dry)


def _lead_and_developer(repo: Path) -> None:
    _on_card(repo, "f1-01-lead", 1, agent="lead")
    _on_card(repo, "f2-01-thing", 2)


def _parked_past_its_reset(repo: Path) -> None:
    """f3-01, a lead ticket Claude's limit stopped mid-work, its reset passed."""
    _on_card(repo, "f3-01-parked", 3, agent="lead")
    path = _config(repo).runs_dir / "state.json"
    state = load_state(path)
    state.parked["f3-01-parked"] = {
        "kind": "lead-ticket",
        "branch": "task/f3-01-parked",
        "session_id": "s1",
        "resets_at": (THURSDAY - timedelta(hours=1)).isoformat(),
    }
    save_state(state, path)


@pytest.mark.parametrize(
    ("used", "resets", "five_hour", "lever", "lane", "parked", "tickets", "expected"),
    [
        pytest.param(0.65, LINE_33, 0.07, False, False, False, "both", "f2-01-thing", id="over"),
        pytest.param(
            0.65, LINE_33, 0.07, False, False, False, "lead", "f1-01-lead", id="over-only-lead"
        ),
        pytest.param(0.80, LINE_33, 0.07, False, False, False, "both", "f2-01-thing", id="mark"),
        pytest.param(
            0.80, LINE_33, 0.07, False, False, False, "lead", "f1-01-lead", id="mark-only-lead"
        ),
        pytest.param(1.0, LINE_33, 0.07, False, False, False, "lead", None, id="week-full"),
        pytest.param(1.0, LINE_33, 0.07, False, False, False, "both", "f2-01-thing", id="full-dev"),
        pytest.param(
            0.10, LINE_33, 0.80, False, False, False, "lead", "f1-01-lead", id="five-only-lead"
        ),
        pytest.param(0.10, LINE_33, 1.0, False, False, False, "lead", None, id="five-full"),
        pytest.param(0.10, LINE_33, 1.0, False, False, False, "both", "f2-01-thing", id="five-dev"),
        pytest.param(0.20, LINE_33, 0.07, False, False, False, "both", "f1-01-lead", id="under"),
        pytest.param(0.65, LINE_33, 0.07, True, False, False, "both", "f1-01-lead", id="lever"),
        pytest.param(0.65, LINE_33, 0.07, False, True, False, "both", "f1-01-lead", id="lane"),
        pytest.param(0.72, LAST_10, 0.07, False, False, False, "both", "f1-01-lead", id="last-10"),
        pytest.param(0.10, LINE_33, 0.80, False, False, False, "both", "f2-01-thing", id="five"),
        pytest.param(0.65, LINE_33, 0.07, False, False, True, "both", "f3-01-parked", id="parked"),
    ],
)
def test_the_runner_and_the_dry_run_choose_the_same_next_ticket(
    repo, fake_clock, capsys, used, resets, five_hour, lever, lane, parked, tickets, expected
):
    """ADR 44 item 9: on 2026-11-04 the dry run said lead tickets waited, and the runner started
    bug-59."""
    _week_read(repo, used, resets, five_hour)
    if tickets == "both":
        _lead_and_developer(repo)
    else:
        _on_card(repo, "f1-01-lead", 1, agent="lead")
    if lever:
        _switch_on(repo, "week")
    if lane:
        _fast_lane(repo, "f1", 1)
    if parked:
        _parked_past_its_reset(repo)
    assert _both_choose(repo, capsys) == (expected, expected)
    if tickets == "lead" and expected is None:  # held at the limit: no park and no desk item
        assert _state(repo).parked == {} and _rows(repo, "owner_items") == []


def test_the_dry_run_reads_a_refusal_as_the_runner_does(repo, fake_clock, capsys):
    """F219 D3: one set of windows. A refusal rests the week, and the lead ticket waits."""
    _week_read(repo, 0.10, LINE_33)
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(conn, "claude-sonnet", THURSDAY.isoformat(), "refusal")
    conn.close()
    _lead_and_developer(repo)
    assert _both_choose(repo, capsys) == ("f2-01-thing", "f2-01-thing")


def test_with_the_week_resting_after_a_refusal_no_lead_ticket_fills_the_gap(
    repo, fake_clock, capsys
):
    """ADR 50 item 3: only Claude's real limit stops lead work, a rest included."""
    _week_read(repo, 0.65, LINE_33)
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(conn, "claude-sonnet", THURSDAY.isoformat(), "refusal")
    conn.close()
    _on_card(repo, "f1-01-lead", 1, agent="lead")
    assert _both_choose(repo, capsys) == (None, None)


def test_the_dry_runs_lead_line_says_the_limit_a_parked_job_keeps_it_behind(
    repo, fake_clock, capsys
):
    """F219's review: the pick leaves a lead ticket while a review is parked for a limit, and the
    line said "runnable" beside it."""
    _week_read(repo, 0.10, LINE_33)
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    resets = (THURSDAY + timedelta(hours=1)).isoformat()
    metrics.queue_job(conn, project, "review", "m9", "its review", THURSDAY.isoformat(), resets)
    conn.close()
    _lead_and_developer(repo)
    out = _dry_run(repo, capsys)
    assert "f1-01-lead: Claude is limited until" in out
    assert out.strip().splitlines()[-1] == "next: f2-01-thing"


def test_over_the_line_a_fast_lane_ticket_waits_while_a_window_rests(repo, fake_clock, capsys):
    """ADR 35 item 5: the lane gets past the line and the reserves, never a real limit."""
    _week_read(repo, 0.65, LINE_33)
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(conn, "claude-sonnet", THURSDAY.isoformat(), "refusal")
    conn.close()
    _lead_and_developer(repo)
    _fast_lane(repo, "f1", 1)
    assert _both_choose(repo, capsys) == ("f2-01-thing", "f2-01-thing")


def test_a_protected_developer_ticket_is_held_as_the_lead_ticket_it_is(repo, fake_clock, capsys):
    """F219's Context: the pick tells a lead ticket as the dry run does, by `router.lead_only`."""
    _week_read(repo, 0.65, LINE_33)
    _on_card(repo, "f1-01-protected", 1)
    path = repo / ".softfield" / "tasks" / "ready" / "f1-01-protected.md"
    path.write_text(path.read_text().replace("  - coucou/thing.py\n", "  - runner/a.py\n", 1))
    (repo / ".softfield" / "protected-paths.txt").write_text("runner/**\n")
    _on_card(repo, "f2-01-thing", 2)
    assert _both_choose(repo, capsys) == ("f2-01-thing", "f2-01-thing")


def test_a_five_hour_park_is_dropped_at_the_start_of_a_run(repo, fake_clock):
    """ADR 50 item 3: an older run's park at the 5-hour mark goes, with its desk item."""
    _week_read(repo, 0.65, LINE_33)
    path = _config(repo).runs_dir / "state.json"
    state = load_state(path)
    state.parked["f1-01-lead"] = {
        "kind": "five-hour",
        "branch": "",
        "session_id": "",
        "resets_at": (THURSDAY - timedelta(hours=1)).isoformat(),
        "five_hour": True,
    }
    save_state(state, path)
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    metrics.upsert_owner_item(
        conn,
        project,
        "five-hour",
        "f1-01-lead",
        text="…",
        command="…",
        created=THURSDAY.isoformat(),
    )
    conn.close()
    _run(repo, once=True)
    assert _state(repo).parked == {}
    assert all(i["resolved"] for i in _rows(repo, "owner_items"))


def test_an_old_reserve_park_and_its_desk_item_are_cleared_at_the_start_of_a_run(repo, fake_clock):
    """ADR 44's last line. A lapsed switch's old item is answered too (F97 D7)."""
    _readings_at(repo, 0.5)
    _lead_task(repo, "m1-01-lead")
    path = _config(repo).runs_dir / "state.json"
    state = load_state(path)
    state.parked["m1-01-lead"] = {
        "kind": "reserve",
        "branch": "",
        "session_id": "",
        "resets_at": MONDAY.isoformat(),
        "text": "m1-01-lead waits for Claude's reserve",
    }
    save_state(state, path)
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    for subject in ("m1-01-lead", "week"):
        metrics.upsert_owner_item(
            conn, project, "reserve", subject, text="…", command="…", created=THURSDAY.isoformat()
        )
    conn.close()
    s = session.open_session(_config(repo))
    assert s.state.parked == {} and _state(repo).parked == {}
    items = {i["subject"]: i["resolved"] for i in _rows(repo, "owner_items")}
    assert items["m1-01-lead"] is not None and items["week"] is not None
    session.close_session(s)


def test_support_roles_use_the_reserve_with_the_switch_off(repo, fake_model, fake_lead, fake_clock):
    _readings_at(repo, 0.95)
    _escalate_on_protected(repo, fake_model)
    script, jobs = fake_lead
    script.append(lambda job, repo_: None)  # Sonnet's last attempt, in the direction's place
    fake_model.pop()  # Qwen's third attempt isn't taken
    report = loop.run_session(
        replace(_config(repo), roles=LAST_TRY), once=False, dry_run=False, escalate=False
    )
    assert report is not None
    assert [(j.kind, j.model) for j in jobs] == [("last-attempt", "sonnet")]
    assert report.tasks[0].result == "escalated"


def _ask_from_the_dashboard(repo: Path, kind: str, subject=None, value=None) -> int:
    """The dashboard's write (f5 D1): a request row for the run's project."""
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        return metrics.add_request(conn, project, kind, subject, value, session.now().isoformat())
    finally:
        conn.close()


def _implement_other(repo: Path, prompt: str) -> None:
    (repo / "coucou" / "other.py").write_text("def other() -> int:\n    return 7\n")


def _holds_then_resumes(
    repo: Path,
    monkeypatch,
    seen: list[tuple[object, ...]],
    meanwhile: Callable[[], object] | None = None,
) -> list[float]:
    """The run's sleeps; at each, what the run says and which jobs ran. The owner does
    ``meanwhile`` at the first poll and resumes at the second, from the dashboard."""
    slept: list[float] = []
    clock_sleep = time.sleep  # fake_clock's

    def phone(seconds: float) -> None:
        [run] = _rows(repo, "runs")
        seen.append((run["activity"], len(_rows(repo, "jobs"))))
        if not slept and meanwhile is not None:
            meanwhile()
        if len(slept) == 1:
            _ask_from_the_dashboard(repo, "resume")
        slept.append(seconds)
        clock_sleep(seconds)

    monkeypatch.setattr("time.sleep", phone)
    return slept


def test_a_pause_stops_the_attempt_then_holds_until_the_owner_resumes(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 64, one project's standing run: the attempt stops, the run holds, and after the resume
    the same attempt goes on before the next ticket."""
    monkeypatch.setattr(session, "HEARTBEAT_EVERY", 0.05)
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-other")

    def paused_meanwhile(repo_: Path, prompt: str) -> None:
        (repo_ / "coucou" / "helper.py").write_text("HELP = 1\n")
        _ask_from_the_dashboard(repo, "pause")
        procs.run_bounded(["sleep", "30"], repo_, 60)  # the developer, working

    def carry_on(repo_: Path, prompt: str) -> None:
        assert (repo_ / "coucou" / "helper.py").is_file()  # its work was kept
        _implement(repo_, prompt)

    fake_model.extend([paused_meanwhile, carry_on, _implement_other])
    seen: list[tuple[object, ...]] = []
    slept = _holds_then_resumes(repo, monkeypatch, seen)
    cfg = replace(_config(repo), checkpoint_every=3)  # two merges: no checkpoint
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None
    assert [(t.id, t.result, t.attempts, t.timeouts) for t in report.tasks] == [
        ("m1-01-thing", "done", 1, 0),
        ("m1-02-other", "done", 1, 0),
    ]
    assert slept == [5.0, 5.0]
    assert seen == [("paused by you", 1), ("paused by you", 1)]
    stopped, again, _other = _rows(repo, "jobs")
    assert (stopped["outcome"], stopped["note"]) == ("failed", "paused by you")
    assert (stopped["attempt"], again["attempt"], again["outcome"]) == (1, 1, "passed")
    assert str(again["started"]) >= (THURSDAY + timedelta(seconds=10)).isoformat()
    assert any("paused by you" in note for note in report.notes)
    assert _state(repo).owner_pause is None
    assert [r["done"] is not None for r in _rows(repo, "owner_requests")] == [True, True]
    # "What clogged the line": the pause is the owner's, not a limit's wait.
    events = [(e["kind"], e["at"], e["resets_at"]) for e in _rows(repo, "usage_events")]
    assert events == [("pause", THURSDAY.isoformat(), fake_clock[0].isoformat())]


def test_a_paused_runner_that_restarts_stays_paused(repo, fake_model, fake_clock, monkeypatch):
    """The pause is in state.json: a restart (a runner change, a crash) picks nothing until
    the owner resumes."""
    _add_task(repo, "m1-01-thing")
    since = (THURSDAY - timedelta(minutes=30)).isoformat()
    save_state(State(owner_pause=since), _config(repo).runs_dir / "state.json")
    fake_model.append(_implement)
    seen: list[tuple[object, ...]] = []
    slept = _holds_then_resumes(repo, monkeypatch, seen)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    assert seen == [("paused by you", 0), ("paused by you", 0)]
    assert len(slept) == 2 and _state(repo).owner_pause is None


def test_every_project_holds_for_a_pause_another_projects_request_took(repo):
    """2026-11-18: the pause sat in travel-companion's state, and Softfield's queued direction
    and its last attempt ran under it. Each project takes the factory's pause at its pick,
    and lets it go once it is resumed, whichever project the resume came from."""
    s = session.open_session(_config(repo))
    assert s.db is not None and s.state.owner_pause is None
    since = THURSDAY.isoformat()
    metrics.add_usage_event(s.db, session.RUNNER_AGENT, since, metrics.OWNER_PAUSE)  # elsewhere
    loop.apply_owner_requests(s)
    assert s.state.owner_pause == since
    later = (THURSDAY + timedelta(minutes=20)).isoformat()
    metrics.add_usage_event(s.db, session.RUNNER_AGENT, since, metrics.OWNER_PAUSE, resets_at=later)
    loop.apply_owner_requests(s)
    assert s.state.owner_pause is None
    session.close_session(s)


def test_a_projects_own_pause_with_no_event_is_kept(repo):
    """A pause in state.json alone (written before its event was, or by an older runner) holds
    until a resume: no open event is not a resume."""
    since = THURSDAY.isoformat()
    save_state(State(owner_pause=since), _config(repo).runs_dir / "state.json")
    s = session.open_session(_config(repo))
    loop.apply_owner_requests(s)
    assert s.state.owner_pause == since
    session.close_session(s)


def test_a_paused_runner_with_nothing_to_do_holds_rather_than_ends(
    repo, fake_model, fake_clock, monkeypatch
):
    """A None pick while paused neither ends the run nor sleeps to a reset."""
    save_state(State(owner_pause=THURSDAY.isoformat()), _config(repo).runs_dir / "state.json")
    seen: list[tuple[object, ...]] = []
    slept = _holds_then_resumes(repo, monkeypatch, seen)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=False)
    assert slept == [5.0, 5.0]
    assert _state(repo).paused_until is None  # not a limit's pause


def test_a_resume_while_the_run_holds_is_taken_at_the_first_poll(
    repo, fake_model, fake_clock, monkeypatch
):
    """f6-22: the hold polls every 5 s, not the 25% wait's minute; the owner's first Resume
    took 45 s and looked broken."""
    save_state(State(owner_pause=THURSDAY.isoformat()), _config(repo).runs_dir / "state.json")
    slept: list[float] = []
    clock_sleep = time.sleep  # fake_clock's

    def phone(seconds: float) -> None:
        if not slept:  # the run holds: the owner resumes at once
            _ask_from_the_dashboard(repo, "resume")
        slept.append(seconds)
        clock_sleep(seconds)

    monkeypatch.setattr("time.sleep", phone)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=False)
    assert slept == [5.0]
    assert _done_at(repo, "resume") == (THURSDAY + timedelta(seconds=5)).isoformat()
    assert _state(repo).owner_pause is None


def _done_at(repo: Path, kind: str) -> str:
    [request] = [r for r in _rows(repo, "owner_requests") if r["kind"] == kind]
    assert request["done"] is not None
    return str(request["done"])


def test_a_message_and_a_plant_while_paused_wait_for_the_resume(
    repo, fake_model, fake_clock, monkeypatch, capsys
):
    """ADR 54 items 1 and 2 (the owner, 2026-11-25: "i'd rather have the pause actually pause
    everything"): during the hold the owner's message and plant stay unapplied and nothing is
    committed; at the resume both are applied, in the order they came, before the first pick,
    and the lead answers them before the ticket goes."""
    _add_task(repo, "m1-01-thing")
    save_state(State(owner_pause=THURSDAY.isoformat()), _config(repo).runs_dir / "state.json")
    fake_model.append(_implement)
    title = json.dumps(
        {"title": "Rubber ducks", "thoughts": "Yellow.", "area": "product", "ask": True}
    )
    planned: list[tuple[str, bool]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        planned.append((job.kind, _state(repo).owner_pause is not None))
        return JobResult(ok=True, text='Yes.\n```json\n{"points": []}\n```', duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    head = git(repo, "rev-parse", "HEAD")
    during: list[tuple[str, list[object]]] = []

    def owner_sends() -> None:
        _plan_message(repo, "f7", "Shall we split it?")
        _ask_from_the_dashboard(repo, "plant", None, title)

    seen: list[tuple[object, ...]] = []
    slept = _holds_then_resumes(repo, monkeypatch, seen, owner_sends)
    real_sleep = time.sleep

    def watch(seconds: float) -> None:  # what the hold did since the owner sent them
        real_sleep(seconds)
        done = [r["done"] for r in _rows(repo, "owner_requests") if r["kind"] != "resume"]
        during.append((git(repo, "rev-parse", "HEAD"), done))

    monkeypatch.setattr("time.sleep", watch)
    report = _run(repo)
    # The hold applied neither and committed nothing
    assert slept == [5.0, 5.0]
    assert during[1] == (head, [None, None])  # after a poll of the hold, before the resume
    assert seen == [("paused by you", 0), ("paused by you", 0)]
    # At the resume: both applied, the message first, then the planner jobs, then the ticket
    resumed = _done_at(repo, "resume")
    sent = [r for r in _rows(repo, "owner_requests") if r["kind"] != "resume"]
    assert sent and all(str(r["done"]) >= resumed for r in sent)
    owners = [m for m in _messages(repo) if m["author"] == "owner"]
    assert [m["text"] for m in owners] == ["Shall we split it?", "Rubber ducks\n\nYellow."]
    assert planned == [("planner", False), ("planner", False)]
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    [card] = (repo / ".softfield" / "cards").glob("*-rubber-ducks.md")
    assert git(repo, "log", "-1", "--format=%s", "--", str(card)).endswith(" planted\n")
    out = capsys.readouterr().out
    assert out.count("Paused by you since") == 1
    assert "nothing runs until you resume; what you send waits for it" in out
    assert out.count("Resumed by you.") == 1


def _resumes_onto(repo: Path, monkeypatch, mess: Callable[[], object], tidy: Callable[[], object]):
    """The owner resumes at the first poll with ``mess`` left in the folder, and ``tidy``s it
    at the third. The run's activity at each poll; the requests at the end."""
    seen: list[object] = []
    clock_sleep = time.sleep  # fake_clock's

    def phone(seconds: float) -> None:
        [run] = _rows(repo, "runs")
        seen.append(run["activity"])
        if len(seen) == 1:
            mess()
            _ask_from_the_dashboard(repo, "resume")
        if len(seen) == 3:
            tidy()
        clock_sleep(seconds)

    monkeypatch.setattr("time.sleep", phone)
    return seen


FOLDER_CHANGED = (
    "Idle: the folder has changes that aren't committed: commit or undo them, then resume"
)


def test_a_resume_onto_a_folder_with_changes_holds_until_they_are_committed(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 54 item 6: the folder is the owner's while paused; the run resumes onto a clean
    main only, at the poll after they commit, without a second resume."""
    _add_task(repo, "m1-01-thing")
    save_state(State(owner_pause=THURSDAY.isoformat()), _config(repo).runs_dir / "state.json")
    fake_model.append(_implement)
    notes = repo / "notes.md"

    def commit() -> None:
        git(repo, "add", "notes.md")
        git(repo, "commit", "-q", "-m", "the owner's notes")

    seen = _resumes_onto(repo, monkeypatch, lambda: notes.write_text("mine\n"), commit)
    report = _run(repo)
    assert seen == ["paused by you", FOLDER_CHANGED, FOLDER_CHANGED]
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    [ticket] = _rows(repo, "jobs")
    assert str(ticket["started"]) >= (THURSDAY + timedelta(seconds=15)).isoformat()
    assert [r["kind"] for r in _rows(repo, "owner_requests")] == ["resume"]  # asked once


def test_a_resume_onto_a_folder_off_main_holds_until_it_is_back(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 54 item 6: the same for a folder left on another branch; it names the branch."""
    _add_task(repo, "m1-01-thing")
    save_state(State(owner_pause=THURSDAY.isoformat()), _config(repo).runs_dir / "state.json")
    fake_model.append(_implement)
    seen = _resumes_onto(
        repo,
        monkeypatch,
        lambda: git(repo, "checkout", "-q", "-b", "mine"),
        lambda: git(repo, "checkout", "-q", "main"),
    )
    report = _run(repo)
    off = "Idle: the folder is on mine, not main: go back to main, then resume"
    assert seen == ["paused by you", off, off]
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]


def test_a_queue_request_made_during_a_run_is_applied_at_the_next_pick(repo, fake_model):
    write_task(repo / ".softfield" / "tasks" / "later", "m1-01-thing")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "set aside")
    asked = _ask_from_the_dashboard(repo, "queue", "m1-01-thing")
    fake_model.append(_implement)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    [request] = [r for r in _rows(repo, "owner_requests") if r["id"] == asked]
    assert request["done"] is not None and request["result"] == "queued m1-01-thing"
    subjects = git(repo, "log", "--format=%s").splitlines()
    assert "queue m1-01-thing" in subjects


def test_a_restart_tries_a_ticket_parked_for_a_limit_again_at_once(
    repo, fake_model, fake_clock, monkeypatch
):
    """2026-10-01: the owner reset the allowance, pressed Ctrl-C and restarted, and the runner
    still waited out the reset it had stored. A restart asks Claude again; still limited, the
    ticket parks again on the reset Claude names."""
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=2)
    calls: list[tuple[str | None, datetime]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((resume, session.now()))
        if len(calls) == 1:
            _lead_writes(repo_, "lead")
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    class CtrlC(Exception):
        pass

    def ctrl_c(seconds: float) -> None:
        raise CtrlC

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr("time.sleep", ctrl_c)
    with pytest.raises(CtrlC):
        _run(repo)
    assert _state(repo).parked["m1-01-lead"]["resets_at"] == resets.isoformat()
    report = _run(repo)
    assert calls == [(None, THURSDAY), ("s1", THURSDAY)]  # resumed without waiting
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-lead", "done")]
    assert _state(repo).parked == {}


def test_a_parked_ticket_keeps_claudes_reset_until_it_runs_again(
    repo, fake_model, fake_clock, monkeypatch
):
    """f1-51: f1-22's stored reset said 23:00 while Claude's refusal said 01:40: a start that
    never reached the ticket had written its own time over it."""
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=2)
    calls: list[str | None] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append(resume)
        if len(calls) == 1:
            _lead_writes(repo_, "lead")
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    class CtrlC(Exception):
        pass

    def ctrl_c(seconds: float) -> None:
        raise CtrlC

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr("time.sleep", ctrl_c)
    with pytest.raises(CtrlC):
        _run(repo)
    fake_clock[0] += timedelta(minutes=30)
    (repo / "stray.txt").write_text("the owner's")
    with pytest.raises(session.RunnerError):  # a start that stops before any ticket
        session.open_session(_config(repo))
    (repo / "stray.txt").unlink()
    s = session.open_session(_config(repo))  # and one that is stopped before it gets there
    session._finish_run(s, "interrupted")
    assert _state(repo).parked["m1-01-lead"]["resets_at"] == resets.isoformat()
    report = _run(repo)
    assert calls == [None, "s1"]  # still tried again at once
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-lead", "done")]


# --- what the run is doing (f1-51, f1 D3 amended) -------------------------------------------


def _activity(repo: Path) -> tuple[object, object]:
    run = _rows(repo, "runs")[-1]
    return run["activity"], run["waiting_until"]


def _activities(monkeypatch) -> list[str | None]:
    """Every activity the runner writes on its run, in order."""
    written: list[str | None] = []
    real = metrics.update_run_activity

    def update(conn, run_id, activity, waiting_until=None):
        written.append(activity)
        real(conn, run_id, activity, waiting_until)

    monkeypatch.setattr(metrics, "update_run_activity", update)
    return written


def test_the_run_says_what_it_does_between_two_tickets(repo, fake_model, monkeypatch):
    """f2-03: between two tickets the page said a bare "Running"."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-other")
    fake_model.extend([_implement, lambda repo_, prompt: _lead_writes(repo_, "other")])
    activities = _activities(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    assert None not in activities  # never empty while the run lives
    assert activities[0] == "picking the next ticket"
    assert activities.count("picking the next ticket") >= 3  # before, between and after
    assert "m1-01-thing" in activities and "m1-02-other" in activities
    [run] = _rows(repo, "runs")
    assert run["ended"] is not None and (run["activity"], run["waiting_until"]) == (None, None)


def test_a_ctrl_c_leaves_no_run_alive_or_on_the_reserve(repo, fake_model, monkeypatch):
    """f2-03: after a Ctrl-C, run 20261002-055804 kept ended NULL and reserve 1, so the page
    said "on Claude's reserve" until the heartbeat went stale."""
    _switch_on(repo, "week", at=session.now())
    _add_task(repo, "m1-01-thing")

    def ctrl_c(repo_: Path, prompt: str) -> None:
        raise KeyboardInterrupt

    fake_model.append(ctrl_c)
    with pytest.raises(KeyboardInterrupt):
        _run(repo)
    [run] = _rows(repo, "runs")
    assert run["ended"] is None and run["reserve"] == 1  # the command hasn't exited yet
    session.end_open_runs()  # the command's exit
    [run] = _rows(repo, "runs")
    assert run["ended"] is not None and run["verdict"] == "interrupted"
    assert (run["activity"], run["waiting_until"], run["reserve"]) == (None, None, 0)
    assert [job["outcome"] for job in _rows(repo, "jobs")] == ["interrupted"]
    session.end_open_runs()  # a second exit finds nothing left to end
    assert _rows(repo, "runs") == [run]


def test_waiting_with_nothing_to_run_without_claude_shows_on_the_run(
    repo, fake_model, fake_clock, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=2)
    outcomes: list[Exception | JobResult] = [
        UsageLimited(resets, session_id="s1"),
        JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1"),
    ]

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        _lead_writes(repo_, "lead")
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    seen: list[tuple[object, object]] = []

    def sleep(seconds: float) -> None:
        seen.append(_activity(repo))
        fake_clock[0] += timedelta(seconds=seconds)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr("time.sleep", sleep)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    [(activity, until)] = seen
    resumes = resets + timedelta(seconds=60)
    assert datetime.fromisoformat(str(until)) == resumes
    assert activity == f"waiting for Claude · m1-01-lead until {resumes:%H:%M}"  # the ticket
    assert _activity(repo) == (None, None)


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


def _claude_developer(kinds: list[str]):
    """Headless Claude that implements a developer job and writes a checkpoint's note."""

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        kinds.append(f"{job.kind} {job.model}")
        assert LOOK not in job.allowed_tools  # ADR 28 item 4: no developer, no checkpoint
        if job.kind == "developer":
            secret = repo_ / "coucou" / "secret.py"
            if secret.is_file():
                secret.unlink()
            n = len([k for k in kinds if k.startswith("developer")])
            (repo_ / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")
        elif job.kind == "checkpoint":
            out = job.prompt.split("Write ", 1)[1].split(":", 1)[0]
            (repo_ / out).write_text("Sound.")
        usage = {"input_tokens": 100, "output_tokens": 10}
        return JobResult(ok=True, text="", duration_s=1.0, usage=usage, cost_usd=0.4)

    return run_claude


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


def test_the_checkpoint_after_sonnets_merges_goes_to_opus(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 15 item 9: a reviewer is always another model than the author."""
    _readings_at(repo, 0.20)
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-thing")
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    kinds: list[str] = []
    monkeypatch.setattr(claude, "run_claude", _claude_developer(kinds))
    report = _routed(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    assert kinds == ["developer sonnet", "developer sonnet", "checkpoint opus"]
    checkpoint = _rows(repo, "jobs")[-1]
    assert (checkpoint["role"], checkpoint["agent"], checkpoint["routing_reason"]) == (
        "checkpoint",
        "claude-opus",
        "claude-opus, another model than the authors (claude-sonnet)",
    )
    assert all(job["routing_reason"] for job in _rows(repo, "jobs"))


def test_the_checkpoint_after_local_merges_stays_on_sonnet(repo, fake_model, fake_lead, capsys):
    _two_merges(repo, fake_model)
    script, jobs = fake_lead
    script.append(_checkpoint_writes("{}"))
    roles = {**ROLES, "checkpoint": ("claude-sonnet", "claude-opus")}
    loop.run_session(replace(_config(repo), roles=roles), once=False, dry_run=False, escalate=False)
    assert [job.model for job in jobs] == ["sonnet"]
    checkpoint = _rows(repo, "jobs")[-1]
    assert checkpoint["routing_reason"] == "claude-sonnet, another model than the authors (local-m)"
    start = "▶ [claude-sonnet] checkpoint · another model than the authors (local-m)\n"
    assert start in capsys.readouterr().out  # F345 D1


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


# --- Claude's 5-hour window (ADR 16 items 1–4 and 9) -----------------------------------------

FIVE_RESETS = THURSDAY + timedelta(hours=2)


def _claude_at(
    repo: Path, five_hour: float, week: float = 0.10, age: timedelta = timedelta(minutes=30)
) -> None:
    """Claude's latest readings, ``age`` old: the 5-hour window resets at 14:00, the week on
    Monday."""
    conn = metrics.open_db(_config(repo).metrics_db)
    at = (THURSDAY - age).isoformat()
    for window, value, resets in (
        ("five_hour", five_hour, FIVE_RESETS),
        ("seven_day", week, MONDAY),
    ):
        metrics.add_usage_event(
            conn,
            "claude-opus",
            at,
            "reading",
            window=window,
            value=value,
            resets_at=resets.isoformat(),
        )
    conn.close()


# --- room to spare (ADR 66) ------------------------------------------------------------------

LINE_47 = MONDAY - timedelta(days=3.3)  # 3.7 days in: 0.7 × (3.7/7 + 1/7) = 47%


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


ROOM_ORDER = "Your board's order; Claude has room, so it takes developer tickets too"


@pytest.mark.parametrize("lead_first", [True, False])
def test_with_room_the_boards_order_stands_and_the_plan_says_so(repo, fake_clock, lead_first):
    """ADR 66 items 5 and 6."""
    _room_at(repo, fake_clock)
    (_lead_task if lead_first else _add_task)(repo, "m1-01-first")
    (_add_task if lead_first else _lead_task)(repo, "m1-02-second")
    cfg = replace(_config(repo), roles=LAST_TRY)
    plan = loop.factory_plan([cfg], session.now())
    assert plan.next_up == "m1-01-first"
    assert plan.sentence == ROOM_ORDER
    fake_clock[0] += timedelta(minutes=1)
    _room_at(repo, fake_clock, week=0.33)
    without = loop.factory_plan([cfg], session.now())
    assert (without.next_up, without.sentence) == ("m1-01-first", BOARD_ORDER)


def _with_sonnet(repo: Path, **roles: tuple[str, ...]) -> SessionReport:
    """A session with Sonnet as a developer after local, as in F1."""
    every = {**ROLES, "developer": ("local-m", "claude-sonnet"), **roles}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    report = loop.run_session(
        replace(_config(repo), agents=agents, roles=every),
        once=False,
        dry_run=False,
        escalate=False,
    )
    assert report is not None
    return report


def test_at_80_percent_developer_work_goes_first_and_the_lead_ticket_follows_at_once(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch, capsys
):
    """ADR 50 items 3 and 4: with the switch off, past the 5-hour mark the developer ticket
    goes first and the lead ticket fills the gap, with no park and no desk item."""
    _claude_at(repo, 0.80)
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    script, jobs = fake_lead
    ran_at: list[datetime] = []

    def lead(job, repo_):
        ran_at.append(session.now())
        _lead_writes(repo_, "lead")

    script.append(lead)
    _passes(monkeypatch)
    fake_model.append(_implement)
    report = _with_sonnet(repo)
    [developer, _] = _rows(repo, "jobs")
    assert (developer["agent"], developer["routing_reason"]) == (
        "local-m",
        "local-m, the floor: claude-sonnet: lead work is ready, it goes first",
    )
    assert "[y/N]" not in capsys.readouterr().out
    assert [j.kind for j in jobs] == ["lead-ticket"] and ran_at[0] == THURSDAY
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-02-thing", "done"),
        ("m1-01-lead", "done"),
    ]
    assert _rows(repo, "owner_items") == []
    assert _state(repo).parked == {}


def test_at_70_percent_a_lead_ticket_runs_with_the_switch_off(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    _claude_at(repo, 0.70)
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert _rows(repo, "owner_items") == [] and fake_clock[0] == THURSDAY


def test_with_the_5_hour_switch_on_lead_tickets_go_past_75_percent(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    _claude_at(repo, 0.80)
    _switch_on(repo, "five_hour")
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    script, _ = fake_lead
    script.extend([_lead_implements, lambda job, repo_: _lead_writes(repo_, "second")])
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    assert fake_clock[0] == THURSDAY and _rows(repo, "owner_items") == []
    assert not session.switch_on(_state(repo), "week", THURSDAY)  # one switch per window


@pytest.mark.parametrize(("value", "goes"), [("on", True), ("off", False)])
def test_a_reserve_request_lets_a_lead_ticket_past_75_percent_or_parks_it(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch, value, goes
):
    """f8-04, ADR 50 item 3: on or off, the lead ticket runs at once at the 5-hour mark."""
    _claude_at(repo, 0.80)
    _switch_on(repo, "five_hour")
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    ran_at: list[datetime] = []

    def lead(job, repo_):
        ran_at.append(session.now())
        _lead_writes(repo_, "lead")

    script.append(lead)
    _passes(monkeypatch)
    _ask_from_the_dashboard(repo, "reserve", "five_hour", value)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert ran_at[0] == THURSDAY
    [request] = _rows(repo, "owner_requests")
    assert request["done"] is not None


def test_the_week_switch_leaves_the_5_hour_mark_no_park_either(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 50 item 3: at the 5-hour mark a lead ticket goes at once, switch or not."""
    _claude_at(repo, 0.80, week=0.79)
    _switch_on(repo, "week")
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    ran_at: list[datetime] = []

    def lead(job, repo_):
        ran_at.append(session.now())
        _lead_writes(repo_, "lead")

    script.append(lead)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"] and ran_at[0] == THURSDAY
    assert _rows(repo, "owner_items") == [] and _state(repo).parked == {}


# --- A card may use Claude's reserve (ADR 34, F172) -------------------------------------------


def _card_ticket(repo: Path, task_id: str, deps: str = "[]", agent: str = "lead") -> None:
    """A ready ticket of the milestone its id names (``m2-01-…`` is m2's)."""
    path = write_task(repo / ".softfield" / "tasks" / "ready", task_id, deps)
    milestone = task_id.split("-")[0][1:]
    path.write_text(
        path.read_text().replace("milestone: 1\n", f"milestone: {milestone}\nagent: {agent}\n")
    )
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"add {task_id}")


def _marked(repo: Path, key: str) -> None:
    """The owner marked ``key``'s card "may use Claude's reserve" (F172 D1)."""
    _milestone_doc(repo, key, "> **State:** building · **Area:** factory · **Reserve:** yes")
    _kept_open(repo, key)


def _kept_open(repo: Path, key: str) -> None:
    """A ticket of ``key`` stopped for the owner: its review won't end the run once the rest
    is done."""
    path = write_task(repo / ".softfield" / "tasks" / "blocked", f"{key}-99-stopped")
    path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {key[1:]}\n"))


def _leads_in_order(
    script: list[Callable[..., None]], ran: list[tuple[str, datetime]], count: int
) -> None:
    def lead(job, repo_):
        task_id = git(repo_, "rev-parse", "--abbrev-ref", "HEAD").strip().removeprefix("task/")
        ran.append((task_id, session.now()))
        _lead_writes(repo_, task_id.replace("-", "_"))

    script.extend([lead] * count)


def test_past_the_week_mark_a_marked_cards_lead_ticket_runs_before_the_developers(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 34 item 3, ADR 35 item 2: the fast lane's lead ticket first, then developer tickets;
    the unmarked one, though it comes first by milestone, fills the gap last (ADR 50 item 2)."""
    _readings_at(repo, 0.79)
    _marked(repo, "m2")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m1-02-thing", agent="developer")
    _card_ticket(repo, "m2-01-lead")
    script, _ = fake_lead
    ran: list[tuple[str, datetime]] = []
    _leads_in_order(script, ran, 2)
    fake_model.append(_implement)
    _passes(monkeypatch)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m2-01-lead", "done"),
        ("m1-02-thing", "done"),
        ("m1-01-lead", "done"),
    ]
    assert _state(repo).parked == {}
    assert _rows(repo, "owner_items") == []
    assert fake_clock[0] < THURSDAY + timedelta(minutes=1)  # no wait for a reset


def test_the_tickets_a_marked_card_waits_for_pass_the_reserve_too(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 34 item 3: marking m3 must not leave it behind m1's lead tickets, directly or
    through another; m4's, which nothing marked waits for, fills the gap after them (ADR 50)."""
    _readings_at(repo, 0.79)
    _marked(repo, "m3")
    _kept_open(repo, "m1")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m1-02-lead", deps="[m1-01-lead]")
    _card_ticket(repo, "m3-01-lead", deps="[m1-02-lead]")
    _card_ticket(repo, "m4-01-lead")
    script, _ = fake_lead
    ran: list[tuple[str, datetime]] = []
    _leads_in_order(script, ran, 4)
    _passes(monkeypatch)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-01-lead", "done"),
        ("m1-02-lead", "done"),
        ("m3-01-lead", "done"),
        ("m4-01-lead", "done"),
    ]
    assert _state(repo).parked == {}


def test_reserve_cards_follows_the_ready_tickets_only(repo):
    """F172 D3: a marked card's tickets and what they wait for, through the ready tickets; a
    dependency already done adds nothing."""
    _marked(repo, "m3")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m1-02-lead", deps="[m1-01-lead, m1-00-done]")
    _card_ticket(repo, "m2-01-lead", deps="[m1-02-lead]")
    _card_ticket(repo, "m3-01-lead", deps="[m2-01-lead]")
    _card_ticket(repo, "m3-02-thing", agent="developer")
    _card_ticket(repo, "m4-01-lead", deps="[m1-01-lead]")
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 400)
    assert loop.reserve_cards(repo, ready) == {
        "m1-01-lead",
        "m1-02-lead",
        "m2-01-lead",
        "m3-01-lead",
        "m3-02-thing",
    }
    _milestone_doc(repo, "m3", "> **State:** building · **Reserve:** no")
    assert loop.reserve_cards(repo, ready) == set()


def test_an_escalated_ticket_of_a_marked_card_keeps_the_lane(repo):
    """F191 D2: the escalation moved the ticket out of ready/; its card's lane place stays, and
    an unmarked card's escalated ticket is not in the lane."""
    _marked(repo, "m3")
    _card_ticket(repo, "m3-01-lead")
    _card_ticket(repo, "m3-02-lead")
    _card_ticket(repo, "m4-01-lead")
    tasks = repo / ".softfield" / "tasks"
    (tasks / "escalated").mkdir(parents=True, exist_ok=True)
    for name in ("m3-02-lead", "m4-01-lead"):
        (tasks / "ready" / f"{name}.md").rename(tasks / "escalated" / f"{name}.md")
    ready = load_dir(tasks / "ready", 400)
    escalated = load_dir(tasks / "escalated", 400)
    assert loop.reserve_cards(repo, ready) == {"m3-01-lead"}
    assert loop.lane_with_escalated(repo, ready, escalated) == {"m3-01-lead", "m3-02-lead"}


def test_past_the_owners_25_percent_a_marked_cards_lead_ticket_runs(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 34 item 5, ADR 50 item 3: the marked one first; the unmarked one follows at once,
    with no park at the 5-hour mark."""
    _claude_at(repo, 0.80)
    _marked(repo, "m2")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m2-01-lead")
    script, _ = fake_lead
    ran: list[tuple[str, datetime]] = []
    _leads_in_order(script, ran, 2)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    [(first, first_at), (second, second_at)] = ran
    assert (first, first_at) == ("m2-01-lead", THURSDAY)
    assert second == "m1-01-lead" and second_at == THURSDAY
    assert _rows(repo, "owner_items") == []


def test_a_marked_cards_lead_ticket_waits_while_claude_is_limited(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 34 and F172 D3: the mark lifts the owner's switches, not a real limit."""
    _readings_at(repo, 0.79)
    _marked(repo, "m1")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m1-02-lead")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=1)
    ran: list[tuple[str, datetime]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        task_id = git(repo_, "rev-parse", "--abbrev-ref", "HEAD").strip().removeprefix("task/")
        ran.append((task_id, session.now()))
        if len(ran) == 1:
            _lead_writes(repo_, "first")
            raise UsageLimited(resets, session_id="s1")
        if task_id == "m1-02-lead":
            _lead_writes(repo_, "second")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-01-lead", "done"),
        ("m1-02-lead", "done"),
    ]
    assert ran[0] == ("m1-01-lead", THURSDAY)
    assert all(at > resets for _, at in ran[1:])  # m1-02-lead waited for the reset
    assert _rows(repo, "owner_items") == []


@pytest.mark.parametrize(("lead", "agent"), [(False, "claude-sonnet"), (True, "local-m")])
def test_at_40_percent_claude_develops_only_with_no_lead_work_ready(
    repo, fake_model, fake_lead, fake_clock, monkeypatch, lead, agent
):
    """ADR 16 item 2: with a lead ticket ready, a developer ticket never goes to Claude."""
    _claude_at(repo, 0.40)
    _add_task(repo, "m1-01-thing")
    kinds: list[str] = []
    developing = _claude_developer(kinds)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if job.kind == "lead-ticket":
            _lead_writes(repo_, "lead")
            return JobResult(ok=True, text="", duration_s=1.0)
        return developing(job, repo_, timeout, log_path, now, resume)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    if lead:
        _lead_task(repo, "m1-02-lead")
        _passes(monkeypatch)
        fake_model.append(_implement)
    _with_sonnet(repo)
    first = _rows(repo, "jobs")[0]
    assert (first["role"], first["agent"]) == ("developer", agent)


def test_a_checkpoint_refused_by_a_limit_parks_and_developer_tickets_go_on(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 16 item 4: it parks like a lead ticket instead of sleeping inside its job, and
    resumes first after the reset."""
    for n in (1, 2, 3):
        _add_task(repo, f"m1-0{n}-thing")
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    resets = THURSDAY + timedelta(hours=1)
    events: list[tuple[object, ...]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        events.append((job.kind, resume, session.now() > resets))
        if resume is None:
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    def change(n: int):
        def run(repo_: Path, prompt: str) -> None:
            events.append(("local", n))
            (repo_ / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.extend([change(1), change(2), change(3)])
    report = _run(repo)
    assert events == [
        ("local", 1),
        ("local", 2),
        ("checkpoint", None, False),
        ("local", 3),  # the queue went on
        ("checkpoint", "s1", True),  # then the checkpoint resumed its session, after the reset
    ]
    assert [t.result for t in report.tasks] == ["done"] * 3
    state = _state(repo)
    assert state.parked == {} and state.interrupted == {} and state.unchecked == []
    first = next(j for j in _rows(repo, "jobs") if j["role"] == "checkpoint")
    assert (first["outcome"], first["note"]) == ("failed", "parked")
    assert git(repo, "status", "--porcelain") == ""


def test_an_escalation_refused_by_a_limit_parks_and_free_tickets_go_on(
    repo, fake_model, fake_clock, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    _add_task(repo, "m1-03-free")
    resets = THURSDAY + timedelta(hours=1)
    events: list[tuple[object, ...]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        events.append((job.kind, resume, session.now() > resets))
        if job.kind == "escalation" and resume is None:
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    def free(repo_: Path, prompt: str) -> None:
        events.append(("local", "m1-03-free"))
        (repo_ / "coucou" / "free.py").write_text("FREE = 1\n")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(free)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert events == [
        ("escalation", None, False),
        ("local", "m1-03-free"),
        ("escalation", "s1", True),
    ]
    state = _state(repo)
    assert state.parked == {} and state.escalations == {"m1-01-thing": 1}
    assert git(repo, "status", "--porcelain") == ""


def test_an_escalation_parked_after_its_decision_keeps_it_for_the_resume(
    repo, fake_model, fake_clock, monkeypatch
):
    """The same escalation resumes: the decision it wrote before the limit still counts."""
    _escalate_on_protected(repo, fake_model)
    resumes: list[str | None] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if job.kind == "escalation":
            resumes.append(resume)
            if resume is None:
                _decides("implemented")(job, repo_)
                raise UsageLimited(THURSDAY + timedelta(hours=1), session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(_after)
    _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert resumes == [None, "s1"]
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()


def test_an_escalation_resumed_in_a_new_run_writes_its_decision_where_its_first_prompt_said(
    repo, fake_model, fake_clock, monkeypatch
):
    """f199-02 (2026-11-26): told on its resume to move its files to the new run's folder, it
    wrote decision.json there, and the runner found none in the ticket's logs."""
    _escalate_on_protected(repo, fake_model)
    calls: list[tuple[ClaudeJob, str | None, Path]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if job.kind == "escalation":
            calls.append((job, resume, log_path.parent))
            if resume is None:
                raise UsageLimited(THURSDAY + timedelta(hours=1), session_id="s1")
            _decides("implemented")(calls[0][0], repo_)  # its first prompt's folder
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    class Stopped(Exception):
        pass

    def stop(seconds: float) -> None:
        raise Stopped

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(_after)
    _passes(monkeypatch)
    with monkeypatch.context() as first:
        first.setattr("time.sleep", stop)  # the first run ends at its wait for the reset
        with pytest.raises(Stopped):
            loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    _earlier_run(repo)
    fake_clock[0] += timedelta(hours=2)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    [(_, _, first_run), (resumed, session_id, second_run)] = calls
    assert session_id == "s1" and first_run != second_run
    assert "another run" not in resumed.prompt and second_run.name not in resumed.prompt
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()


def test_an_interrupted_checkpoints_findings_are_read_where_its_first_prompt_said(
    repo, fake_model, fake_clock, monkeypatch
):
    """F331's review: only a parked checkpoint kept its file's path, so one stopped by a Ctrl-C
    wrote its findings in its first run's folder and the runner looked in the new run's."""
    _two_merges(repo, fake_model)
    outcomes = [TransientError("Connection error.", session_id="s1"), RuntimeError("Ctrl-C")]
    calls: list[tuple[ClaudeJob, str | None, Path]] = []
    findings = json.dumps({"findings": [{"severity": "should-fix", "summary": "A leak"}]})

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((job, resume, log_path.parent))
        if outcomes:
            raise outcomes.pop(0)
        _checkpoint_writes(findings)(calls[0][0], repo_)  # its first prompt's folder
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        _run(repo)
    _earlier_run(repo)
    fake_clock[0] += timedelta(hours=1)
    report = _run(repo)
    assert calls[-1][1] == "s1" and calls[-1][2] != calls[0][2]
    assert [row["summary"] for row in _rows(repo, "findings")] == ["A leak"]
    assert not any("unusable" in note for note in report.notes)
    assert _state(repo).unchecked == [] and _state(repo).queued == {}


# --- the planning room: the owner's messages go first (ADR 20 items 1–3, f6-01) -------------

POINTS = [{"n": 1, "title": "One queue", "answer": "Yes, visible.", "action": "A ticket"}]


def _plan_message(repo: Path, thread: str, text: str) -> int:
    return _ask_from_the_dashboard(
        repo, "plan_message", thread, json.dumps({"text": text, "comments": {}})
    )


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


def _messages(repo: Path) -> list[dict[str, object]]:
    return _rows(repo, "planner_messages")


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
        return JobResult(ok=True, text="Yes.", duration_s=1.0, session_id="s1")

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
        return JobResult(ok=True, text="Yes.", duration_s=1.0, session_id="s1")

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
    _planner_replies(monkeypatch, [good, "Sorry, no block."], events)
    _sent_while_writing(monkeypatch, repo, ("f7", "And the switches?"))
    report = _run(repo)
    assert [(kind, resume) for kind, resume, _ in events] == [
        ("planner", None),  # a new thread starts a session
        ("planner", None),  # F177 D2: the next message starts fresh, never resumes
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
    planner_jobs = [j for j in _rows(repo, "jobs") if j["role"] == "planner"]
    assert [reply["job_id"], broken["job_id"]] == [j["id"] for j in planner_jobs]
    rows = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert [r["reason"] for r in rows] == ["your message on F7"] * 2
    assert all(r["done"] is not None for r in rows)
    assert [r["started_job"] for r in rows] == [j["id"] for j in planner_jobs]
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


# --- a project whose main branch isn't called main (F121 D1) --------------------------------


def _back_on_master(repo: Path) -> None:
    assert git(repo, "branch", "--show-current").strip() == "master"
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "branch", "--list", "main") == ""  # nothing made one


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


def test_a_lead_ticket_and_an_escalation_land_on_master(
    on_master, fake_model, fake_lead, monkeypatch
):
    repo = on_master
    _escalate_on_protected(repo, fake_model)
    fake_model.append(_after)
    script, jobs = fake_lead

    def finish(job, repo_):
        assert "you are on master" in job.prompt and "on main" not in job.prompt
        diff = (repo_ / _logs_of(job) / "last.diff").read_text()
        assert "coucou/secret.py" in diff and "project.toml" not in diff
        git(repo_, "checkout", "-q", "task/m1-01-thing")
        assert (repo_ / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").is_file()
        _undo_and_implement(repo_, "")
        (repo_ / _logs_of(job) / "decision.json").write_text('{"outcome": "finish"}')

    def lead(job, repo_):
        (repo_ / "coucou" / "lead.py").write_text("LEAD = 1\n")

    script.extend([finish, lead])
    _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    _lead_task(repo, "m1-03-lead")
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert [j.kind for j in jobs][:2] == ["escalation", "lead-ticket"]
    done = sorted(p.stem for p in (repo / ".softfield" / "tasks" / "done").glob("*.md"))
    assert done == ["m1-01-thing", "m1-02-after", "m1-03-lead"]
    assert git(repo, "show", "master:coucou/lead.py") == "LEAD = 1\n"
    _back_on_master(repo)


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


def test_a_job_interrupted_on_master_is_put_away_off_it(on_master, fake_model, monkeypatch):
    repo = on_master
    _lead_task(repo, "m1-01-lead")

    def cut(job, repo_, timeout, log_path, now, resume=None):
        _implement(repo_, "")
        raise RuntimeError("Ctrl-C")

    monkeypatch.setattr(claude, "run_claude", cut)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        _run(repo)
    assert git(repo, "branch", "--show-current").strip() == "task/m1-01-lead"
    session.close_session(session.open_session(_config(repo), None))
    assert "return 42" in git(repo, "show", "task/m1-01-lead:coucou/thing.py")
    assert "return 42" not in (repo / "coucou" / "thing.py").read_text()
    _back_on_master(repo)


def test_a_session_opens_only_on_the_projects_main_branch(on_master):
    repo = on_master
    git(repo, "checkout", "-q", "-b", "main")
    with pytest.raises(session.RunnerError, match="clean master branch"):
        session.open_session(_config(repo), None)
    git(repo, "checkout", "-q", "master")
    s = session.open_session(_config(repo), None)
    assert loop.folder_not_ready(s) is None
    git(repo, "checkout", "-q", "main")
    assert loop.folder_not_ready(s) == (
        "the folder is on main, not master: go back to master, then resume"
    )


def test_a_repo_on_master_whose_project_doesnt_say_so_is_refused(repo):
    git(repo, "branch", "-m", "master")
    with pytest.raises(session.RunnerError, match="clean main branch"):
        session.open_session(_config(repo), None)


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
    replies = [f"Same.\n```json\n{block}\n```", "On F10.", "Later."]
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
    # F41 D2: the text folds under the points, so the runner's word is a point, not text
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


# --- a project started from the Projects page is set up by the lead (F122 D3, ADR 48) -------

ROOT = Path(__file__).resolve().parents[2]  # Softfield's own checkout, for the real guide
IDEA = "A log of the birds I see,\n  {with braces} and two lines."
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


def _started_from_the_page(
    repo: Path, *, paused: str | None = metrics.SETTING_UP, db: Path | None = None
) -> int:
    """What `setup.start_project` leaves (f122-01): the seed, the first card with the form's
    values, the project registered "setting up", and its setup queued on M1's thread."""
    from runner import setup

    seed = repo / ".softfield/seed.md"
    seed.write_text(f"# Seed\n\n2026-11-19\n\n{IDEA}\n", encoding="utf-8")
    card = planner.seed_card(
        "m1",
        "First version of Bird log",
        f"{IDEA}\n\nBuilt with: Flask · an app, opened in a browser",
        "Started by the owner from the Projects page on 2026-11-19.",
    )
    (repo / ".softfield/cards").mkdir(exist_ok=True)
    name = setup.first_card_name(repo)  # no series: m1
    (repo / ".softfield/cards" / f"{name}.md").write_text(card, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "softfield init")
    conn = metrics.open_db(db or _config(repo).metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.set_project_paused(conn, repo.name, paused)
        at = session.now().isoformat()
        metrics.queue_job(conn, project, "setup", "m1", "its setup", at)
    finally:
        conn.close()
    return project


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
    [_, (job, _, resume)] = jobs
    assert job.kind == "setup" and resume == "s9"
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


# --- support jobs are queued before they run (ADR 22 item 1, f8-03) --------------------------


def _queue(repo: Path) -> list[dict[str, object]]:
    """The queued support jobs; a milestone whose tickets are all done queues its review too."""
    return [row for row in _rows(repo, "work_queue") if row["kind"] != "review"]


def _job_of(repo: Path, row: dict[str, object]) -> dict[str, object]:
    return next(j for j in _rows(repo, "jobs") if j["id"] == row["started_job"])


def test_a_checkpoint_is_queued_with_its_merges_and_finished_with_its_job(
    repo, fake_model, fake_lead
):
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    script.append(lambda job, repo_: None)
    _run(repo)
    [row] = _queue(repo)
    assert (row["kind"], row["subject"]) == ("checkpoint", "m1")
    assert row["reason"] == "after m1-01-thing and m1-02-thing merged"
    assert row["done"] is not None and row["not_before"] is None
    job = _job_of(repo, row)
    assert (job["role"], job["outcome"]) == ("checkpoint", "passed")
    assert _state(repo).queued == {}  # nothing kept for a job that is done


def test_a_last_attempt_and_an_escalation_are_queued_with_their_reasons(
    repo, fake_model, fake_lead
):
    _escalate_on_protected(repo, fake_model)
    script, jobs = fake_lead
    script.append(lambda job, repo_: None)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert [j.kind for j in jobs] == ["escalation"]
    last, escalation = _queue(repo)
    assert (last["kind"], last["subject"]) == ("last-attempt", "m1-01-thing")
    assert last["reason"] == "m1-01-thing failed: protected-paths, then protected-paths"
    assert (escalation["kind"], escalation["subject"]) == ("escalation", "m1-01-thing")
    assert escalation["reason"] == "m1-01-thing: gates failed 3x (last: protected-paths)"
    for row, role in ((last, "last-attempt"), (escalation, "escalation")):
        assert row["done"] is not None
        assert _job_of(repo, row)["role"] == role
    # The row's job is the ticket's last attempt itself (ADR 58), before the escalation
    attempts = [int(str(j["id"])) for j in _rows(repo, "jobs") if j["ticket_id"] is not None]
    escalated = int(str(escalation["started_job"]))
    assert int(str(last["started_job"])) == attempts[2] < escalated


def test_no_escalation_is_queued_when_the_command_doesnt_escalate(repo, fake_model, fake_lead):
    _escalate_on_protected(repo, fake_model)
    _run(repo)
    assert [r["kind"] for r in _queue(repo)] == ["last-attempt"]


@pytest.mark.parametrize("kind", ["last-attempt", "direction"])
def test_a_ticket_waits_behind_its_own_queued_last_attempt(repo, fake_model, fake_lead, kind):
    """ADR 22 item 1: the ticket's last attempt runs from its row, never before. A row queued
    as a direction, before ADR 58, is read as the last attempt's."""
    _escalate_on_protected(repo, fake_model)
    s = session.open_session(_config(repo))
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    metrics.queue_job(conn, project, kind, "m1-01-thing", "failed", THURSDAY.isoformat())
    conn.close()
    s.project_id = project
    ready = load_dir(s.tasks_dir("ready"), 150)
    assert session.waiting_rows(s, ready) == {"m1-01-thing": "waits for its last attempt"}
    assert [row.kind for row in session.open_rows(s)] == ["last-attempt"]
    session.close_session(s)


def test_a_due_review_is_queued_with_its_reason(repo, monkeypatch):
    _two_milestones(repo)
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))
    s = session.open_session(_config(repo))
    assert loop.work_queue(s, reviews=True) is False
    assert loop.work_queue(s, reviews=True) is False  # still due: one row, not two
    session.close_session(s)
    [row] = _rows(repo, "work_queue")
    assert (row["kind"], row["subject"], row["reason"]) == (
        "review",
        "f9",
        "F9's tickets are all done",
    )
    assert row["done"] is None  # the review loop finishes it


def _f9_review_due(repo: Path, *, fast_lane: bool, state: str = "building") -> None:
    """F9's tickets are all done, F10 has one ready; F9's card says whether it is in the lane."""
    _two_milestones(repo)
    git(repo, "mv", ".softfield/tasks/ready/f9-02-last.md", ".softfield/tasks/done/f9-02-last.md")
    lane = " · **Fast lane:** yes" if fast_lane else ""
    card = repo / ".softfield" / "cards" / "f9.md"
    card.parent.mkdir(parents=True, exist_ok=True)
    card.write_text(f"# Milestone F9: a card\n\n> **State:** {state} · **Priority:** 1{lane}\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "f9 done")


def test_a_lane_cards_due_review_is_in_the_lane_only_while_it_is_on_the_way_in(repo):
    """F242 D1: marked fast lane and still ready or building."""
    _f9_review_due(repo, fast_lane=True)
    s = session.open_session(_config(repo), None)
    assert loop.lane_reviews(repo, s.state) == ["f9"]
    session.close_session(s)
    (repo / ".softfield" / "cards" / "f9.md").write_text(
        "# Milestone F9: a card\n\n> **State:** needs sign-off · **Fast lane:** yes\n"
    )
    git(repo, "commit", "-q", "-am", "f9 on its way out")
    s = session.open_session(_config(repo), None)
    assert loop.lane_reviews(repo, s.state) == []
    session.close_session(s)


def test_a_lane_cards_review_is_queued_past_another_cards_checkpoint_but_not_its_own(repo):
    """F242 D2: another card's checkpoint or escalation doesn't hold it; one of its own does."""
    _f9_review_due(repo, fast_lane=True)
    s = session.open_session(_config(repo), None)
    session.enqueue(s, "checkpoint", "f10", "after f10-01")
    session.enqueue(s, "escalation", "f10-01-next", "failed")
    loop._queue_due_review(s)
    assert [(r.kind, r.subject) for r in session.open_rows(s) if r.kind == "review"] == [
        ("review", "f9")
    ]
    rows = loop._runnable_rows(s, [], escalate=True, reviews=True)
    assert {r.subject for r in rows} == {"f10", "f10-01-next", "f9"}
    session.close_session(s)


def test_a_lane_cards_review_waits_for_a_checkpoint_or_escalation_of_its_own_card(repo):
    _f9_review_due(repo, fast_lane=True)
    s = session.open_session(_config(repo), None)
    session.enqueue(s, "escalation", "f9-02-last", "failed")
    loop._queue_due_review(s)
    assert [r.kind for r in session.open_rows(s)] == ["escalation"]
    assert loop._holds_review(session.open_rows(s), "f9")
    assert not loop._holds_review(session.open_rows(s), "f90")
    session.close_session(s)


def test_a_review_out_of_the_lane_is_not_held_by_another_cards_checkpoint_or_escalation(repo):
    """F329 D2: it replaces "no review while any checkpoint or escalation is queued"."""
    _f9_review_due(repo, fast_lane=False)
    _ticket_in(repo, "done", "f10-00-merged")
    s = session.open_session(_config(repo), None)
    s.state.unchecked = ["f10-00-merged abc123 local-m"]
    session.enqueue(s, "checkpoint", "f10", "after f10-00-merged")
    session.enqueue(s, "escalation", "f10-01-next", "failed")
    loop._queue_due_review(s)
    assert session.find_row(s, session.REVIEW, "f9") is not None
    rows = loop._runnable_rows(s, [], escalate=True, reviews=True)
    assert {(r.kind, r.subject) for r in rows} == {
        ("checkpoint", "f10"),
        ("escalation", "f10-01-next"),
        ("review", "f9"),
    }
    session.close_session(s)


@pytest.mark.parametrize("fast_lane", [False, True])
def test_a_review_waits_for_an_escalation_or_last_attempt_of_its_own_card(repo, fast_lane):
    _f9_review_due(repo, fast_lane=fast_lane)
    s = session.open_session(_config(repo), None)
    session.enqueue(s, "last-attempt", "f9-02-last", "failed")
    loop._queue_due_review(s)
    assert session.find_row(s, session.REVIEW) is None
    session.close_session(s)


@pytest.mark.parametrize("fast_lane", [False, True])
def test_a_queued_review_waits_for_a_checkpoint_holding_one_of_its_cards_merges(repo, fast_lane):
    """Until D1 drops the merge (the next `_queue_due_review`), the checkpoint still holds it."""
    _f9_review_due(repo, fast_lane=fast_lane)
    s = session.open_session(_config(repo), None)
    session.enqueue(s, "review", "f9", "F9's tickets are all done")
    session.enqueue(s, "checkpoint", "f9", "after f9-01-first")
    s.state.unchecked = ["f9-01-first abc123 local-m"]
    rows = loop._runnable_rows(s, [], escalate=True, reviews=True)
    assert [(r.kind, r.subject) for r in rows] == [("checkpoint", "f9")]
    assert loop._holds_review(session.open_rows(s), "f9", {"f9"})
    assert not loop._holds_review(session.open_rows(s), "f9", {"f10"})
    session.close_session(s)


def test_a_due_review_drops_its_merges_and_the_checkpoint_left_with_none(repo, capsys):
    """F329 D1, ADR 38 items 3 and 4: the checkpoint's only merges were the review's."""
    _f9_review_due(repo, fast_lane=True)
    s = session.open_session(_config(repo), None)
    s.state.unchecked = ["f9-01-first abc123 local-m"]
    session.enqueue(s, "checkpoint", "f9", "after f9-01-first merged", milestone="f9")
    loop._queue_due_review(s)
    assert [(r.kind, r.subject) for r in session.open_rows(s)] == [("review", "f9")]
    assert s.state.unchecked == [] and s.state.queued == {}
    assert "no checkpoint: F9's review reads f9-01-first" in capsys.readouterr().out
    session.close_session(s)


def test_a_due_review_leaves_the_checkpoint_its_other_merges_renamed(repo):
    _f9_review_due(repo, fast_lane=True)
    _ticket_in(repo, "done", "f10-00-merged")
    s = session.open_session(_config(repo), None)
    s.state.unchecked = ["f9-01-first abc123 local-m", "f10-00-merged def456 local-m"]
    session.enqueue(s, "checkpoint", "f9", "after f9-01-first and f10-00-merged merged")
    loop._queue_due_review(s)
    checkpoint = session.find_row(s, session.CHECKPOINT)
    assert checkpoint is not None
    assert (checkpoint.subject, checkpoint.reason) == ("f10", "after f10-00-merged merged")
    assert session.find_row(s, session.REVIEW, "f9") is not None
    session.close_session(s)


def test_every_card_with_a_new_round_due_is_marked_at_the_same_pick(repo):
    """F65 D7: one review is queued at a time, but neither card waits for sign-off."""
    for key in ("f9", "f10", "f11"):
        _ticket_in(repo, "done", f"{key}-01-a")
        git(repo, "commit", "-q", "--allow-empty", "-m", f"review {key.upper()} round 1")
    for key in ("f9", "f10"):  # F11's sheet still stands
        git(repo, "commit", "-q", "--allow-empty", "-m", f"{key.upper()} plan approved")
        work = f"{key.upper()}: more\n\nTask: {key}-01-a"
        git(repo, "commit", "-q", "--allow-empty", "-m", work)
    s = session.open_session(_config(repo))
    s.state.review_stop = {"f9": "clean", "f10": "clean", "f11": "clean"}
    assert s.db is not None and s.project_id is not None
    for key in ("f9", "f10", "f11"):
        metrics.upsert_milestone(s.db, s.project_id, key, status="review")
    loop._queue_due_review(s)
    assert [r.subject for r in session.open_rows(s)] == ["f9"]
    session.close_session(s)
    statuses = {row["key"]: row["status"] for row in _rows(repo, "milestones")}
    assert statuses == {"f9": metrics.REVIEW_DUE, "f10": metrics.REVIEW_DUE, "f11": "review"}


def _lane_checkpoint(repo: Path, *, fast_lane: bool) -> None:
    """F9 (building, its card marked or not) has a merge unchecked and its checkpoint queued,
    behind a planner job; F9's last ticket is still ready."""
    _two_milestones(repo)
    lane = " · **Fast lane:** yes" if fast_lane else ""
    card = repo / ".softfield" / "cards" / "f9.md"
    card.parent.mkdir(parents=True, exist_ok=True)
    card.write_text(f"# Milestone F9: a card\n\n> **State:** building{lane}\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "f9's card")
    s = session.open_session(_config(repo))
    s.state.unchecked = ["f9-01-first abc123 local-m"]
    save_state(s.state, s.state_path)
    session.enqueue(s, "planner", "f20", "the owner's note")
    session.enqueue(s, "checkpoint", "f9", "after f9-01-first merged", milestone="f9")
    session.close_session(s)


@pytest.mark.parametrize("fast_lane", [True, False])
def test_a_lane_cards_checkpoint_runs_in_the_rounds_lane_pass(repo, monkeypatch, fast_lane):
    """F329 D4: before the planner's jobs; one on a card out of the lane waits for its turn."""
    _lane_checkpoint(repo, fast_lane=fast_lane)
    ran: list[tuple[str, str]] = []
    monkeypatch.setattr(loop, "run_queued", lambda s, row, **_: ran.append((row.kind, row.subject)))
    s = session.open_session(_config(repo))
    loop.work_queue(s, lane_only=True, once=True, take_tickets=False, wait=False, reviews=True)
    session.close_session(s)
    assert ran == ([("checkpoint", "f9")] if fast_lane else [])


def test_dry_run_lists_a_lane_cards_checkpoint_first_in_the_lane(repo, capsys):
    _lane_checkpoint(repo, fast_lane=True)
    out = _dry_run(repo, capsys)
    assert "Fast lane:\n-> checkpoint f9: runnable, after f9-01-first merged" in out
    assert out.index("checkpoint f9") < out.index("planner f20")
    assert "next: checkpoint f9" in out


def test_dry_run_lists_a_lane_cards_review_first_in_the_lane(repo, capsys):
    _f9_review_due(repo, fast_lane=True)
    out = _dry_run(repo, capsys)
    assert "-> review F9: runnable, F9's tickets are all done" in out
    assert "next: review F9" in out


def test_a_parked_checkpoint_survives_a_restart_as_a_row_and_runs_after_its_reset(
    repo, fake_model, fake_clock, monkeypatch
):
    """f8 D3: parking sets the row's `not_before`; a new command finds it there."""
    _two_merges(repo, fake_model)
    resets = THURSDAY + timedelta(hours=1)
    events: list[tuple[object, ...]] = []

    def limited(job, repo_, timeout, log_path, now, resume=None):
        events.append((job.kind, resume, session.now() >= resets))
        if session.now() < resets:
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", limited)
    s = session.open_session(_config(repo))
    loop.work_queue(s, once=True)  # m1-01
    loop.work_queue(s, once=True)  # m1-02, then its checkpoint parks
    session.close_session(s)
    [row] = _queue(repo)
    assert (row["kind"], row["not_before"], row["done"]) == ("checkpoint", resets.isoformat(), None)
    assert _state(repo).parked == {}  # the row holds it, not state.json
    _run(repo)  # a new command: tried at once, parked again, then run after the reset
    assert events == [
        ("checkpoint", None, False),
        ("checkpoint", "s1", False),
        ("checkpoint", "s1", True),
    ]
    [row] = _queue(repo)
    assert row["done"] is not None
    assert _job_of(repo, row)["outcome"] == "passed"
    assert _state(repo).unchecked == [] and _state(repo).queued == {}


def test_an_old_state_files_parked_support_jobs_become_rows_once(repo, fake_clock):
    """f8 D3: a state.json from before f8-03 keeps its parked checkpoint, escalation and
    direction as queue rows; a ticket parked for a limit stays where it is."""
    write_task(repo / ".softfield" / "tasks" / "escalated", "m1-09-stuck")
    _add_task(repo, "m1-02-thing")
    later = (THURSDAY + timedelta(hours=1)).isoformat()
    state_path = _config(repo).runs_dir / "state.json"
    state = load_state(state_path)
    state.unchecked = ["m1-07-a abc local-m", "m1-08-b def local-m"]
    state.parked = {
        "checkpoint:checkpoint": {
            "kind": "checkpoint",
            "branch": "",
            "session_id": "",
            "resets_at": later,
            "milestone": "m1",
            "out": ".softfield/var/runs/x/checkpoint-1.md",
        },
        "escalation:m1-09-stuck": {
            "kind": "escalation",
            "branch": "",
            "session_id": "",
            "resets_at": later,
            "milestone": "m1",
            "logs": ".softfield/var/runs/x/m1-09-stuck",
            "reason": "gates failed 3x (last: tests)",
        },
        "m1-02-thing": {
            "kind": "direction",
            "branch": "task/m1-02-thing",
            "session_id": "",
            "resets_at": later,
            "logs": ".softfield/var/runs/x/m1-02-thing",
            "gate": "tests",
            "output": "1 failed",
            "gate_failures": ["ruff", "tests"],
            "timeouts": [False, False],
        },
        "m1-05-lead": {"kind": "lead-ticket", "branch": "", "session_id": "", "resets_at": later},
    }
    save_state(state, state_path)
    for _ in range(2):  # a second start adds nothing
        session.close_session(session.open_session(_config(repo)))
    rows = {(r["kind"], r["subject"]): r for r in _queue(repo)}
    assert set(rows) == {
        ("checkpoint", "m1"),
        ("escalation", "m1-09-stuck"),
        ("last-attempt", "m1-02-thing"),  # a direction is its last attempt since ADR 58
    }
    assert rows["checkpoint", "m1"]["reason"] == "after m1-07-a and m1-08-b merged"
    assert rows["escalation", "m1-09-stuck"]["reason"] == (
        "m1-09-stuck: gates failed 3x (last: tests)"
    )
    assert rows["last-attempt", "m1-02-thing"]["reason"] == "m1-02-thing failed: ruff, then tests"
    # A restart tries them at once, as it did a parked entry (2026-10-01)
    assert all(r["not_before"] is None and r["done"] is None for r in rows.values())
    after = _state(repo)
    assert set(after.parked) == {"m1-05-lead"}
    assert after.queued["escalation:m1-09-stuck"]["logs"] == ".softfield/var/runs/x/m1-09-stuck"
    assert after.queued["last-attempt:m1-02-thing"]["gate_failures"] == ["ruff", "tests"]
    assert after.queued["checkpoint:m1"]["out"] == ".softfield/var/runs/x/checkpoint-1.md"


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


def test_with_claude_at_its_limit_copilot_does_the_checkpoint_and_its_findings_are_acted_on(
    repo, fake_model, fake_lead, fake_clock, monkeypatch, capsys
):
    """ADR 16 item 9: Copilot does the checkpoint for real; its findings become fix tickets.
    ADR 53: its checkpoint is final, so Claude never re-checks its merges."""
    _claude_at(repo, 1.0)
    _two_merges(repo, fake_model)
    fix = {
        **SHADOW_FINDING,
        "severity": "should-fix",
        "file": "coucou/part1.py",
        "summary": "PART is never read",
        "ticket": "m1-01-thing",
    }
    nit = {**SHADOW_FINDING, "severity": "nit", "summary": "A nit"}
    answer = "```json\n" + json.dumps({"findings": [fix, nit]}) + "\n```"
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(  # far past its month's pace line: emergency use goes on
        conn,
        COPILOT.id,
        (THURSDAY - timedelta(hours=1)).isoformat(),
        "reading",
        window="month",
        value=0.9,
        resets_at=COPILOT_RESETS.isoformat(),
    )
    conn.close()
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text=answer, duration_s=1.0))
    _, jobs = fake_lead

    def fixes(repo_: Path, prompt: str) -> None:
        assert "PART is never read" in prompt and "Two modules share a name." in prompt
        assert jobs == []  # Claude's 25% untouched
        # the stand-in's checkpoint is finished, not parked for Claude's re-check
        assert [r for r in _queue(repo) if r["done"] is None] == []
        assert _state(repo).unchecked == []
        (repo_ / "coucou" / "part1.py").write_text("PART = 10\n")

    fake_model.append(fixes)
    report = _with_sonnet(repo, **{"checkpoint-stand-in": (COPILOT.id,)})
    assert jobs == []  # no Claude checkpoint, not even after its reset
    [spec] = specs
    assert spec.role == "checkpoint" and spec.read_only
    assert "m1-01-thing" in spec.prompt and "coucou/part2.py" in spec.prompt
    [checkpoint] = [j for j in _rows(repo, "jobs") if j["role"] == "checkpoint"]
    assert (checkpoint["agent"], checkpoint["outcome"]) == ("copilot-auto", "passed")
    assert str(checkpoint["routing_reason"]).startswith(
        "copilot-auto stands in for Claude (claude: 5-hour window 100% used, over its cap of 100%"
    )
    [start] = [x for x in capsys.readouterr().out.splitlines() if "▶ [copilot-auto]" in x]
    assert "▶ [copilot-auto] checkpoint · stands in for Claude (claude: 5-hour" in start  # F345 D1
    assert start.endswith("; reviews merges by local-m") and start.count("copilot-auto") == 1
    found = {f["key"]: f for f in _rows(repo, "findings")}
    key = f"m1-C{checkpoint['id']}-1"
    assert set(found) == {key, f"m1-C{checkpoint['id']}-2"}
    assert (found[key]["route"], found[key]["agent"]) == ("local", "copilot-auto")
    assert found[f"m1-C{checkpoint['id']}-2"]["route"] == "backlog"
    # The fix ticket was written, queued and done by a developer
    fixed = repo / ".softfield" / "tasks" / "done" / "m1-04-fix-thing.md"
    ticket = parse_task(fixed, 150)
    assert (ticket.finding, ticket.agent, ticket.files) == (key, "developer", ("coucou/part1.py",))
    assert ticket.tests == ("tests/unit/test_thing.py",)  # those of the ticket at fault
    assert [t.result for t in report.tasks] == ["done"] * 3
    # the fix waits for the next checkpoint, like any merge; nothing waits on the stand-in's
    assert [m.split()[0] for m in _state(repo).unchecked] == ["m1-04-fix-thing"]
    assert all(r["done"] is not None for r in _queue(repo))
    assert git(repo, "status", "--porcelain") == ""
    # F312 D1: the stand-in's subject names it; nothing says "standing in for" or "(by Claude)"
    subjects = git(repo, "log", "--format=%s").splitlines()
    assert "checkpoint after m1-01-thing, m1-02-thing (by copilot-auto)" in subjects
    assert not [s for s in subjects if "standing in for" in s or "(by Claude)" in s]
    assert not [n for n in report.notes if "standing in for" in n]
    # F312 D3: the stand-in's checkpoint is co-authored by the agent that ran it
    log = git(repo, "log", "--format=%an%n%s%n%b%x00").split("\0")
    stand_in = next(c for c in log if "(by copilot-auto)" in c)
    assert stand_in.lstrip().startswith("Test\n")
    assert stand_in.rstrip().endswith(
        "Co-Authored-By: Copilot <198982749+Copilot@users.noreply.github.com>"
    )


def test_the_dry_run_names_a_pre_review_as_next_when_nothing_else_runs(capsys):
    at = session.now()
    pre_review = "Copilot's pre-review of F285"
    loop.print_plan(dispatch.FactoryPlan(at, None, "Your board's order", (), (), pre_review))
    assert "next: Copilot's pre-review of F285" in capsys.readouterr().out
    loop.print_plan(dispatch.FactoryPlan(at, None, "Your board's order", (), ()))
    assert "next: nothing" in capsys.readouterr().out


def test_two_stand_in_checkpoints_each_close_their_merges_and_claude_rechecks_none(
    repo, fake_lead, fake_clock, monkeypatch
):
    """ADR 53 (F282, the owner, 2026-11-24): while Claude is out, a stand-in reviews each batch
    of merges and its checkpoint is final: each row is finished, and once Claude is free
    nothing is left for it to check."""
    _claude_at(repo, 1.0)
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text='{"findings": []}', duration_s=1))
    roles = {**ROLES, "checkpoint-stand-in": (COPILOT.id,)}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    s = session.open_session(replace(_config(repo), agents=agents, roles=roles))
    head = git(repo, "rev-parse", "HEAD").strip()

    def merged(*tickets: str) -> None:
        s.state.unchecked = [f"{ticket} {head} local-m" for ticket in tickets]

    for batch in (("m1-01-a", "m1-02-b"), ("m1-03-c", "m1-04-d")):
        merged(*batch)
        assert session.find_row(s, "checkpoint") is None  # the last one left no row
        queued = session.enqueue(
            s, "checkpoint", "m1", session.checkpoint_reason(s.state), milestone="m1"
        )
        loop.run_queued(s, queued, escalate=False)
        assert s.state.unchecked == []
    first, second = specs
    assert "m1-02-b" in first.prompt and "m1-03-c" not in first.prompt
    assert "m1-03-c" in second.prompt and "m1-02-b" not in second.prompt
    rows = _queue(repo)
    assert len(rows) == 2 and all(r["done"] is not None for r in rows)
    assert [r["reason"] for r in rows] == [
        "after m1-01-a and m1-02-b merged",
        "after m1-03-c and m1-04-d merged",
    ]
    _, jobs = fake_lead
    fake_clock[0] = FIVE_RESETS + timedelta(minutes=1)
    assert session.find_row(s, "checkpoint") is None and jobs == []
    session.close_session(s)


def test_a_recheck_queued_before_adr_53_is_finished_at_the_next_pick_without_a_job(
    repo, fake_lead, fake_clock, monkeypatch
):
    """ADR 53 item 3: a checkpoint row parked for Claude's re-check, its state file still
    holding `recheck`, is done at the next run's first pick, with no job and no stand-in."""
    _claude_at(repo, 1.0)
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text='{"findings": []}', duration_s=1))
    state_path = _config(repo).runs_dir / "state.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps(
            {
                "recheck": ["m1-01-a abc123 local-m", "m1-02-b abc123 local-m"],
                "recheck_filed": [["m1-01-a", "coucou/part1.py"]],
                "queued": {"checkpoint:m1": {"milestone": "m1"}},
            }
        )
    )
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    reason = "Claude re-checks m1-01-a and m1-02-b, after a stand-in"
    created, parked = THURSDAY.isoformat(), FIVE_RESETS.isoformat()
    metrics.queue_job(conn, project, "checkpoint", "m1", reason, created, parked)
    conn.commit()
    conn.close()
    roles = {**ROLES, "checkpoint-stand-in": (COPILOT.id,)}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    s = session.open_session(replace(_config(repo), agents=agents, roles=roles))
    loop.work_queue(s, escalate=False, once=True)
    _, jobs = fake_lead
    assert jobs == [] and specs == []
    assert all(r["done"] is not None for r in _queue(repo))
    assert _state(repo).queued == {}
    session.close_session(s)


def _four_merges(repo: Path, fake_model) -> None:
    for n in range(1, 5):
        _add_task(repo, f"m1-0{n}-thing")
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)

    def change(n: int):
        def run(repo, prompt):
            (repo / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    fake_model.extend(change(n) for n in range(1, 5))


def test_each_batch_of_merges_gets_its_own_stand_in_checkpoint_and_nothing_waits_for_claude(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """F151 (2026-10-17): each batch's merges get a stand-in at the next pick. ADR 53: each
    stand-in's checkpoint is final, so its row is finished, not parked for Claude."""
    _claude_at(repo, 1.0)
    _four_merges(repo, fake_model)
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text='{"findings": []}', duration_s=1))
    roles = {**ROLES, "checkpoint-stand-in": (COPILOT.id,)}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    s = session.open_session(replace(_config(repo), agents=agents, roles=roles))
    for _ in range(3):  # m1-01, m1-02 and its stand-in, then m1-03
        loop.work_queue(s, escalate=False, once=True)
    assert len(specs) == 1  # one merge since: no checkpoint yet
    [row] = _queue(repo)
    assert row["done"] is not None and row["reason"] == "after m1-01-thing and m1-02-thing merged"
    loop.work_queue(s, escalate=False, once=True)  # m1-04, then the stand-in on the new batch
    first, second = specs
    assert "m1-02-thing" in first.prompt and "m1-03-thing" not in first.prompt
    assert "m1-03-thing" in second.prompt and "m1-04-thing" in second.prompt
    assert "m1-02-thing" not in second.prompt
    assert all(r["done"] is not None for r in _queue(repo))
    _, jobs = fake_lead
    assert jobs == [] and s.state.unchecked == []


def test_a_stand_in_that_fails_on_the_next_batch_parks_the_checkpoint_for_claude(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """F151: the first batch's stand-in passed and closed its merges (ADR 53); the next
    batch's stand-in fails, so its row parks until Claude's reset, its merges unchecked."""
    _claude_at(repo, 1.0)
    _four_merges(repo, fake_model)
    _fake_copilot(monkeypatch, JobResult(ok=True, text='{"findings": []}', duration_s=1))
    roles = {**ROLES, "checkpoint-stand-in": (COPILOT.id,)}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    s = session.open_session(replace(_config(repo), agents=agents, roles=roles))
    for _ in range(3):  # m1-01, m1-02 and its stand-in, then m1-03
        loop.work_queue(s, escalate=False, once=True)
    failed = _fake_copilot(monkeypatch, JobResult(ok=False, text="", duration_s=1))
    loop.work_queue(s, escalate=False, once=True)  # m1-04, then the stand-in that fails
    assert len(failed) == 1 and "m1-04-thing" in failed[0].prompt
    assert len(s.report.tasks) == 4 and all(t.result == "done" for t in s.report.tasks)
    [row] = [r for r in _queue(repo) if r["done"] is None]
    assert row["not_before"] == FIVE_RESETS.isoformat()
    assert row["reason"] == "after m1-03-thing and m1-04-thing merged"
    assert [m.split()[0] for m in s.state.unchecked] == ["m1-03-thing", "m1-04-thing"]
    _, jobs = fake_lead
    assert jobs == []


def test_without_a_stand_in_the_next_batch_leaves_the_checkpoint_parked_for_claude(
    repo, fake_model, fake_lead, fake_clock
):
    """F151: with no stand-in to run, the row parks again and the developer tickets go on."""
    _claude_at(repo, 1.0)
    _four_merges(repo, fake_model)
    s = session.open_session(_config(repo))
    for _ in range(4):
        loop.work_queue(s, escalate=False, once=True)
    assert len(s.report.tasks) == 4 and all(t.result == "done" for t in s.report.tasks)
    [row] = _queue(repo)
    assert (row["done"], row["not_before"]) == (None, FIVE_RESETS.isoformat())
    _, jobs = fake_lead
    assert jobs == [] and len(s.state.unchecked) == 4


def _a_due_review_and_two_tickets(repo: Path) -> None:
    """F9's tickets are all done, so its review is due; F10 has two developer tickets."""
    _two_milestones(repo)
    git(repo, "mv", ".softfield/tasks/ready/f9-02-last.md", ".softfield/tasks/done/f9-02-last.md")
    path = write_task(repo / ".softfield" / "tasks" / "ready", "f10-02-after")
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: f10\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "f9 done")


def _review_row(repo: Path) -> dict[str, object]:
    [row] = [row for row in _rows(repo, "work_queue") if row["kind"] == "review"]
    return row


def test_a_review_at_100_percent_parks_and_a_developer_ticket_runs_meanwhile(
    repo, fake_clock, at_the_keyboard, monkeypatch, capsys
):
    """F53 D1: on 2026-10-08 the runner slept 3 h 30 in `wait_for_room` with about 40
    developer tickets ready. The review parks its row, as a checkpoint does (ADR 16 item 4),
    at the window's real limit (ADR 50 item 3)."""
    _a_due_review_and_two_tickets(repo)
    _claude_at(repo, 1.0)
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))
    monkeypatch.setattr(waits, "wait_for_room", lambda *a: pytest.fail("the runner slept"))
    s = session.open_session(_config(repo))
    assert loop.work_queue(s, reviews=True, once=True) is False
    assert ran == ["f10-01-next"] and s.report.review is None
    assert fake_clock[0] == THURSDAY  # nothing slept
    row = _review_row(repo)
    assert (row["subject"], row["done"], row["not_before"]) == ("f9", None, FIVE_RESETS.isoformat())
    out = capsys.readouterr().out
    assert "[y/N]" not in out
    assert "⏸ [runner] the review of f9 waits for Claude · resumes 14:00 (in 2 h" in out
    assert "Parked the review of f9: claude: 5-hour window 100% used" in s.report.notes[0]
    assert _state(repo).review_stop == {}  # parked is no stop: the milestone stays due
    # After the reset the review goes before the next ticket
    fake_clock[0] = FIVE_RESETS + timedelta(minutes=1)
    assert loop.work_queue(s, reviews=True, once=True) is False
    assert ran == ["f10-01-next"] and s.report.review == "f9"
    assert _review_row(repo)["done"] is None  # the review loop finishes it


def test_with_no_ticket_left_the_queue_sleeps_to_the_parked_reviews_reset(
    repo, fake_clock, at_the_keyboard, monkeypatch
):
    """The run doesn't end while a review waits for Claude: it is next after the reset."""
    _a_due_review_and_two_tickets(repo)
    _claude_at(repo, 1.0)
    ran: list[tuple[str, bool]] = []
    merge = _merge_any(repo, [])

    def run_task(s, task):
        ran.append((task.id, session.now() < FIVE_RESETS))
        return merge(s, task)

    monkeypatch.setattr(loop, "run_task", run_task)
    s = session.open_session(_config(repo))
    assert loop.work_queue(s, reviews=True) is False
    assert ran == [("f10-01-next", True), ("f10-02-after", True)]
    assert s.report.review == "f9" and fake_clock[0] > FIVE_RESETS


# --- ADR 38: no checkpoint on merges the milestone's review reads ---------------------------


def _ticket_in(repo: Path, folder: str, task_id: str) -> None:
    path = write_task(repo / ".softfield" / "tasks" / folder, task_id)
    key = task_id.split("-")[0]
    path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {key}\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"{task_id} in {folder}")


def _merged(s: session.Session, task_id: str) -> None:
    """A developer merge of ``task_id`` (already in done/), as ``_merge`` lists it."""
    s.state.unchecked.append(f"{task_id} abc123 local-m")
    task = type("T", (), {"agent": "developer", "milestone": task_id.split("-")[0]})()
    review_job.note_merge(s, task, TaskRecord(id=task_id, milestone=task.milestone, result="done"))


def test_a_queued_checkpoint_whose_merges_the_review_reads_runs_no_job(repo, fake_lead, capsys):
    _, jobs = fake_lead
    for n in (1, 2):
        _ticket_in(repo, "done", f"f9-0{n}-done")
    _ticket_in(repo, "ready", "f9-03-last")
    s = session.open_session(_config(repo))
    _merged(s, "f9-01-done")
    _merged(s, "f9-02-done")  # the count reaches 2: a checkpoint is queued
    row = session.find_row(s, session.CHECKPOINT)
    assert row is not None
    path = repo / ".softfield" / "tasks"
    (path / "ready" / "f9-03-last.md").rename(path / "done" / "f9-03-last.md")  # the last merge
    loop.run_queued(s, row, escalate=False)
    assert jobs == [] and s.state.unchecked == []
    assert session.find_row(s, session.CHECKPOINT) is None
    assert "no checkpoint: F9's review reads f9-01-done, f9-02-done" in capsys.readouterr().out
    loop._queue_due_review(s)
    review = session.find_row(s, session.REVIEW)
    assert review is not None and review.subject == "f9"
    session.close_session(s)


# --- a fresh reading of Claude's windows at the start of a session (f4-07) ---------------


def _fresh_claude(
    monkeypatch, probe: Callable[[], JobResult]
) -> tuple[list[ClaudeJob], list[datetime]]:
    """Headless Claude faked: the probe answers with ``probe()``; a lead ticket implements and
    takes 20 minutes. Returns the jobs, and when the probes ran."""
    monkeypatch.setattr(waits, "fresh_reading", REAL_FRESH_READING)
    jobs: list[ClaudeJob] = []
    probed: list[datetime] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        jobs.append(job)
        if job.kind == "probe":
            probed.append(session.now())
            return probe()
        _lead_writes(repo_, f"lead{len(jobs)}")
        time.sleep(20 * 60)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return jobs, probed


def _probe_reads(five_hour: float) -> JobResult:
    readings = (Reading("five_hour", five_hour, FIVE_RESETS), Reading("seven_day", 0.10, MONDAY))
    return JobResult(
        ok=True,
        text="ok",
        duration_s=1.2,
        usage={"input_tokens": 10, "output_tokens": 48, "cache_read_input_tokens": 12413},
        num_turns=1,
        cost_usd=0.018,
        readings=readings,
        model="claude-haiku-4-5-20251001",
    )


def test_a_fresh_reading_under_the_owners_share_runs_the_lead_ticket_without_waiting(
    repo, fake_clock, monkeypatch
):
    """The owner, 2026-10-02: a run began at the owner's share of the 5-hour window, from the
    last session's reading, when the window had room."""
    _claude_at(repo, 0.80)
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    _passes(monkeypatch)
    jobs, probed = _fresh_claude(monkeypatch, lambda: _probe_reads(0.20))
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-01-lead", "done"),
        ("m1-02-lead", "done"),
    ]
    assert _rows(repo, "owner_items") == [] and _state(repo).parked == {}
    # The second lead ticket, 20 minutes on, gets a reading of its own (F89 D2), and so does
    # the review the last merge made due.
    assert [j.kind for j in jobs] == ["probe", "lead-ticket", "probe", "lead-ticket", "probe"]
    assert probed == [THURSDAY + timedelta(minutes=20 * n) for n in range(3)]
    assert (jobs[0].model, jobs[0].allowed_tools) == ("haiku", ())
    probe = next(j for j in _rows(repo, "jobs") if j["role"] == "probe")
    assert (probe["agent"], probe["outcome"], probe["ticket_id"]) == (
        "claude-haiku",
        "passed",
        None,
    )
    assert (probe["cost_usd"], probe["model"]) == (0.018, "claude-haiku-4-5-20251001")
    fresh = [e for e in _rows(repo, "usage_events") if e["agent"] == "claude-haiku"]
    assert {(e["window"], e["value"]) for e in fresh} == {("five_hour", 0.2), ("seven_day", 0.1)}


def _probe_session(
    repo: Path,
    monkeypatch,
    probe: Callable[[], JobResult],
    *,
    kind: str = dispatch.PLANNER,
    age: timedelta = timedelta(minutes=11),
) -> tuple[session.Session, list[datetime]]:
    """A session with one queued ``kind`` row and nothing else, a reading ``age`` old, and the
    probe answering with ``probe()``. Returns the session, and when the probes ran."""
    _claude_at(repo, 0.80, age=age)
    probed: list[datetime] = []

    def answer(*args: object) -> JobResult:
        probed.append(session.now())
        return probe()

    monkeypatch.setattr(waits, "probe", answer)
    s = session.open_session(_config(repo))
    session.enqueue(s, kind, "general#1", "a message")
    return s, probed


@pytest.mark.parametrize("kind", [dispatch.PLANNER, dispatch.SETUP, dispatch.REPORT, "review"])
def test_a_queued_claude_job_alone_gets_a_fresh_reading(repo, fake_clock, monkeypatch, kind):
    s, probed = _probe_session(repo, monkeypatch, lambda: _probe_reads(0.20), kind=kind)
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY]
    session.close_session(s)


def test_a_planner_reply_goes_by_a_reading_five_minutes_old(repo, fake_clock, monkeypatch):
    s, probed = _probe_session(
        repo, monkeypatch, lambda: _probe_reads(0.20), age=timedelta(minutes=5)
    )
    REAL_FRESH_READING(s)
    assert probed == []
    session.close_session(s)


def test_each_old_reading_in_one_session_gets_a_probe(repo, fake_clock, monkeypatch):
    s, probed = _probe_session(repo, monkeypatch, lambda: _probe_reads(0.20))
    REAL_FRESH_READING(s)
    fake_clock[0] += timedelta(hours=1)
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY, THURSDAY + timedelta(hours=1)]
    # Each keeps its own row, so its dollars, and its own log
    rows = [j for j in _rows(repo, "jobs") if j["role"] == "probe"]
    assert [(j["attempt"], j["cost_usd"]) for j in rows] == [(1, 0.018), (2, 0.018)]
    assert [Path(str(j["log_path"])).name for j in rows] == [
        "claude-probe.log",
        "claude-probe-2.log",
    ]
    session.close_session(s)


@pytest.mark.parametrize("paused", [THURSDAY.isoformat(), metrics.ARCHIVED])
def test_a_held_project_gets_a_probe_for_its_planning_alone(repo, fake_clock, monkeypatch, paused):
    """Its lead tickets and reviews can't start, so they ask for no reading every 10 minutes."""
    _lead_task(repo, "m1-01-lead")
    s, probed = _probe_session(repo, monkeypatch, lambda: _probe_reads(0.20), kind="review")
    _pause_project(repo, paused)
    REAL_FRESH_READING(s)
    assert probed == []
    session.enqueue(s, dispatch.PLANNER, "general#1", "a message")
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY]
    session.close_session(s)


def test_a_review_queued_by_the_pick_that_starts_it_gets_a_fresh_reading(
    repo, fake_clock, monkeypatch
):
    _f9_review_due(repo, fast_lane=False)
    waiting: list[list[str]] = []
    monkeypatch.setattr(
        waits, "fresh_reading", lambda s: waiting.append([r.kind for r in session.open_rows(s)])
    )
    s = session.open_session(_config(repo))
    assert loop.work_queue(s, reviews=True) is False
    assert s.report.review == "f9"
    assert waiting == [["review"]]
    session.close_session(s)


def test_a_failed_probe_is_not_repeated_for_ten_minutes(repo, fake_clock, monkeypatch):
    failed = JobResult(ok=False, text="Connection error.", duration_s=0.0, transient=True)
    s, probed = _probe_session(repo, monkeypatch, lambda: failed)
    REAL_FRESH_READING(s)
    fake_clock[0] += timedelta(minutes=9)
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY]
    fake_clock[0] += timedelta(minutes=1)
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY, THURSDAY + timedelta(minutes=10)]
    session.close_session(s)


def test_no_probe_without_claude_work(repo, fake_model, fake_clock, monkeypatch):
    _claude_at(repo, 0.80)
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    jobs, _ = _fresh_claude(monkeypatch, lambda: _probe_reads(0.20))
    s = session.open_session(_config(repo))
    loop.work_queue(s)  # without the review, itself Claude work, that the merge makes due
    assert [t.result for t in s.report.tasks] == ["done"]
    assert jobs == []
    session.close_session(s)


def test_no_probe_when_the_reading_is_under_ten_minutes_old(repo, fake_clock, monkeypatch):
    _claude_at(repo, 0.80, age=timedelta(minutes=9))
    _switch_on(repo, "five_hour")  # the 80% stands, and the lead ticket goes at once
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    jobs, _ = _fresh_claude(monkeypatch, lambda: _probe_reads(0.20))
    report = _run(repo)
    # None before the lead ticket; the one after it, 20 minutes on, is its review's
    assert [j.kind for j in jobs] == ["lead-ticket", "probe"]
    assert [t.result for t in report.tasks] == ["done"]


@pytest.mark.parametrize(
    ("probe", "why"),
    [
        (lambda: JobResult(ok=True, text="ok", duration_s=1.0), "no rate_limit_event"),
        (
            lambda: JobResult(ok=False, text="Connection error.", duration_s=0.0, transient=True),
            "Connection error.",
        ),
    ],
)
def test_a_failed_probe_falls_back_to_the_stored_reading(
    repo, fake_clock, monkeypatch, capsys, probe, why
):
    _claude_at(repo, 0.80)
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    jobs, _ = _fresh_claude(monkeypatch, probe)
    report = _run(repo)
    assert [j.kind for j in jobs] == ["probe", "lead-ticket", "probe"]  # the last, its review's
    out = capsys.readouterr().out
    assert f"no fresh reading of Claude's windows ({why})" in out
    assert "the stored one from 11:30" in out
    assert [t.result for t in report.tasks] == ["done"]
    assert _rows(repo, "owner_items") == []
    outcomes = [j["outcome"] for j in _rows(repo, "jobs") if j["role"] == "probe"]
    assert outcomes == ["failed", "failed"]


# --- an expired login holds Claude's jobs (bug-59) ------------------------------------------

LOGIN_RESULT = "Failed to authenticate: OAuth session expired and could not be refreshed"
LOGIN_TEXT = "Claude's login has expired: log in again on this machine."
PLANNER_REPLY = 'Here.\n```json\n{"points": []}\n```'


class _Login:
    """Headless Claude behind a login that works or not: what ran, in order, and every word
    to the owner's phone."""

    def __init__(self, monkeypatch) -> None:
        self.works = False
        self.jobs: list[str] = []
        self.told: list[str] = []
        monkeypatch.setattr(claude, "run_claude", self._run_claude)
        monkeypatch.setattr(session, "_notify", lambda s, words, path: self.told.append(words))

    def _run_claude(self, job, repo_, timeout, log_path, now, resume=None):
        self.jobs.append(job.kind)
        if not self.works:
            raise LoginExpired(LOGIN_RESULT)
        if job.kind == "lead-ticket":
            _lead_writes(repo_, "lead")
        return JobResult(
            ok=True,
            text=PLANNER_REPLY if job.kind == "planner" else "ok",
            duration_s=1.0,
            session_id="s1",
        )


def _login_items(repo: Path) -> list[dict[str, object]]:
    return [i for i in _rows(repo, "owner_items") if i["kind"] == session.LOGIN_KIND]


def _picks(s: session.Session) -> None:
    """The picks until nothing can run, as `softfield run`'s turn makes them."""
    loop.work_queue(s, reviews=True, wait=False)


def test_a_lead_ticket_on_an_expired_login_waits_and_goes_once_the_login_works(
    repo, fake_model, fake_clock, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    _passes(monkeypatch)
    fake_model.append(_implement)
    login = _Login(monkeypatch)
    s = session.open_session(_config(repo))

    _picks(s)
    # Stopped in ready/, with no attempt counted, and the developer's ticket still ran
    assert login.jobs == ["lead-ticket"]
    assert [(t.id, t.result) for t in s.report.tasks] == [("m1-02-thing", "done")]
    tasks = repo / ".softfield" / "tasks"
    assert (tasks / "ready" / "m1-01-lead.md").is_file()
    assert not list((tasks / "blocked").glob("*.md"))
    [job] = [j for j in _rows(repo, "jobs") if j["role"] == "lead-ticket"]
    assert (job["outcome"], job["note"]) == ("failed", "parked")
    # One item, in words, with no command, and one notification
    [item] = _login_items(repo)
    assert (item["text"], item["command"], item["resolved"]) == (LOGIN_TEXT, "", None)
    assert len(login.told) == 1
    # While it waits, the run says what for, and doesn't sleep as for a limit
    ready = load_dir(s.tasks_dir("ready"), 150)
    line = loop._idle_line(s, ready, set(), {})
    assert "1 ticket waits for Claude's login" in line and "1 expired Claude login" in line
    assert waits._wait_for_reset(s, ready, session.open_rows(s)) is False

    fake_clock[0] += timedelta(minutes=4, seconds=59)
    _picks(s)
    assert login.jobs == ["lead-ticket"]  # no probe within 5 minutes of the last word

    fake_clock[0] += timedelta(seconds=1)
    _picks(s)
    assert login.jobs == ["lead-ticket", "probe"]  # still out: it keeps waiting
    assert (tasks / "ready" / "m1-01-lead.md").is_file()
    [item] = _login_items(repo)
    assert item["resolved"] is None and len(login.told) == 1

    login.works = True
    _picks(s)
    assert login.jobs == ["lead-ticket", "probe"]  # the next probe's 5 minutes aren't up

    fake_clock[0] += timedelta(minutes=5)
    _picks(s)
    assert login.jobs == ["lead-ticket", "probe", "probe", "lead-ticket"]
    assert (tasks / "done" / "m1-01-lead.md").is_file()
    [item] = _login_items(repo)
    assert item["resolved"] is not None and len(login.told) == 1
    assert _state(repo).parked == {} and _state(repo).interrupted == {}
    assert git(repo, "branch", "--show-current").strip() == "main"


def test_a_planner_job_on_an_expired_login_keeps_its_row_and_says_nothing_on_its_thread(
    repo, fake_model, fake_clock, monkeypatch
):
    _plan_message(repo, "f7", "Why one queue?")
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    s = session.open_session(_config(repo))

    _picks(s)
    # The planner's job was stopped; Claude's next job waits with it and runs nothing
    assert login.jobs == ["planner"]
    [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert row["done"] is None and row["not_before"] is not None
    assert [m["author"] for m in _messages(repo)] == ["owner"]
    assert [i["kind"] for i in _rows(repo, "owner_items")] == [session.LOGIN_KIND]
    assert len(login.told) == 1

    login.works = True
    fake_clock[0] += timedelta(minutes=5)
    _picks(s)
    assert login.jobs == ["planner", "probe", "planner", "lead-ticket"]
    [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert row["done"] is not None
    assert [m["author"] for m in _messages(repo)] == ["owner", "lead"]
    assert _state(repo).queued == {}
    [item] = _login_items(repo)
    assert item["resolved"] is not None


def test_a_review_parked_while_the_login_is_out_goes_when_it_works(
    repo, fake_model, fake_clock, monkeypatch
):
    """A support job Claude can't take meanwhile is held for the login too, not for a limit."""
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    s = session.open_session(_config(repo))
    _picks(s)
    assert waits.park_review(s, "m1") is True
    [row] = [r for r in session.open_rows(s) if r.kind == session.REVIEW]
    assert s.state.queued[session.row_key(row)][session.LOGIN_HELD] is True
    hold = waits.claude_hold(s, session.now())
    assert hold is not None and hold.reason == "Claude's login has expired"
    login.works = True
    fake_clock[0] += timedelta(minutes=5)
    waits.check_login(s)
    [row] = [r for r in session.open_rows(s) if r.kind == session.REVIEW]
    assert row.not_before is None and session.LOGIN_HELD not in s.state.queued[session.row_key(row)]
    assert waits.claude_hold(s, session.now()) is None


def test_a_restart_on_a_login_still_out_holds_the_ticket_again_and_says_nothing_new(
    repo, fake_model, fake_clock, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    first = session.open_session(_config(repo))
    _picks(first)
    session.close_session(first)

    second = session.open_session(_config(repo))
    assert _state(repo).parked["m1-01-lead"][session.RETRY] is True  # a restart tries it at once
    _picks(second)
    assert login.jobs == ["lead-ticket", "probe"]  # the probe goes first, and holds it again
    entry = _state(repo).parked["m1-01-lead"]
    assert session.RETRY not in entry and entry[session.LOGIN_HELD] is True
    assert len(_login_items(repo)) == 1 and len(login.told) == 1


def test_a_restart_after_logging_in_clears_the_item_and_runs_the_ticket(
    repo, fake_model, fake_clock, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    first = session.open_session(_config(repo))
    _picks(first)
    session.close_session(first)

    login.works = True
    _picks(session.open_session(_config(repo)))  # at once: the owner may have just logged in
    assert login.jobs == ["lead-ticket", "probe", "lead-ticket"]
    [item] = _login_items(repo)
    assert item["resolved"] is not None


def test_the_login_is_the_machines_so_another_projects_item_stands_for_this_one(
    repo, fake_model, fake_clock, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    conn = metrics.open_db(_config(repo).metrics_db)
    other = metrics.upsert_project(conn, "other", repo="/elsewhere")
    metrics.upsert_owner_item(
        conn, other, session.LOGIN_KIND, "claude", text=LOGIN_TEXT, command="", created="2026"
    )
    conn.commit()
    conn.close()
    s = session.open_session(_config(repo))
    assert s.db is not None
    waits.check_login(s)  # the first pick asks: the other project's item says it's out
    assert login.jobs == ["probe"]
    fake_clock[0] += timedelta(minutes=5)
    _picks(s)
    assert login.jobs == ["probe", "probe", "lead-ticket"]
    [item] = _login_items(repo)
    assert item["project_id"] == other and item["resolved"] is None
    assert login.told == []

    login.works = True
    fake_clock[0] += timedelta(minutes=5)
    waits.check_login(s)
    [item] = _login_items(repo)
    assert item["resolved"] is not None  # whichever project's probe passes clears it


def test_a_job_that_cannot_park_waits_for_the_login_where_it_is(repo, fake_clock, monkeypatch):
    """A review `runner milestone` runs has no queue to go back to: it waits, as for a limit."""
    login = _Login(monkeypatch)
    s = session.open_session(_config(repo))
    tries: list[datetime] = []
    real = login._run_claude

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        tries.append(session.now())
        login.works = len(tries) > 1
        return real(job, repo_, timeout, log_path, now, resume)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    job = JobSpec(role="review", prompt="Review.", timeout=1)
    result = session.call_claude(s, job, "m1", "m1-review-r1")
    assert result.ok and tries == [THURSDAY, THURSDAY + timedelta(minutes=5)]
    assert len(_login_items(repo)) == 1 and len(login.told) == 1


# --- F101: `runner run` holds when it has nothing to run -------------------------------------


def _idles(monkeypatch, *polls: Callable[[], object]) -> None:
    """The idle hold's polls: at each, the next of ``polls`` happens meanwhile; after the last,
    the owner ends the run (Ctrl-C)."""
    left = list(polls)

    def wait() -> None:
        if not left:
            raise KeyboardInterrupt
        left.pop(0)()

    monkeypatch.setattr(loop, "_idle_wait", wait)


def _says(repo: Path) -> object:
    """What the run shows while it holds: it waits for the owner, so until no time."""
    activity, until = _activity(repo)
    assert until is None
    return activity


RESET = "Mon 16:00"  # the week's reset in the idle line, MONDAY in the tests' time zone


def test_every_lead_ticket_held_by_the_week_holds_the_run_which_says_what_waits_once(
    repo, fake_lead, fake_clock, at_the_keyboard, monkeypatch, capsys
):
    """2026-10-10: 22 lead tickets waited for the week's reserve, the run ended after 2.9
    minutes, and for two days nothing the owner asked from the dashboard was applied. With the
    week full (ADR 50), they go at its reset."""
    _readings_at(repo, 1.0)
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    _, jobs = fake_lead
    seen: list[object] = []

    def a_day_passes() -> None:  # nothing ran: no report at midnight (D3)
        seen.append(_says(repo))
        fake_clock[0] += timedelta(days=1)

    _idles(monkeypatch, lambda: seen.append(_says(repo)), a_day_passes, a_day_passes)
    report = _run(repo)
    line = f"Idle: 2 lead tickets wait for Claude's week · until about {RESET}"
    assert seen == [line, line, line]  # three polls: the queue didn't return
    assert jobs == [] and report.tasks == [] and not report.idle  # and it spent no Claude
    assert capsys.readouterr().out.count(line) == 1
    assert not (repo / ".softfield" / "sessions").exists()


def test_the_run_takes_a_lead_ticket_over_the_pace_line_at_once_and_never_idles(
    repo, fake_lead, fake_clock, monkeypatch
):
    """ADR 50 item 2: at 50%, past Thursday's line, nothing else can start, so it goes now
    (ADR 44 item 6 let it go on Friday at 16:00)."""
    _readings_at(repo, 0.5)
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    ran_at: list[datetime] = []

    def lead(job, repo_):
        ran_at.append(session.now())
        _lead_implements(job, repo_)

    script.append(lead)
    _passes(monkeypatch)
    monkeypatch.setattr(loop, "_idle_wait", lambda: pytest.fail("it held"))
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-lead", "done")]
    assert ran_at == [THURSDAY]


def test_the_weeks_reset_while_the_run_is_idle_runs_the_ticket_by_itself(
    repo, fake_lead, fake_clock, monkeypatch
):
    _readings_at(repo, 1.0)
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)

    def the_week_resets() -> None:
        fake_clock[0] = MONDAY + timedelta(minutes=1)

    _idles(monkeypatch, the_week_resets)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-lead", "done")]


def test_with_nothing_ready_the_run_holds_and_picks_a_ticket_that_appears(
    repo, fake_model, fake_clock, monkeypatch, capsys
):
    """An approved plan's tickets reach .softfield/tasks/ready/ while the run is up."""
    fake_model.append(_implement)
    seen: list[object] = []

    def a_plan_is_approved() -> None:
        seen.append(_says(repo))
        _add_task(repo, "m1-01-thing")

    _idles(monkeypatch, a_plan_is_approved)
    report = _run(repo)
    assert seen == ["Idle: nothing is ready"]
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    assert "[runner] Idle: nothing is ready" in capsys.readouterr().out


def test_the_idle_line_is_logged_again_when_what_it_waits_for_changes(
    repo, fake_lead, fake_clock, monkeypatch, capsys
):
    _readings_at(repo, 1.0)
    _lead_task(repo, "m1-01-lead")
    seen: list[object] = []

    def look() -> None:
        seen.append(_says(repo))

    def a_sign_off_is_asked() -> None:
        look()
        conn = metrics.open_db(_config(repo).metrics_db)
        try:
            project = metrics.upsert_project(conn, repo.name, repo=str(repo))
            for kind, subject in (
                ("signoff", "m0"),
                ("blocked", "m0-01-a"),
                ("blocked", "m0-02-b"),
            ):
                metrics.upsert_owner_item(
                    conn,
                    project,
                    kind,
                    subject,
                    text="…",
                    command="…",
                    created=THURSDAY.isoformat(),
                )
        finally:
            conn.close()

    _idles(monkeypatch, look, a_sign_off_is_asked, look, look)
    _run(repo)
    first = f"Idle: 1 lead ticket waits for Claude's week · until about {RESET}"
    second = f"{first} · waiting for you: 1 sign-off, 2 blocked tickets"
    assert seen == [first, first, second, second]
    out = capsys.readouterr().out
    assert out.count(f"{first}\n") == 1 and out.count(f"{second}\n") == 1


def test_tickets_behind_a_blocked_one_are_named_in_the_idle_line(repo, fake_clock, monkeypatch):
    write_task(repo / ".softfield" / "tasks" / "blocked", "m1-01-thing")
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-02-other", "[m1-01-thing]")
    _add_task(repo, "m1-03-more", "[m1-02-other]")
    seen: list[object] = []
    _idles(monkeypatch, lambda: seen.append(_says(repo)))
    report = _run(repo)
    assert seen == ["Idle: 2 tickets wait behind a blocked or escalated one"]
    assert report.notes == ["Paused (dependency escalated): m1-02-other, m1-03-more"]


def test_once_and_a_milestones_queue_end_with_nothing_to_run_as_before(
    repo, fake_lead, fake_clock, monkeypatch
):
    _readings_at(repo, 1.0)
    _lead_task(repo, "m1-01-lead")
    monkeypatch.setattr(loop, "_idle_wait", lambda: pytest.fail("it held"))
    s = session.open_session(_config(repo))
    assert loop.work_queue(s, reviews=True, once=True) is False
    assert loop.work_queue(s, milestone="m1") is False
    assert _state(repo).parked == {}


# --- Claude alone: a developer ticket waits for it (F204 D4, D5) ------------------------------


def _alone(repo: Path) -> SessionReport:
    report = loop.run_session(_claude_alone(repo), once=False, dry_run=False, escalate=False)
    assert report is not None
    return report


@pytest.mark.parametrize(
    ("five_hour", "week", "why"),
    [
        (0.10, 0.72, f"waits for Claude, past your reserve (its week over 70%) until {RESET}"),
        (
            0.80,
            0.10,
            "waits for Claude, past your reserve (its 5-hour window over 75%) until Thu 14:00",
        ),
        (0.10, 1.0, f"waits for Claude until {RESET}"),
    ],
)
def test_with_claude_alone_past_the_reserve_no_developer_ticket_starts_and_the_idle_line_says_so(
    repo, fake_model, fake_clock, monkeypatch, capsys, five_hour, week, why
):
    _claude_at(repo, five_hour, week)
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(claude, "run_claude", lambda *a, **k: pytest.fail("it started"))
    seen: list[object] = []
    _idles(monkeypatch, lambda: seen.append(_says(repo)))
    assert _alone(repo).tasks == []
    assert seen == [f"Idle: 1 developer ticket {why}"]
    capsys.readouterr()
    loop.dry_run_plan(_claude_alone(repo))  # the page's list says the same
    out = capsys.readouterr().out
    assert f"   m1-01-thing: {why}" in out and "next: nothing" in out


def test_with_claude_alone_the_held_ticket_goes_at_the_reset(
    repo, fake_model, fake_clock, monkeypatch
):
    _claude_at(repo, 0.80)
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(claude, "run_claude", _claude_developer([]))

    def the_window_resets() -> None:
        fake_clock[0] = FIVE_RESETS + timedelta(minutes=1)

    _idles(monkeypatch, the_window_resets)
    assert [t.result for t in _alone(repo).tasks] == ["done"]


def test_with_claude_alone_under_the_reserve_the_pace_line_holds_nothing(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 50: the pace orders the work, it never stops the line; 50% is past Thursday's line."""
    _claude_at(repo, 0.60, week=0.50)
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(claude, "run_claude", _claude_developer([]))
    assert [t.result for t in _alone(repo).tasks] == ["done"]


@pytest.mark.parametrize("lifted_by", ["switch", "fast lane"])
def test_the_owners_switch_and_the_fast_lane_use_the_reserve_with_claude_alone(
    repo, fake_model, fake_clock, monkeypatch, lifted_by
):
    _claude_at(repo, 0.10, week=0.72)
    _on_card(repo, "f9-01-thing", 9)
    if lifted_by == "switch":
        _switch_on(repo, "week")
    else:
        _fast_lane(repo, "f9", 9)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    monkeypatch.setattr(claude, "run_claude", _claude_developer([]))
    assert [t.result for t in _alone(repo).tasks] == ["done"]


def test_run_this_now_may_use_the_reserve_but_not_pass_a_limit_with_claude_alone(repo, fake_clock):
    """F415 D5: only what holds the fast lane holds the row the owner asked for."""
    _add_task(repo, "m1-01-thing")
    _claude_at(repo, 0.80)
    [line] = loop.factory_plan([_claude_alone(repo)], THURSDAY).lines
    assert line.group == dispatch.WAITS and dispatch.held_by(line.waits) is None
    _claude_at(repo, 1.0, age=timedelta(minutes=1))
    [line] = loop.factory_plan([_claude_alone(repo)], THURSDAY).lines
    assert line.waits is not None and dispatch.held_by(line.waits) == line.waits


def test_past_the_reserve_a_lead_ticket_goes_while_the_developers_waits_with_claude_alone(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    _claude_at(repo, 0.10, week=0.72)
    _add_task(repo, "m1-01-thing")
    _lead_task(repo, "m1-02-lead")
    script, jobs = fake_lead
    script.append(lambda job, repo_: _lead_writes(repo_, "lead"))
    _passes(monkeypatch)
    report = _alone(repo)
    assert [(t.id, t.result) for t in report.tasks] == [("m1-02-lead", "done")]
    assert [job.kind for job in jobs] == ["lead-ticket"]


def test_while_a_refused_ticket_waits_another_project_with_a_local_developer_works(
    repo, fake_model, fake_clock, monkeypatch, tmp_path_factory
):
    """In `softfield run`'s round: the refused ticket's project says what it waits for, its
    other ticket isn't tried, and the next project's runs."""
    other = tmp_path_factory.mktemp("other") / "repo"
    shutil.copytree(repo, other)
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-thing")
    _add_task(other, "m1-01-thing")
    resets = THURSDAY + timedelta(hours=3)
    refused: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        refused.append(job.kind)
        raise UsageLimited(resets, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(_implement)
    alone, local = session.open_session(_claude_alone(repo)), session.open_session(_config(other))
    assert loop.project_round([alone, local], _real_turn) == (False, True)  # refused
    assert loop.project_round([alone, local], _real_turn) == (False, True)
    assert refused == ["developer"]
    assert [(t.id, t.result) for t in local.report.tasks] == [("m1-01-thing", "done")]
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 150)
    assert loop._idle_line(alone, ready, set(), {}) == (
        "Idle: 1 ticket waits for Claude until Thu 15:00"
        " · 1 developer ticket waits for Claude until Thu 15:00"
    )
    session.close_session(alone)
    session.close_session(local)


def test_a_local_developer_never_waits_for_claude(repo, fake_model, fake_clock, capsys):
    """F204: a machine with a local developer is as it was, whatever Claude's windows say."""
    _claude_at(repo, 1.0, week=1.0)
    _add_task(repo, "m1-01-thing")
    assert "-> m1-01-thing: runnable" in _dry_run(repo, capsys)
    fake_model.append(_implement)
    assert [t.result for t in _with_sonnet(repo).tasks] == ["done"]


def _one_merges_and_one_waits_for_the_reserve(repo: Path, fake_model) -> None:
    """A developer ticket to merge, and a lead ticket that keeps M1's review from being due."""
    _readings_at(repo, 1.0)
    _lead_task(repo, "m1-02-lead")
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)


def test_an_idle_run_with_work_done_ends_its_session_at_midnight_to_report_it(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """D3: a run that never ends still reports each day's work; `runner run` then goes on."""
    _one_merges_and_one_waits_for_the_reserve(repo, fake_model)

    def midnight_passes() -> None:
        fake_clock[0] += timedelta(hours=13)

    _idles(monkeypatch, midnight_passes, lambda: pytest.fail("it held past midnight"))
    report = _run(repo)
    assert report.idle and report.review is None
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    assert len(list((repo / ".softfield" / "sessions").glob("*.md"))) == 1


def test_the_new_day_that_ends_an_idle_session_is_the_machines(repo, paris, monkeypatch):
    """F187: 22:30 and 23:10 UTC are one day in UTC, but midnight has passed in Paris."""
    s = session.open_session(_config(repo), None)
    s.report.started = datetime(2026, 10, 29, 22, 30, tzinfo=UTC)
    s.report.tasks = [TaskRecord("m1-01-a", "m1", "done")]
    monkeypatch.setattr(session, "now", lambda: datetime(2026, 10, 29, 23, 10, tzinfo=UTC))
    assert loop._idle_holds(s) is False
    assert s.report.idle
    session.close_session(s)


def test_a_ctrl_c_while_idle_ends_the_run_with_its_session_report(
    repo, fake_model, fake_lead, fake_clock, monkeypatch, capsys
):
    _one_merges_and_one_waits_for_the_reserve(repo, fake_model)
    _idles(monkeypatch)
    report = _run(repo)
    assert not report.idle and report.review is None
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    assert len(list((repo / ".softfield" / "sessions").glob("*.md"))) == 1
    assert "[runner] Ended by you." in capsys.readouterr().out
    assert _rows(repo, "runs")[-1]["ended"] is not None


def _ctrl_c_at_the_owners_requests(monkeypatch, when: Callable[[], object]) -> None:
    """A Ctrl-C that lands outside the poll's sleep: as the run reads the owner's requests."""
    real = loop.apply_owner_requests

    def interrupted(s: session.Session) -> None:
        if when():
            raise KeyboardInterrupt
        real(s)

    monkeypatch.setattr(loop, "apply_owner_requests", interrupted)


def test_a_ctrl_c_between_two_idle_polls_ends_the_run_with_its_session_report_too(
    repo, fake_model, fake_lead, fake_clock, monkeypatch, capsys
):
    """f101-F1: the hold is 5 s of sleep, then the pick's reads; the Ctrl-C may land there."""
    _one_merges_and_one_waits_for_the_reserve(repo, fake_model)
    polls: list[int] = []
    _idles(monkeypatch, lambda: polls.append(1), lambda: pytest.fail("it held on"))
    _ctrl_c_at_the_owners_requests(monkeypatch, lambda: polls)
    report = _run(repo)
    assert not report.idle and not report.restart
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-thing", "done")]
    assert len(list((repo / ".softfield" / "sessions").glob("*.md"))) == 1
    assert "[runner] Ended by you." in capsys.readouterr().out
    assert _rows(repo, "runs")[-1]["ended"] is not None


def test_a_ctrl_c_while_the_run_isnt_idle_is_still_an_interrupt(repo, fake_clock, monkeypatch):
    """Only the idle hold ends quietly: mid-work, the command's exit ends the run as before."""
    _add_task(repo, "m1-01-thing")
    _ctrl_c_at_the_owners_requests(monkeypatch, lambda: True)
    with pytest.raises(KeyboardInterrupt):
        _run(repo)
    assert not (repo / ".softfield" / "sessions").exists()
    session.end_open_runs()
    assert _rows(repo, "runs")[-1]["verdict"] == "interrupted"


def test_live_follows_softfields_main_and_nothing_else(repo, tmp_path, monkeypatch):
    """ADR 30 item 5: the runner runs from `live`, a detached checkout of Softfield's main; a
    merge moves it there, so the restart runs the new code. Another project's main never does."""
    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    assert not loop.update_live(repo)
    (repo / "runner").mkdir()
    (repo / "runner" / "x.py").write_text("X = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a merge")
    assert loop.update_live(repo)
    assert git(live, "rev-parse", "HEAD") == git(repo, "rev-parse", "main")
    assert (live / "runner" / "x.py").is_file()
    assert not loop.update_live(repo)
    other = tmp_path / "other"
    other.mkdir()
    git(other, "init", "-q", "-b", "main")
    git(other, "commit", "-q", "--allow-empty", "-m", "init")
    assert not loop.update_live(other)
    assert not loop.update_live(live)  # run from its own work tree: nothing to follow


def test_live_reinstalls_only_when_a_merge_changes_its_dependencies(repo, tmp_path, monkeypatch):
    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    reinstalled: list[Path] = []
    monkeypatch.setattr(loop, "_reinstall", reinstalled.append)
    for name, text in (("runner.py", "X = 1\n"), ("pyproject.toml", "[project]\n")):
        (repo / name).write_text(text)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", name)
        assert loop.update_live(repo)
    assert reinstalled == [live]


class _Machine:
    """The computer a reinstall sees (F429): a `live` to move, a home folder of its own, and a
    `uv` and a `systemctl` that only record what they are asked. Nothing real is run."""

    def __init__(self, repo: Path, tmp_path: Path, monkeypatch) -> None:
        self.repo, self.live = repo, tmp_path / "live"
        (repo / ".python-version").write_text("3.13\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "the Python the tests run on")
        git(repo, "worktree", "add", "-q", "--detach", str(self.live), "main")
        monkeypatch.setattr("runner.config.HOME", self.live)
        monkeypatch.setenv("HOME", str(tmp_path / "owner"))
        self.units = tmp_path / "owner" / ".config" / "systemd" / "user"
        self.missing: set[str] = set()
        self.answers: dict[str, Any] = {}  # by command: (code, out, err), or what it raises
        self.ran: list[list[str]] = []
        self.pins: list[Path] = []
        self.seen: list[str] = []  # the constraints file as the install read it
        monkeypatch.setattr(
            shutil, "which", lambda name, **kw: None if name in self.missing else f"/bin/{name}"
        )
        monkeypatch.setattr(loop, "run_bounded", self._run)

    def _run(self, args, cwd, timeout, env=None):
        self.ran.append(args)
        name = {"export": "export", "tool": "install", "--user": "restart"}[args[1]]
        answer = self.answers.get(name, (0, "", ""))
        if isinstance(answer, BaseException):
            raise answer
        if name == "export" and answer[0] == 0:
            self.pins.append(Path(args[args.index("-o") + 1]))
            self.pins[-1].write_text("uvicorn==0.54.0\n")
        if name == "install":
            self.seen.append(Path(args[args.index("--constraints") + 1]).read_text())
        return answer

    def installed(self) -> None:
        self.units.mkdir(parents=True)
        (self.units / "softfield-dashboard.service").write_text("")

    def merge(self, name: str = "uv.lock") -> bool:
        (self.repo / name).write_text(f"# {len(self.ran)}\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", name)
        return loop.update_live(self.repo)

    def commands(self) -> list[str]:
        return [" ".join(args[:3]) for args in self.ran]


RESTART = ["systemctl", "--user", "try-restart", "softfield-dashboard"]


@pytest.fixture
def machine(repo, tmp_path, monkeypatch) -> _Machine:
    return _Machine(repo, tmp_path, monkeypatch)


@pytest.mark.parametrize("changed", ["pyproject.toml", "uv.lock"])
def test_a_reinstall_takes_the_locks_versions_then_restarts_the_dashboard(machine, changed, capsys):
    machine.installed()
    assert machine.merge(changed)
    [pins] = machine.pins
    export = ["uv", "export", "--frozen", "--no-dev", "--no-emit-project", "--no-hashes"]
    install = ["uv", "tool", "install", "-e", str(machine.live), "--reinstall"]
    assert machine.ran == [
        [*export, "-o", str(pins)],
        [*install, "--python", "3.13", "--constraints", str(pins)],
        RESTART,
    ]
    assert machine.seen == ["uvicorn==0.54.0\n"]
    assert not pins.parent.exists() and not pins.is_relative_to(machine.live)
    assert git(machine.live, "status", "--porcelain") == ""
    assert "failed" not in capsys.readouterr().out


def test_a_dashboard_that_isnt_a_service_isnt_restarted(machine):
    assert machine.merge()
    assert machine.commands() == ["uv export --frozen", "uv tool install"]


def test_a_merge_that_leaves_the_dependencies_runs_nothing(machine):
    machine.installed()
    assert machine.merge("runner.py")
    assert machine.ran == []


def _one_failure_line(out: str, what: str, words: str) -> None:
    [line] = [line for line in out.splitlines() if line]
    assert re.match(rf"\[\d\d:\d\d:\d\d\] \[runner\] {what} failed: ", line)
    assert words in line


@pytest.mark.parametrize("failing", ["export", "install"])
@pytest.mark.parametrize(
    ("answer", "words"),
    [
        ((2, "", "error: no luck\n  Caused by: no network\n"), "no luck Caused by: no network"),
        ((1, "uv said this\n", ""), "uv said this"),
        ((None, "", ""), "took over"),
        (FileNotFoundError("no such file: 'uv'"), "no such file"),
    ],
)
def test_a_failed_export_or_reinstall_restarts_nothing(machine, capsys, failing, answer, words):
    machine.installed()
    machine.answers[failing] = answer
    assert machine.merge()
    ran = ["uv export --frozen", "uv tool install"]
    assert machine.commands() == ran[: 1 + (failing == "install")]
    assert all(not pins.parent.exists() for pins in machine.pins)
    _one_failure_line(capsys.readouterr().out, "softfield's reinstall", words)


def test_a_reinstall_without_uv_says_so(machine, capsys):
    machine.installed()
    machine.missing.add("uv")
    assert machine.merge()
    assert machine.ran == []
    _one_failure_line(capsys.readouterr().out, "softfield's reinstall", "uv isn't on PATH")


@pytest.mark.parametrize(
    ("answer", "words"),
    [
        ((1, "", "Failed to connect to bus\n"), "Failed to connect to bus"),
        ((None, "", ""), "took over"),
        (PermissionError("not allowed"), "not allowed"),
        (None, "systemctl isn't on PATH"),
    ],
)
def test_a_failed_restart_is_one_line_and_live_has_moved(machine, capsys, answer, words):
    machine.installed()
    if answer is None:
        machine.missing.add("systemctl")
    else:
        machine.answers["restart"] = answer
    assert machine.merge()
    assert machine.ran.count(RESTART) == (0 if answer is None else 1)
    _one_failure_line(capsys.readouterr().out, "the dashboard's restart", words)


def test_a_reinstall_that_doesnt_know_its_python_says_so(machine, capsys):
    machine.installed()
    (machine.repo / ".python-version").unlink()
    assert machine.merge()
    assert machine.ran == []
    _one_failure_line(capsys.readouterr().out, "softfield's reinstall", ".python-version")


def test_a_reinstall_without_a_temporary_folder_says_so(machine, monkeypatch, capsys):
    def full(**kw):
        raise OSError("No space left on device")

    machine.installed()
    monkeypatch.setattr("runner.loop.tempfile.TemporaryDirectory", full)
    assert machine.merge()
    assert machine.ran == []
    _one_failure_line(capsys.readouterr().out, "softfield's reinstall", "No space left on device")


def test_a_systemd_folder_that_cant_be_read_says_so(machine, monkeypatch, capsys):
    def refused():
        raise PermissionError("Permission denied")

    monkeypatch.setattr("runner.setup.unit_dir", refused)
    assert machine.merge()
    assert RESTART not in machine.ran
    _one_failure_line(capsys.readouterr().out, "the dashboard's restart", "Permission denied")


@pytest.mark.parametrize("skipped", ["export", "install", "restart"])
def test_a_skip_during_a_reinstall_is_not_a_failure(machine, skipped):
    machine.installed()
    machine.answers[skipped] = Skipped()
    with pytest.raises(Skipped):
        machine.merge()


def _projects(*names, paused=()):
    from types import SimpleNamespace

    return [
        SimpleNamespace(
            name=n,
            repo=Path(f"/r/{n}"),
            state=SimpleNamespace(owner_pause="x" if n in paused else None),
        )
        for n in names
    ]


def _turns(jobs, restart_on=None):
    """A fake turn: ``jobs`` maps (project, "lane" | "starred" | "queued" | "ticket") to
    whether it runs one. The lane pass (F235 D1) is recorded in ``turn.lanes``, the others in
    ``calls``."""
    calls: list[tuple[str, str]] = []
    lanes: list[tuple[str, str]] = []
    gaps: list[tuple[str, bool]] = []

    def turn(s, take_tickets=True, once=False, lane_only=False, fill_gap=True, starred_only=False):
        kind = "lane" if lane_only else "ticket" if take_tickets else "queued"
        kind = "starred" if starred_only else kind
        (lanes if lane_only else calls).append((s.name, kind))
        if kind == "ticket":
            gaps.append((s.name, fill_gap))
        return (s.name, kind) == restart_on, jobs.get((s.name, kind), False)

    turn.lanes = lanes  # type: ignore[attr-defined]
    turn.gaps = gaps  # type: ignore[attr-defined]
    return turn, calls


def test_every_projects_fast_lane_goes_before_any_queued_job():
    """F235 D1 (ADR 35 item 2): on 2026-11-09 seven planner replies ran before f139-03, in the
    fast lane, and took the 5-hour window. A lane ticket in the second project goes before a
    planner job in the first."""
    turn, calls = _turns({("coucou", "lane"): True, ("softfield", "queued"): True})
    assert loop.project_round(_projects("softfield", "coucou"), turn) == (False, True)
    assert turn.lanes == [("softfield", "lane"), ("coucou", "lane")]
    assert calls == []


def test_with_no_lane_job_the_round_runs_the_queued_jobs_then_a_ticket():
    turn, calls = _turns({("softfield", "ticket"): True})
    assert loop.project_round(_projects("softfield", "coucou"), turn) == (False, True)
    assert turn.lanes == [("softfield", "lane"), ("coucou", "lane")]
    assert calls == [
        ("softfield", "starred"),
        ("coucou", "starred"),
        ("softfield", "queued"),
        ("coucou", "queued"),
        ("softfield", "ticket"),
    ]


def test_a_pause_skips_the_lane_pass_and_the_planning_still_goes():
    """ADR 35 item 5: pausing is how the owner gets their replies first."""
    turn, calls = _turns({("softfield", "lane"): True, ("coucou", "queued"): True})
    paused = _projects("softfield", "coucou", paused=("coucou",))
    assert loop.project_round(paused, turn) == (False, True)
    assert turn.lanes == []
    assert calls == [("softfield", "queued"), ("coucou", "queued")]


def _lane_queue(repo: Path, monkeypatch, ran: list[str]) -> session.Session:
    """A planner reply queued beside `_lane_session`'s tickets; what runs is recorded in ``ran``."""
    s: session.Session
    s, _ = _lane_session(repo, monkeypatch)
    session.enqueue(s, dispatch.PLANNER, "general", "the owner's message")
    assert [row.kind for row in session.open_rows(s)] == [dispatch.PLANNER]
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))

    def run_queued(s, row, escalate):
        ran.append(row.kind)
        raise _Ran  # the row stays open: stop the queue here

    monkeypatch.setattr(loop, "run_queued", run_queued)
    return s


class _Ran(Exception):
    """A queued job was started."""


def test_the_lane_pass_runs_the_lane_ticket_not_the_queued_planner_reply(repo, monkeypatch):
    ran: list[str] = []
    s = _lane_queue(repo, monkeypatch, ran)
    assert loop.work_queue(s, reviews=True, wait=False, once=True, lane_only=True) is False
    assert ran == ["f20-01-dep"]  # what the lane's ticket waits for is in the lane
    session.close_session(s)


def test_the_lane_pass_with_no_lane_ticket_runs_nothing(repo, monkeypatch):
    ran: list[str] = []
    s = _lane_queue(repo, monkeypatch, ran)
    for path in (repo / ".softfield" / "tasks" / "ready").glob("f*-*.md"):
        if path.stem in {"f9-01-lane", "f20-01-dep"}:
            path.unlink()
    assert loop.work_queue(s, reviews=True, wait=False, once=True, lane_only=True) is False
    assert ran == []
    with pytest.raises(_Ran):  # the queued pass, after it, takes the reply
        loop.work_queue(s, reviews=True, wait=False, take_tickets=False)
    assert ran == ["planner"]
    session.close_session(s)


def test_the_queued_pass_runs_one_job_then_gives_the_lane_its_turn(repo, monkeypatch):
    """F235 D1, 2026-11-10: the queued pass ran eight old directions and the escalations they
    queued, one after another, from 02:29 to past 08:00, and f139-03 in the fast lane never
    got a turn. One queued job, then the round starts again with the lane."""
    ran: list[str] = []
    s = _lane_queue(repo, monkeypatch, ran)
    session.enqueue(s, dispatch.PLANNER, "f9", "a second reply")

    def run_queued(s, row, escalate):
        if ran:
            raise _Ran  # a second job in the same pass
        ran.append(row.subject)

    monkeypatch.setattr(loop, "run_queued", run_queued)
    assert loop.work_queue(s, reviews=True, wait=False, take_tickets=False) is False
    assert ran == ["general"]
    session.close_session(s)


def _ticket_queues(repo: Path, monkeypatch, ran: list[str], kind: str, subject: str | None):
    """`_lane_session`, its tickets merged by `_merge_any`; while the first one runs, a row of
    ``kind`` is queued (``subject`` None: about that ticket). Queued jobs are recorded in
    ``ran`` and stop the queue. F9's second ticket waits for the first, so the review isn't due
    and nothing in a fast lane goes ahead of the queued row."""
    _on_card(repo, "f9-01-first", 9)
    _on_card(repo, "f9-02-second", 9, deps="[f9-01-first]")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    s = session.open_session(_config(repo))
    merge = _merge_any(repo, ran)

    def run_task(s, task):
        record = merge(s, task)
        session.enqueue(s, kind, subject or task.id, "queued while the ticket ran")
        return record

    def run_queued(s, row, escalate):
        ran.append(f"{row.kind} {row.subject}")
        raise _Ran

    monkeypatch.setattr(loop, "run_task", run_task)
    monkeypatch.setattr(loop, "run_queued", run_queued)
    return s


def test_a_ticket_turn_hands_back_before_a_planner_reply_queued_meanwhile(repo, monkeypatch):
    """2026-11-18: travel-companion's turn ran developer ticket bug-03, then its planner
    replies M7, M8 and M9 one after another, while F122 waited in Softfield's fast lane. The
    ticket pass ends after its ticket; the reply goes back to the round."""
    ran: list[str] = []
    s = _ticket_queues(repo, monkeypatch, ran, dispatch.PLANNER, "general")
    assert loop.work_queue(s, reviews=True, wait=False, once=True) is False
    assert ran == ["f9-01-first"]
    assert [row.kind for row in session.open_rows(s)] == [dispatch.PLANNER]  # still waiting
    session.close_session(s)


def test_a_ticket_turn_still_runs_its_own_tickets_last_attempt(repo, monkeypatch):
    ran: list[str] = []
    s = _ticket_queues(repo, monkeypatch, ran, dispatch.LAST_ATTEMPT, None)
    with pytest.raises(_Ran):
        loop.work_queue(s, reviews=True, wait=False, once=True)
    assert ran == ["f9-01-first", "last-attempt f9-01-first"]
    session.close_session(s)


def test_a_review_due_after_a_ticket_turn_waits_for_the_round(repo, monkeypatch):
    """2026-11-18: F216's review ran inside Softfield's ticket turn, ahead of travel-companion's
    planner replies higher in the order. The turn ends; the queued pass takes the review."""
    _two_milestones(repo)
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))
    s = session.open_session(_config(repo))
    assert loop.work_queue(s, reviews=True, wait=False, once=True) is False
    assert ran == ["f9-02-last"]
    assert s.report.review is None
    assert loop.work_queue(s, reviews=True, wait=False, take_tickets=False) is False
    assert s.report.review == "f9"
    session.close_session(s)


def test_a_project_paused_by_you_runs_its_planning_and_requests_but_not_its_tickets(
    repo, fake_clock, monkeypatch
):
    """F124 D1, D4: with Softfield paused by the owner, its turns in the round run its planner
    reply and apply its requests, a resume among them; its tickets wait, and it says so as an
    idle project does. The other projects' turns are theirs (`project_round` is unchanged)."""
    _add_task(repo, "m1-01-thing")
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))

    def run_queued(s, row, escalate):
        ran.append(row.kind)
        metrics.finish_queued(s.db, row.id, session.now().isoformat())

    monkeypatch.setattr(loop, "run_queued", run_queued)
    s = session.open_session(_config(repo))
    since = THURSDAY - timedelta(minutes=30)
    _pause_project(repo, since.isoformat())
    session.enqueue(s, dispatch.PLANNER, "general", "the owner's message")
    assert loop.work_queue(s, reviews=True, wait=False, once=True, lane_only=True) is False
    assert loop.work_queue(s, reviews=True, wait=False, take_tickets=False) is False
    assert ran == ["planner"]
    assert loop.work_queue(s, reviews=True, wait=False, once=True) is False
    assert ran == ["planner"]  # the ticket waits
    assert s.activity == f"Idle: paused by you since {since.astimezone():%H:%M}"
    assert s.state.owner_pause is None  # the factory's pause is not taken
    _ask_from_the_dashboard(repo, "resume_project")
    assert loop.work_queue(s, reviews=True, wait=False, once=True) is False
    assert ran == ["planner", "m1-01-thing"]
    [resumed] = [r for r in _rows(repo, "owner_requests") if r["kind"] == "resume_project"]
    assert resumed["result"] == "resumed"
    session.close_session(s)


def test_dry_run_says_an_archived_projects_tickets_are_archived(repo, capsys):
    """F262 D3: the archive holds as the pause does, and says its own word."""
    _add_task(repo, "m1-01-thing")
    _pause_project(repo, metrics.ARCHIVED)
    out = _dry_run(repo, capsys)
    assert "   m1-01-thing: archived, place 1, developer ticket" in out
    assert "next: nothing" in out


def test_an_archived_project_runs_its_planning_and_requests_but_not_its_tickets(
    repo, fake_clock, monkeypatch
):
    """F262 D1, D3: archived, its turns run its planner job and apply its requests, an
    unarchive among them; its tickets wait, and its activity says "Idle: archived"."""
    _add_task(repo, "m1-01-thing")
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))

    def run_queued(s, row, escalate):
        ran.append(row.kind)
        metrics.finish_queued(s.db, row.id, session.now().isoformat())

    monkeypatch.setattr(loop, "run_queued", run_queued)
    s = session.open_session(_config(repo))
    _pause_project(repo, metrics.ARCHIVED)
    session.enqueue(s, dispatch.PLANNER, "general", "the owner's message")
    assert loop.work_queue(s, reviews=True, wait=False, take_tickets=False) is False
    assert ran == ["planner"]
    assert loop.work_queue(s, reviews=True, wait=False, once=True) is False
    assert ran == ["planner"]  # the ticket waits
    assert s.activity == "Idle: archived"
    _ask_from_the_dashboard(repo, "unarchive_project")
    assert loop.work_queue(s, reviews=True, wait=False, once=True) is False
    assert ran == ["planner", "m1-01-thing"]
    [done] = [r for r in _rows(repo, "owner_requests") if r["kind"] == "unarchive_project"]
    assert done["result"] == "unarchived: back in the list, last"
    session.close_session(s)


def test_every_projects_queued_jobs_go_before_any_ticket():
    """ADR 30 item 6: the owner's planning reply in the second project doesn't wait behind the
    first project's ticket."""
    turn, calls = _turns({("coucou", "queued"): True, ("softfield", "ticket"): True})
    assert loop.project_round(_projects("softfield", "coucou"), turn) == (False, True)
    assert calls[2:] == [("softfield", "queued"), ("coucou", "queued")]


def test_a_ticket_comes_from_the_first_project_that_can_run_one():
    """Strict order, falling through: the top project first; the next only when it has none."""
    turn, calls = _turns({("coucou", "ticket"): True})
    assert loop.project_round(_projects("softfield", "coucou", "ducks"), turn) == (False, True)
    assert calls[-2:] == [("softfield", "ticket"), ("coucou", "ticket")]
    turn, calls = _turns({("softfield", "ticket"): True, ("coucou", "ticket"): True})
    loop.project_round(_projects("softfield", "coucou"), turn)
    assert ("coucou", "ticket") not in calls


def test_no_projects_lead_ticket_fills_the_gap_before_another_projects_developer_ticket(
    monkeypatch,
):
    """F279 D5 (ADR 50 item 2): every project is asked for a ticket that fills no gap first;
    the gap-filling pass comes only when none ran."""
    monkeypatch.setattr(loop, "_pre_review_round", lambda sessions: False)  # F315 D1: its own
    turn, _ = _turns({("coucou", "ticket"): True})
    assert loop.project_round(_projects("softfield", "coucou"), turn) == (False, True)
    assert turn.gaps == [("softfield", False), ("coucou", False)]
    turn, _ = _turns({})
    assert loop.project_round(_projects("softfield", "coucou"), turn) == (False, False)
    assert turn.gaps == [
        ("softfield", False),
        ("coucou", False),
        ("softfield", True),
        ("coucou", True),
    ]


def test_a_pause_in_any_project_holds_every_ticket_but_not_the_planning():
    turn, calls = _turns({("softfield", "ticket"): True})
    assert loop.project_round(_projects("softfield", "coucou", paused=("coucou",)), turn) == (
        False,
        False,
    )
    assert all(kind == "queued" for _, kind in calls)


def test_a_runner_change_in_one_project_restarts_the_round():
    turn, calls = _turns({}, restart_on=("softfield", "queued"))
    assert loop.project_round(_projects("softfield", "coucou"), turn) == (True, False)
    assert calls[2:] == [("softfield", "queued")]


def _real_turn(s: session.Session, **kw: Any) -> tuple[bool, bool]:
    """`run_projects`' turn, without its sync and its review: (restart, a job ran)."""
    before = s.picks
    restart = loop.work_queue(s, reviews=True, wait=False, **kw)
    return restart, s.picks > before


def _pre_reviews(monkeypatch) -> list[str]:
    """`pre_review_pick` names m1 and `pre_review` records the milestones it was run for."""
    ran: list[str] = []

    def pre_review(s: session.Session, key: str) -> bool:
        ran.append(key)
        return True

    monkeypatch.setattr(review_job, "pre_review_pick", lambda *a: "m1")
    monkeypatch.setattr(review_job, "pre_review", pre_review)
    return ran


def test_the_round_runs_the_pre_review_when_nothing_else_can_start(repo, fake_clock, monkeypatch):
    """F315 D1: `softfield run` never reached the pre-review, which only `work_queue`'s standing
    form asked (2026-11-27: F300's review parked at Claude's week, and "Next:" on the queue page
    named Copilot's pre-review of F300 for three days). The round's last pass asks it."""
    pre = _pre_reviews(monkeypatch)
    s = session.open_session(_config(repo))
    assert loop.project_round([s], _real_turn) == (False, True)
    assert pre == ["m1"]
    session.close_session(s)


def test_the_round_runs_a_ticket_that_can_start_and_no_pre_review(repo, fake_clock, monkeypatch):
    _add_task(repo, "m1-01-thing")
    pre = _pre_reviews(monkeypatch)
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))
    s = session.open_session(_config(repo))
    assert loop.project_round([s], _real_turn) == (False, True)
    assert ran == ["m1-01-thing"]
    assert pre == []
    session.close_session(s)


def test_no_pre_review_while_the_owner_pauses(repo, fake_clock, monkeypatch):
    """The factory's pause, and the project's own (F124 D1): no pre-review starts."""
    pre = _pre_reviews(monkeypatch)
    s = session.open_session(_config(repo))
    s.state.owner_pause = THURSDAY.isoformat()
    assert loop.project_round([s], _real_turn) == (False, False)
    assert loop._pre_review_round([s]) is False
    s.state.owner_pause = None
    _pause_project(repo, THURSDAY.isoformat())
    assert loop.project_round([s], _real_turn) == (False, False)
    assert pre == []
    session.close_session(s)


def _cant_start_items(cfg: Config) -> list[str]:
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.find_project(conn, cfg.project_name)
        assert project is not None
        rows = metrics.open_owner_items(conn, project)
        return [r["text"] for r in rows if r["kind"] == metrics.CANT_START]
    finally:
        conn.close()


def _rounds_of_a_project_that_cant_start(
    repo: Path, monkeypatch, fix: Callable[[], object]
) -> tuple[Config, list[list[str]], list[list[str]]]:
    """Two rounds of `run_projects` over ``repo``'s project and another, ``fix`` run between
    them: the configured project's open items and the round's projects, after each."""
    from types import SimpleNamespace

    cfg = _config(repo)
    conn = metrics.open_db(cfg.metrics_db)
    try:
        metrics.upsert_project(conn, cfg.project_name, repo=str(repo))
    finally:
        conn.close()
    other = SimpleNamespace(repo=Path("/r/other"), project_name="other", metrics_db=cfg.metrics_db)
    real_open, real_close = session.open_session, session.close_session

    def open_session(c: Any) -> Any:
        if c is other:
            report = SimpleNamespace(started=session.now(), tasks=[], claude_runs=[])
            return SimpleNamespace(cfg=c, repo=c.repo, report=report)
        return real_open(c)

    items: list[list[str]] = []
    served: list[list[str]] = []

    def project_round(sessions: Any, turn: Any) -> tuple[bool, bool]:
        served.append([s.cfg.project_name for s in sessions])
        items.append(_cant_start_items(cfg))
        return False, False

    def idle_wait() -> None:
        if len(served) > 1:
            raise KeyboardInterrupt
        fix()

    def close_session(s: Any) -> None:
        if isinstance(s, session.Session):
            real_close(s)

    monkeypatch.setattr(loop, "open_session", open_session)
    monkeypatch.setattr(loop, "close_session", close_session)
    monkeypatch.setattr(loop, "project_round", project_round)
    monkeypatch.setattr(loop, "store_plan", lambda cfgs, at: None)
    monkeypatch.setattr(loop, "_idle_wait", idle_wait)
    configs: list[Any] = [cfg, other]
    assert loop.run_projects(lambda: configs, lambda cfg, key, served: False) is False
    return cfg, items, served


def test_a_project_with_uncommitted_files_is_on_the_desk_until_it_opens(repo, monkeypatch, capsys):
    """F236 D7: one item names the files while the others go on; it goes when the session opens."""
    stray = repo / "idée.txt"  # an accent reads as the owner wrote it, not as git's \303\251
    stray.write_text("x\n")
    cfg, items, served = _rounds_of_a_project_that_cant_start(repo, monkeypatch, stray.unlink)
    name = cfg.project_name
    assert items[0] == [
        f"The runner can't start {name}: these changes aren't committed: idée.txt."
        " It tries again every round."
    ]
    assert served == [["other"], [name, "other"]]
    assert items[1] == [] and _cant_start_items(cfg) == []
    out = capsys.readouterr().out
    assert out.count(f"{name}: start the runner on a clean main branch") == 1


def test_a_project_on_another_branch_gets_an_item_naming_it(repo, monkeypatch):
    git(repo, "checkout", "-q", "-b", "side")
    cfg, items, served = _rounds_of_a_project_that_cant_start(
        repo, monkeypatch, lambda: git(repo, "checkout", "-q", "main")
    )
    assert items[0] == [
        f"The runner can't start {cfg.project_name}: it isn't on its main branch (side)."
        " It tries again every round."
    ]
    assert served[1] == [cfg.project_name, "other"] and items[1] == []


def test_the_uncommitted_files_item_lists_at_most_ten(repo, monkeypatch):
    for n in range(12):
        (repo / f"stray-{n:02}.txt").write_text("x\n")
    _, items, _ = _rounds_of_a_project_that_cant_start(repo, monkeypatch, lambda: None)
    (text,) = items[1]
    assert "stray-09.txt and 2 more. It tries again every round." in text
    assert "stray-10.txt" not in text


def test_run_projects_skips_a_project_off_main_once_reviews_and_closes_every_session(
    monkeypatch, capsys
):
    """`softfield run`'s rounds: a project that can't open a session is said once and tried
    again each round; a due review closes its session first; Ctrl-C closes the others."""
    from types import SimpleNamespace

    cfgs = [SimpleNamespace(repo=Path(f"/r/{n}"), project_name=n) for n in ("softfield", "coucou")]
    opened, closed, reviewed = [], [], []

    def open_session(cfg):
        if cfg.project_name == "coucou":
            raise session.RunnerError("start the runner on a clean main branch")
        report = SimpleNamespace(review=None, started=session.now(), tasks=[], claude_runs=[])
        s = SimpleNamespace(
            cfg=cfg, repo=cfg.repo, picks=0, report=report, state=SimpleNamespace(owner_pause=None)
        )
        opened.append(s)
        return s

    def work_queue(s, **kw):
        if len(opened) == 1 and not kw.get("take_tickets", True):
            s.report.review = "f9"  # the first session finds F9's review due
        return False

    polls = iter([None, KeyboardInterrupt])

    def idle_wait():
        if (step := next(polls)) is not None:
            raise step()

    monkeypatch.setattr(loop, "open_session", open_session)
    monkeypatch.setattr(loop, "work_queue", work_queue)
    monkeypatch.setattr(loop, "_pre_review_round", lambda sessions: False)  # F315 D1
    monkeypatch.setattr(session, "_main_head", lambda s: None)
    monkeypatch.setattr(loop, "close_session", lambda s: closed.append(s))
    monkeypatch.setattr(loop, "_idle_wait", idle_wait)

    def review(cfg, key, served):
        reviewed.append((cfg.project_name, key))
        return False

    configs = lambda: cfgs  # noqa: E731
    assert loop.run_projects(configs, review) is False  # type: ignore[arg-type]
    assert reviewed == [("softfield", "f9")]
    assert closed == opened and len(opened) == 2  # reviewed, then reopened and closed at the end
    assert capsys.readouterr().out.count("coucou: start the runner on a clean main branch") == 1


def test_after_a_review_hands_its_fix_over_the_owners_order_holds(monkeypatch):
    """F191 D7, 2026-11-10: coaster-ranker, first in the owner's order, kept its requests from
    14:31 while F9's review in Softfield ran its own fixes and Softfield's planner jobs. Now the
    review returns after its round, and the next rounds are `project_round`'s: the first
    project's queued job, then the reviewed project's, then its fix."""
    from types import SimpleNamespace

    names = ("coaster", "softfield")
    cfgs = [SimpleNamespace(repo=Path(f"/r/{n}"), project_name=n) for n in names]
    # what each project has to run, by pass; the review is found in Softfield's first queued pass
    jobs = {"coaster": {"queued": 1}, "softfield": {"queued": 1, "ticket": 1}}
    ran: list[str] = []
    found: list[bool] = []

    def open_session(cfg):
        report = SimpleNamespace(review=None, started=session.now(), tasks=[], claude_runs=[])
        return SimpleNamespace(
            cfg=cfg, repo=cfg.repo, picks=0, report=report, state=SimpleNamespace(owner_pause=None)
        )

    def work_queue(s, **kw):
        name = s.cfg.project_name
        kind = (
            "lane"
            if kw.get("lane_only")
            else "ticket"
            if kw.get("take_tickets", True)
            else "queued"
        )
        if name == "softfield" and kind == "queued" and not found:
            found.append(True)
            s.report.review = "f9"
            return False
        if ran and jobs[name].get(kind):  # the review goes first: it was queued before them
            jobs[name][kind] -= 1
            ran.append(f"{name} {kind}")
            s.picks += 1
        return False

    def review(cfg, key, served):
        ran.append(f"{cfg.project_name} review {key}: parked, its fix handed over")
        return False

    polls = iter([KeyboardInterrupt])

    def idle_wait():
        raise next(polls)()

    monkeypatch.setattr(loop, "open_session", open_session)
    monkeypatch.setattr(loop, "work_queue", work_queue)
    monkeypatch.setattr(loop, "_pre_review_round", lambda sessions: False)  # F315 D1
    monkeypatch.setattr(session, "_main_head", lambda s: None)
    monkeypatch.setattr(loop, "close_session", lambda s: None)
    monkeypatch.setattr(loop, "_idle_wait", idle_wait)
    assert loop.run_projects(lambda: cfgs, review) is False  # type: ignore[arg-type,return-value]
    assert ran == [
        "softfield review f9: parked, its fix handed over",
        "coaster queued",
        "softfield queued",
        "softfield ticket",
    ]


def test_a_review_that_changes_the_runner_closes_every_session_before_the_restart(monkeypatch):
    """2026-10-15: Softfield's review changed runner/ and the command exec'd from inside it;
    Coucou's run stayed live, and the new process refused to start beside it. The review
    now asks for the restart and `run_projects` returns, closing the other sessions first."""
    from types import SimpleNamespace

    cfgs = [SimpleNamespace(repo=Path(f"/r/{n}"), project_name=n) for n in ("softfield", "coucou")]
    closed = []

    def open_session(cfg):
        report = SimpleNamespace(review=None, started=session.now(), tasks=[], claude_runs=[])
        return SimpleNamespace(
            cfg=cfg, repo=cfg.repo, picks=0, report=report, state=SimpleNamespace(owner_pause=None)
        )

    def work_queue(s, **kw):
        if s.cfg.project_name == "softfield":
            s.report.review = "f95"
        return False

    monkeypatch.setattr(loop, "open_session", open_session)
    monkeypatch.setattr(loop, "work_queue", work_queue)
    monkeypatch.setattr(loop, "_pre_review_round", lambda sessions: False)  # F315 D1
    monkeypatch.setattr(session, "_main_head", lambda s: None)
    monkeypatch.setattr(loop, "close_session", lambda s: closed.append(s.cfg.project_name))
    assert loop.run_projects(lambda: cfgs, lambda cfg, key, served: True) is True  # type: ignore[arg-type,return-value]
    assert sorted(closed) == ["coucou", "softfield"]


def test_live_knows_the_softfield_repo_it_follows(repo, tmp_path, monkeypatch):
    """`softfield update` (ADR 30 item 5): the repo live follows, where runs merge."""
    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    assert loop.softfield_repo() == repo
    monkeypatch.setattr("runner.config.HOME", repo)
    assert loop.softfield_repo() is None  # run from the work tree itself
    monkeypatch.setattr("runner.config.HOME", tmp_path / "not-a-repo")
    assert loop.softfield_repo() is None


def test_a_ctrl_c_mid_job_leaves_that_project_as_one_projects_run_would(monkeypatch):
    """The owner's Ctrl-C while a job runs (owner, 2026-10-14): that project's session isn't
    closed (no report committed on the job's branch; the next start recovers the job), the
    others are, and the Ctrl-C ends the command as before."""
    from types import SimpleNamespace

    cfgs = [SimpleNamespace(repo=Path(f"/r/{n}"), project_name=n) for n in ("softfield", "coucou")]
    closed = []

    def open_session(cfg):
        report = SimpleNamespace(review=None, started=session.now(), tasks=[], claude_runs=[])
        return SimpleNamespace(
            cfg=cfg, repo=cfg.repo, picks=0, report=report, state=SimpleNamespace(owner_pause=None)
        )

    def work_queue(s, **kw):
        if s.cfg.project_name == "coucou" and kw.get("take_tickets", True):
            raise KeyboardInterrupt  # mid-ticket in Coucou
        return False

    monkeypatch.setattr(loop, "open_session", open_session)
    monkeypatch.setattr(loop, "work_queue", work_queue)
    monkeypatch.setattr(loop, "_pre_review_round", lambda sessions: False)  # F315 D1
    monkeypatch.setattr(session, "_main_head", lambda s: None)
    monkeypatch.setattr(loop, "close_session", lambda s: closed.append(s.cfg.project_name))
    with pytest.raises(KeyboardInterrupt):
        loop.run_projects(lambda: cfgs, lambda cfg, key, served: False)  # type: ignore[arg-type,return-value]
    assert closed == ["softfield"]


def test_a_card_committed_outside_the_run_reaches_the_board_at_the_next_round(monkeypatch):
    """`softfield init`'s setup session commits the first card after the runner opened the new
    project's session: the round sees main move and reads the cards again (owner, 2026-10-14)."""
    from types import SimpleNamespace

    cfg = SimpleNamespace(repo=Path("/r/ducks"), project_name="ducks")
    calls: list[str] = []
    synced = []
    report = SimpleNamespace(review=None, started=session.now(), tasks=[], claude_runs=[])
    s = SimpleNamespace(
        cfg=cfg, repo=cfg.repo, picks=0, report=report, state=SimpleNamespace(owner_pause=None)
    )
    polls = iter([None, None, KeyboardInterrupt])

    def idle_wait():
        if (step := next(polls)) is not None:
            raise step()

    monkeypatch.setattr(loop, "open_session", lambda cfg: s)
    monkeypatch.setattr(loop, "work_queue", lambda s, **kw: False)
    monkeypatch.setattr(loop, "_pre_review_round", lambda sessions: False)  # F315 D1
    monkeypatch.setattr(loop, "close_session", lambda s: None)
    monkeypatch.setattr(loop, "_idle_wait", idle_wait)

    def main_head(s):  # main moves from a to b after the first round (its two turns)
        calls.append("x")
        return "a" if len(calls) <= 2 else "b"

    monkeypatch.setattr(session, "_main_head", main_head)
    monkeypatch.setattr(loop, "sync_cards", lambda s: synced.append("cards"))
    monkeypatch.setattr(loop, "sync_tickets", lambda s: synced.append("tickets"))
    loop.run_projects(lambda: [cfg], lambda cfg, key, served: False)  # type: ignore[list-item]
    assert synced == ["tickets", "cards"]  # once, when main moved from a to b


def test_a_softfield_merge_moves_live_and_restarts_when_its_job_ends(repo, tmp_path, monkeypatch):
    """The owner, 2026-10-14: the factory updates at the end of its own work, not at the
    start of the next one; `work_queue` asks `_new_code` as each job ends."""
    from types import SimpleNamespace

    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    monkeypatch.setattr(session, "set_activity", lambda s, what: None)
    s = SimpleNamespace(repo=repo, report=SimpleNamespace(notes=[]))
    code = loop._runner_code(repo)
    assert not loop._new_code(s, code)  # type: ignore[arg-type]
    (repo / "runner").mkdir()
    (repo / "runner" / "x.py").write_text("X = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the job's merge")
    assert loop._new_code(s, code)  # type: ignore[arg-type]
    assert git(live, "rev-parse", "HEAD") == git(repo, "rev-parse", "main")
    assert s.report.notes == [loop.RESTART_NOTE]


def test_the_code_a_process_runs_on_is_fingerprinted_once(repo, tmp_path, monkeypatch):
    """2026-10-14: `run_projects` calls `work_queue` again each round; fingerprinting at each
    call compared live's new code with itself, and the runner ran an hour on the old one."""
    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    started = loop.code_at_start(repo)
    (repo / "runner").mkdir()
    (repo / "runner" / "x.py").write_text("X = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "merged between two turns")
    assert loop.update_live(repo)  # another turn moved live
    assert loop.code_at_start(repo) == started  # the next turn still knows the old code
    assert loop._runner_code(repo) != started  # so it restarts


def test_end_to_end_tests_run_only_where_the_project_names_them(tmp_path, monkeypatch):
    """2026-10-15: every review outside Coucou stopped on "end-to-end tests fail" (no
    tests/e2e, and no --browser in their pytest). `[checks] e2e` names them; none skips."""
    ran: list[list[str]] = []

    def bounded(cmd, cwd, timeout):
        ran.append(cmd)
        return 0, "1 passed", ""

    monkeypatch.setattr(gates, "run_bounded", bounded)
    assert gates.run_e2e(tmp_path, 60) == GateResult("e2e", True, gates.NO_E2E)
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield/project.toml").write_text('[checks]\ne2e = ["tests/e2e"]\n')
    assert gates.run_e2e(tmp_path, 60).ok
    assert ran == [
        [
            *[
                "uv",
                "run",
                "pytest",
                "-q",
                "-m",
                "e2e",
                "--browser",
                "chromium",
                "--browser",
                "webkit",
                "tests/e2e",
            ]
        ]
    ]


@pytest.mark.parametrize("code", [0, 1, None])
def test_end_to_end_tests_run_the_projects_command_and_name_it(tmp_path, monkeypatch, code):
    """F373 D1, D4: the project's argv with its folders after it, no shell in between, and the
    output's first line is that command, passed, failed or timed out."""
    ran: list[list[str]] = []

    def bounded(cmd, cwd, timeout):
        ran.append(cmd)
        return code, "x" * 5000, ""

    monkeypatch.setattr(gates, "run_bounded", bounded)
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield/project.toml").write_text(
        '[checks]\ne2e = ["tests/e2e", "web/e2e"]\ne2e_command = ["run-e2e", "; rm -rf x"]\n'
    )
    result = gates.run_e2e(tmp_path, 60)
    assert ran == [["run-e2e", "; rm -rf x", "tests/e2e", "web/e2e"]]
    assert result.ok == (code == 0)
    first, rest = result.output.split("\n", 1)
    assert first == "run-e2e '; rm -rf x' tests/e2e web/e2e"
    assert rest.startswith("timed out after 60s\n") == (code is None)
    assert rest.endswith("x" * 4000)


def _signed_off_project(repo: Path, tmp_path: Path, monkeypatch) -> Path:
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "signed off")
    git(repo, "tag", "f1-done")
    monkeypatch.setattr("runner.config.machine_ntfy", lambda: None)
    return bare


def _open_items(s) -> list[str]:
    conn = metrics.open_db(s.cfg.metrics_db)
    try:
        project = metrics.find_project(conn, s.cfg.project_name)
        assert project is not None
        return [r["text"] for r in metrics.open_owner_items(conn, project) if r["kind"] == "push"]
    finally:
        conn.close()


def test_a_pick_pushes_what_is_signed_off_and_doesnt_ask_again(repo, tmp_path, monkeypatch):
    """ADR 42: the runner pushes, and no tag changed means no call to the remote."""
    _signed_off_project(repo, tmp_path, monkeypatch)
    s = session.open_session(_config(repo))
    loop.check_push(s)
    assert git(repo, "ls-remote", "--tags", "origin").strip().endswith("refs/tags/f1-done")
    monkeypatch.setattr(
        "runner.push.push_signed_off", lambda *a, **k: pytest.fail("asked the remote again")
    )
    loop.check_push(s)
    assert _open_items(s) == []


def test_the_activity_says_pushing_only_while_a_push_runs(repo, tmp_path, monkeypatch):
    """f203-03: a long push doesn't look like "picking the next ticket"; a pick with no new tag
    never says it."""
    from runner import push

    _signed_off_project(repo, tmp_path, monkeypatch)
    s = session.open_session(_config(repo))
    s.activity = "picking the next ticket"
    seen: list[str | None] = []
    real = push.push_signed_off

    def spy(*a, **k):
        seen.append(s.activity)
        return real(*a, **k)

    monkeypatch.setattr("runner.push.push_signed_off", spy)
    loop.check_push(s)
    assert seen == ["pushing to GitHub"]
    assert s.activity == "picking the next ticket"
    activities: list[str] = []
    monkeypatch.setattr(
        session, "set_activity", lambda sess, activity, *a: activities.append(activity)
    )
    loop.check_push(s)
    assert activities == []


def test_a_held_push_is_a_desk_item_and_goes_when_it_clears(repo, tmp_path, monkeypatch):
    """ADR 42 items 6 and 7: the desk names the file, never the value; work goes on."""
    _signed_off_project(repo, tmp_path, monkeypatch)
    key = "sk-ant-" + "abcdefghij0123456789"
    (repo / "config.py").write_text(f'KEY = "{key}"\n')
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a key")
    git(repo, "tag", "-f", "f1-done")
    s = session.open_session(_config(repo))
    loop.check_push(s)
    [text] = _open_items(s)
    assert "config.py:1" in text and key not in text
    assert "f1-done" not in git(repo, "ls-remote", "--tags", "origin")
    monkeypatch.setattr(
        "runner.push.secret_problems", lambda diff, topic: []
    )  # the owner dealt with it
    loop.check_push(s)
    assert _open_items(s) == []
    assert "f1-done" in git(repo, "ls-remote", "--tags", "origin")


def test_a_project_with_no_origin_pushes_nothing(repo, monkeypatch):
    monkeypatch.setattr("runner.push.push_signed_off", lambda *a, **k: pytest.fail("pushed"))
    loop.check_push(session.open_session(_config(repo)))


# --- The factory's plan (F279 D1–D4) --------------------------------------------------------


def _second_project(repo: Path, tmp_path_factory) -> Config:
    """A second project, a copy of ``repo`` as it stands, sharing its metrics database."""
    other = tmp_path_factory.mktemp("projects") / "second"
    shutil.copytree(repo, other)
    return replace(_config(other), metrics_db=_config(repo).metrics_db)


def _queue_job(cfg: Config, kind: str, subject: str, reason: str) -> None:
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, cfg.project_name, repo=str(cfg.repo))
        metrics.queue_job(conn, project, kind, subject, reason, session.now().isoformat())
    finally:
        conn.close()


def _two_projects(repo: Path, tmp_path_factory) -> tuple[Config, Config]:
    """The first project has a developer ticket that can go; the second a queued checkpoint."""
    second = _second_project(repo, tmp_path_factory)
    _add_task(repo, "m1-01-thing")
    _queue_job(second, "checkpoint", "m1", "after m1-01 merged")
    return _config(repo), second


def test_the_factorys_plan_lists_every_projects_jobs_before_any_ticket(repo, tmp_path_factory):
    """F279 D3: the second project's checkpoint goes before the first project's ticket."""
    first, second = _two_projects(repo, tmp_path_factory)
    plan = loop.factory_plan([first, second], session.now())
    assert [(ln.project, ln.kind, ln.subject, ln.group, ln.who) for ln in plan.lines] == [
        (second.project_name, "checkpoint", "m1", "jobs", None),
        (first.project_name, "ticket", "m1-01-thing", "go", "developer"),
    ]
    assert plan.lines[0].waits is None  # Claude is free: the checkpoint goes (bug-21)
    assert (plan.picked, plan.next_up) == (0, "checkpoint m1")
    assert plan.sentence == "Your board's order, the lead and developers alike"
    assert plan.facts[-1] == f"Next: checkpoint m1 ({second.project_name})"
    ticket = plan.lines[1]
    assert (ticket.title, ticket.card, ticket.preflight) == ("Make the thing work.", "m1", ())


CONVERSATIONS = "your conversations go before every ticket; only the fast lane goes first"
OWN_WORK = "a ticket's own work goes before the tickets"
BEFORE_TICKETS = "queued jobs go before the tickets"


def test_a_queued_jobs_line_says_the_rule_that_puts_it_there(repo, capsys):
    """F386 D1: the title is the row's reason, the reason the dispatch order's rule; the dry
    run keeps printing the row's reason."""
    cfg = _config(repo)
    rules = {
        "planner": CONVERSATIONS,
        "setup": CONVERSATIONS,
        "escalation": OWN_WORK,
        "last-attempt": OWN_WORK,
        "checkpoint": BEFORE_TICKETS,
        "report": BEFORE_TICKETS,
        "review": BEFORE_TICKETS,
        "mystery": "why mystery",
    }
    for kind in rules:
        _queue_job(cfg, kind, f"f1-{kind}", f"why {kind}")
    plan = loop.factory_plan([cfg], session.now())
    assert {ln.kind: (ln.title, ln.reason) for ln in plan.lines} == {
        kind: (f"why {kind}", rule) for kind, rule in rules.items()
    }
    loop.print_plan(plan)
    assert "why planner" in capsys.readouterr().out


def test_a_queued_job_in_the_fast_lane_says_so_first(repo):
    """F386 D1: as a lane ticket's reason does."""
    _fast_lane(repo, "f9", 1)
    ticket = write_task(repo / ".softfield" / "tasks" / "escalated", "f9-01-lane")
    ticket.write_text(ticket.read_text().replace("milestone: 1\n", "milestone: f9\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "escalated")
    cfg = _config(repo)
    _queue_job(cfg, "escalation", "f9-01-lane", "f9-01-lane failed")
    [line] = loop.factory_plan([cfg], session.now()).lines
    assert line.group == dispatch.LANE
    assert (line.title, line.reason) == ("f9-01-lane failed", f"fast lane, {OWN_WORK}")


def test_a_tickets_preflight_problems_are_in_its_line(repo):
    _add_task(repo, "m1-01-thing")
    task = repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
    task.write_text(
        task.read_text().replace("`coucou/thing.py`\n\n### Steps", "`render.js`\n\n### Steps")
    )
    git(repo, "commit", "-qam", "bare name")
    [line] = loop.factory_plan([_config(repo)], session.now()).lines
    assert line.preflight == ("referenced path does not exist: render.js",)


def test_over_pace_the_plan_says_so_with_the_weeks_reading_and_the_developers_runway(
    repo, fake_clock
):
    """F279 D4: the runner's words for what drives the order; the owner's pause comes first."""
    _week_read(repo, 0.65, LINE_33)
    _lead_and_developer(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    cfg = _config(repo)
    plan = loop.factory_plan([cfg], THURSDAY)
    assert plan.sentence == "Over pace: developers first, the lead when nothing else can"
    week = r"Claude's week 65% used, today's pace \d+%; resets \w+ \d+ \w+ \d\d:\d\d"
    assert re.fullmatch(week, plan.facts[0])
    assert plan.facts[1] == "1 developer ticket can go now"
    by_id = {line.subject: line for line in plan.lines}
    assert by_id["f2-01-thing"].group == by_id["f1-01-lead"].group == "go"
    assert plan.picked is not None and plan.lines[plan.picked].subject == "f2-01-thing"
    save_state(State(owner_pause=THURSDAY.isoformat()), cfg.runs_dir / "state.json")
    paused = loop.factory_plan([cfg], THURSDAY)
    assert paused.sentence.startswith("Paused by you since ")
    assert (paused.picked, paused.next_up) == (None, "nothing")


def _two_projects_with(
    repo: Path, tmp_path_factory, first: str, second: str, used: float
) -> tuple[Config, Config]:
    """The first project has ``first`` ("lead" or "developer") ticket f1-01, the second
    ``second``'s f2-01; Claude's week is ``used``."""
    other = _second_project(repo, tmp_path_factory)
    _week_read(repo, used, LINE_33)
    for cfg, task_id, who in ((_config(repo), "f1-01-a", first), (other, "f2-01-b", second)):
        _on_card(cfg.repo, task_id, 1, agent="lead" if who == "lead" else "")
        git(cfg.repo, "add", "-A")
        git(cfg.repo, "commit", "-q", "-m", "cards")
    return _config(repo), other


def _order(plan) -> list[str]:
    return [ln.subject for ln in plan.lines if ln.kind == "ticket" and ln.group == "go"]


def test_over_pace_the_plan_puts_another_projects_developer_ticket_before_the_lead_one(
    repo, tmp_path_factory, fake_clock
):
    """F279 D5: the first project's lead ticket fills the gap after the second's developer
    ticket, and the plan lists them in the order they run."""
    first, second = _two_projects_with(repo, tmp_path_factory, "lead", "developer", 0.65)
    plan = loop.factory_plan([first, second], THURSDAY)
    assert _order(plan) == ["f2-01-b", "f1-01-a"]
    assert plan.picked == 0 and plan.lines[0].subject == "f2-01-b"


def test_over_pace_a_projects_own_lead_tickets_list_after_every_developer_ticket(
    repo, tmp_path_factory, fake_clock
):
    """F279 D5, review: the first project's lead ticket sits above its own developer ticket on
    the board, yet over the pace both projects' developer tickets are listed before it, as
    `project_round`'s two passes run them."""
    first, second = _two_projects_with(repo, tmp_path_factory, "lead", "developer", 0.65)
    _on_card(first.repo, "f3-01-c", 2)
    git(first.repo, "add", "-A")
    git(first.repo, "commit", "-q", "-m", "a developer ticket")
    plan = loop.factory_plan([first, second], THURSDAY)
    assert _order(plan) == ["f3-01-c", "f2-01-b", "f1-01-a"]
    assert plan.picked == 0 and plan.lines[0].subject == "f3-01-c"


def test_over_pace_with_no_developer_ticket_anywhere_the_first_lead_ticket_goes(
    repo, tmp_path_factory, fake_clock
):
    first, second = _two_projects_with(repo, tmp_path_factory, "lead", "lead", 0.65)
    plan = loop.factory_plan([first, second], THURSDAY)
    assert _order(plan)[0] == "f1-01-a"
    assert plan.picked is not None and plan.lines[plan.picked].subject == "f1-01-a"


def test_under_pace_the_first_projects_lead_ticket_goes_first(repo, tmp_path_factory, fake_clock):
    first, second = _two_projects_with(repo, tmp_path_factory, "lead", "developer", 0.20)
    plan = loop.factory_plan([first, second], THURSDAY)
    assert _order(plan) == ["f1-01-a", "f2-01-b"]
    assert plan.picked == 0 and plan.lines[0].subject == "f1-01-a"


def test_the_developers_runway_is_the_median_tickets_minutes():
    assert loop._runway(2, [10.0, 17.5, 25.0]) == "2 developer tickets can go now, about 35 min"
    assert loop._runway(1, []) == "1 developer ticket can go now"
    assert loop._runway(0, [10.0]) == "No developer ticket can go now"


def test_at_claudes_limit_the_plan_says_until_when_and_a_checkpoint_would_park_or_stand_in(
    repo, fake_clock
):
    """F279 D4, bug-21: the run picks a queued job with no windows and it parks itself or goes
    to a stand-in as it starts; the plan says so, not "waits"."""
    _week_read(repo, 1.0, LINE_33)
    _lead_and_developer(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    cfg = _config(repo)
    _queue_job(cfg, "checkpoint", "f1", "after f1-01 merged")
    plan = loop.factory_plan([cfg], THURSDAY)
    until = dispatch._when(LINE_33, THURSDAY)
    assert plan.sentence == f"Claude at its limit until {until}: developers only"
    [checkpoint] = [line for line in plan.lines if line.kind == "checkpoint"]
    assert checkpoint.waits == f"waits for Claude's reset, {until}"
    assert checkpoint.group == "waits"
    assert plan.picked is not None and plan.lines[plan.picked].subject == "f2-01-thing"


def test_past_the_five_hour_mark_the_jobs_still_go_and_the_plan_names_that_window(repo, fake_clock):
    """F279 D10, D11, ADR 50 items 3 and 4: only the real limit holds Claude's jobs; the
    sentence and the first fact name the window that sets the order."""
    _week_read(repo, 0.20, LINE_33, five_hour=0.79)
    _lead_and_developer(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    cfg = _config(repo)
    _queue_job(cfg, "checkpoint", "f1", "after f1-01 merged")
    _queue_job(cfg, "planner", "f1", "your message on F1")
    plan = loop.factory_plan([cfg], THURSDAY)
    jobs = [line for line in plan.lines if line.kind != "ticket"]
    assert len(jobs) == 2
    assert [(line.waits, line.group) for line in jobs] == [(None, "jobs")] * 2
    assert plan.picked is not None and plan.lines[plan.picked] == jobs[0]
    assert (
        plan.sentence
        == "Past Claude's 5-hour mark: developers first, the lead when nothing else can"
    )
    reading = r"Claude's 5-hour window 79% used, past its 75% mark; resets \w+ \d+ \w+ \d\d:\d\d"
    assert re.fullmatch(reading, plan.facts[0])


def test_under_the_five_hour_mark_the_week_over_its_pace_reads_as_before(repo, fake_clock):
    _week_read(repo, 0.65, LINE_33, five_hour=0.40)
    _lead_and_developer(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    plan = loop.factory_plan([_config(repo)], THURSDAY)
    assert plan.sentence == "Over pace: developers first, the lead when nothing else can"
    assert plan.facts[0].startswith("Claude's week 65% used")


# --- A starred reply goes before every project's other replies (F414 D1, D2) ------------------

STARRED = "starred: goes before your other replies; only the fast lane goes first"


def _star(cfg: Config, thread: str) -> None:
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, cfg.project_name, repo=str(cfg.repo))
        at = session.now().isoformat()
        metrics.set_thread_starred(
            conn, metrics.planner_thread(conn, project, thread, at)["id"], at
        )
    finally:
        conn.close()


def _replies(monkeypatch, *cfgs: Config) -> tuple[list[session.Session], list[tuple[str, str]]]:
    """A session per project, and the replies run: (project, subject), each job then done."""
    ran: list[tuple[str, str]] = []

    def run_queued(s, row, escalate):
        ran.append((s.cfg.project_name, row.subject))
        metrics.finish_queued(s.db, row.id, session.now().isoformat())

    monkeypatch.setattr(loop, "run_queued", run_queued)
    return [session.open_session(cfg) for cfg in cfgs], ran


def _rounds(sessions: list[session.Session]) -> None:
    """`project_round` with real turns until a round runs nothing."""
    for _ in range(6):
        if loop.project_round(sessions, _real_turn) == (False, False):
            break
    for s in sessions:
        session.close_session(s)


def test_a_starred_reply_goes_before_an_earlier_projects_unstarred_one(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    _queue_job(second, "planner", "f8#2", "your message on F8")
    _star(second, "f8")
    sessions, ran = _replies(monkeypatch, first, second)
    _rounds(sessions)
    assert ran == [(second.project_name, "f8#2"), (first.project_name, "f7#1")]


def test_fast_lane_work_goes_before_a_starred_reply(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    second = _second_project(repo, tmp_path_factory)
    _on_card(repo, "f9-01-lane", 9)
    _fast_lane(repo, "f9", 9)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    _queue_job(second, "planner", "f8#2", "your message on F8")
    _star(second, "f8")
    sessions, ran = _replies(monkeypatch, _config(repo), second)
    merge = _merge_any(repo, [])

    def run_task(s, task):
        ran.append((s.cfg.project_name, task.id))
        return merge(s, task)

    monkeypatch.setattr(loop, "run_task", run_task)
    _rounds(sessions)
    assert ran[:2] == [(repo.name, "f9-01-lane"), (second.project_name, "f8#2")]


def test_starred_replies_in_two_projects_go_in_the_owners_order(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(second, "planner", "f8#2", "your message on F8")
    fake_clock[0] += timedelta(minutes=1)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    _star(second, "f8")
    _star(first, "f7")
    sessions, ran = _replies(monkeypatch, first, second)
    _rounds(sessions)
    assert ran == [(first.project_name, "f7#1"), (second.project_name, "f8#2")]


def test_a_starred_reply_that_waits_holds_nothing(repo, tmp_path_factory, fake_clock, monkeypatch):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    _queue_job(second, "planner", "f8#2", "your message on F8")
    _star(second, "f8")
    sessions, ran = _replies(monkeypatch, first, second)
    conn = metrics.open_db(second.metrics_db)  # after the start, which retries parked rows
    try:
        later = (session.now() + timedelta(hours=1)).isoformat()
        conn.execute("UPDATE work_queue SET not_before = ? WHERE subject = 'f8#2'", (later,))
        conn.commit()
    finally:
        conn.close()
    _rounds(sessions)
    assert ran == [(first.project_name, "f7#1")]


def test_a_skipped_starred_reply_lets_the_other_projects_reply_go_first_once(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    _queue_job(second, "planner", "f8#2", "your message on F8")
    _star(second, "f8")
    sessions, ran = _replies(monkeypatch, first, second)
    sessions[1].state.skipped = "planner · f8#2"
    _rounds(sessions)
    assert ran == [(first.project_name, "f7#1"), (second.project_name, "f8#2")]
    assert sessions[1].state.skipped is None


def test_no_starred_reply_runs_while_the_owner_pauses(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(second, "planner", "f8#2", "your message on F8")
    _star(second, "f8")
    sessions, ran = _replies(monkeypatch, first, second)
    for s in sessions:  # the factory's pause, as `run_projects` syncs it to each
        s.state.owner_pause = THURSDAY.isoformat()
    _rounds(sessions)
    assert ran == []


def test_a_project_paused_by_you_still_runs_its_starred_reply_first(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    _queue_job(second, "planner", "f8#2", "your message on F8")
    _star(second, "f8")
    conn = metrics.open_db(second.metrics_db)
    try:
        metrics.set_project_paused(conn, second.project_name, THURSDAY.isoformat())
    finally:
        conn.close()
    sessions, ran = _replies(monkeypatch, first, second)
    _rounds(sessions)
    assert ran == [(second.project_name, "f8#2"), (first.project_name, "f7#1")]


# --- The owner's Run this now (F415 D1-D5, D8) ------------------------------------------------


def _run_now(cfg: Config, key: str) -> int:
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, cfg.project_name, repo=str(cfg.repo))
        return metrics.add_request(conn, project, "run_now", key, None, session.now().isoformat())
    finally:
        conn.close()


def _result(repo: Path, request_id: int) -> object:
    [row] = [r for r in _rows(repo, "owner_requests") if r["id"] == request_id]
    assert (row["done"] is None) == (row["result"] is None)
    return row["result"]


def _committed(cfg: Config) -> None:
    git(cfg.repo, "add", "-A")
    git(cfg.repo, "commit", "-q", "-m", "cards")


def _jobs_run(monkeypatch, *cfgs: Config) -> tuple[list[session.Session], list[tuple[str, str]]]:
    """`_replies`, its tickets merged and recorded too."""
    sessions, ran = _replies(monkeypatch, *cfgs)

    def run_task(s, task):
        ran.append((s.cfg.project_name, task.id))
        return _merge_any(s.repo, [])(s, task)

    monkeypatch.setattr(loop, "run_task", run_task)
    return sessions, ran


@pytest.mark.parametrize("where", ["another project", "the same project"])
def test_run_now_stops_the_job_in_hand_and_its_row_is_the_next_to_start(
    repo, tmp_path_factory, monkeypatch, where
):
    """F415: through `run_projects`, with a fast lane that would go first: the attempt stops at
    a beat, costing none, the row named starts, once, then the stopped ticket is at its own
    place, and the board's order hasn't changed."""
    monkeypatch.setattr(session, "HEARTBEAT_EVERY", 0.05)
    second = _second_project(repo, tmp_path_factory)
    _on_card(repo, "f9-01-lane", 1)
    _on_card(repo, "f9-02-lane", 1)
    _on_card(repo, "f9-03-later", 1, deps="[f9-09-not-yet]")  # no review is due
    _fast_lane(repo, "f9", 1)
    _on_card(repo, "f20-01-low", 20)
    _on_card(repo, "f20-02-later", 20, deps="[f9-09-not-yet]")
    _committed(first := _config(repo))
    _on_card(second.repo, "f30-01-far", 1)
    _on_card(second.repo, "f30-02-later", 1, deps="[f9-09-not-yet]")
    _committed(second)
    cfg, row = (second, "f30-01-far") if where == "another project" else (first, "f20-01-low")
    listed = (repo / ".softfield" / "order.txt").read_text()
    ran: list[tuple[str, object]] = []
    asked: list[int] = []

    def run_task(s, task):
        ran.append((task.id, session.PICKED_WHY[s.repo]["reason"]))
        if not asked:
            session._set_in_flight(
                s, kind="local", ticket=task.id, branch="main", agent="local-m",
                job_id=None, attempt=2,
            )  # fmt: skip
            asked.append(_run_now(cfg, row))
            procs.run_bounded(["sleep", "30"], s.repo, 60)
            pytest.fail("the attempt wasn't stopped")
        if len(ran) == 2:
            state = _state(repo)
            assert state.skipped is None  # not passed over as well
            assert state.skipped_attempts == {"f9-01-lane": 2} and state.timed_out == {}
            assert _result(repo, asked[0]) == session.RUN_NOW_STARTED
        return _merge_any(s.repo, [])(s, task)

    monkeypatch.setattr(loop, "run_task", run_task)
    try:
        assert loop.run_projects(lambda: [first, second], lambda cfg, key, served: False) is False
    finally:
        procs.clear_cut()
    assert [task for task, _ in ran][:4] == ["f9-01-lane", row, "f9-01-lane", "f9-02-lane"]
    assert ran[1][1] == "you pressed Run this now"
    assert ran[2][1] == "fast lane, place 1, developer ticket"
    assert (repo / ".softfield" / "order.txt").read_text() == listed


@pytest.mark.parametrize(
    ("kind", "subject"),
    [("planner", "f8#2"), ("checkpoint", "m1"), ("last-attempt", "m1-01-thing")],
)
def test_run_now_takes_a_queued_job_of_another_project_before_a_lane_and_a_starred_reply(
    repo, tmp_path_factory, fake_clock, monkeypatch, kind, subject
):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _on_card(repo, "f9-01-lane", 9)
    _on_card(repo, "f9-02-later", 9, deps="[f9-09-not-yet]")
    _fast_lane(repo, "f9", 9)
    _committed(first)
    _queue_job(second, "planner", "f7#1", "your message on F7")  # before it in its own project
    _star(second, "f7")
    _add_task(second.repo, "m1-01-thing")
    _queue_job(second, kind, subject, "why")
    sessions, ran = _jobs_run(monkeypatch, first, second)
    asked = _run_now(second, f"{kind} · {subject}")
    assert loop.project_round(sessions, _real_turn) == (False, True)
    assert ran == [(second.project_name, subject)]
    assert _result(repo, asked) == session.RUN_NOW_STARTED
    assert loop.project_round(sessions, _real_turn) == (False, True)
    assert loop.project_round(sessions, _real_turn) == (False, True)
    assert ran[1:] == [(first.project_name, "f9-01-lane"), (second.project_name, "f7#1")]
    for s in sessions:
        session.close_session(s)


def test_run_now_queues_a_due_review_that_has_no_row_yet(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    """`_queue_due_review` queues one due review at a time: F8's here, and F9's is asked for."""
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    for key in ("f8", "f9"):
        path = write_task(second.repo / ".softfield" / "tasks" / "done", f"{key}-01-a")
        path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {key}\n"))
    _committed(second)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    sessions, ran = _jobs_run(monkeypatch, first, second)
    asked = _run_now(second, "review · f9")

    def turn(s: session.Session, **kw: Any) -> tuple[bool, bool]:
        restart, did = _real_turn(s, **kw)
        return restart, did or s.report.review is not None  # as `run_projects`' turn

    assert loop.project_round(sessions, turn) == (False, True)
    assert (sessions[1].report.review, ran) == ("f9", [])
    assert _result(repo, asked) == session.RUN_NOW_STARTED
    for s in sessions:
        session.close_session(s)


@pytest.mark.parametrize(("used", "goes"), [(0.65, True), (1.0, False)])
def test_run_now_starts_a_lead_ticket_over_the_pace_but_not_at_claudes_limit(
    repo, tmp_path_factory, fake_clock, monkeypatch, used, goes
):
    """F415 D5: held only by what holds the fast lane; else answered, and the line goes on."""
    first, second = _two_projects_with(repo, tmp_path_factory, "developer", "lead", used)
    sessions, ran = _jobs_run(monkeypatch, first, second)
    asked = _run_now(second, "f2-01-b")
    assert loop.project_round(sessions, _real_turn) == (False, True)
    assert ran == [(second.project_name, "f2-01-b") if goes else (first.project_name, "f1-01-a")]
    result = str(_result(repo, asked))
    assert result == session.RUN_NOW_STARTED if goes else "week 100% used" in result
    for s in sessions:
        session.close_session(s)


def test_run_now_past_the_five_hour_mark_starts_the_lead_ticket(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    first, second = _two_projects_with(repo, tmp_path_factory, "developer", "lead", 0.2)
    _week_read(repo, 0.2, LINE_33, five_hour=0.8, age=1)
    sessions, ran = _jobs_run(monkeypatch, first, second)
    _run_now(second, "f2-01-b")
    assert loop.project_round(sessions, _real_turn) == (False, True)
    assert ran == [(second.project_name, "f2-01-b")]
    for s in sessions:
        session.close_session(s)


@pytest.mark.parametrize(
    ("key", "why"),
    [
        ("m1-02-next", "waiting on m1-01-thing"),
        ("m1-07-gone", "it isn't in the line any more"),
        ("planner · f8#2", "it isn't in the line any more"),
    ],
)
def test_a_run_now_that_cant_go_by_the_pick_says_why_and_the_line_goes_on(
    repo, tmp_path_factory, fake_clock, monkeypatch, key, why
):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _add_task(second.repo, "m1-01-thing")
    _add_task(second.repo, "m1-02-next", "[m1-01-thing]")
    _queue_job(first, "planner", "f7#1", "your message on F7")
    sessions, ran = _jobs_run(monkeypatch, first, second)
    asked = _run_now(second, key)
    assert loop.project_round(sessions, _real_turn) == (False, True)
    assert ran == [(first.project_name, "f7#1")]
    assert _result(repo, asked) == f"it can't go now: {why}"
    for s in sessions:
        session.close_session(s)


def test_of_two_run_nows_the_newest_wins_whichever_project_it_is_in(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    _queue_job(second, "planner", "f8#2", "your message on F8")
    sessions, ran = _jobs_run(monkeypatch, first, second)
    older, newer = _run_now(first, "planner · f7#1"), _run_now(second, "planner · f8#2")
    _rounds(sessions)
    assert ran == [(second.project_name, "f8#2"), (first.project_name, "f7#1")]
    assert _result(repo, older) == "another row was asked for since"
    assert _result(repo, newer) == session.RUN_NOW_STARTED


def test_a_run_now_waits_open_for_the_resume(repo, tmp_path_factory, fake_clock, monkeypatch):
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    _queue_job(second, "planner", "f8#2", "your message on F8")
    sessions, ran = _jobs_run(monkeypatch, first, second)
    _ask_from_the_dashboard(repo, "pause")
    asked = _run_now(second, "planner · f8#2")
    for _ in range(3):  # the pause is taken in the first round, by its project's turn
        assert loop.project_round(sessions, _real_turn) == (False, False)
        for s in sessions:
            loop.sync_pause(s)
    assert ran == [] and _result(repo, asked) is None
    _ask_from_the_dashboard(repo, "resume")
    loop.project_round(sessions, _real_turn)
    _rounds(sessions)
    assert ran == [(second.project_name, "f8#2"), (first.project_name, "f7#1")]


def test_a_run_now_asked_while_a_job_ends_goes_before_that_turns_own_follow_up(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    """F415 D3: a result going to main isn't cut; the ticket's own last attempt, which its turn
    would run next, waits for the row."""
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-later", "[m1-09-not-yet]")
    _queue_job(second, "mystery", "x", "an unknown kind never goes")
    _add_task(second.repo, "m2-01-far")
    sessions, ran = _jobs_run(monkeypatch, first, second)

    def run_task(s, task):
        ran.append((s.cfg.project_name, task.id))
        rec = _merge_any(s.repo, [])(s, task)
        if task.id == "m1-01-thing":
            session.enqueue(s, dispatch.LAST_ATTEMPT, task.id, "failed twice")
            _run_now(second, "m2-01-far")
        return rec

    monkeypatch.setattr(loop, "run_task", run_task)
    for _ in range(3):
        assert loop.project_round(sessions, _real_turn) == (False, True)
    assert [subject for _, subject in ran] == ["m1-01-thing", "m2-01-far", "m1-01-thing"]
    for s in sessions:
        session.close_session(s)


def test_one_projects_standing_run_takes_its_run_now_too(repo, monkeypatch):
    """`runner run` has no round: its queue takes the row itself, and the order goes on."""
    for n in (1, 2, 3):
        _add_task(repo, f"m1-0{n}-thing")
    _add_task(repo, "m1-04-later", "[m1-09-not-yet]")
    ran: list[str] = []
    monkeypatch.setattr(loop, "run_task", _merge_any(repo, ran))
    asked = _run_now(_config(repo), "m1-03-thing")
    _run(repo)
    assert ran == ["m1-03-thing", "m1-01-thing", "m1-02-thing"]
    assert _result(repo, asked) == session.RUN_NOW_STARTED


# --- The owner's pause stops the job in hand (ADR 64) -----------------------------------------


def _owner_at_the_polls(monkeypatch, *moves: Callable[[], object]) -> None:
    """At each idle poll of `run_projects` the owner makes the next of ``moves``; then they end
    the run."""
    left = list(moves)

    def poll() -> None:
        if not left:
            raise KeyboardInterrupt
        left.pop(0)()

    monkeypatch.setattr(loop, "_idle_wait", poll)


def _ask_of(cfg: Config, kind: str) -> int:
    """The dashboard's request on ``cfg``'s project."""
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, cfg.project_name, repo=str(cfg.repo))
        return metrics.add_request(conn, project, kind, None, None, session.now().isoformat())
    finally:
        conn.close()


def _on_a_clean_main(repo: Path) -> bool:
    branch = git(repo, "branch", "--show-current").strip()
    return branch == "main" and git(repo, "status", "--porcelain") == ""


@pytest.mark.parametrize("where", ["another project", "the same project"])
def test_a_pause_stops_the_attempt_and_nothing_starts_until_the_resume_goes_on_with_it(
    repo, fake_model, tmp_path_factory, monkeypatch, where
):
    """ADR 64 items 1 and 3 through `run_projects`, the pause on either project's row: each
    project has a job that could go, and none starts. After the resume the reply to what the
    owner sent meanwhile goes first, then the same attempt."""
    monkeypatch.setattr(session, "HEARTBEAT_EVERY", 0.05)
    second = _second_project(repo, tmp_path_factory)
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-later", "[m1-09-not-yet]")  # no review is due
    _add_task(second.repo, "m2-01-far")
    _add_task(second.repo, "m2-02-later", "[m2-09-not-yet]")
    there = second if where == "another project" else _config(repo)
    ran: list[str] = []

    def run_queued(s, row, escalate):
        ran.append(row.subject)
        metrics.finish_queued(s.db, row.id, session.now().isoformat())

    monkeypatch.setattr(loop, "run_queued", run_queued)

    def paused_meanwhile(repo_: Path, prompt: str) -> None:
        ran.append("m1-01-thing")
        (repo_ / "coucou" / "helper.py").write_text("HELP = 1\n")
        _queue_job(second, "planner", "f8#2", "your message on F8")  # both could go at once
        _ask_of(there, "pause")
        procs.run_bounded(["sleep", "30"], repo_, 60)
        pytest.fail("the attempt wasn't stopped")

    def carry_on(repo_: Path, prompt: str) -> None:
        ran.append("m1-01-thing")
        assert (repo_ / "coucou" / "helper.py").is_file()
        _implement(repo_, prompt)

    def far(repo_: Path, prompt: str) -> None:
        ran.append("m2-01-far")
        _implement(repo_, prompt)

    fake_model.extend([paused_meanwhile, carry_on, far])

    def paused() -> None:
        assert ran == ["m1-01-thing"]
        assert _on_a_clean_main(repo) and _on_a_clean_main(second.repo)
        assert _state(repo).owner_pause is not None and _state(repo).skipped is None
        [asked] = [r for r in _rows(repo, "owner_requests") if r["kind"] == "pause"]
        assert asked["done"] is not None
        _plan_message(repo, "f7", "Shall we split it?")
        _ask_of(there, "resume")

    _owner_at_the_polls(monkeypatch, paused)
    cfg = replace(_config(repo), checkpoint_every=9)
    try:
        loop.run_projects(lambda: [cfg, second], lambda cfg, key, served: False)
    finally:
        procs.clear_cut()
    assert ran[0] == "m1-01-thing" and ran[3:] == ["m1-01-thing", "m2-01-far"]
    assert ran[1].startswith("f7#") and ran[2] == "f8#2"
    stopped, again = [j for j in _rows(repo, "jobs") if "m1-01" in str(j["log_path"])]
    assert (stopped["note"], stopped["attempt"]) == ("paused by you", 1)
    assert (again["outcome"], again["attempt"]) == ("passed", 1)


@pytest.mark.parametrize("kind", ["lead-ticket", "planner"])
def test_a_pause_stops_a_claude_job_which_resumes_its_session(
    repo, tmp_path_factory, monkeypatch, kind
):
    """ADR 64 items 1 and 3: a lead ticket and a reply to the owner, paused from the other
    project."""
    monkeypatch.setattr(session, "HEARTBEAT_EVERY", 0.05)
    second = _second_project(repo, tmp_path_factory)
    if kind == "planner":
        _plan_message(repo, "f7", "Shall we split it?")
    else:
        _lead_task(repo, "m1-01-lead")
    calls: list[tuple[str, str | None]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((job.kind, resume))
        if len(calls) == 1:
            init = {"type": "system", "subtype": "init", "session_id": "s-1"}
            log_path.write_text(json.dumps(init) + "\n")
            _ask_of(second, "pause")
            procs.run_bounded(["sleep", "30"], repo_, 60)
        raise RuntimeError("seen")  # the second go: the test ends there

    monkeypatch.setattr(claude, "run_claude", run_claude)

    def paused() -> None:
        assert calls == [(kind, None)] and _on_a_clean_main(repo)
        [job] = _rows(repo, "jobs")
        assert (job["role"], job["note"]) == (kind, "paused by you")
        state = _state(repo)
        assert state.skipped is None
        [kept] = state.interrupted.values()
        assert kept["session_id"] == "s-1"
        _ask_of(second, "resume")

    _owner_at_the_polls(monkeypatch, paused)
    try:
        with pytest.raises(RuntimeError, match="seen"):
            loop.run_projects(lambda: [_config(repo), second], lambda cfg, key, served: False)
    finally:
        procs.clear_cut()
    assert calls == [(kind, None), (kind, "s-1")]


@pytest.mark.parametrize("newer", [False, True], ids=["nothing else asked", "another row since"])
def test_a_job_run_now_started_is_first_again_after_the_resume(
    repo, tmp_path_factory, monkeypatch, newer
):
    """ADR 64 item 3: before the fast lane, as when the owner pressed it, unless they asked for
    another row during the pause."""
    monkeypatch.setattr(session, "HEARTBEAT_EVERY", 0.05)
    second = _second_project(repo, tmp_path_factory)
    _on_card(repo, "f9-01-lane", 1)
    _on_card(repo, "f9-02-later", 1, deps="[f9-09-not-yet]")
    _fast_lane(repo, "f9", 1)
    _committed(first := _config(repo))
    for ticket in ("f30-01-far", "f30-02-other"):
        _on_card(second.repo, ticket, 1)
    _on_card(second.repo, "f30-03-later", 1, deps="[f9-09-not-yet]")
    _committed(second)
    ran: list[str] = []

    def run_task(s, task):
        ran.append(task.id)
        if len(ran) == 1:
            session._set_in_flight(
                s, kind="local", ticket=task.id, branch="main", agent="local-m",
                job_id=None, attempt=1,
            )  # fmt: skip
            _ask_of(first, "pause")
            procs.run_bounded(["sleep", "30"], s.repo, 60)
        return _merge_any(s.repo, [])(s, task)

    def paused() -> None:
        assert ran == ["f30-01-far"]
        if newer:
            _run_now(second, "f30-02-other")
        _ask_of(first, "resume")

    monkeypatch.setattr(loop, "run_task", run_task)
    _run_now(second, "f30-01-far")
    _owner_at_the_polls(monkeypatch, paused)
    try:
        loop.run_projects(lambda: [first, second], lambda cfg, key, served: False)
    finally:
        procs.clear_cut()
    assert ran[1:3] == ["f30-02-other" if newer else "f30-01-far", "f9-01-lane"]


@pytest.mark.parametrize("own", [True, False], ids=["its project", "the other project"])
def test_a_projects_pause_stops_its_own_ticket_and_the_other_project_goes_on(
    repo, tmp_path_factory, monkeypatch, own
):
    """ADR 64 item 4."""
    monkeypatch.setattr(session, "HEARTBEAT_EVERY", 0.05)
    second = _second_project(repo, tmp_path_factory)
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-later", "[m1-09-not-yet]")
    _add_task(second.repo, "m2-01-far")
    _add_task(second.repo, "m2-02-later", "[m2-09-not-yet]")
    first = _config(repo)
    ran: list[str] = []

    def run_task(s, task):
        ran.append(task.id)
        if len(ran) == 1:
            session._set_in_flight(
                s, kind="local", ticket=task.id, branch="main", agent="local-m",
                job_id=None, attempt=1,
            )  # fmt: skip
            _ask_of(first if own else second, "pause_project")
            procs.run_bounded(["sleep", "30" if own else "0.5"], s.repo, 60)
            session._clear_in_flight(s)
        return _merge_any(s.repo, [])(s, task)

    monkeypatch.setattr(loop, "run_task", run_task)
    try:
        loop.run_projects(lambda: [first, second], lambda cfg, key, served: False)
    finally:
        procs.clear_cut()
    assert ran == (["m1-01-thing", "m2-01-far"] if own else ["m1-01-thing"])
    assert _state(repo).skipped_attempts == ({"m1-01-thing": 1} if own else {})


def test_a_pause_on_a_later_project_is_taken_before_the_first_projects_turn(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    """ADR 64: the pause waited for its own project's turn, so an earlier project's job started."""
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    sessions, ran = _jobs_run(monkeypatch, first, second)
    _ask_of(second, "pause")
    _ask_of(first, "resume")  # the newest counts, whichever project's
    _ask_of(second, "pause")
    assert loop.project_round(sessions, _real_turn) == (False, False)
    assert ran == [] and all(s.state.owner_pause is not None for s in sessions)
    assert [r["done"] is not None for r in _rows(repo, "owner_requests")] == [True] * 3
    _ask_of(first, "resume")
    _rounds(sessions)
    assert ran == [(first.project_name, "f7#1")]


def test_a_pause_asked_during_a_turn_holds_that_turns_own_follow_up(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    """A result going to main isn't cut: the pause, on the other project, takes hold when it is
    done, before the last attempt the ticket's turn would run next."""
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-later", "[m1-09-not-yet]")
    sessions, ran = _jobs_run(monkeypatch, first, second)

    def run_task(s, task):
        ran.append((s.cfg.project_name, task.id))
        rec = _merge_any(s.repo, [])(s, task)
        session.enqueue(s, dispatch.LAST_ATTEMPT, task.id, "failed twice")
        _ask_of(second, "pause")
        return rec

    monkeypatch.setattr(loop, "run_task", run_task)
    assert loop.project_round(sessions, _real_turn) == (False, True)
    assert loop.project_round(sessions, _real_turn) == (False, False)
    assert ran == [(first.project_name, "m1-01-thing")]
    for s in sessions:
        session.close_session(s)


def test_no_pre_review_starts_once_a_pause_is_asked_in_any_project(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    pre = _pre_reviews(monkeypatch)
    second = _second_project(repo, tmp_path_factory)
    sessions = [session.open_session(cfg) for cfg in (_config(repo), second)]
    loop._serve_run_now(sessions)
    _ask_of(second, "pause")  # after the round's last turn
    assert loop._pre_review_round(sessions) is False
    assert pre == []
    for s in sessions:
        session.close_session(s)


def test_the_resume_applies_what_the_owner_sent_before_the_same_pick_starts_a_job(
    repo, fake_clock, monkeypatch
):
    """ADR 64 item 3: a stopped reply or checkpoint, first in the line, waits for it."""
    _queue_job(cfg := _config(repo), "planner", "f8#2", "your message on F8")
    sessions, ran = _jobs_run(monkeypatch, cfg)
    [s] = sessions
    _ask_from_the_dashboard(repo, "pause")
    loop.apply_owner_requests(s)
    assert s.state.owner_pause is not None
    sent = _plan_message(repo, "f7", "Shall we split it?")
    loop.apply_owner_requests(s)
    assert _result(repo, sent) is None
    _ask_from_the_dashboard(repo, "resume")
    loop.apply_owner_requests(s)
    assert s.state.owner_pause is None and _result(repo, sent) is not None
    assert ran == []
    session.close_session(s)


def test_claudes_windows_are_not_probed_while_paused(repo, fake_clock, monkeypatch):
    """ADR 64: the probe is a Claude job too."""
    probed: list[object] = []
    monkeypatch.setattr(waits, "fresh_reading", lambda s: probed.append(s.repo))
    s = session.open_session(_config(repo))
    _ask_from_the_dashboard(repo, "pause")
    assert loop.project_round([s], _real_turn) == (False, False)
    assert probed == []
    session.close_session(s)


def test_the_factorys_plan_lists_starred_replies_before_every_projects_other_jobs(
    repo, tmp_path_factory, fake_clock
):
    """F414 D2: the Queue page shows the order the round takes."""
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    _queue_job(first, "planner", "f6#3", "your message on F6")
    _queue_job(second, "planner", "f8#2", "your message on F8")
    _queue_job(second, "checkpoint", "m1", "after m1-01 merged")
    _star(second, "f8")
    _star(first, "f6")
    plan = loop.factory_plan([first, second], session.now())
    assert [(ln.project, ln.subject, ln.reason) for ln in plan.lines] == [
        (first.project_name, "f6#3", STARRED),
        (second.project_name, "f8#2", STARRED),
        (first.project_name, "f7#1", CONVERSATIONS),
        (second.project_name, "m1", BEFORE_TICKETS),
    ]
    assert (plan.picked, plan.next_up) == (0, "planner f6#3")


def test_softfield_runs_dry_run_prints_one_list_for_every_project_and_writes_nothing(
    repo, tmp_path_factory, monkeypatch, capsys
):
    first, second = _two_projects(repo, tmp_path_factory)
    monkeypatch.setattr(cli, "_project_configs", lambda: [first, second])
    assert cli._run_projects(argparse.Namespace(dry_run=True), False) == 0
    out = capsys.readouterr().out
    assert out.startswith("Your board's order, the lead and developers alike\n")
    assert f"-> checkpoint m1: runnable, after m1-01 merged  [{second.project_name}]" in out
    assert f"   m1-01-thing: runnable, place 1, developer ticket  [{first.project_name}]" in out
    assert out.count("->") == 1 and out.count("next: ") == 1
    assert out.strip().splitlines()[-1] == "next: checkpoint m1"
    assert not first.runs_dir.exists() and not second.runs_dir.exists()
    conn = metrics.open_db(first.metrics_db)
    try:
        assert metrics.latest_queue_plan(conn) is None
    finally:
        conn.close()


def test_a_run_stores_the_factorys_plan_before_its_job_starts(repo, monkeypatch):
    """F279 D1: what the page shows is what the runner was about to do."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-later", "[m1-09-not-yet]")  # so no review is due after the first
    cfg = _config(repo)
    seen: list[dict[str, object] | None] = []
    merge = _merge_any(repo, [])

    def run_task(s, task):
        conn = metrics.open_db(cfg.metrics_db)
        try:
            seen.append(metrics.latest_queue_plan(conn))
        finally:
            conn.close()
        return merge(s, task)

    monkeypatch.setattr(loop, "run_task", run_task)
    assert loop.run_projects(lambda: [cfg], lambda cfg, key, served: False) is False
    [stored] = seen
    assert stored is not None
    assert isinstance(stored["picked"], int) and isinstance(stored["lines"], list)
    assert stored["lines"][stored["picked"]]["subject"] == "m1-01-thing"
    assert datetime.fromisoformat(str(stored["at"])).utcoffset() == timedelta(0)


# --- why each job was picked (F298 D4) ------------------------------------------------------


def _picked_why(repo: Path) -> list[tuple[object, Any]]:
    """Each job's role and its ``picked_why``, in the order they started."""
    return [
        (job["role"], json.loads(str(job["picked_why"])) if job["picked_why"] else None)
        for job in _rows(repo, "jobs")
    ]


BOARD_ORDER = "Your board's order, the lead and developers alike"


@pytest.mark.parametrize("waiting", [0, 1, 4])
def test_a_tickets_first_attempt_keeps_why_it_was_picked_and_its_second_doesnt(
    repo, fake_model, waiting
):
    """The plan's sentence, the ticket's own reason, and up to three jobs above it that waited,
    nearest first."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-later", "[m1-09-not-yet]")  # so no review is due after the first
    cfg = _config(repo)
    for n in range(waiting):  # a kind this runner doesn't know waits above the tickets
        _queue_job(cfg, "mystery", f"f{n}", "why")
    fake_model.extend([_stray, _undo_and_implement])
    assert loop.run_projects(lambda: [cfg], lambda cfg, key, served: False, escalate=False) is False
    [(_, first), (_, second)] = _picked_why(repo)
    assert first == {
        "sentence": BOARD_ORDER,
        "reason": "place 1, developer ticket",
        "passed": [
            {
                "project": cfg.project_name,
                "kind": "mystery",
                "subject": f"f{n}",
                "waits": dispatch.UNKNOWN_KIND,
            }
            for n in reversed(range(waiting))
        ][:3],
    }
    assert second is None


def test_a_planner_reply_and_a_checkpoint_keep_why_they_were_picked(repo, fake_model, monkeypatch):
    _plan_message(repo, "f7", "Why one queue?")
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-next", "[m1-01-thing]")
    _add_task(repo, "m1-03-later", "[m1-09-not-yet]")
    monkeypatch.setattr(
        claude, "run_claude", lambda *a, **k: JobResult(ok=True, text="Yes.", duration_s=1.0)
    )

    def again(repo_: Path, prompt: str) -> None:
        (repo_ / "coucou" / "next.py").write_text("NEXT = 1\n")

    fake_model.extend([_implement, again])
    cfg = _config(repo)
    assert loop.run_projects(lambda: [cfg], lambda cfg, key, served: False, escalate=False) is False
    found = _picked_why(repo)
    assert [(role, why["reason"]) for role, why in found] == [
        ("planner", CONVERSATIONS),
        ("developer", "place 1, developer ticket"),
        ("developer", "place 1, developer ticket"),
        ("checkpoint", BEFORE_TICKETS),
    ]
    assert all(why["sentence"] == BOARD_ORDER and why["passed"] == [] for _, why in found)


def test_a_review_keeps_why_it_was_picked_in_a_session_of_its_own(repo, monkeypatch):
    from runner import milestone

    path = write_task(repo / ".softfield" / "tasks" / "done", "f9-01-a")
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: f9\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        out = log_path.parent / "review-f9-r1.json"
        out.write_text(json.dumps({"findings": [], "stop": None}))
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    cfg = _config(repo)

    def review(cfg: Config, key: str, served: frozenset[int]) -> bool:
        assert milestone.run_due_review(cfg, key, served) == "clean"
        return False

    assert loop.run_projects(lambda: [cfg], review) is False
    [(role, why)] = _picked_why(repo)
    assert role == "review"
    assert why == {"sentence": BOARD_ORDER, "reason": BEFORE_TICKETS, "passed": []}


def test_a_pick_that_starts_no_job_leaves_its_reason_to_no_other(repo, monkeypatch):
    """Nor does a plan that can't be made stop the ticket: its job has no reason."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-next")
    _add_task(repo, "m1-03-later", "[m1-09-not-yet]")
    cfg = _config(repo)
    held: list[object] = []
    merge = _merge_any(repo, [])

    def run_task(s, task):  # starts no job row
        held.append(session.PICKED_WHY.get(repo))
        return merge(s, task)

    real = loop.store_plan

    def store_plan(configs, at):
        if held:  # the second ticket's plan fails
            raise ValueError("no plan")
        return real(configs, at)

    monkeypatch.setattr(loop, "run_task", run_task)
    monkeypatch.setattr(loop, "store_plan", store_plan)
    assert loop.run_projects(lambda: [cfg], lambda cfg, key, served: False) is False
    assert held[0] is not None and held[1] is None
    assert repo not in session.PICKED_WHY


def test_a_round_that_runs_nothing_stores_the_plan_at_most_once_a_minute(monkeypatch):
    from types import SimpleNamespace

    cfgs = [SimpleNamespace(repo=Path("/r/softfield"), project_name="softfield")]
    clock = [THURSDAY]
    stored: list[datetime] = []
    polls = iter([None, None, None, None, KeyboardInterrupt])

    def idle_wait():
        clock[0] += timedelta(seconds=20)
        if (step := next(polls)) is not None:
            raise step()

    def open_session(cfg):
        report = SimpleNamespace(review=None, started=clock[0], tasks=[], claude_runs=[])
        return SimpleNamespace(
            cfg=cfg, repo=cfg.repo, picks=0, report=report, state=SimpleNamespace(owner_pause=None)
        )

    monkeypatch.setattr(session, "now", lambda: clock[0])
    monkeypatch.setattr(loop, "store_plan", lambda configs, at: stored.append(at))
    monkeypatch.setattr(loop, "open_session", open_session)
    monkeypatch.setattr(loop, "work_queue", lambda s, **kw: False)
    monkeypatch.setattr(loop, "_pre_review_round", lambda sessions: False)  # F315 D1
    monkeypatch.setattr(session, "_main_head", lambda s: None)
    monkeypatch.setattr(loop, "close_session", lambda s: None)
    monkeypatch.setattr(loop, "_idle_wait", idle_wait)
    loop.run_projects(lambda: cfgs, lambda cfg, key, served: False)  # type: ignore[arg-type,return-value]
    assert stored == [THURSDAY, THURSDAY + timedelta(seconds=60)]  # rounds at 0, 20, … 80 s


# --- A project's setup goes before every other job (F277 D1, D2, D4) ---------------------------


def _own_projects_root(tmp_path_factory, monkeypatch) -> Path:
    """`_projects_root`, its home with a git identity: the runner's own commits need one."""
    root = _projects_root(tmp_path_factory, monkeypatch)
    (root.parent / ".gitconfig").write_text("[user]\nname = Owner\nemail = owner@example.com\n")
    return root


def _being_set_up(repo: Path, tmp_path_factory) -> tuple[Config, Config]:
    """Two projects in the owner's order, the second started from the page: its setup queued."""
    second = _second_project(repo, tmp_path_factory)
    _started_from_the_page(second.repo, db=second.metrics_db)
    return _config(repo), second


def _other_work(first: Config, what: str) -> str:
    """One job of ``what`` in the first project; returns what its run is recorded as."""
    if what in ("reply", "starred reply"):
        _queue_job(first, "planner", "f7#1", "your message on F7")
        if what == "starred reply":
            _star(first, "f7")
        return "f7#1"
    if what == "lane ticket":
        _on_card(first.repo, "f9-01-lane", 9)
        _on_card(first.repo, "f9-02-later", 9, deps="[f9-09-not-yet]")
        _fast_lane(first.repo, "f9", 9)
        _committed(first)
        return "f9-01-lane"
    _add_task(first.repo, "m1-01-thing")
    return "m1-01-thing"


@pytest.mark.parametrize("what", ["reply", "starred reply", "lane ticket", "ticket"])
def test_a_setup_in_the_second_project_runs_before_the_firsts_work(
    repo, tmp_path_factory, fake_clock, monkeypatch, what
):
    first, second = _being_set_up(repo, tmp_path_factory)
    other = _other_work(first, what)
    sessions, ran = _jobs_run(monkeypatch, first, second)
    _rounds(sessions)
    assert ran == [(second.project_name, "m1"), (first.project_name, other)]


def test_the_row_the_owner_pressed_run_this_now_on_goes_before_a_setup(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    first, second = _being_set_up(repo, tmp_path_factory)
    other = _other_work(first, "reply")
    sessions, ran = _jobs_run(monkeypatch, first, second)
    _run_now(first, f"planner · {other}")
    _rounds(sessions)
    assert ran == [(first.project_name, other), (second.project_name, "m1")]


def test_no_setup_starts_while_the_owner_pauses_and_it_goes_first_after_the_resume(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    """ADR 54 item 1."""
    first, second = _being_set_up(repo, tmp_path_factory)
    other = _other_work(first, "reply")
    sessions, ran = _jobs_run(monkeypatch, first, second)
    _ask_from_the_dashboard(repo, "pause")
    for _ in range(2):
        assert loop.project_round(sessions, _real_turn) == (False, False)
    assert ran == []
    fake_clock[0] += timedelta(minutes=1)
    _ask_from_the_dashboard(repo, "resume")
    _rounds(sessions)
    assert ran == [(second.project_name, "m1"), (first.project_name, other)]


def test_a_setup_parked_for_claude_holds_no_other_projects_work(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    first, second = _being_set_up(repo, tmp_path_factory)
    other = _other_work(first, "reply")
    sessions, ran = _jobs_run(monkeypatch, first, second)
    conn = metrics.open_db(second.metrics_db)  # after the start, which retries parked rows
    try:
        later = (session.now() + timedelta(hours=1)).isoformat()
        conn.execute("UPDATE work_queue SET not_before = ? WHERE kind = 'setup'", (later,))
        conn.commit()
    finally:
        conn.close()
    _rounds(sessions)
    assert ran == [(first.project_name, other)]


def test_a_project_started_in_a_turn_has_its_setup_run_first_in_the_next_round(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    """F277 D2, 2026-11-19: the turn that applied the request went on to its own queued reply,
    since the new project had no session until the next round."""
    root = _own_projects_root(tmp_path_factory, monkeypatch)
    first = _config(repo)
    events: list[object] = []

    def configs() -> list[Config]:
        events.append("round")
        new = root / "bird-log"
        if not new.is_dir():
            return [first]
        return [first, replace(_config(new), metrics_db=first.metrics_db)]

    def run_queued(s, row, escalate):
        events.append((s.cfg.project_name, row.kind))
        metrics.finish_queued(s.db, row.id, session.now().isoformat())

    def stop() -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(loop, "run_queued", run_queued)
    monkeypatch.setattr(loop, "_idle_wait", stop)
    _queue_job(first, "planner", "general", "queued before the batch")
    _ask_from_the_dashboard(repo, "new_project", value=_new_project("Bird log", "Birds I see."))
    assert loop.run_projects(configs, lambda cfg, key, served: False) is False
    # the first round starts no job and waits for nothing
    assert events[:4] == ["round", "round", ("bird-log", "setup"), "round"]
    assert events[4] == (first.project_name, "planner")


def test_a_refused_new_project_ends_no_round(repo, tmp_path_factory, fake_clock, monkeypatch):
    _own_projects_root(tmp_path_factory, monkeypatch)
    cfg = _config(repo)
    _queue_job(cfg, "planner", "general", "a message")
    sessions, ran = _replies(monkeypatch, cfg)
    _ask_from_the_dashboard(repo, "new_project", value=_new_project("Bird log", " "))
    assert loop.project_round(sessions, _real_turn) == (False, True)
    assert ran == [(cfg.project_name, "general")]
    session.close_session(sessions[0])


def test_the_single_projects_run_goes_on_after_it_starts_a_project(
    repo, tmp_path_factory, fake_clock, monkeypatch
):
    _own_projects_root(tmp_path_factory, monkeypatch)
    cfg = _config(repo)
    _queue_job(cfg, "planner", "general", "a message")
    [s], ran = _replies(monkeypatch, cfg)
    _ask_from_the_dashboard(repo, "new_project", value=_new_project("Bird log", "Birds."))
    assert loop.work_queue(s, reviews=True, once=True, take_tickets=False) is False
    assert ran == [(cfg.project_name, "general")]
    session.close_session(s)


def test_the_plan_lists_a_new_projects_setup_first_and_says_why(
    repo, tmp_path_factory, fake_clock, capsys
):
    """F277 D4."""
    first, second = _being_set_up(repo, tmp_path_factory)
    _other_work(first, "lane ticket")
    _other_work(first, "starred reply")
    plan = loop.factory_plan([first, second], session.now())
    top = plan.lines[0]
    assert (top.project, top.kind, top.subject) == (second.project_name, "setup", "m1")
    assert (top.group, top.waits) == (dispatch.LANE, None)
    assert top.reason == "a new project's setup goes before everything else"
    assert (plan.picked, plan.next_up) == (0, "setup m1")
    why = dispatch.picked_why(plan, second.project_name, dispatch.Pick("setup", "m1", ""))
    assert why is not None and why["reason"] == top.reason
    loop.print_plan(plan)
    out = capsys.readouterr().out.splitlines()
    assert out[out.index("Fast lane:") + 1].startswith("-> setup m1:")
    save_state(State(owner_pause=THURSDAY.isoformat()), second.runs_dir / "state.json")
    held = loop.factory_plan([first, second], session.now()).lines[0]
    assert (held.kind, held.group, held.waits) == ("setup", dispatch.LANE, dispatch.RESUME_WAIT)


def test_the_plan_of_a_setup_alone_says_no_fast_lane(repo, fake_clock):
    _started_from_the_page(repo)
    plan = loop.factory_plan([_config(repo)], session.now())
    assert plan.lines[0].group == dispatch.LANE
    assert "fast lane" not in plan.sentence.lower()


# --- a guide per language (F121 D7) ------------------------------------------------------

GUIDE = Path(prompts.__file__).parent / "instructions" / "stacks" / "python.md"


def test_a_lead_job_reads_the_projects_language_guide_before_its_rules(
    repo, fake_model, fake_lead, monkeypatch
):
    monkeypatch.setattr("runner.config.HOME", Path(prompts.__file__).parents[1])
    (repo / ".softfield" / "project.md").write_text("# Only here\n")
    _lead_task(repo, "m1-01-lead")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    system = jobs[0].system
    assert system.index(GUIDE.read_text(encoding="utf-8").strip()) < system.index("# Only here")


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
