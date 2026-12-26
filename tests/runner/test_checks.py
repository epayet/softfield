"""`runner check-all`: every check, one command, a non-zero exit on any failure (ADR 12)."""

from pathlib import Path

import pytest

from runner import checks, gates
from tests.runner.conftest import write_task


def _fake_exec(results: dict[str, int], calls: list[list[str]]):
    def run(repo: Path, args: list[str], timeout: int) -> tuple[int | None, str]:
        calls.append(args)
        key = " ".join(args[2:4])
        return results.get(key, 0), f"output of {key}"

    return run


def test_every_check_runs_and_failures_are_all_reported(repo: Path, monkeypatch):
    calls: list[list[str]] = []
    monkeypatch.setattr(checks, "_exec", _fake_exec({"ruff check": 1, "mypy coucou": 1}, calls))
    monkeypatch.setattr(checks, "_i18n_problems", lambda repo, timeout: [])
    results = checks.check_all(repo, 60)
    assert [r.name for r in results] == [
        "lint",
        "mypy",
        "translations",
        "layout",
        "size",
        "imports",
        "tests",
        "e2e",
    ]
    assert [r.name for r in results if not r.ok] == ["lint", "mypy"]
    assert calls[-1][:3] == ["uv", "run", "pytest"]


def test_with_no_commands_named_check_all_runs_ruff_and_pytest(repo: Path, monkeypatch):
    """F121 D2: the projects already here change nothing. The fixes go first, in their order,
    and one that fails is no failure."""
    calls: list[list[str]] = []
    failing_fixes = {"ruff check": 1, "ruff format": 1}
    monkeypatch.setattr(checks, "_exec", _fake_exec(failing_fixes, calls))
    checks.check_all(repo, 60, fix=True, only=["tests"])
    ruff = ["uv", "run", "ruff"]
    assert calls[:2] == [
        [*ruff, "check", "--fix", "--force-exclude", "."],
        [*ruff, "format", "--force-exclude", "."],
    ]
    assert calls[2][:6] == ["uv", "run", "pytest", "-q", "-p", "no:cacheprovider"]
    assert calls[2][6:8] == ["tests/unit", "tests/integration"] and len(calls) == 3
    calls.clear()
    checks.check_all(repo, 60, only=["lint"])
    assert calls == [[*ruff, "check", "."], [*ruff, "format", "--check", "."]]


def test_check_all_runs_the_projects_own_commands(repo: Path, monkeypatch):
    (repo / ".softfield" / "project.toml").write_text(
        '[checks]\nlint = [["lint-a"], ["lint-b"], ["lint-c"]]\n'
        'fix = [["fix-a", "-w"], ["fix-b"]]\ntest = ["vitest", "run"]\ntest_dirs = ["src"]\n'
    )
    calls: list[list[str]] = []

    def run(repo: Path, args: list[str], timeout: int) -> tuple[int | None, str]:
        calls.append(args)
        return int(args[0] in {"lint-a", "lint-c"}), f"{args[0]} said"

    monkeypatch.setattr(checks, "_exec", run)
    [lint, tests] = checks.check_all(repo, 60, fix=True, only=["lint", "tests"])
    assert calls == [
        *(["fix-a", "-w", "."], ["fix-b", "."]),
        *(["lint-a"], ["lint-b"], ["lint-c"]),
        ["vitest", "run", "src"],
    ]
    # Every failure is reported, and only the failures
    assert (lint.ok, lint.output, tests.ok) == (False, "lint-a said\nlint-c said", True)


def test_a_projects_failing_lint_fails_the_lint_check_whatever_ruff_would_say(repo: Path):
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[checks]\nlint = [["sh", "-c", "exit 1"]]\n')
    assert [(r.name, r.ok) for r in checks.check_all(repo, 60, only=["lint"])] == [("lint", False)]
    toml.write_text('[checks]\nlint = [["sh", "-c", "exit 0"]]\n')
    assert [(r.name, r.ok) for r in checks.check_all(repo, 60, only=["lint"])] == [("lint", True)]


