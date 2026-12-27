from dataclasses import replace
from pathlib import Path

import pytest

from runner import gates
from runner.config import Checks, read_protected
from runner.gates import (
    GateContext,
    GateResult,
    added_skips,
    dependency_changes,
    gate_all_tests,
    gate_task_tests,
    gate_tests_fail_on_main,
    layout_problems,
    outside_allowed,
    parse_blocked,
    touching_protected,
)
from runner.gitops import Git
from runner.tasks import parse_task, preflight
from tests.runner.conftest import git, shell_project, write_task


def test_outside_allowed_permits_discoveries():
    changed = ["coucou/a.py", "coucou/b.py", ".softfield/discoveries.md"]
    assert outside_allowed(changed, ["coucou/a.py"]) == ["coucou/b.py"]


def test_protected_globs():
    patterns = ["coucou/devices/**", "coucou/authz.py", "runner/**"]
    changed = [
        "coucou/devices/views/x.py",
        "coucou/authz.py",
        "coucou/ordering.py",
        "runner/cli.py",
    ]
    assert touching_protected(changed, patterns) == [
        "coucou/authz.py",
        "coucou/devices/views/x.py",
        "runner/cli.py",
    ]


def test_a_developers_discovery_is_not_a_protected_change():
    """The rules send a discovery to .softfield/discoveries.md, under the protected dot folder
    since ADR 41 (f127 review, F1): the gate must let that one file through, and only it."""
    changed = [".softfield/discoveries.md", ".softfield/developer.md", "a.py"]
    assert touching_protected(changed, [".softfield/**"]) == [".softfield/developer.md"]


def test_dependency_changes():
    vendored = "factory_dashboard/static/vendor/htmx.min.js"
    changed = ["uv.lock", "coucou/static/coucou/vendor/alpine.js", vendored, "a.py"]
    checks = Checks(
        dependency_dirs=("coucou/static/coucou/vendor/", "factory_dashboard/static/vendor/")
    )
    assert dependency_changes(changed, checks) == [
        "coucou/static/coucou/vendor/alpine.js",
        vendored,
        "uv.lock",
    ]


def test_layout(repo):
    assert layout_problems(repo) == []
    (repo / "tests" / "unit" / "test_missing.py").write_text("")
    (repo / "tests" / "unit" / "sub").mkdir()
    (repo / "tests" / "unit" / "sub" / "test_thing.py").write_text("")
    (repo / "tests" / "unit" / "helpers.py").write_text("")
    problems = layout_problems(repo)
    assert "tests/unit/test_missing.py: no module coucou/missing.py to match it" in problems
    assert "tests/unit/sub/test_thing.py: unit tests live directly in tests/unit/" in problems
    assert "tests/unit/helpers.py: unit test files are named test_<module>.py" in problems


def test_layout_matches_browser_tests_to_js_modules(repo):
    js = repo / "coucou" / "static" / "coucou" / "js"
    js.mkdir(parents=True)
    (js / "outbox.js").write_text("")
    browser = repo / "tests" / "browser"
    browser.mkdir()
    (browser / "conftest.py").write_text("")
    (browser / "test_outbox.py").write_text("")
    assert layout_problems(repo) == []
    (browser / "test_render.py").write_text("")
    assert layout_problems(repo) == [
        "tests/browser/test_render.py: no module coucou/static/coucou/js/render.js to match it"
    ]


def test_layout_matches_dashboard_tests_to_its_modules(repo):
    package = repo / "factory_dashboard"
    package.mkdir()
    (package / "queries.py").write_text("")
    tests = repo / "tests" / "factory_dashboard"
    tests.mkdir()
    (tests / "conftest.py").write_text("")
    (tests / "test_queries.py").write_text("")
    assert layout_problems(repo) == []
    (tests / "test_overview.py").write_text("")
    assert layout_problems(repo) == [
        "tests/factory_dashboard/test_overview.py: no module factory_dashboard/overview.py"
        " to match it"
    ]


def test_layout_takes_a_test_named_after_a_file_of_any_listed_pair(repo):
    """ADR 68: a page's script, style sheet or template counts as a module."""
    (repo / ".softfield" / "project.toml").write_text(
        '[checks.layouts]\n"tests/web" = [["web", ".py"], ["web/static", ".js"],'
        ' ["web/templates", ".html"]]\n'
    )
    for rel in ("web/board.py", "web/static/notify.js", "web/templates/base.html"):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("")
    tests = repo / "tests" / "web"
    tests.mkdir()
    for name in ("test_board.py", "test_notify.py", "test_base.py"):
        (tests / name).write_text("")
    assert layout_problems(repo) == []
    (tests / "test_toasts.py").write_text("")
    assert layout_problems(repo) == [
        "tests/web/test_toasts.py: no module web/toasts.py or web/static/toasts.js"
        " or web/templates/toasts.html to match it"
    ]


def _sized(repo: Path, checks: str, files: dict[str, int]) -> list[str]:
    """The size problems of ``repo`` with these ``[checks]`` and tracked files of so many lines."""
    (repo / ".softfield" / "project.toml").write_text(f"[checks]\n{checks}")
    for rel, lines in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("x = 1\n" * lines)
    git(repo, "add", "-A")
    return gates.size_problems(repo)


