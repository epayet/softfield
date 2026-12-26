"""A developer ticket's job (F290 D1): its attempts, gates, direction, merge, red main and
block. `runner.loop` schedules it; the lead and review jobs import what they share with it."""

import hashlib
import itertools
import sqlite3
import time
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from functools import partial
from http.client import HTTPException
from pathlib import Path
from typing import Any

from runner import (
    checks,
    config,
    console,
    messages,
    metrics,
    notify,
    planner,
    procs,
    prompts,
    router,
    session,
    waits,
)
from runner.agents import (
    ANY,
    GIT_READ_COMMANDS,
    LOGIN,
    Agent,
    JobResult,
    JobSpec,
    Refusal,
    adapter_for,
    check_commands,
)
from runner.claude_job import (
    LOGIN_CHECK,
    LOGIN_HELD,
    LOGIN_REASON,
    Parked,
    _login_expired,
    _note_unread,
    _record_readings,
)
from runner.config import Checks, project_checks, read_protected
from runner.gates import (
    BLOCKED_FILE,
    NO_CHANGES,
    GateContext,
    GateResult,
    autoformat,
    grown,
    hint_for,
    is_test_file,
    outside_allowed,
    parse_blocked,
    run_gates,
)
from runner.gitops import (
    LOCAL_MODEL_AGENT,
    GitError,
    with_trailers,
)
from runner.local_model import ADAPTER as OPENCODE
from runner.local_model import (
    OPENCODE_DB,
    STOP_LOST,
    TokenTotals,
    cannot_resume,
    empty_cause,
    is_local,
    loaded_context_length,
    session_reasoning,
    stop_reason,
    stream_facts,
    warmup,
    whole_reads,
)
from runner.rating_store import current_ratings, rate_finished
from runner.report import TaskRecord
from runner.session import (
    FIVE_HOUR_KIND,
    LAST_ATTEMPT,
    PLANNER,
    RUNNER_AGENT,
    Session,
    Ticker,
    _attempt_end,
    _catch_up,
    _direction_reason,
    _finish_attempt,
    _has_branch,
    _record,
    _record_refusal,
    _rel,
    _row_waits,
    _set_in_flight,
    _tokens_in,
    _tokens_out,
    attempt_progress,
    candidates,
    doing,
    enqueue,
    find_row,
    finish_row,
    lead_work_ready,
    local_wip_commit,
    next_number,
    park_row,
    record_start,
    record_ticket,
    runner_commit,
    with_progress,
)
from runner.state import State, save_state
from runner.tasks import (
    Task,
    TaskError,
    append_footer,
    blocked_ids,
    load_dir,
    parse_task,
    preflight,
)
from runner.waits import (
    agent_windows,
    claude_hold,
)

# A local attempt cut off before its gates ran: what the next attempt is told.
INTERRUPTED_GATE = "interrupted"
INTERRUPTED_OUTPUT = (
    "The attempt was cut off (a Ctrl-C, a crash or a reboot) before its gates ran. Its changes"
    " are committed on this branch."
)
# f2-05: an attempt stopped stuck isn't judged by the gates; the next is told why it stopped.
STOPPED_GATE = "stopped"
STOPPED_OUTPUT = (
    "The attempt was stopped early ({why}): it was getting nowhere. Its"
    " changes so far are committed on this branch. Make one small edit at a time, starting now,"
    " and don't plan the whole change before the first."
)
# F338 D2: one stopped for losing what it read is told what filled its room.
STOPPED_LOST_OUTPUT = (
    "The attempt was stopped early ({why}): its room filled before its first edit, and part of"
    " what it had read was dropped.{whole}\nThis time, read only the parts you need: Grep for a"
    " name, then Read with offset and limit."
)
WHOLE_READS = "\nThese long files were read whole:\n{files}"


def stopped_output(why: str, log: Path, repo: Path) -> str:
    """What the attempt after a stopped one is told; ``log`` is the stopped one's stream."""
    if why != STOP_LOST:
        return STOPPED_OUTPUT.format(why=why)
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    files = "\n".join(f"- {name} ({length} lines)" for name, length in whole_reads(lines, repo))
    return STOPPED_LOST_OUTPUT.format(why=why, whole=files and WHOLE_READS.format(files=files))


def route_developer(
    s: Session,
    task: Task,
    role: str,
    attempt: int,
    *,
    failed: str | None,
    refused: Collection[str],
    last_resort: bool = False,
) -> router.Route:
    """Who takes this attempt (ADR 15 items 6–7). Expected costs are left at 0, as for a lead
    ticket (``LEAD_COST``): no agent's share of a window per job is learned yet, so where it
    stands against its pace line decides. Lead work comes first (ADR 16 item 2), but for the
    last attempt, which only Claude's real limit holds (ADR 58 item 3), and for the attempts
    before it while Claude's week has room to spare: they go to the agents `[roles] last-attempt`
    lists (ADR 66 item 2), and as ever once each has refused this one. As the ``last_resort``
    (ADR 58 item 4), the local model takes it: Claude is out."""
    at = session.now()
    agents = candidates(s, role)
    ticket = router.Ticket(task.id, task.difficulty)
    if last_resort:
        local = [a for a in (*agents, *candidates(s, "developer")) if is_local(a)][:1]
        if local:
            return router.Route(
                local[0],
                f"{local[0].id} takes attempt {attempt} as the last resort:"
                " Claude is out and nothing else can start",
            )
    room = None
    if role != LAST_ATTEMPT and attempt < s.cfg.max_attempts:
        room = waits.claude_room(s.cfg, waits._windows_now(s, at), at)
    if room is not None:
        listed = candidates(s, LAST_ATTEMPT)
        if any(a.harness not in router.READ_ONLY_HARNESSES and a.id not in refused for a in listed):
            agents = listed
        else:
            room = None
    return router.route(
        role,
        ticket,
        attempt,
        agents,
        current_ratings(s),
        agent_windows(s, agents, at),
        {},
        at,
        failed=failed,
        refused=refused,
        lead_ready=lead_work_ready(s),
        five_hour_cap=s.cfg.developer_five_hour_cap,
        room=room.words if room is not None else "",
    )


# --- one task ---------------------------------------------------------------------


def _check_context(s: Session) -> None:
    """Record the context LM Studio loaded, for the report. The owner sets it there, not here."""
    if s.context_checked:
        return
    s.context_checked = True
    loaded = s.context_limit = loaded_context_length(s.cfg.lm_base_url, s.cfg.lm_model)
    if loaded:
        s.report.notes.append(f"LM Studio loaded the model with {loaded:,} tokens of context.")


def _read_blocked(repo: Path) -> str | None:
    path = repo / BLOCKED_FILE
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    path.unlink()
    return text


