"""The gates a task must pass before it is merged (docs/workflow.md)."""

import ast
import re
import shlex
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath

from runner import i18n
from runner.config import (
    PROJECT_TOML,
    TESTS_DIR,
    Checks,
    is_test_code,
    is_test_file,
    matches_any,
    project_checks,
    suite_args,
    worker_args,
)
from runner.gitops import Git
from runner.procs import run_bounded
from runner.tasks import Task

ALWAYS_ALLOWED = (".softfield/discoveries.md",)
BLOCKED_FILE = "BLOCKED.md"
BLOCKED_CATEGORIES = ("false-assumption", "needs-file", "needs-info", "unrelated-problem")
_OUTPUT_LIMIT = 6000

# One line per gate, told to the local model on a retry: what to do, not only what failed
# (ADR 07 item 6).
NO_CHANGES = "no-changes"
# ADR 72: the gates judge what is there, not whether the ticket is finished.
TIME_LIMIT = "time-limit"

HINTS = {
    NO_CHANGES: "Your previous attempt changed nothing: it ended before any edit. Make the"
    " changes the task asks for, starting with the smallest one.",
    TIME_LIMIT: "Every other gate passes, but the attempt was cut off, so nothing says the task is"
    ' done. Go through "Done when" line by line and finish what is missing, its tests included.',
    "protected-paths": "Undo your changes to the protected files listed below. If the goal"
    " can't be reached without them, write BLOCKED.md with `CATEGORY: needs-file`.",
    "no-new-skips": "Remove the skip/xfail you added. Fix the code, or the test if it's wrong.",
    "no-new-dependencies": "Undo the dependency change and use what's already installed.",
    "max-diff": "Your diff is far bigger than the goal needs: you probably rewrote a file."
    " Make small, targeted edits instead.",
    "layout": "Keep one test file per module, named test_<module>.py, directly in its folder; a"
    " module is any file [checks.layouts] lists for that folder, a script or template too.",
    # These two show in check-all's output: a ticket that fails them has no retry (ADR 55 item 6)
    "size": "Leave this check failing. Don't split, trim or move code to get under the limit: the"
    " runner blocks the ticket and the lead plans the split.",
    "imports": "Leave this check failing. Don't move or copy code to avoid the import: the runner"
    " blocks the ticket and the lead plans the move.",
    "translations": "Add the missing translations to the project's .po catalogues"
    " and compile them with msgfmt.",
    "lint": "Fix the problems below.",  # after the project's fix commands: `hint_for`
    "mypy": "Fix the type errors below.",
    "task-tests": "Make these tests pass. Change a test only if it's wrong about the goal.",
    "all-tests": "Your change broke other tests. Fix the code; change a test only if the goal"
    " changes that behaviour.",
    "e2e": "Your change broke the project's end-to-end tests: the page no longer works as a"
    " person uses it. Fix the code; change a test only if the goal changes that behaviour.",
    "tests-fail-on-main": "Your tests also pass without your code change, so they don't test"
    ' it. Make them check the behaviour in "Done when".',
    "test-patterns": "Test as a person would: click, fill, select_option, then wait with"
    ' locator.wait_for() or wait_for_function("() => ..."). Never skip a step with `if`,'
    " never set values or fire events from JavaScript, never sleep. Delete empty modules.",
}


def hint_for(gate: str, checks: Checks) -> str:
    """The gate's hint; lint's names the project's own fix commands (F121 D3)."""
    if gate == "lint" and checks.fix:
        commands = " and ".join(f"`{shlex.join(command)}`" for command in checks.fix)
        return f"Run {commands} on your files, then fix what's left."
    return HINTS.get(gate, "")


@dataclass(frozen=True)
class GateResult:
    name: str
    ok: bool
    output: str = ""
    seconds: float = field(default=0.0, compare=False)  # set by run_gates, for the metrics


def within_time(results: list[GateResult], timed_out: bool) -> list[GateResult]:
    """An attempt's gates; one cut off by the time limit never passes, whatever they say
    (ADR 72)."""
    if not timed_out or not all(r.ok for r in results):
        return results
    output = "The time limit cut the attempt off. The gates pass on what it had done by then."
    return [*results, GateResult(TIME_LIMIT, False, output)]


NO_E2E = "no end-to-end tests in [checks]"