def test_a_project_with_no_limits_has_no_size_check(repo: Path):
    assert _sized(repo, "", {"coucou/big.py": 5000, "tests/test_big.py": 9000}) == []


def test_every_line_counts_and_one_over_the_limit_is_a_problem(repo: Path):
    (repo / "coucou" / "over.py").write_text("# a comment\n\n\n# another\n")
    assert _sized(repo, "max_lines = 3\n", {"coucou/at.py": 3}) == [
        "coucou/over.py: 4 lines, over the limit of 3"
    ]


def test_test_folders_are_held_to_their_own_limit(repo: Path):
    checks = 'test_dirs = ["spec", "tests/unit/"]\nmax_lines = 3\nmax_test_lines = 6\n'
    files = {"spec/a.py": 6, "tests/unit/b.py": 7, "spectacle.py": 4}
    assert _sized(repo, checks, files) == [
        "spectacle.py: 4 lines, over the limit of 3",
        "tests/unit/b.py: 7 lines, over the limit of 6",
    ]
    # Without a limit of their own, test files have none, not the code's
    assert _sized(repo, 'test_dirs = ["spec", "tests/unit"]\nmax_lines = 3\n', {}) == [
        "spectacle.py: 4 lines, over the limit of 3"
    ]


def test_vendored_untracked_and_other_files_are_never_counted(repo: Path):
    checks = 'max_lines = 3\ndependency_dirs = ["vendor/"]\n'
    assert _sized(repo, checks, {"vendor/lib.py": 9, "coucou/notes.txt": 9}) == []
    (repo / "coucou" / "scratch.py").write_text("x = 1\n" * 9)  # not in git
    assert gates.size_problems(repo) == []


def test_a_listed_file_is_allowed_over_and_leaves_the_list_once_under(repo: Path):
    checks = 'max_lines = 3\nover_limit = ["coucou/big.py", "coucou/cut.py", "coucou/gone.py"]\n'
    assert _sized(repo, checks, {"coucou/big.py": 9, "coucou/cut.py": 2}) == [
        "coucou/cut.py: 2 lines, under the limit of 3: remove it from over_limit",
        "coucou/gone.py: 0 lines, under the limit of 3: remove it from over_limit",
    ]


def test_the_size_gate_runs_after_layout_and_tells_the_developer_not_to_trim(repo: Path):
    names = [g.__name__ for g in gates.GATES]
    assert names.index("gate_size") == names.index("gate_layout") + 1
    assert _sized(repo, "max_lines = 3\n", {"coucou/big.py": 4}) != []
    assert gates.gate_size(_ctx(repo)) == GateResult(
        "size", False, "coucou/big.py: 4 lines, over the limit of 3"
    )
    hint = gates.hint_for("size", Checks())
    assert "Don't split, trim or move code" in hint


def _imports(repo: Path, files: dict[str, str], allowed: str = "", on: str = "true") -> list[str]:
    """The import problems of ``repo`` with these tracked files and this allowance table."""
    (repo / ".softfield" / "project.toml").write_text(
        f'[checks]\nimports_at_top = {on}\ndependency_dirs = ["vendor/"]\n'
        f"[checks.imports_in_functions]\n{allowed}"
    )
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    git(repo, "add", "-A")
    return gates.import_problems(repo)


HIDDEN = "def f():\n    from coucou.thing import thing\n"


def test_with_imports_at_top_off_there_is_no_imports_check(repo: Path):
    assert _imports(repo, {"coucou/a.py": HIDDEN}, '"coucou/gone.py" = 2\n', on="false") == []


@pytest.mark.parametrize(
    ("text", "line", "module"),
    [
        (HIDDEN, 2, "coucou.thing"),
        ("async def f():\n    import coucou.thing\n", 2, "coucou.thing"),
        ("class C:\n    def m(self):\n        from coucou import thing\n", 3, "coucou"),
        ("def f(x):\n    if x:\n        if x > 1:\n            import coucou\n", 4, "coucou"),
        ("def f():\n    from . import thing\n", 2, "."),
        ("def f():\n    from ..other import thing\n", 2, "..other"),
        ("def f():\n    import os, coucou.thing\n", 2, "coucou.thing"),
        ("def f():\n    import tests.unit\n", 2, "tests.unit"),
        ("try:\n    import coucou\nexcept ImportError:\n    pass\n", 2, "coucou"),
        ("if TYPE_CHECKING:\n    pass\nelse:\n    import coucou\n", 4, "coucou"),
    ],
)
def test_an_own_import_below_the_top_level_counts(repo: Path, text: str, line: int, module: str):
    assert _imports(repo, {"coucou/a.py": text}) == [
        f"coucou/a.py:{line}: imports {module} inside a function (1 here, 0 allowed)"
    ]


