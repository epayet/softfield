"""ADR 71 items 3 to 7: the week's update, on a real temporary repo. No test reaches the network:
uv, npm and nodejs.org answer from here."""

import json
import subprocess
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from runner import dependencies, metrics, runs, self_update, session, tools
from runner.checks import Check
from runner.gitops import Git
from tests.runner.conftest import git
from tests.runner.test_loop import _config, _rows

PYPROJECT = """\
[project]
requires-python = ">=3.14,<3.15"
[tool.ruff]
target-version = "py314"
[tool.mypy]
python_version = "3.14"
"""
PROGRAMS = {"pi": "^1.8.0", "opencode-ai": "1.18.32"}


class _World:
    """The indexes: what each has as its latest, and what was asked of them."""

    def __init__(self) -> None:
        self.pythons = ["3.16.0a3", "3.15.3", "3.14.11"]
        self.node = "26.15.1"
        self.lock = "new versions\n"
        self.ran: list[list[str]] = []
        self.fails: dict[str, str] = {}  # by the command's start: its error

    def run(self, args, cwd, timeout, env=None):
        self.ran.append(args)
        words = " ".join(args)
        for start, error in self.fails.items():
            if words.startswith(start):
                return 1, "", error
        if words.startswith("uv python list"):
            found = [{"implementation": "cpython", "version": v} for v in self.pythons]
            return 0, json.dumps(found), ""
        if words.startswith("uv lock"):
            (cwd / "uv.lock").write_text(self.lock)
        return 0, "", ""

    def npm(self, args, cwd, node=None):
        self.ran.append(["npm", *args])
        (cwd / "package-lock.json").write_text(json.dumps({"got": args[3:]}))

    def fetch(self, address: str) -> bytes:
        versions = [("27.0.0-alpha.1", False), (self.node, "Lithium"), ("24.24.0", "Krypton")]
        return json.dumps([{"version": f"v{v}", "lts": lts} for v, lts in versions]).encode()


@pytest.fixture
def world(repo, monkeypatch) -> _World:
    """``repo`` as Softfield itself, on older versions of everything."""
    node = repo / "runner" / "node"
    node.mkdir(parents=True)
    (node / "package.json").write_text(json.dumps({"dependencies": PROGRAMS}))
    (node / "package-lock.json").write_text("old")
    (node / ".node-version").write_text("24.18.0\n")
    (repo / ".python-version").write_text("3.14\n")
    (repo / "pyproject.toml").write_text(PYPROJECT)
    (repo / "uv.lock").write_text("old versions\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "older versions")
    found = _World()
    monkeypatch.setattr(dependencies, "run_bounded", found.run)
    monkeypatch.setattr(tools, "npm", found.npm)
    monkeypatch.setattr(tools, "fetch", found.fetch)
    monkeypatch.setattr(tools, "bring", lambda source: source)
    monkeypatch.setattr(tools, "stale", lambda used: False)
    monkeypatch.setattr(self_update, "softfield_repo", lambda: repo)
    monkeypatch.setattr(dependencies, "check_all", lambda *a, **k: [Check("tests", True)])
    return found


@pytest.fixture
def phone(monkeypatch) -> list[str]:
    sent: list[str] = []
    monkeypatch.setattr(session, "_notify", lambda s, words, path: sent.append(words))
    return sent


def _session(repo: Path) -> session.Session:
    s = runs.open_session(_config(repo))
    assert s.db is not None
    return s


def _on(monkeypatch, day: str) -> None:
    monkeypatch.setattr(session, "now", lambda: datetime.fromisoformat(f"{day}T09:00:00+00:00"))


def _asked(monkeypatch) -> list[datetime]:
    """When an update was asked for; none runs."""
    asked: list[datetime] = []

    def update(repo: Path, timeout: int) -> str:
        asked.append(session.now())
        return "updated"

    monkeypatch.setattr(dependencies, "update", update)
    return asked


def _items(repo) -> list[dict[str, object]]:
    found = [i for i in _rows(repo, "owner_items") if i["kind"] == dependencies.KIND]
    return [i for i in found if i["resolved"] is None]


def test_the_weeks_update_reaches_main_as_one_commit(repo, world):
    before = git(repo, "rev-parse", "main").strip()
    dependencies.check_dependencies(_session(repo))
    assert git(repo, "rev-list", "--count", f"{before}..main").strip() == "1"
    assert "Agent: runner" in git(repo, "log", "-1", "--format=%B", "main")
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "worktree", "list").count("\n") == 1
    assert (repo / ".python-version").read_text() == "3.15\n"  # never the one still being made
    text = (repo / "pyproject.toml").read_text()
    assert ">=3.15,<3.16" in text
    assert '"py315"' in text
    assert 'python_version = "3.15"' in text
    assert (repo / "uv.lock").read_text() == "new versions\n"
    node = repo / "runner" / "node"
    assert (node / ".node-version").read_text() == "26.15.1\n"  # long-term, not the alpha
    # the one written without ^ isn't asked for its latest
    assert json.loads((node / "package-lock.json").read_text()) == {"got": ["pi@latest"]}