def run_e2e(repo: Path, timeout: int) -> GateResult:
    """The project's end-to-end tests (``[checks] e2e``), run by its ``e2e_command``; passed
    when it has none. The output's first line is the command run (F373 D4). One function for
    ``check-all``'s `e2e` check and the milestone review's run (ADR 63)."""
    checks = project_checks(repo)
    if not checks.e2e:
        return GateResult("e2e", True, NO_E2E)
    cmd = [*checks.e2e_command, *checks.e2e]
    code, out, err = run_bounded(cmd, repo, timeout)
    late = f"timed out after {timeout}s\n" if code is None else ""
    return GateResult("e2e", code == 0, f"{shlex.join(cmd)}\n{late}{(out + err)[-4000:]}")


@dataclass(frozen=True)
class GateContext:
    repo: Path
    git: Git
    task: Task
    base: str
    protected: tuple[str, ...]
    timeout: int


# --- file-level gates (pure functions over the list of changed files) -------------


def outside_allowed(changed: Iterable[str], allowed: Iterable[str]) -> list[str]:
    ok = set(allowed) | set(ALWAYS_ALLOWED)
    return sorted(f for f in changed if f not in ok)


def touching_protected(changed: Iterable[str], protected: Iterable[str]) -> list[str]:
    patterns = list(protected)
    return sorted(f for f in changed if f not in ALWAYS_ALLOWED and matches_any(f, patterns))


def dependency_changes(changed: Iterable[str], checks: Checks) -> list[str]:
    files, dirs = checks.dependency_files, checks.dependency_dirs
    return sorted(f for f in changed if f in files or (dirs and f.startswith(dirs)))


def added_skips(diff: str, patterns: Iterable[str]) -> list[str]:
    """Added lines of a unified diff that match one of ``patterns``: they silence a test."""
    regexes = [re.compile(p) for p in patterns]
    return [
        line[1:].strip()
        for line in diff.splitlines()
        if line.startswith("+")
        and not line.startswith("+++")
        and any(r.search(line[1:]) for r in regexes)
    ]


# Weak test patterns (ADR 12 item 3), in the browser and end-to-end tests only. Each one let a
# test pass without testing what a person does (m4-F1, F2, F7; m4-06's CSP trap).
PATTERN_DIRS = ("tests/browser/", "tests/e2e/")
PATTERN_OK = "# pattern-ok:"
_WEAK_PATTERNS = (
    (
        re.compile(r"^\s*(if|elif)\b.*\.(is_visible|count)\("),
        "a test that skips a step when something is missing passes without testing",
    ),
    (
        re.compile(r"dispatchEvent\(|\.value\s*=(?!=)"),
        "sets a value or fires an event from JavaScript: act as a person would",
    ),
    (re.compile(r"\btime\.sleep\(|\.wait_for_timeout\("), "sleeps instead of waiting for a result"),
)
# An assertion that can't fail, in any test folder: f209-03's third attempt passed its gates'
# tests with ``assert True`` and ``len(fetches) >= 0`` in place of five Done when lines.
_CANT_FAIL = re.compile(r"^\s*assert\s+(True\b|len\(.*\)\s*>=\s*0\b)")
_WAIT_FN = re.compile(r"\.wait_for_function\(\s*(.*)$")
_STRING = re.compile(r"^\s*f?[\"']")
# A predicate that is a function: "() => …", "async () => …", "x => …", "function …".
_FUNCTION_STRING = re.compile(r"^\s*f?[\"']\s*(\(|async\b|\w+\s*=>|function\b)")
_BARE_WAIT = (
    "wait_for_function with a bare expression: the real pages' CSP blocks it once it"
    ' polls. Pass a function: "() => ..."'
)


def _bare_wait(argument: str) -> bool:
    return bool(_STRING.match(argument)) and not _FUNCTION_STRING.match(argument)


