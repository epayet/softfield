"""Headless OpenCode runs, the ``opencode`` harness's adapter, and LM Studio's warm-up. What
reads and watches a run's events is shared with pi's adapter (`runner.pi`), which streams the same.

The agent's model picks the provider in the run's config (`opencode_config`): ``lmstudio/…`` is the
local model,
``ollama/<tag>`` an Ollama Cloud model through the local daemon (f1-18's probe). Both stream
the same events, so tokens and facts are read alike; only the local model is warmed up.
"""

import json
import os
import re
import sqlite3
import time
import tomllib
import urllib.request
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from runner import sandbox
from runner.agents import LOCAL_PROVIDER, Agent, JobResult, JobSpec, Refusal, is_local
from runner.claude import usage_limit_reset
from runner.config import HOME, PROJECT_TOML, machine_tables, read_tables

# Shared with Claude's adapter since f1-51; loop and the tests still find them here.
from runner.procs import LIVE_EVERY as LIVE_EVERY
from runner.procs import run_streaming as run_streaming
from runner.prompts import LONG_FILE, developer_instructions

# f4-05: OpenCode killed a shell call at 120 s, check-all included; 20 min is [timeouts] gate
SHELL_TIMEOUT_ENV = {"OPENCODE_EXPERIMENTAL_BASH_DEFAULT_TIMEOUT_MS": "1200000"}
# Beats a repo's own opencode.json, where OPENCODE_CONFIG doesn't (probed, ADR 41)
CONFIG_ENV = "OPENCODE_CONFIG_CONTENT"
_BASE_CONFIG = Path(__file__).parent / "templates" / "opencode.json"
PROJECT_CONFIG = ".softfield/opencode.json"