def _prompt(
    task: Task,
    last: GateResult | None,
    *,
    timed_out: bool = False,
    direction: str = "",
    reset: str = "",
    earlier: Collection[str] = (),
    kept: Collection[str] = (),
    paused: Collection[str] | None = None,
    project: Checks | None = None,
) -> str:
    """The developer's prompt. A retry builds on the branch unless ``reset`` says why it was
    reset (`prompts.RESET`); a requeued ticket's first attempt lists the ``earlier`` run's
    files left on its branch, and a retry after a timeout the files ``kept`` on it. An attempt
    the owner skipped goes on told it was ``paused``, with the files it had changed (F381 D3),
    before the gate output a last attempt has to mend. ``project``: its ``[checks]``, whose
    commands the gate's hint names; the defaults without one."""
    note = ""
    if paused is not None:
        note = prompts.PAUSED.format(files=", ".join(paused) or "none")
    if last is None:
        if earlier and not note:
            note = prompts.EARLIER.format(files=", ".join(earlier))
        return prompts.local_prompt(task, note)
    branch = prompts.RESET[reset] if reset else prompts.KEPT
    if direction:
        template, hint = prompts.DIRECTED, ""
    else:
        template = prompts.FRESH if reset else prompts.RETRY
        hint = hint_for(last.name, project or Checks())
    extra = template.format(
        gate=last.name, hint=hint, output=last.output, direction=direction, branch=branch
    )
    # After a reset there is nothing of the timed-out attempt left to keep
    cut_short = ""
    if timed_out and not reset:
        cut_short = prompts.TIMED_OUT
        if kept:
            cut_short += prompts.TIMED_OUT_FILES.format(files=", ".join(kept))
    return prompts.local_prompt(task, note + cut_short + extra)


RESET_LINE = "reset: true"


def split_reset(direction: str) -> tuple[str, bool]:
    """A direction without its ``reset: true`` line, and whether it had one (ADR 15 item 7)."""
    lines = direction.splitlines()
    kept = [line for line in lines if line.strip().lower() != RESET_LINE]
    return "\n".join(kept).strip(), len(kept) != len(lines)


def _start_attempt(s: Session, branch: str, reset: str) -> str:
    """Put the ticket's branch in place for its next attempt: its work so far, caught up with
    main, unless ``reset`` (why) asks for main itself. Returns why it was reset, if it was."""
    if not reset and _has_branch(s.git, branch):
        if _catch_up(s, branch):
            return ""
        reset = "conflict"
    s.git.fresh_branch(branch, s.git.main)
    return reset


# Failures the gate output explains by itself; anything else earns the lead's direction.
MECHANICAL = ("lint", "translations", NO_CHANGES)


# The structure gates, and what a failure of each needs planned (ADR 55 item 6)
STRUCTURE_NEEDS = {"size": "a planned split", "imports": "a planned move of the shared code"}


def _block_structure(s: Session, task: Task, rec: TaskRecord, failed: GateResult) -> None:
    """A ticket never fixes a structure check itself: blocked at once, its work kept on its
    branch. "stopped", as a lead ticket's block is, so no escalation is queued. Code that got
    better needs only a smaller number, in a file a developer can't edit."""
    s.git.checkout(s.git.main)
    rec.result = "stopped"
    lines = failed.output.splitlines()
    worse = grown(lines)
    needs = STRUCTURE_NEEDS[failed.name] if worse else f"that change in {config.PROJECT_TOML}"
    rec.note = f"{(worse or lines)[0]}; it needs {needs}"
    block(s, task.path, rec.note)


def needs_direction(failures: list[str], timeouts: list[bool]) -> bool:
    """Whether the last attempt gets the lead's direction (ADR 12 item 6)."""
    if any(timeouts):
        return True
    if len(failures) >= 2 and failures[-1] == failures[-2]:
        return True
    return any(f not in MECHANICAL for f in failures)


def _save_thinking(rec: TaskRecord, logs: Path, repo: Path) -> list[str]:
    """Write the developer's thinking per attempt next to the logs; returns the files written."""
    written = []
    for attempt, session_id in enumerate(rec.sessions, start=1):
        text = session_reasoning(OPENCODE_DB, session_id)
        if text:
            path = logs / f"thinking-{attempt}.md"
            path.write_text(text + "\n", encoding="utf-8")
            written.append(path.relative_to(repo).as_posix())
    return written


def _direction_needs(
    s: Session,
    rec: TaskRecord,
    logs: Path,
    timeouts: list[bool],
    last: GateResult | None,
    reset: str,
) -> dict[str, Any]:
    """What a queued direction and the last attempt after it read of the attempts so far,
    and why that attempt starts from main, if it does (`prompts.RESET`)."""
    return {
        "logs": _rel(s, logs),
        "gate": last.name if last else "",
        "output": last.output if last else "",
        "gate_failures": list(rec.gate_failures),
        "timeouts": list(timeouts),
        "reset": reset,
    }


def _wait_for_direction(s: Session, task: Task, rec: TaskRecord) -> None:
    """The ticket waits, behind its queued last attempt (ADR 22 item 1, ADR 58) or for Claude's
    reset (`_park_attempt`): back on main, this attempt not counted, its record kept for when it
    goes on."""
    s.git.checkout(s.git.main)
    rec.attempts -= 1  # this attempt hasn't run
    rec.result = "parked"
    s.waiting[task.id] = rec


def _queue_direction(
    s: Session,
    task: Task,
    rec: TaskRecord,
    logs: Path,
    timeouts: list[bool],
    last: GateResult | None,
    reset: str,
) -> None:
    """Before the last attempt: queue it in the place the lead's direction had (ADR 58,
    F294 D1), for the first agent `[roles] last-attempt` lists that may start. Its thinking so
    far is saved now."""
    _save_thinking(rec, logs, s.repo)
    needs = _direction_needs(s, rec, logs, timeouts, last, reset)
    enqueue(s, LAST_ATTEMPT, task.id, _direction_reason(task.id, rec.gate_failures), **needs)
    _wait_for_direction(s, task, rec)


def _last_attempt_hold(s: Session) -> Parked | None:
    """Why a queued last attempt waits for Claude now (ADR 58 item 4): a Claude agent is
    listed for it and Claude is held, as the direction was. None: it runs."""
    if not any(a.harness == router.CLAUDE for a in candidates(s, LAST_ATTEMPT)):
        return None
    if (hold := claude_hold(s, session.now())) is None:
        return None
    return Parked(hold.until, hold.five_hour, hold.login)


def _park_direction(
    s: Session,
    task: Task,
    rec: TaskRecord,
    parked: Parked,
    logs: Path,
    timeouts: list[bool],
    last: GateResult | None,
    reset: str,
) -> None:
    """Hold a developer ticket at its last attempt until Claude's reset, with what its attempts
    left for the last attempt to read."""
    if not _row_waits(s, LAST_ATTEMPT, task.id):  # parked before it ran: Claude was limited
        s.log(
            console.paused(
                RUNNER_AGENT,
                f"{task.id} waits for its last attempt",
                parked.resets_at,
                session.now(),
            )
        )
        what = "login" if parked.login else "reset"
        s.report.notes.append(f"Parked {task.id}: its last attempt waits for Claude's {what}.")
    needs = _direction_needs(s, rec, logs, timeouts, last, reset)
    if parked.login:
        needs[LOGIN_HELD] = True
    park_row(s, LAST_ATTEMPT, task.id, parked.resets_at, parked.five_hour, **needs)
    _wait_for_direction(s, task, rec)


DEVELOPER_PARK = "developer"  # the kind of a ticket's entry in ``State.parked`` (F204 D5)


