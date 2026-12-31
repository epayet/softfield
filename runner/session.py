"""What every runner job shares (F290 D1): the session, the clock, the job records, the queue's
rows and routing. It imports nothing at the top from `runner.runs`, `runner.claude_job`, the job
modules or `runner.loop`, which import it (F290 D4). A name the tests patch is reached as
``session.now()`` (F290 D5)."""

import sqlite3
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Concatenate

from runner import (
    backup,
    card_docs,
    console,
    dispatch,
    metrics,
    notify,
    order,
    procs,
    router,
    tools,
)
from runner.agents import (
    Agent,
    JobResult,
    is_local,
)
from runner.config import Config, read_protected
from runner.gitops import (
    LOCAL_MODEL_AGENT,
    Git,
    GitError,
    with_trailers,
)
from runner.local_model import (
    TokenTotals,
    stream_facts,
)
from runner.report import SessionReport, TaskRecord
from runner.state import State, save_state
from runner.tasks import (
    LATER,
    STOPPED,
    Task,
    TaskError,
    blocked_ids,
    difficulty,
    full_key,
    load_dir,
    milestone_file,
    milestone_key,
    parse_sections,
    short_key,
    split_frontmatter,
    stopped_ids,
    task_ids,
)

RUNNER_AGENT = "runner"
CLAUDE_HEADLESS_AGENT = "claude-headless"
STAND_IN = "checkpoint-stand-in"  # who does the checkpoint when Claude can't (ADR 16 item 9)


class RunnerError(RuntimeError):
    pass


def now() -> datetime:
    """The moment, in UTC: every stored time is (F187 D1). A person's view converts it with
    ``.astimezone()``."""
    return datetime.now(UTC)


def local_clock() -> datetime:
    """The moment in the machine's zone, for what a person reads (the console's stamps)."""
    return now().astimezone()


def clock() -> float:
    """Seconds for the console's timings; a test swaps it to skip ten minutes."""
    return time.monotonic()


PROGRESS_EVERY = 600.0  # seconds between the console's progress lines (f1-42)
POLL_S = 1.0  # how often a job in a thread is checked for a due progress line


class Ticker:
    """When the next progress line is due: every ``PROGRESS_EVERY`` seconds from its start."""

    def __init__(self) -> None:
        self.started = clock()
        self.next_at = self.started + PROGRESS_EVERY

    def due(self) -> float | None:
        """The seconds elapsed if a progress line is due, else None."""
        at = clock()
        if at < self.next_at:
            return None
        while self.next_at <= at:
            self.next_at += PROGRESS_EVERY
        return at - self.started


def with_progress[T](
    work: Callable[[], T],
    tick: Callable[[float], None],
    poll: Callable[[], None] | None = None,
) -> T:
    """Run ``work`` in a thread; while it runs, ``tick`` gets the seconds elapsed every
    ``PROGRESS_EVERY`` seconds, and ``poll`` is called every ``POLL_S`` seconds, here (the
    metrics connection can't cross threads). Its result or exception comes back here."""
    box: dict[str, Any] = {}

    def target() -> None:
        try:
            box["value"] = work()
        except BaseException as exc:
            box["error"] = exc

    ticker = Ticker()
    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    while thread.is_alive():
        thread.join(POLL_S)
        if poll is not None:
            poll()
        if thread.is_alive() and (elapsed := ticker.due()) is not None:
            tick(elapsed)
    procs.check_cut()  # a skip stopped its work (F381 D2): whatever it returned, it unwinds
    if "error" in box:
        raise box["error"]
    value: T = box["value"]
    return value


def runner_commit(s: Session, message: str, by: Agent | None = None) -> bool:
    """The runner's own commit (task moves, reports), `Agent: runner` (ADR 00 A4); one that
    holds an agent's work (a stand-in's checkpoint) is co-authored ``by`` it (F312 D3)."""
    return s.git.commit_all(with_trailers(message, by=by, agent=RUNNER_AGENT))


def local_wip_commit(s: Session, message: str, agent: str) -> bool:
    """The developer ``agent``'s work on its task branch; squashed away on merge, kept on
    escalation."""
    return s.git.commit_all(with_trailers(message, by=s.agent(agent), agent=LOCAL_MODEL_AGENT))


def claude_commit(s: Session, message: str, agent: str | None = None, **trailers: str) -> bool:
    """A lead job's work, `Agent: claude-headless`, co-authored by ``agent`` (an id), else by the
    agent the last lead job ran on (F312 D3)."""
    by = s.agent(agent) if agent is not None else s.last_agent
    return s.git.commit_all(with_trailers(message, by=by, agent=CLAUDE_HEADLESS_AGENT, **trailers))


