"""Running one Claude job (F445 D1): ``call_claude`` with its prompts, its retries and waits,
parking it at a limit, the expired login and its notes. It imports `runner/session.py` and nothing
above it: the job modules, `runner.waits` and `runner.loop` import this one. The tests patch the
clock on the session, so it is reached as ``session_mod.now()`` (``session`` is a Claude session's
id here)."""

import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Any, NoReturn

from runner import config, console, metrics, notify, procs, prompts, router
from runner import session as session_mod
from runner.agents import LOGIN, TRANSIENT, JobResult, JobSpec, Reading, adapter_for
from runner.claude import Progress, backoff_seconds, stream_session
from runner.report import ClaudeRunRecord
from runner.session import (
    CHECKPOINT,
    CLAUDE,
    QUEUED,
    REVIEW,
    SKIPPED_CAUSE,
    Session,
    _end_in_flight,
    _free_branch,
    _in_flight_session,
    _record,
    _rel,
    _set_in_flight,
    claude_commit,
    first_agent,
    job_key,
    next_number,
    park_row,
    record_start,
    tell_new_model,
    wait_for_claude,
    with_progress,
)
from runner.state import save_state

INTERRUPTED_PROMPT = (
    "Your earlier run of this job was interrupted (a Ctrl-C, a crash or a reboot). Carry on"
    " with the same job from where you stopped."
)
INTERRUPTED_NOTE = (
    "\n\nAn earlier run of this job was interrupted part-way (a Ctrl-C, a crash or a reboot)."
)
ON_THIS_BRANCH = (
    " The changes it had made are committed on this branch: check `git show HEAD` before you"
    " go on, and build on them or undo them."
)
ON_ANOTHER_BRANCH = (
    " The changes it had made were kept on the branch `{branch}`, not here: `git diff"
    " {main}...{branch}` shows them. Make again the ones you still want."
)
# A Claude job the owner skipped (F381 D3), resumed: told why it stopped, not that it failed.
SKIPPED_PROMPT = (
    "Your earlier run of this job was paused by the owner to let other work go first. Carry on"
    " with the same job from where you stopped."
)
SKIPPED_NOTE = (
    "\n\nAn earlier run of this job was paused part-way by the owner, to let other work go first."
)


def claude_live_update(s: Session, job_id: int | None, progress: Progress) -> None:
    """``live_update`` for a Claude job: its tokens and turns so far (f1 D3, amended)."""
    if job_id is None or s.run_id is None:
        return
    _record(
        s,
        metrics.update_running_job,
        job_id,
        tokens_in=progress.tokens_in,
        tokens_cached=progress.tokens_cached,
        tokens_out=progress.tokens_out,
        steps=progress.turns,
    )
    _record(s, metrics.update_run_heartbeat, s.run_id, session_mod.now().isoformat())


# --- headless Claude, with usage-limit pauses ------------------------------------------


UNSURE_LIMIT_RETRIES = 3  # an error that only looks like a limit: pause, but not forever
# A lost connection, an overload, a server error: resume after these waits, then fail.
TRANSIENT_WAITS = (60, 300, 900)
RESUME_PROMPT = (
    "You were stopped by a Claude usage limit, which has now reset. Carry on with the same"
    " job from where you stopped; `git diff` shows the changes you had made."
)
PARTIAL_WORK_NOTE = (
    "\n\nA previous run of this job was stopped part-way by a Claude usage limit. The files"
    " it changed are still in the working tree: check `git diff` (and any new files) before"
    " you start, and build on them or undo them."
)
# A parked job (ADR 15 item 10), resumed after the reset: its changes were committed.
PARKED_PROMPT = (
    "You were stopped by a Claude usage limit, which has now reset. Carry on with the same job"
    " from where you stopped."
)
PARKED_NOTE = "\n\nAn earlier run of this job was stopped part-way by a Claude usage limit."


class Parked(Exception):
    """A Claude job stopped by a limit and parked instead of waiting (ADR 15 item 10): its work
    is committed on its branch, its session and ``resets_at`` are in state.json. With
    ``five_hour``, only the owner's share of the 5-hour window held it (ADR 16 item 1); with
    ``login``, an expired login, until `check_login` finds it works."""

    def __init__(self, resets_at: datetime, five_hour: bool = False, login: bool = False) -> None:
        super().__init__(f"parked until {resets_at.isoformat()}")
        self.resets_at = resets_at
        self.five_hour = five_hour
        self.login = login