def weak_test_patterns(diff: str) -> list[str]:
    """Added lines of a unified diff, in the browser and e2e tests, that match a weak pattern,
    and in any test, an assertion that can't fail."""
    problems: list[str] = []
    path = ""
    waiting = False  # the previous added line opened wait_for_function( with no argument
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
            waiting = False
            continue
        if not line.startswith("+"):
            continue
        code = line[1:]
        if path.startswith("tests/") and _CANT_FAIL.match(code):
            problems.append(f"{path}: an assertion that can't fail tests nothing: {code.strip()}")
        if not path.startswith(PATTERN_DIRS):
            continue
        if PATTERN_OK in code:
            waiting = False
            continue
        if waiting and code.strip():
            if _bare_wait(code):
                problems.append(f"{path}: {_BARE_WAIT}: {code.strip()}")
            waiting = False
        for pattern, why in _WEAK_PATTERNS:
            if pattern.search(code):
                problems.append(f"{path}: {why}: {code.strip()}")
        if match := _WAIT_FN.search(code):
            argument = match.group(1)
            if not argument.strip():
                waiting = True
            elif _bare_wait(argument):
                problems.append(f"{path}: {_BARE_WAIT}: {code.strip()}")
    return problems


_JS_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)


def empty_modules(repo: Path, added: Iterable[str]) -> list[str]:
    """New Python or JavaScript modules with no code, only comments or a docstring (m4-F7)."""
    problems = []
    for rel in added:
        path = repo / rel
        if not path.is_file() or path.name == "__init__.py":
            continue
        text = path.read_text(encoding="utf-8")
        if rel.endswith(".py"):
            try:
                body = ast.parse(text).body
            except SyntaxError:
                continue
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                body = body[1:]
            empty = not body
        elif rel.endswith(".js"):
            empty = not _JS_COMMENT.sub("", text).strip()
        else:
            continue
        if empty:
            problems.append(f"{rel}: a new module with no code in it")
    return problems


def layout_problems(repo: Path) -> list[str]:
    """One test file per module, named after it (ADR 00 A1, ADR 06): a module is a file of any
    of the test folder's ``[folder, suffix]`` pairs (ADR 68)."""
    problems = []
    for tests_dir, pairs in project_checks(repo).layouts.items():
        root = repo / tests_dir
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.py")):
            rel = path.relative_to(repo).as_posix()
            if path.name in {"__init__.py", "conftest.py"}:
                continue
            if path.parent != root:
                problems.append(f"{rel}: unit tests live directly in {tests_dir}/")
            elif not path.name.startswith("test_"):
                problems.append(f"{rel}: unit test files are named test_<module>.py")
            else:
                modules = [f"{folder}/{path.stem[5:]}{suffix}" for folder, suffix in pairs]
                if not any((repo / module).is_file() for module in modules):
                    problems.append(f"{rel}: no module {' or '.join(modules)} to match it")
    return problems


def size_problems(repo: Path) -> list[str]:
    """Tracked Python files over the project's line limit, and listed ones no longer over it
    (ADR 55 items 1-3 and 9). Every line counts."""
    checks = project_checks(repo)
    if not (checks.max_lines or checks.max_test_lines):
        return []
    test_dirs = tuple(f"{folder.rstrip('/')}/" for folder in checks.test_dirs)
    tracked = Git(repo).run("ls-files", "-z", "--", "*.py").split("\0")
    problems = []
    # A listed file that is gone counts as empty, so it can't stay listed
    for rel in sorted({*tracked, *checks.over_limit} - {""}):
        if rel.startswith(checks.dependency_dirs):
            continue
        limit = checks.max_test_lines if rel.startswith(test_dirs) else checks.max_lines
        if not limit:
            continue
        path = repo / rel
        lines = len(path.read_bytes().splitlines()) if path.is_file() else 0
        listed = rel in checks.over_limit
        if lines > limit and not listed:
            problems.append(f"{rel}: {lines} lines, over the limit of {limit}")
        elif lines <= limit and listed:
            problems.append(
                f"{rel}: {lines} lines, under the limit of {limit}: remove it from over_limit"
            )
    return problems


_SMALLER_NUMBER = re.compile(r": (?:remove it from over_limit|lower it to \d+)$")


def grown(problems: Iterable[str]) -> list[str]:
    """The `size` and `imports` problems that need a planned split or move: not those that only
    ask for a smaller number in project.toml, because the code got better."""
    return [line for line in problems if not _SMALLER_NUMBER.search(line)]


def _type_checking(test: ast.expr) -> bool:
    """``TYPE_CHECKING`` or ``typing.TYPE_CHECKING``."""
    name = test.id if isinstance(test, ast.Name) else getattr(test, "attr", None)
    return name == "TYPE_CHECKING"


