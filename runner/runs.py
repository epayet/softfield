"""A run's life (F445 D1): opening it, its heartbeat, the owner's skip, pause and Run this now
stopping the job in hand, putting an interrupted job away, and closing it. It imports
`runner/claude_job.py` and `runner/session.py`; no job module imports it. A name the tests patch
on the session is reached as ``session.now()`` (F445 D4)."""

import sqlite3
import threading
import time
from collections.abc import Callable, Collection, Mapping
from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import Any

from runner import backup, claude_job, dispatch, metrics, procs, prompts, runlogs, session
from runner import report as report_mod
from runner.agents import ANY, Agent, JobSpec
from runner.config import Config
from runner.gitops import LOCAL_MODEL_AGENT, Git, with_trailers
from runner.local_model import LIVE_EVERY
from runner.report import SessionReport
from runner.session import (
    CLAUDE_HEADLESS_AGENT,
    FIVE_HOUR_KIND,
    PICKING,
    RESERVE_KIND,
    RETRY,
    RUNNER_AGENT,
    SKIPPED_CAUSE,
    WEEK,
    RunnerError,
    Session,
    _due,
    _free_branch,
    _metrics_failed,
    _record,
    job_key,
    runner_commit,
    switch_on,
    sync_cards,
    sync_tickets,
)
from runner.state import State, load_state, save_state
from runner.usage import claude_tokens, transcripts_dir


def open_session(cfg: Config, command: str | None = "run") -> Session:
    """A session on a clean main. With a ``command``, it is recorded as a run in the metrics
    database; None records nothing."""
    git = Git(cfg.repo)
    state_path = cfg.runs_dir / "state.json"
    state = load_state(state_path)
    cut_off = state.in_flight
    recovered = _recover(git, state, state_path, cfg.agents) if cut_off is not None else ""
    # A ticket no longer parks at the week's reserve (ADR 44 item 6): an older run's entry goes,
    # and `_start_run` its desk item.
    # Nor at the 5-hour mark (ADR 50 items 3 and 4): the same.
    asked = [
        k
        for k, entry in state.parked.items()
        if entry.get("kind") in (RESERVE_KIND, FIVE_HOUR_KIND)
    ]
    for key in asked:
        del state.parked[key]
    from runner.milestone import forget_wrong_stops  # runner.milestone imports this module

    reopened = forget_wrong_stops(cfg.repo, state)
    # A ticket parked for a limit is tried again at once: the owner may have reset the
    # allowance before restarting (2026-10-01). Still limited, it parks on Claude's new reset.
    # A parked support job is a queue row, tried again the same way (`_queue_parked`).
    # Its stored reset stays Claude's: a start that never reached the ticket had written its
    # own time over it (f1-22's said 23:00 for Claude's 01:40, f1-51).
    at = session.now()
    retried = [k for k, entry in state.parked.items() if not _due(entry, at)]
    for key in retried:
        state.parked[key][RETRY] = True
    if asked or retried or reopened:
        save_state(state, state_path)
    # Without an in-flight job, a dirty tree isn't the runner's: leave it to the owner.
    if git.current_branch() != git.main or not git.is_clean():
        raise RunnerError(f"start the runner on a clean {git.main} branch")
    started = session.now()
    run_dir = cfg.runs_dir / f"{started.astimezone():%Y%m%d-%H%M%S}"
    run_dir.mkdir(parents=True, exist_ok=True)
    s = Session(
        cfg=cfg, git=git, state=state, report=SessionReport(started=started), run_dir=run_dir
    )
    try:  # housekeeping never breaks the session (ADR 39 item 2)
        runlogs.compress_old_runs(cfg.runs_dir, started, keep=run_dir, log=s.log)
    except Exception as exc:
        s.log(f"could not compress old run logs: {exc}")
    if cfg.backup is not None:
        s.backups = backup.Backups(cfg.metrics_db, cfg.backup)
    if command is not None:
        _start_run(s, command, cut_off.get("job_id") if cut_off else None)
        if s.project_id is not None:
            session._queue_parked(s, at)
    if recovered:
        s.log(recovered)
        s.report.notes.append(recovered)
    if reopened:  # bug-65
        note = f"review under way again, wrongly stopped: {', '.join(k.upper() for k in reopened)}"
        s.log(f"[{RUNNER_AGENT}] {note}")
        s.report.notes.append(note)
    return s


