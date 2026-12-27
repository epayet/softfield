"""A sign-off pushes the milestone (ADR 42), against real bare repos."""

import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from runner import push
from runner.procs import run_bounded
from tests.runner.conftest import git

FAKE_KEY = "sk-ant-" + "abcdefghij0123456789"


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    return bare


@pytest.fixture
def work(tmp_path: Path, remote: Path) -> Path:
    repo = tmp_path / "work"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "t@example.com")
    git(repo, "config", "user.name", "Test")
    git(repo, "remote", "add", "origin", str(remote))
    _commit(repo, "first.txt", "one\n")
    return repo


def _commit(repo: Path, name: str, text: str) -> str:
    (repo / name).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", name)
    return git(repo, "rev-parse", "HEAD").strip()


def _on_remote(bare: Path, ref: str) -> str | None:
    found = subprocess.run(
        ["git", "rev-parse", "--verify", "-q", ref], cwd=bare, capture_output=True, text=True
    )
    return found.stdout.strip() if found.returncode == 0 else None


def test_a_sign_off_pushes_exactly_that_commit_and_its_tag(work: Path, remote: Path):
    signed = _commit(work, "a.txt", "a\n")
    git(work, "tag", "f1-done")
    _commit(work, "later.txt", "merged after the sign-off\n")
    git(work, "branch", "task/f2-01")
    git(work, "tag", "f2-start")
    assert push.push_signed_off(work, "origin") == push.Outcome(("f1-done",))
    assert _on_remote(remote, "refs/heads/main") == signed  # later work waits for its sign-off
    assert _on_remote(remote, "refs/tags/f1-done") == signed
    assert _on_remote(remote, "refs/heads/task/f2-01") is None
    assert _on_remote(remote, "refs/tags/f2-start") is None


def test_nothing_signed_off_pushes_nothing(work: Path, remote: Path):
    assert push.push_signed_off(work, "origin") == push.Outcome()
    assert _on_remote(remote, "refs/heads/main") is None


def test_several_go_oldest_first_and_a_second_round_changes_nothing(work: Path, remote: Path):
    _commit(work, "a.txt", "a\n")
    git(work, "-c", "user.name=T", "tag", "f1-done")
    last = _commit(work, "b.txt", "b\n")
    git(work, "tag", "f2-done")
    assert set(push.push_signed_off(work, "origin").pushed) == {"f1-done", "f2-done"}
    assert _on_remote(remote, "refs/heads/main") == last
    assert push.push_signed_off(work, "origin") == push.Outcome()


def test_an_older_tag_goes_alone_when_main_is_already_past_it(work: Path, remote: Path):
    older = _commit(work, "a.txt", "a\n")
    newer = _commit(work, "b.txt", "b\n")
    git(work, "tag", "f2-done")
    push.push_signed_off(work, "origin")
    git(work, "tag", "f1-done", older)
    assert push.push_signed_off(work, "origin").pushed == ("f1-done",)
    assert _on_remote(remote, "refs/heads/main") == newer
    assert _on_remote(remote, "refs/tags/f1-done") == older


def test_a_remote_that_moved_apart_stops_it_and_nothing_is_forced(
    work: Path, remote: Path, tmp_path: Path
):
    _commit(work, "a.txt", "a\n")
    git(work, "tag", "f1-done")
    push.push_signed_off(work, "origin")
    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", str(remote), str(other)], check=True)
    git(other, "config", "user.email", "o@example.com")
    git(other, "config", "user.name", "Other")
    theirs = _commit(other, "theirs.txt", "theirs\n")
    git(other, "push", "-q", "origin", "main")
    _commit(work, "b.txt", "b\n")
    git(work, "tag", "f2-done")
    outcome = push.push_signed_off(work, "origin")
    assert outcome.pushed == () and "moved apart" in outcome.held and "f2-done" in outcome.held
    assert _on_remote(remote, "refs/heads/main") == theirs
    assert _on_remote(remote, "refs/tags/f2-done") is None