def _park_attempt(
    s: Session,
    task: Task,
    rec: TaskRecord,
    parked: Parked,
    logs: Path,
    timeouts: list[bool],
    last: GateResult | None,
    reset: str,
    failed_agent: str | None,
) -> None:
    """Hold a developer ticket whose attempt Claude's limit refused, or its expired login, with no
    other developer to take it (F204 D5): parked as a lead ticket is, so the queue goes on and it
    goes first after the reset, with what its earlier attempts left. The refused one costs
    nothing."""
    needs = _direction_needs(s, rec, logs, timeouts, last, reset)
    if parked.login:
        needs[LOGIN_HELD] = True
    s.state.parked[task.id] = {
        "kind": DEVELOPER_PARK,
        "branch": f"task/{task.id}",
        "session_id": "",
        "resets_at": parked.resets_at.isoformat(),
        "failed_agent": failed_agent,
        **needs,
    }
    save_state(s.state, s.state_path)
    why = LOGIN_REASON if parked.login else "Claude usage limit"
    s.log(console.paused(RUNNER_AGENT, f"{why}, {task.id} parked", parked.resets_at, session.now()))
    s.report.notes.append(f"Parked {task.id} ({DEVELOPER_PARK}): {why}.")
    _wait_for_direction(s, task, rec)


DIRECTION_ROLE = "direction"  # Copilot's job: past Opus directions count with it (F294 D4)
ADVICE_FILE = "direction.md"  # in the ticket's logs, as the lead's direction was


def _copilot_direction(s: Session, task: Task, logs: Path, timeouts: Sequence[bool]) -> str | None:
    """The last resort's direction (ADR 58 item 4, F294 D4): the first agent `[roles]
    checkpoint-stand-in` lists that its month's pace permits, as for a pre-review, reads the
    attempts read-only and answers in its reply, kept as the ticket's advice file. None when
    none may start, or its job failed or said nothing."""
    from runner.review_job import STAND_IN  # it imports this module

    agents = [s.cfg.agents[agent_id] for agent_id in s.cfg.roles.get(STAND_IN, ())]
    if not agents:
        return None
    at = session.now()
    routed = router.stand_in(
        agents, agent_windows(s, agents, at), at, (), "no other work can start", paced=True
    )
    if routed is None:
        s.report.notes.append(f"No direction for {task.id}'s last attempt: no stand-in may run.")
        return None
    agent = routed.agent
    (logs / "last.diff").write_text(s.git.diff(s.git.main), encoding="utf-8")
    thinking = sorted(_rel(s, p) for p in logs.glob("thinking-*.md"))
    job = JobSpec(
        DIRECTION_ROLE,
        prompts.DIRECTION.format(
            id=task.id,
            task=_rel(s, task.path),
            logs=_rel(s, logs),
            thinking=", ".join(thinking) or "none",
            timeouts=sum(timeouts),
        ),
        s.cfg.claude_timeout,
        title=f"{task.id} direction",
    )
    number = next_number(s, task.id, DIRECTION_ROLE)
    log = logs / f"direction-{number}-{agent.id}.log"
    s.log(console.start(agent.id, f"{DIRECTION_ROLE} for {task.id}"))
    job_id = record_start(
        s,
        task.id,
        task.milestone,
        DIRECTION_ROLE,
        agent.id,
        attempt=number,
        log_path=_rel(s, log),
        routing_reason=routed.reason,
    )
    result = with_progress(
        partial(adapter_for(agent.harness).run, agent, job, s.repo, log, session.now()),
        partial(_log_running, s, agent.id, DIRECTION_ROLE),
    )
    _record_readings(s, agent.id, result.readings)
    _note_unread(s, result)
    _record_refusal(s, agent.id, result, "a direction")
    advice = result.text.strip() if result.ok else ""
    _finish_attempt(s, job_id, result, "passed" if advice else "failed")
    if not advice:
        s.report.notes.append(f"{agent.id}'s direction for {task.id} failed: {result.text[:300]}")
        return None
    (logs / ADVICE_FILE).write_text(advice + "\n", encoding="utf-8")
    return advice


def _finish_escalation(
    s: Session, task: Task, rec: TaskRecord, reason: str, logs: Path, detail: str = ""
) -> None:
    branch = f"task/{task.id}"
    if s.git.current_branch() == branch:
        (logs / "last.diff").write_text(s.git.diff(s.git.main), encoding="utf-8")
        s.git.checkout(s.git.main)
    target = s.tasks_dir("escalated") / task.path.name
    s.git.move(task.path, target)
    append_footer(
        target,
        {
            "result": "escalated",
            "reason": reason,
            "attempts": rec.attempts,
            "tokens": rec.tokens_in + rec.tokens_out,
            "logs": logs.relative_to(s.repo).as_posix(),
        },
    )
    runner_commit(
        s,
        messages.escalation_message(task.id, reason, detail, logs.relative_to(s.repo).as_posix()),
    )
    record_ticket(s, target)
    rec.note = reason
    where = f"logs in {logs.relative_to(s.repo).as_posix()}"
    s.log(console.stopped(task.id, "escalated", reason, where, waiting_behind(s, task.id)))


def waiting_behind(s: Session, task_id: str) -> int:
    """How many ready tickets wait, directly or not, on a stopped one."""
    return len(blocked_ids(load_dir(s.tasks_dir("ready"), s.cfg.default_max_diff), {task_id}))


def _logs_dir(run_dir: Path, task_id: str) -> Path:
    """A fresh log folder, so a requeued task's second run doesn't overwrite the first."""
    logs, n = run_dir / task_id, 1
    while logs.exists():
        n += 1
        logs = run_dir / f"{task_id}-run{n}"
    logs.mkdir(parents=True)
    return logs


def _tally(rec: TaskRecord, run: JobResult) -> None:
    rec.model_s += run.duration_s
    rec.tokens_in += _tokens_in(run)
    rec.tokens_out += _tokens_out(run)
    rec.steps += run.num_turns
    rec.sessions.append(run.session_id or "")
    rec.edit_streak = max(rec.edit_streak, run.edit_streak)
    rec.timeouts += run.timed_out


def _log_running(s: Session, agent: str, what: str, elapsed: float) -> None:
    s.log(console.running(agent, what, elapsed))


def _reset_of(s: Session, refusal: Refusal) -> datetime:
    """When a refused attempt may go again: the limit's reset, or with none given
    ``backoff_min`` from now, as `claude_job._park`; never at once."""
    at = session.now()
    resets = refusal.resets_at or at + timedelta(seconds=s.cfg.backoff_min)
    return max(resets, at + timedelta(minutes=1))