# --- recovery after an interruption (ADR 15 item 11) ---------------------------------------


WIP_INTERRUPTED = "wip {name} (interrupted)"
WIP_SKIPPED = "wip {name} (skipped)"

# --- the owner's skip (F381 D1, D2) ---------------------------------------------------------

SKIP = "skip"  # an owner request: subject the in-flight job's key (`in_flight_key`), no value
SKIPPED_BY_YOU = metrics.SKIPPED_BY_YOU  # in the job's note and the run report (F381)
SKIPPING = "skipping: it stops, keeps its work, and the next job goes first"
SKIP_ENDED = "it had ended"
SKIP_TOO_LATE = "too late: it had finished"
SKIP_NOT_HERE = "this job can't be skipped: it goes on"  # no queue to go back to (F416)


def in_flight_key(job: Mapping[str, Any] | None) -> str | None:
    """The key the Queue page names a job in flight by (F381 D1): its ticket's id, else its
    queued row's kind and subject (``planner · f10#1602``; a checkpoint's row names its
    milestone, its job only "checkpoint"); None with no job."""
    if not job:
        return None
    if job.get("ticket"):
        return str(job["ticket"])
    if job.get("row"):
        return str(job["row"])
    return f"{job.get('kind')} · {job.get('subject') or job.get('kind')}"


def _decide_skip(s: Session, subject: object) -> tuple[str, bool]:
    """The answer to a skip, and whether it stops the job now: the in-flight job it names, kept
    in ``s.skipping`` for `put_away_skipped` (`ask_skip`)."""
    with s.skip_lock:
        if subject is not None and subject == s.finished:
            return SKIP_TOO_LATE, False
        job = s.state.in_flight
        if subject is None or in_flight_key(job) != subject or job is None:
            return SKIP_ENDED, False
        if not s.skippable:
            return SKIP_NOT_HERE, False
        if s.skipping is not None:  # asked twice: it is stopping already
            return SKIPPING, False
        s.skipping = dict(job)
        return SKIPPING, True


def ask_skip(s: Session, subject: object, say: Callable[[str], object] = lambda _: None) -> str:
    """The owner's skip, answered (F381 D1, D2), ``say`` told before anything is stopped. The job
    in flight that it names is stopped: its entry is kept in ``s.skipping`` and its groups are
    stopped (`procs.cut`), so it unwinds into `put_away_skipped`. Once its result goes to main
    (`session.to_main`) it is too late; a skip of any other job, or of none, finds it had ended; a
    job outside the queue's turn goes on."""
    answer, stop = _decide_skip(s, subject)
    try:
        say(answer)
    finally:
        if stop:
            with s.skip_lock:
                if s.skipping is not None:  # else it unwound meanwhile: the next job isn't cut
                    procs.cut()
    return answer


def take_skips(s: Session, conn: sqlite3.Connection) -> None:
    """Each open ``skip`` of the project answered (`ask_skip`), on ``conn``, the heartbeat
    thread's own: it looks at every beat, whatever the job is doing (F381 D1). The answer is
    written before the job's groups are stopped, so it shows at once."""
    if s.project_id is None:
        return
    for row in metrics.open_requests(conn, s.project_id):
        if row["kind"] == SKIP:
            at = session.now().isoformat()
            ask_skip(s, row["subject"], partial(metrics.finish_request, conn, row["id"], at))


# --- the owner's Run this now (F415 D1-D5) ----------------------------------------------------

RUN_NOW = "run_now"  # an owner request: subject a row's key (`dispatch.line_key`), no value
RUN_NOW_STARTED = "it went next"
RUNS_ALREADY = "it runs already"
ASKED_SINCE = "another row was asked for since"


def cannot_go(why: str) -> str:
    """The answer to a run_now whose row can't go."""
    return f"it can't go now: {why}"