def test_a_project_on_master_pushes_master_and_never_a_main(work: Path, remote: Path):
    """F121 D1: only the project's own main branch goes."""
    git(work, "branch", "-m", "master")
    (work / ".softfield").mkdir()
    signed = _commit(work, ".softfield/project.toml", '[project]\nmain = "master"\n')
    git(work, "tag", "f1-done")
    assert push.push_signed_off(work, "origin") == push.Outcome(("f1-done",))
    assert _on_remote(remote, "refs/heads/master") == signed
    assert _on_remote(remote, "refs/heads/main") is None
    git(work, "commit", "-q", "--amend", "-m", "history rewritten here")
    git(work, "tag", "f2-done")
    outcome = push.push_signed_off(work, "origin")
    assert "origin's master has moved apart" in outcome.held
    assert _on_remote(remote, "refs/heads/master") == signed


def test_a_key_holds_the_push_and_is_never_named(work: Path, remote: Path):
    _commit(work, "config.py", f'KEY = "{FAKE_KEY}"\n')
    _commit(work, "fine.py", "x = 1\n")  # gone from the tip's change wouldn't matter: history goes
    git(work, "tag", "f1-done")
    outcome = push.push_signed_off(work, "origin")
    assert outcome.pushed == () and "config.py:1" in outcome.held
    assert FAKE_KEY not in outcome.held
    assert _on_remote(remote, "refs/heads/main") is None


def test_a_key_removed_in_a_later_commit_still_holds_it(work: Path):
    _commit(work, "config.py", f'KEY = "{FAKE_KEY}"\n')
    _commit(work, "config.py", "KEY = None\n")
    git(work, "tag", "f1-done")
    assert "config.py:1" in push.push_signed_off(work, "origin").held


def test_the_notification_topic_holds_it_too(work: Path):
    _commit(work, "notes.md", "the topic is abcdef123456\n")
    git(work, "tag", "f1-done")
    outcome = push.push_signed_off(work, "origin", topic="abcdef123456")
    assert "notes.md:1" in outcome.held and "abcdef123456" not in outcome.held


@pytest.mark.parametrize(
    ("name", "bad"),
    [
        (".env", True),
        ("app/.env.local", True),
        (".env.example", False),
        ("db.sqlite3", True),
        ("server.pem", True),
        ("environment.py", False),
        ("tests/fixtures/probes/claude-stream.jsonl", False),
    ],
)
def test_a_risky_file_name_is_named(name: str, bad: bool):
    diff = f"+++ b/{name}\n@@ -0,0 +1 @@\n+x\n"
    assert bool(push.secret_problems(diff, None)) is bad


def test_a_remote_that_doesnt_answer_is_a_failure_to_try_again(work: Path, tmp_path: Path):
    git(work, "remote", "set-url", "origin", str(tmp_path / "gone.git"))
    _commit(work, "a.txt", "a\n")
    git(work, "tag", "f1-done")
    outcome = push.push_signed_off(work, "origin")
    assert outcome.failed and not outcome.held and outcome.pushed == ()
    git(work, "remote", "set-url", "origin", str(tmp_path / "remote.git"))
    assert push.push_signed_off(work, "origin").pushed == ("f1-done",)  # no state to clear


def test_origin_being_set_is_what_turns_pushing_on(work: Path):
    """The owner, 2026-11-02: if the origin is set, push; otherwise don't."""
    assert push.remote_of(work) == "origin"
    git(work, "remote", "remove", "origin")
    assert push.remote_of(work) is None