@dataclass
class Session:
    cfg: Config
    git: Git
    state: State
    report: SessionReport
    run_dir: Path
    contexts: dict[str, int] = field(default_factory=dict)  # by model, what LM Studio loaded
    # The metrics database (f1 D2), best effort: None when it couldn't be opened.
    db: sqlite3.Connection | None = None
    project_id: int | None = None
    run_id: int | None = None
    db_failed: bool = False
    # The thread that beats the run's heartbeat while the process lives (f1-49), and its stop.
    heartbeat: threading.Thread | None = None
    heartbeat_stop: threading.Event = field(default_factory=threading.Event)
    # Jobs so far per (ticket, role group): the next job's `attempt` and its log's number.
    job_numbers: dict[tuple[str | None, str], int] = field(default_factory=dict)
    last_job_id: int | None = None  # the last Claude job's row, for its findings
    last_agent: Agent | None = None  # the agent the last lead job ran on: its commits' co-author
    # The milestone whose review stops after this round, while its fixes run: no round reads them
    last_round: str | None = None
    ticket_started: float = 0.0  # `clock()` when the current ticket started, for the console
    # What the run says it does outside a job, and until when it waits (`set_activity`).
    activity: str | None = None
    waiting_until: datetime | None = None
    pre_review_failed: dict[str, datetime] = field(default_factory=dict)  # when one didn't run
    # When `waits.fresh_reading`'s last probe read nothing: the next one waits (F89 D2)
    probe_failed_at: datetime | None = None
    login_checked: datetime | None = None  # when Claude's login last answered (`check_login`)
    # Queue rows the metrics database couldn't take (f8 D1): this session runs them still.
    unqueued: dict[int, dispatch.Queued] = field(default_factory=dict)
    running_row: dispatch.Queued | None = None  # the queued job running now: its job's row
    # A ticket's record while it waits behind its queued direction, for its last attempt.
    waiting: dict[str, TaskRecord] = field(default_factory=dict)
    # The metrics database's copies (F20 D1), None without `[backup]`; a failure is noted once
    backups: backup.Backups | None = None
    backup_failed: bool = False
    utc_settled: bool = False  # F187 D5: the old times are converted, or a collision was said once
    picks: int = 0  # jobs run so far, tickets and queued jobs (`run_projects`'s round)
    started_project: bool = False  # the last requests applied started a project (F277 D2)
    # The owner's skip (F381): the heartbeat thread takes it while the main thread runs the job,
    # each under this lock. ``skipping`` is the in-flight entry a skip stopped, as it was;
    # ``finished`` the key of the job whose result goes to main, too late to skip.
    skip_lock: threading.Lock = field(default_factory=threading.Lock)
    skipping: dict[str, Any] | None = None
    finished: str | None = None
    skippable: bool = False  # a job `runs.put_away_skipped` can put away runs (`loop.skippable`)
    # The owner's Run this now (F415): the projects (ids) whose rows this run's next pick can
    # start, so only for one of them does the job in hand stop; none in a run that takes none.
    run_now_from: frozenset[int] = frozenset()
    # ``skipping`` was stopped for a run_now or a pause: it isn't passed over too
    gives_way: bool = False
    paused_for: str | None = None  # the pause that stopped ``skipping`` (ADR 64), by its kind

    @property
    def repo(self) -> Path:
        return self.cfg.repo

    @property
    def state_path(self) -> Path:
        return self.cfg.runs_dir / "state.json"

    def tasks_dir(self, name: str) -> Path:
        return self.repo / ".softfield" / "tasks" / name

    def agent(self, agent_id: str) -> Agent | None:
        """The `[agents]` entry ``agent_id`` names; None for one no longer declared."""
        return self.cfg.agents.get(agent_id)

    def log(self, message: str) -> None:
        """One console line (`runner.console`); an empty one is a blank line."""
        print(f"[{local_clock():%H:%M:%S}] {message}" if message else "", flush=True)


SKIPPED_CAUSE = "skipped"  # an interrupted entry's cause


def to_main(s: Session, key: str) -> None:
    """The job ``key``'s result goes to main from here (F381 D2): a skip asked before is taken
    now (``Skipped``), with nothing merged yet; one asked after is too late, and the merge is
    never cut."""
    with s.skip_lock:
        if s.skipping is not None:
            raise procs.Skipped
        s.finished = key


def _end_in_flight(s: Session) -> None:
    """The in-flight entry goes, unless a skip stopped the job: then ``Skipped``, the entry kept
    for `runs.put_away_skipped` (taken under the lock `runs.ask_skip` takes: none falls between)."""
    with s.skip_lock:
        if s.skipping is not None:
            raise procs.Skipped
        s.state.in_flight = None


def job_key(kind: str, name: str) -> str:
    """What names a Claude job across runs: its kind and its ticket, else its subject."""
    return f"{kind}:{name}"


def _set_in_flight(s: Session, **entry: Any) -> None:
    s.state.in_flight = {**entry, "started": now().isoformat()}
    s.finished = None  # a new job: a skip of it is taken
    save_state(s.state, s.state_path)


def _clear_in_flight(s: Session) -> None:
    if s.state.in_flight is not None:
        _end_in_flight(s)
        save_state(s.state, s.state_path)


def _in_flight_session(s: Session, session_id: str | None) -> None:
    """The in-flight job's session, once known: what its next run resumes."""
    if s.state.in_flight is not None and session_id:
        s.state.in_flight["session_id"] = session_id
        save_state(s.state, s.state_path)


def _free_branch(git: Git, name: str) -> str:
    """``name``, or ``name-2``, ``name-3``…: an earlier interruption's branch is kept."""
    taken = set(git.run("branch", "--list", "--format=%(refname:short)").split())
    candidate, n = name, 1
    while candidate in taken:
        n += 1
        candidate = f"{name}-{n}"
    return candidate


# --- the metrics database (f1 D2, D3): best effort ----------------------------------------


LOOK_EVERY = 5.0  # seconds between the heartbeat's looks at the owner's requests (ADR 64 item 5)
_failed_lock = threading.Lock()  # the heartbeat thread and the run may fail at once