def serves(s: Session) -> frozenset[int]:
    """The projects (ids) whose pause, resume and run_now this session acts on: those its run
    serves, else its own alone."""
    mine = frozenset() if s.project_id is None else frozenset({s.project_id})
    return s.run_now_from or mine


def _newest(
    conn: sqlite3.Connection, kinds: Collection[str], projects: Collection[int]
) -> str | None:
    """The kind of the newest open request of ``kinds`` among ``projects``: a pause followed by
    a resume is a resume."""
    asked = [
        (int(r["id"]), kind)
        for kind in kinds
        for r in metrics.open_requests_of(conn, kind)
        if r["project_id"] in projects
    ]
    return max(asked)[1] if asked else None


def _pause_holds(conn: sqlite3.Connection, projects: Collection[int]) -> bool:
    """Whether the owner's pause holds the factory, or will at the next pick: a pause or a
    resume one of ``projects`` still has to take counts as taken."""
    asked = _newest(conn, (metrics.OWNER_PAUSE, "resume"), projects)
    if asked is not None:
        return asked == metrics.OWNER_PAUSE
    return metrics.open_pause(conn) is not None


def asked_run_now(
    conn: sqlite3.Connection, projects: Collection[int], at: str
) -> sqlite3.Row | None:
    """The run_now to act on among ``projects``' open ones: the newest, any older one answered
    (F415 D1). None while the owner's pause holds: each waits, open, for the resume."""
    asked = [r for r in metrics.open_requests_of(conn, RUN_NOW) if r["project_id"] in projects]
    if not asked or _pause_holds(conn, projects):
        return None
    for older in asked[:-1]:
        metrics.finish_request(conn, older["id"], at, ASKED_SINCE)
    return asked[-1]


def _in_hand(s: Session, job: Mapping[str, Any], key: str) -> bool:
    """Whether ``key`` names the job in hand: by its ticket, by its queued row, or, for a
    review, which has no row while it runs, by its milestone."""
    row = s.running_row
    return key in (
        in_flight_key(job),
        None if row is None else dispatch.line_key(row.kind, row.subject),
        None if job.get("ticket") else f"{job.get('kind')} · {job.get('milestone')}",
    )


def _stoppable(s: Session) -> bool:
    """Whether the job in hand can stop for a run_now or a pause, asked under ``skip_lock``: not
    one going to main, one stopping already, or one a skip can't stop. A review's round can be
    skipped, so it stops too (F416)."""
    job = s.state.in_flight
    return (
        job is not None and s.skippable and s.skipping is None and in_flight_key(job) != s.finished
    )


def _stop_in_hand(s: Session, job: Mapping[str, Any], paused_for: str | None = None) -> None:
    """Stop ``job``, still the one in hand, as a skip does, but not to be passed over. One that
    ended meanwhile, or went on to its next step, is left: the next look asks again."""
    with s.skip_lock:
        if s.state.in_flight is not job or not _stoppable(s):
            return
        s.skipping, s.gives_way, s.paused_for = dict(job), True, paused_for
        procs.cut()


def take_run_now(s: Session, conn: sqlite3.Connection) -> None:
    """At each look, on the heartbeat thread's ``conn``, the owner's open run_now of any project
    this run serves (F415 D2): the job in hand stops as a skip stops it, and the request stays
    open for the pick that starts its row. Nothing stops for the job in hand itself or for a
    row the stored plan says can't go: the request is answered. A job that can't be stopped is
    waited for (D3)."""
    job = s.state.in_flight
    if job is None:
        return
    at = session.now().isoformat()
    asked = asked_run_now(conn, serves(s), at)
    if asked is None:
        return
    key = str(asked["subject"] or "")
    if asked["project_id"] == s.project_id and _in_hand(s, job, key):
        metrics.finish_request(conn, asked["id"], at, RUNS_ALREADY)
        return
    with s.skip_lock:
        if not s.run_now_from or not _stoppable(s):
            return
    # the repo is on the job's branch now: what can go is what the last pick's plan says
    plan = metrics.latest_queue_plan(conn)
    if plan is None:
        return
    line = next(
        (
            ln
            for ln in plan["lines"]
            if ln["project"] == asked["project"]
            and dispatch.line_key(ln["kind"], ln["subject"]) == key
        ),
        None,
    )
    why = dispatch.NOT_IN_LINE if line is None else dispatch.held_by(line["waits"])
    if why is not None:
        metrics.finish_request(conn, asked["id"], at, cannot_go(why))
        return
    _stop_in_hand(s, job)