@pytest.fixture
def pushed(work: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """The one commit ``origin/main`` has. This machine's git settings, which can rewrite an
    address, are left out."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git(work, "push", "-q", "origin", "main")
    return git(work, "rev-parse", "HEAD").strip()


@pytest.mark.parametrize(
    "origin",
    [
        "git@github.com:some-owner/the.repo.git",
        "git@github.com:some-owner/the.repo",
        "ssh://git@github.com/some-owner/the.repo.git",
        "ssh://git@github.com/some-owner/the.repo",
        "https://github.com/some-owner/the.repo.git",
        "https://github.com/some-owner/the.repo",
        "https://github.com/some-owner/the.repo/",
        f"https://{FAKE_KEY}@github.com/some-owner/the.repo.git",
        f"https://someone:{FAKE_KEY}@github.com/some-owner/the.repo",
        f"https://someone@example.com:{FAKE_KEY}@github.com/some-owner/the.repo",
    ],
)
def test_a_pushed_commit_has_its_page_on_github(work: Path, pushed: str, origin: str):
    git(work, "remote", "set-url", "origin", origin)
    page = f"https://github.com/some-owner/the.repo/commit/{pushed}"
    assert push.commit_pages(work, [pushed]) == {pushed: page}


def test_a_commit_made_after_the_last_push_has_no_page(work: Path, pushed: str):
    later = _commit(work, "later.txt", "not pushed\n")
    git(work, "remote", "set-url", "origin", "git@github.com:o/r.git")
    assert set(push.commit_pages(work, [later, pushed]) or {}) == {pushed}
    assert push.commit_pages(work, [later]) == {}


def test_a_project_on_master_is_read_from_origin_master(work: Path, pushed: str):
    git(work, "branch", "-m", "master")
    (work / ".softfield").mkdir()
    signed = _commit(work, ".softfield/project.toml", '[project]\nmain = "master"\n')
    git(work, "push", "-q", "origin", "master")
    git(work, "remote", "set-url", "origin", "git@github.com:o/r.git")
    assert set(push.commit_pages(work, [signed]) or {}) == {signed}


@pytest.mark.parametrize(
    "origin",
    [
        "https://github.com.example.org/o/r.git",
        "git@github.com.example.org:o/r.git",
        "ssh://git@github.com.example.org/o/r.git",
        "https://github.com@example.org/o/r.git",
        "https://example.org/github.com/o/r.git",
        "https://gitlab.com/o/r.git",
        "https://github.com/o",
        "/srv/git/r.git",
    ],
)
def test_an_origin_that_isnt_github_has_no_pages(work: Path, pushed: str, origin: str):
    git(work, "remote", "set-url", "origin", origin)
    assert push.commit_pages(work, [pushed]) is None


def test_what_git_cant_answer_is_none(work: Path, pushed: str, tmp_path: Path):
    git(work, "remote", "set-url", "origin", "git@github.com:o/r.git")
    assert push.commit_pages(work, [pushed, "0" * 40]) is None  # a commit it doesn't have
    assert push.commit_pages(work, ["--all"]) is None  # never read as an option
    assert push.commit_pages(tmp_path / "gone", [pushed]) is None
    git(work, "update-ref", "-d", "refs/remotes/origin/main")
    assert push.commit_pages(work, [pushed]) is None
    git(work, "remote", "remove", "origin")
    assert push.commit_pages(work, [pushed]) is None


def test_the_pages_cost_the_same_git_calls_for_one_commit_or_ten(work: Path, pushed: str):
    commits = [_commit(work, f"{n}.txt", "x\n") for n in range(10)]
    git(work, "remote", "set-url", "origin", "git@github.com:o/r.git")
    calls: list[str] = []

    def spy(args, cwd, timeout, env=None):
        calls.append(args[1])
        return run_bounded(args, cwd, timeout, env)

    push.commit_pages(work, commits[:1], run=spy)
    one, calls[:] = list(calls), []
    push.commit_pages(work, commits, run=spy)
    assert calls == one == ["remote", "rev-list"]  # local only: no ls-remote, no fetch
    calls.clear()
    assert push.commit_pages(work, [], run=spy) == {}
    assert "rev-list" not in calls


def test_it_says_keeps_failing_only_after_hours(tmp_path: Path):
    now = datetime(2026, 11, 2, 12, tzinfo=UTC)
    assert not push.keeps_failing("", now)
    assert not push.keeps_failing((now - timedelta(hours=1)).isoformat(), now)
    assert push.keeps_failing((now - timedelta(hours=7)).isoformat(), now)
    push.write_memory(tmp_path, push.Memory(("f1-done",), "x"))
    assert push.read_memory(tmp_path) == push.Memory(("f1-done",), "x")
