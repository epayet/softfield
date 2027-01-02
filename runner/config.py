"""Runner settings: the machine's ``~/.config/softfield/factory.toml``, then the project's
``.softfield/project.toml`` over it, table by table (ADR 30 item 3)."""

import os
import re
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from runner import metrics
from runner.agents import STREAMED, Agent, WindowSeed, is_local, local_model

DEFAULT_METRICS_DB = "~/.local/share/software-factory/factory-metrics.sqlite"
# Outside any repo; a copy holds a .venv of a few hundred MB, and /tmp may be RAM (f2-12). Never
# under a "software-factory" folder: Softfield's own test that no page shows that name reads the
# copy's path on /memory, so no replay of its tickets could pass (2026-12-30)
DEFAULT_BENCH_DIR = "~/.cache/softfield/bench"
# How long a developer's try may run, whatever the project: it is the same model on the same
# machine (ADR 70 item 6). `[timeouts] developer` in the machine's file changes it
DEFAULT_DEVELOPER_TIMEOUT = 7200
DEFAULT_BACKUP_DIR = "~/Dropbox/software-factory-backups"
# The machine's settings: agents, roles, Claude, the local model, metrics, backup, bench
DEFAULT_MACHINE = "~/.config/softfield/factory.toml"
MACHINE_ENV = "SOFTFIELD_CONFIG"  # another machine file; tests point it at none
PROJECT_TOML = Path(".softfield") / "project.toml"
PROJECT_MD = Path(".softfield") / "project.md"  # the rules that hold for this project only
# The Softfield this code runs from, and what it injects into every job it starts (ADR 41)
HOME = Path(__file__).resolve().parents[1]
INSTRUCTIONS = Path(__file__).resolve().parent / "instructions"
PROTECTED = Path(".softfield") / "protected-paths.txt"
# An agent's own co-author line (F312 D3), as a commit trailer takes it: one line, name and email
_CO_AUTHOR_RE = re.compile(r"[^<>\n]+ <[^<>@\s]+@[^<>@\s]+>")
# The levels of Claude Code's `--effort` an agent may name; `ultracode` is left out (f204 D14)
EFFORTS = ("low", "medium", "high", "xhigh", "max")
# Those of a model run by OpenCode or pi (ADR 70). A model may take only some: Qwen4 has no medium
MODEL_EFFORTS = ("off", "low", "medium", "high", "xhigh")


class ConfigError(ValueError):
    pass


def factorys_own(repo: Path) -> bool:
    """Whether ``repo`` is the factory's own project (F164 D2): it holds runner/loop.py and
    factory_dashboard/app.py. Here, where the runner and the dashboard can both import it."""
    return (repo / "runner" / "loop.py").is_file() and (repo / "factory_dashboard/app.py").is_file()


@dataclass(frozen=True)
class Backup:
    """`[backup]`: where the metrics database's copies go, how many stay, and how often a new
    one is due (F20 D1)."""

    dir: Path = field(default_factory=lambda: Path(DEFAULT_BACKUP_DIR).expanduser())
    keep: int = 14
    every_hours: float = 24