# The row key of the job Run this now started, by repo like `session.PICKED_WHY`: a review the
# owner asked for runs in a session of its own.
ASKED_NOW: dict[Path, str] = {}


def set_asked_now(repo: Path, key: str | None) -> None:
    """Keep the row a run_now is starting; None as the next pick begins."""
    ASKED_NOW.pop(repo, None)
    if key is not None:
        ASKED_NOW[repo] = key


def _ask_again(s: Session) -> None:
    """The job Run this now had started, stopped by the factory's pause, is asked for again, so it
    goes first after the resume (ADR 64 item 3); not when another row was asked for since."""
    key = ASKED_NOW.pop(s.repo, None)
    if key is None or s.project_id is None:
        return
    asked = _record(s, metrics.open_requests_of, RUN_NOW) or []
    if not any(r["project_id"] in serves(s) for r in asked):
        at = session.now().isoformat()
        _record(s, metrics.add_request, s.project_id, RUN_NOW, key, None, at)


# --- the owner's pause (ADR 64) ---------------------------------------------------------------

PAUSE_PROJECT, RESUME_PROJECT = "pause_project", "resume_project"  # owner requests (F124 D3)


def take_pause(s: Session, conn: sqlite3.Connection) -> None:
    """At each look, on the heartbeat thread's ``conn``, the owner's pause: the factory's, sent
    from any project this run serves, stops the job in hand as a run_now does; a project's own
    stops that project's, but no reply and no setup, since its planning goes on (ADR 64 item 4).
    The request stays open for the pick, which holds: the bar says "pausing" until the job is put
    away. A job that can't be stopped ends first."""
    job = s.state.in_flight
    if job is None or s.project_id is None:
        return
    if _pause_holds(conn, serves(s)):
        _stop_in_hand(s, job, metrics.OWNER_PAUSE)
    elif job["kind"] not in dispatch.PLANNING:
        asked = _newest(conn, (PAUSE_PROJECT, RESUME_PROJECT), {s.project_id})
        if asked == PAUSE_PROJECT:
            _stop_in_hand(s, job, PAUSE_PROJECT)


def settle_skip(s: Session, *, skippable: bool = False) -> None:
    """Before and after a job: a skip that stopped nothing more (the job parked itself, or
    ended first) holds no command of the next job. ``skippable``: the job about to run is one a
    skip may stop (`put_away_skipped` puts it away)."""
    with s.skip_lock:
        s.skipping, s.gives_way, s.paused_for = None, False, None
        s.skippable = skippable
    procs.clear_cut()


def put_away_skipped(s: Session) -> None:
    """The skipped job put away inside the run (F381 D2, D3): its work kept as after a Ctrl-C,
    but costing no attempt (`_recover`), its job's row noted "skipped by you", and the job
    passed over at the next pick (``state.skipped``, D4), unless it gave way to a run_now: the
    row asked for is that pick, and passing it over too would cost a second turn (F415 D4). One
    the owner's pause stopped is noted "paused by you" and goes on at its own place after the
    resume (ADR 64 item 3), first if Run this now had started it (`_ask_again`). The run goes on:
    no report, no restart, the heartbeat beating."""
    job, gives_way, paused_for = s.state.in_flight or s.skipping, s.gives_way, s.paused_for
    settle_skip(s)
    if job is None:  # it had put itself away (parked) before it unwound
        return
    s.state.in_flight = job
    s.state.paused_until = None  # a wait for a limit, if it was in one, is over
    note = metrics.PAUSED_BY_YOU if paused_for else SKIPPED_BY_YOU
    line = _recover(s.git, s.state, s.state_path, s.cfg.agents, skipped=True, note=note)
    ticket = str(job.get("ticket"))
    numbered = (ticket, "local")
    if ticket in s.state.skipped_attempts and numbered in s.job_numbers:
        # the attempt that goes on takes the stopped job's number (ADR 64, `next_number`)
        s.job_numbers[numbered] -= 1
    if not gives_way:
        s.state.skipped = in_flight_key(job)
    save_state(s.state, s.state_path)
    if job.get("job_id") is not None and s.run_id is not None:
        at, job_id = session.now().isoformat(), job["job_id"]
        said = job.get("session_id") or None
        _record(
            s, metrics.finish_job, job_id, ended=at, outcome="failed", note=note, session_id=said
        )
    if paused_for == metrics.OWNER_PAUSE:
        _ask_again(s)
    s.log(line)
    s.report.notes.append(line)