def _metrics_failed(s: Session, exc: Exception) -> None:
    with _failed_lock:
        if s.db_failed:
            return
        s.db_failed = True
    s.report.notes.append(
        f"The metrics database failed ({type(exc).__name__}: {exc}); the run went on"
        " without the rows it couldn't write. Later failures aren't listed."
    )


def _record[**P, T](
    s: Session,
    write: Callable[Concatenate[sqlite3.Connection, P], T],
    *args: P.args,
    **kwargs: P.kwargs,
) -> T | None:
    """One write to the metrics database. A write that fails is noted once in the session
    report and never stops the run."""
    if s.db is None:
        return None
    try:
        return write(s.db, *args, **kwargs)
    except Exception as exc:
        _metrics_failed(s, exc)
        return None


def _notify(s: Session, words: str, path: str) -> None:
    """One notification to the owner's phone (ADR 31); one that wasn't sent is a report note."""
    if (note := notify.to_owner(s.cfg.project_name, words, path)) is not None:
        s.report.notes.append(note)


def tell_new_model(s: Session, job_id: int) -> None:
    """After a job's model is written: the owner is told, once, of a Claude agent's new one
    (F407 D4), in the run's report and on their phone. Best effort, like every write."""
    at = now().isoformat()
    if (found := _record(s, metrics.claim_new_model, job_id, f"{CLAUDE}-", at)) is None:
        return
    words, path = notify.new_model_message(*found)
    s.report.notes.append(words)
    _notify(s, words, path)


def _rel(s: Session, path: Path) -> str:
    return path.relative_to(s.repo).as_posix()


TICKET_FOLDERS = ("ready", "done", *STOPPED, LATER)


def sync_tickets(s: Session) -> None:
    """Every ticket in .softfield/tasks/ with its folder's state (f1 D4): the queue the dashboard
    reads.
    A row whose file is in no folder (deleted, like f1-30 by ADR 15, or f4-21 while blocked)
    leaves it, unless it is done."""
    present = set()
    for folder in TICKET_FOLDERS:
        for path in sorted(s.tasks_dir(folder).glob("*.md")):
            record_ticket(s, path)
            present.add(path.stem)
    if s.project_id is not None:
        _record(s, metrics.remove_missing_tickets, s.project_id, present)
        _record(s, metrics.fold_short_milestones, s.project_id)  # F171 D2
        _count_code_lines(s, s.project_id)


def _count_code_lines(s: Session, project_id: int) -> None:
    """The code lines of merges recorded without them, and their longest file's, each counted
    once (F296 D1). A failure is a report note and never stops the run: the next sync tries
    again."""
    try:
        for ticket, commit in _record(s, metrics.uncounted_commits, project_id) or []:
            added, removed = s.git.commit_code_lines(commit)
            _record(
                s,
                metrics.upsert_ticket,
                project_id,
                ticket,
                code_added=added,
                code_removed=removed,
                largest_file=s.git.commit_largest_file(commit),
            )
    except Exception as exc:
        line = f"counting the merged tickets' code lines failed ({exc})."
        if line not in s.report.notes:
            s.report.notes.append(line)


def sync_cards(s: Session) -> None:
    """Every milestone doc's card (f5 D4) and title, as ``sync_tickets`` does for tickets: an
    idea with no tickets yet is on the board too. A doc not named by a key is left out, and a
    card whose doc is gone (merged away, dropped, deleted) leaves the board (f6-17). The
    queue's list too, as ``board_order`` (F222 D5)."""
    if s.project_id is None:
        return
    present = set()
    for path in sorted((s.repo / ".softfield" / "cards").glob("*.md")):
        try:
            key = milestone_key(path.stem)
        except TaskError:
            continue
        present.add(short_key(key))  # an unreadable doc's card stays where it is
        try:
            text = path.read_text(encoding="utf-8")
        except OSError, UnicodeDecodeError:
            continue
        found = card_docs.card(key, text)
        # A review's sheet too: the desk lists a milestone for sign-off once it is stored, and
        # one written outside a review job (or unread when it was written) would never be
        review = milestone_file(s.repo, "reviews", key)
        try:
            sheet = (
                card_docs.signoff_sections(review.read_text(encoding="utf-8"))
                if review.is_file()
                else {}
            )
        except OSError, UnicodeDecodeError:
            sheet = {}
        _record(
            s,
            metrics.upsert_milestone,
            s.project_id,
            key,
            title=card_docs.milestone_doc(text).get("title"),
            state=found.state,
            signoff=sheet or None,
        )
    _record(s, metrics.remove_cards, s.project_id, present=present)
    # F222 D5: the dashboard's copy of the queue's list, equal to the file (none: no list)
    _record(s, metrics.set_board_order, s.project_id, order.read_order(s.repo) or [])


PICKING = "picking the next ticket"
# A job that writes tickets checks them as Approve will (`runner check-tickets`, read-only)
CHECK_TICKETS = "softfield check-tickets"


def set_activity(s: Session, activity: str | None, waiting_until: datetime | None = None) -> None:
    """What the run does outside a job, and until when it waits (f1 D3, amended); None
    clears both. Best effort, like every write."""
    s.activity, s.waiting_until = activity, waiting_until
    if s.run_id is None:
        return
    until = waiting_until.isoformat() if waiting_until else None
    _record(s, metrics.update_run_activity, s.run_id, activity, until)