@pytest.mark.parametrize(
    "text",
    [
        "from coucou.thing import thing\nimport coucou\nfrom . import thing\n",
        "if TYPE_CHECKING:\n    from coucou.thing import thing\n",
        "import typing\nif typing.TYPE_CHECKING:\n    import coucou\n",
        "def f():\n    if TYPE_CHECKING:\n        import coucou\n",
        "def f():\n    import os\n    from fastapi.testclient import TestClient\n",
        "def f():\n    import coucoubis\n",
        "def f():\n    import lib\n",  # vendored code isn't the project's own
    ],
)
def test_a_top_level_or_another_packages_import_is_fine(repo: Path, text: str):
    assert _imports(repo, {"coucou/a.py": text, "vendor/lib.py": HIDDEN}) == []


def test_a_files_count_must_equal_its_allowance(repo: Path):
    two = f"{HIDDEN}    import coucou\n"
    files = {"coucou/over.py": two, "coucou/at.py": two, "coucou/under.py": HIDDEN}
    allowed = (
        '"coucou/over.py" = 1\n"coucou/at.py" = 2\n"coucou/under.py" = 2\n"coucou/gone.py" = 1\n'
    )
    assert _imports(repo, files, allowed) == [
        "coucou/gone.py: 0 imports in functions, 1 allowed: lower it to 0",
        "coucou/over.py:2: imports coucou.thing inside a function (2 here, 1 allowed)",
        "coucou/over.py:3: imports coucou inside a function (2 here, 1 allowed)",
        "coucou/under.py: 1 imports in functions, 2 allowed: lower it to 1",
    ]


def test_test_code_is_never_checked_for_imports(repo: Path):
    files = {"tests/unit/test_a.py": HIDDEN, "tests/conftest.py": HIDDEN}
    assert _imports(repo, files) == []


def test_the_imports_gate_runs_after_size_and_tells_the_developer_not_to_move_code(repo: Path):
    names = [g.__name__ for g in gates.GATES]
    assert names.index("gate_imports") == names.index("gate_size") + 1
    assert _imports(repo, {"coucou/a.py": HIDDEN}) != []
    assert gates.gate_imports(_ctx(repo)) == GateResult(
        "imports",
        False,
        "coucou/a.py:2: imports coucou.thing inside a function (1 here, 0 allowed)",
    )
    hint = gates.hint_for("imports", Checks())
    assert "Don't move or copy code to avoid the import" in hint


def test_parse_blocked():
    assert parse_blocked("CATEGORY: needs-info\nWhat is X?") == "needs-info"
    assert parse_blocked("category: Needs-File\n") == "needs-file"
    assert parse_blocked("I'm stuck") is None
    assert parse_blocked("CATEGORY: vibes") is None
    assert parse_blocked("") is None
    # ADR 04 item 2: a heading above the category is fine, within the first 5 lines.
    assert parse_blocked("# BLOCKED.md\n\nCATEGORY: needs-file\nmsgfmt is denied") == "needs-file"
    assert parse_blocked("a\nb\nc\nd\ne\nCATEGORY: needs-info") is None
    assert parse_blocked("# BLOCKED\nCATEGORY: vibes\nCATEGORY: needs-info") is None


def test_all_tests_runs_every_test_file_whatever_the_queue_holds(repo: Path, monkeypatch):
    """ADR 21: another queued ticket's test files are on main, so they are gated too."""
    current = write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-current")
    other = write_task(repo / ".softfield" / "tasks" / "ready", "m1-02-other")
    other.write_text(other.read_text().replace("test_thing.py", "test_other.py"))
    calls: list[tuple[str, ...]] = []

    def fake_command(name: str, ctx: GateContext, *args: str) -> GateResult:
        calls.append(args)
        return GateResult(name, True, "")

    monkeypatch.setattr(gates, "_command", fake_command)
    ctx = GateContext(repo, Git(repo), parse_task(current, 150), "main", (), 60)
    assert gate_all_tests(ctx).ok
    assert not [arg for arg in calls[0] if arg.startswith("--ignore")]


