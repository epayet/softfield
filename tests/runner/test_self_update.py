"""F204 D11: a newer Softfield is said, never installed by itself. No test asks GitHub:
``conftest.py`` blocks the command, and ``_Git`` stands for it here (one test asks a repo of
its own, by its address on this disk). Then the checkout Softfield runs from following its own
main (ADR 30 item 5): no test runs the real ``uv`` or ``systemctl``."""

import json
import re
import shutil
from datetime import timedelta
from importlib import metadata
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from runner import cli, loop, metrics, procs, runs, self_update, session, stacks
from runner.procs import Skipped
from tests.runner import test_stacks
from tests.runner.conftest import git
from tests.runner.test_loop import _config

# fixtures of a project with an app: assigned, not imported, so a test's argument isn't a
# redefinition of an import
app, share, docker = test_stacks.app, test_stacks.share, test_stacks.docker

OLD = "0123456789abcdef0123456789abcdef01234567"
NEW = "fedcba9876543210fedcba9876543210fedcba98"
URL = "https://example.invalid/s.git"
LINE = "A newer Softfield is out: run `softfield update`."


def _record(url=URL, commit=OLD, revision=None):
    vcs = {"vcs": "git", "commit_id": commit}
    if revision is not None:
        vcs["requested_revision"] = revision
    return {"url": url, "vcs_info": vcs}


def _install(monkeypatch, record):
    """The package as installed, ``record`` its direct_url.json (a str is written as is)."""
    text = record if record is None or isinstance(record, str) else json.dumps(record)
    package = SimpleNamespace(version="0.1.0", read_text=lambda name: text)
    monkeypatch.setattr("importlib.metadata.distribution", lambda name: package)


class _Git:
    """`git ls-remote` as Softfield runs it: each call kept, and what it answers."""

    def __init__(self, monkeypatch) -> None:
        self.calls: list[tuple[list[str], float, dict[str, str]]] = []
        self.answers({"HEAD": NEW})
        monkeypatch.setattr(self_update, "run_bounded", self._run)

    def answers(self, refs: dict[str, str], code: int | None = 0) -> None:
        out = "".join(f"{sha}\t{ref}\n" for ref, sha in refs.items())
        self.result: tuple[int | None, str, str] = (code, out, "")

    def _run(self, args, cwd, timeout, env=None):
        self.calls.append((args, timeout, dict(env)))
        return self.result


@pytest.fixture
def remote(monkeypatch) -> _Git:
    return _Git(monkeypatch)


@pytest.fixture
def bare(tmp_path, monkeypatch, capsys):
    """A bare `softfield`, and the lines it says."""
    machine = tmp_path / "factory.toml"
    machine.write_text(f'[metrics]\ndb = "{tmp_path / "m.sqlite"}"\n')
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))
    monkeypatch.chdir(tmp_path)

    def say() -> list[str]:
        assert cli.main([]) == 0
        out: str = capsys.readouterr().out
        return out.splitlines()

    return say


def test_an_install_that_is_behind_is_told_after_its_version(monkeypatch, remote, bare):
    _install(monkeypatch, _record())
    lines = bare()
    assert lines[0].startswith("Softfield 0.1.0 on 012345678")
    assert lines[1] == LINE
    [(args, timeout, env)] = remote.calls
    assert args == ["git", "ls-remote", "--", URL, "HEAD"]
    assert timeout == 5
    assert env["GIT_TERMINAL_PROMPT"] == "0" and env["GIT_ASKPASS"] == ""
    assert env["GCM_INTERACTIVE"] == "never" and "BatchMode=yes" in env["GIT_SSH_COMMAND"]


def test_up_to_date_nothing_is_said(monkeypatch, remote, bare):
    _install(monkeypatch, _record())
    remote.answers({"HEAD": OLD, "refs/remotes/origin/HEAD": NEW})
    assert LINE not in bare()