# An expired login (bug-59). A job it stopped parks as for a limit, flagged, until the next
# check of the login (`check_login`); the item on the owner's desk is one for the whole machine.
LOGIN_HELD = "login"  # a parked entry's flag, and an interrupted job's cause
LOGIN_KIND = "claude-login"
LOGIN_SUBJECT = "claude"
LOGIN_TEXT = "Claude's login has expired: log in again on this machine."
LOGIN_CHECK = timedelta(minutes=5)
LOGIN_REASON = "Claude's login has expired"


def _park(
    s: Session,
    job: JobSpec,
    name: str,
    milestone: str,
    agent: str,
    job_id: int | None,
    session: str | None,
    resets_at: datetime | None,
    extra: Mapping[str, Any] | None = None,
    *,
    login: bool = False,
) -> NoReturn:
    """Park the job: its changes committed on its branch (on ``parked/…`` if it ran on main),
    its session kept for the resume, its ticket held until the reset (with none given,
    ``backoff_min`` from now). ``extra`` is what a support job needs to start again. With
    ``login``, an expired login stopped it, not a limit. A review's round parks its review's
    row, about its milestone (F191 D4): it goes on from that round, resuming its session."""
    at = session_mod.now()
    flag = {LOGIN_HELD: True} if login else {}
    resets = resets_at or at + timedelta(seconds=s.cfg.backoff_min)
    branch = s.git.current_branch()
    kept = "" if branch == s.git.main else branch
    if not kept and not s.git.is_clean():  # a support job edits main: keep its work aside
        kept = _free_branch(s.git, f"parked/{job.role}-{name}")
        s.git.run("checkout", "-q", "-b", kept)
    if kept:
        claude_commit(s, f"wip {name} (parked)", agent)
    if kept and kept != branch:
        s.git.checkout(s.git.main)
    entry = {"session_id": session or "", "branch": kept}
    cause = LOGIN_HELD if login else "limit"
    s.state.interrupted[job_key(job.role, name)] = {**entry, "agent": agent, "cause": cause}
    if job.role in QUEUED or job.role == REVIEW:
        subject = milestone if job.role in (CHECKPOINT, REVIEW) else name
        park_row(s, job.role, subject, resets, **(extra or {}), **flag)
    else:
        s.state.parked[name] = {
            "kind": job.role,
            **entry,
            "resets_at": resets.isoformat(),
            **flag,
        }
    s.state.in_flight = None
    s.state.count_run(milestone)
    save_state(s.state, s.state_path)
    if job_id is not None:
        _record(
            s, metrics.finish_job, job_id, ended=at.isoformat(), outcome="failed", note="parked"
        )
    s.report.claude_runs.append(
        ClaudeRunRecord(
            kind=job.role,
            subject=name,
            duration_s=0.0,
            tokens_in=0,
            tokens_out=0,
            cache_read=0,
            ok=False,
        )
    )
    why = LOGIN_REASON if login else "Claude usage limit"
    s.log(console.paused(agent, f"{why}, {name} parked", resets, at))
    s.report.notes.append(f"Parked {name} ({job.role}): {why}.")
    raise Parked(resets)


def _record_readings(s: Session, agent: str, readings: tuple[Reading, ...]) -> None:
    """Claude's windows as its stream reported them (f1-44); a later reading of a window at
    the same moment replaces an earlier one, so writing them again changes nothing."""
    at = session_mod.now().isoformat()
    for reading in readings:
        _record(
            s,
            metrics.add_usage_event,
            agent,
            at,
            "reading",
            window=reading.window,
            value=reading.utilization,
            resets_at=reading.resets_at.isoformat(),
        )


def _note_unread(s: Session, result: JobResult) -> None:
    """A Copilot job's month that couldn't be read, said in the run's notes."""
    if result.unread:
        s.report.notes.append(f"Copilot's month wasn't read: {result.unread}")


def _note_summary(notes: tuple[Path, ...]) -> str:
    """What a job's notes say it did: decision.json's outcome, then a note's first line."""
    parts = []
    for path in notes:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix == ".json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict) and data.get("outcome"):
                parts.append(str(data["outcome"]))
        elif line := console.first_line(text):
            parts.append(line)
    return " · ".join(parts)