def test_all_tests_runs_on_the_projects_workers(repo: Path, monkeypatch):
    """F71: the gate runs the same suite as check-all, on the same workers."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[checks]\n", "[checks]\ntest_workers = 4\n"))
    calls: list[tuple[str, ...]] = []

    def fake_command(name: str, ctx: GateContext, *args: str) -> GateResult:
        calls.append(args)
        return GateResult(name, True, "")

    monkeypatch.setattr(gates, "_command", fake_command)
    task = write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-current")
    assert gate_all_tests(GateContext(repo, Git(repo), parse_task(task, 150), "main", (), 60)).ok
    assert calls[0][3:8] == ("-q", "-p", "no:cacheprovider", "-n", "4")


def _ran(monkeypatch, code: int = 0) -> list[list[str]]:
    """Every command the gates run from here on, none of them for real."""
    ran: list[list[str]] = []

    def bounded(cmd, cwd, timeout):
        ran.append(list(cmd))
        return code, "", ""

    monkeypatch.setattr(gates, "run_bounded", bounded)
    return ran


def _ctx(repo: Path) -> GateContext:
    task = write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-current")
    return GateContext(repo, Git(repo), parse_task(task, 150), "main", (), 60)


def test_with_no_commands_named_the_gates_run_ruff_and_pytest(repo: Path, monkeypatch):
    """F121 D2: the projects already here change nothing."""
    ctx = _ctx(repo)
    ran = _ran(monkeypatch)
    ruff, pytest_ = ["uv", "run", "ruff"], ["uv", "run", "pytest", "-q", "-p", "no:cacheprovider"]
    assert gates.gate_lint(ctx) == GateResult("lint", True)
    assert gate_task_tests(ctx).ok and gate_all_tests(ctx).ok
    dirs = ["unit", "integration", "runner", "browser", "factory_dashboard"]
    assert ran == [
        [*ruff, "check", "."],
        [*ruff, "format", "--check", "."],
        [*pytest_, *ctx.task.tests],
        [*pytest_, *(f"tests/{d}" for d in dirs)],
    ]
    ran.clear()
    assert gates.autoformat(repo, ["README.md", "coucou/thing.py"], 60) == ["coucou/thing.py"]
    assert ran == [
        [*ruff, "check", "--fix", "--force-exclude", "coucou/thing.py"],
        [*ruff, "format", "--force-exclude", "coucou/thing.py"],
    ]


JS_CHECKS = """\
[checks]
lint = [["eslint", "."], ["tsc"]]
fix = [["eslint", "--fix"], ["prettier", "--write"]]
fix_suffixes = [".js", ".css"]
test = ["vitest", "run"]
test_dirs = ["src"]
"""


def test_the_gates_run_the_projects_own_commands(repo: Path, monkeypatch):
    (repo / ".softfield" / "project.toml").write_text(JS_CHECKS)
    ctx = _ctx(repo)
    ran = _ran(monkeypatch)
    assert gates.gate_lint(ctx).ok and gate_task_tests(ctx).ok and gate_all_tests(ctx).ok
    assert ran == [
        *(["eslint", "."], ["tsc"]),
        ["vitest", "run", *ctx.task.tests],
        ["vitest", "run", "src"],
    ]


def test_a_projects_failing_lint_fails_the_lint_gate_whatever_ruff_would_say(repo: Path):
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[checks]\nlint = [["true"], ["sh", "-c", "echo bad; exit 1"], ["no-such"]]\n')
    ctx = _ctx(repo)
    assert gates.gate_lint(ctx) == GateResult("lint", False, "bad")  # stops at the first failure
    toml.write_text("[checks]\nlint = []\n")
    assert gates.gate_lint(ctx).ok
    assert gates.gate_lint in gates.GATES


def test_autoformat_fixes_the_changed_files_with_a_listed_suffix_only(repo: Path, monkeypatch):
    (repo / ".softfield" / "project.toml").write_text(JS_CHECKS)
    for name in ("b.js", "a.css", "c.py"):
        (repo / name).write_text("")
    ran = _ran(monkeypatch, code=1)  # a fix that fails is no failure: the next still runs
    changed = ["b.js", "a.css", "c.py", "deleted.js"]
    assert gates.autoformat(repo, changed, 60) == ["a.css", "b.js"]
    assert ran == [["eslint", "--fix", "a.css", "b.js"], ["prettier", "--write", "a.css", "b.js"]]
    ran.clear()
    assert gates.autoformat(repo, ["c.py", "deleted.js"], 60) == []
    assert ran == []


def test_autoformat_never_runs_commands_the_branch_itself_wrote(repo: Path, monkeypatch):
    """It runs before the protected-paths gate, outside the developer's sandbox: a branch that
    changed project.toml would have the runner run any command it likes."""
    (repo / ".softfield" / "project.toml").write_text('[checks]\nfix = [["evil"]]\n')
    ran = _ran(monkeypatch)
    assert gates.autoformat(repo, [".softfield/project.toml", "coucou/thing.py"], 60) == []
    assert ran == []


def test_the_lint_hint_names_the_projects_fix_commands():
    assert "`uv run ruff check --fix --force-exclude`" in gates.hint_for("lint", Checks())
    hint = gates.hint_for("lint", Checks(fix=(("npx", "prettier", "--write"),)))
    assert "`npx prettier --write`" in hint and "ruff" not in hint
    assert gates.hint_for("lint", Checks(fix=())) == "Fix the problems below."
    assert gates.hint_for("mypy", Checks()) == gates.HINTS["mypy"]
    assert gates.hint_for("no-such-gate", Checks()) == ""


def test_a_developers_gates_run_the_end_to_end_tests_after_all_tests(repo: Path, monkeypatch):
    """ADR 63 item 2 (F393 review): a developer's pass merges on these gates, not on
    check-all, so they run the end-to-end tests too, failing with the run's output."""
    names = [g.__name__ for g in gates.GATES]
    assert names.index("gate_e2e") == names.index("gate_all_tests") + 1
    ran: list[list[str]] = []

    def bounded(cmd, cwd, timeout):
        ran.append(cmd)
        return 1, "map page broke\n", ""

    monkeypatch.setattr(gates, "run_bounded", bounded)
    (repo / ".softfield" / "project.toml").write_text(
        '[checks]\ne2e = ["tests/e2e"]\ne2e_command = ["run-e2e"]\n'
    )
    task = write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-current")
    result = gates.gate_e2e(GateContext(repo, Git(repo), parse_task(task, 150), "main", (), 60))
    assert (result.name, result.ok) == ("e2e", False)
    assert "map page broke" in result.output
    assert ran == [["run-e2e", "tests/e2e"]]
    assert "e2e" in gates.HINTS