@contextmanager
def doing(s: Session, activity: str, waiting_until: datetime | None = None) -> Iterator[None]:
    """The run's activity while the block runs (the gates, check-all, a question, a ticket),
    then back to what it did before, so that it never goes blank while the run lives
    (f2-03)."""
    before = s.activity, s.waiting_until
    set_activity(s, activity, waiting_until)
    try:
        yield
    finally:
        set_activity(s, *before)


def check_backup(s: Session) -> None:
    """The metrics database's copy, when one is due (F20 D1): at the run's start, at each pick
    and while it waits. A failure is a console line and a report note (once until a copy
    works again), never an error that stops the run; a later check tries again."""
    path: Path | None = None
    if s.backups is not None:
        path = _backup_copy(s, s.backups)
    _convert_old_times(s, path)


def _convert_old_times(s: Session, copy: Path | None) -> None:
    """F187 D5: once, right after a copy holds the old times as they were, they become UTC.
    With no backup set, a copy is written beside the database first. A collision on a unique
    key changes nothing, leaves the step owed, and is said once."""
    if s.utc_settled or (s.backups is not None and copy is None):
        return
    try:
        conn = metrics.open_db(s.cfg.metrics_db)
    except Exception:
        return
    try:
        if not metrics.utc_step_owed(conn):
            s.utc_settled = True
            return
        if copy is None:
            backup.copy(s.cfg.metrics_db, s.cfg.metrics_db.parent, now())
        changed = metrics.convert_old_times_to_utc(conn, now().astimezone(UTC).isoformat())
        s.utc_settled = True
        s.log(f"[{RUNNER_AGENT}] converted {changed} stored times to UTC (F187)")
    except sqlite3.IntegrityError as exc:
        s.utc_settled = True
        line = (
            f"Converting the stored times to UTC (F187) hit a clash ({exc}); nothing changed, and"
            " the next run tries again."
        )
        s.log(f"[{RUNNER_AGENT}] {line}")
        s.report.notes.append(line)
    except Exception as exc:
        line = f"converting the stored times to UTC failed ({exc}); a later check tries again."
        s.log(f"[{RUNNER_AGENT}] {line}")
    finally:
        conn.close()


def _backup_copy(s: Session, backups: backup.Backups) -> Path | None:
    """The new copy when one is due; a failure is noted once (see ``check_backup``)."""
    try:
        path = backups.check(now())
    except Exception as exc:
        line = (
            f"The metrics database's backup failed ({type(exc).__name__}: {exc}); the run went"
            " on, and a later check tries again."
        )
        s.log(f"[{RUNNER_AGENT}] {line}")
        if not s.backup_failed:
            s.backup_failed = True
            s.report.notes.append(line)
        return None
    if path is not None:
        s.backup_failed = False
        s.log(f"[{RUNNER_AGENT}] backed up the metrics database to {path}")
    return path


BACKUP_POLL_S = 3600.0  # how often a long sleep stops to check the backup (F20 D1)
WAITING_FOR_CLAUDE = "waiting for Claude"


def _sleep(s: Session, seconds: float) -> None:
    """Sleep, a look at a time while a job the owner can stop is in hand: a wait runs no command
    for `procs.cut` to stop, so it raises ``Skipped`` itself (ADR 64)."""
    if not s.skippable:
        time.sleep(seconds)
        return
    while seconds > 0:
        time.sleep(min(LOOK_EVERY, seconds))
        procs.check_cut()
        seconds -= LOOK_EVERY


def wait_for_claude(
    s: Session,
    seconds: float,
    resumes: datetime,
    what: str | None,
    limit: bool = True,
    until: Callable[[], bool] | None = None,
) -> None:
    """Sleep through a pause for Claude (a limit, a passing error, nothing to run without
    it), the run saying so, and for what, until it ends. A wait for a ``limit`` is kept as a
    ``wait`` usage event, from now to ``resumes``: what clogged the line (f3-04). With
    ``until``, it is asked at once and every ``SWITCH_POLL_S`` seconds, and ends the wait. The
    backup is checked every ``BACKUP_POLL_S`` seconds of it, or every poll."""
    if limit:
        at = now().isoformat()
        _record(s, metrics.add_usage_event, RUNNER_AGENT, at, "wait", resets_at=resumes.isoformat())
    waiting = f"{WAITING_FOR_CLAUDE} · {what}" if what else WAITING_FOR_CLAUDE
    with doing(s, f"{waiting} until {resumes.astimezone():%H:%M}", resumes):
        if until is None:
            step = BACKUP_POLL_S if s.backups is not None else seconds
            left = seconds
            while left > 0:
                _sleep(s, min(step, left))
                left -= step
                check_backup(s)
            return
        ends = now() + timedelta(seconds=seconds)
        while (left := (ends - now()).total_seconds()) > 0 and not until():
            _sleep(s, min(SWITCH_POLL_S, left))
            check_backup(s)


def _milestone_row(s: Session, milestone: str) -> int | None:
    """The milestone's row, by its card's full key: a ticket may name it short (`milestone:
    f2`), and F2's and F4's tickets then sat on a row of their own, so the card holding the
    review's sheet looked empty and theirs waited for a review that was done (2026-10-22)."""
    if s.project_id is None:
        return None
    return _record(s, metrics.upsert_milestone, s.project_id, full_key(s.repo, milestone))