def _recover(
    git: Git,
    state: State,
    state_path: Path,
    agents: Mapping[str, Agent],
    *,
    skipped: bool = False,
    note: str = SKIPPED_BY_YOU,
) -> str:
    """Put away what an interrupted job left: its changes committed to its branch (or to
    ``interrupted/…`` when it ran on main), main checked out clean, co-authored by the job's
    agent among ``agents``. A Claude job keeps its session id for its next run; a local attempt
    counts as timed out, unless it had finished: then its gates run again. Returns the console
    line that says what was recovered.

    ``skipped``: the owner stopped it (F381 D3), and ``note`` says how. Nothing counts against
    it: an unfinished local attempt keeps its number for the next (``state.skipped_attempts``)
    and its OpenCode conversation (``state.skipped_sessions``), and a Claude job's next run is
    told it was paused, not interrupted."""
    job = state.in_flight or {}
    kind, ticket, branch = str(job["kind"]), job.get("ticket"), str(job["branch"])
    agent = str(job.get("agent") or RUNNER_AGENT)
    by = agents.get(agent)
    name = ticket or job.get("subject") or kind
    target: str | None = branch
    gone = not git.run("rev-parse", "--verify", "-q", f"refs/heads/{branch}", check=False).strip()
    if gone and skipped and kind != "local":
        # a reply stopped before its first draft: its job removed the empty `plan/…` as it
        # unwound, so only its session is left to keep
        branch, gone = git.main, False
    if branch == git.main:
        target = None
        if not git.is_clean():
            target = _free_branch(git, f"interrupted/{kind}-{ticket or job.get('milestone')}")
            git.run("checkout", "-q", "-b", target)
    elif gone:
        # its branch is gone (Softfield's repo was split from Coucou's, ADR 30; or deleted by
        # hand): nothing to put away, and the ticket starts again from main
        state.in_flight = None
        save_state(state, state_path)
        return f"↺ [{agent}] the interrupted {name}'s branch {branch} is gone: it starts again"
    elif git.current_branch() != branch:
        git.checkout(branch)  # the tree's changes come along
    if kind == "local":
        what = f"attempt {job.get('attempt', '?')} of {ticket}"
        done = f"wip {ticket} attempt {job.get('attempt', '?')}"
        # The attempt's own commit at the tip of a clean branch: it had finished, and the stop
        # came during its gates. f19-01's third attempt passed its own check-all at minute 57,
        # was stopped 13 minutes into the gates, and would have been run again (2026-10-13).
        finished = git.is_clean() and git.run("log", "-1", "--format=%s").strip() in (
            done,
            f"{done} (formatted)",
        )
        stop = "skipped" if skipped else "interrupted"
        kept = finished or git.commit_all(
            with_trailers(f"{done} ({stop})", by=by, agent=LOCAL_MODEL_AGENT)
        )
        attempt = job.get("attempt")
        if finished:
            state.regate[str(ticket)] = {
                "attempt": attempt,
                "agent": agent,
                "job_id": job.get("job_id"),
                **({"note": f"{note}; its gates ran again"} if skipped else {}),
            }
            after = "it had finished, so only its gates run again"
        elif skipped and isinstance(attempt, int):
            state.skipped_attempts[str(ticket)] = attempt
            after = f"it goes on as attempt {attempt}, costing none"
            state.skipped_sessions.pop(str(ticket), None)
            if job.get("session_id"):  # an OpenCode attempt's conversation (F420 D7)
                state.skipped_sessions[str(ticket)] = {
                    "session_id": str(job["session_id"]),
                    "agent": agent,
                    "ticket_hash": str(job.get("ticket_hash") or ""),
                }
                after += ", in the same conversation"
        else:
            state.timed_out[str(ticket)] = state.timed_out.get(str(ticket), 0) + 1
            after = "it counts as timed out"
    else:
        what = f"{kind} {name}"
        message = (WIP_SKIPPED if skipped else WIP_INTERRUPTED).format(name=ticket or kind)
        kept = git.commit_all(with_trailers(message, by=by, agent=CLAUDE_HEADLESS_AGENT))
        session = str(job.get("session_id") or "")
        # off main, its branch holds the work even with nothing left to commit (a lead ticket
        # stopped during its check-all: the runner had committed it)
        where = target if target and (kept or branch != git.main) else ""
        kept = kept or bool(where)  # what the line below says
        state.interrupted[job_key(kind, str(name))] = {
            "session_id": session,
            "branch": where,
            "agent": agent,  # the session resumes on it (ADR 32 item 1)
            **({"cause": SKIPPED_CAUSE} if skipped else {}),
        }
        after = (
            f"its session {session} resumes on its next run"
            if session
            else "it starts again on its next run"
        )
    if target is not None or git.current_branch() != git.main:
        git.checkout(git.main)
    state.in_flight = None
    save_state(state, state_path)
    changes = f"its changes are on {target}" if kept else "it had changed nothing"
    if skipped:
        return f"↷ [{agent}] put away the {what}, {note}: {changes}; {after}"
    return f"↺ [{agent}] recovered the interrupted {what}: {changes}; {after}"


