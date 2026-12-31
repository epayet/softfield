import json
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from runner import claude, developer_job, gates, local_model, runs, session, setup, waits
from runner.agents import JobResult
from runner.claude import ClaudeJob
from runner.local_model import OpencodeRun, TokenTotals
from runner.tools import ToolsError


@pytest.fixture(autouse=True)
def utc_zone(monkeypatch):
    """The runner shows local time; its tests write UTC times and read them back as such, so
    the machine's zone is UTC unless a test sets another (F187 D6)."""
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def paris(monkeypatch):
    """The machine's zone is Paris, so local is not UTC and a slip shows (F187 D6)."""
    monkeypatch.setenv("TZ", "Europe/Paris")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


TASK = """\
---
id: {id}
milestone: 1
depends_on: {deps}
files:
  - coucou/thing.py
tests:
  - tests/unit/test_thing.py
---

### Goal
Make the thing work.

### Context
`coucou/thing.py` has `def thing() -> int`.

### Pattern to follow
`coucou/thing.py`

### Steps
1. Implement `thing`.

### Done when
Tests pass.
"""


# Coucou's own checks (its .softfield/project.toml), for the gates' tests
CHECKS = """\
[checks]
mypy = ["coucou", "tests", "runner", "factory_dashboard"]
translations = true
dependency_dirs = ["coucou/static/coucou/vendor/", "factory_dashboard/static/vendor/"]
test_dirs = ["tests/unit", "tests/integration", "tests/runner", "tests/browser",
             "tests/factory_dashboard"]

[checks.layouts]
"tests/unit" = ["coucou", ".py"]
"tests/runner" = ["runner", ".py"]
"tests/browser" = ["coucou/static/coucou/js", ".js"]
"tests/factory_dashboard" = ["factory_dashboard", ".py"]
"""


def write_task(directory: Path, task_id: str, deps: str = "[]") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{task_id}.md"
    path.write_text(TASK.format(id=task_id, deps=deps), encoding="utf-8")
    return path


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture(autouse=True)
def _no_machine_config(monkeypatch, tmp_path_factory):
    """A test's config is its repo's ``.softfield/project.toml`` alone, never this machine's
    ``~/.config/softfield/factory.toml`` (ADR 30 item 3)."""
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(tmp_path_factory.getbasetemp() / "no-machine.toml"))


# A copy of a machine's ~/.config/softfield/factory.toml: its agents, roles, Claude's reserves
MACHINE = Path(__file__).resolve().parents[1] / "fixtures" / "softfield-machine.toml"


@pytest.fixture
def machine(monkeypatch):
    """This repo's project.toml over the machine file it was written for (ADR 30 item 3)."""
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(MACHINE))


@pytest.fixture(autouse=True)
def _no_shared_docs(monkeypatch, tmp_path_factory):
    """A test's lead jobs read only its own repo's docs, never the Softfield checkout's
    (ADR 30 item 4); a test that wants shared docs sets ``config.HOME`` itself."""
    monkeypatch.setattr("runner.config.HOME", tmp_path_factory.mktemp("softfield-home"))


@pytest.fixture(autouse=True)
def _fresh_process(monkeypatch):
    """Each test is a process of its own: the runner's code is fingerprinted anew."""
    monkeypatch.setattr("runner.self_update._CODE_AT_START", {})