@dataclass(frozen=True)
class Config:
    repo: Path
    max_attempts: int
    directions_per_task: int
    escalations_per_task: int
    checkpoint_every: int
    review_rounds: int
    default_max_diff: int
    warmup_timeout: int
    developer_timeout: int
    claude_timeout: int
    gate_timeout: int
    lm_base_url: str
    lm_model: str
    backoff_min: int
    backoff_max: int
    narrative: bool
    metrics_db: Path  # outside the repo, shared by every project (ADR 13 item 1)
    project_description: str = ""  # the metrics database's project row (f1 D2)
    name: str = ""  # `[project] name`; ``project_name`` falls back on the repo's folder
    claude_reserve: float = 0.3  # the share of Claude's week kept for support roles (ADR 15)
    review_timeout: int = 1800  # a milestone review's own limit; Claude's when unset (2026-10-08)
    five_hour_reserve: float = 0.25  # Claude's 5-hour window kept for the owner (ADR 16 item 1)
    developer_five_hour_cap: float = 0.5  # Claude develops only under it (ADR 16 item 2)
    # the hardest lead ticket the first `[roles] lead-ticket` agent takes; 0: none (ADR 32)
    lead_first_up_to: int = 0
    claude_update: bool = True  # `[claude] update`: Claude Code updated once a day (F407 D1)
    agents: Mapping[str, Agent] = field(default_factory=dict)  # by id (ADR 14 item 3)
    roles: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # role → agent ids
    # `[bench] dir`: where the bench clones its copies of the repo (f2-12)
    bench_copies: Path = field(default_factory=lambda: Path(DEFAULT_BENCH_DIR).expanduser())
    # `[backup]`, D1's defaults when the toml has none; None (a test's config) copies nothing
    backup: Backup | None = None

    @property
    def project_name(self) -> str:
        """The project's name in the metrics database (ADR 30 item 3)."""
        return self.name or self.repo.name

    @property
    def runs_dir(self) -> Path:
        return self.repo / ".softfield" / "var" / "runs"

    @property
    def developer_model(self) -> str:
        """The local model that writes the code: the first local developer's, else
        `[local_model]`'s."""
        listed = (self.agents[i] for i in self.roles.get("developer", ()))
        return next((local_model(a) for a in listed if is_local(a)), self.lm_model)

    def agent_for(self, role: str) -> Agent:
        """The first agent `[roles]` names for ``role`` (f1-25 routes among them)."""
        if not (ids := self.roles.get(role)):
            raise ConfigError(f"[roles] names no agent for {role}")
        return self.agents[ids[0]]


def _effort(agent_id: str, table: dict[str, Any]) -> str:
    """The agent's ``effort``, "" without one. One that would be ignored is refused."""
    if "effort" not in table:
        return ""
    harness = table.get("harness")
    if harness != "claude" and harness not in STREAMED:
        raise ConfigError(f"[agents.{agent_id}] effort: {harness} takes none; remove it")
    effort, efforts = table["effort"], EFFORTS if harness == "claude" else MODEL_EFFORTS
    if effort not in efforts:
        levels = f"{', '.join(efforts[:-1])} or {efforts[-1]}"
        raise ConfigError(f"[agents.{agent_id}] effort must be {levels}")
    return str(effort)


def _agent(agent_id: str, table: dict[str, Any]) -> Agent:
    rating = table.get("rating")
    if not isinstance(rating, int) or isinstance(rating, bool) or not 1 <= rating <= 10:
        raise ConfigError(f"[agents.{agent_id}] rating must be one number from 1 to 10")
    co_author = table.get("co_author", "")
    if not isinstance(co_author, str) or (co_author and not _CO_AUTHOR_RE.fullmatch(co_author)):
        raise ConfigError(f'[agents.{agent_id}] co_author must read "Name <email>"')
    effort = _effort(agent_id, table)
    try:
        windows = tuple(
            WindowSeed(str(w["name"]), float(w["capacity"]) if "capacity" in w else None)
            for w in table.get("windows", [])
        )
        harness, model = str(table["harness"]), str(table["model"])
        return Agent(agent_id, harness, model, rating, windows, co_author, effort)
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigError(
            f"[agents.{agent_id}] needs harness and model, and windows of name and capacity ({exc})"
        ) from exc


def _roles(data: dict[str, Any], agents: Mapping[str, Agent]) -> dict[str, tuple[str, ...]]:
    roles = {role: tuple(ids) for role, ids in data.get("roles", {}).items()}
    for role, ids in roles.items():
        if unknown := [i for i in ids if i not in agents]:
            raise ConfigError(f"[roles] {role} names undeclared agents: {', '.join(unknown)}")
    return roles


