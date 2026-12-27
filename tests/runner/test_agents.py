from datetime import UTC, datetime

import pytest

from runner import agents, claude
from runner.agents import (
    FAILURE,
    LIMIT,
    TRANSIENT,
    Agent,
    JobResult,
    JobSpec,
    Refusal,
    adapter_for,
    check_commands,
    is_local,
)
from runner.config import Checks

RESETS = datetime(2026, 10, 5, 16, 0, tzinfo=UTC)
LOCAL = Agent("local-m", "opencode", "lmstudio/m", 5)
CLOUD = Agent("ollama-gpt-oss-120b", "opencode", "ollama/gpt-oss:120b-cloud", 6)


def test_the_agents_model_picks_the_provider():
    assert is_local(LOCAL)
    assert not is_local(CLOUD)


def test_a_spec_without_edit_globs_is_read_only():
    assert JobSpec("review", "Review.", timeout=1).read_only
    assert not JobSpec(
        "direction", "Direct.", timeout=1, edit=(".softfield/var/runs/**",)
    ).read_only


def test_a_results_error_is_one_of_three_classes():
    """ADR 15 item 12: every adapter's errors come back as a limit, transient or a failure."""
    assert JobResult(ok=True, text="", duration_s=1.0).error is None
    limited = JobResult(ok=False, text="", duration_s=0.0, refusal=Refusal("seven_day", RESETS))
    assert limited.error == LIMIT
    assert JobResult(ok=False, text="", duration_s=0.0, transient=True).error == TRANSIENT
    assert JobResult(ok=False, text="Tool failed", duration_s=1.0).error == FAILURE


def test_a_harness_names_its_adapter():
    assert adapter_for("claude") is claude.ADAPTER
    with pytest.raises(agents.UnknownHarness, match="nope"):
        adapter_for("nope")


def test_an_adapter_runs_an_agent_and_a_spec(tmp_path, monkeypatch):
    """The protocol every harness follows: ``run(agent, spec, repo, log_path, now)``."""
    seen: list[tuple[str, str, int]] = []

    def run_claude(job, repo, timeout, log_path, now, resume=None):
        seen.append((job.kind, job.model, timeout))
        return JobResult(ok=True, text="done", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    agent = Agent("claude-sonnet", "claude", "sonnet", rating=8)
    adapter: agents.Adapter = adapter_for(agent.harness)
    result = adapter.run(
        agent, JobSpec("checkpoint", "Check.", timeout=7), tmp_path, tmp_path, RESETS
    )
    assert result.text == "done"
    assert seen == [("checkpoint", "sonnet", 7)]


TODAY = ("uv run pytest", "uv run ruff", "uv run mypy", "softfield check-all")


def test_with_no_new_keys_the_check_commands_are_todays_four():
    assert check_commands(Checks()) == TODAY
    assert check_commands(Checks(mypy=("app",))) == TODAY


def test_a_project_in_another_stack_gets_its_own_commands():
    checks = Checks(
        lint=(("npx", "eslint", "."), ("npm", "run", "typecheck")),
        fix=(("npx", "eslint", "--fix"),),
        test=("npx", "vitest", "run"),
    )
    assert check_commands(checks) == (
        "npx vitest",
        "npx eslint",
        "npm run typecheck",
        "softfield check-all",
    )


@pytest.mark.parametrize(
    ("command", "prefix"),
    [
        (("eslint", "."), "eslint"),
        (("python", "-m", "pytest", "-q"), "python -m pytest"),
        (("make", "lint"), "make lint"),
        # a flag before the tool may take a value: nothing shorter than the command is safe
        (("uv", "run", "--with", "x", "pytest"), "uv run --with x pytest"),
        (("bash", "-c", "make test"), "bash -c 'make test'"),  # as a job types it
        # a wrapper alone would allow any command, git's too
        (("env", "CI=1", "npx", "vitest"), "env CI=1 npx vitest"),
        (("timeout", "60", "pytest"), "timeout 60 pytest"),
        (("php", "artisan", "test"), "php artisan"),
    ],
)
def test_a_prefix_never_stops_at_the_launcher(command, prefix):
    assert check_commands(Checks(lint=(), fix=(), test=command))[0] == prefix


@pytest.mark.parametrize(
    "command",
    [
        ("uv", "run"),
        ("uv", "run", "softfield", "check-all"),
        ("softfield",),
        ("softfield", "accept", "7"),
        ("git", "diff", "--check"),
    ],
)
def test_no_project_command_grants_git_or_the_owners_commands(command):
    """A check command that would open them is not granted; check-all still is."""
    granted = check_commands(Checks(lint=(command,), fix=(), test=command, mypy=()))
    assert [c for c in granted if c != "uv run mypy"] == ["softfield check-all"]