def test_other_queued_tasks_tests_run_too(repo: Path, monkeypatch):
    """ADR 21: every test file on main is checked, whatever the queue holds."""
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-mine")
    other = write_task(repo / ".softfield" / "tasks" / "ready", "m1-02-other")
    other.write_text(other.read_text().replace("tests/unit/test_thing.py", "tests/unit/test_x.py"))
    calls: list[list[str]] = []
    monkeypatch.setattr(checks, "_exec", _fake_exec({}, calls))
    monkeypatch.setattr(checks, "_i18n_problems", lambda repo, timeout: [])
    checks.check_all(repo, 60, task_id="m1-01-mine")
    assert not [arg for arg in calls[-1] if arg.startswith("--ignore")]


def test_a_tasks_own_tests_run_even_when_another_queued_task_lists_them(repo: Path, monkeypatch):
    """f1-33: f1's lead tickets listed existing files that other queued tickets also listed,
    and no gate ran them."""
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-mine")
    write_task(
        repo / ".softfield" / "tasks" / "ready", "m1-02-other"
    )  # lists tests/unit/test_thing.py too
    lead = write_task(repo / ".softfield" / "tasks" / "ready", "m1-03-lead")
    lead.write_text(
        lead.read_text()
        .replace("milestone: 1\n", "milestone: 1\nagent: lead\n")
        .replace("tests/unit/test_thing.py", "tests/unit/test_lead.py")
    )
    calls: list[list[str]] = []
    monkeypatch.setattr(checks, "_exec", _fake_exec({}, calls))
    monkeypatch.setattr(checks, "_i18n_problems", lambda repo, timeout: [])
    checks.check_all(repo, 60, task_id="m1-01-mine")
    assert not [arg for arg in calls[-1] if arg.startswith("--ignore=")]


def test_only_runs_the_checks_it_names(repo: Path, monkeypatch):
    """F106 D5: the runner runs on main only the checks a lead ticket failed."""
    calls: list[list[str]] = []
    monkeypatch.setattr(checks, "_exec", _fake_exec({"ruff check": 1}, calls))

    def translations(repo: Path, timeout: int) -> list[str]:
        raise AssertionError("translations ran")

    monkeypatch.setattr(checks, "_i18n_problems", translations)
    monkeypatch.setattr(checks, "layout_problems", lambda repo: ["tests/stray_tmp.py"])
    results = checks.check_all(repo, 60, only=["layout", "lint"])
    assert [(r.name, r.ok) for r in results] == [("lint", False), ("layout", False)]
    assert [call[2] for call in calls] == ["ruff", "ruff"]


def test_check_all_fails_on_a_file_over_the_projects_limit(repo: Path):
    """ADR 55 item 1: the `size` check is the gate's own."""
    (repo / ".softfield" / "project.toml").write_text("[checks]\nmax_lines = 1\n")
    [size] = checks.check_all(repo, 60, only=["size"])
    assert (size.name, size.ok) == ("size", False)
    assert "coucou/thing.py: 2 lines, over the limit of 1" in size.output


def test_check_all_fails_on_an_own_import_inside_a_function(repo: Path):
    """ADR 55 item 4: the `imports` check is the gate's own."""
    (repo / ".softfield" / "project.toml").write_text("[checks]\nimports_at_top = true\n")
    (repo / "coucou" / "thing.py").write_text("def f():\n    import coucou\n")
    [imports] = checks.check_all(repo, 60, only=["imports"])
    assert (imports.name, imports.ok) == ("imports", False)
    assert "coucou/thing.py:2: imports coucou inside a function" in imports.output


@pytest.mark.parametrize(
    ("name", "setting", "better"),
    [
        ("size", "max_lines = 1", 'max_lines = 900\nover_limit = ["coucou/thing.py"]'),
        (
            "imports",
            "imports_at_top = true",
            'imports_at_top = true\nimports_in_functions = {"coucou/thing.py" = 2}',
        ),
    ],
)
def test_a_structure_failure_tells_the_job_to_leave_it(repo: Path, name, setting, better):
    """F303 review: a developer is told to fix what check-all reports, and has no retry to read
    the gate's hint in. A number to lower is for whoever reads it to fix."""
    (repo / "coucou" / "thing.py").write_text("def f():\n    import coucou\n")
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(f"[checks]\n{setting}\n")
    [worse] = checks.check_all(repo, 60, only=[name])
    assert not worse.ok and worse.output.splitlines()[-1] == gates.HINTS[name]
    assert gates.HINTS[name].startswith("Leave this check failing. Don't ")
    toml.write_text(f"[checks]\n{better}\n")
    [smaller] = checks.check_all(repo, 60, only=[name])
    assert not smaller.ok and gates.HINTS[name] not in smaller.output