HEARTBEAT_EVERY = LIVE_EVERY  # seconds between the heartbeat thread's beats (f1-49)


def _start_run(s: Session, command: str, cut_off_job: int | None = None) -> None:
    try:
        s.db = metrics.open_db(s.cfg.metrics_db)
    except Exception as exc:
        _metrics_failed(s, exc)
        return
    s.project_id = _record(
        s,
        metrics.upsert_project,
        s.cfg.project_name,
        repo=str(s.repo),
        description=s.cfg.project_description or None,
    )
    if s.project_id is not None:
        at = s.report.started.isoformat()
        _record(s, _resolve_reserve_parks, s.project_id, at)
        s.run_id = _record(
            s,
            metrics.upsert_run,
            s.project_id,
            s.run_dir.name,
            command=command,
            started=at,
            heartbeat=at,
        )
        if s.run_id is not None:
            OPEN_RUNS.append(s)
            session.set_activity(s, PICKING)
            if cut_off_job is not None:
                _record(s, metrics.end_interrupted, cut_off_job)
            # a bench beside the runner keeps its heartbeat fresh: leave it working
            _record(s, metrics.close_abandoned, s.project_id, s.run_id, session.now() - LIVE)
            if switch_on(s.state, WEEK, session.now()):  # the owner lets this run use the reserve
                _record(s, metrics.set_run_reserve, s.run_id)
            _start_heartbeat(s, s.run_id)
        sync_tickets(s)
        sync_cards(s)
        offer_missed_steps(s)


def offer_missed_steps(s: Session) -> None:
    """The set-up steps the project missed, offered once on one card (F336 D3). A failure is a
    console line and never stops the session: a later one tries again."""
    if s.db is None:
        return
    try:
        from runner import planting  # its imports reach the scheduler, which imports this module

        name = s.cfg.project_name
        said = planting.plant_missed_steps(s.repo, s.cfg.metrics_db, s.db, name, session.now())
    except Exception as exc:
        said = f"could not plant the set-up steps this project missed: {exc}"
    if said is not None:
        s.log(f"[{RUNNER_AGENT}] {said}")


def _resolve_reserve_parks(conn: sqlite3.Connection, project_id: int, at: str) -> None:
    """The desk items of tickets an older run parked at the week's reserve (ADR 44 item 6) or at
    the 5-hour mark (ADR 50 item 3), and the items of earlier lapsed switches (F97 D7: a lapse
    now asks nothing), all answered."""
    for row in metrics.open_owner_items(conn, project_id):
        if row["kind"] in (FIVE_HOUR_KIND, RESERVE_KIND):
            metrics.resolve_owner_item(conn, row["id"], at)