def record_ticket(
    s: Session,
    path: Path,
    state: str | None = None,
    *,
    merged_by: str | None = None,
    commit: str | None = None,
) -> None:
    """A ticket's row: its text and its state (its folder's, unless given). A merge adds who
    merged it, the commit, its lines changed and its code lines. A file that doesn't parse is
    left out."""
    if s.project_id is None:
        return
    try:
        text = path.read_text(encoding="utf-8")
        meta, body = split_frontmatter(text)
        milestone = milestone_key(meta.get("milestone"))
        estimate = difficulty(meta, "difficulty")
        corrected = difficulty(meta, "difficulty_corrected")
    except Exception:
        return
    goal = parse_sections(body).get("Goal", "").strip()
    depends_on, files = meta.get("depends_on") or [], meta.get("files") or []
    added, removed = s.git.commit_code_lines(commit) if commit else (None, None)
    _record(
        s,
        metrics.upsert_ticket,
        s.project_id,
        path.stem,
        milestone_id=_milestone_row(s, milestone),
        title=goal.splitlines()[0] if goal else None,
        body=text,
        kind="lead" if meta.get("agent") == "lead" else "developer",
        depends_on=[str(d) for d in depends_on] if isinstance(depends_on, list) else None,
        files=[str(f) for f in files] if isinstance(files, list) else None,
        state=state or path.parent.name,
        difficulty=estimate,
        difficulty_corrected=corrected,
        merged_by=merged_by,
        commit=commit,
        lines_changed=s.git.commit_size(commit) if commit else None,
        code_added=added,
        code_removed=removed,
        largest_file=s.git.commit_largest_file(commit) if commit else None,
    )


def next_number(s: Session, ticket: str | None, group: str) -> int:
    """The next job number for a ticket (or the milestone, with None) in this session: the
    `attempt` of its row, and the number that keeps its log apart from an earlier one's."""
    number = s.job_numbers[(ticket, group)] = s.job_numbers.get((ticket, group), 0) + 1
    return number


# Why each project's job was just picked (`dispatch.picked_why`, F298 D4), until the first job the
# pick starts takes it. By repo, not on the session: a due review runs in a session of its own.
PICKED_WHY: dict[Path, Mapping[str, object]] = {}


def set_picked_why(repo: Path, why: Mapping[str, object] | None) -> None:
    """Keep ``why`` for the first job the pick starts; None forgets one no job took."""
    PICKED_WHY.pop(repo, None)
    if why is not None:
        PICKED_WHY[repo] = why


def _program_version(s: Session, agent: str) -> str | None:
    """The version of the program ``agent`` runs in (ADR 71 item 8)."""
    known = s.cfg.agents.get(agent)
    return tools.version(known.harness) if known is not None else None


def record_start(
    s: Session,
    ticket: str | None,
    milestone: str,
    role: str,
    agent: str,
    *,
    attempt: int = 1,
    log_path: str | None = None,
    context_limit: int | None = None,
    routing_reason: str | None = None,
) -> int | None:
    """Write a job as running (f1 D3), with why its agent was chosen, and beat the run's
    heartbeat. The page shows the job while it runs; the run's activity stays, for when it
    ends (f2-03). A job of the queued job running now (its role is the row's kind) is the
    row's job. The first job a pick starts keeps why it was picked (F298 D4). Returns the
    job's id."""
    if s.run_id is None or s.project_id is None:
        return None
    at = now().isoformat()
    # The planning room's general thread is about no milestone (f6-01)
    milestone_id = _milestone_row(s, milestone) if milestone else None
    ticket_id = _record(s, metrics.upsert_ticket, s.project_id, ticket) if ticket else None
    _record(s, metrics.update_run_heartbeat, s.run_id, at)
    job_id = _record(
        s,
        metrics.start_job,
        s.run_id,
        ticket_id=ticket_id,
        milestone_id=milestone_id,
        role=role,
        agent=agent,
        attempt=attempt,
        started=at,
        routing_reason=routing_reason,
        context_limit=context_limit,
        log_path=log_path,
        picked_why=PICKED_WHY.pop(s.repo, None),
        program_version=_program_version(s, agent),
    )
    row = s.running_row
    if job_id is not None and row is not None and row.kind == role and row.id and row.id > 0:
        _record(s, _set_started, row.id, job_id)
    return job_id


def live_update(s: Session, job_id: int | None, tokens: TokenTotals) -> None:
    """Every 30 s of an attempt: its tokens and steps so far, and the run's heartbeat."""
    if job_id is None or s.run_id is None:
        return
    _record(
        s,
        metrics.update_running_job,
        job_id,
        tokens_in=tokens.input,
        tokens_out=tokens.output + tokens.reasoning,
        steps=tokens.steps,
    )
    _record(s, metrics.update_run_heartbeat, s.run_id, now().isoformat())


def _total(tokens: TokenTotals) -> int:
    return tokens.input + tokens.output + tokens.reasoning


def attempt_progress(
    s: Session,
    agent: str,
    job_id: int | None,
    what: str,
    log: Path,
    ticker: Ticker,
    tokens: TokenTotals,
) -> None:
    """``live_update``, plus a console line every ``PROGRESS_EVERY`` seconds."""
    live_update(s, job_id, tokens)
    if (elapsed := ticker.due()) is None:
        return
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.is_file() else []
    streak = stream_facts(lines).edit_streak
    s.log(console.local_progress(agent, what, elapsed, _total(tokens), tokens.steps, streak))


def _tokens_in(run: JobResult) -> int:
    return run.usage.get("input_tokens", 0)


def _tokens_out(run: JobResult) -> int:
    return run.usage.get("output_tokens", 0) + run.usage.get("reasoning_tokens", 0)


