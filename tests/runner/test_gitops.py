import pytest

from runner.agents import Agent
from runner.config import ConfigError, _agent
from runner.gitops import FALLBACK_IDENTITY, Git, co_author, parse_trailers, with_trailers
from tests.runner.conftest import git as run_git


def test_branch_diff_and_merge(repo):
    git = Git(repo)
    assert git.current_branch() == "main" and git.is_clean()
    git.fresh_branch("task/x", "main")
    (repo / "coucou" / "thing.py").write_text("def thing() -> int:\n    return 1\n")
    (repo / "coucou" / "new.py").write_text("A = 1\n")
    assert git.commit_all("wip")
    assert not git.commit_all("nothing")
    assert git.changed_files("main") == ["coucou/new.py", "coucou/thing.py"]
    assert git.diff_size("main") == 3  # one line replaced (1+1) + one new line
    assert git.exists_at("main", "coucou/thing.py")
    assert not git.exists_at("main", "coucou/new.py")
    git.squash_merge("task/x", "main", "task x")
    assert git.current_branch() == "main"
    assert (repo / "coucou" / "new.py").is_file()


def test_a_squash_merge_takes_what_closes_it_into_the_same_commit(repo):
    git = Git(repo)
    ticket = repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
    done = repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md"
    ticket.write_text("Make the thing work.\n")
    git.commit_all("add the ticket")
    head = git.head()
    git.fresh_branch("task/x", "main")
    (repo / "coucou" / "new.py").write_text("A = 1\n")
    git.commit_all("wip")

    def close():
        git.move(ticket, done)
        done.write_text(done.read_text() + "result: done\n")
        return done

    sha = git.squash_merge("task/x", "main", "task x", close)
    assert git.run("rev-parse", "main~1").strip() == head  # one commit
    assert sha == git.head() and git.is_clean()
    assert git.exists_at(sha, "coucou/new.py")
    assert git.run("show", f"{sha}:.softfield/tasks/done/m1-01-thing.md").endswith("result: done\n")
    assert not git.exists_at(sha, ".softfield/tasks/ready/m1-01-thing.md")


@pytest.mark.parametrize("folder", ["ready", "escalated"])
@pytest.mark.parametrize(
    "length", [1, 40]
)  # git reads the move as a delete and an add, or a rename
def test_a_commits_size_leaves_out_its_own_tickets_move(repo, folder, length):
    """F453 D2: the savings are counted from it, so the move and the footer count nothing."""
    git = Git(repo)
    tasks = repo / ".softfield" / "tasks"
    ticket = tasks / folder / "m1-01-thing.md"
    ticket.write_text("".join(f"line {n}\n" for n in range(length)))
    git.commit_all("add the ticket")
    git.move(ticket, tasks / "done" / ticket.name)
    with (tasks / "done" / ticket.name).open("a") as fh:
        fh.write("".join(f"footer {n}\n" for n in range(6)))
    (repo / "coucou" / "new.py").write_text("A = 1\n")
    (repo / ".softfield" / "developer.md").write_text("a note\n")  # counts, as before
    (tasks / "ready" / "m1-02-next.md").write_text("another ticket\n")  # so does this one
    git.commit_all(with_trailers("M1: thing", agent="local-model", task="m1-01-thing"))
    assert git.commit_size(git.head()) == 3