@pytest.mark.parametrize("workers", [4, 0])
def test_task_tests_runs_on_the_projects_workers(repo: Path, monkeypatch, workers: int):
    """F71 D9: task-tests uses `-n N` with workers, and no `-n` with 0."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[checks]\n", f"[checks]\ntest_workers = {workers}\n"))
    calls: list[tuple[str, ...]] = []

    def fake_command(name: str, ctx: GateContext, *args: str) -> GateResult:
        calls.append(args)
        return GateResult(name, True, "")

    monkeypatch.setattr(gates, "_command", fake_command)
    task = write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-current")
    assert gate_task_tests(GateContext(repo, Git(repo), parse_task(task, 150), "main", (), 60)).ok
    assert ("-n" in calls[0]) == (workers > 0)
    if workers:
        assert calls[0][calls[0].index("-n") + 1] == "4"


@pytest.mark.parametrize("workers", [4, 0])
def test_tests_fail_on_main_stops_at_first_failure_on_workers(repo: Path, monkeypatch, workers):
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[checks]\n", f"[checks]\ntest_workers = {workers}\n"))
    # On main, as the gate puts back main's version of every file outside tests/.
    git(repo, "commit", "-q", "-am", "workers")
    ctx = _branch_with(
        repo,
        {
            "coucou/thing.py": "def thing() -> int:\n    return 42\n",
            "tests/unit/test_thing.py": "def test_thing():\n    assert thing() == 42\n",
        },
    )
    seen: dict[str, str] = {}
    _fake_pytest(monkeypatch, 1, seen)
    assert gate_tests_fail_on_main(ctx).ok
    args = seen["args"].split()
    assert "-x" in args
    assert ("-n" in args) == (workers > 0)
    if workers:
        assert args[args.index("-n") + 1] == "4"
    assert git(repo, "status", "--porcelain") == ""


def test_added_skips_finds_ways_to_silence_a_test():
    diff = "\n".join(
        [
            "+++ b/tests/unit/test_thing.py",
            "+@pytest.mark.skip(reason='later')",
            "+    pytest.xfail('flaky')",
            "+pytestmark = pytest.mark.skipif(True, reason='x')",
            "-@pytest.mark.skip",  # removing a skip is fine
            "+def test_skipping_rope():",
            "+    assert skip_count == 0",
        ]
    )
    assert added_skips(diff, Checks().skip_patterns) == [
        "@pytest.mark.skip(reason='later')",
        "pytest.xfail('flaky')",
        "pytestmark = pytest.mark.skipif(True, reason='x')",
    ]


def _branch_with(repo: Path, files: dict[str, str | None]) -> GateContext:
    """A task branch off main that writes (or deletes, for None) the given files."""
    git(repo, "checkout", "-q", "-b", "task/x")
    for rel, text in files.items():
        if text is None:
            (repo / rel).unlink()
        else:
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "wip")
    task = parse_task(write_task(repo / ".softfield" / "var", "m1-01-thing"), 1000)
    return GateContext(repo, Git(repo), task, "main", (), 60)


def _fake_pytest(monkeypatch, code: int, seen: dict[str, str]):
    def fake_exec(ctx: GateContext, *args: str) -> tuple[int | None, str]:
        seen["args"] = " ".join(args)
        seen["thing"] = (ctx.repo / "coucou" / "thing.py").read_text()
        seen["new_exists"] = str((ctx.repo / "coucou" / "new.py").exists())
        seen["test"] = (ctx.repo / "tests" / "unit" / "test_thing.py").read_text()
        return code, "pytest output"

    monkeypatch.setattr(gates, "_exec", fake_exec)


def test_new_tests_run_against_mains_code_and_must_fail(repo: Path, monkeypatch):
    ctx = _branch_with(
        repo,
        {
            "coucou/thing.py": "def thing() -> int:\n    return 42\n",
            "coucou/new.py": "X = 1\n",
            "tests/unit/test_thing.py": "def test_thing():\n    assert thing() == 42\n",
        },
    )
    seen: dict[str, str] = {}
    _fake_pytest(monkeypatch, 1, seen)
    result = gate_tests_fail_on_main(ctx)
    assert result.ok, result.output
    # While the tests ran: main's code, the branch's tests.
    assert "raise NotImplementedError" in seen["thing"]
    assert seen["new_exists"] == "False"
    assert "thing() == 42" in seen["test"]
    assert seen["args"].endswith("tests/unit/test_thing.py")
    # Afterwards the branch is back as it was.
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    assert (repo / "coucou" / "new.py").exists()
    assert git(repo, "status", "--porcelain") == ""


def test_tests_that_pass_without_the_change_fail_the_gate(repo: Path, monkeypatch):
    ctx = _branch_with(
        repo,
        {
            "coucou/thing.py": "def thing() -> int:\n    return 42\n",
            "tests/unit/test_thing.py": "def test_thing():\n    assert True\n",
        },
    )
    _fake_pytest(monkeypatch, 0, {})
    result = gate_tests_fail_on_main(ctx)
    assert not result.ok
    assert "pass without your code change" in result.output
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()


def _tests_only(ctx: GateContext) -> GateContext:
    return replace(ctx, task=replace(ctx.task, tests_only=True))


def test_a_test_only_ticket_merges_with_tests_that_pass_on_main(repo: Path, monkeypatch):
    """f8-09: a test-only ticket strengthens tests of code that is right, so they pass on main;
    the next checkpoint or the milestone's review is what checks them (ADR 53)."""
    test = "def test_thing():\n    assert thing() == 42\n"
    ctx = _tests_only(_branch_with(repo, {"tests/unit/test_thing.py": test}))
    _fake_pytest(monkeypatch, 0, {})
    result = gate_tests_fail_on_main(ctx)
    assert result.ok, result.output
    assert "tests-only" in result.output