def _attempt_end(s: Session, agent: str, what: str, run: JobResult, outcome: str) -> None:
    total = _tokens_in(run) + _tokens_out(run)
    s.log(console.local_end(agent, what, outcome, run.duration_s, total, run.num_turns))


def _finish_attempt(
    s: Session,
    job_id: int | None,
    run: JobResult,
    outcome: str,
    *,
    gates: list[dict[str, object]] | None = None,
    note: str | None = None,
    context_limit: int | None = None,
) -> None:
    _clear_in_flight(s)
    if job_id is None or s.run_id is None:
        return
    at = now().isoformat()
    _record(
        s,
        metrics.finish_job,
        job_id,
        ended=at,
        outcome=outcome,
        tokens_in=_tokens_in(run),
        tokens_out=_tokens_out(run),
        cost_usd=run.cost_usd,
        steps=run.num_turns,
        peak_context=run.peak_context,
        context_limit=context_limit,
        edit_streak=run.edit_streak,
        refused_commands=run.refused_commands,
        gates=gates,
        note=note,
        session_id=run.session_id,
        model=run.model or None,
    )
    tell_new_model(s, job_id)
    _record(s, metrics.update_run_heartbeat, s.run_id, at)


def local_agent(cfg: Config) -> str:
    """The local developer (D6's `local-<model>`): the first local agent the developer role
    lists, else its first."""
    ids = cfg.roles.get("developer", ())
    local = next((i for i in ids if is_local(cfg.agents[i])), None)
    return local or cfg.agent_for("developer").id


def candidates(s: Session, role: str) -> list[Agent]:
    """The agents `[roles]` lists for ``role``, in order."""
    s.cfg.agent_for(role)  # a role with no agent is a config error
    return [s.cfg.agents[agent_id] for agent_id in s.cfg.roles[role]]


def first_agent(s: Session, role: str) -> router.Route:
    return router.route(role, None, 1, candidates(s, role), {}, {}, {}, now())


def _at(value: str) -> datetime:
    return datetime.fromisoformat(value)


def project_pause(s: Session) -> str | None:
    """When the owner paused the session's project alone (F124 D1), else None: its turns run
    its planning and its requests, but no ticket, checkpoint or review."""
    found = _record(s, metrics.project_state, s.cfg.project_name)
    return None if found is None else metrics.paused_by_you(found[1])


def project_archived(s: Session) -> bool:
    """Whether the owner archived the session's project (F262 D1): held as its pause holds it."""
    found = _record(s, metrics.project_state, s.cfg.project_name)
    return found is not None and metrics.is_archived(found[1])


def lead_work_ready(s: Session) -> bool:
    """Lead work waits (ADR 16 item 2): a lead ticket whose dependencies are done, a queued
    last attempt (in the direction's place), escalation or checkpoint, or a checkpoint due."""
    if any(row.kind in (*SUPPORT, LAST_ATTEMPT) for row in open_rows(s)):
        return True
    if len(s.state.unchecked) >= s.cfg.checkpoint_every:
        return True
    protected = tuple(read_protected(s.repo))
    ready = load_dir(s.tasks_dir("ready"), s.cfg.default_max_diff)
    done = task_ids(s.tasks_dir("done"))
    paused = blocked_ids(ready, stopped_ids(s.repo / ".softfield" / "tasks"))
    return any(
        router.lead_only(t.agent, t.files, protected)
        and t.id not in paused
        and all(d in done for d in t.depends_on)
        for t in ready
    )


# Support jobs that park in the queue rather than sleep in it (ADR 16 item 4): their queue
# row waits (f8 D3). A ticket's own jobs park in state.json's `parked`, keyed by its id.
SUPPORT = ("checkpoint", "escalation")
LAST_ATTEMPT, ESCALATION, REVIEW = dispatch.LAST_ATTEMPT, dispatch.ESCALATION, dispatch.REVIEW
PLANNER, SETUP, REPORT = dispatch.PLANNER, dispatch.SETUP, dispatch.REPORT
# The queued jobs whose rows park: the support jobs a ticket's run queues, the owner's
# messages to the planner (f6-01) or to a project's setup (ADR 48 item 4), and the weekly
# report (F59 D6)
QUEUED = (*SUPPORT, LAST_ATTEMPT, PLANNER, SETUP, REPORT)
FIVE_HOUR_HELD = "five_hour"  # a parked entry's flag: held by the owner's 25%, not a limit


# --- the work queue (ADR 22 item 1, f8 D1 and D3) -------------------------------------------


def open_rows(s: Session) -> list[dispatch.Queued]:
    """The queued jobs not yet done, oldest first, then any the database couldn't take."""
    rows = []
    if s.project_id is not None:
        found = _record(s, metrics.open_jobs, s.project_id) or []
        rows = [dispatch.Queued.from_row(row) for row in found]
    return [*rows, *s.unqueued.values()]


def find_row(s: Session, kind: str, subject: str | None = None) -> dispatch.Queued | None:
    """The open row of ``kind`` about ``subject`` (any, with None)."""
    return next((q for q in open_rows(s) if q.kind == kind and subject in (None, q.subject)), None)


def _row_of(s: Session, kind: str, subject: str) -> dispatch.Queued | None:
    """A support job's open row: one checkpoint reviews every merge, whatever its subject."""
    return find_row(s, kind, None if kind == CHECKPOINT else subject)


def row_key(row: dispatch.Queued) -> str:
    """What keys a queued job's needs in ``State.queued``."""
    return job_key(row.kind, row.subject)