def _imports_below_top(tree: ast.Module) -> list[ast.Import | ast.ImportFrom]:
    """The imports anywhere but the module's top level, in line order; those under
    ``if TYPE_CHECKING:`` never run, so they don't count."""
    found: list[ast.Import | ast.ImportFrom] = []
    stack: list[ast.AST] = [
        node for node in tree.body if not isinstance(node, ast.Import | ast.ImportFrom)
    ]
    while stack:
        node = stack.pop()
        if isinstance(node, ast.Import | ast.ImportFrom):
            found.append(node)
        elif isinstance(node, ast.If) and _type_checking(node.test):
            stack.extend(node.orelse)
        else:
            stack.extend(ast.iter_child_nodes(node))
    return sorted(found, key=lambda node: (node.lineno, node.col_offset))


def _own_imported(node: ast.Import | ast.ImportFrom, own: set[str]) -> str:
    """The project's own modules this import names, joined; empty when none is its own."""
    if isinstance(node, ast.ImportFrom):
        module = "." * node.level + (node.module or "")
        return module if node.level or module.split(".")[0] in own else ""
    return ", ".join(a.name for a in node.names if a.name.split(".")[0] in own)


def import_problems(repo: Path) -> list[str]:
    """Files importing the project's own modules below their top level more often than their
    allowance, or less often than it says (ADR 55 items 4-5). Test code isn't checked."""
    checks = project_checks(repo)
    if not checks.imports_at_top:
        return []
    listed = Git(repo).run("ls-files", "-z", "--", "*.py").split("\0")
    tracked = [rel for rel in listed if rel and not rel.startswith(checks.dependency_dirs)]
    own = {PurePosixPath(rel).parts[0].removesuffix(".py") for rel in tracked}
    allowances = checks.imports_in_functions
    problems = []
    # A listed file that is gone has none, so its allowance can't stay
    for rel in sorted({*tracked, *allowances}):
        path = repo / rel
        found: list[tuple[int, str]] = []
        if path.is_file() and not is_test_code(rel, checks):
            try:
                tree = ast.parse(path.read_bytes())
            except SyntaxError:
                continue  # lint says so
            found = [
                (node.lineno, module)
                for node in _imports_below_top(tree)
                if (module := _own_imported(node, own))
            ]
        count, allowed = len(found), allowances.get(rel, 0)
        if count > allowed:
            tally = f"({count} here, {allowed} allowed)"
            problems += [
                f"{rel}:{line}: imports {module} inside a function {tally}"
                for line, module in found
            ]
        elif count < allowed:
            problems.append(
                f"{rel}: {count} imports in functions, {allowed} allowed: lower it to {count}"
            )
    return problems


BLOCKED_CATEGORY_WITHIN = 5  # lines; a heading above the category is fine (ADR 04 item 2)


def parse_blocked(text: str) -> str | None:
    """The category from the first ``CATEGORY:`` line near the top of BLOCKED.md, or None."""
    for line in text.strip().splitlines()[:BLOCKED_CATEGORY_WITHIN]:
        if line.strip().upper().startswith("CATEGORY:"):
            category = line.split(":", 1)[1].strip().lower()
            return category if category in BLOCKED_CATEGORIES else None
    return None


# --- gates ----------------------------------------------------------------------


def _result(name: str, problems: list[str]) -> GateResult:
    return GateResult(name, not problems, "\n".join(problems))


def _exec(ctx: GateContext, *args: str) -> tuple[int | None, str]:
    """Run a command in the repo: its exit code (None on timeout) and trimmed output."""
    code, out, err = run_bounded(list(args), ctx.repo, ctx.timeout)
    if code is None:
        return None, f"timed out after {ctx.timeout}s"
    output = (out + err).strip()
    if len(output) > _OUTPUT_LIMIT:
        output = "…(truncated)…\n" + output[-_OUTPUT_LIMIT:]
    return code, output


def _command(name: str, ctx: GateContext, *args: str) -> GateResult:
    code, output = _exec(ctx, *args)
    return GateResult(name, code == 0, output)


def gate_protected(ctx: GateContext) -> GateResult:
    bad = touching_protected(ctx.git.changed_files(ctx.base), ctx.protected)
    return _result("protected-paths", [f"protected path changed: {f}" for f in bad])