@pytest.mark.parametrize(
    ("revision", "refs", "newer"),
    [
        ("main", {"refs/heads/main": NEW}, True),
        ("main", {"refs/heads/a/main": NEW, "refs/heads/main": OLD}, False),
        ("v1", {"refs/tags/v1": NEW, "refs/tags/v1^{}": OLD}, False),  # an annotated tag
        ("v1", {"refs/tags/v1": NEW}, True),
        ("refs/heads/next", {"refs/heads/next": NEW}, True),
        (OLD, {}, False),  # pinned to a commit: nothing answers to it
    ],
)
def test_the_revision_asked_for_is_the_one_compared(
    monkeypatch, remote, bare, revision, refs, newer
):
    _install(monkeypatch, _record(revision=revision))
    remote.answers(refs)
    assert (LINE in bare()) is newer
    [(args, _, _)] = remote.calls
    assert args == ["git", "ls-remote", "--", URL, revision, f"{revision}^{{}}"]


@pytest.mark.parametrize("code", [128, None], ids=["offline", "too slow"])
def test_a_failed_ask_says_nothing(monkeypatch, remote, bare, code):
    _install(monkeypatch, _record())
    remote.answers({"HEAD": NEW}, code=code)
    assert LINE not in bare()


def test_with_no_git_nothing_is_said_and_nothing_fails(monkeypatch, bare):
    _install(monkeypatch, _record())

    def missing(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(self_update, "run_bounded", missing)
    assert LINE not in bare()


@pytest.mark.parametrize(
    "record",
    [
        None,
        "not json",
        "[1]",
        '{"url": "u", "vcs_info": 3}',
        {"url": URL, "vcs_info": {"vcs": "git"}},
        {"vcs_info": {"commit_id": OLD}},
        {"url": "file:///s", "dir_info": {"editable": True}},
        {"url": "file:///s", "dir_info": {}},
        {"url": URL, "vcs_info": {"vcs": "hg", "commit_id": OLD}},
    ],
    ids=["none", "garbled", "a list", "odd", "no commit", "no url", "editable", "folder", "hg"],
)
def test_no_other_install_asks_the_network(monkeypatch, remote, bare, record):
    _install(monkeypatch, record)
    assert LINE not in bare()
    assert remote.calls == []


def test_with_no_package_record_nothing_is_asked(monkeypatch, remote, bare):
    def missing(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr("importlib.metadata.distribution", missing)
    assert LINE not in bare() and remote.calls == []


def test_the_version_never_asks_the_network(monkeypatch, remote, bare, capsys):
    _install(monkeypatch, _record())
    assert cli.main(["--version"]) == 0
    assert capsys.readouterr().out == "Softfield 0.1.0 on 012345678\n"
    assert remote.calls == []


def test_a_real_git_answers_for_an_address(repo, tmp_path, monkeypatch):
    monkeypatch.setattr(self_update, "run_bounded", procs.run_bounded)
    head = git(repo, "rev-parse", "HEAD").strip()
    url = repo.as_uri()
    for revision in (None, "main"):
        _install(monkeypatch, _record(url=url, commit=head, revision=revision))
        assert not self_update.newer()
        _install(monkeypatch, _record(url=url, commit=OLD, revision=revision))
        assert self_update.newer()


def _session(repo, **changes) -> session.Session:
    from dataclasses import replace

    s = runs.open_session(replace(_config(repo), **changes))
    assert s.db is not None
    return s


def test_the_run_says_it_once_a_utc_day_for_the_machine(
    repo, fake_clock, monkeypatch, remote, capsys
):
    _install(monkeypatch, _record())
    s = _session(repo)
    self_update.check_newer(s)
    self_update.check_newer(s)
    self_update.check_newer(_session(repo, name="other"))
    assert capsys.readouterr().out.count(LINE) == 1 and len(remote.calls) == 1
    fake_clock[0] += timedelta(days=1)
    self_update.check_newer(s)
    assert capsys.readouterr().out.count(LINE) == 1 and len(remote.calls) == 2


def test_a_failure_never_stops_the_run(repo, fake_clock, monkeypatch, capsys):
    _install(monkeypatch, _record())
    s = _session(repo)

    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(metrics, "once", broken)
    self_update.check_newer(s)
    out = capsys.readouterr().out
    assert LINE not in out and "RuntimeError" in out


def test_the_queue_asks_at_its_pick(repo, fake_clock, monkeypatch, remote, capsys):
    _install(monkeypatch, _record())
    monkeypatch.setattr(loop, "check_newer", self_update.check_newer)  # conftest's stand-in
    assert loop.work_queue(_session(repo), wait=False) is False
    assert capsys.readouterr().out.count(LINE) == 1


# --- following Softfield's own main (ADR 30 item 5) ------------------------------------------


def test_live_follows_softfields_main_and_nothing_else(repo, tmp_path, monkeypatch):
    """ADR 30 item 5: the runner runs from `live`, a detached checkout of Softfield's main; a
    merge moves it there, so the restart runs the new code. Another project's main never does."""
    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    assert not self_update.update_live(repo)
    (repo / "runner").mkdir()
    (repo / "runner" / "x.py").write_text("X = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a merge")
    assert self_update.update_live(repo)
    assert git(live, "rev-parse", "HEAD") == git(repo, "rev-parse", "main")
    assert (live / "runner" / "x.py").is_file()
    assert not self_update.update_live(repo)
    other = tmp_path / "other"
    other.mkdir()
    git(other, "init", "-q", "-b", "main")
    git(other, "commit", "-q", "--allow-empty", "-m", "init")
    assert not self_update.update_live(other)
    assert not self_update.update_live(live)  # run from its own work tree: nothing to follow


def test_live_reinstalls_only_when_a_merge_changes_its_dependencies(repo, tmp_path, monkeypatch):
    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    reinstalled: list[Path] = []
    monkeypatch.setattr(self_update, "_reinstall", reinstalled.append)
    for name, text in (("runner.py", "X = 1\n"), ("pyproject.toml", "[project]\n")):
        (repo / name).write_text(text)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", name)
        assert self_update.update_live(repo)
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
        monkeypatch.setattr(self_update, "run_bounded", self._run)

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
        return self_update.update_live(self.repo)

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
    monkeypatch.setattr("runner.self_update.tempfile.TemporaryDirectory", full)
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


def test_live_knows_the_softfield_repo_it_follows(repo, tmp_path, monkeypatch):
    """`softfield update` (ADR 30 item 5): the repo live follows, where runs merge."""
    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    assert self_update.softfield_repo() == repo
    monkeypatch.setattr("runner.config.HOME", repo)
    assert self_update.softfield_repo() is None  # run from the work tree itself
    monkeypatch.setattr("runner.config.HOME", tmp_path / "not-a-repo")
    assert self_update.softfield_repo() is None


def test_a_softfield_merge_moves_live_and_restarts_when_its_job_ends(repo, tmp_path, monkeypatch):
    """The owner, 2026-10-14: the factory updates at the end of its own work, not at the
    start of the next one; `work_queue` asks `_new_code` as each job ends."""
    from types import SimpleNamespace

    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    monkeypatch.setattr(session, "set_activity", lambda s, what: None)
    s = SimpleNamespace(repo=repo, report=SimpleNamespace(notes=[]))
    code = self_update._runner_code(repo)
    assert not self_update._new_code(s, code)  # type: ignore[arg-type]
    (repo / "runner").mkdir()
    (repo / "runner" / "x.py").write_text("X = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "the job's merge")
    assert self_update._new_code(s, code)  # type: ignore[arg-type]
    assert git(live, "rev-parse", "HEAD") == git(repo, "rev-parse", "main")
    assert s.report.notes == [self_update.RESTART_NOTE]


def test_the_code_a_process_runs_on_is_fingerprinted_once(repo, tmp_path, monkeypatch):
    """2026-10-14: `run_projects` calls `work_queue` again each round; fingerprinting at each
    call compared live's new code with itself, and the runner ran an hour on the old one."""
    live = tmp_path / "live"
    git(repo, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr("runner.config.HOME", live)
    started = self_update.code_at_start(repo)
    (repo / "runner").mkdir()
    (repo / "runner" / "x.py").write_text("X = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "merged between two turns")
    assert self_update.update_live(repo)  # another turn moved live
    assert self_update.code_at_start(repo) == started  # the next turn still knows the old code
    assert self_update._runner_code(repo) != started  # so it restarts


def test_the_runner_leaves_projects_without_run_and_softfield_alone(app, share, docker):
    (app / ".softfield" / "project.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    self_update._follow_main(app)
    assert docker.calls == []
    assert stacks.stack_for(app) is None


def test_the_runners_follow_never_raises(app, share, monkeypatch):
    def broken(repo):
        raise RuntimeError("bad toml")

    monkeypatch.setattr(stacks, "stack_for", broken)
    self_update._follow_main(app)
