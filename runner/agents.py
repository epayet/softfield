"""Agents, roles and the neutral job spec (ADR 14 items 2–4; ADR 15 items 2, 9 and 12).

An agent is a harness plus a model, declared in the machine's factory.toml with its id
(`<harness>-<model>`, D6) and one rating. A role names the agents that may do it. A job is
a `JobSpec`; the adapter for its agent's harness translates the spec into that harness's
tools, runs it, and returns a `JobResult` whose error is a limit, transient or a failure.
The loop owns waiting, parking and retrying.
"""

import importlib
import shlex
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, cast

if TYPE_CHECKING:
    from collections.abc import Callable

    from runner.config import Checks  # config.py is above this one
    from runner.local_model import TokenTotals  # and so is local_model.py

ANY = "**"  # an edit glob for the whole repo
# No job may run git beyond the read-only tools, the owner's commands, or the loop itself; nor a
# prefix of any of them (`uv run`), as `softfield` or as `uv run softfield`, its form inside
# Softfield's own repo (ADR 30).
_REFUSED_COMMANDS = (
    "git",
    *(
        f"{name} {c}"
        for name in ("softfield", "uv run softfield")
        for c in ("signoff", "accept", "reject", "milestone", "run", "review")
    ),
)
# Words that only start the tool named after them: alone, each would allow any tool.
_LAUNCHERS = frozenset(
    [
        "uv",
        "run",
        "exec",
        "npm",
        "npx",
        "pnpm",
        "yarn",
        "bun",
        "bunx",
        "deno",
        "poetry",
        "bundle",
        "docker",
        "compose",
        "python",
        "python3",
        "-m",
        "node",
        "sh",
        "bash",
        "make",
        "cargo",
        "go",
        "php",
        "ruby",
        "perl",
        "uvx",
        "pipx",
        "pdm",
        "hatch",
    ]
)
# Words that run whatever follows them, after arguments of their own: only the whole command is
# safe.
_WRAPPERS = frozenset(["env", "timeout", "time", "nice", "nohup", "xargs", "sudo"])
GIT_READ_COMMANDS = ("git diff", "git log", "git show")  # the runner commits, never a job

# ADR 15 item 12's error classes
LIMIT, TRANSIENT, FAILURE = "limit", "transient", "failure"
LOGIN = "login"  # the harness's login has expired: only the owner can end it (bug-59)


def refused_command(command: str) -> bool:
    """Whether allowing the prefix ``command`` would allow git or one of the owner's commands."""
    return any(
        command == r or command.startswith(r + " ") or r.startswith(command + " ")
        for r in _REFUSED_COMMANDS
    )


def command_prefix(command: tuple[str, ...]) -> str:
    """The Bash prefix for one of the project's commands: up to the tool it names (``uv run
    ruff``, ``npx vitest``). A flag before the tool may take a value, so then it's the whole
    command, as after a wrapper (``env``). Quoted as a shell needs it, as a job types it."""
    for i, word in enumerate(command):
        if word in _WRAPPERS or (word.startswith("-") and word != "-m"):
            break
        if word not in _LAUNCHERS:
            return shlex.join(command[: i + 1])
    return shlex.join(command)


def check_commands(checks: "Checks") -> tuple[str, ...]:
    """The command prefixes a job may run to check its work (F121 D6): the project's lint, fix,
    test and mypy commands, and ``softfield check-all``. One that ``refused_command`` names is
    left out."""
    commands = (checks.test, *checks.lint, *checks.fix)
    prefixes = [command_prefix(c) for c in commands]
    # a uv project's job may run mypy with no targets of its own, as it always could
    if checks.mypy or any(c[:2] == ("uv", "run") for c in commands):
        prefixes.append("uv run mypy")
    allowed = (p for p in prefixes if not refused_command(p))
    return tuple(dict.fromkeys((*allowed, "softfield check-all")))


@dataclass(frozen=True)
class WindowSeed:
    """A starting guess at one of an agent's allowance windows; learned after (ADR 15 item 2)."""

    name: str  # "five_hour", "seven_day", "month", …
    capacity: float | None = None  # None: unknown, used until refused


@dataclass(frozen=True)
class Agent:
    id: str  # `<harness>-<model>` (D6)
    harness: str  # "claude", "opencode", "pi", "copilot"
    model: str  # as the harness names it
    rating: int  # 1–10, the lead's estimate until results move it (ADR 15 item 9)
    windows: tuple[WindowSeed, ...] = ()
    co_author: str = ""  # `Name <email>` for its commits' co-author line; "": `gitops.co_author`
    effort: str = ""  # how hard it thinks, in its harness's words; "": its own default


LOCAL_PROVIDER = "lmstudio"


def is_local(agent: Agent) -> bool:
    """Whether the agent's model is LM Studio's (``lmstudio/…``) rather than a cloud one."""
    return agent.model.split("/", 1)[0] == LOCAL_PROVIDER