def gate_no_new_skips(ctx: GateContext) -> GateResult:
    """Developers may change tests (ADR 07 item 4), but not silence them."""
    checks = project_checks(ctx.repo)
    tests = [f for f in ctx.git.changed_files(ctx.base) if is_test_file(f, checks)]
    # `tests/` whole, for its conftests, helpers and end-to-end tests. Literal, as a file's name
    # may hold a glob's characters (`[id].test.js`)
    diff = ("--literal-pathspecs", "diff", "-U0", f"{ctx.base}...HEAD", "--", TESTS_DIR, *tests)
    added = added_skips(ctx.git.run(*diff), checks.skip_patterns)
    return _result("no-new-skips", [f"skip added: {line}" for line in added])


def gate_dependencies(ctx: GateContext) -> GateResult:
    bad = dependency_changes(ctx.git.changed_files(ctx.base), project_checks(ctx.repo))
    return _result("no-new-dependencies", [f"dependency file changed: {f}" for f in bad])


def gate_diff_size(ctx: GateContext) -> GateResult:
    """A backstop against a rewritten file, not a sizing tool (ADR 07 item 8)."""
    size = ctx.git.diff_size(ctx.base)
    problems = [f"diff is {size} lines, over the limit of {ctx.task.max_diff}"]
    return _result("max-diff", problems if size > ctx.task.max_diff else [])


def gate_layout(ctx: GateContext) -> GateResult:
    return _result("layout", layout_problems(ctx.repo))


def gate_size(ctx: GateContext) -> GateResult:
    return _result("size", size_problems(ctx.repo))


def gate_imports(ctx: GateContext) -> GateResult:
    return _result("imports", import_problems(ctx.repo))


def gate_test_patterns(ctx: GateContext) -> GateResult:
    diff = ctx.git.run("diff", "-U0", f"{ctx.base}...HEAD", "--", *PATTERN_DIRS)
    added = ctx.git.run("diff", "--name-only", "--diff-filter=A", f"{ctx.base}...HEAD")
    problems = weak_test_patterns(diff) + empty_modules(ctx.repo, added.split())
    return _result("test-patterns", problems)


def gate_translations(ctx: GateContext) -> GateResult:
    """Every user-facing string has a French translation, compiled (ADR 00, A2), in a
    project whose ``[checks] translations`` is on."""
    if not project_checks(ctx.repo).translations:
        return _result("translations", [])
    problems = i18n.regenerated_problems(ctx.repo, ctx.timeout)
    return _result("translations", problems + i18n.compiled_out_of_date(ctx.repo))


def autoformat(repo: Path, changed: Iterable[str], timeout: int) -> list[str]:
    """Run the project's ``fix`` commands on the changed files with one of its ``fix_suffixes``,
    before the gates (ADR 17 item 2, F121 D2).

    Returns the files it ran on. A non-zero exit isn't a failure: the lint gate judges
    what's left. A branch that changed ``project.toml`` gets none: these commands run before
    the protected-paths gate has looked, so they must be main's, never the branch's own.
    """
    changed = list(changed)
    if PROJECT_TOML.as_posix() in changed:
        return []
    checks = project_checks(repo)
    files = sorted(f for f in changed if f.endswith(checks.fix_suffixes) and (repo / f).is_file())
    if not files or not checks.fix:
        return []
    for command in checks.fix:
        run_bounded([*command, *files], repo, timeout)
    return files


def gate_lint(ctx: GateContext) -> GateResult:
    """The project's ``lint`` commands, up to the first that fails."""
    result = _result("lint", [])
    for command in project_checks(ctx.repo).lint:
        result = _command("lint", ctx, *command)
        if not result.ok:
            break
    return result


def gate_mypy(ctx: GateContext) -> GateResult:
    if not (targets := project_checks(ctx.repo).mypy):
        return _result("mypy", [])
    return _command("mypy", ctx, "uv", "run", "mypy", *targets)