def test_e2e_runs_the_reviews_function_and_passes_when_no_folders_are_named(
    repo: Path, monkeypatch
):
    """ADR 63: `[checks] e2e` empty runs nothing; the check is the review's own run."""
    calls: list[list[str]] = []
    monkeypatch.setattr(checks, "_exec", _fake_exec({}, calls))

    def boom(*a, **k):
        raise AssertionError("ran a process")

    monkeypatch.setattr("runner.gates.run_bounded", boom)
    results = checks.check_all(repo, 60, only=["e2e"])
    assert [(r.name, r.ok) for r in results] == [("e2e", True)]
    assert calls == []


def test_a_failing_e2e_run_fails_the_check_with_its_output(repo: Path, monkeypatch):
    seen: list[list[str]] = []

    def run(cmd, cwd, timeout):
        seen.append(cmd)
        return 1, "browser test failed\n", ""

    monkeypatch.setattr("runner.gates.run_bounded", run)
    (repo / ".softfield" / "project.toml").write_text(
        '[checks]\ne2e = ["tests/e2e"]\ne2e_command = ["pytest", "-m", "e2e"]\n'
    )
    results = checks.check_all(repo, 60, only=["e2e"])
    assert [(r.name, r.ok) for r in results] == [("e2e", False)]
    assert "browser test failed" in results[0].output
    assert seen == [["pytest", "-m", "e2e", "tests/e2e"]]


def test_report_ends_with_a_verdict():
    results = [checks.Check("lint", True), checks.Check("mypy", False, "bad type")]
    text = checks.render(results)
    assert "mypy: FAIL" in text and "bad type" in text
    assert text.rstrip().endswith("check-all: 1 failed (mypy)")
    assert checks.render([checks.Check("mypy", True)]).rstrip().endswith("check-all: OK")


def test_docs_and_tasks_only_commits_skip_the_hook():
    assert checks.hook_can_skip([".softfield/adr/12-x.md", ".softfield/tasks/ready/m5-01-x.md"])
    assert not checks.hook_can_skip(["docs/a.md", "runner/loop.py"])
    assert not checks.hook_can_skip([])


def test_the_hook_reads_the_commits_index_before_anything_clears_it():
    """`git commit -a` stages into a temporary index named by GIT_INDEX_FILE. The hook once
    unset it first, saw nothing staged and ran every check on a docs-only commit; the
    command clears it itself, once it has read what is staged."""
    hook = Path(__file__).parents[2] / ".softfield" / "hooks" / "pre-commit"
    code = [line for line in hook.read_text().splitlines() if not line.startswith("#")]
    assert not [line for line in code if "GIT_INDEX_FILE" in line]
    assert code[-1] == "exec softfield check-all --hook"


def test_the_suite_runs_on_the_projects_workers(repo: Path, monkeypatch):
    """F71: Softfield's suite took 19.5 min in one process and 5 on 16 workers."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[checks]\n", "[checks]\ntest_workers = 4\n"))
    calls: list[list[str]] = []
    monkeypatch.setattr(checks, "_exec", _fake_exec({}, calls))
    monkeypatch.setattr(checks, "_i18n_problems", lambda repo, timeout: [])
    checks.check_all(repo, 60)
    assert calls[-1][3:9] == ["-q", "-p", "no:cacheprovider", "-n", "4", "tests/unit"]


def test_without_workers_the_suite_runs_in_one_process(repo: Path, monkeypatch):
    calls: list[list[str]] = []
    monkeypatch.setattr(checks, "_exec", _fake_exec({}, calls))
    monkeypatch.setattr(checks, "_i18n_problems", lambda repo, timeout: [])
    checks.check_all(repo, 60)
    assert "-n" not in calls[-1]