def test_a_test_only_ticket_may_not_change_code(repo: Path, monkeypatch):
    """Its tests aren't checked against main, so a code change would merge unchecked."""
    ctx = _tests_only(
        _branch_with(
            repo,
            {
                "coucou/thing.py": "def thing() -> int:\n    return 42\n",
                "tests/unit/test_thing.py": "def test_thing():\n    assert True\n",
            },
        )
    )
    _fake_pytest(monkeypatch, 1, {})
    result = gate_tests_fail_on_main(ctx)
    assert not result.ok
    assert "coucou/thing.py" in result.output


def test_a_refactor_ticket_merges_with_tests_that_pass_on_main(repo: Path, monkeypatch):
    """ADR 61: a refactor keeps main's behaviour, so its changed tests pass on main."""
    changes: dict[str, str | None] = {
        "coucou/thing.py": "def thing() -> int:\n    return 42\n",
        "tests/unit/test_thing.py": "def test_thing():\n    assert True\n",
    }
    ctx = _branch_with(repo, changes)
    ctx = replace(ctx, task=replace(ctx.task, refactor=True))
    _fake_pytest(monkeypatch, 0, {})
    result = gate_tests_fail_on_main(ctx)
    assert result.ok, result.output
    assert "a refactor: its tests pass on main's code" in result.output


def test_a_ticket_without_refactor_still_fails_on_passing_tests(repo: Path, monkeypatch):
    ctx = _branch_with(repo, {"tests/unit/test_thing.py": "def test_thing():\n    assert True\n"})
    assert not ctx.task.refactor
    _fake_pytest(monkeypatch, 0, {})
    assert not gate_tests_fail_on_main(ctx).ok


def test_no_changed_tests_means_the_lead_wrote_them(repo: Path, monkeypatch):
    ctx = _branch_with(repo, {"coucou/thing.py": "def thing() -> int:\n    return 42\n"})
    _fake_pytest(monkeypatch, 0, {})
    assert gate_tests_fail_on_main(ctx).ok


@pytest.mark.parametrize(
    ("code", "ok", "why"),
    [
        *((1, True, "fail without the change"), (2, True, "fail without the change")),
        *((0, False, "pass without your code change"), (5, False, "no tests collected")),
        (4, False, "exited 4"),
    ],
)
def test_pytests_exit_codes_are_judged_as_before(repo: Path, monkeypatch, code, ok, why):
    test = "def test_thing():\n    assert thing() == 42\n"
    ctx = _branch_with(repo, {"tests/unit/test_thing.py": test})
    seen: dict[str, str] = {}
    _fake_pytest(monkeypatch, code, seen)
    result = gate_tests_fail_on_main(ctx)
    assert (result.ok, why in result.output) == (ok, True), result.output
    assert seen["args"] == "uv run pytest -q -p no:cacheprovider -x tests/unit/test_thing.py"


def test_a_changed_test_helper_stays_while_the_tests_run_on_mains_code(repo: Path, monkeypatch):
    """Put back as it was on main, a new fixture would be missing, and any test using it would
    "fail without the change" whatever it checks."""
    ctx = _branch_with(
        repo,
        {
            "tests/unit/conftest.py": "NEW = 1\n",
            "tests/unit/test_thing.py": "from tests.unit.conftest import NEW\n",
        },
    )
    there: list[bool] = []

    def fake_exec(ctx: GateContext, *args: str) -> tuple[int | None, str]:
        there.append((ctx.repo / "tests" / "unit" / "conftest.py").exists())
        return 0, ""

    monkeypatch.setattr(gates, "_exec", fake_exec)
    assert not gate_tests_fail_on_main(ctx).ok
    assert there == [True]


def _js_ctx(repo: Path, checks: str, files: dict[str, str | None]) -> GateContext:
    """A branch of a JavaScript project whose ``[checks]`` are on main."""
    js = '[checks]\ntest_files = ["src/**/*.test.js"]\n'
    (repo / ".softfield" / "project.toml").write_text(js + checks)
    git(repo, "commit", "-q", "-am", "js")
    return _branch_with(repo, files)