def _row_name(row: dispatch.Queued) -> str:
    return row.kind if row.kind == CHECKPOINT else f"{row.kind} of {row.subject}"


def _set_not_before(conn: sqlite3.Connection, row_id: int, not_before: str | None) -> None:
    conn.execute("UPDATE work_queue SET not_before = ? WHERE id = ?", (not_before, row_id))


def _set_reason(conn: sqlite3.Connection, row_id: int, reason: str) -> None:
    conn.execute("UPDATE work_queue SET reason = ? WHERE id = ?", (reason, row_id))


def _set_started(conn: sqlite3.Connection, row_id: int, job_id: int) -> None:
    """The row's job: its latest of the row's kind (a parked one's resume replaces it)."""
    conn.execute("UPDATE work_queue SET started_job = ? WHERE id = ?", (job_id, row_id))


def enqueue(s: Session, kind: str, subject: str, reason: str, /, **needs: Any) -> dispatch.Queued:
    """Queue a support job with its reason (ADR 22 item 1), and what it ``needs`` to start in
    ``State.queued``. The trigger decides when one is due; one already open (of the kind
    about the subject, or any checkpoint) is kept as it is."""
    if (found := _row_of(s, kind, subject)) is not None:
        return found
    at = now().isoformat()
    row_id = None
    if s.project_id is not None:
        row_id = _record(s, metrics.queue_job, s.project_id, kind, subject, reason, at)
    row = dispatch.Queued(kind, subject, reason, at, None, row_id)
    if row_id is None:  # the run goes on without the database: this session runs it still
        row = replace(row, id=min(s.unqueued, default=0) - 1)
        s.unqueued[row.id or 0] = row
    if needs:
        s.state.queued[row_key(row)] = dict(needs)
        save_state(s.state, s.state_path)
    return row


def _set_row(s: Session, row: dispatch.Queued, not_before: datetime | None) -> None:
    stamp = not_before.isoformat() if not_before else None
    if (row.id or 0) < 0:
        s.unqueued[row.id or 0] = replace(row, not_before=stamp)
    elif row.id is not None:
        _record(s, _set_not_before, row.id, stamp)


def park_row(
    s: Session, kind: str, subject: str, until: datetime, five_hour: bool = False, /, **needs: Any
) -> None:
    """Park a support job until ``until`` (f8 D3): its row waits, with what it needs to start
    again. ``five_hour``: only the owner's share of the 5-hour window holds it."""
    row = _row_of(s, kind, subject) or enqueue(s, kind, subject, PARKED_REASON)
    _set_row(s, row, until)
    entry = s.state.queued.setdefault(row_key(row), {})
    entry.update(needs)
    entry.pop(RETRY, None)
    entry.pop(FIVE_HOUR_HELD, None)
    if five_hour:
        entry[FIVE_HOUR_HELD] = True
    save_state(s.state, s.state_path)


def _unpark_row(s: Session, row: dispatch.Queued) -> None:
    """A parked row runs at once: a restart, or the owner's yes, may have freed Claude."""
    _set_row(s, row, None)
    s.state.queued.setdefault(row_key(row), {})[RETRY] = True
    save_state(s.state, s.state_path)


def _row_waits(s: Session, kind: str, subject: str) -> bool:
    """Whether a support job's row is parked until a time still ahead."""
    row = _row_of(s, kind, subject)
    return row is not None and row.not_before is not None and _at(row.not_before) > now()


def finish_row(s: Session, row: dispatch.Queued) -> None:
    """Mark a queued job done and drop what it kept."""
    if (row.id or 0) < 0:
        s.unqueued.pop(row.id or 0, None)
    elif row.id is not None:
        _record(s, metrics.finish_queued, row.id, now().isoformat())
    s.state.queued.pop(row_key(row), None)
    save_state(s.state, s.state_path)


def _merges(merged: Sequence[str]) -> str:
    names = [m.split()[0] for m in merged]
    return names[0] if len(names) < 2 else ", ".join(names[:-1]) + f" and {names[-1]}"


def checkpoint_reason(state: State) -> str:
    """A queued checkpoint's reason: the merges no checkpoint has reviewed yet."""
    return f"after {_merges(state.unchecked)} merged" if state.unchecked else ""


def _direction_reason(task_id: str, failures: Sequence[str]) -> str:
    return f"{task_id} failed: {', then '.join(failures) or 'its attempts'}"


def _queue_parked(s: Session, at: datetime) -> None:
    """At start (f8 D3): the support jobs an older state.json parked become queue rows, once;
    then every parked row is tried again at once, as a parked ticket is (2026-10-01). A
    direction's needs, kept before ADR 58, become its last attempt's."""
    old = f"{dispatch.OLD_DIRECTION}:"
    for key in [k for k in s.state.queued if k.startswith(old)]:
        s.state.queued.setdefault(job_key(LAST_ATTEMPT, key.removeprefix(old)), {}).update(
            s.state.queued.pop(key)
        )
    for key, entry in list(s.state.parked.items()):
        kind = dispatch.queue_kind(entry["kind"])
        if kind not in QUEUED:
            continue
        del s.state.parked[key]
        dropped = ("kind", "resets_at", "branch", "session_id", RETRY, FIVE_HOUR_HELD)
        needs = {k: v for k, v in entry.items() if k not in dropped}
        if kind == CHECKPOINT:
            subject = str(entry.get("milestone") or CHECKPOINT)
            reason = checkpoint_reason(s.state)
        elif kind == ESCALATION:
            subject = key.partition(":")[2]
            reason = f"{subject}: {entry.get('reason', 'escalated')}"
        else:
            subject = key
            reason = _direction_reason(key, entry.get("gate_failures") or [])
        enqueue(s, kind, subject, reason, **needs)
    save_state(s.state, s.state_path)
    for row in open_rows(s):
        if row.not_before is not None and _at(row.not_before) > at:
            _unpark_row(s, row)