def test_every_check_runs_on_the_new_versions_before_main_moves(repo, world, monkeypatch):
    seen = []

    def check_all(tree, timeout, *, fix):
        main = git(repo, "show", "main:uv.lock")
        seen.append(((tree / "uv.lock").read_text(), main, fix))
        return [Check("tests", True)]

    monkeypatch.setattr(dependencies, "check_all", check_all)
    dependencies.check_dependencies(_session(repo))
    assert seen == [("new versions\n", "old versions\n", True)]


def test_a_failed_check_changes_nothing_and_is_said_on_the_desk(repo, world, phone, monkeypatch):
    before = git(repo, "rev-parse", "main")
    results = [Check("lint", True), Check("mypy", False), Check("tests", False)]
    monkeypatch.setattr(dependencies, "check_all", lambda *a, **k: results)
    s = _session(repo)
    dependencies.check_dependencies(s)
    assert git(repo, "rev-parse", "main") == before
    assert git(repo, "status", "--porcelain") == ""
    [item] = _items(repo)
    assert "dropped: mypy, tests failed on the new versions." in str(item["text"])
    assert len(phone) == 1
    # the next week's works, and the desk is clear again
    monkeypatch.setattr(dependencies, "check_all", lambda *a, **k: [Check("tests", True)])
    _on(monkeypatch, "2027-01-04" if session.now().year < 2027 else "2099-01-05")
    dependencies.check_dependencies(s)
    assert git(repo, "rev-parse", "main") != before
    assert _items(repo) == []


def test_an_install_that_fails_changes_nothing(repo, world, phone, monkeypatch):
    before = git(repo, "rev-parse", "main")

    def bring(source):
        raise tools.ToolsError("npm ci failed: no such version")

    monkeypatch.setattr(tools, "bring", bring)
    dependencies.check_dependencies(_session(repo))
    assert git(repo, "rev-parse", "main") == before
    [item] = _items(repo)
    assert "npm ci failed: no such version" in str(item["text"])


def test_offline_the_week_is_skipped_quietly(repo, world, phone):
    before = git(repo, "rev-parse", "main")
    world.fails["uv lock"] = "error sending request for url (https://pypi.org/simple/ruff/)"
    s = _session(repo)
    dependencies.check_dependencies(s)
    world.fails.clear()
    dependencies.check_dependencies(s)
    assert git(repo, "rev-parse", "main") == before
    assert _items(repo) == []
    assert phone == []


def test_it_runs_once_a_week(repo, world, monkeypatch):
    s = _session(repo)
    asked = _asked(monkeypatch)
    # Thursday, Friday, Sunday are one week, across the new year; Monday is the next
    for day in ("2026-12-31", "2027-01-01", "2027-01-03", "2027-01-04", "2027-01-05"):
        _on(monkeypatch, day)
        dependencies.check_dependencies(s)
    assert [f"{at:%d}" for at in asked] == ["31", "04"]