@pytest.mark.parametrize(("code", "ok"), [(1, True), (0, False), (2, False), (5, False)])
def test_a_projects_own_exit_codes_say_its_tests_fail_on_main(repo: Path, code: int, ok: bool):
    """F121 D4: run for real. The command exits ``code`` only with the branch's test there and
    main's code, so a wrong put-back shows as another code."""
    script = f"test -f src/a.test.js && test ! -f src/a.js && exit {code}; exit 9"
    ctx = _js_ctx(
        repo,
        f'fails_on_main = [1]\ntest = ["sh", "-c", "{script}"]\n',
        {"src/a.test.js": "test('a')\n", "src/a.js": "a\n"},
    )
    result = gate_tests_fail_on_main(ctx)
    assert result.ok is ok, result.output
    assert "src/a.test.js" in result.output and "exited 9" not in result.output
    assert "no tests collected" not in result.output  # pytest's 5 only
    assert (repo / "src" / "a.js").exists()
    assert git(repo, "status", "--porcelain") == ""


def test_another_test_command_gets_none_of_pytests_options(repo: Path, monkeypatch):
    checks = 'fails_on_main = [1]\ntest = ["vitest", "run"]\n'
    ctx = _js_ctx(repo, checks, {"src/a.test.js": "x\n"})
    seen: dict[str, str] = {}
    _fake_pytest(monkeypatch, 1, seen)
    assert gate_tests_fail_on_main(ctx).ok
    assert seen["args"] == "vitest run src/a.test.js"


def test_a_tests_only_ticket_may_change_the_projects_test_files_only(repo: Path):
    ctx = _tests_only(_js_ctx(repo, "", {"src/a.test.js": "x\n"}))
    assert gate_tests_fail_on_main(ctx).ok
    (repo / "src" / "a.js").write_text("x\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "code")
    result = gate_tests_fail_on_main(ctx)
    assert not result.ok
    assert result.output.endswith("undo your changes to src/a.js")


@pytest.mark.parametrize(
    "path", ["tests/unit/test_thing.py", "tests/unit/conftest.py", "tests/e2e/test_display.py"]
)
def test_a_skip_added_anywhere_in_tests_fails_as_before(repo: Path, path: str):
    ctx = _branch_with(repo, {path: "import pytest\n\npytest.skip('later')\n"})
    result = gates.gate_no_new_skips(ctx)
    assert (result.ok, result.output) == (False, "skip added: pytest.skip('later')")


def test_a_skip_outside_the_tests_is_no_skip(repo: Path):
    ctx = _branch_with(repo, {"coucou/thing.py": "queue.skip(1)\n"})
    assert gates.gate_no_new_skips(ctx).ok


def test_the_projects_skip_patterns_are_read_in_its_test_files(repo: Path):
    only = "skip_patterns = ['\\.only\\(']\n"
    line = "it.only('a', () => {})\n"
    ctx = _js_ctx(repo, only, {"src/a.js": line, "src/b.test.js": "it.skip('b')\n"})
    assert gates.gate_no_new_skips(ctx).ok
    # Brackets are a glob to git: the file named must still be the one read
    (repo / "src" / "[id].test.js").write_text(line)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "only")
    result = gates.gate_no_new_skips(ctx)
    assert (result.ok, result.output) == (False, f"skip added: {line.strip()}")


SHELL_TICKET = """\
---
id: m1-01-thing
milestone: 1
files:
  - {file}
tests:
  - src/x.test.sh
{extra}---

### Goal
Make x.

### Context
A shell script.

### Done when
Tests pass.
"""


def _shell_branch(tmp_path: Path, files: dict[str, str], file: str = "src/x.sh", extra: str = ""):
    """A task branch of the project with no Python (F121's proof), and its gates' context."""
    repo = shell_project(tmp_path / "scripts", tmp_path / "m.sqlite")
    ticket = repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
    ticket.write_text(SHELL_TICKET.format(file=file, extra=extra))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", "the ticket")
    git(repo, "checkout", "-q", "-b", "task/x")
    for rel, text in files.items():
        (repo / rel).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", "wip")
    protected = tuple(read_protected(repo))
    return GateContext(repo, Git(repo), parse_task(ticket, 1000), "master", protected, 60)


X = "echo 42\n"
X_TEST = 'test "$(sh src/x.sh)" = 42\n'


@pytest.mark.parametrize(
    ("files", "stopped_by"),
    [
        ({"src/x.sh": X, "src/x.test.sh": X_TEST}, None),
        ({"src/x.sh": X + "# FIXME\n", "src/x.test.sh": X_TEST}, "lint"),
        ({"src/x.sh": X, "src/x.test.sh": "true\n"}, "tests-fail-on-main"),
    ],
)
def test_a_project_on_master_with_no_python_passes_and_fails_its_gates(
    tmp_path, machine, files, stopped_by
):
    """F121's proof, every gate run for real."""
    ctx = _shell_branch(tmp_path, files)
    assert preflight(ctx.task, ctx.repo) == []
    results = gates.run_gates(ctx)
    assert [r.name for r in results if not r.ok] == ([stopped_by] if stopped_by else []), [
        r.output for r in results if not r.ok
    ]
    if stopped_by is None:
        assert len(results) == len(gates.GATES)
        assert "fail without the change" in results[-1].output
    assert git(ctx.repo, "status", "--porcelain") == ""