def test_a_commit_with_no_task_trailer_counts_every_file(repo):
    (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").write_text("a\nb\n")
    git = Git(repo)
    git.commit_all("the owner's")
    assert git.commit_size(git.head()) == 2


def test_fresh_branch_resets_and_cleans(repo):
    git = Git(repo)
    git.fresh_branch("task/x", "main")
    (repo / "coucou" / "thing.py").write_text("changed\n")
    git.commit_all("wip")
    (repo / "stray.txt").write_text("untracked\n")
    git.fresh_branch("task/x", "main")
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    assert not (repo / "stray.txt").exists()


def test_trailers_round_trip():
    message = with_trailers(
        "m2-01: do it\n\nBody.", agent="local-model", task="m2-01", attempts="2"
    )
    assert message.endswith("\n\nAgent: local-model\nTask: m2-01\nAttempts: 2")
    assert parse_trailers(message) == {"Agent": "local-model", "Task": "m2-01", "Attempts": "2"}
    assert parse_trailers("plain subject\n\nJust prose: not a trailer paragraph.") == {}


def test_local_model_commits_are_attributed_and_listed(repo):
    git = Git(repo)
    run_git(repo, "tag", "base")
    # A pre-A4 merge: no trailer, recognised by its body.
    (repo / "coucou" / "old.py").write_text("A = 1\n")
    git.commit_all(
        "m1-01-old: old\n\nImplemented by the local model (m) via the runner in 3 attempt(s)."
    )
    # An owner commit is never listed.
    (repo / "notes.txt").write_text("owner\n")
    git.commit_all("owner edit")
    # A post-A4 merge.
    git.fresh_branch("task/x", "main")
    (repo / "coucou" / "new.py").write_text("B = 1\nC = 2\n")
    git.commit_all("wip")
    message = with_trailers(
        "m2-01-new: new", by=QWEN, agent="local-model", task="m2-01-new", attempts="1"
    )
    sha = git.squash_merge("task/x", "main", message)
    assert sha == git.head()
    # F312 D3: the owner authors and commits it; the model is its co-author
    assert run_git(repo, "log", "-1", "--format=%an|%cn").strip() == "Test|Test"
    found = git.local_model_commits("base")
    assert [(c.task, c.attempts, c.size) for c in found] == [
        ("m1-01-old", "3", 1),
        ("m2-01-new", "1", 2),
    ]
    assert found[1].sha == sha and found[1].author == QWEN_LINE
    assert found[0].author == "Test"  # no co-author: its git author


# The machine's agents as `[agents]` declares them (F312 D3)
QWEN = Agent("local-qwen3.6-35b-a3b", "opencode", "lmstudio/qwen/qwen3.6-35b-a3b", 5)
QWEN_LINE = "qwen/qwen3.6-35b-a3b (local) <local-qwen3.6-35b-a3b@softfield.invalid>"


def test_an_agents_co_author_line():
    assert co_author(QWEN) == QWEN_LINE
    assert co_author(Agent("claude-opus", "claude", "opus", 9)) == (
        "Claude Opus <noreply@anthropic.com>"
    )
    assert co_author(Agent("claude-sonnet", "claude", "sonnet", 7)) == (
        "Claude Sonnet <noreply@anthropic.com>"
    )
    assert co_author(Agent("copilot-auto", "copilot", "auto", 6)) == (
        "Copilot <198982749+Copilot@users.noreply.github.com>"
    )
    cloud = Agent("ollama-gpt-oss-120b", "opencode", "ollama/gpt-oss:120b-cloud", 5)
    assert co_author(cloud) == "gpt-oss:120b-cloud (cloud) <ollama-gpt-oss-120b@softfield.invalid>"
    own = Agent("claude-opus", "claude", "opus", 9, co_author="Me Bot <me@example.org>")
    assert co_author(own) == "Me Bot <me@example.org>"  # as written


def test_an_agents_own_co_author_is_read_from_its_agents_entry():
    table = {"harness": "claude", "model": "opus", "rating": 9}
    assert _agent("claude-opus", table).co_author == ""
    own = _agent("claude-opus", {**table, "co_author": "Me Bot <me@example.org>"})
    assert co_author(own) == "Me Bot <me@example.org>"
    for wrong in ("Me Bot", "Me <a@b>\nAgent: x", 3):
        with pytest.raises(ConfigError, match="co_author"):
            _agent("claude-opus", {**table, "co_author": wrong})


def test_a_co_author_is_a_trailer_beside_the_others():
    message = with_trailers("m2-01: do it", by=QWEN, agent="local-model", task="m2-01")
    assert message.endswith(f"\n\nAgent: local-model\nTask: m2-01\nCo-Authored-By: {QWEN_LINE}")
    assert parse_trailers(message) == {
        "Agent": "local-model",
        "Task": "m2-01",
        "Co-Authored-By": QWEN_LINE,
    }
    assert "Co-Authored-By" not in with_trailers("F312 planted", agent="runner")


def test_the_fallback_identity_only_where_git_has_none(repo, tmp_path, monkeypatch):
    assert Git(repo).identity() == ()  # the repo's own user: the owner's
    bare = tmp_path / "bare"
    bare.mkdir()
    run_git(bare, "init", "-q")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "none"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name in (
        "GIT_AUTHOR_NAME",
        "GIT_AUTHOR_EMAIL",
        "GIT_COMMITTER_NAME",
        "GIT_COMMITTER_EMAIL",
    ):
        monkeypatch.delenv(name, raising=False)
    run_git(bare, "config", "user.useConfigOnly", "true")
    assert Git(bare).identity() == FALLBACK_IDENTITY


def test_the_runners_commits_skip_the_pre_commit_hook(repo):
    hooks = repo / "hooks"
    hooks.mkdir()
    (hooks / "pre-commit").write_text("#!/bin/sh\nexit 1\n")
    (hooks / "pre-commit").chmod(0o755)
    run_git(repo, "config", "core.hooksPath", "hooks")
    (repo / "coucou" / "thing.py").write_text("X = 1\n")
    assert Git(repo).commit_all("runner: a commit the hook would refuse")