def test_nothing_new_makes_no_commit_and_runs_no_check(repo, world, monkeypatch):
    dependencies.check_dependencies(_session(repo))
    after = git(repo, "rev-parse", "main")

    def never(*args, **kwargs):
        raise AssertionError("nothing changed, so nothing is checked")

    monkeypatch.setattr(dependencies, "check_all", never)
    assert "the latest already" in dependencies.update(repo, 60)
    assert git(repo, "rev-parse", "main") == after


def test_only_softfield_itself_is_updated_and_never_under_a_pause(repo, world, monkeypatch):
    asked = _asked(monkeypatch)
    s = _session(repo)
    monkeypatch.setattr(self_update, "softfield_repo", lambda: repo.parent)
    dependencies.check_dependencies(s)  # a project
    monkeypatch.setattr(self_update, "softfield_repo", lambda: None)
    dependencies.check_dependencies(s)  # an install from GitHub
    monkeypatch.setattr(self_update, "softfield_repo", lambda: repo)
    s.state.owner_pause = "2026-12-31T09:00:00+00:00"
    dependencies.check_dependencies(s)
    assert asked == []
    s.state.owner_pause = None  # the pause used up nothing
    dependencies.check_dependencies(s)
    assert len(asked) == 1


def test_a_commit_made_meanwhile_is_never_lost(repo, world, monkeypatch):
    def check_all(tree, timeout, *, fix):
        (repo / "mine.txt").write_text("the owner's\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "the owner's")
        return [Check("tests", True)]

    monkeypatch.setattr(dependencies, "check_all", check_all)
    dependencies.check_dependencies(_session(repo))
    assert git(repo, "log", "-1", "--format=%s", "main").strip() == "the owner's"
    [item] = _items(repo)
    assert "main moved while the checks ran" in str(item["text"])


def test_uv_put_in_an_environment_of_its_own_is_updated_there(repo, world, tmp_path, monkeypatch):
    home = tmp_path / "uv"
    (home / "bin").mkdir(parents=True)
    (home / "pyvenv.cfg").write_text("")
    program = home / "bin" / "uv"
    program.write_text("")
    program.chmod(0o755)
    monkeypatch.setenv("PATH", str(program.parent))
    dependencies._uv_itself()
    assert [r[:3] for r in world.ran] == [["uv", "self", "update"]]  # its installer's way worked
    world.fails["uv self"] = "Self-update is only available for uv binaries installed via …"
    dependencies._uv_itself()
    assert world.ran[-1][-3:] == ["3 days", "-U", "uv"]
    assert str(home / "bin" / "python") in world.ran[-1]


# --- bringing the programs before a job ------------------------------------------------------


def test_a_missing_set_is_brought_at_the_pick_and_tried_once_a_day(repo, world, monkeypatch):
    s = _session(repo)
    s.cfg = replace(s.cfg)
    tried = []

    def follow():
        tried.append(session.now())
        raise tools.ToolsError("offline")

    monkeypatch.setattr(tools, "stale", lambda used: True)
    monkeypatch.setattr(tools, "follow", follow)
    monkeypatch.setattr(self_update, "softfield_repo", lambda: None)
    for day in ("2026-12-31", "2026-12-31", "2027-01-01"):
        _on(monkeypatch, day)
        dependencies.check_dependencies(s)
    assert len(tried) == 2
    assert _items(repo) == []


def test_the_real_files_are_the_ones_the_update_writes():
    """The update rewrites these by name: a move that forgets it would update nothing."""
    root = Path(__file__).parents[2]
    version = (root / ".python-version").read_text().strip()
    major, minor = version.split(".")
    text = (root / "pyproject.toml").read_text()
    assert f">={version},<{major}.{int(minor) + 1}" in text
    assert f'python_version = "{version}"' in text
    assert f'"py{major}{minor}"' in text
    assert (root / dependencies.NODE).samefile(tools.SOURCE)
    ignored = subprocess.run(
        ["git", "check-ignore", ".venv"], cwd=root, capture_output=True, check=False
    )
    assert ignored.returncode == 0  # the copy's own, never in the commit


# --- an update is said on the Overview (the owner, 2027-01-02) --------------------------------


def _locks(python: dict[str, str], node: dict[str, str]) -> tuple[str, str]:
    """A `uv.lock` and a `package-lock.json` of these versions."""
    toml = "".join(f'[[package]]\nname = "{n}"\nversion = "{v}"\n' for n, v in python.items())
    packages = {"": {"name": "softfield-tools"}}
    packages |= {f"node_modules/{n}": {"version": v} for n, v in node.items()}
    return toml, json.dumps({"packages": packages})


def _updates(repo) -> list[dict[str, object]]:
    found = [i for i in _rows(repo, "owner_items") if i["kind"] == dependencies.UPDATES]
    return [i for i in found if i["resolved"] is None]


@pytest.fixture
def real_locks(repo, world, monkeypatch) -> None:
    """``world`` with lock files that can be read, before and after the update."""
    pi = tools.PACKAGES["pi"]
    uv, npm = _locks({"fastapi": "0.169.1", "ruff": "0.16.0"}, {pi: "1.12.0", "ws": "8.1.0"})
    (repo / "uv.lock").write_text(uv)
    (repo / "runner" / "node" / "package-lock.json").write_text(npm)
    git(repo, "commit", "-aqm", "real locks")
    world.lock, after = _locks(
        {"fastapi": "0.170.4", "ruff": "0.16.0"}, {pi: "1.13.0", "ws": "8.1.1"}
    )
    monkeypatch.setattr(
        tools, "npm", lambda args, cwd: (cwd / "package-lock.json").write_text(after)
    )


def test_an_update_says_what_changed_on_the_desk_and_the_phone(
    repo, real_locks, phone, monkeypatch
):
    _on(monkeypatch, "2027-01-09")
    dependencies.check_dependencies(_session(repo))
    [item] = _updates(repo)
    assert item["text"] == (
        "pi 1.12.0 → 1.13.0, Node 24.18.0 → 26.15.1, Python 3.14 → 3.15,"
        " fastapi 0.169.1 → 0.170.4 and 1 more package. Every check passed on them."
    )
    assert item["subject"] == "2027-01-09T09:00:00+00:00"
    assert phone == ["Packages were updated"]


def test_the_next_update_takes_the_place_of_one_not_read(repo, real_locks, phone, monkeypatch):
    s = _session(repo)
    _on(monkeypatch, "2027-01-09")
    dependencies.check_dependencies(s)
    (repo / "runner" / "node" / ".node-version").write_text("26.15.0\n")
    git(repo, "commit", "-aqm", "an older Node")
    _on(monkeypatch, "2027-01-11")
    dependencies.check_dependencies(s)
    [item] = _updates(repo)
    assert item["subject"] == "2027-01-11T09:00:00+00:00"
    assert item["text"] == "Node 26.15.0 → 26.15.1. Every check passed on them."


def test_a_week_that_changes_nothing_says_nothing(repo, real_locks, phone, monkeypatch):
    s = _session(repo)
    _on(monkeypatch, "2027-01-09")
    dependencies.check_dependencies(s)
    assert s.db is not None
    metrics.resolve_machine_items(s.db, dependencies.UPDATES, "2027-01-09T10:00:00+00:00")
    _on(monkeypatch, "2027-01-11")
    dependencies.check_dependencies(s)
    assert _updates(repo) == []
    assert len(phone) == 1


def test_a_long_update_names_the_first_eight_and_counts_the_rest(repo, world):
    head = git(repo, "rev-parse", "main").strip()
    before, _ = _locks({f"p{n}": "1.0" for n in range(1, 10)}, {})
    after, _ = _locks({f"p{n}": "1.1" for n in range(1, 9)} | {"new": "2.0"}, {})
    for text in (before, after):
        (repo / "uv.lock").write_text(text)
        git(repo, "commit", "-aqm", "a lock")
    said = dependencies.what_changed(Git(repo), "main~1", "main")
    # the new one and the one gone come in their place by name
    assert said.startswith("new 2.0 (new), p1 1.0 → 1.1, p2 1.0 → 1.1")
    assert said.endswith("p7 1.0 → 1.1 and 2 more packages")
    # a lock that can't be read never stops the update
    assert "fastapi" not in dependencies.what_changed(Git(repo), head, "main")