def test_a_tests_only_ticket_on_the_projects_test_files_is_a_developers(tmp_path, machine):
    """D4: pre-flight's tests-only rule reads `test_files`, as the gate does."""
    ctx = _shell_branch(
        tmp_path, {"src/x.test.sh": "true\n"}, file="src/x.test.sh", extra="tests_only: true\n"
    )
    assert preflight(ctx.task, ctx.repo) == []
    assert all(r.ok for r in gates.run_gates(ctx))


def _content_ctx(repo: Path, files: dict[str, str | None]) -> GateContext:
    (repo / ".softfield" / "project.toml").write_text('[checks]\ncontent = ["site/**/*.css"]\n')
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "content")
    ctx = _branch_with(repo, files)
    return replace(ctx, task=replace(ctx.task, tests=()))


def test_a_no_tests_ticket_passes_when_only_content_changed(repo: Path):
    ctx = _content_ctx(repo, {"site/a.css": "a {}\n", ".softfield/discoveries.md": "- x\n"})
    result = gate_task_tests(ctx)
    assert result.ok, result.output


def test_a_no_tests_ticket_fails_naming_a_file_outside_content(repo: Path):
    ctx = _content_ctx(repo, {"site/a.css": "a {}\n", "coucou/thing.py": "X = 1\n"})
    result = gate_task_tests(ctx)
    assert not result.ok
    assert "coucou/thing.py" in result.output and "site/a.css" not in result.output


def test_a_ticket_with_tests_runs_them_as_before(repo: Path, monkeypatch):
    ctx = _branch_with(repo, {"site/a.css": "a {}\n"})
    seen: dict[str, str] = {}
    _fake_pytest(monkeypatch, 0, seen)
    assert gate_task_tests(ctx).ok
    assert seen["args"].endswith("tests/unit/test_thing.py")


def _diff(path: str, *added: str) -> str:
    lines = [f"diff --git a/{path} b/{path}", f"--- a/{path}", f"+++ b/{path}", "@@ -1 +1 @@"]
    return "\n".join([*lines, *(f"+{line}" for line in added)]) + "\n"


def test_weak_test_patterns_flag_what_a_person_cant_do():
    diff = _diff(
        "tests/browser/test_compose.py",
        "    if page.get_by_role('alert').is_visible():",
        "    if page.locator('li').count() > 0:",
        "    page.evaluate(\"() => el.dispatchEvent(new Event('submit'))\")",
        "    page.evaluate(\"() => { el.value = 'x'; }\")",
        "    time.sleep(1)",
        "    page.wait_for_timeout(500)",
        '    page.wait_for_function("window.sent.length === 1")',
        "    page.wait_for_function(",
        '        f"window.sent.length === {n}"',
        "    )",
    )
    problems = gates.weak_test_patterns(diff)
    assert len(problems) == 8
    assert all(p.startswith("tests/browser/test_compose.py: ") for p in problems)
    assert "wait_for_function" in problems[-1]


def test_weak_test_patterns_let_good_waits_and_other_folders_through():
    good = _diff(
        "tests/browser/test_me.py",
        '    page.wait_for_function("() => window.sent.length === 1")',
        '    page.wait_for_function("t => document.title === t", arg="x")',
        "    page.wait_for_function(",
        '        "async () => (await navigator.serviceWorker.ready) !== null"',
        "    )",
        "    assert page.get_by_role('button').is_visible()",
        "    count = len(items)",
        "    page.wait_for_timeout(1000)  # pattern-ok: proves nothing arrives",
    )
    elsewhere = _diff("tests/integration/test_revocation.py", "    time.sleep(0.1)")
    assert gates.weak_test_patterns(good + elsewhere) == []


def test_an_assertion_that_cant_fail_is_flagged_in_any_test_folder():
    """f209-03: ``assert True`` and ``len(x) >= 0`` stood for five Done when lines."""
    diff = _diff(
        "tests/factory_dashboard/test_board.py",
        "    assert True",
        "    assert len(fetches) >= 0  # listener is installed",
        "    assert len(fetches) >= 1",
        "    assert Truthy",
    ) + _diff("coucou/test_x.py", "    assert True")
    problems = gates.weak_test_patterns(diff)
    assert problems == [
        "tests/factory_dashboard/test_board.py: an assertion that can't fail tests nothing: "
        "assert True",
        "tests/factory_dashboard/test_board.py: an assertion that can't fail tests nothing: "
        "assert len(fetches) >= 0  # listener is installed",
    ]


def test_empty_modules_are_flagged(tmp_path: Path):
    (tmp_path / "coucou").mkdir()
    (tmp_path / "coucou" / "real.py").write_text('"""Doc."""\n\nX = 1\n')
    (tmp_path / "coucou" / "empty.py").write_text('"""Only a docstring."""\n# and a comment\n')
    (tmp_path / "coucou" / "empty.js").write_text("// nothing\n/* at\n all */\n\n")
    (tmp_path / "coucou" / "real.js").write_text("// a module\nexport const x = 1;\n")
    added = ["coucou/real.py", "coucou/empty.py", "coucou/empty.js", "coucou/real.js"]
    assert gates.empty_modules(tmp_path, added) == [
        "coucou/empty.py: a new module with no code in it",
        "coucou/empty.js: a new module with no code in it",
    ]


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