def _local_model(data: dict[str, Any], agents: Mapping[str, Agent]) -> tuple[str, str]:
    """`[local_model]`'s address and model; both empty on a machine with no local agent, which
    needs no such table (F204 D4)."""
    table = data.get("local_model", {})
    local = [agent_id for agent_id, agent in agents.items() if is_local(agent)]
    missing = [key for key in ("base_url", "model") if not table.get(key)]
    if local and missing:
        raise ConfigError(
            f"[local_model] needs {' and '.join(missing)}: {', '.join(local)} runs on it"
        )
    return str(table.get("base_url", "")), str(table.get("model", ""))


def _lead_first_up_to(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ConfigError("[claude] lead_first_up_to must be a whole difficulty, 0 for none")
    return value


def _backup(table: dict[str, Any]) -> Backup:
    keep, every = table.get("keep", Backup.keep), table.get("every_hours", Backup.every_hours)
    if not isinstance(keep, int) or isinstance(keep, bool) or keep < 1:
        raise ConfigError("[backup] keep must be a whole number of copies, at least 1")
    if not isinstance(every, int | float) or isinstance(every, bool) or every <= 0:
        raise ConfigError("[backup] every_hours must be a number of hours above 0")
    return Backup(Path(table.get("dir", DEFAULT_BACKUP_DIR)).expanduser(), keep, float(every))


def machine_file() -> Path:
    return Path(os.environ.get(MACHINE_ENV) or DEFAULT_MACHINE).expanduser()


def machine_tables() -> dict[str, Any]:
    """The machine's own settings, without any project's; nothing on a machine with none."""
    machine = machine_file()
    return tomllib.loads(machine.read_text(encoding="utf-8")) if machine.is_file() else {}


def read_tables(repo: Path) -> dict[str, Any]:
    """The machine's tables, then the project's over them: a table in both is merged, the
    project's keys winning."""
    data = machine_tables()
    project = tomllib.loads((repo / PROJECT_TOML).read_text(encoding="utf-8"))
    for name, table in project.items():
        both = isinstance(table, dict) and isinstance(data.get(name), dict)
        data[name] = {**data[name], **table} if both else table
    return data


def author_override(name: str) -> Path:
    """This machine's file replacing one of the package's author's (ADR 41 item 4)."""
    return machine_file().parent / name


def machine_metrics_db() -> Path:
    """The metrics database the machine's file names, without any project: `softfield run`
    reads the projects there (ADR 30 item 6)."""
    data = machine_tables()
    return Path(data.get("metrics", {}).get("db", DEFAULT_METRICS_DB)).expanduser()


def machine_ntfy() -> str | None:
    """`[notify] ntfy` in the machine's file, the ntfy topic's address; never a project's:
    the topic is the only lock on what it shows (ADR 31 item 5). None: nothing is sent."""
    data = machine_tables()
    table = data.get("notify")
    address = table.get("ntfy") if isinstance(table, dict) else None
    return str(address) if address else None


DEFAULT_PROJECTS_ROOT = "~/projects"


def projects_root(db: Path | None = None) -> Path:
    """Where a project started from the Projects page gets its folder (F122 D1, ADR 48 item 2):
    `[projects] root` in the machine's file, ``~`` expanded; without it, the folder every live
    (not forgotten) project's repo is in, when they share one; else ``~/projects``. ``db``: the
    metrics database, the machine's by default; one that isn't there is not made."""
    data = machine_tables()
    table = data.get("projects")
    if isinstance(table, dict) and table.get("root"):
        return Path(str(table["root"])).expanduser()
    db = machine_metrics_db() if db is None else db
    if db.is_file():
        conn = metrics.open_db(db)
        try:
            parents = {Path(p.repo).parent for p in metrics.projects_in_order(conn) if p.repo}
        finally:
            conn.close()
        if len(parents) == 1:
            return parents.pop()
    return Path(DEFAULT_PROJECTS_ROOT).expanduser()


def project_name(repo: Path) -> str:
    """`[project] name` in the repo's ``.softfield/project.toml``, else its folder's name."""
    try:
        data = tomllib.loads((repo / PROJECT_TOML).read_text(encoding="utf-8"))
    except OSError, tomllib.TOMLDecodeError:
        return repo.name
    return str(data.get("project", {}).get("name") or repo.name)


DEFAULT_MAIN = "main"
# What git allows in a branch's name, near enough: no option, range, `<ref>:<path>` or space, as
# the name goes into git's arguments
_BRANCH_RE = re.compile(r"(?!-)(?!HEAD$)(?!.*(?:\.\.|@\{))[^\s\x00-\x1f\x7f~^:?*\[\\]+")


def project_main(repo: Path) -> str:
    """The project's main branch, `[project] main` in its ``.softfield/project.toml`` (F121 D1):
    ``main`` when it is missing, unreadable or no branch's name. A session's ``Git`` reads it
    once (``Git.main``)."""
    try:
        data = tomllib.loads((repo / PROJECT_TOML).read_text(encoding="utf-8"))
    except OSError, ValueError:
        return DEFAULT_MAIN
    project = data.get("project")
    name = project.get("main") if isinstance(project, dict) else None
    return name if isinstance(name, str) and _BRANCH_RE.fullmatch(name) else DEFAULT_MAIN


DEFAULT_STACKS = ("python",)
# A guide's name, never a path: it names a file whose text goes into prompts
_STACK_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")


PROJECT_STACKS = Path(".softfield") / "stacks"  # a project's own guides (F204 D7)


def _guide(instructions: Path, repo: Path, name: str) -> Path | None:
    """The guide of that name: the project's own, else the one in ``instructions``, a
    Softfield's; None without."""
    places = (repo / PROJECT_STACKS, instructions / "stacks")
    return next((path for place in places if (path := place / f"{name}.md").is_file()), None)


def project_stacks(repo: Path) -> tuple[str, ...]:
    """`[project] stacks`, the names of the language guides the project's jobs read (F121 D7):
    ``("python",)`` without the key, none for a folder with no project.toml. ``ConfigError`` when
    it is no list of names."""
    try:
        data = tomllib.loads((repo / PROJECT_TOML).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return ()
    except (OSError, ValueError) as exc:
        raise ConfigError(f"{PROJECT_TOML}: {exc}") from exc
    project = data.get("project")
    stacks = project.get("stacks", DEFAULT_STACKS) if isinstance(project, dict) else DEFAULT_STACKS
    if not isinstance(stacks, list | tuple) or not all(
        isinstance(name, str) and _STACK_RE.fullmatch(name) for name in stacks
    ):
        raise ConfigError(f"[project] stacks in {PROJECT_TOML} must be a list of guide names")
    return tuple(stacks)


def stack_guides(home: Path, repo: Path) -> list[Path]:
    """The project's language guides, its own or ``home``'s (`_guide`), those there. It never
    fails, so a terminal session can still start to mend a broken setting: ``load_config`` is what
    refuses it."""
    try:
        names = project_stacks(repo)
    except ConfigError:
        return []
    packaged = home / "runner" / "instructions"
    return [path for name in names if (path := _guide(packaged, repo, name))]


def _check_stacks(repo: Path) -> None:
    for name in project_stacks(repo):
        if _guide(INSTRUCTIONS, repo, name) is None:
            raise ConfigError(
                f"[project] stacks in {PROJECT_TOML} names {name}, which has no guide:"
                f" neither {PROJECT_STACKS.as_posix()}/{name}.md in the project nor"
                f" runner/instructions/stacks/{name}.md in Softfield is there"
            )


def load_config(repo: Path) -> Config:
    data = read_tables(repo)
    _check_stacks(repo)
    project_checks(repo)  # a mistake there skips this project, never stops the others' run
    caps, timeouts = data["caps"], data["timeouts"]
    report = data.get("report", {})
    agents = {agent_id: _agent(agent_id, t) for agent_id, t in data.get("agents", {}).items()}
    lm_base_url, lm_model = _local_model(data, agents)
    return Config(
        repo=repo,
        max_attempts=caps["max_attempts"],
        directions_per_task=caps["directions_per_task"],
        escalations_per_task=caps["escalations_per_task"],
        checkpoint_every=caps["checkpoint_every"],
        review_rounds=caps["review_rounds"],
        default_max_diff=caps["default_max_diff"],
        warmup_timeout=timeouts["warmup"],
        developer_timeout=timeouts.get("developer", DEFAULT_DEVELOPER_TIMEOUT),
        claude_timeout=timeouts["claude"],
        review_timeout=timeouts.get("review", timeouts["claude"]),
        gate_timeout=timeouts["gate"],
        lm_base_url=lm_base_url,
        lm_model=lm_model,
        backoff_min=data["claude"]["usage_limit_backoff_min"],
        backoff_max=data["claude"]["usage_limit_backoff_max"],
        narrative=report.get("narrative", False),
        metrics_db=Path(data.get("metrics", {}).get("db", DEFAULT_METRICS_DB)).expanduser(),
        project_description=data.get("project", {}).get("description", ""),
        name=str(data.get("project", {}).get("name") or ""),
        claude_reserve=data["claude"]["reserve"],
        five_hour_reserve=data["claude"].get("five_hour_reserve", 0.25),
        developer_five_hour_cap=data["claude"].get("developer_five_hour_cap", 0.5),
        lead_first_up_to=_lead_first_up_to(data["claude"].get("lead_first_up_to", 0)),
        claude_update=data["claude"].get("update", True),
        agents=agents,
        roles=_roles(data, agents),
        bench_copies=Path(data.get("bench", {}).get("dir", DEFAULT_BENCH_DIR)).expanduser(),
        backup=_backup(data.get("backup", {})),
    )


E2E_BROWSERS = ("chromium", "webkit")  # Coucou's, the line every review ran before F373
# Without `[checks] e2e_command`, the line every project's review ran before it (F373 D2)
DEFAULT_E2E_COMMAND = (
    *("uv", "run", "pytest", "-q", "-m", "e2e"),
    *(arg for name in E2E_BROWSERS for arg in ("--browser", name)),
)


@dataclass(frozen=True)
class Checks:
    """``[checks]`` in ``.softfield/project.toml``: what check-all and the gates run on this
    project (ADR 30 item 3). The defaults suit any uv project with its tests in ``tests/``."""

    test_dirs: tuple[str, ...] = ("tests",)
    # pytest-xdist's workers for the full suite; 0 runs it in one process (F71: Softfield's
    # took 19.5 min alone, 5 on 16 workers). The project's dev dependencies must have it.
    test_workers: int = 0
    # The project's commands, argv lists never given to a shell (F121 D2). Each of ``lint`` must
    # exit 0; the runner ends each of ``fix`` with the files to fix, or ``.``, and ``test`` with
    # a ticket's tests or the suite.
    lint: tuple[tuple[str, ...], ...] = (
        ("uv", "run", "ruff", "check", "."),
        ("uv", "run", "ruff", "format", "--check", "."),
    )
    # The fixes go before the formatter, as a removed import leaves lines only it tidies.
    # ``--force-exclude`` keeps ruff's own excludes (migrations) untouched.
    fix: tuple[tuple[str, ...], ...] = (
        ("uv", "run", "ruff", "check", "--fix", "--force-exclude"),
        ("uv", "run", "ruff", "format", "--force-exclude"),
    )
    test: tuple[str, ...] = ("uv", "run", "pytest", "-q", "-p", "no:cacheprovider")
    fix_suffixes: tuple[str, ...] = (".py",)  # the changed files ``fix`` runs on before the gates
    # What counts as a test (F121 D4). Globs of the files ``test`` runs; ``tests/e2e/`` never is
    # one (``e2e`` runs apart).
    test_files: tuple[str, ...] = ("tests/**/test_*.py",)
    # ``test``'s exit codes that mean "these tests fail": pytest's failed, or couldn't import
    fails_on_main: tuple[int, ...] = (1, 2)
    # regexes of the lines that silence a test instead of fixing the code (ADR 07 item 4)
    skip_patterns: tuple[str, ...] = (
        r"pytest\.mark\.(skip|skipif|xfail)\b|pytest\.(skip|xfail|importorskip)\("
        r"|\.(skip|fixme)\(",
    )
    mypy: tuple[str, ...] = ()  # mypy's targets; none skips it
    translations: bool = False  # the gettext check of ``runner/i18n.py`` (ADR 00 A2)
    dependency_files: tuple[str, ...] = ("pyproject.toml", "uv.lock")
    dependency_dirs: tuple[str, ...] = ()  # vendored code
    # globs of files that hold no logic (data, text, styles, images): a ticket changing only
    # these may have no `tests:` (ADR 61 item 6)
    content: tuple[str, ...] = ()
    # the end-to-end tests every merge's gates and a milestone's review run (ADR 63); none skips
    # them (2026-10-15: every review outside Coucou stopped on "end-to-end tests fail" for want
    # of them)
    e2e: tuple[str, ...] = ()
    # the argv that runs them, the `e2e` folders after it (F373 D1); never through a shell
    e2e_command: tuple[str, ...] = DEFAULT_E2E_COMMAND
    # test folder -> (module folder, module suffix) pairs: one test file per name (ADR 00 A1, 68)
    layouts: Mapping[str, tuple[tuple[str, str], ...]] = field(default_factory=dict)
    # the most lines a tracked Python file may have, code and test files; 0: no check (ADR 55)
    max_lines: int = 0
    max_test_lines: int = 0
    # repo-relative files already over their limit; the list only shrinks (ADR 55 item 9)
    over_limit: tuple[str, ...] = ()
    # no import of the project's own modules below a module's top level, and each file's count
    # of those it may still have, which only goes down (ADR 55 items 4-5)
    imports_at_top: bool = False
    imports_in_functions: Mapping[str, int] = field(default_factory=dict)


def matches_any(path: str, patterns: Iterable[str]) -> bool:
    pure = PurePosixPath(path)
    return any(pure.full_match(p) for p in patterns)


TESTS_DIR = "tests/"


def is_test_file(path: str, checks: Checks) -> bool:
    """A test file the task gates run, one of the project's ``test_files`` (the end-to-end tests
    are run apart, by `run_e2e`)."""
    return not path.startswith("tests/e2e/") and matches_any(path, checks.test_files)


def is_test_code(path: str, checks: Checks) -> bool:
    """A test file, or anything in ``tests/``: a conftest, a helper or an end-to-end test is no
    file the gates run, but it isn't the project's code either."""
    return path.startswith(TESTS_DIR) or is_test_file(path, checks)


def _switch(key: str, value: Any) -> bool:
    """true or false: a string "false" would turn it on."""
    if type(value) is not bool:
        raise ValueError(f"{key} must be true or false")
    return value


def _counts(key: str, value: Any) -> dict[str, int]:
    """A table of file → whole number of imports."""
    if not isinstance(value, dict) or not all(type(n) is int and n >= 0 for n in value.values()):
        raise ValueError(f"{key} must be a table of file = number of imports")
    return dict(value)


def _line_limit(key: str, value: Any) -> int:
    """A whole number of lines, 0 for no check."""
    if type(value) is not int or value < 0:
        raise ValueError(f"{key} must be a whole number of lines, 0 for no check")
    return value


def _e2e_command(value: Any) -> tuple[str, ...]:
    """A list of words, or the default's tuple; an empty one would run the test folder."""
    words = isinstance(value, list | tuple) and all(isinstance(w, str) for w in value)
    if not words or not value:
        raise ConfigError(f"[checks] in {PROJECT_TOML}: e2e_command must be a list of strings")
    return tuple(value)


def _words(key: str, value: Any) -> tuple[str, ...]:
    """A list of strings, none of them empty; a string alone is never read letter by letter."""
    if not isinstance(value, list | tuple) or not value:
        raise ValueError(f"{key} must be a list of strings")
    if not all(isinstance(word, str) and word for word in value):
        raise ValueError(f"{key} must be a list of strings, none empty")
    return tuple(value)


def _commands(key: str, value: Any) -> tuple[tuple[str, ...], ...]:
    """A list of commands, each a list of strings; an empty one runs nothing."""
    if not isinstance(value, list | tuple):
        raise ValueError(f"{key} must be a list of commands, each a list of strings")
    try:
        return tuple(_words(key, command) for command in value)
    except ValueError as exc:
        raise ValueError(f"{key} must be a list of commands, each a list of strings") from exc


def _exit_codes(key: str, value: Any) -> tuple[int, ...]:
    """A list of failing exit codes; 0 would take tests that pass for tests that fail."""
    if not isinstance(value, list | tuple) or not value:
        raise ValueError(f"{key} must be a list of exit codes")
    if not all(type(code) is int and code > 0 for code in value):
        raise ValueError(f"{key} must be a list of exit codes, whole numbers above 0")
    return tuple(value)


def _regexes(key: str, value: Any) -> tuple[str, ...]:
    patterns = _words(key, value)
    for pattern in patterns:
        try:
            re.compile(pattern)
        except re.error as exc:
            raise ValueError(f"{key} must be regexes: {pattern!r}: {exc}") from exc
    return patterns


def _is_pair(value: Any) -> bool:
    return isinstance(value, list) and len(value) == 2 and all(isinstance(w, str) for w in value)


def _layouts(value: Any) -> dict[str, tuple[tuple[str, str], ...]]:
    """A table of test folder → one ``[folder, suffix]`` pair, or a list of them (ADR 68)."""
    wrong = ValueError("layouts must be a table of test folder = [folder, suffix], or a list")
    if not isinstance(value, dict):
        raise wrong
    layouts = {}
    for folder, entry in value.items():
        pairs = [entry] if _is_pair(entry) else entry
        if not isinstance(pairs, list) or not pairs or not all(map(_is_pair, pairs)):
            raise wrong
        layouts[folder] = tuple((module, suffix) for module, suffix in pairs)
    return layouts


def project_checks(repo: Path) -> Checks:
    """The project's ``[checks]``; the defaults when its project.toml has none."""
    try:
        data = tomllib.loads((repo / PROJECT_TOML).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Checks()
    table, default = data.get("checks", {}), Checks()
    try:
        return Checks(
            test_dirs=tuple(table.get("test_dirs", default.test_dirs)),
            test_workers=int(table.get("test_workers", default.test_workers)),
            lint=_commands("lint", table.get("lint", default.lint)),
            fix=_commands("fix", table.get("fix", default.fix)),
            test=_words("test", table.get("test", default.test)),
            fix_suffixes=_words("fix_suffixes", table.get("fix_suffixes", default.fix_suffixes)),
            test_files=_words("test_files", table.get("test_files", default.test_files)),
            fails_on_main=_exit_codes(
                "fails_on_main", table.get("fails_on_main", default.fails_on_main)
            ),
            skip_patterns=_regexes(
                "skip_patterns", table.get("skip_patterns", default.skip_patterns)
            ),
            mypy=tuple(table.get("mypy", default.mypy)),
            translations=bool(table.get("translations", default.translations)),
            dependency_files=tuple(table.get("dependency_files", default.dependency_files)),
            dependency_dirs=tuple(table.get("dependency_dirs", default.dependency_dirs)),
            content=tuple(table.get("content", default.content)),
            e2e=tuple(table.get("e2e", default.e2e)),
            e2e_command=_e2e_command(table.get("e2e_command", default.e2e_command)),
            layouts=_layouts(table.get("layouts", {})),
            max_lines=_line_limit("max_lines", table.get("max_lines", default.max_lines)),
            max_test_lines=_line_limit(
                "max_test_lines", table.get("max_test_lines", default.max_test_lines)
            ),
            over_limit=()
            if table.get("over_limit", []) == []
            else _words("over_limit", table["over_limit"]),
            imports_at_top=_switch(
                "imports_at_top", table.get("imports_at_top", default.imports_at_top)
            ),
            imports_in_functions=_counts(
                "imports_in_functions", table.get("imports_in_functions", {})
            ),
        )
    except (TypeError, IndexError, ValueError) as exc:
        raise ConfigError(f"[checks] in {PROJECT_TOML}: {exc}") from exc


@dataclass(frozen=True)
class Shots:
    """``[shots]`` in ``.softfield/project.toml``: how the project's app is served for the
    review's pictures (ADR 40 item 2)."""

    prepare: str  # makes the throwaway data, in $SOFTFIELD_SHOTS_DATA
    serve: str  # starts the app on 127.0.0.1:{port}, in the tree being pictured
    live: str = ""  # where the owner opens the app: the dashboard's links, never the pictures


def project_shots(repo: Path) -> Shots | None:
    """The project's ``[shots]``; None without one: it gets no pictures."""
    try:
        data = tomllib.loads((repo / PROJECT_TOML).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{PROJECT_TOML}: {exc}") from exc
    table = data.get("shots")
    if table is None:
        return None
    if not isinstance(table, dict):
        raise ConfigError(f"[shots] in {PROJECT_TOML}: not a table")
    try:
        shots = Shots(
            prepare=str(table["prepare"]),
            serve=str(table["serve"]),
            live=str(table.get("live", "")),
        )
    except KeyError as exc:
        raise ConfigError(f"[shots] in {PROJECT_TOML}: {exc} is missing") from exc
    if "{port}" not in shots.serve:
        raise ConfigError(f"[shots] in {PROJECT_TOML}: serve must say {{port}}")
    return shots


@dataclass(frozen=True)
class Run:
    """``[run]`` in ``.softfield/project.toml``: the main service of the project's Docker Compose
    stack, the page its link opens (ADR 46 item 2), and the database file of its data folder
    ``look sql --app`` reads, when it holds several and the code doesn't name one (ADR 56
    item 2)."""

    service: str
    path: str = "/"
    db: str = ""


def project_run(repo: Path) -> Run | None:
    """The project's ``[run]``; None without one: it has no stack the Projects page can run."""
    try:
        data = tomllib.loads((repo / PROJECT_TOML).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{PROJECT_TOML}: {exc}") from exc
    table = data.get("run")
    if table is None:
        return None
    if not isinstance(table, dict):
        raise ConfigError(f"[run] in {PROJECT_TOML}: not a table")
    service = table.get("service")
    if not isinstance(service, str) or not service:
        raise ConfigError(f"[run] in {PROJECT_TOML}: service, the main service, is missing")
    db = table.get("db", "")
    if not isinstance(db, str) or "/" in db or ".." in db:
        raise ConfigError(f"[run] in {PROJECT_TOML}: db is a file's name in the data folder")
    return Run(service=service, path=str(table.get("path", "/")), db=db)


def worker_args(checks: Checks) -> list[str]:
    """pytest's arguments for the project's workers: none when it keeps one process."""
    return ["-n", str(checks.test_workers)] if checks.test_workers > 0 else []


def suite_args(checks: Checks) -> list[str]:
    """pytest's arguments for the whole suite: its folders, on its workers."""
    return [*worker_args(checks), *checks.test_dirs]


def read_protected(repo: Path) -> list[str]:
    lines = (repo / PROTECTED).read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]