def _start_heartbeat(s: Session, run_id: int) -> None:
    """Beat the run's heartbeat every ``HEARTBEAT_EVERY`` seconds, whatever the run is doing
    (f1-49): a Claude job, the gates, check-all or a pause write nothing until they end. The
    thread has its own connection (sqlite3's can't cross threads) and is a daemon, so a crash
    or a Ctrl-C leaves the heartbeat stale, as D3 wants. Between beats, every ``session.LOOK_EVERY``
    seconds, it takes the owner's skips (`take_skips`, F381 D1), pause (`take_pause`, ADR 64) and
    Run this now (`take_run_now`, F415 D2): the one moment a request is looked at while a job
    runs."""

    def beat() -> None:
        try:
            conn = metrics.open_db(s.cfg.metrics_db)
        except Exception as exc:
            _metrics_failed(s, exc)
            return
        try:
            beaten = time.monotonic()
            while not s.heartbeat_stop.wait(min(session.LOOK_EVERY, HEARTBEAT_EVERY)):
                if time.monotonic() - beaten >= HEARTBEAT_EVERY:
                    beaten = time.monotonic()
                    try:
                        metrics.update_run_heartbeat(conn, run_id, session.now().isoformat())
                    except Exception as exc:
                        _metrics_failed(s, exc)
                try:
                    take_skips(s, conn)
                    take_pause(s, conn)
                    take_run_now(s, conn)
                except Exception as exc:
                    _metrics_failed(s, exc)
        finally:
            conn.close()

    s.heartbeat = threading.Thread(target=beat, name="runner-heartbeat", daemon=True)
    s.heartbeat.start()


def _stop_heartbeat(s: Session) -> None:
    if s.heartbeat is not None:
        s.heartbeat_stop.set()
        s.heartbeat.join()  # a beat in flight lands before the run's end, never after
        s.heartbeat = None


def _finish_run(s: Session, verdict: str) -> None:
    _stop_heartbeat(s)
    OPEN_RUNS[:] = [other for other in OPEN_RUNS if other is not s]
    if s.run_id is not None:
        _record(s, metrics.end_run, s.run_id, session.now().isoformat(), verdict)
    if s.db is not None:
        s.db.close()
        s.db = None


# The sessions whose run hasn't ended: `end_open_runs` ends them when the command exits.
OPEN_RUNS: list[Session] = []


def end_open_runs() -> None:
    """End every run this process left open: a Ctrl-C or a crash stopped it before
    `close_session` (f2-03). The command calls it on any exit; a run ended already isn't
    here."""
    for s in list(OPEN_RUNS):
        _finish_run(s, "interrupted")


LIVE = timedelta(minutes=2)  # f1 D3: an older heartbeat means the runner stopped


def close_session(s: Session) -> SessionReport:
    s.report.ended = session.now()
    if not s.report.tasks and not s.report.claude_runs:
        _finish_run(s, "nothing to do")
        s.log("[runner] Nothing to do.")
        return s.report
    claude = claude_tokens(transcripts_dir(s.repo), s.report.started, s.report.ended)
    path = report_mod.write(s.repo, s.report, claude)
    if s.cfg.narrative and s.report.tasks:
        milestone = s.report.tasks[0].milestone
        job = JobSpec(
            role="narrative",
            prompt=prompts.NARRATIVE.format(report=path.relative_to(s.repo).as_posix()),
            timeout=s.cfg.claude_timeout,
            edit=(ANY,),
        )
        claude_job.call_claude(s, job, milestone, "session")
    merged = sum(t.result == "done" for t in s.report.tasks)
    _finish_run(s, f"{merged} merged, {len(s.report.tasks) - merged} not")
    runner_commit(s, "runner: changes left over at a session's end")  # F453 D4: often none
    s.log(f"[runner] Session report: {path.relative_to(s.repo)}")
    return s.report