def _merged(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    both = dict(base)
    for key, value in over.items():
        old = both.get(key)
        both[key] = (
            _merged(old, value) if isinstance(old, dict) and isinstance(value, dict) else value
        )
    return both


def _add_machines_models(providers: dict[str, Any], repo: Path) -> None:
    """The machine's settings in the providers (F204 D6): LM Studio's address, and each
    `opencode` agent's model, one already listed keeping its entry. A folder with no
    project.toml is no project: nothing. One an attempt has broken is the gates' to say: the
    next attempt runs with the machine's own."""
    if not (repo / PROJECT_TOML).is_file():
        return
    try:
        tables = read_tables(repo)  # not load_config: only these two tables matter here
    except tomllib.TOMLDecodeError:
        tables = machine_tables()
    if address := tables.get("local_model", {}).get("base_url"):
        providers[LOCAL_PROVIDER]["options"]["baseURL"] = f"{address}/v1"
    for agent in tables.get("agents", {}).values():
        provider, _, model = str(agent.get("model", "")).partition("/")
        if agent.get("harness") == "opencode" and model:
            models = providers.setdefault(provider, {}).setdefault("models", {})
            models.setdefault(model, {"tool_call": True})


OUTPUT_ROOM = 16_384  # tokens kept free for an answer: a conversation is summarised before that
NO_THINKING = "none"  # what an OpenAI-style server calls the effort "off"


def _tell_model(providers: dict[str, Any], agent: Agent, context: int | None) -> None:
    """The agent's model with its thinking level, and the ``context`` LM Studio loaded it with:
    without one OpenCode never summarises, and LM Studio cuts the conversation (ADR 70)."""
    provider, _, name = agent.model.partition("/")
    model = providers.setdefault(provider, {}).setdefault("models", {}).setdefault(name, {})
    if context:
        model["limit"] = {"context": context, "output": OUTPUT_ROOM}
    if agent.effort:
        effort = NO_THINKING if agent.effort == "off" else agent.effort
        model["options"] = {**model.get("options", {}), "reasoningEffort": effort}


def project_config(repo: Path) -> dict[str, Any]:
    """The project's own `.softfield/opencode.json`; nothing without one, or with one an attempt
    has broken."""
    try:
        own = json.loads((repo / PROJECT_CONFIG).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return own if isinstance(own, dict) else {}


def opencode_config(repo: Path, agent: Agent | None = None, context: int | None = None) -> str:
    """The run's config, a project needing no opencode.json (ADR 41 item 2): providers and
    permissions, the machine's models, a project's own additions in its dot folder, and the
    factory's context; for ``agent``'s run, what `_tell_model` says of its model."""
    settings = json.loads(_BASE_CONFIG.read_text(encoding="utf-8"))
    _add_machines_models(settings["provider"], repo)
    settings = _merged(settings, project_config(repo))
    if agent is not None:
        _tell_model(settings["provider"], agent, context)
    settings["instructions"] = developer_instructions(HOME, repo)
    return json.dumps(settings)


@dataclass(frozen=True)
class TokenTotals:
    input: int = 0
    output: int = 0
    reasoning: int = 0
    steps: int = 0
    peak: int = 0  # the largest context one step sent, cached input included


@dataclass(frozen=True)
class StreamFacts:
    """What an attempt did, from OpenCode's event stream (ADR 12 items 4, 6 and 7)."""

    session_id: str = ""
    edit_streak: int = 0  # the longest run of edits without running a command
    refused: int = 0  # shell commands refused or failed to start
    edits: int = 0


@dataclass(frozen=True)
class OpencodeRun:
    exit_code: int | None  # None when it timed out
    duration_s: float
    tokens: TokenTotals
    facts: StreamFacts = StreamFacts()
    stderr: str = ""
    errors: str = ""  # the stream's error events, if any
    stopped: str = ""  # why it was stopped early, one of STOP_REASONS (f2-05)

    @property
    def timed_out(self) -> bool:
        return self.exit_code is None and not self.stopped


def _step_tokens(lines: Iterable[str]) -> Iterable[dict[str, Any]]:
    for event in events(lines):
        if event.get("type") == "step_finish":
            yield (event.get("part") or {}).get("tokens") or {}


def _prompt_tokens(tokens: dict[str, Any]) -> int:
    """The context one step sent, cached input included."""
    cache = tokens.get("cache") or {}
    return sum(
        int(n) for n in (tokens.get("input", 0), cache.get("read", 0), cache.get("write", 0))
    )


def parse_events(lines: Iterable[str]) -> TokenTotals:
    """Sum token usage over OpenCode's ``--format json`` step_finish events."""
    inp = out = reasoning = steps = peak = 0
    for tokens in _step_tokens(lines):
        inp += int(tokens.get("input", 0))
        out += int(tokens.get("output", 0))
        reasoning += int(tokens.get("reasoning", 0))
        steps += 1
        peak = max(peak, _prompt_tokens(tokens))
    return TokenTotals(input=inp, output=out, reasoning=reasoning, steps=steps, peak=peak)


EDIT_TOOLS = ("edit", "write", "patch", "multiedit")
# OpenCode keeps each session's parts, the developer's reasoning included (read-only here).
OPENCODE_DB = Path.home() / ".local" / "share" / "opencode" / "opencode.db"


def events(lines: Iterable[str]) -> Iterable[dict[str, Any]]:
    for line in lines:
        line = line.strip()
        if line.startswith("{"):
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def stream_facts(lines: Iterable[str]) -> StreamFacts:
    session, streak, longest, refused, edits = "", 0, 0, 0, 0
    for event in events(lines):
        session = session or str(event.get("sessionID") or "")
        if event.get("type") != "tool_use":
            continue
        part = event.get("part") or {}
        tool = part.get("tool")
        if tool in EDIT_TOOLS:
            edits += 1
            streak += 1
            longest = max(longest, streak)
        elif tool == "bash":
            streak = 0
            if (part.get("state") or {}).get("status") == "error":
                refused += 1
    return StreamFacts(session_id=session, edit_streak=longest, refused=refused, edits=edits)


def _file_length(path: Path, repo: Path, said: int) -> int:
    """A read's file's length: a capped read says only where it stopped, so a file of the
    repo's is counted (unchanged, the attempt having made no edit)."""
    if not (path.resolve().is_relative_to(repo.resolve()) and path.is_file()):
        return said
    with path.open("rb") as file:
        return sum(1 for _ in file)


def whole_reads(lines: Iterable[str], repo: Path) -> list[tuple[str, int]]:
    """The long files an attempt read whole (no ``offset`` or ``limit``), each once, in the
    order read: the path, from the repo's root if inside it, and its length."""
    found: dict[str, int] = {}
    for event in events(lines):
        part = event.get("part") or {}
        if event.get("type") != "tool_use" or part.get("tool") != "read":
            continue
        state = part.get("state") or {}
        asked = state.get("input") or {}
        if state.get("status") != "completed" or {"offset", "limit"} & asked.keys():
            continue
        metadata = state.get("metadata") or {}
        said = int((metadata.get("display") or metadata).get("totalLines") or 0)
        if said <= LONG_FILE or not asked.get("filePath"):
            continue
        path = Path(str(asked["filePath"]))
        inside = path.is_relative_to(repo)
        name = (path.relative_to(repo) if inside else path).as_posix()
        found[name] = _file_length(path, repo, said)
    return list(found.items())


def stream_errors(lines: Iterable[str]) -> str:
    """The stream's error events, one per line (their shape for a cloud refusal is unknown)."""
    errors = (event for event in events(lines) if event.get("type") == "error")
    return "\n".join(json.dumps(event.get("error") or event) for event in errors)


def empty_cause(refused: int, timed_out: bool) -> str:
    """Why an attempt changed nothing: it ran out of time, its commands were refused, or it
    stopped early (it thinks it's done, or asked something nobody answers)."""
    if timed_out:
        return "timeout"
    if refused:
        return "refused"
    return "stopped"


def _session_rows(db: Path, table: str, session_id: str) -> list[tuple[str, dict[str, Any]]]:
    """One OpenCode session's rows of ``table`` (part or message), oldest first, each its id
    and its data; empty if unavailable."""
    if not session_id or not db.is_file():
        return []
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            rows = con.execute(
                f"select id, data from {table} where session_id = ? order by time_created, id",  # noqa: S608 - our own two names
                (session_id,),
            ).fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return []
    found = []
    for row_id, data in rows:
        try:
            found.append((str(row_id), json.loads(data)))
        except json.JSONDecodeError:
            continue
    return found


def session_reasoning(db: Path, session_id: str) -> str:
    """The developer's thinking in one OpenCode session, oldest first; empty if unavailable."""
    parts = [part for _, part in _session_rows(db, "part", session_id)]
    return "\n\n".join(
        str(p["text"]).strip() for p in parts if p.get("type") == "reasoning" and p.get("text")
    )


def session_summaries(db: Path, session_id: str) -> frozenset[str]:
    """The messages in which OpenCode summarised the session: its stream shows each as a step
    like any other (1.18.32)."""
    rows = _session_rows(db, "message", session_id)
    return frozenset(message_id for message_id, message in rows if message.get("summary") is True)


# f2-05: in f1, 6 of 24 failed local attempts made no edit in 25-30 minutes, some thinking
# one phrase over and over; at each tick an attempt stuck like this is stopped. F93: 20 minutes,
# not 10: from 10 to 13 October, 16 of 29 attempts were stopped at 10 minutes while the first
# edits of the others came as late as 9.2. F338: the stop is plain again, the step in hand not
# waited for: F208 let it finish, until minute 35 at most, and none of the 7 attempts given that
# time since 18 November made an edit.
NO_EDIT_AFTER = 20 * 60.0
REPEAT_WINDOW = 4000  # the characters of reasoning, last first, that must all repeat
MAX_PHRASE = 200  # how long the repeated phrase may be
STOP_NO_EDIT = f"stopped: no edit after {NO_EDIT_AFTER / 60:.0f} min"  # stays true (stop_reason)
STOP_REPEATING = "stopped: repeating itself"
# F338 D2: a session's prompt only grows, so a step that sends much less has lost part of what
# was read; before the first edit nothing holds it, and the model only reads it all again.
# ADR 70: unless its harness summarised the conversation, which holds what mattered in it.
STOP_LOST = "stopped: lost what it read"
LOST_BELOW = 0.8  # of the largest earlier step's prompt
STOP_REASONS = (STOP_NO_EDIT, STOP_REPEATING, STOP_LOST)


def repeating(reasoning: str) -> bool:
    """Whether the last ``REPEAT_WINDOW`` characters of reasoning, its spacing ignored, are
    one phrase of at most ``MAX_PHRASE`` characters repeated."""
    tail = " ".join(reasoning.split())[-REPEAT_WINDOW:]
    if len(tail) < REPEAT_WINDOW:
        return False
    return any(tail[n:] == tail[:-n] for n in range(1, MAX_PHRASE + 1))


def lost_reading(lines: Iterable[str], summaries: Collection[str] = ()) -> bool:
    """Whether the latest finished step's prompt is under ``LOST_BELOW`` of the largest earlier
    one's. A step with no count says nothing. A summary starts the count again: pi's stream has
    an event for it; in OpenCode's it is a step, whose message ``summaries`` names."""
    prompts: list[int] = []
    for event in events(lines):
        part = event.get("part") or {}
        if event.get("type") == "compaction" or part.get("messageID") in summaries:
            prompts = []
        elif event.get("type") == "step_finish" and (n := _prompt_tokens(part.get("tokens") or {})):
            prompts.append(n)
    return len(prompts) > 1 and prompts[-1] < LOST_BELOW * max(prompts[:-1])


def stuck(
    lines: list[str],
    reasoning: str,
    elapsed: float,
    resumed: bool = False,
    summaries: Collection[str] = (),
) -> str:
    """Why an attempt so far should be stopped (one of ``STOP_REASONS``), or ''. A ``resumed``
    conversation starts with its room nearly full, and its edits before the stop aren't in this
    stream: a smaller prompt is no sign that it lost what it read (F420 D7)."""
    if not stream_facts(lines).edits:
        if not resumed and lost_reading(lines, summaries):
            return STOP_LOST
        if elapsed >= NO_EDIT_AFTER:
            return STOP_NO_EDIT
    return STOP_REPEATING if repeating(reasoning) else ""


def stop_reason(result: JobResult) -> str | None:
    """Why a developer's attempt was stopped early, or None if it wasn't."""
    return result.text if not result.ok and result.text in STOP_REASONS else None


def cannot_resume(result: JobResult) -> bool:
    """Whether a resumed session ended with an error before any step: OpenCode couldn't carry it
    on (one it no longer has exits with "Session not found" and no stream)."""
    early = result.timed_out or stop_reason(result) is not None
    return not result.ok and result.num_turns == 0 and not early


def warmup(base_url: str, model: str, timeout: int) -> float:
    """One sequential tiny request so LM Studio JIT-loads the model with the owner's settings."""
    body = json.dumps(
        {"model": model, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 1}
    ).encode()
    request = urllib.request.Request(  # noqa: S310 - base_url is our localhost config
        f"{base_url}/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - localhost
        response.read()
    return time.monotonic() - started


def loaded_context_length(base_url: str, model: str) -> int | None:
    try:
        with urllib.request.urlopen(f"{base_url}/api/v0/models/{model}", timeout=10) as r:  # noqa: S310
            data = json.load(r)
    except OSError:
        return None
    value = data.get("loaded_context_length")
    return int(value) if value else None


def run_opencode(
    repo: Path,
    model: str,
    title: str,
    prompt: str,
    timeout: int,
    log_path: Path,
    on_progress: Callable[[TokenTotals], None] | None = None,
    clock: Callable[[], float] = time.monotonic,
    writable: tuple[Path, ...] = (),
    resume: str | None = None,
    config: str | None = None,
) -> OpencodeRun:
    """One attempt. Its stream goes into ``log_path`` line by line; every ``LIVE_EVERY``
    seconds ``on_progress`` gets the tokens so far (f1 D3), and an attempt found ``stuck``
    is stopped (f2-05). Its reasoning isn't in the stream: OpenCode's database has it.
    ``resume``: a session to carry on with ``prompt``, judged on what it does from here only.
    ``config``: `opencode_config`'s, the repo's own by default."""
    named = ["--session", resume] if resume else ["--title", title]
    cmd = ["opencode", "run", "--format", "json", "-m", model, *named, prompt]
    thought = session_reasoning(OPENCODE_DB, resume) if resume else ""  # before this go

    def thinking(lines: list[str]) -> str:
        reasoning = session_reasoning(OPENCODE_DB, stream_facts(lines).session_id)
        return reasoning.removeprefix(thought).lstrip() if thought else reasoning

    def summaries(lines: list[str]) -> Collection[str]:
        return session_summaries(OPENCODE_DB, stream_facts(lines).session_id)

    env = {**os.environ, **SHELL_TIMEOUT_ENV, CONFIG_ENV: config or opencode_config(repo)}
    return watch(
        cmd,
        repo,
        timeout,
        log_path,
        env,
        thinking,
        summaries,
        on_progress=on_progress,
        clock=clock,
        writable=writable,
        resumed=resume is not None,
    )


def thinking_path(log_path: Path) -> Path:
    """Where an attempt's thinking goes: opencode-N[-M].jsonl keeps thinking-N[-M].md beside it."""
    _, _, number = log_path.stem.partition("-")
    return log_path.with_name(f"thinking-{number}.md")


def watch(
    cmd: list[str],
    repo: Path,
    timeout: int,
    log_path: Path,
    env: Mapping[str, str],
    thinking: Callable[[list[str]], str],
    summaries: Callable[[list[str]], Collection[str]] = lambda lines: (),
    *,
    on_progress: Callable[[TokenTotals], None] | None = None,
    clock: Callable[[], float] = time.monotonic,
    writable: tuple[Path, ...] = (),
    resumed: bool = False,
    stdin: int | None = None,
) -> OpencodeRun:
    """A developer's attempt, run and watched as `run_opencode` says, whichever program streams
    its events. ``thinking`` and ``summaries`` read the model's thinking and the messages that
    summarised its conversation, given the stream so far."""
    if writable:  # a bench copy: writes anywhere else fail (2026-10-06)
        cmd = sandbox.wrap(cmd, writable)
    started = time.monotonic()
    begun = clock()
    stopped = ""
    last_reasoning = ""
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def read() -> list[str]:
        return log_path.read_text(encoding="utf-8", errors="replace").splitlines()

    def tick() -> bool:
        nonlocal stopped, last_reasoning
        lines = read()
        if on_progress is not None:
            on_progress(parse_events(lines))
        elapsed = clock() - begun
        last_reasoning = thinking(lines)
        stopped = stuck(lines, last_reasoning, elapsed, resumed, summaries(lines))
        return bool(stopped)

    stderr, exit_code = run_streaming(
        cmd, repo, timeout, log_path, tick, clock=clock, env=env, stdin=stdin
    )
    lines = read()
    if stopped:
        marker = f"\n--- {stopped} ---\n"
        if last_reasoning:
            thinking_path(log_path).write_text(last_reasoning + "\n", encoding="utf-8")
    elif exit_code is None:
        marker = "\n--- timed out ---\n"
    else:
        marker = "\n--- stderr ---\n" + stderr
    with log_path.open("a", encoding="utf-8") as log:
        log.write(marker)
    return OpencodeRun(
        exit_code=exit_code,
        duration_s=time.monotonic() - started,
        tokens=parse_events(lines),
        facts=stream_facts(lines),
        stderr=stderr,
        errors=stream_errors(lines),
        stopped=stopped,
    )


# Errors that pass: the daemon down or restarting, an overload, a server error.
TRANSIENT_RE = re.compile(
    r"(ECONNREFUSED|ECONNRESET|connection (?:refused|reset)|socket hang up|overloaded"
    r"|\b50[234]\b|service unavailable|bad gateway|gateway time-?out)",
    re.IGNORECASE,
)


def classify(run: OpencodeRun, local: bool, now: datetime) -> tuple[Refusal | None, bool]:
    """An errored run's class (ADR 15 item 12): (a refusal, or None; whether it's transient).

    The local model never refuses: its errors are failures, and the gates judge its work as
    before. No Ollama refusal has been seen (f1-18), so a cloud error that names a limit is
    one, a passing one is transient, and any other is a possible limit with no reset, which
    the allowance cools down (ADR 15 item 2) rather than counting as a failed attempt.
    A timeout, or an attempt stopped stuck, is a failure everywhere, and so is a run with no
    stream at all: OpenCode never started, so no model refused (the bench's launcher, 2026-10-06).
    """
    text = "\n".join(t for t in (run.errors, run.stderr.strip()) if t)
    if local or run.exit_code is None or (run.exit_code == 0 and not run.errors):
        return None, False
    limited, resets_at = usage_limit_reset(text, now)
    if limited:
        return Refusal(None, resets_at), False
    if TRANSIENT_RE.search(text):
        return None, True
    if not (run.facts.session_id or run.tokens.steps or run.errors):
        return None, False
    return Refusal(None, None, certain=False), False


def job_result(run: OpencodeRun, agent: Agent, now: datetime) -> JobResult:
    """A watched run as the loop reads it."""
    refusal, transient = classify(run, is_local(agent), now)
    tokens, facts = run.tokens, run.facts
    failed = run.exit_code != 0 or bool(run.errors)
    if run.stopped:
        text = run.stopped
    elif run.timed_out:
        text = "timed out"
    else:
        text = (run.errors or run.stderr.strip())[:500]
    return JobResult(
        ok=not failed,
        text=text,
        duration_s=run.duration_s,
        usage={
            "input_tokens": tokens.input,
            "output_tokens": tokens.output,
            "reasoning_tokens": tokens.reasoning,
        },
        refusal=refusal,
        transient=transient,
        num_turns=tokens.steps,
        session_id=facts.session_id or None,
        peak_context=tokens.peak,
        edit_streak=facts.edit_streak,
        refused_commands=facts.refused,
        edits=facts.edits,
        timed_out=run.timed_out,
        model=agent.model,  # the stream doesn't name it; the agent's is exact
    )


class OpencodeAdapter:
    """A `JobSpec` as an ``opencode run`` on the agent's model. Its permissions are
    `opencode_config`'s: edits anywhere in the repo and the check commands, the developer's.
    ``on_progress`` gets the tokens so far every ``LIVE_EVERY`` seconds (f1 D3)."""

    def run(
        self,
        agent: Agent,
        spec: JobSpec,
        repo: Path,
        log_path: Path,
        now: datetime,
        on_progress: Callable[[TokenTotals], None] | None = None,
    ) -> JobResult:
        run = run_opencode(
            repo,
            agent.model,
            spec.title or spec.role,
            spec.whole_prompt,
            spec.timeout,
            log_path,
            on_progress=on_progress,
            writable=spec.writable,
            resume=spec.resume,
            config=opencode_config(repo, agent, spec.context),
        )
        return job_result(run, agent, now)


ADAPTER = OpencodeAdapter()