def _ticket_hash(task: Task) -> str:
    """What the ticket's file says now, to tell whether a stopped conversation was told the same."""
    return hashlib.sha256(task.path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Conversation:
    """A stopped attempt's OpenCode session, to carry on with a short prompt (F420 D7)."""

    session_id: str
    agent: str
    prompt: str


def _run_opencode(
    s: Session,
    agent: Agent,
    spec: JobSpec,
    log: Path,
    progress: Callable[[TokenTotals], None],
    carried: Conversation | None,
) -> JobResult:
    """An OpenCode attempt: in the ``carried`` conversation, else, or when OpenCode can't carry it
    on, in a new one with ``spec``'s own prompt (the failed go's log is kept as ``…-resume``).
    Stopped by the owner, its session goes into the in-flight entry (F420 D7)."""

    def go(spec: JobSpec) -> JobResult:
        try:
            return OPENCODE.run(agent, spec, s.repo, log, session.now(), on_progress=progress)
        except procs.Skipped:
            if log.is_file():
                lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
                session._in_flight_session(s, stream_facts(lines).session_id)
            raise

    if carried is not None:
        run = go(replace(spec, prompt=carried.prompt, resume=carried.session_id))
        if not cannot_resume(run):
            return run
        if log.is_file():
            log.rename(log.with_name(f"{log.stem}-resume{log.suffix}"))
        if s.state.in_flight is not None:
            s.state.in_flight["session_id"] = ""
            save_state(s.state, s.state_path)
        s.log(f"[{agent.id}] its conversation can't be carried on ({run.text}): a new one starts")
    return go(spec)


def _develop(
    s: Session,
    task: Task,
    rec: TaskRecord,
    role: str,
    attempt: int,
    what: str,
    prompt: str,
    logs: Path,
    branch: str,
    *,
    directed: bool,
    project: Checks,
    failed: str | None = None,
    last_resort: bool = False,
    conversation: Conversation | None = None,
) -> tuple[str, JobResult, int | None, int | None, Path]:
    """One developer attempt, on the agent the router picks (``failed``: the agent of the
    attempt before, for a step up). A refusal doesn't count (ADR 14 item 10, ADR 15 item 12):
    it is recorded and the same attempt reruns on the next agent the router picks; a cloud
    agent's passing error is skipped the same way, and an expired login, which the owner is asked
    to mend. With no one left, a limit of Claude's or its login raises ``Parked`` until its reset,
    the work so far committed (F204 D5); otherwise the last result stands, as it does for the
    ``last_resort``, which never waits.
    A stopped attempt's ``conversation`` is carried on by its own agent only.
    Only the local model is warmed up. Returns the agent, its result, its job row, its
    context limit and its log."""
    refused: set[str] = set()
    limit: Parked | None = None  # Claude's certain limit or lost login, if it stopped this attempt
    for n in itertools.count(1):
        agent, reason = route_developer(
            s, task, role, attempt, failed=failed, refused=refused, last_resort=last_resort
        )
        local = is_local(agent)
        if local:
            try:
                with doing(s, "warm-up"):
                    rec.warmup_s += warmup(s.cfg.lm_base_url, s.cfg.lm_model, s.cfg.warmup_timeout)
            except (OSError, HTTPException) as exc:
                # A model that just crashed answers with an error, and this stopped every
                # project's run (2026-11-03). The attempt finds out for itself, and costs one.
                note = f"{task.id} attempt {attempt}: the warm-up failed: {exc}"
                s.log(note)
                s.report.notes.append(note)
            else:
                _check_context(s)
        context_limit = s.context_limit if local else None
        name = f"{agent.harness}-{attempt}" + (f"-{n}" if n > 1 else "")
        suffix = "jsonl" if agent.harness == "opencode" else "log"
        log = logs / f"{name}.{suffix}"
        # the same attempt, run before (refused, or stopped by the owner): its log stays
        again = itertools.count(n + 1)
        while any(logs.glob(f"{log.name}*")):  # compressed, perhaps
            log = logs / f"{agent.harness}-{attempt}-{next(again)}.{suffix}"
        s.log(console.start(agent.id, what + (" (directed)" if directed else "")))
        job_id = record_start(
            s,
            task.id,
            task.milestone,
            role,
            agent.id,
            attempt=next_number(s, task.id, "local"),
            log_path=_rel(s, log),
            context_limit=context_limit,
            routing_reason=reason,
        )
        opencode = agent.harness == "opencode"
        same = opencode and conversation is not None and conversation.agent == agent.id
        carried = conversation if same else None
        _set_in_flight(
            s,
            kind="local",
            ticket=task.id,
            branch=branch,
            agent=agent.id,
            job_id=job_id,
            attempt=attempt,
            session_id=carried.session_id if carried else "",
            ticket_hash=_ticket_hash(task),
        )
        # ``project`` is main's: the branch's own could widen what the next attempt may run
        commands = check_commands(project)
        spec = JobSpec(
            role,
            prompt,
            s.cfg.opencode_timeout if opencode else s.cfg.claude_timeout,
            edit=(ANY,),
            commands=commands if opencode else (*commands, *GIT_READ_COMMANDS),
            title=f"{task.id} attempt {attempt}",
            # OpenCode's config injects the guides itself (`developer_instructions`)
            system="" if opencode else prompts.guides(config.HOME, s.repo),
        )
        if opencode:
            progress = partial(attempt_progress, s, agent.id, job_id, what, log, Ticker())
            run = _run_opencode(s, agent, spec, log, progress, carried)
        else:
            run = with_progress(
                partial(adapter_for(agent.harness).run, agent, spec, s.repo, log, session.now()),
                partial(_log_running, s, agent.id, what),
            )
            _record_readings(s, agent.id, run.readings)
        _tally(rec, run)
        login = run.error == LOGIN
        skipped = run.refusal is not None or login or (run.transient and not local)
        if not skipped:
            return agent.id, run, job_id, context_limit, log
        _record_refusal(s, agent.id, run)
        refused.add(agent.id)
        if agent.harness == router.CLAUDE and run.refusal is not None and run.refusal.certain:
            limit = Parked(_reset_of(s, run.refusal))
        if login:
            _login_expired(s)
            limit = Parked(session.now() + LOGIN_CHECK, login=True)
        alone = not any(
            a.id not in refused and a.harness not in router.READ_ONLY_HARNESSES
            for a in candidates(s, role)
        )
        if alone and (limit is None or last_resort):
            return agent.id, run, job_id, context_limit, log
        why = "refused" if run.refusal is not None or login else "transient"
        waits_for = "login" if login else "reset"
        then = f"waits for Claude's {waits_for}" if alone else "rerun on the next agent"
        if alone:  # before the job leaves the in-flight entry, so a stop here loses nothing
            local_wip_commit(s, f"wip {task.id} attempt {attempt} (parked)", agent.id)
        _attempt_end(s, agent.id, what, run, f"{why}, {then}")
        _finish_attempt(s, job_id, run, "failed", note=why, context_limit=context_limit)
        if alone and limit is not None:
            raise limit
    raise AssertionError("unreachable: itertools.count never ends")


def _regate(
    s: Session,
    task: Task,
    rec: TaskRecord,
    logs: Path,
    protected: tuple[str, ...],
    entry: Mapping[str, Any],
) -> GateResult | None:
    """The gates a stop cut off, on the finished attempt's branch: the gate that failed, or
    None when they all pass. The attempt's job, ended as interrupted, gets its real outcome."""
    attempt = entry["attempt"]
    started = time.monotonic()
    if changed := s.git.changed_files(s.git.main):
        if autoformat(s.repo, changed, s.cfg.gate_timeout):
            local_wip_commit(s, f"wip {task.id} attempt {attempt} (formatted)", entry["agent"])
        context = GateContext(s.repo, s.git, task, s.git.main, protected, s.cfg.gate_timeout)
        with doing(s, f"gates · {task.id}"):
            results = run_gates(context)
    else:
        results = [GateResult(NO_CHANGES, False, "The attempt changed no file.")]
    rec.gates_s += time.monotonic() - started
    gates_log = logs / f"gates-{attempt}.txt"
    gates_log.write_text(
        "\n\n".join(f"## {r.name}: {'ok' if r.ok else 'FAIL'}\n{r.output}" for r in results),
        encoding="utf-8",
    )
    failed = next((r for r in results if not r.ok), None)
    outcome = "passed" if failed is None else f"failed gate {failed.name}"
    s.log(f"↺ [{entry['agent']}] attempt {attempt} of {task.id}, gates run again: {outcome}")
    note = str(entry.get("note") or "gates run again after a stop")
    if entry.get("job_id") is not None and s.run_id is not None:
        _record(
            s,
            metrics.regate_job,
            entry["job_id"],
            outcome="passed" if failed is None else "failed",
            gates=[
                {
                    "name": r.name,
                    "ok": r.ok,
                    "seconds": round(r.seconds, 1),
                    "log": _rel(s, gates_log),
                }
                for r in results
            ],
            note=note,
        )
    return failed


def run_task(
    s: Session,
    task: Task,
    directing: Mapping[str, Any] | None = None,
    *,
    last_resort: bool = False,
) -> TaskRecord:
    """One ticket. Its result is "parked" when it waits for Claude (a limit, the 5-hour window, or
    its turn behind the support work a yes to the 5-hour question freed; a developer's, when
    Claude refused it and no other developer is left) or behind its queued last attempt.
    ``directing`` is that row's needs: the run that makes the last attempt, on the agent
    `[roles] last-attempt` lists first that may start (ADR 58). As the
    ``last_resort`` (ADR 58 item 4), it doesn't wait for Claude: Copilot's direction, if it
    may give one, then the local model."""
    from runner.lead_job import run_lead_task  # runner.lead_job imports this module

    held = s.state.parked.pop(task.id, None)
    if held is not None:
        save_state(s.state, s.state_path)
        if held["kind"] == FIVE_HOUR_KIND:  # it waited out the reset: nothing left to answer
            _resolve_item(s, FIVE_HOUR_KIND, task.id)
    # What its attempts so far left, for one that waited: for its last attempt, or for Claude's
    # reset after a refused one (`_park_attempt`)
    before = directing
    if before is None and held is not None and held["kind"] == DEVELOPER_PARK:
        before = held
    kept = s.waiting.pop(task.id, None) if before is not None else None
    rec = kept or TaskRecord(id=task.id, milestone=task.milestone)
    # It goes on in the logs of the attempts before.
    logs = rec.logs = s.repo / before["logs"] if before else _logs_dir(s.run_dir, task.id)
    logs.mkdir(parents=True, exist_ok=True)
    if kept is None:
        s.ticket_started = session.clock()
    s.log("")
    s.log(console.ticket_header(task.id, task.agent, task.difficulty))
    s.log(task.goal)
    record_ticket(s, task.path, "running")

    problems = preflight(task, s.repo)
    if problems:
        (logs / "preflight.txt").write_text("\n".join(problems), encoding="utf-8")
        rec.result = "preflight"
        _finish_escalation(s, task, rec, "pre-flight failed", logs, "\n".join(problems))
        return rec

    protected = tuple(read_protected(s.repo))
    project = project_checks(s.repo)  # main's: the branch's own may be broken, or not to trust
    # Lead-only work never routes to a developer (ADR 14 item 11): a developer ticket whose
    # files are protected is the lead's.
    if router.lead_only(task.agent, task.files, protected):
        if task.agent != "lead":
            s.report.notes.append(f"{task.id} touches protected paths: the lead does it.")
        run_lead_task(s, task, rec)
        return rec

    branch = f"task/{task.id}"
    # Attempts an interruption cut off count as timed out; their work stays on the branch.
    cut_off = s.state.timed_out.pop(task.id, 0)
    # An attempt the owner skipped costs none (F381 D3): the next keeps its number
    paused_at = s.state.skipped_attempts.pop(task.id, None)
    if cut_off or paused_at is not None:
        save_state(s.state, s.state_path)
    last = GateResult(INTERRUPTED_GATE, False, INTERRUPTED_OUTPUT) if cut_off else None
    timeouts = [True] * cut_off
    rec.attempts = rec.timeouts = cut_off
    if paused_at is not None and before is None:
        rec.attempts, timeouts = paused_at - 1, [False] * (paused_at - 1)
    pausing = paused_at is not None
    if before is not None:  # its attempts so far, then what it waited for
        last = GateResult(str(before["gate"]), False, str(before["output"]))
        if directing is None and not before["gate"]:
            last = None  # refused at its first attempt: no gate has judged it
        timeouts = [bool(t) for t in before["timeouts"]]
        rec.gate_failures = [str(g) for g in before["gate_failures"]]
        rec.attempts, rec.timeouts = len(timeouts), sum(timeouts)
        if kept is None:  # a new process: the next attempt's thinking keeps its number
            rec.sessions = [""] * rec.attempts
    # A requeued ticket continues the branch its escalation kept (ADR 15 item 7).
    resumed = not rec.attempts and _has_branch(s.git, branch)
    regate = s.state.regate.pop(task.id, None)
    waited = s.state.waits_on_main.pop(task.id, None)
    if regate is not None or waited is not None:
        save_state(s.state, s.state_path)
    had_branch = _has_branch(s.git, branch)
    reset_at_start = _start_attempt(s, branch, "")
    # Its stopped attempt's conversation (F420 D7): over once the branch isn't the one it worked
    # on or the ticket says something else. It leaves the state when an attempt starts, below.
    talk = s.state.skipped_sessions.get(task.id)
    if reset_at_start or not had_branch or (talk and talk["ticket_hash"] != _ticket_hash(task)):
        talk = None
    if regate is not None and not reset_at_start and isinstance(regate.get("attempt"), int):
        rec.attempts, timeouts = regate["attempt"], [False] * regate["attempt"]
        last = _regate(s, task, rec, logs, protected, regate)
        if last is None:
            _merge(s, task, rec, str(regate["agent"]))
            return rec
        rec.gate_failures.append(last.name)
        if last.name in STRUCTURE_NEEDS:
            _block_structure(s, task, rec, last)
            return rec
    on_branch = resumed and s.git.current_branch() == branch
    earlier = s.git.changed_files(s.git.main) if on_branch else []
    last_try = False  # the queued last attempt, in the direction's place (ADR 58)
    direction = ""  # Copilot's, at the last resort (F294 D4)
    pending = str(before.get("reset") or "") if before is not None else ""
    # who failed the attempt before, for a step up
    failed_agent: str | None = before.get("failed_agent") if before is not None else None
    for attempt in range(rec.attempts + 1, s.cfg.max_attempts + 1):
        rec.attempts = attempt
        reset, pending = pending, ""
        if attempt == s.cfg.max_attempts and directing is not None:
            if last_resort:
                advice = _copilot_direction(s, task, logs, timeouts) or ""
                direction, starts_over = split_reset(advice)
                if starts_over and not reset:
                    reset = "direction"
            elif (parked := _last_attempt_hold(s)) is not None:
                _park_direction(s, task, rec, parked, logs, timeouts, last, reset)
                return rec
            if (row := find_row(s, LAST_ATTEMPT, task.id)) is not None:
                finish_row(s, row)  # its turn came; the attempt's own job records the rest
            # It counts as the direction it replaces: a requeued ticket's goes on undirected
            s.state.directions[task.id] = s.state.directions.get(task.id, 0) + 1
            save_state(s.state, s.state_path)
            last_try = True
        elif (
            attempt == s.cfg.max_attempts
            and attempt > 1
            and s.state.directions.get(task.id, 0) < s.cfg.directions_per_task
            and needs_direction(rec.gate_failures, timeouts)
        ):
            _queue_direction(s, task, rec, logs, timeouts, last, reset)
            return rec
        if reset or s.git.current_branch() != branch:  # a reset, or back from a repair on main
            reset = _start_attempt(s, branch, reset)
        what = f"attempt {attempt}/{s.cfg.max_attempts}"
        role = LAST_ATTEMPT if last_try else "developer"
        timed_out = bool(timeouts and timeouts[-1])
        prompt = _prompt(
            task,
            last,
            timed_out=timed_out,
            direction=direction if last_try else "",
            reset=reset,
            earlier=earlier,
            kept=s.git.changed_files(s.git.main) if timed_out and not reset else (),
            paused=s.git.changed_files(s.git.main) if pausing and not reset else None,
            project=project,
        )
        pausing = False
        conversation = None
        if talk is not None and not reset:
            files = ", ".join(s.git.changed_files(s.git.main)) or "none"
            told = prompts.PAUSED_CONVERSATION.format(files=files, id=task.id)
            conversation = Conversation(talk["session_id"], talk["agent"], told)
        talk = None
        if s.state.skipped_sessions.pop(task.id, None) is not None:
            save_state(s.state, s.state_path)
        try:
            agent, run, job_id, context_limit, log = _develop(
                s,
                task,
                rec,
                role,
                attempt,
                what,
                prompt,
                logs,
                branch,
                directed=bool(direction) and last_try,
                project=project,
                failed=failed_agent,
                last_resort=last_resort and last_try,
                conversation=conversation,
            )
        except Parked as parked:  # Claude's limit, and no other developer (F204 D5)
            _read_blocked(s.repo)  # what the refused run said goes with it
            if s.git.changed_files(s.git.main):
                reset = ""  # the branch holds work to build on: not reset again
            if last_try:
                s.state.directions[task.id] -= 1  # counted again when it runs
                _park_direction(s, task, rec, parked, logs, timeouts, last, reset)
            else:
                _park_attempt(s, task, rec, parked, logs, timeouts, last, reset, failed_agent)
            return rec
        timeouts.append(run.timed_out)

        end = partial(_attempt_end, s, agent, what, run)
        finish = partial(_finish_attempt, s, job_id, run, context_limit=context_limit)
        blocked_text = _read_blocked(s.repo)
        if blocked_text is not None:
            (logs / f"BLOCKED-{attempt}.md").write_text(blocked_text, encoding="utf-8")
            category = parse_blocked(blocked_text) or "invalid"
            if category == "unrelated-problem":
                s.report.notes.append(f"{task.id} reported an unrelated problem (see logs).")
            else:
                end(f"stopped, BLOCKED: {category}")
                finish("failed", note=f"BLOCKED: {category}")
                rec.blocked = category
                rec.result = "blocked"
                local_wip_commit(s, f"wip {task.id} attempt {attempt} (blocked)", agent)
                _finish_escalation(s, task, rec, f"BLOCKED: {category}", logs, blocked_text)
                return rec

        edited = local_wip_commit(s, f"wip {task.id} attempt {attempt}", agent)
        if run.timed_out and not edited:  # its work so far is judged unusable (ADR 15 item 7)
            pending = "timeout"
        started = time.monotonic()
        stopped = stop_reason(run)
        if stopped:
            results = [GateResult(STOPPED_GATE, False, stopped_output(stopped, log, s.repo))]
        elif changed := s.git.changed_files(s.git.main):
            # Formatting alone never costs an attempt (ADR 17 item 2).
            if autoformat(s.repo, changed, s.cfg.gate_timeout):
                local_wip_commit(s, f"wip {task.id} attempt {attempt} (formatted)", agent)
            context = GateContext(s.repo, s.git, task, s.git.main, protected, s.cfg.gate_timeout)
            with doing(s, f"gates · {task.id}"):
                results = run_gates(context)
        else:
            # An untouched tree passes every gate, and there'd be nothing to merge (m4-06).
            cause = empty_cause(run.refused_commands, run.timed_out)
            results = [
                GateResult(
                    NO_CHANGES, False, "The attempt changed no file. " + prompts.EMPTY[cause]
                )
            ]
        rec.gates_s += time.monotonic() - started
        gates_log = logs / f"gates-{attempt}.txt"
        gates_log.write_text(
            "\n\n".join(f"## {r.name}: {'ok' if r.ok else 'FAIL'}\n{r.output}" for r in results),
            encoding="utf-8",
        )
        failed = next((r for r in results if not r.ok), None)
        finish(
            "passed" if failed is None else "timeout" if run.timed_out else "failed",
            gates=[
                {
                    "name": r.name,
                    "ok": r.ok,
                    "seconds": round(r.seconds, 1),
                    "log": _rel(s, gates_log),
                }
                for r in results
            ],
            note=stopped,
        )
        if failed is None:
            end("passed")
            _merge(s, task, rec, agent)
            return rec
        end(stopped or ("timed out, " if run.timed_out else "") + f"failed gate {failed.name}")
        check = MAIN_CHECKS.get(failed.name)
        if (
            check
            and not _is_mender(s, task)
            and _waits_for_red_main(s, task, logs, attempt, job_id, agent, check)
        ):
            rec.attempts = attempt - 1  # it costs no attempt (F80 F1)
            rec.result = "waits for main"
            return rec
        if failed.name in STRUCTURE_NEEDS:
            rec.gate_failures.append(failed.name)
            _block_structure(s, task, rec, failed)
            return rec
        if run.timed_out:
            s.report.notes.append(f"{task.id} attempt {attempt}: {agent} timed out.")
        if stopped:
            s.report.notes.append(f"{task.id} attempt {attempt}: {agent} {stopped}.")
        rec.gate_failures.append(failed.name)
        last, failed_agent = failed, agent

    rec.result = "escalated"
    _finish_escalation(
        s,
        task,
        rec,
        f"gates failed {rec.attempts}x (last: {last.name if last else '?'})",
        logs,
        last.output if last else "",
    )
    return rec


def _merge(s: Session, task: Task, rec: TaskRecord, agent: str) -> None:
    """Merge the work of ``agent``, the developer whose attempt passed. From here a skip is too
    late (F381 D2)."""
    session.to_main(s, task.id)
    branch = f"task/{task.id}"
    changed = s.git.changed_files(s.git.main)
    rec.outside_files = outside_allowed(changed, (*task.files, *task.tests))
    project = project_checks(s.repo)
    tests = [f for f in changed if is_test_file(f, project)]
    rec.changed_tests = [f for f in tests if s.git.exists_at(s.git.main, f)]
    developer = s.cfg.agents[agent]
    local = is_local(developer)
    model = s.cfg.lm_model if local else developer.model
    message = with_trailers(
        messages.merge_message(task, rec),
        by=developer,
        agent=LOCAL_MODEL_AGENT if local else agent,
        task=task.id,
        model=model,
        attempts=str(rec.attempts),
    )
    footer = {
        "result": "done",
        "attempts": rec.attempts,
        "duration_s": round(rec.model_s + rec.gates_s),
        "gate_failures": rec.gate_failures or "[]",
        "tokens": rec.tokens_in + rec.tokens_out,
    }
    rec.commit, target = merge_ticket(s, branch, message, task.path, footer)
    record_ticket(s, target, merged_by=agent, commit=rec.commit)
    rate_finished(s, task.id)
    s.git.run("branch", "-D", branch)
    rec.result = "done"
    # The next checkpoint reviews it, on another model than its author (ADR 15 item 9).
    s.state.unchecked.append(f"{task.id} {rec.commit} {agent}")
    save_state(s.state, s.state_path)
    _merged_line(s, agent, task.id, rec)


def merge_ticket(
    s: Session, branch: str, message: str, ticket: Path, footer: dict[str, object]
) -> tuple[str, Path]:
    """A ticket's one commit on main (F453 D1): ``branch`` squashed, with the ticket moved to
    done/ and its result ``footer`` added. Returns the commit and where the ticket is now."""
    done = s.tasks_dir("done") / ticket.name

    def close() -> Path:
        s.git.move(ticket, done)
        append_footer(done, footer)
        return done

    return s.git.squash_merge(branch, s.git.main, message, close), done


def _merged_line(s: Session, agent: str, task_id: str, rec: TaskRecord) -> None:
    lines = s.git.commit_size(rec.commit) if rec.commit else None
    s.log(console.merged(agent, task_id, rec.attempts, lines, session.clock() - s.ticket_started))


# --- lead tickets (ADR 12 item 9) --------------------------------------------------------


def _check_results(s: Session, task_id: str | None, logs: Path, name: str) -> list[checks.Check]:
    with doing(s, f"check-all · {task_id}" if task_id else "check-all on main"):
        results = checks.check_all(s.repo, s.cfg.gate_timeout, task_id=task_id)
    (logs / name).write_text(checks.render(results), encoding="utf-8")
    return results


def _check_all(s: Session, task_id: str | None, logs: Path, name: str) -> bool:
    return all(r.ok for r in _check_results(s, task_id, logs, name))


def _on_main(s: Session, names: Sequence[str], logs: Path) -> list[checks.Check]:
    """Only the checks ``names``, on main (F106 D5)."""
    with doing(s, f"{', '.join(names)} on main"):
        results = checks.check_all(s.repo, s.cfg.gate_timeout, only=names)
    (logs / "check-main.txt").write_text(checks.render(results), encoding="utf-8")
    return results


MAIN_RED_KIND = "main-red"  # main fails a lead ticket's checks too; its subject is the check
FIRST_LINES = 3  # of the failing check's output, in the owner's item


MAIN_TESTS = "tests"  # check-all's name for the test suite


def red_main_text(
    failing: checks.Check,
    task_id: str,
    branch: str,
    mender: str | None,
    names: Sequence[str] = (),
) -> str:
    """The owner's item when main fails a check a lead ticket failed (F106 D5); ``names`` are
    the checks main fails, and with the tests among them no ticket runs but the mender (ADR 47)."""
    lines = " / ".join(line for line in failing.output.splitlines()[:FIRST_LINES] if line.strip())
    text = f"main fails {failing.name}" + (f": {lines}" if lines else "")
    held = "no other ticket" if MAIN_TESTS in names else "no other lead ticket"
    text += f" · {task_id}'s work waits on {branch}; {held} runs until main passes"
    return text + (f" · {mender} would mend it" if mender else " · nothing would mend it yet")


SAID_LIMIT = 4000  # characters of the failing checks' output that main_red keeps (F202 D4)


def _mender(s: Session, task_id: str, failing: Sequence[checks.Check]) -> str | None:
    """The first ready ticket whose ``files:`` names a file the failing checks name."""
    said = "\n".join(c.output for c in failing)
    return _mender_in(load_dir(s.tasks_dir("ready"), s.cfg.default_max_diff), task_id, said)


def _mender_in(ready: Iterable[Task], task_id: str, said: str) -> str | None:
    for t in ready:
        if t.id != task_id and any(f in said for f in t.files):
            return t.id
    return None


def _is_mender(s: Session, task: Task) -> bool:
    """The ticket that would mend a red main never waits for main itself (F202 D3)."""
    red = s.state.main_red
    return red is not None and red.get("mender") == task.id


def look_for_mender(s: Session, ready: Sequence[Task]) -> None:
    """F202 D4: while main is red and no ready ticket is its mender, look again in what the
    failing checks said: a repair ticket queued after main went red is found at the next pick."""
    red = s.state.main_red
    if red is None or any(t.id == red.get("mender") for t in ready):
        return
    found = _mender_in(ready, str(red.get("ticket")), str(red.get("said") or ""))
    if found is None:
        return
    red["mender"] = found
    save_state(s.state, s.state_path)


def _main_is_red(s: Session, task: Task, failed: Sequence[str], logs: Path) -> bool:
    """F106 D5: a lead ticket failed ``failed``; whether main fails every one of them too. Then
    the ticket isn't blocked: its work waits on its branch for main to pass, the owner has one
    item saying what fails and which ticket would mend it, and no other lead ticket runs."""
    on_main = _on_main(s, failed, logs)
    if any(r.ok for r in on_main):
        return False
    branch = f"task/{task.id}"
    mender = _mender(s, task.id, on_main)
    red = s.state.main_red
    if red is None:
        red = {
            "checks": [],
            "head": session._main_head(s),
            "ticket": task.id,
            "mender": mender,
        }
    # main already failing others: its head, ticket and mender stay, the checks add up (F202 D2)
    red["checks"] = [*red["checks"], *(n for n in failed if n not in red["checks"])]
    said = "\n".join(c.output for c in on_main)
    red["said"] = "\n".join(p for p in (str(red.get("said") or ""), said) if p)[:SAID_LIMIT]
    s.state.main_red = red
    s.state.waits_on_main[task.id] = branch
    save_state(s.state, s.state_path)
    text = red_main_text(on_main[0], task.id, branch, red["mender"], red["checks"])
    if s.project_id is not None:
        _record(
            s,
            metrics.upsert_owner_item,
            s.project_id,
            MAIN_RED_KIND,
            on_main[0].name,
            text=text,
            command="",
            created=session.now().isoformat(),
        )
    s.report.notes.append(f"Main is red: {text}")
    s.log(f"⚠ [{RUNNER_AGENT}] {text}")
    return True


ALL_TESTS = "all-tests"
# The gates main itself can fail, by check-all's name for each: the others judge the diff alone.
MAIN_CHECKS = {ALL_TESTS: MAIN_TESTS, "e2e": "e2e", **{name: name for name in STRUCTURE_NEEDS}}


def _waits_for_red_main(
    s: Session, task: Task, logs: Path, attempt: int, job_id: int | None, agent: str, check: str
) -> bool:
    """F80 F1: a developer attempt failed only ``check`` (all its tests, the end-to-end ones,
    ADR 63, or a structure check, ADR 55); whether main fails it too. Then it waits on its
    branch as a lead ticket does (F106 D5), costing no attempt and no game: once main passes,
    only its gates run again, and its job gets their outcome."""
    s.git.checkout(s.git.main)
    if not _main_is_red(s, task, [check], logs):
        s.git.checkout(f"task/{task.id}")
        return False
    s.state.regate[task.id] = {
        "attempt": attempt,
        "agent": agent,
        "job_id": job_id,
        "note": "gates run again once main passed",
    }
    save_state(s.state, s.state_path)
    return True


def _look_at_main(s: Session) -> None:
    """While main is red, each commit on it that could change a check (not docs or tickets
    alone) runs the checks it failed again; once it passes them all, the owner's item
    resolves and the lead's tickets run again (F106 D5)."""
    red = s.state.main_red
    head = session._main_head(s)
    if red is None or head is None or head == red["head"]:
        return
    try:
        changed = s.git.run("diff", "--name-only", str(red["head"]), head).split()
    except GitError:
        changed = []  # its old head is gone: look again
    red["head"] = head
    save_state(s.state, s.state_path)
    if checks.hook_can_skip(changed):
        return
    names = list(red["checks"])
    results = _on_main(s, names, _logs_dir(s.run_dir, "main"))
    if not all(r.ok for r in results):
        # a check main passes again leaves the list: once its tests pass, the developers'
        # tickets go on while the rest is mended (ADR 47 item 1, F202 review)
        red["checks"] = [r.name for r in results if not r.ok]
        save_state(s.state, s.state_path)
        return
    s.state.main_red = None
    save_state(s.state, s.state_path)
    _resolve_item(s, MAIN_RED_KIND, "")
    s.log(f"[{RUNNER_AGENT}] main passes {', '.join(names)} again: the lead's tickets run again")


def waits_for_main(s: Session, ready: Iterable[Task]) -> set[str]:
    """The tickets held while main is red, all but the one that would mend it: the lead's, and
    a developer's whose work waits on its branch (F80 F1)."""
    return _held_by_red_main(s.repo, s.state, ready)


def _held_by_red_main(repo: Path, state: State, ready: Iterable[Task]) -> set[str]:
    red = state.main_red
    if red is None:
        return set()
    protected = tuple(read_protected(repo))
    every = MAIN_TESTS in red["checks"]  # every ticket fails its tests on this main (ADR 47)
    return {
        t.id
        for t in ready
        if (every or router.lead_only(t.agent, t.files, protected) or t.id in state.waits_on_main)
        and t.id != red.get("mender")
    }


BLOCKED_KIND = "blocked"  # a blocked ticket's owner item; its subject is the ticket's id


def blocked_text(task_id: str, reason: str, waiting: int) -> str:
    """A blocked ticket's owner item (F106 D1), as ``block`` and the verdict write it."""
    if not waiting:
        return f"{task_id} blocked: {reason}"
    behind = f"{waiting} ticket waits" if waiting == 1 else f"{waiting} tickets wait"
    return f"{task_id} blocked: {reason} · {behind} behind it"


def block(s: Session, task_path: Path, reason: str) -> None:
    """Move a task to blocked/ with its reason; its dependants pause (ADR 12 item 10). The owner
    has it on their desk at once (F106 D1), with no command: the desk's buttons answer it."""
    target = s.tasks_dir("blocked") / task_path.name
    s.git.move(task_path, target)
    append_footer(target, {"result": "blocked", "reason": reason})
    runner_commit(s, f"runner: {task_path.stem} blocked: {reason}")
    record_ticket(s, target)
    rate_finished(s, task_path.stem)
    s.report.notes.append(f"Blocked {task_path.stem}: {reason}")
    waiting = waiting_behind(s, target.stem)
    if s.project_id is not None:
        was_open = _record(s, notify.open_items, s.project_id)
        _record(
            s,
            metrics.upsert_owner_item,
            s.project_id,
            BLOCKED_KIND,
            target.stem,
            text=blocked_text(target.stem, reason, waiting),
            command="",  # an older item's rerun command goes too
            created=session.now().isoformat(),
        )
        if was_open is not None and (BLOCKED_KIND, target.stem) not in was_open:
            session._notify(s, *notify.item_message(BLOCKED_KIND, target.stem))  # ADR 31 item 3
    where = f"ticket in {target.relative_to(s.repo).as_posix()}"
    s.log(console.stopped(task_path.stem, "blocked", reason, where, waiting))
    _look_at_block(s, target, reason, escalated=task_path.parent.name == "escalated")


def _look_at_block(s: Session, ticket: Path, reason: str, *, escalated: bool) -> None:
    """ADR 29 items 1, 4–6: one look each time a ticket of a card is blocked. The runner's own
    message on the card's thread (an archived one opens again) and its planner row; none for a
    bug, which has no card, nor without the metrics database."""
    if s.project_id is None or s.db is None:
        return
    try:
        thread = planner.thread_key(parse_task(ticket, s.cfg.default_max_diff).milestone)
    except (TaskError, planner.PlannerError):  # a bug's thread key is refused: no card
        return
    branches = ([f"escalation/{ticket.stem}"] if escalated else []) + [f"task/{ticket.stem}"]
    branch = next((b for b in branches if _has_branch(s.git, b)), None)
    runs = [p for p in s.run_dir.glob(f"{ticket.stem}*") if _run_of(p.name, ticket.stem)]
    logs = max(runs, key=lambda p: _run_of(p.name, ticket.stem) or 0, default=s.run_dir)
    text = planner.look_text(ticket.stem, reason, branch, _rel(s, logs))
    _record(s, _queue_look, s.project_id, thread, text, session.now().isoformat())


def _run_of(name: str, task_id: str) -> int | None:
    """Which run of ``task_id`` a log folder is (``_logs_dir``'s names): 1, 2, …, else None."""
    if name == task_id:
        return 1
    n = name.removeprefix(f"{task_id}-run")
    return int(n) if n != name and n.isdigit() else None


def _queue_look(conn: sqlite3.Connection, project_id: int, thread: str, text: str, at: str) -> None:
    found = metrics.planner_thread(conn, project_id, thread, at)
    if found["archived"] is not None:  # as an owner's message does
        metrics.set_thread_archived(conn, found["id"], None)
    said = metrics.add_planner_message(conn, found["id"], planner.RUNNER, at, text)
    reason = f"a ticket blocked on {planner.thread_name(thread)}"
    metrics.queue_job(conn, project_id, PLANNER, planner.look_subject(thread, said), reason, at)


def _resolve_items(conn: sqlite3.Connection, project_id: int, kind: str, subject: str) -> None:
    """``kind``'s open items about ``subject`` (every one, for an empty subject) resolved."""
    at = session.now().isoformat()
    for row in metrics.open_owner_items(conn, project_id):
        if row["kind"] == kind and subject in ("", row["subject"]):
            metrics.resolve_owner_item(conn, row["id"], at)


def _resolve_item(s: Session, kind: str, subject: str) -> None:
    if s.project_id is not None:
        _record(s, _resolve_items, s.project_id, kind, subject)