def waiting_rows(s: Session, ready: Iterable[Task]) -> dict[str, str]:
    """Ready tickets that wait behind their own queued last attempt or escalation (ADR 22
    item 1), with why."""
    ids = {t.id for t in ready}
    return {
        row.subject: waits_for(row.kind)
        for row in open_rows(s)
        if row.kind in (LAST_ATTEMPT, ESCALATION) and row.subject in ids
    }


def waits_for(kind: str) -> str:
    """What a ticket behind its own queued row of ``kind`` waits for, in words."""
    return f"waits for its {kind.replace('-', ' ')}"


CHECKPOINT = router.CHECKPOINT
# The owner's two switches (ADR 22 item 4, f8 D4), one per window (ADR 16 item 3), in
# state.json: off (the default), past the window's line or mark lead tickets go after the
# developers'; on, they keep the board's order to the window's real limit (ADR 50 item 6). The
# console asks nothing.
WEEK = "week"
FIVE_HOUR = "five_hour"
SWITCHES = {
    WEEK: "Keep the board's order past the week's pace and mark",
    FIVE_HOUR: "Keep the board's order past the 5-hour mark",
}
USE_RESERVE_HOURS = 24  # on lasts this long, then turns itself off (owner, 2026-10-04)
SWITCH_POLL_S = 60.0  # how often a wait for the owner's 25% checks for the switch (f5 D2)
FIVE_HOUR_KIND = "five-hour"  # a lead ticket parked for the owner's 25%, and its owner item
RESERVE_KIND = "reserve"  # an older run's park at the week's reserve; a run's start answers them
RETRY = "retry"  # a parked entry's flag: a restart tries it again before its reset
CLAUDE = "claude"


def _switch_ends(state: State, switch: str) -> datetime | None:
    since = state.switches.get(switch)
    return None if since is None else _at(since) + timedelta(hours=USE_RESERVE_HOURS)


def switch_on(state: State, switch: str, at: datetime) -> bool:
    """Whether ``switch`` is on at ``at``: turned on less than 24 hours before."""
    ends = _switch_ends(state, switch)
    return ends is not None and at < ends


def set_switch(state: State, switch: str, on: bool, at: datetime) -> str:
    """Turn ``switch`` on for 24 hours from ``at`` (again, if it was on), or off; in words."""
    if not on:
        state.switches.pop(switch, None)
        return f"“{SWITCHES[switch]}” is off"
    state.switches[switch] = at.isoformat()
    ends = (at + timedelta(hours=USE_RESERVE_HOURS)).astimezone()
    return f"“{SWITCHES[switch]}” is on until {ends:%a %H:%M}"


def lapse_switches(state: State, at: datetime) -> list[str]:
    """The switches whose 24 hours are over, turned off: the runner asks again for each."""
    lapsed = [s for s in SWITCHES if s in state.switches and not switch_on(state, s, at)]
    for switch in lapsed:
        del state.switches[switch]
    return lapsed


def switch_command(switch: str) -> str:
    """The console command that turns ``switch`` on (`runner reserve`)."""
    return f"softfield reserve {switch.replace('_', '-')} on"


def _resets(entry: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(str(entry["resets_at"]))


def _due(entry: dict[str, Any], at: datetime) -> bool:
    """Whether a parked job may run: its reset has passed, or a restart tries it at once."""
    return bool(entry.get(RETRY)) or _resets(entry) <= at


PARKED_REASON = "parked for a Claude limit"


def _has_branch(git: Git, branch: str) -> bool:
    return bool(git.run("branch", "--list", branch).strip())


def _catch_up(s: Session, branch: str) -> bool:
    """Check out ``branch`` with main merged in, so it holds the latest tickets and code (a
    direction's repair, a requeue, other merges). False, back on main, if they clash."""
    s.git.checkout(branch)
    main = s.git.main
    message = with_trailers(f"runner: merge {main} into {branch}", agent=RUNNER_AGENT)
    try:
        s.git.run(
            *s.git.identity(), *("merge", "-q", "--no-verify", "--no-edit", "-m", message, main)
        )
    except GitError:
        s.git.run("merge", "--abort", check=False)
        s.git.checkout(s.git.main)
        return False
    return True


def _record_refusal(
    s: Session, agent: str, run: JobResult, what: str = "a developer attempt"
) -> None:
    """A cloud agent's refusal, for the allowance (ADR 15 item 2): its reset if it said."""
    if (limit := run.refusal) is None:
        return
    _record(
        s,
        metrics.add_usage_event,
        agent,
        now().isoformat(),
        "refusal",
        window=limit.window,
        resets_at=limit.resets_at.isoformat() if limit.resets_at else None,
    )
    sure = "a limit" if limit.certain else "an error that may be a limit"
    s.report.notes.append(f"{agent} refused {what} ({sure}): {run.text[:200]}")


def _main_head(s: Session) -> str | None:
    try:
        return s.git.run("rev-parse", s.git.main).strip()
    except GitError, OSError:
        return None