NOTE_FILE = "note.md"  # a direction's or an escalation's process note, in the ticket's logs
PROCESS_NOTE_MAX = 2000  # chars: a note is 2-4 lines; more is cut


def _process_note(path: Path | None) -> str | None:
    if path is None or not path.is_file():
        return None
    return path.read_text(encoding="utf-8", errors="replace").strip()[:PROCESS_NOTE_MAX] or None


def _brief(s: Session, role: str) -> str:
    """What a new lead session starts with (f21 D2, `prompts.brief`). A section that isn't
    there is a note in the session report, once, and the job goes with the rest."""
    home = config.HOME
    text, missing = prompts.brief(home, role)
    if text:
        text += prompts.guides(home, s.repo)
    rules = s.repo / config.PROJECT_MD
    if text and rules.is_file():
        text += "This project's own rules (.softfield/project.md):\n\n"
        text += rules.read_text(encoding="utf-8").strip() + "\n\n" + prompts.BRIEF_END
    if missing:
        note = (
            f"The {role} prompt went without {', '.join(missing)}:"
            f" not found in {home}/runner/instructions/"
            " (`SECTIONS` in runner/prompts.py names the lead.md headings)."
        )
        if note not in s.report.notes:
            s.report.notes.append(note)
    return text


def call_claude(
    s: Session,
    job: JobSpec,
    milestone: str,
    subject: str,
    *,
    ticket: str | None = None,
    notes: tuple[Path, ...] = (),
    park: bool = False,
    process_note: Path | None = None,
    routed: router.Route | None = None,
    parked: Mapping[str, Any] | None = None,
    give_up: bool = False,
    once: bool = False,
    why: str = "",
) -> JobResult:
    """Run a lead job on the agent ``routed`` names, else the first its role lists, waiting
    out usage limits. Each trigger bounds its own runs (ADR 12 item 10); the count per
    milestone is kept for the metrics.

    With ``give_up`` (a repair turn: nothing to resume), a certain limit or an expired login
    ends the call at once, as a failed run, after being recorded as usual.

    With ``once`` (a turn that means something only in the session it resumes, F480 D8), that
    session is never replaced by a new one, and what only looks like a limit isn't waited for.

    With ``park`` (a ticket's job, a checkpoint or an escalation), a certain limit parks it
    instead of waiting: ``Parked`` is raised, and the queue goes on without Claude until the
    reset (ADR 15 item 10, ADR 16 item 4). ``parked`` is kept with it, to start it again.

    A job stopped mid-way by a limit resumes its session after the reset (f1: lead tickets
    cost 0.5-1.5M, so a limit will land inside one); if the session can't be resumed, it
    starts again, told that its partial work is in the tree.

    Each job is a row in the metrics database, with ``ticket`` (None for a milestone-wide
    job), and has its own logs: a second escalation of a ticket doesn't overwrite the first's.

    On the console (f1-42): a start line, a progress line every ``PROGRESS_EVERY`` seconds,
    each pause with its resume time, and an end line with what the job did, from ``notes``
    (the files it writes) or else its answer's first line.

    While it runs, it is the in-flight job in state.json (ADR 15 item 11); a run of it that was
    interrupted resumes its session, told where its changes were kept.

    A direction or an escalation writes a ``process_note`` (ADR 14 item 13), kept as its job's
    note. A ticket's direction and escalation share its logs, so an earlier job's is removed
    first, unless this job resumes and may have written its own.

    A ``job.resume`` session carries on an earlier job's with ``job.prompt``: one more turn.

    A new session's prompt starts with the owner's preferences and the lead.md sections its
    role needs (f21 D2); a resumed one has them already."""
    attempt = unsure = transient = 0
    resume = job.resume
    interrupted = False
    resume_prompt, partial_note = job.prompt if resume else RESUME_PROMPT, PARTIAL_WORK_NOTE
    if (earlier := s.state.interrupted.pop(job_key(job.role, ticket or subject), None)) is not None:
        kept = earlier["branch"]
        where = (
            ""
            if not kept
            else ON_THIS_BRANCH
            if kept == s.git.current_branch()
            else ON_ANOTHER_BRANCH.format(branch=kept, main=s.git.main)
        )
        if earlier.get("cause") == "limit":
            resume_prompt, partial_note = PARKED_PROMPT + where, PARKED_NOTE + where
        elif earlier.get("cause") == SKIPPED_CAUSE:  # F381 D3: paused, not failed
            resume_prompt, partial_note = SKIPPED_PROMPT + where, SKIPPED_NOTE + where
        else:
            resume_prompt, partial_note = INTERRUPTED_PROMPT + where, INTERRUPTED_NOTE + where
        resume = earlier["session_id"] or None
        interrupted = True
    elif process_note is not None:
        process_note.unlink(missing_ok=True)
    number = next_number(s, ticket, job.role)
    runner, reason = routed or first_agent(s, job.role)
    adapter, agent = adapter_for(runner.harness), runner.id
    s.last_agent = runner  # its work's co-author (`claude_commit`)
    what = job.role if ticket or subject == job.role else f"{job.role} {subject}"
    started = session_mod.clock()
    s.log(console.start(agent, what, why))
    base = f"claude-{job.role}-{subject}" + (f"-{number}" if number > 1 else "")
    log = s.run_dir / f"{base}.log"
    job_id = s.last_job_id = record_start(
        s,
        ticket,
        milestone,
        job.role,
        agent,
        attempt=number,
        log_path=_rel(s, log),
        routing_reason=reason,
    )
    row = s.running_row
    _set_in_flight(
        s,
        kind=job.role,
        ticket=ticket,
        subject=subject,
        row=f"{row.kind} · {row.subject}" if row is not None else None,
        milestone=milestone,
        branch=s.git.current_branch(),
        agent=agent,
        job_id=job_id,
        session_id=resume,
    )
    # Claude's progress comes from the job's thread; its row is written from this one.
    latest: dict[str, Progress] = {}

    def write_progress() -> None:
        if (progress := latest.pop("progress", None)) is not None:
            claude_live_update(s, job_id, progress)

    while True:
        prompt = resume_prompt if resume else job.prompt + (partial_note if interrupted else "")
        resume_prompt = RESUME_PROMPT  # a later resume follows a pause for a limit
        log = s.run_dir / f"{base}{f'-retry{attempt}' if attempt else ''}.log"
        if attempt:
            s.log(console.resumed(agent, what))
        run = partial(
            adapter.run,
            runner,
            replace(job, prompt=prompt, resume=resume, system=_brief(s, job.role)),
            s.repo,
            log,
            session_mod.now(),
        )
        if runner.harness == CLAUDE:
            run = partial(run, on_progress=partial(latest.__setitem__, "progress"))
        try:
            result = with_progress(
                run, lambda elapsed: s.log(console.running(agent, what, elapsed)), write_progress
            )
        except procs.Skipped:
            # stopped before a result: the session to resume is in its stream (F416)
            if runner.harness == CLAUDE and log.is_file():
                lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
                _in_flight_session(s, stream_session(lines))
            raise
        _record_readings(s, agent, result.readings)
        if result.error == LOGIN:
            _login_expired(s)
            if give_up:
                break
            session = result.session_id or resume
            at = session_mod.now()
            resumes = at + LOGIN_CHECK
            if park:
                name = ticket or subject
                _park(s, job, name, milestone, agent, job_id, session, resumes, parked, login=True)
            # No queue to go back to (a review under `runner milestone`): it waits where it is
            attempt += 1
            resume = session
            interrupted = True
            _in_flight_session(s, resume)
            s.log(console.paused(agent, LOGIN_REASON, resumes, at))
            wait_for_claude(s, LOGIN_CHECK.total_seconds(), resumes, ticket or subject, limit=False)
            continue
        if result.error == TRANSIENT:
            if transient >= len(TRANSIENT_WAITS):
                s.report.notes.append(
                    f"{job.role} {subject}: failed {transient + 1} times on a passing error"
                    f" ({result.text}); treated as a failure."
                )
                break
            pause = TRANSIENT_WAITS[transient]
            transient += 1
            attempt += 1
            resume = result.session_id or resume
            interrupted = True
            _in_flight_session(s, resume)
            at = session_mod.now()
            resumes = at + timedelta(seconds=pause)
            s.log(console.paused(agent, f"interrupted ({result.text})", resumes, at))
            wait_for_claude(s, pause, resumes, ticket or subject, limit=False)
            continue
        if (limit := result.refusal) is not None:  # a limit (ADR 15 item 12)
            if not limit.certain:
                unsure += 1
                if unsure > UNSURE_LIMIT_RETRIES:
                    s.report.notes.append(
                        f"{job.role} {subject}: failed {unsure} times with what looked like a"
                        " usage limit; treated as a failure."
                    )
                    break
            _record(
                s,
                metrics.add_usage_event,
                agent,
                session_mod.now().isoformat(),
                "refusal",
                window=limit.window,
                resets_at=limit.resets_at.isoformat() if limit.resets_at else None,
            )
            if once or (give_up and limit.certain):
                s.log(f"[{agent}] {what}: refused by a usage limit; given up, not waited for")
                break
            if park and limit.certain:
                session = result.session_id or resume
                name = ticket or subject
                _park(s, job, name, milestone, agent, job_id, session, limit.resets_at, parked)
            # A known limit with no time: retry at the minimum, since a refused call costs
            # nothing and the exponential backoff overshot a 5 h window by hours (f1).
            wait = (
                max(60.0, (limit.resets_at - session_mod.now()).total_seconds() + 60)
                if limit.resets_at
                else s.cfg.backoff_min
                if limit.certain
                else backoff_seconds(attempt, s.cfg.backoff_min, s.cfg.backoff_max)
            )
            attempt += 1
            resume = result.session_id or resume
            interrupted = True
            _in_flight_session(s, resume)
            at = session_mod.now()
            resumes = at + timedelta(seconds=wait)
            s.state.paused_until = resumes.isoformat()
            save_state(s.state, s.state_path)
            why = "Claude usage limit" if limit.certain else "what looks like a Claude usage limit"
            s.log(console.paused(agent, why, resumes, at))
            s.report.notes.append(f"Paused {wait / 60:.0f} min for a Claude usage limit.")
            wait_for_claude(s, wait, resumes, ticket or subject)
            continue
        if resume and not result.ok and result.num_turns == 0 and not once:
            resume = None  # the session couldn't be resumed: start again, told about the tree
            attempt += 1
            continue
        break
    s.state.paused_until = None
    _in_flight_session(s, result.session_id)  # a skip from here on resumes it too
    _end_in_flight(s)  # a skip asked while it ran unwinds it here, its entry kept (F381 D2)
    s.state.count_run(milestone)
    save_state(s.state, s.state_path)
    if job_id is not None:
        _record(
            s,
            metrics.finish_job,
            job_id,
            ended=session_mod.now().isoformat(),
            outcome="passed" if result.ok else "failed",
            tokens_in=result.usage.get("input_tokens", 0),
            tokens_cached=result.usage.get("cache_read_input_tokens", 0),
            tokens_out=result.usage.get("output_tokens", 0),
            cost_usd=result.cost_usd,
            steps=result.num_turns,
            note=_process_note(process_note),
            session_id=result.session_id,
            log_path=_rel(s, log),
            model=result.model or None,
        )
        tell_new_model(s, job_id)
    s.report.claude_runs.append(
        ClaudeRunRecord(
            kind=job.role,
            subject=subject,
            duration_s=result.duration_s,
            tokens_in=result.usage.get("input_tokens", 0),
            tokens_out=result.usage.get("output_tokens", 0),
            cache_read=result.usage.get("cache_read_input_tokens", 0),
            ok=result.ok,
        )
    )
    elapsed = session_mod.clock() - started
    s.log(console.claude_end(agent, what, result.ok, elapsed, result.cost_usd, result.timed_out))
    if line := console.summary(agent, _note_summary(notes) or result.text):
        s.log(line)
    return result


def _login_asked(s: Session) -> bool:
    """Whether the owner's desk, in any project, already asks them to log in."""
    return bool(_record(s, metrics.machine_items, LOGIN_KIND))


def _login_expired(s: Session) -> None:
    """A job found the login expired: the next check is ``LOGIN_CHECK`` from now, and the
    owner is asked once, whatever else it stopped, here or in another project."""
    at = session_mod.now()
    s.login_checked = at
    if s.project_id is None or _login_asked(s):
        return
    _record(
        s,
        metrics.upsert_owner_item,
        s.project_id,
        LOGIN_KIND,
        LOGIN_SUBJECT,
        text=LOGIN_TEXT,
        command="",
        created=at.isoformat(),
    )
    s.report.notes.append(LOGIN_TEXT)
    session_mod._notify(s, *notify.item_message(LOGIN_KIND, LOGIN_SUBJECT))