@pytest.fixture(autouse=True)
def _no_outer_git(monkeypatch):
    """Run from a git hook, GIT_INDEX_FILE and friends point at the real repo; the temporary
    repos here must never inherit them."""
    for name in (
        "GIT_INDEX_FILE",
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_PREFIX",
        "GIT_OBJECT_DIRECTORY",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _idle_run_is_ended(monkeypatch):
    """`runner run` holds when it has nothing to run (F101): here the owner ends it at its
    first idle poll (Ctrl-C), unless a test scripts the polls."""

    def ctrl_c() -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("runner.loop._idle_wait", ctrl_c)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A tiny git repo shaped like coucou, on main, with one commit."""
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "Test")
    (tmp_path / "coucou").mkdir()
    (tmp_path / "coucou" / "thing.py").write_text(
        "def thing() -> int:\n    raise NotImplementedError\n"
    )
    (tmp_path / "tests" / "unit").mkdir(parents=True)
    (tmp_path / "tests" / "unit" / "test_thing.py").write_text("def test_thing():\n    pass\n")
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield" / "project.toml").write_text(CHECKS)
    (tmp_path / ".softfield" / "protected-paths.txt").write_text(
        "# comment\ncoucou/secret.py\nrunner/**\n"
    )
    for folder in ("ready", "done", "escalated", "blocked"):
        (tmp_path / ".softfield" / "tasks" / folder).mkdir(parents=True)
        (tmp_path / ".softfield" / "tasks" / folder / ".gitkeep").write_text("")
    (tmp_path / ".gitignore").write_text(".softfield/var/\nvar/\nBLOCKED.md\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-q", "-m", "init")
    return tmp_path


@pytest.fixture
def on_master(repo: Path) -> Path:
    """The same repo with ``master`` as its project's main branch (F121 D1). It has no ``main``:
    a git command that still names it fails."""
    git(repo, "branch", "-m", "master")
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(f'[project]\nmain = "master"\n\n{CHECKS}')
    git(repo, "commit", "-qam", "the project's main is master")
    return repo


# A project with no Python (F121): shell commands for its checks. The lint refuses FIXME, the
# tests are every `*.test.sh` under what the runner names, and one that fails exits 1.
_RUN_TESTS = """for p; do for t in $(find $p -name '*.test.sh'); do sh $t || exit 1; done; done"""
SHELL_CHECKS = f"""\
test_dirs = ["src"]
lint = [["sh", "-c", "! grep -rn FIXME src"]]
fix = [["sh", "-c", "true", "sh"]]
fix_suffixes = [".sh"]
test = ["sh", "-c", {json.dumps(_RUN_TESTS)}, "sh"]
test_files = ["src/**/*.test.sh"]
fails_on_main = [1]\
"""


def shell_project(folder: Path, db: Path) -> Path:
    """A repo of shell scripts on ``master``, set up by `softfield init`, with SHELL_CHECKS in
    the project.toml it wrote."""
    (folder / "src").mkdir(parents=True)
    git(folder, "init", "-q", "-b", "master")
    git(folder, "config", "user.email", "t@example.com")
    git(folder, "config", "user.name", "Test")
    (folder / "src" / "app.sh").write_text("echo app\n")
    (folder / "src" / "app.test.sh").write_text('test "$(sh src/app.sh)" = app\n')
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "init")
    setup.init(folder, db)
    toml = folder / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace('test_dirs = ["tests"]', SHELL_CHECKS))
    git(folder, "commit", "-qam", "the checks", "--no-verify")
    return folder


THURSDAY = datetime(2026, 10, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
def fake_clock(monkeypatch) -> list[datetime]:
    """``session.now`` reads the clock; a sleep moves it on, so a reset can pass in a test."""
    clock = [THURSDAY]

    def sleep(seconds: float) -> None:
        clock[0] += timedelta(seconds=seconds)

    monkeypatch.setattr(session, "now", lambda: clock[0])
    monkeypatch.setattr("time.sleep", sleep)
    return clock


class _Terminal:
    """The owner at the keyboard, ready to type y: the runner must never read it."""

    def isatty(self) -> bool:
        return True

    def readline(self, *args: object) -> str:
        pytest.fail("the runner read the console")

    def read(self, *args: object) -> str:
        pytest.fail("the runner read the console")


@pytest.fixture
def at_the_keyboard(monkeypatch) -> None:
    """ADR 22 item 4: no command asks y/N, so nothing reads the console or waits on it."""
    monkeypatch.setattr("sys.stdin", _Terminal())
    monkeypatch.setattr("select.select", lambda *a: pytest.fail("the runner waited on stdin"))


@pytest.fixture(autouse=True)
def _new_command(monkeypatch):
    """Each test is a new command, with the runs its exit ends."""
    monkeypatch.setattr(runs, "OPEN_RUNS", [])


@pytest.fixture(autouse=True)
def _no_missed_steps(monkeypatch):
    """No card for the set-up steps a test's bare repo lacks (F336 D3), unless a test asks for
    it: it would be one more commit, card and planning job in every session."""
    monkeypatch.setattr(runs, "offer_missed_steps", lambda s: None)


@pytest.fixture(autouse=True)
def _no_probe(monkeypatch):
    """No fresh reading of Claude's windows (f4-07), unless a test asks for one: the stored
    readings decide, and no real `claude -p` runs."""
    monkeypatch.setattr(waits, "fresh_reading", lambda s: None)


@pytest.fixture(autouse=True)
def _no_claude_update(monkeypatch):
    """No pick updates Claude Code (F407), and no test ever runs the real `claude update`: a
    test of it stands in for the command."""

    def refused(*args, **kwargs):
        raise OSError("a test reached the real `claude update`")

    monkeypatch.setattr("runner.loop.check_update", lambda s: None)
    monkeypatch.setattr("runner.claude_update.run_bounded", refused)


@pytest.fixture(autouse=True)
def _no_tools(tmp_path, monkeypatch):
    """The machine's own programs (ADR 71): no set of ours is installed, none is brought, no
    program is asked its version, and nothing is updated, unless a test asks for it."""

    def refused(address: str) -> bytes:
        raise ToolsError("a test reached nodejs.org")

    monkeypatch.setattr("runner.tools.fetch", refused)
    monkeypatch.setattr("runner.tools.TOOLS", tmp_path / "no-tools")
    monkeypatch.setattr("runner.session._program_version", lambda s, agent: None)
    monkeypatch.setattr("runner.loop.check_dependencies", lambda s: None)


class Script(list[Callable[[Path, str], object]]):
    """The scripted runs, in order, and the model each call asked for."""

    def __init__(self) -> None:
        super().__init__()
        self.models: list[str] = []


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


@pytest.fixture(autouse=True)
def _no_newer_softfield(monkeypatch):
    """No pick asks GitHub for a newer Softfield (F204 D11), and no test ever runs the real
    `git ls-remote` or `uv tool upgrade` through it: a test of it stands in for the command."""

    def refused(*args, **kwargs):
        raise OSError("a test reached the real network command of `softfield update`")

    monkeypatch.setattr("runner.loop.check_newer", lambda s: None)
    monkeypatch.setattr("runner.self_update.run_bounded", refused)
