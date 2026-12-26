"""F204 D11: a newer Softfield is said, never installed by itself. No test asks GitHub:
``conftest.py`` blocks the command, and ``_Git`` stands for it here (one test asks a repo of
its own, by its address on this disk)."""

import json
from datetime import timedelta
from importlib import metadata
from types import SimpleNamespace

import pytest

from runner import cli, loop, metrics, procs, runs, self_update, session
from tests.runner.conftest import git
from tests.runner.test_loop import _config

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
