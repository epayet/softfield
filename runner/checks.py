"""``runner check-all``: every check in one command (ADR 12 items 1 and 15).

Developers end each attempt with it, the lead's pre-commit hook runs it, and headless jobs must
pass it before the runner commits their work. It runs everything and reports every failure,
then exits non-zero, so nothing hides behind a pipe (M4: `mypy | tail`).
"""

from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass
from pathlib import Path

from runner import i18n, look
from runner.config import project_checks, suite_args
from runner.gates import (
    HINTS,
    grown,
    import_problems,
    layout_problems,
    run_e2e,
    size_problems,
)
from runner.procs import run_bounded

# Commits that touch only these skip the hook: they can't break a check.
HOOK_SKIPS = (
    "docs/",
    *(
        f".softfield/{d}"
        for d in ("tasks/", "cards/", "adr/", "planning/", "reviews/", "sessions/")
    ),
    ".softfield/seed.md",
    ".softfield/project.md",
)
_OUTPUT_LIMIT = 4000
# Set by git for hooks; a test's git subprocess would inherit them and write into the
# commit being made (it did once: `commit -a` failed on a test fixture's file). The author
# ones override a test repo's own `user.name`: test_setup saw the owner's name, not the
# runner's, and blocked a lead commit (2026-10-15).
GIT_HOOK_ENV = (
    "GIT_INDEX_FILE",
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_PREFIX",
    "GIT_OBJECT_DIRECTORY",
    "GIT_AUTHOR_NAME",
    "GIT_AUTHOR_EMAIL",
    "GIT_AUTHOR_DATE",
    "GIT_CONFIG_PARAMETERS",
)


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    output: str = ""


class Results(list[Check]):
    """The checks, and the bytes the whole machine wrote to its disks while they ran (F305
    D2); None when ``/proc/diskstats`` can't be read."""

    wrote: int | None = None


def _exec(repo: Path, args: list[str], timeout: int) -> tuple[int | None, str]:
    code, out, err = run_bounded(args, repo, timeout)
    if code is None:
        return None, f"timed out after {timeout}s"
    output = (out + err).strip()
    if len(output) > _OUTPUT_LIMIT:
        output = "…(truncated)…\n" + output[-_OUTPUT_LIMIT:]
    return code, output


def _i18n_problems(repo: Path, timeout: int) -> list[str]:
    if not project_checks(repo).translations:
        return []
    return i18n.regenerated_problems(repo, timeout) + i18n.compiled_out_of_date(repo)


def _command(repo: Path, name: str, args: list[str], timeout: int) -> Check:
    code, output = _exec(repo, args, timeout)
    return Check(name, code == 0, output)


def _lint(repo: Path, commands: Iterable[tuple[str, ...]], timeout: int) -> Check:
    """Every lint command of the project, with the output of each that fails (F121 D3)."""
    ran = [_command(repo, "lint", list(command), timeout) for command in commands]
    failed = [check.output for check in ran if not check.ok]
    return Check("lint", not failed, "\n".join(failed))


def _e2e(repo: Path, timeout: int) -> Check:
    """The review's own run (ADR 63): passes, running nothing, where no folders are named."""
    result = run_e2e(repo, timeout)
    return Check("e2e", result.ok, "" if result.ok else result.output)


def _problems(name: str, problems: list[str]) -> Check:
    return Check(name, not problems, "\n".join(problems))


def _structure(name: str, problems: list[str]) -> Check:
    """`size` or `imports`, telling whoever runs it not to work around it: a job is told to fix
    what check-all reports, and this it must leave (ADR 55 item 6)."""
    return _problems(name, [*problems, HINTS[name]] if grown(problems) else problems)


def check_all(
    repo: Path,
    timeout: int,
    *,
    task_id: str | None = None,
    fix: bool = False,
    only: Collection[str] | None = None,
) -> list[Check]:
    """Run every check, every test file on main included (ADR 21). The commands are the
    project's (``[checks]``, F121 D2). ``fix`` runs its fixes first, whatever they exit with;
    ``task_id`` names the task, whose checks are the same as any other's. ``only`` runs just
    the checks it names (the runner's look at main, F106 D5). The results also carry what the
    machine wrote to its disks meanwhile (F305 D2)."""
    before = look.written()
    project = project_checks(repo)
    if fix:
        for command in project.fix:
            _exec(repo, [*command, "."], timeout)
    tests = [*project.test, *suite_args(project)]
    runs: list[tuple[str, Callable[[], Check]]] = [
        ("lint", lambda: _lint(repo, project.lint, timeout)),
        (
            "mypy",
            lambda: (
                _command(repo, "mypy", ["uv", "run", "mypy", *project.mypy], timeout)
                if project.mypy
                else Check("mypy", True)
            ),
        ),
        ("translations", lambda: _problems("translations", _i18n_problems(repo, timeout))),
        ("layout", lambda: _problems("layout", layout_problems(repo))),
        ("size", lambda: _structure("size", size_problems(repo))),
        ("imports", lambda: _structure("imports", import_problems(repo))),
        ("tests", lambda: _command(repo, "tests", tests, timeout)),
        ("e2e", lambda: _e2e(repo, timeout)),
    ]
    results = Results(run() for name, run in runs if only is None or name in only)
    after = look.written()
    if before and after:
        results.wrote = sum(after[d] - before[d] for d in after if d in before)
    return results


def render(results: list[Check]) -> str:
    lines = []
    for result in results:
        lines.append(f"## {result.name}: {'ok' if result.ok else 'FAIL'}")
        if not result.ok and result.output:
            lines.append(result.output)
    failed = [r.name for r in results if not r.ok]
    lines.append("")
    lines.append(
        f"check-all: {len(failed)} failed ({', '.join(failed)})" if failed else "check-all: OK"
    )
    if isinstance(results, Results) and results.wrote is not None:
        lines.append(
            f"wrote {results.wrote / 1e9:.1f} GB to disk while it ran (the whole machine's writes)"
        )
    return "\n".join(lines) + "\n"


def hook_can_skip(staged: list[str]) -> bool:
    """A commit that only touches docs or tasks can't break a check (ADR 12 item 15)."""
    return bool(staged) and all(path.startswith(HOOK_SKIPS) for path in staged)