def gate_task_tests(ctx: GateContext) -> GateResult:
    """The ticket's own tests. A ticket with no `tests:` is a content ticket (ADR 61 item 7):
    it passes while the branch changed only the project's content paths, and fails, naming
    the others, when it changed any other file."""
    if not ctx.task.tests:
        content = project_checks(ctx.repo).content
        changed = outside_allowed(ctx.git.changed_files(ctx.base), ())
        others = [f for f in changed if not matches_any(f, content)]
        if others:
            undo = "a ticket with no tests changes only content paths: undo your changes to "
            return GateResult("task-tests", False, undo + ", ".join(others))
        return GateResult("task-tests", True, "a content ticket: no tests to run")
    checks = project_checks(ctx.repo)
    return _command("task-tests", ctx, *checks.test, *worker_args(checks), *ctx.task.tests)


def gate_all_tests(ctx: GateContext) -> GateResult:
    """Every test file on main, whatever the queue holds (ADR 21)."""
    checks = project_checks(ctx.repo)
    return _command("all-tests", ctx, *checks.test, *suite_args(checks))


def gate_e2e(ctx: GateContext) -> GateResult:
    """The project's end-to-end tests, so a developer's pass runs them too (ADR 63 item 2)."""
    return run_e2e(ctx.repo, ctx.timeout)


def gate_tests_fail_on_main(ctx: GateContext) -> GateResult:
    """The test files a task added or changed must fail against main's code (ADR 07 item 4).

    Puts back main's version of every changed file that isn't test code, runs the project's
    ``test`` command on the changed test files, then resets the branch. They fail when it exits
    with one of ``fails_on_main``. Tests that pass without the task's code don't test it.
    A `tests_only` ticket strengthens tests of code that is right, so they pass on main: it
    may change nothing else, and the next checkpoint or the milestone's review judges them
    (f8-09, ADR 53). A `refactor` ticket keeps main's behaviour, so its tests pass on main too
    (ADR 61).
    """
    name = "tests-fail-on-main"
    changed = ctx.git.changed_files(ctx.base)
    checks = project_checks(ctx.repo)
    code_files = [f for f in changed if not is_test_code(f, checks)]
    if ctx.task.tests_only:
        others = outside_allowed(code_files, ())
        if others:
            undo = "a tests-only ticket changes only tests: undo your changes to "
            return GateResult(name, False, undo + ", ".join(others))
        return GateResult(name, True, "a tests-only ticket: its tests pass on main's code")
    if ctx.task.refactor:  # ADR 61 item 3: every other gate still runs
        return GateResult(name, True, "a refactor: its tests pass on main's code, as they should")
    tests = sorted(f for f in changed if is_test_file(f, checks))
    if not tests:
        return GateResult(name, True, "no test files changed")
    try:
        for path in code_files:
            if ctx.git.exists_at(ctx.base, path):
                ctx.git.run("checkout", ctx.base, "--", path)
            else:
                (ctx.repo / path).unlink(missing_ok=True)
        checks = project_checks(ctx.repo)  # main's now, like the tools its commands run
        pytest = "pytest" in checks.test
        stop = ["-x"] if pytest else []  # one failure already gives the verdict
        code, output = _exec(ctx, *checks.test, *stop, *worker_args(checks), *tests)
    finally:
        ctx.git.run("reset", "-q", "--hard", "HEAD")
    if code in checks.fails_on_main:
        return GateResult(name, True, "fail without the change: " + ", ".join(tests))
    if code == 0:
        why = "they pass without your code change"
    elif code == 5 and pytest:
        why = "no tests collected"
    elif code is None:
        why = "no verdict on main's code"  # the output says it timed out
    else:
        why = f"the test command exited {code} on main's code, which doesn't mean they fail"
    return GateResult(name, False, f"{', '.join(tests)}: {why}\n{output}")


GATES: tuple[Callable[[GateContext], GateResult], ...] = (
    gate_protected,
    gate_no_new_skips,
    gate_dependencies,
    gate_diff_size,
    gate_layout,
    gate_size,
    gate_imports,
    gate_test_patterns,
    gate_translations,
    gate_lint,
    gate_mypy,
    gate_task_tests,
    gate_all_tests,
    gate_e2e,
    gate_tests_fail_on_main,
)


def run_gates(ctx: GateContext) -> list[GateResult]:
    """Run gates in order, stopping at the first failure."""
    results = []
    for gate in GATES:
        started = time.monotonic()
        result = replace(gate(ctx), seconds=time.monotonic() - started)
        results.append(result)
        if not result.ok:
            break
    return results