def local_model(agent: Agent) -> str:
    """The agent's model as LM Studio names it: its own, not `[local_model]`'s, or LM Studio
    would swap the two at every attempt."""
    return agent.model.partition("/")[2]


# The harnesses that run a local or cloud model for a developer. Each logs its run as the events
# `runner.local_model` reads (`.jsonl`), so an attempt can be watched, stopped and sandboxed.
STREAMED = ("opencode", "pi")


def streamed(agent: Agent) -> bool:
    return agent.harness in STREAMED


def log_suffix(agent: Agent) -> str:
    return ".jsonl" if streamed(agent) else ".log"


@dataclass(frozen=True)
class JobSpec:
    role: str  # an ADR 14 role: "direction", "checkpoint", "lead-ticket", …
    prompt: str
    timeout: int  # seconds
    edit: tuple[str, ...] = ()  # globs it may write, ANY for anywhere; none: read-only
    commands: tuple[str, ...] = ()  # command prefixes it may run
    resume: str | None = None  # a session to carry on, where the harness keeps them
    title: str = ""  # the session's name, where the harness shows one
    # Sandboxed: it may write only under these folders (runner/sandbox.py; the bench's copy).
    # The ``STREAMED`` harnesses only; empty: no sandbox.
    writable: tuple[Path, ...] = ()
    # The factory's context (ADR 41 item 2): the system prompt where the harness has one
    system: str = ""
    # ADR 33: web search and fetch; reads then narrow to the repo and the live docs (Claude only)
    web: bool = False
    # The tokens LM Studio loaded the model with, so its harness summarises the conversation
    # before it is full (ADR 70); None: unknown
    context: int | None = None

    @property
    def read_only(self) -> bool:
        return not self.edit

    @property
    def whole_prompt(self) -> str:
        """For a harness with no system prompt of its own."""
        return self.system + self.prompt


@dataclass(frozen=True)
class Reading:
    """One of an agent's allowance windows as its harness reported it (ADR 15 item 3)."""

    window: str  # "five_hour" | "seven_day" (Claude) | "month" (Copilot)
    utilization: float  # the share used, 0–1
    resets_at: datetime


@dataclass(frozen=True)
class Refusal:
    """A job stopped by a limit. ``certain`` is False when the error only looks like one."""

    window: str | None
    resets_at: datetime | None
    certain: bool = True


@dataclass(frozen=True)
class JobResult:
    ok: bool
    text: str
    duration_s: float
    usage: dict[str, int] = field(default_factory=dict)  # tokens, by kind
    requests: float = 0.0  # for a harness metered in requests
    cost_usd: float | None = None  # the harness's API-equivalent price (f1 D7)
    refusal: Refusal | None = None
    transient: bool = False  # a lost connection, an overload, a server error
    login_expired: bool = False
    num_turns: int = 0
    session_id: str | None = None
    readings: tuple[Reading, ...] = ()  # every window reading, in order
    unread: str = ""  # why its harness's allowance couldn't be read after it, in one line
    model: str = ""  # the exact model it ran on, as its harness reported it (f2-04)
    # What a developer's attempt did, where the harness streams it (ADR 12 items 4, 6 and 7)
    peak_context: int = 0  # the largest context one step sent
    edit_streak: int = 0  # the longest run of edits without running a command
    refused_commands: int = 0
    edits: int = 0
    timed_out: bool = False

    @property
    def error(self) -> str | None:
        if self.ok:
            return None
        if self.refusal is not None:
            return LIMIT
        if self.login_expired:
            return LOGIN
        return TRANSIENT if self.transient else FAILURE


class Adapter(Protocol):
    def run(
        self, agent: Agent, spec: JobSpec, repo: Path, log_path: Path, now: datetime
    ) -> JobResult: ...


class StreamedAdapter(Protocol):
    """A ``STREAMED`` harness's: it says its tokens so far as it runs."""

    def run(
        self,
        agent: Agent,
        spec: JobSpec,
        repo: Path,
        log_path: Path,
        now: datetime,
        on_progress: "Callable[[TokenTotals], None] | None" = None,
    ) -> JobResult: ...


class UnknownHarness(KeyError):
    pass


# A harness's adapter is its module's ``ADAPTER``, imported when first asked for.
HARNESSES = {
    "claude": "runner.claude",
    "opencode": "runner.local_model",
    "pi": "runner.pi",
    "copilot": "runner.copilot",
}


def adapter_for(harness: str) -> Adapter:
    if harness not in HARNESSES:
        raise UnknownHarness(f"no adapter for the harness {harness!r}")
    return cast(Adapter, importlib.import_module(HARNESSES[harness]).ADAPTER)


def streamed_adapter(harness: str) -> StreamedAdapter:
    if harness not in STREAMED:
        raise UnknownHarness(f"{harness!r} streams no events")
    return cast(StreamedAdapter, adapter_for(harness))
