"""The scheduler (docs/workflow.md): which job runs next, the queue's turns, the idle line, the
session's rounds and the dry run. Each job kind runs in its own ``runner/<kind>_job.py``."""

import hashlib
import shutil
import sqlite3
import statistics
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Any

import yaml

from runner import (
    allowance,
    config,
    dispatch,
    metrics,
    notify,
    order,
    push,
    router,
    session,
    setup,
    stacks,
    waits,
)
from runner.claude_job import LOGIN_HELD, LOGIN_KIND
from runner.claude_update import KIND as CLAUDE_UPDATE_KIND
from runner.claude_update import check_update
from runner.config import Config, read_protected
from runner.developer_job import (
    MAIN_RED_KIND,
    _held_by_red_main,
    _look_at_main,
    _save_thinking,
    look_for_mender,
    run_task,
    waits_for_main,
)
from runner.gitops import (
    Git,
    GitError,
)
from runner.lead_job import handle_escalation
from runner.local_model import is_local
from runner.planner_job import (
    JOINED,
    report_due,
    run_planner,
    run_report,
    run_setup,
    setting_up,
    ticket_minutes,
)
from runner.procs import Skipped, run_bounded
from runner.report import SessionReport, TaskRecord
from runner.review_job import (
    PRE_REVIEW,
    STAND_IN,
    _pre_review_turn,
    checked_cards,
    checkpoint,
    drop_for_due_reviews,
    in_lane,
    note_merge,
    pre_review_pick,
    review_reason,
    under_review,
)
from runner.self_update import check_newer
from runner.session import (
    CHECKPOINT,
    CLAUDE,
    ESCALATION,
    FIVE_HOUR,
    FIVE_HOUR_KIND,
    LAST_ATTEMPT,
    LIVE,
    PARKED_REASON,
    PICKING,
    PLANNER,
    QUEUED,
    REPORT,
    RESERVE_KIND,
    RETRY,
    REVIEW,
    RUNNER_AGENT,
    SETUP,
    SWITCHES,
    WEEK,
    RunnerError,
    Session,
    _due,
    _has_branch,
    _metrics_failed,
    _record,
    _rel,
    _resets,
    _row_waits,
    check_backup,
    close_session,
    doing,
    enqueue,
    finish_row,
    local_clock,
    open_rows,
    open_session,
    project_archived,
    project_pause,
    put_away_skipped,
    row_key,
    settle_skip,
    switch_on,
    sync_cards,
    sync_tickets,
    waiting_rows,
    waits_for,
)
from runner.state import State, load_state, save_state
from runner.tasks import (
    BUGS,
    LATER,
    Task,
    TaskError,
    blocked_ids,
    early_for,
    find_ticket,
    held_ids,
    load_dir,
    milestone_file,
    parse_task,
    pick_next,
    preflight,
    pulls,
    run_order,
    short_key,
    stopped_ids,
    task_ids,
    task_place,
)
from runner.waits import (
    AT_THE_LIMIT,
    FULL,
    LEAD_COST,
    _claude_windows_from,
    _five_hour_switched_on,
    _pick_windows,
    _wait_for_reset,
    _week_switched_on,
    check_login,
    park_review,
)

PUSH_KIND = "push"  # a push that needs the owner (ADR 42); its subject is the project's remote


def _push_item(s: Session, remote: str, text: str | None) -> None:
    """The push's desk item (ADR 42 item 7): open with ``text``, resolved without."""
    conn = metrics.open_db(s.cfg.metrics_db)
    try:
        project_id = metrics.find_project(conn, s.cfg.project_name)
        if project_id is None:
            return
        if text is not None:
            metrics.upsert_owner_item(
                conn, project_id, PUSH_KIND, remote, text=text, created=session.now().isoformat()
            )
            return
        for row in metrics.open_owner_items(conn, project_id):
            if row["kind"] == PUSH_KIND and row["subject"] == remote:
                metrics.resolve_owner_item(conn, row["id"], session.now().isoformat())
    finally:
        conn.close()


CANT_START_PATHS = 10  # the most paths a `cant_start` item names


def _why_cant_start(cfg: Config) -> str | None:
    """Why `open_session` refuses the project, in the owner's words; None for another reason."""
    git = Git(cfg.repo)
    branch = git.current_branch()
    if branch != git.main:
        why = f"it isn't on its main branch ({branch})"
    elif paths := git.uncommitted():
        named = ", ".join(paths[:CANT_START_PATHS])
        if (more := len(paths) - CANT_START_PATHS) > 0:
            named = f"{named} and {more} more"
        why = f"these changes aren't committed: {named}"
    else:
        return None
    return f"The runner can't start {cfg.project_name}: {why}. It tries again every round."


def _cant_start_item(cfg: Config, *, opened: bool) -> None:
    """The desk item of a project the runner can't open (F236 D7): open while it is refused,
    resolved once a session ``opened``. A failure is a console line and never stops the run."""
    try:
        text = None if opened else _why_cant_start(cfg)
        if not opened and text is None:
            return
        conn = metrics.open_db(cfg.metrics_db)
        try:
            project_id = metrics.find_project(conn, cfg.project_name)
            if project_id is None:
                return
            at = session.now().isoformat()
            if text is not None:
                metrics.upsert_owner_item(
                    conn, project_id, metrics.CANT_START, cfg.project_name, text=text, created=at
                )
                return
            for row in metrics.open_owner_items(conn, project_id):
                if row["kind"] == metrics.CANT_START:
                    metrics.resolve_owner_item(conn, row["id"], at)
        finally:
            conn.close()
    except Exception as exc:
        stamp = f"{local_clock():%H:%M:%S}"
        line = f"{cfg.project_name}: its desk item wasn't stored ({type(exc).__name__}: {exc})"
        print(f"[{stamp}] [{RUNNER_AGENT}] {line}", flush=True)


def check_push(s: Session) -> None:
    """What the owner signed off goes to the project's remote (ADR 42), at each pick and without
    asking it when no tag has changed. Never stops the work: a failure tries again."""
    remote = push.remote_of(s.repo)
    if remote is None:
        return
    try:
        tags = push.done_tags(s.repo)
        memory = push.read_memory(s.repo)
        if tags == memory.settled and not memory.failing_since:
            return
        address = config.machine_ntfy()
        with doing(s, "pushing to GitHub"):
            outcome = push.push_signed_off(
                s.repo, remote, address.rsplit("/", 1)[-1] if address else None
            )
        for tag in outcome.pushed:
            s.log(f"[{RUNNER_AGENT}] pushed {tag} to {remote}")
        if outcome.held:
            s.log(f"[{RUNNER_AGENT}] {outcome.held}")
            push.write_memory(s.repo, push.Memory(memory.settled, session.now().isoformat()))
            _push_item(s, remote, outcome.held)
        elif outcome.failed:
            since = memory.failing_since or session.now().isoformat()
            s.log(f"[{RUNNER_AGENT}] the push to {remote} failed, and a later pick tries again")
            push.write_memory(s.repo, push.Memory(memory.settled, since))
            if push.keeps_failing(since, session.now()):
                _push_item(s, remote, f"The push to {remote} keeps failing: {outcome.failed}")
        else:
            push.write_memory(s.repo, push.Memory(tags))
            _push_item(s, remote, None)
    except Exception as exc:  # a push never stops the work
        s.log(f"[{RUNNER_AGENT}] the push check failed ({type(exc).__name__}: {exc})")


# --- parking and the reserve (ADR 15 items 4, 5 and 10) --------------------------------


HOLD_POLL_S = 5.0  # how often the hold for the owner applies their requests (f6-22)


def _starred(s: Session) -> frozenset[str]:
    """The project's starred threads (F333 D2); none when they can't be read."""
    if s.project_id is None:
        return frozenset()
    return _record(s, metrics.starred_threads, s.project_id) or frozenset()


def paused_by_you_since(since: str) -> str:
    """A project's own pause in the run's words (F124 D4)."""
    return f"{dispatch.PAUSED} since {datetime.fromisoformat(since).astimezone():%H:%M}"


def run_queued(
    s: Session, row: dispatch.Queued, *, escalate: bool, last_resort: bool = False
) -> None:
    """Run a queued support job (ADR 22). Its row is done when the job ends, unless it parked
    again (its row then waits for the reset); one whose subject is gone is done at once. A last
    attempt run as the ``last_resort`` doesn't wait for Claude (ADR 58 item 4)."""
    needs = dict(s.state.queued.get(row_key(row), {}))
    before, s.running_row = s.running_row, row
    try:
        if row.kind == CHECKPOINT:
            if s.state.unchecked:  # a re-check queued before ADR 53 is done with no job
                out = s.repo / needs["out"] if needs.get("out") else None
                checkpoint(s, str(needs.get("milestone") or row.subject), out)
        elif row.kind == ESCALATION:
            escalated = s.tasks_dir("escalated") / f"{row.subject}.md"
            if escalated.is_file():
                task = parse_task(escalated, s.cfg.default_max_diff)
                logs = s.repo / needs["logs"] if needs.get("logs") else s.run_dir / task.id
                with doing(s, f"escalation of {task.id}"):
                    handle_escalation(s, task, logs, str(needs.get("reason") or row.reason))
        elif row.kind == LAST_ATTEMPT:
            path = s.tasks_dir("ready") / f"{row.subject}.md"
            if path.is_file() and needs.get("logs"):
                task = parse_task(path, s.cfg.default_max_diff)
                try:
                    with doing(s, task.id):
                        rec = run_task(s, task, directing=needs, last_resort=last_resort)
                except Skipped:  # F381 D3: its row, done as its turn came, is back in the line
                    enqueue(s, LAST_ATTEMPT, row.subject, row.reason, **needs)
                    raise
                after_ticket(s, task, rec, escalate=escalate)
        elif row.kind == PLANNER:
            with doing(s, f"answering {row.reason}"):
                run_planner(s, row)
        elif row.kind == SETUP:
            with doing(s, f"setting {s.cfg.project_name} up: {row.reason}"):
                run_setup(s, row)
        elif row.kind == REPORT:
            with doing(s, f"writing {row.reason}"):
                run_report(s, row)
    finally:
        s.running_row = before
    if not _row_waits(s, row.kind, row.subject):
        finish_row(s, row)


def skippable[T](s: Session, work: Callable[[], T]) -> T | None:
    """``work``, a job the owner's skip may stop (F381 D2). Stopped, it is put away inside the
    run (`put_away_skipped`): None comes back, and the run goes on to its next pick, which
    passes it over once (D4)."""
    settle_skip(s, skippable=True)
    try:
        return work()
    except Skipped:
        put_away_skipped(s)
        return None
    finally:
        settle_skip(s)


def _run_ticket(s: Session, task: Task) -> TaskRecord:
    with doing(s, task.id):
        return run_task(s, task)


def after_ticket(s: Session, task: Task, rec: TaskRecord, *, escalate: bool) -> None:
    """What a ticket's run triggers: its report line, a checkpoint due, an escalation."""
    if rec.result != "parked":  # a parked ticket is reported when it runs
        s.report.tasks.append(rec)
    note_merge(s, task, rec)
    if rec.result in ("escalated", "blocked", "preflight") and escalate:
        logs = rec.logs or s.run_dir / task.id
        _save_thinking(rec, logs, s.repo)
        reason = rec.note or rec.result
        needs = {"milestone": task.milestone, "logs": _rel(s, logs), "reason": reason}
        enqueue(s, ESCALATION, task.id, f"{task.id}: {reason}", **needs)


def choose_ticket(
    ready: list[Task],
    done: set[str],
    waiting: Collection[str],
    *,
    cards: Mapping[str, int],
    regate: Collection[str],
    parked: Mapping[str, dict[str, Any]],
    windows: dispatch.Windows,
    lane: Collection[str],
    protected: Collection[str],
    at: datetime,
    reviewing: Collection[str] = (),
    fill_gap: bool = True,
) -> Task | None:
    """The next ticket, for the runner (`_next_task`) and the dry run (`dry_run_plan`) alike (ADR
    44 item 9); ``waiting`` holds what a pause or a hold keeps from running. Without
    ``fill_gap`` a lead ticket that would only fill the gap is not taken (ADR 50 item 2):
    `project_round` asks every project that way first, so no project's lead ticket goes
    before another's developer ticket.

    A ticket waiting only for its gates (``regate``) goes first, whatever Claude's state: its
    gates run before main moves on and its work is thrown away. Then the fast lane's (``lane``,
    ADR 35 item 2): a lane card's tickets and what they wait for, one that can't run passed over.
    Then parked tickets whose reset has passed: work already begun goes on, whatever the pace
    (ADR 44 item 7). Then the fix tickets of a card between two review rounds (``reviewing``,
    `under_review`, F191 D7), held as any ticket is. While Claude is limited, only work that
    needs no Claude: developer tickets,
    which local takes. Over the week's pace line or past a mark, developer tickets go before
    lead ones, and the first lead ticket fills the gap when nothing else can start (ADR 50 item
    2); only Claude's real limit stops it (`_held_at_the_limit`). Each by place (f5 D6), a ticket
    waited for in its first waiter's place, read from the whole ready list (F173 D6)."""
    pulled = pulls(ready, cards)

    def first(tasks: list[Task]) -> Task | None:
        return pick_next(tasks, done, set(waiting), dict(cards), pulled)

    def lead(task: Task) -> bool:
        return router.lead_only(task.agent, task.files, protected)

    # no Claude needed (bug-04)
    if (task := first([t for t in ready if t.id in regate])) is not None:
        return task
    held = {t.id for t in ready if t.id in parked and parked[t.id]["kind"] != RESERVE_KIND}
    due = [t for t in ready if t.id in held and _due(parked[t.id], at)]
    began = due
    limited = windows.limited_until is not None and windows.limited_until > at
    free = [t for t in ready if t.id not in held and not (limited and lead(t))]
    held_in_lane = allowance.lead_hold(
        CLAUDE, windows.claude, LEAD_COST, at, reserves=dispatch.LANE_RESERVES
    )
    in_lane = [
        t
        for t in began + free
        if t.id in lane and (t in began or not lead(t) or held_in_lane is None)
    ]
    if (task := first(in_lane)) is not None:
        return task
    passed_over = waits._passed_over(windows, at) is not None
    if (task := first(began)) is not None:
        return task
    fixes = [
        t
        for t in free
        if t.milestone != BUGS
        and short_key(t.milestone) in reviewing
        and not (passed_over and lead(t))
    ]
    if (fix := first(fixes)) is not None and (
        not lead(fix)
        or (
            allowance.lead_hold(CLAUDE, windows.claude, LEAD_COST, at, reserves=windows.reserves)
            is None
            and waits._held_at_the_limit(windows, at) is None
        )
    ):
        return fix
    developers = [t for t in free if not lead(t)]
    task = first(developers if passed_over else free)
    if task is None and passed_over and fill_gap:
        task = first(free)  # nothing else can start: the first lead ticket fills the gap (ADR 50)
    if task is None or not lead(task):
        return task
    if waits._held_at_the_limit(windows, at) is not None:
        return first(developers)  # only Claude's real limit stops lead work
    # Past the 5-hour mark developer tickets go first, and a lead one fills the gap
    if (
        allowance.lead_hold(CLAUDE, windows.claude, LEAD_COST, at, reserves=windows.reserves)
        is None
    ):
        return task
    return first(developers) or (task if fill_gap else None)


def _next_task(
    s: Session, ready: list[Task], done: set[str], paused: set[str], *, fill_gap: bool = True
) -> Task | None:
    """`choose_ticket` from the session."""
    at = session.now()
    windows = waits._windows_now(s, at)
    lane = reserve_cards(s.repo, ready)
    held = held_developers(s.cfg, s.state, ready, windows, lane, at)
    return choose_ticket(
        ready,
        done,
        paused | held.keys(),
        cards=_cards(s.repo, ready),
        regate=s.state.regate,
        parked=s.state.parked,
        windows=windows,
        lane=lane,
        protected=tuple(read_protected(s.repo)),
        at=at,
        reviewing=under_review(s.state),
        fill_gap=fill_gap,
    )


def held_developers(
    cfg: Config,
    state: State,
    ready: Iterable[Task],
    windows: dispatch.Windows,
    lane: Collection[str],
    at: datetime,
) -> dict[str, str]:
    """The developer tickets that wait for Claude, each with why, on a machine where only Claude
    develops (F204); none on any other. Claude's real limit holds them all; past the owner's
    reserve, those out of the fast lane (``lane``, ADR 35 item 4), unless the window's switch is
    on. The pace line holds none (ADR 50). A ticket parked by a refusal says its own reset, and
    one waiting for its gates needs no Claude."""
    if not waits.only_claude_develops(cfg):
        return {}
    ends = _limit_ends(windows, at)
    if ends is not None:
        limit = "waits for Claude" + (f" until {_local(max(ends))}" if ends else "")
        kept: str | None = limit
    else:
        limit, kept = None, _past_the_reserve(windows)
    if kept is None:
        return {}
    protected = tuple(read_protected(cfg.repo))
    held = {}
    for task in ready:
        why = limit if task.id in lane else kept
        if (
            why is not None
            and task.id not in state.parked
            and task.id not in state.regate
            and not router.lead_only(task.agent, task.files, protected)
        ):
            held[task.id] = why
    return held


def _past_the_reserve(windows: dispatch.Windows) -> str | None:
    """`dispatch.KEPT` with the window past the share the owner lets the factory use, and when it
    resets: the last to, with both."""
    past = [
        w
        for w in windows.claude
        if w.capacity
        and w.reserve
        and w.name not in windows.reserves
        and w.used > w.capacity * (1 - w.reserve) + allowance.EPS
    ]
    known = [(w.resets_at, w) for w in past if w.resets_at is not None]
    if not known:
        return None
    end, window = max(known, key=lambda pair: pair[0])
    label = allowance.LABELS.get(window.name, window.name)
    return f"{dispatch.KEPT} (its {label} over {1 - window.reserve:.0%}) until {_local(end)}"


def _local(at: datetime) -> str:
    return f"{at.astimezone():%a %H:%M}"


PAUSED_WORDS = "nothing runs until you resume; what you send waits for it"  # ADR 54 item 4
FOLDER_CHANGED = "the folder has changes that aren't committed: commit or undo them, then resume"


def _hold_for_the_owner(s: Session) -> bool:
    """While the owner pauses the factory (ADR 22 item 5, ADR 54), the pick takes nothing: the
    run neither ends nor sleeps to a reset, but holds, "paused by you", taking only their resume
    (and the switches) every ``HOLD_POLL_S`` seconds; what else they send waits for the resume
    (`apply_owner_requests`), so the folder is theirs. The hold ends at the resume, once the
    folder is a clean main (item 6, `resume_waits`), and says meanwhile why it still holds.
    It is no limit's `wait`: the pause's own usage event (`runner.requests`) counts it as
    stopped for the owner. False, and no hold, when the run has no project row to read a
    resume from: it ends instead."""
    since = datetime.fromisoformat(str(s.state.owner_pause)).astimezone()
    paused = f"Paused by you since {since:%H:%M}"
    if s.project_id is None:
        s.report.notes.append(f"{paused}: `softfield resume`, then run again.")
        return False
    s.log(f"[{RUNNER_AGENT}] {paused}: {PAUSED_WORDS}.")
    with doing(s, dispatch.PAUSED):
        while s.state.owner_pause is not None:
            time.sleep(HOLD_POLL_S)
            apply_owner_requests(s)
            check_backup(s)
            _say_why_it_holds(s)
            held = s.state.owner_pause is not None and s.repo not in _HOLDS_FOR
            if held and s.activity != dispatch.PAUSED:  # the folder was tidied, not resumed yet
                session.set_activity(s, dispatch.PAUSED)
    if s.state.owner_pause is None:
        s.log(f"[{RUNNER_AGENT}] Resumed by you.")
    return True


_HOLDS_FOR: dict[Path, str] = {}  # why each project's run last said its resume waits


def _say_why_it_holds(s: Session) -> None:
    """The run's activity while the owner's resume waits for the folder (ADR 54 item 6), said
    once in the console however many polls or rounds it lasts."""
    why = resume_waits(s) if s.state.owner_pause is not None else None
    if why is None:
        _HOLDS_FOR.pop(s.repo, None)
        return
    if _HOLDS_FOR.get(s.repo) != why:
        _HOLDS_FOR[s.repo] = why
        s.log(f"[{RUNNER_AGENT}] Resumed by you, but {why}.")
    if s.activity != IDLE + why:
        session.set_activity(s, IDLE + why)


def folder_not_ready(s: Session) -> str | None:
    """Why the session's folder can't take the run back after a pause (ADR 54 item 6): off
    main, or with changes that aren't committed; None when it is a clean main, or the session
    has no folder (a test's stand-in)."""
    git = getattr(s, "git", None)
    if git is None:
        return None
    try:
        branch = git.current_branch()
        if branch != git.main:
            return f"the folder is on {branch}, not {git.main}: go back to {git.main}, then resume"
        return None if git.is_clean() else FOLDER_CHANGED
    except GitError as exc:
        return f"the folder can't be read ({exc}): fix it, then resume"


def resume_waits(s: Session) -> str | None:
    """Why the run still holds though the owner resumed (ADR 54 item 6): the factory's pause
    has ended but this project's folder isn't a clean main yet (`folder_not_ready`). None
    otherwise."""
    db, since = getattr(s, "db", None), s.state.owner_pause
    if db is None or since is None:
        return None
    try:
        if metrics.open_pause(db) is not None or not metrics.pause_ended(db, since):
            return None
    except Exception as exc:
        _metrics_failed(s, exc)
        return None
    return folder_not_ready(s)


IDLE = "Idle: "
# An open owner item's kind, in the idle line's words; the two switches' items are left out:
# the tickets parked for them are named already.
OWNER_WAITS = {
    "adr": "decision",
    "escalated": "escalated ticket",
    "blocked": "blocked ticket",
    "review-stop": "review",
    "signoff": "sign-off",
    "planning": "planning reply",
    MAIN_RED_KIND: "failing check on main",
    LOGIN_KIND: "expired Claude login",
    CLAUDE_UPDATE_KIND: "failing Claude Code update",
}


def _counted(count: int, what: str) -> str:
    return f"{count} {what}" if count == 1 else f"{count} {what}s"


def _tickets_wait(count: int, what: str, kind: str = "ticket") -> str:
    return f"{_counted(count, kind)} {'waits' if count == 1 else 'wait'} {what}"


def _lead_tickets_passed_over(
    s: Session, ready: list[Task], paused: set[str], held: Mapping[str, str], at: datetime
) -> str | None:
    """The lead tickets only Claude's real limit holds (ADR 50 item 3, F264 D3) and until when: a
    full window's reset, or a window's rest. None when there are none."""
    windows = waits._windows_now(s, at)
    if waits._held_at_the_limit(windows, at) is None:
        return None
    skipped = {*paused, *held, *waits_for_main(s, ready), *reserve_cards(s.repo, ready)}
    done = task_ids(s.tasks_dir("done"))
    protected = tuple(read_protected(s.repo))
    count = sum(
        router.lead_only(t.agent, t.files, protected)
        and t.id not in skipped
        and t.id not in s.state.parked
        and all(dep in done for dep in t.depends_on)
        for t in ready
    )
    if not count:
        return None
    holding = [
        w
        for w in windows.claude
        if allowance.lead_hold(CLAUDE, [w], FULL, at, reserves=AT_THE_LIMIT)
    ]
    ends = [(allowance.lead_goes_at(w, FULL, at), w) for w in holding]
    known = [(e, w) for e, w in ends if e is not None]
    if not known:
        return _tickets_wait(count, "for Claude", "lead ticket")
    end, last = max(known, key=lambda pair: pair[0])
    until = end.astimezone()
    if any(allowance.resting(w, at) for w in holding):
        return _tickets_wait(count, f"for Claude until {until:%a %H:%M}", "lead ticket")
    label = allowance.LABELS.get(last.name, last.name)
    return _tickets_wait(
        count, f"for Claude's {label} · until about {until:%a %H:%M}", "lead ticket"
    )


def _developer_tickets_held(
    s: Session, ready: list[Task], paused: set[str], held: Mapping[str, str], at: datetime
) -> list[str]:
    """The developer tickets only Claude holds (`held_developers`), one cause for each why."""
    lane = reserve_cards(s.repo, ready)
    waiting = held_developers(s.cfg, s.state, ready, waits._windows_now(s, at), lane, at)
    skipped = {*paused, *held, *waits_for_main(s, ready), *waiting_rows(s, ready)}
    done = task_ids(s.tasks_dir("done"))
    whys = Counter(
        waiting[t.id].removeprefix("waits ")
        for t in ready
        if t.id in waiting and t.id not in skipped and all(dep in done for dep in t.depends_on)
    )
    return [_tickets_wait(count, why, "developer ticket") for why, count in whys.items()]


def _idle_line(s: Session, ready: list[Task], paused: set[str], held: Mapping[str, str]) -> str:
    """Why the run has nothing to run (F101 D2), each cause once, from what the pick knows:
    the tickets parked for Claude with the earliest reset, the lead tickets Claude's windows pass
    over, the developers' where only Claude develops, those behind a blocked or escalated one or
    a sign-off, and the open owner items by kind."""
    at = session.now()
    causes = []
    parked = [s.state.parked[t.id] for t in ready if t.id in s.state.parked]
    parked = [entry for entry in parked if not _due(entry, at)]
    if parked:
        resets = min(_resets(entry) for entry in parked).astimezone()
        if all(entry.get(LOGIN_HELD) for entry in parked):
            what = "for Claude's login"
        else:
            what = f"for Claude until {resets:%a %H:%M}"
        causes.append(_tickets_wait(len(parked), what))
    if passed_over := _lead_tickets_passed_over(s, ready, paused, held, at):
        causes.append(passed_over)
    causes += _developer_tickets_held(s, ready, paused, held, at)
    if paused:
        causes.append(_tickets_wait(len(paused), "behind a blocked or escalated one"))
    if held:
        causes.append(_tickets_wait(len(held), "for a sign-off"))
    if red := waits_for_main(s, ready):
        causes.append(_tickets_wait(len(red), f"for {s.git.main} to pass its checks"))
    items = [] if s.project_id is None else _record(s, metrics.open_owner_items, s.project_id)
    kinds = Counter(row["kind"] for row in items or [])
    asked = [
        _counted(count, OWNER_WAITS.get(kind, kind))
        for kind, count in kinds.items()
        if kind not in (RESERVE_KIND, FIVE_HOUR_KIND)
    ]
    if asked:
        causes.append("waiting for you: " + ", ".join(asked))
    if not ready:
        causes.insert(0, "nothing is ready")
    return IDLE + (" · ".join(causes) or "nothing can run yet")


def _idle_wait() -> None:
    """One poll of the idle hold. The owner's Ctrl-C ends it."""
    time.sleep(HOLD_POLL_S)


def _idle_holds(s: Session) -> bool:
    """With nothing to run, the standing `runner run` holds instead of ending (F101 D1): one
    ``HOLD_POLL_S`` here, then the queue's next turn applies the owner's requests, checks the
    backup, reads Claude's windows and picks again. The hold starts no job itself. False to
    end the session: the owner's Ctrl-C, or the first idle poll of a new day when the session
    has work to report (D3: ``report.idle``, and the command starts the next session)."""
    new_day = local_clock().date() != s.report.started.astimezone().date()
    if new_day and (s.report.tasks or s.report.claude_runs):
        s.report.idle = True
        return False
    try:
        _idle_wait()
    except KeyboardInterrupt:
        s.log(f"[{RUNNER_AGENT}] Ended by you.")
        return False
    return True


# --- the session ------------------------------------------------------------------


def _runner_code(repo: Path) -> str:
    """A fingerprint of the runner's source, to notice an escalation changing it: the repo's
    own runner/ (Softfield's, when it works on itself) and the code this process runs from."""
    digest = hashlib.sha256()
    for path in sorted({*(repo / "runner").rglob("*.py"), *(config.HOME / "runner").rglob("*.py")}):
        digest.update(path.as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


_CODE_AT_START: dict[Path, str] = {}  # the runner's code as this process first saw it, by repo


def code_at_start(repo: Path) -> str:
    """The fingerprint this process runs on, taken the first time ``repo``'s turn comes: not at
    each turn, or `run_projects` calling `work_queue` again after ``live`` moved would compare
    the new code with itself and never restart (2026-10-14: it ran an hour on old code)."""
    return _CODE_AT_START.setdefault(repo, _runner_code(repo))


def _new_code(s: Session, code: str) -> bool:
    """Whether the runner must restart: ``live`` followed a merge into Softfield's main (only
    when ``s`` is Softfield's session: `update_live`), or Claude changed this repo's runner/.
    m4-07: Python keeps the old modules, so new code only runs in a new process; stop rather
    than run the next job stale. Called when a job ends, so the factory updates at the end
    of its own work, and before each pick, for a commit made outside the run."""
    update_live(s.repo)
    _follow_main(s.repo)
    if _runner_code(s.repo) == code:
        return False
    s.report.notes.append(RESTART_NOTE)
    session.set_activity(s, "restarting after a runner change")
    return True


def update_live(repo: Path) -> bool:
    """ADR 30 item 5: Softfield runs from ``live``, a checkout of its main of its own. When
    ``repo`` is Softfield and its main has moved, ``live`` follows (detached, as main stays
    checked out in ``repo``); the runner then restarts on the new code, and the dashboard
    reloads. Whether it moved. Never from a branch: only main's merged, checked commits."""
    home = config.HOME
    if home == repo.resolve():
        return False  # run from the work tree itself (`uv run softfield`, tests)
    try:
        here, there = Git(home), Git(repo)
        common = ("rev-parse", "--path-format=absolute", "--git-common-dir")
        if here.run(*common).strip() != there.run(*common).strip():
            return False  # another project
        main = there.run("rev-parse", there.main).strip()
        if here.head() == main:
            return False
        changed = here.run("diff", "--name-only", "HEAD", main).split()
        here.run("checkout", "-q", "--detach", main)
    except (GitError, OSError):
        return False
    if {"pyproject.toml", "uv.lock"} & set(changed):
        _reinstall(home)  # the new code's dependencies, before the restart imports it
    return True


def _follow_main(repo: Path) -> None:
    """ADR 46 item 3: the session's project's running app follows its main. Never raises."""
    try:
        stack = stacks.stack_for(repo)
        if stack is not None:
            stacks.follow_main(stack)
    except Exception as exc:
        stamp = f"{local_clock():%H:%M:%S}"
        print(f"[{stamp}] [{RUNNER_AGENT}] following main failed for {repo.name}: {exc}")


def softfield_repo() -> Path | None:
    """The Softfield work tree ``live`` is a checkout of (its main work tree), or None when
    this code runs from somewhere else."""
    # an installed package's folder may sit inside someone's own repo: only a checkout's own
    if not (config.HOME / ".git").exists():
        return None
    try:
        common = Git(config.HOME).run("rev-parse", "--path-format=absolute", "--git-common-dir")
    except (GitError, OSError):
        return None
    repo = Path(common.strip()).parent
    return None if repo.resolve() == config.HOME.resolve() else repo


def _reinstall(home: Path) -> None:
    """`uv tool install` of ``live`` again, for a merge that changed its dependencies, on the
    versions in its ``uv.lock`` and the Python they were locked for; then the dashboard's restart
    (F429). Best effort: a failure is one line on the console, and the runner's restart tries the
    new code anyway."""
    what = "softfield's reinstall"
    try:
        # said outright: left to itself, uv put the tool on 3.14 and the tests run on 3.13
        python = (home / ".python-version").read_text(encoding="utf-8").strip()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            pins = str(Path(folder) / "constraints.txt")  # outside ``live``: nothing written there
            export = ["uv", "export", "--frozen", "--no-dev", "--no-emit-project", "--no-hashes"]
            install = ["uv", "tool", "install", "-e", str(home), "--reinstall"]
            # an export that failed installs nothing: the old environment stays whole (D1)
            installed = _step(what, [*export, "-o", pins], home, 600) and _step(
                what, [*install, "--python", python, "--constraints", pins], home, 600
            )
    except OSError as exc:  # no `.python-version`, or no temporary folder to be had
        _say_failed(what, str(exc))
        return
    if installed:
        _restart_dashboard(home)


def _restart_dashboard(home: Path) -> None:
    """The dashboard's service, restarted when it is installed: its main process still has the
    old dependencies, and its next reload would kill every page (F429). ``try-restart`` leaves a
    service the owner stopped as it is."""
    what = "the dashboard's restart"
    name = "softfield-dashboard"
    try:
        if not (setup.unit_dir() / f"{name}.service").is_file():
            return
    except OSError as exc:
        _say_failed(what, str(exc))
        return
    _step(what, ["systemctl", "--user", "try-restart", name], home, 120)


def _step(what: str, command: list[str], cwd: Path, timeout: int) -> bool:
    """Run one of the reinstall's commands: whether it worked, and one line saying why not."""
    # looked up first: `run_bounded` answers a missing command with its watcher's traceback
    if shutil.which(command[0]) is None:
        why = f"{command[0]} isn't on PATH"
    else:
        try:
            code, out, err = run_bounded(command, cwd, timeout)
        except OSError as exc:
            why = str(exc)
        else:
            if code == 0:
                return True
            slow = f"{command[0]} took over {timeout} seconds"
            why = slow if code is None else err or out or f"{command[0]} exited with {code}"
    _say_failed(what, why)
    return False


def _say_failed(what: str, why: str) -> None:
    stamp = f"{local_clock():%H:%M:%S}"
    print(f"[{stamp}] [{RUNNER_AGENT}] {what} failed: {' '.join(why.split())}")


RESTART_NOTE = (
    "Stopped: Claude changed runner/ (a lead ticket or an escalation), "
    "so the runner needs a fresh process."
)


def _queue_due_review(s: Session) -> None:
    """Queue the first milestone whose review is due (f4-20), marked so for the line's queue;
    a queued review no longer due (signed off, reviewed) is done. Its merges leave the
    checkpoint's list first (F329 D1). A review waits only for a job of its own card
    (`_holds_review`, F329 D2); a fast-lane card's is queued first (F242 D2). Every reviewed
    card with a new round due is marked, queued or not: none waits for sign-off (F65 D7)."""
    from runner.milestone import _reviewed, due_reviews  # runner.milestone imports this module

    due = due_reviews(s.repo, s.state)
    if s.project_id is not None:
        for key in due:
            if _reviewed(s.repo, s.state, key):
                _record(s, metrics.upsert_milestone, s.project_id, key, status=metrics.REVIEW_DUE)
    drop_for_due_reviews(s)
    rows = open_rows(s)
    for row in rows:
        if row.kind == REVIEW and row.subject not in due:
            finish_row(s, row)
    cards = checked_cards(s.tasks_dir("done"), s.state.unchecked)
    free = [key for key in due if not _holds_review(rows, key, cards)]
    lane = [key for key in lane_reviews(s.repo, s.state) if key in free]
    if lane:
        key = lane[0]
    elif free:
        key = free[0]
    else:
        return
    _queue_review(s, key)


def _queue_review(s: Session, key: str) -> dispatch.Queued:
    if s.project_id is not None:
        _record(s, metrics.upsert_milestone, s.project_id, key, status=metrics.REVIEW_DUE)
    return enqueue(s, REVIEW, key, review_reason(key))


# --- the owner's Run this now (F415) ------------------------------------------------------


NOT_THIS_RUN = "another job of its card goes first"
SETUP_FIRST = "its project is being set up"


def _asked_row(s: Session) -> sqlite3.Row | None:
    """The run_now the next pick is for, among the projects this run serves
    (`session.asked_run_now`); None with none, or while the owner's pause holds it."""
    if getattr(s, "db", None) is None or s.state.owner_pause is not None:
        return None
    return _record(s, session.asked_run_now, s.run_now_from, session.now().isoformat())


def _answer(s: Session, asked: sqlite3.Row, result: str) -> None:
    _record(s, metrics.finish_request, asked["id"], session.now().isoformat(), result)
    s.log(f"[{RUNNER_AGENT}] the owner's request: {asked['kind']} {asked['subject']}: {result}")


def _start_asked(s: Session, asked: sqlite3.Row) -> None:
    """The row the owner asked for starts: answered, and remembered in case a pause stops it."""
    _answer(s, asked, session.RUN_NOW_STARTED)
    session.set_asked_now(s.repo, str(asked["subject"]))


def _named(
    s: Session,
    asked: sqlite3.Row,
    ready: Sequence[Task],
    rows: list[dispatch.Queued],
    *,
    being_set_up: bool,
) -> tuple[dispatch.Pick, Task | None] | None:
    """The job of the row the owner's run_now names, and its ticket, when it can go now (F415
    D4, D5): its line in the project's plan, read anew, says so by `dispatch.held_by`, the same
    rule that let the job in hand stop. A due review with no queued row is queued for it, and
    added to ``rows``. Else the request is answered with what holds it, and None."""
    key = str(asked["subject"] or "")
    try:
        lines = _project_plan(s.cfg, session.now()).lines
    except Exception as exc:  # a request never stops the run
        _answer(s, asked, session.cannot_go(f"{type(exc).__name__}: {exc}"))
        return None
    line = next((ln for ln in lines if dispatch.line_key(ln.kind, ln.subject) == key), None)
    if line is None:
        _answer(s, asked, session.cannot_go(dispatch.NOT_IN_LINE))
        return None
    why = dispatch.held_by(line.waits)
    if why is None and being_set_up and line.kind != SETUP:
        why = SETUP_FIRST
    if why is None:
        job = dispatch.Pick(line.kind, line.subject, dispatch.YOU_ASKED)
        if line.kind == dispatch.TICKET:
            return job, next(t for t in ready if t.id == line.subject)
        if any((r.kind, r.subject) == (line.kind, line.subject) for r in rows):
            return job, None
        if line.kind == REVIEW and session.find_row(s, REVIEW, line.subject) is None:
            rows.append(_queue_review(s, line.subject))
            return job, None
        why = NOT_THIS_RUN
    _answer(s, asked, session.cannot_go(why))
    return None


def _queue_weekly_report(s: Session) -> None:
    """At the first pick after Claude's seven-day window comes back, the week before's report
    (F59 D6), once: `report_due` says which week, if any."""
    if (monday := report_due(s)) is not None:
        reason = f"the report for the week of {monday.day} {monday:%b}"
        enqueue(s, REPORT, monday.isoformat(), reason)


def sync_pause(s: Session) -> bool:
    """The owner's pause is the factory's (ADR 22 item 5): this project holds for an open
    pause event whichever project's request took it, and lets go once that event is resumed.
    A pause in state.json with no event holds until a resume, and a resumed one until this
    project's folder is a clean main (ADR 54 item 6, `folder_not_ready`). True when the state
    changed. 2026-11-18: the top bar's Pause landed in travel-companion's state, and
    Softfield's direction ran under it."""
    db = getattr(s, "db", None)
    if db is None:  # no metrics database (or a test's stand-in session)
        return False
    was = s.state.owner_pause
    try:
        since = metrics.open_pause(db)
        if since is not None:
            s.state.owner_pause = since
        elif was is not None and metrics.pause_ended(db, was) and folder_not_ready(s) is None:
            s.state.owner_pause = None
    except Exception as exc:
        _metrics_failed(s, exc)
    return s.state.owner_pause != was


def take_pauses(s: Session) -> None:
    """The owner's pauses and resumes sent from any project the run serves, taken now
    (`requests.take_pauses`), and this project's hold brought up to date (`sync_pause`, which
    alone ends it: on a clean main). Asked before anything can start: a pause used to wait for
    its own project's turn, so an earlier project's job could start first (ADR 64)."""
    from runner import requests  # it imports this module

    if getattr(s, "db", None) is None:  # no metrics database (or a test's stand-in session)
        return
    was = s.state.owner_pause
    lines = _record(s, requests.take_pauses, session.serves(s), s.state, session.now()) or []
    s.state.owner_pause = was  # a resume taken: the folder says when it ends (ADR 54 item 6)
    for line in lines:
        s.log(f"[{RUNNER_AGENT}] the owner's request: {line}")
    if sync_pause(s):
        save_state(s.state, s.state_path)


def _being_set_up(s: Session) -> set[str]:
    """The names of the factory's projects being set up."""
    rows = _record(s, metrics.projects_in_order) or []
    return {row.name for row in rows if row.paused == metrics.SETTING_UP}


def apply_owner_requests(s: Session) -> None:
    """The owner's requests from the dashboard (f5 D2), at each pick: the run is git's one
    writer, so it applies them itself, as their console commands would, and turns off the
    switches whose 24 hours are over. A switch turned on frees what waited for it. The first
    time, the queue's order moves to its list (F222 D4). Best effort, like every write.

    While the owner pauses the factory (ADR 54 item 2), only the requests that change
    state.json alone are taken: the resume, the pause and the switches (`take_switches`).
    Plants, messages, approvals and the board's order commit on main, so they wait for the
    resume, and are applied in the order they came by the call that ends the pause, so no job
    the pause stopped starts before them (ADR 64 item 3). A resume ends the pause through
    `sync_pause` alone: on a clean main (item 6).

    Says in ``s.started_project`` whether a ``new_project`` request made one (F277 D2)."""
    from runner.requests import apply_requests, move_to_list  # it imports this module

    s.started_project = False
    take_pauses(s)
    if (was := s.state.owner_pause) is not None:
        waits._take_switches(s, session.now())
        s.state.owner_pause = was  # a resume taken: the folder says when it ends (item 6)
        sync_pause(s)
        save_state(s.state, s.state_path)
        if s.state.owner_pause is not None:
            return
    at = session.now()
    was_on = {switch: switch_on(s.state, switch, at) for switch in SWITCHES}
    try:  # a move that fails leaves the numbers ordering the work, and the requests applied
        moved = move_to_list(s.repo)
    except Exception as exc:
        moved = [f"the board's order wasn't moved to its list: {type(exc).__name__}: {exc}"]
    listed = order.read_order(s.repo) if moved else None
    if listed is not None and s.project_id is not None:  # the dashboard's copy (F222 D5)
        _record(s, metrics.set_board_order, s.project_id, listed)
    setting = _being_set_up(s)
    try:
        lines = moved + apply_requests(s.repo, s.cfg.metrics_db, at, s.state)
    except Exception as exc:
        _metrics_failed(s, exc)
        return
    s.started_project = bool(_being_set_up(s) - setting)
    for line in lines:
        s.log(f"[{RUNNER_AGENT}] the owner's request: {line}")
    s.report.notes += [line for line in lines if line.startswith(notify.NOT_SENT)]
    if sync_pause(s) or lines:
        save_state(s.state, s.state_path)
        sync_tickets(s)  # a queued ticket shows in the queue at once
    if lines:
        sync_cards(s)  # an approved card shows Planted at once, not Seed (F245)
    if switch_on(s.state, WEEK, at) and not was_on[WEEK]:
        _week_switched_on(s)
    if switch_on(s.state, FIVE_HOUR, at) and not was_on[FIVE_HOUR]:
        _five_hour_switched_on(s)


def work_queue(
    s: Session,
    *,
    milestone: str | None = None,
    escalate: bool = True,
    once: bool = False,
    reviews: bool = False,
    take_tickets: bool = True,
    wait: bool = True,
    lane_only: bool = False,
    starred_only: bool = False,
    fill_gap: bool = True,
    run_now: bool = False,
    before_job: Callable[[dispatch.Pick], None] | None = None,
) -> bool:
    """Work through .softfield/tasks/ready (one milestone's, if given) and the queued jobs their
    runs
    trigger: directions, checkpoints and escalations (ADR 22). Each turn runs what
    `dispatch.pick` returns; the next ticket is `_next_task`'s. Returns True if Claude (a lead
    ticket or an escalation) changed the runner, which needs a restart.

    The fast lane goes before everything (ADR 35 item 2): its tickets, and a queued direction
    or escalation about one of them. Otherwise a queued job goes before any ticket, a parked
    one once its reset has passed; a ticket
    parked for a Claude limit goes first among tickets once its reset has passed. Until then
    only developer tickets run, and with none left the queue sleeps until the earliest reset.
    A lead ticket over Claude's week pace line is passed over, by `choose_ticket` (ADR 44).
    `dispatch.pick` is given empty windows on purpose (F219 D6): it receives one ticket, already
    chosen, and queued jobs park themselves as they start (`claude_hold`); a real window there
    would pass over a ticket at the 5-hour mark, and it would never park. While the owner pauses
    it (f5-18), it holds between jobs until they resume.

    With ``reviews`` (`runner run`, f4-20), a milestone whose tickets are all done queues its
    review, which stops the queue before its next ticket: ``s.report.review`` names it, for
    the command to review. One Claude can't take now parks instead, and the queue goes on
    (F53 D1). Without ``escalate``, no escalation is queued or run. With
    ``once``, it stops after one ticket and the jobs that ticket queued.

    For `run_projects` (ADR 30 item 6): without ``take_tickets`` it runs one queued job, so
    the round asks the fast lane again before the next;
    with ``lane_only`` (F235 D1) only the fast lane, its tickets and the directions and
    escalations about them, so the round can run every project's lane before any queued job;
    with ``starred_only`` too (F414 D1) that job is one of the starred threads' planning rows
    (`dispatch.is_starred`), so the round can run every project's starred reply before any
    other queued job;
    without ``fill_gap`` a lead ticket that would only fill the gap over the pace is left
    (F279 D5);
    with ``run_now`` (F415 D4) only the row the owner's open run_now names, one job, whatever
    the order: without it, a turn that finds one open starts nothing more and returns, so the
    round can start that row. The standing `runner run`, with no round, takes it here itself;
    without ``wait`` it never holds or sleeps here (for Claude's reset, the owner's pause or
    nothing to run) but returns, so the next project can go; ``before_job`` gets each job once
    it is picked, before it starts (the factory's plan is stored then, F279 D1, and why the job
    was picked kept for it, F298 D4). Without ``wait`` it also returns, starting nothing, once
    the owner's requests started a project (F277 D2).

    With ``reviews`` and without ``once`` (the standing `runner run`), it doesn't return with
    nothing to run: it holds, saying what it waits for (`_idle_line`), and each turn applies
    the owner's requests and picks again (F101). It returns for a due review, the owner's
    Ctrl-C, or the day's report (`_idle_holds`). A Ctrl-C between two polls is `run_session`'s.
    """
    code = code_at_start(s.repo)
    ran: Task | None = None  # the ticket that ran, for ``once``
    idle: str | None = None  # the idle line the run shows while it holds (F101)
    while True:
        if _new_code(s, code):  # a commit made outside the run (a terminal session's)
            return True
        if idle is None:
            session.set_activity(s, PICKING)
        session.set_asked_now(s.repo, None)
        apply_owner_requests(s)
        if s.started_project and not wait:  # the round starts again, to read it (F277 D2)
            return False
        check_backup(s)
        check_update(s)
        check_newer(s)
        check_push(s)
        set_aside_unreadable(s)
        check_login(s)
        # ADR 48: a project started from the Projects page gets only its setup until it passes
        being_set_up = setting_up(s)
        if reviews and not being_set_up:
            _queue_due_review(s)
            _queue_weekly_report(s)
        # After the two above: a review queued by this pick may start in it (F89)
        if s.state.owner_pause is None:  # its probe is a Claude job (ADR 54 item 1)
            waits.fresh_reading(s)
        _look_at_main(s)
        ready = load_dir(s.tasks_dir("ready"), s.cfg.default_max_diff)
        look_for_mender(s, ready)  # F202 D4: before a milestone filter hides it
        if milestone is not None:  # either form of the key (ADR 16 item 6)
            ready = [t for t in ready if short_key(t.milestone) == short_key(milestone)]
        done = task_ids(s.tasks_dir("done"))
        paused = blocked_ids(ready, stopped_ids(s.repo / ".softfield" / "tasks"))
        held = _held(s.repo, ready)
        rows = _runnable_rows(s, ready, escalate=escalate, reviews=reviews)
        behind = waiting_rows(s, ready)
        red = waits_for_main(s, ready)
        waiting = paused | held.keys() | behind.keys() | red
        task = None
        if take_tickets and s.state.skipped is not None:  # F381 D4: another ticket, if one can go
            task = _next_task(s, ready, done, waiting | {s.state.skipped}, fill_gap=fill_gap)
        if take_tickets and task is None:
            task = _next_task(s, ready, done, waiting, fill_gap=fill_gap)
        # the fast lane (ADR 35), with the escalated tickets of its cards (F191 D2)
        lane = lane_with_escalated(
            s.repo, ready, load_dir(s.tasks_dir("escalated"), s.cfg.default_max_diff)
        )
        if reviews:  # a fast-lane card's review goes with the lane (F242 D1)
            lane = lane | set(lane_reviews(s.repo, s.state))
        lane |= lane_checkpoints(s.repo, rows)  # and its checkpoint (F329 D4)
        if lane_only:  # the round's first pass (F235 D1): nothing but the lane
            rows = [r for r in rows if r.kind in dispatch.LANE_KINDS and r.subject in lane]
            task = task if task is not None and task.id in lane else None
        starred = _starred(s)
        if starred_only:  # F414 D1: the round's second pass, the starred replies alone
            rows = [r for r in rows if dispatch.is_starred(r.kind, r.subject, starred)]
        if being_set_up:
            rows, task, lane = [r for r in rows if r.kind == SETUP], None, set()
        tickets = [] if task is None else [_dispatch_ticket(s, task, ready)]
        paused_by_owner = s.state.owner_pause is not None
        # F124 D1: the project's own pause holds what the factory's does, for it alone
        own_pause = None if being_set_up else project_pause(s)
        archived = not being_set_up and project_archived(s)  # F262 D3: held the same way
        asked = _asked_row(s)
        if asked is not None and not wait and not run_now:
            return False  # the round starts the row the owner asked for (F415 D4)
        if asked is not None and asked["project_id"] != s.project_id:
            return False  # a newer one, in another project: the round's again
        named = (
            None
            if asked is None
            else _named(s, asked, ready, rows, being_set_up=bool(being_set_up))
        )
        if named is None:
            asked = None  # answered, if there was one: the line goes on in its order
        if run_now and named is None:
            return False
        job: dispatch.Pick | None
        if named is not None:
            job, task = named
        else:
            job = dispatch.pick(
                rows,
                tickets,
                dispatch.Windows(),
                session.now(),
                paused=paused_by_owner or own_pause is not None or archived,
                first=lane,
                hold=dispatch.ARCHIVED if archived and not paused_by_owner else dispatch.PAUSED,
                planning=not paused_by_owner,  # the factory's pause holds planning too (ADR 54)
                starred=starred,  # F333 D2: a starred thread's reply first among the replies
                skipped=s.state.skipped,  # F381 D4: the job the owner skipped goes last, once
            )
        if named is None and once and ran is not None and not _about(job, ran):
            return False  # the round goes on: the lane, then the queue in project order
        if named is not None and s.state.skipped is not None:
            s.state.skipped = None  # this pick passes it over, or is it
            save_state(s.state, s.state_path)
        if s.state.skipped is not None and job is not None:  # below: a pick that starts its job
            if dispatch.is_skipped(job, s.state.skipped) and (lane_only or not take_tickets):
                job = None  # a pass that sees part of the line: the round's next may hold more
            else:
                s.state.skipped = None  # passed over, or nothing else could go: its place again
                save_state(s.state, s.state_path)
        if job is None:
            if paused_by_owner:
                if wait and _hold_for_the_owner(s):
                    continue
                # `run_projects`' round holds instead: it says why, as the hold does (item 6)
                _say_why_it_holds(s)
                return False
            if own_pause is not None or archived:  # an idle project, as the top bar ranks it
                line = IDLE + (
                    paused_by_you_since(own_pause) if own_pause is not None else dispatch.ARCHIVED
                )
                if line != idle:
                    idle = line
                    if wait:  # `run_projects` says it as its activity alone, each round
                        s.log(f"[{RUNNER_AGENT}] {line}")
                    session.set_activity(s, line)
                if wait and reviews and not once and _idle_holds(s):
                    continue
                return False
            # Nothing else can start and Claude is out: a parked last attempt goes (ADR 58 item
            # 4), else Copilot reads a finished milestone (ADR 51).
            # `softfield run` asks it in the round's last pass (F315 D1), the standing
            # single-project `runner run` here, through the same step (D2).
            if reviews and wait and not once and _pre_review_round([s], escalate=escalate):
                continue
            if wait and _wait_for_reset(s, ready, rows):
                continue
            if reviews and not once and wait:  # the standing command holds (F101 D1)
                line = _idle_line(s, ready, paused, held)
                if line != idle:
                    idle = line
                    s.log(f"[{RUNNER_AGENT}] {line}")
                    session.set_activity(s, line)
                if _idle_holds(s):
                    continue
            if not wait:  # `run_projects` goes to the next project; this one says why it waits
                if reviews and not once and take_tickets:
                    session.set_activity(s, _idle_line(s, ready, paused, held))
                return False
            if paused:
                s.report.notes.append("Paused (dependency escalated): " + ", ".join(sorted(paused)))
            if held:
                s.report.notes.append("Waiting: " + _waits_text(held))
            return False
        if idle is not None:
            idle = None
            session.set_activity(s, PICKING)
        if before_job is not None:
            before_job(job)
        if job.kind == REVIEW:
            if park_review(s, job.subject):  # the line goes on meanwhile (F53 D1)
                if asked is not None:
                    _answer(s, asked, session.cannot_go(dispatch.RESET))
                if run_now:
                    return False
                continue
            if asked is not None:
                _start_asked(s, asked)
            s.log(f"[runner] {review_reason(job.subject)}: its review is next.")
            s.report.review = job.subject
            return False
        if asked is not None:  # before it starts: the heartbeat then finds nothing to stop for
            _start_asked(s, asked)
        if job.kind != dispatch.TICKET or task is None:  # a ticket: the one it was given
            row = next(r for r in rows if (r.kind, r.subject) == (job.kind, job.subject))
            skippable(s, partial(run_queued, s, row, escalate=escalate))
            s.picks += 1
            if _new_code(s, code):  # the job just merged into Softfield: its code, now
                return True
            if not take_tickets or run_now:  # one job a round: the fast lane goes next (F235 D1)
                return False
            if not wait and _asked_row(s) is not None:  # F415: it goes next, at once
                return False
            continue
        rec = skippable(s, partial(_run_ticket, s, task))
        if rec is not None:  # a skipped ticket comes back at its own place (F381 D4)
            after_ticket(s, task, rec, escalate=escalate)
        s.picks += 1
        if _new_code(s, code):
            return True
        if run_now or (not wait and _asked_row(s) is not None):
            return False
        ran = task


def _about(job: dispatch.Pick | None, task: Task) -> bool:
    """Whether ``job`` is the work its ticket queued, which a ``once`` turn still runs: its
    last attempt or escalation, or its card's checkpoint. Anything else (a planner reply, a
    review, another ticket's job) goes back to `project_round`, which asks the fast lane and
    then each project in order (2026-11-18: travel-companion's turn ran three planner replies
    after its ticket while F122 waited in Softfield's lane)."""
    if job is None:
        return False
    if job.kind in (LAST_ATTEMPT, ESCALATION):
        return job.subject == task.id
    return job.kind == CHECKPOINT and job.subject == task.milestone


def _runnable_rows(
    s: Session, ready: Sequence[Task], *, escalate: bool, reviews: bool
) -> list[dispatch.Queued]:
    """The queued jobs this command runs: escalations only with ``escalate``, reviews only
    with ``reviews`` and while no job of their own card is queued (`_holds_review`, F329 D2),
    and a last attempt only for a ticket of its queue (one whose ticket left ready/ is run, to be
    done). A message a stopped reply had joined waits for that reply (F267 D2)."""
    rows = open_rows(s)
    joined = {i for row in rows for i in s.state.queued.get(row_key(row), {}).get(JOINED, ())}
    rows = [row for row in rows if row.id not in joined]
    mine = {t.id for t in ready}
    gone = {row.subject for row in rows} - {p.stem for p in s.tasks_dir("ready").glob("*.md")}
    cards = checked_cards(s.tasks_dir("done"), s.state.unchecked) if reviews else set()
    return [
        row
        for row in rows
        if (row.kind != ESCALATION or escalate)
        and (row.kind != REVIEW or (reviews and not _holds_review(rows, row.subject, cards)))
        and (row.kind != LAST_ATTEMPT or row.subject in mine | gone)
    ]


def _dispatch_ticket(s: Session, task: Task, ready: list[Task]) -> dispatch.Ticket:
    """The ticket `_next_task` chose, as the pick sees it."""
    lead = router.lead_only(task.agent, task.files, tuple(read_protected(s.repo)))
    cards = _cards(s.repo, ready)
    early = early_for(task, cards, pulls(ready, cards))
    regate = task.id in s.state.regate
    return dispatch.Ticket(task.id, lead, task_place(task, cards), early_for=early, regate=regate)


def run_session(cfg: Config, *, once: bool, dry_run: bool, escalate: bool) -> SessionReport | None:
    """`runner run`: the queue, until a milestone's review is due (f4-20) or the owner ends
    it; with nothing to run it holds (F101). With ``once``, until it is empty."""
    if dry_run:
        dry_run_plan(cfg)
        return None
    s = open_session(cfg)
    if s.project_id is not None:  # the owner's Run this now, for this project's rows (F415)
        s.run_now_from = frozenset({s.project_id})
    check_backup(s)  # the run's start; each pick checks again (F20 D1)
    check_push(s)
    try:
        restart = work_queue(s, escalate=escalate, once=once, reviews=True)
    except KeyboardInterrupt:
        # Between two idle polls (the pick's reads, the owner's requests) the run still shows
        # its idle line: the Ctrl-C ends it as one in the poll does, with its report (F101).
        if not (s.activity or "").startswith(IDLE):
            raise
        s.log(f"[{RUNNER_AGENT}] Ended by you.")
        restart = False
    report = close_session(s)
    report.restart = restart
    return report


# --- every project (ADR 30 item 6) -----------------------------------------------------

type Turn = Callable[..., tuple[bool, bool]]  # one project's turn: (restart, it ran a job)


def _serve_run_now(sessions: Sequence[Session]) -> None:
    """Each session of the round takes the owner's run_now of every project in it (F415 D2),
    those that share its metrics database (their ids are its own)."""
    for s in sessions:
        if getattr(s, "db", None) is not None:
            s.run_now_from = frozenset(
                other.project_id
                for other in sessions
                if other.project_id is not None and other.cfg.metrics_db == s.cfg.metrics_db
            )


def _asked_of(sessions: Sequence[Session]) -> Session | None:
    """The session of the project whose row the owner's run_now asks for, or None."""
    for s in sessions:
        if (asked := _asked_row(s)) is not None:
            return next((o for o in sessions if o.project_id == asked["project_id"]), None)
    return None


def _ends_on_a_new_project(turn: Turn) -> Turn:
    """``turn``, counted as having run when its requests started a project, so the round ends
    there and the next follows without the idle wait (F277 D2)."""

    def ending(s: Session, **kw: Any) -> tuple[bool, bool]:
        restart, ran = turn(s, **kw)
        return restart, ran or getattr(s, "started_project", False)

    return ending


def project_round(sessions: Sequence[Session], turn: Turn) -> tuple[bool, bool]:
    """One round of `run_projects`, the projects in the owner's order: before all, the row the
    owner pressed Run this now on, whichever project it is in, once (F415 D4), unless it can't
    go; then the setup of a project being set up (F277 D1); then every project's fast lane
    (ADR 35 item 2, F235 D1: its lane tickets, and the
    directions and escalations about them), then a starred thread's reply, the first project's
    that has one that can go (F414 D1), then one queued job, the first project's that has one
    (the owner's planning replies, directions, checkpoints, escalations: they never wait behind
    another project's ticket, and the lane is asked again before the next), then one ticket from
    the first project that has one it can run, a lead ticket that only fills the gap over the
    pace last (F279 D5), and with none anywhere Copilot's pre-review (`_pre_review_round`, F315
    D1). While the owner pauses, no setup, no lane, no ticket and no pre-review (ADR 35 item 5),
    and no planning reply either (ADR 54): each turn takes only the resume. The pause is the
    factory's as it stands now: one sent from any of the projects is taken here first, before
    any turn (ADR 64). A turn whose requests started a project ends the round (F277 D2).
    Returns (restart, a job ran, or a project started and the next round follows at once)."""
    turn = _ends_on_a_new_project(turn)
    _serve_run_now(sessions)
    for s in sessions:
        take_pauses(s)
    held = any(s.state.owner_pause is not None for s in sessions)
    for _ in [] if held else sessions:  # again if a newer one came for another project meanwhile
        if (named := _asked_of(sessions)) is None:
            break
        restart, ran = turn(named, run_now=True, once=True)
        if restart or ran:
            return restart, ran
    for s in [] if held else sessions:  # F277 D1: being set up, its turn runs only its setup
        # a test's stand-in session has no database to ask
        if getattr(s, "db", None) is not None and setting_up(s):
            restart, ran = turn(s, take_tickets=False)
            if restart or ran:
                return restart, ran
    for s in [] if held else sessions:
        restart, ran = turn(s, lane_only=True, once=True)
        if restart or ran:
            return restart, ran
    for s in [] if held else sessions:
        restart, ran = turn(s, take_tickets=False, starred_only=True)
        if restart or ran:
            return restart, ran
    for s in sessions:
        restart, ran = turn(s, take_tickets=False)
        if restart or ran:
            return restart, ran
    if held:  # a pause holds every project
        return False, False
    # The gap is the factory's (ADR 50 item 2): a lead ticket fills it only when no project has
    # anything else that can start, so the second pass lets the first project's fill it.
    for fill_gap in (False, True):
        for s in sessions:
            restart, ran = turn(s, once=True, fill_gap=fill_gap)
            if restart or ran:
                return restart, ran
    if _asked_of(sessions) is not None:  # asked during this round: the next one starts it
        return False, False
    # F315 D1: with nothing else anywhere, Copilot's pre-review, as the queue page's "Next:" says
    return False, _pre_review_round(sessions)


def _pre_review_round(sessions: Sequence[Session], *, escalate: bool = True) -> bool:
    """Once nothing else can start: first the oldest last attempt parked for Claude, the first
    project's in the owner's order that has one (`_last_resort_turn`, ADR 58 item 4: it unblocks
    a ticket), else Copilot's pre-review (ADR 51), the first project's whose `_pre_review_turn`
    runs one. A project held by the owner's pause, its own pause or its archive, or still being
    set up, is skipped, as `factory_plan` skips it. Whether one ran. The one place both
    `project_round` and `work_queue` ask it (F315 D2)."""
    for s in sessions:  # a pause may have come during the round's turns (ADR 64)
        take_pauses(s)
    free = [
        s
        for s in sessions
        if s.state.owner_pause is None
        and not setting_up(s)
        and project_pause(s) is None
        and not project_archived(s)
    ]
    return any(_last_resort_turn(s, escalate=escalate) for s in free) or any(
        _pre_review_turn(s) for s in free
    )


def last_resort_pick(
    rows: Sequence[dispatch.Queued], ready: Collection[str], at: datetime
) -> dispatch.Queued | None:
    """The last attempt to run when nothing else can start (ADR 58 item 4, F294 D4), for the
    runner and the plan alike: the oldest queued one parked for Claude whose ticket is ready."""
    parked = [
        row
        for row in rows
        if row.kind == LAST_ATTEMPT
        and row.subject in ready
        and row.not_before is not None
        and datetime.fromisoformat(row.not_before) > at
    ]
    return min(parked, key=lambda row: row.created, default=None)


def has_last_resort(cfg: Config) -> bool:
    """Whether anyone but Claude can take a last attempt parked for it: the local model, or
    another agent `[roles] last-attempt` lists. With Claude alone it waits (F204 D5)."""
    last = [cfg.agents[agent_id] for agent_id in cfg.roles.get(LAST_ATTEMPT, ())]
    developers = [cfg.agents[agent_id] for agent_id in cfg.roles.get("developer", ())]
    others = (CLAUDE, *router.READ_ONLY_HARNESSES)
    return any(is_local(a) for a in (*last, *developers)) or any(
        a.harness not in others for a in last
    )


def _last_resort_turn(s: Session, *, escalate: bool) -> bool:
    """The parked last attempt `last_resort_pick` names, run without waiting for Claude:
    Copilot's direction, then the local model. Whether one ran."""
    if not has_last_resort(s.cfg):
        return False
    ready = {p.stem for p in s.tasks_dir("ready").glob("*.md")}
    rows = [r for r in open_rows(s) if s.state.queued.get(row_key(r), {}).get("logs")]
    row = last_resort_pick(rows, ready, session.now())
    if row is None:
        return False
    skippable(s, partial(run_queued, s, row, escalate=escalate, last_resort=True))
    s.picks += 1
    return True


def run_projects(
    configs: Callable[[], list[Config]],
    review: Callable[[Config, str, frozenset[int]], bool],
    *,
    escalate: bool = True,
) -> bool:
    """`softfield run` (ADR 30 item 6): every registered project, ``configs()`` read again each
    round so a new order takes effect at the next pick. Each project keeps its own session
    (its run, its report, its state.json); a round is `project_round`'s; with nothing to run
    anywhere it waits one poll. A project that can't open a session (not on a clean main)
    is skipped and said once. A due review closes its project's session and runs, as after
    a single project's `runner run`, told which projects that session served the owner's
    Run this now for (F416). Returns True when the runner's code changed: restart."""
    sessions: dict[Path, Session] = {}
    refused: set[Path] = set()
    busy: list[Session] = []  # the session in a turn: a Ctrl-C there leaves it as it is
    synced: dict[Path, str] = {}  # each project's main, as its cards and tickets were read
    running: list[Config] = []  # the round's projects, whose plan is stored (F279 D1)
    planned: list[datetime] = []  # when it was stored last

    def plan_now() -> dispatch.FactoryPlan | None:  # never stops the run
        at = session.now()
        planned[:] = [at]
        try:
            return store_plan(running, at)
        except Exception as exc:
            stamp = f"{local_clock():%H:%M:%S}"
            line = f"the queue's plan wasn't stored ({type(exc).__name__}: {exc})"
            print(f"[{stamp}] [{RUNNER_AGENT}] {line}", flush=True)
            return None

    def picked(cfg: Config, job: dispatch.Pick) -> None:  # F298 D4: for the first job it starts
        plan = plan_now()
        why = None if plan is None else dispatch.picked_why(plan, cfg.project_name, job)
        session.set_picked_why(cfg.repo, why)

    def turn(s: Session, **kw: Any) -> tuple[bool, bool]:
        # A card or ticket committed outside the run (`softfield init`'s setup session, a
        # terminal session) reaches the board at the next round, not the next session
        head = session._main_head(s)
        if head is not None and synced.setdefault(s.repo, head) != head:
            sync_tickets(s)
            sync_cards(s)
            synced[s.repo] = head
        before = s.picks
        try:
            busy.append(s)
            restart = work_queue(
                s,
                escalate=escalate,
                reviews=True,
                wait=False,
                before_job=partial(picked, s.cfg),
                **kw,
            )
            busy.remove(s)
            key = s.report.review
            if key is not None and not restart:
                close_session(sessions.pop(s.repo))
                # its project opens a new session next round; a review that changed runner/
                # restarts through the `finally` below, which closes the others' sessions
                # none for a test's stand-in session
                served: frozenset[int] = getattr(s, "run_now_from", frozenset())
                return review(s.cfg, key, served), True
            return restart, s.picks > before
        finally:  # a pick that started no job leaves its reason to no later one
            session.set_picked_why(s.repo, None)

    try:
        while True:
            cfgs = configs()
            for repo in [r for r in sessions if r not in {c.repo for c in cfgs}]:
                close_session(sessions.pop(repo))  # paused or gone: its session ends
            live: list[Session] = []
            for cfg in cfgs:
                s = sessions.get(cfg.repo)
                if (
                    s is not None
                    and local_clock().date() != s.report.started.astimezone().date()
                    and (s.report.tasks or s.report.claude_runs)
                ):
                    close_session(sessions.pop(cfg.repo))  # the day's report (F101 D3)
                    s = None
                if s is None:
                    try:
                        s = open_session(cfg)
                    except RunnerError as exc:
                        if cfg.repo not in refused:
                            refused.add(cfg.repo)
                            stamp = f"{local_clock():%H:%M:%S}"
                            print(f"[{stamp}] [{RUNNER_AGENT}] {cfg.project_name}: {exc}")
                        _cant_start_item(cfg, opened=False)
                        continue
                    _cant_start_item(cfg, opened=True)
                    refused.discard(cfg.repo)
                    sessions[cfg.repo] = s
                live.append(s)
            running[:] = [s.cfg for s in live]
            restart, ran = project_round(live, turn)
            if restart:
                return True
            if not ran:
                if not planned or session.now() - planned[0] >= PLAN_EVERY:
                    plan_now()
                _idle_wait()
    except KeyboardInterrupt:
        print(f"[{local_clock():%H:%M:%S}] [{RUNNER_AGENT}] Ended by you.", flush=True)
        if busy:  # mid-job, as one project's run: no report, the next start recovers it
            for s in sessions.values():
                if s not in busy:
                    close_session(s)
            raise
    finally:
        if not busy:
            for s in sessions.values():
                close_session(s)
    return False


def live_run(cfg: Config) -> str | None:
    """The run of this project whose heartbeat is under ``LIVE`` old, if any; a bench isn't
    one: it never commits here, so the owner's commands and requests needn't wait for it."""
    if not cfg.metrics_db.is_file():
        return None
    conn = metrics.open_db(cfg.metrics_db)
    try:
        rows = conn.execute(
            "SELECT r.run_dir, r.heartbeat FROM runs r JOIN projects p ON p.id = r.project_id"
            " WHERE p.name = ? AND r.ended IS NULL AND r.heartbeat IS NOT NULL"
            " AND coalesce(r.command, '') != 'bench'",  # a bench works in copies, beside it
            (cfg.project_name,),
        ).fetchall()
    finally:
        conn.close()
    at = session.now()
    return next(
        (r["run_dir"] for r in rows if at - datetime.fromisoformat(r["heartbeat"]) < LIVE), None
    )


def queue_ticket(cfg: Config, wanted: str) -> str:
    """Move a ticket from .softfield/tasks/later/ (or blocked/, F106 D3) to .softfield/tasks/ready/
    in a
    commit of its own (ADR 17 item 3); ``wanted`` is its id or a unique prefix. Tasks only, so the
    commit skips the hook.
    Refused while a run is live: the runner commits on the same branch."""
    if (run := live_run(cfg)) is not None:
        raise RunnerError(f"run {run} is running; queue {wanted} once it has stopped")
    return move_to_ready(cfg.repo, wanted)


def move_to_ready(repo: Path, wanted: str) -> str:
    """`queue_ticket`'s move and commit, for a caller that is git's one writer: the command
    once no run is live, or the run itself applying the owner's request (f5 D2). A ticket in
    later/ first, else one in blocked/, tried again (F106 D3): its ``task/<id>`` is copied to
    ``blocked/<id>`` first, since a lead ticket starts again from main and resets its branch."""
    tasks = repo / ".softfield" / "tasks"
    try:
        src = find_ticket(tasks, LATER, wanted)
    except TaskError as later:
        try:
            src = find_ticket(tasks, "blocked", wanted)
        except TaskError:
            raise later from None
    git = Git(repo)
    if src.parent.name == "blocked":
        keep_blocked_work(git, src.stem)
    _move_alone(git, src, tasks / "ready", f"queue {src.stem}")
    return src.stem


def keep_blocked_work(git: Git, task_id: str) -> None:
    """A ticket leaving blocked/ (tried again, set aside, or brought back by a replan): its
    ``task/<id>`` copied to ``blocked/<id>``, replacing an older copy, since a lead ticket
    starts again from main and resets its branch (F106 D3)."""
    if _has_branch(git, f"task/{task_id}"):
        git.run("branch", "-f", f"blocked/{task_id}", f"task/{task_id}")


def set_aside(repo: Path, wanted: str) -> str:
    """A blocked ticket moved to later/ in a commit of its own, the owner's ``set_aside``
    request (F106 D3); its branch stays as it is, copied too (``keep_blocked_work``) for when
    it is queued again from later/."""
    src = find_ticket(repo / ".softfield" / "tasks", "blocked", wanted)
    git = Git(repo)
    keep_blocked_work(git, src.stem)
    later = repo / ".softfield" / "tasks" / LATER
    _move_alone(git, src, later, f"set aside {src.stem}")
    return src.stem


def _move_alone(git: Git, src: Path, folder: Path, message: str) -> None:
    """A ticket moved to ``folder``, the move alone committed. Tasks only: the commit skips the
    hook."""
    dst = folder / src.name
    git.move(src, dst)
    paths = (src.relative_to(git.repo).as_posix(), dst.relative_to(git.repo).as_posix())
    git.run("commit", "-q", "--no-verify", "-m", message, "--", *paths)


def set_aside_unreadable(s: Session) -> None:
    """A ready ticket that doesn't parse, moved to later/ with a console line and a report note,
    so it waits on its card for a fix instead of stopping the run: F6's review wrote one with
    ``tests: []`` and every `load_dir` of ready/ raised (2026-10-22)."""
    ready, later = s.tasks_dir("ready"), s.tasks_dir(LATER)
    for path in sorted(ready.glob("*.md")):
        try:
            parse_task(path, s.cfg.default_max_diff)
        except (ValueError, yaml.YAMLError, UnicodeDecodeError) as exc:  # TaskError among them
            later.mkdir(parents=True, exist_ok=True)
            _move_alone(s.git, path, later, f"runner: set aside {path.stem}: {exc}")
            line = f"Set aside {path.stem} in later/: it doesn't read as a ticket ({exc})."
            s.log(f"[{RUNNER_AGENT}] {line}")
            s.report.notes.append(line)


def _held(repo: Path, ready: list[Task]) -> dict[str, str]:
    """Ready tickets whose milestone waits for another's sign-off (ADR 17 item 4)."""
    from runner.milestone import waits_for  # runner.milestone imports this module

    return held_ids(ready, waits_for(repo, (t.milestone for t in ready)))


def _cards(repo: Path, ready: list[Task]) -> dict[str, int]:
    """The ready tickets' places, from the queue's list (F222 D1, each card's short key and
    bug's id to its place); with no list yet, none, so they go by milestone, then id."""
    return order.places(order.read_order(repo) or [], ready)


def reserve_cards(repo: Path, ready: list[Task]) -> set[str]:
    """The ready tickets that may use Claude's reserve (ADR 34 item 3, F172 D3): those of a
    card in the fast lane (``**Fast lane:** yes``), and every ready ticket they wait for through
    ``depends_on``, whatever its card. A dependency already done adds nothing."""
    from runner.milestone import card  # runner.milestone imports this module

    marked = set()
    for key in {t.milestone for t in ready if t.milestone != BUGS}:
        doc = milestone_file(repo, "cards", key)
        if doc.is_file() and card(key, doc.read_text(encoding="utf-8")).reserve:
            marked.add(short_key(key))
    by_id = {t.id: t for t in ready}
    found: set[str] = set()
    todo = [t.id for t in ready if t.milestone != BUGS and short_key(t.milestone) in marked]
    while todo:
        task_id = todo.pop()
        if task_id in by_id and task_id not in found:
            found.add(task_id)
            todo.extend(by_id[task_id].depends_on)
    return found


def lane_with_escalated(repo: Path, ready: list[Task], escalated: list[Task]) -> set[str]:
    """`reserve_cards` plus the escalated tickets of a fast-lane card (F191 D2): the escalation
    moved its ticket out of ready/, but the card's place in the lane stays."""
    lane = reserve_cards(repo, ready)
    # the same reading as `reserve_cards`, over the escalated tickets
    return lane | reserve_cards(repo, escalated) & {t.id for t in escalated}


def lane_reviews(repo: Path, state: State) -> list[str]:
    """The full keys of the due reviews of cards in the fast lane (F242 D1), in milestone order:
    marked ``**Fast lane:** yes`` and not on its way out (still ready or building), whether or
    not they have a ready ticket. Their reviews go with the lane."""
    from runner.milestone import due_reviews  # runner.milestone imports this module

    return [key for key in due_reviews(repo, state) if in_lane(repo, key)]


def lane_checkpoints(repo: Path, rows: Iterable[dispatch.Queued]) -> set[str]:
    """The subjects of the queued checkpoints named after a fast-lane card (F329 D3, D4): they
    go in the lane with it."""
    return {row.subject for row in rows if row.kind == CHECKPOINT and in_lane(repo, row.subject)}


def _holds_review(rows: Sequence[dispatch.Queued], key: str, checked: Collection[str] = ()) -> bool:
    """Whether a job of the card ``key`` is queued, so its review waits (F329 D2): a checkpoint
    when one of its merges is that card's (``checked``, `checked_cards`), an escalation or a
    last attempt of one of its tickets."""
    short = short_key(key)
    return any(
        (row.kind == CHECKPOINT and short in checked)
        or (row.kind in (ESCALATION, LAST_ATTEMPT) and row.subject.startswith(f"{short}-"))
        for row in rows
    )


def _uses_reserve(s: Session, task: Task) -> bool:
    """Whether ``task`` may use Claude's reserve without the owner's switch (`reserve_cards`)."""
    return task.id in reserve_cards(s.repo, load_dir(s.tasks_dir("ready"), s.cfg.default_max_diff))


def _waits_text(held: dict[str, str]) -> str:
    return ", ".join(
        f"{task_id} waits for {key}'s sign-off" for task_id, key in sorted(held.items())
    )


def dry_run_plan(cfg: Config) -> None:
    """`runner run --dry-run` (f8-02): one project's `factory_plan`, printed."""
    dry_run_factory([cfg])


def dry_run_factory(configs: Sequence[Config]) -> None:
    """`softfield run --dry-run` (F279 D1): the factory's plan, as the runner would store it now,
    printed as one list (`print_plan`). It writes nothing."""
    print_plan(factory_plan(configs, session.now()))


NEXT = "Next: "  # the plan's last fact: what goes next
PRE_REVIEW_REASON = "Copilot reads it while Claude is out"
PRE_REVIEW_WAITS = "goes when nothing else can start"
PLAN_EVERY = timedelta(minutes=1)  # a round that runs nothing stores the plan at most this often
_HEADS = {dispatch.LANE: "Fast lane", dispatch.JOBS: "Jobs", dispatch.GO: "Can go"}


@dataclass(frozen=True)
class _ProjectPlan:
    """One project's part of the factory's plan, read as `_project_plan` reads it."""

    name: str
    lines: tuple[dispatch.PlanLine, ...]
    chosen: str | None  # `choose_ticket`'s ticket; None while the owner holds the project
    windows: dispatch.Windows
    owner_pause: str | None  # the factory's pause, since when
    main_red: bool
    pre_review: Callable[[], str | None]  # the milestone Copilot would pre-review (ADR 51)
    last_resort: str | None  # the next-up words for its last resort (ADR 58 item 4), if any
    minutes: tuple[float, ...]  # its last merged tickets' minutes (`ticket_minutes`)
    starred: frozenset[str]  # its starred threads' short keys (F333 D2)
    room: bool  # Claude's week has room, so it takes developer tickets too (ADR 66)


def factory_plan(configs: Sequence[Config], at: datetime) -> dispatch.FactoryPlan:
    """The whole factory's plan (F279 D1–D4), in `project_round`'s order: the setup of a project
    being set up (F277 D4, in the fast lane's group), every project's fast
    lane, then every project's starred replies (F414 D2), then the other queued jobs, both
    project by project in the owner's order, then the tickets that can go, then those that
    wait. The line picked is the first that goes: a job with no wait, or a
    project's `choose_ticket` ticket. With none, the oldest last attempt parked for Claude
    (ADR 58 item 4), else Copilot's pre-review if one is due (ADR 51).
    Reads each project's .softfield/tasks/, state.json and the metrics database if there is one;
    writes nothing (f1-33)."""
    projects = [_project_plan(cfg, at) for cfg in configs]
    chosen = {p.name: p.chosen for p in projects}

    starred = {p.name: p.starred for p in projects}

    def place(line: dispatch.PlanLine) -> tuple[int, bool, bool]:
        if line.kind == dispatch.SETUP and line.group == dispatch.LANE:
            return -1, False, False  # a new project's setup, before everything (F277 D1)
        # A lead ticket that only fills the gap goes after every project's tickets that can
        # start (F279 D5), as `project_round`'s second pass runs it; else the starred replies of
        # every project first (F414 D2), then project by project
        gap = line.group == dispatch.GO and (line.waits or "").startswith(dispatch.GAP)
        plain = not dispatch.is_starred(line.kind, line.subject, starred[line.project])
        return dispatch.GROUPS.index(_ordered_with(line)), gap, plain

    pre_reviews = {p.name: milestone for p in projects if (milestone := p.pre_review())}
    lines = tuple(sorted((line for p in projects for line in p.lines), key=place))

    def goes(line: dispatch.PlanLine) -> bool:
        if line.kind == dispatch.TICKET:
            return line.subject == chosen[line.project]
        return line.waits is None

    picked = next((n for n, line in enumerate(lines) if goes(line)), None)
    last_resort = next((p for p in projects if p.last_resort), None)
    # A pre-review is a job of its own (F279 D12): the pick only when nothing else goes, the
    # older last attempt before it (F294 D4), else listed as waiting. It follows its project's jobs.
    nothing_else = picked is None and last_resort is None
    pre: list[dispatch.PlanLine] = []
    for name, milestone in pre_reviews.items():
        wait = None if nothing_else and not pre else PRE_REVIEW_WAITS
        pre.append(
            dispatch.PlanLine(
                name,
                PRE_REVIEW,
                milestone,
                PRE_REVIEW_REASON,
                None,
                dispatch.JOBS if wait is None else dispatch.WAITS,  # as `dispatch.group` (F355 D1)
                wait,
                PRE_REVIEW_REASON,
                _card_of(milestone),
            )
        )
    if pre:
        rows = [(place(line), n, line) for n, line in enumerate(lines)]
        for line in pre:  # after the last job of its own project, before the tickets
            rows.append(((dispatch.GROUPS.index(dispatch.JOBS), False, True), len(lines), line))
        rows.sort(key=lambda row: (row[0], row[1]))
        lines = tuple(row[2] for row in rows)
        picked = next((n for n, line in enumerate(lines) if goes(line)), None)
    next_up, next_project = "nothing", None
    if picked is not None and lines[picked].kind == PRE_REVIEW:
        next_up = f"Copilot's pre-review of {short_key(lines[picked].subject).upper()}"
        next_project = lines[picked].project
    elif picked is not None:
        next_up, next_project = (
            _job_name(lines[picked].kind, lines[picked].subject),
            lines[picked].project,
        )
    elif last_resort is not None:
        next_up, next_project = str(last_resort.last_resort), last_resort.name  # F294 D4
    facts = [fact] if (fact := _claude_reading(projects, at)) else []
    developers = sum(
        line.who == "developer" and line.group == dispatch.GO and line.waits is None
        for line in lines
    )
    facts.append(_runway(developers, [m for p in projects for m in p.minutes]))
    facts.append(f"{NEXT}{next_up}" + (f" ({next_project})" if next_project else ""))
    return dispatch.FactoryPlan(
        at, picked, _sentence(projects, lines, at), tuple(facts), lines, next_up
    )


def _ordered_with(line: dispatch.PlanLine) -> str:
    """The group ``line`` is ordered with: a job in Waits keeps its place, and its number, among
    the jobs (F355 D1), unless Claude's real limit holds it (F279 D10)."""
    held = line.group == dispatch.WAITS and line.kind != dispatch.TICKET
    if held and not (line.waits or "").startswith(dispatch.RESET):
        return dispatch.JOBS
    return line.group


def _sentence(
    projects: Sequence[_ProjectPlan], lines: Sequence[dispatch.PlanLine], at: datetime
) -> str:
    """What drives the order now (F279 D4), from `choose_ticket`'s inputs, the first that
    applies: the owner's pause, a red main, Claude's limit, the pace line or a mark, the fast
    lane, else the board's order."""
    if (since := next((p.owner_pause for p in projects if p.owner_pause), None)) is not None:
        when = datetime.fromisoformat(since).astimezone()
        return f"Paused by you since {when:%H:%M}: {PAUSED_WORDS}"
    if (red := next((p.name for p in projects if p.main_red), None)) is not None:
        return f"Main fails its tests on {red}: what needs main waits for its fix"
    for p in projects:
        if (limit := _limit_words(p.windows, at)) is not None:
            return limit
    if any(_past_the_mark(p.windows, at) is not None for p in projects):
        return "Past Claude's 5-hour mark: developers first, the lead when nothing else can"
    for p in projects:
        over = waits._passed_over(p.windows, at) or allowance.lead_hold(
            CLAUDE, p.windows.claude, LEAD_COST, at, reserves=p.windows.reserves
        )
        if over is not None:
            return "Over pace: developers first, the lead when nothing else can"
    if any(line.group == dispatch.LANE and line.kind != dispatch.SETUP for line in lines):
        return "The fast lane goes first"
    if any(p.room for p in projects):  # it changes who develops, never the order (ADR 66)
        return "Your board's order; Claude has room, so it takes developer tickets too"
    return "Your board's order, the lead and developers alike"


def _limit_ends(windows: dispatch.Windows, at: datetime) -> list[datetime] | None:
    """While a job is parked for a limit or a window is full or resting (`_held_at_the_limit`),
    when each lets go (empty: none says); None when Claude is at no limit."""
    limited = windows.limited_until is not None and windows.limited_until > at
    if not limited and waits._held_at_the_limit(windows, at) is None:
        return None
    ends = [windows.limited_until] if limited and windows.limited_until is not None else []
    for window in windows.claude:
        full = allowance.lead_hold(CLAUDE, [window], FULL, at, reserves=AT_THE_LIMIT) is not None
        if full and (end := allowance.lead_goes_at(window, FULL, at)) is not None:
            ends.append(end)
    return ends


def _past_the_mark(windows: dispatch.Windows, at: datetime) -> allowance.Window | None:
    """The 5-hour window when it is past the owner's mark (its capacity less its reserve), not yet
    resting or full: it orders the lead after the developers, and holds nothing."""
    for window in windows.claude:
        if window.name != "five_hour" or not window.capacity or allowance.resting(window, at):
            continue
        hold = allowance.lead_hold(CLAUDE, [window], LEAD_COST, at, reserves=windows.reserves)
        if hold is not None and window.used < window.capacity:
            return window
    return None


def _limit_words(windows: dispatch.Windows, at: datetime) -> str | None:
    """ "Claude at its limit until <when>" while a job is parked for a limit or a window is full
    or resting (`_held_at_the_limit`), else None."""
    ends = _limit_ends(windows, at)
    if ends is None:
        return None
    if not ends:
        return "Claude at its limit: developers only"
    return f"Claude at its limit until {dispatch._when(max(ends), at)}: developers only"


def _claude_reading(projects: Sequence[_ProjectPlan], at: datetime) -> str | None:
    """Claude's week as the top bar reads it ("week 82% used, today's pace 42%"), else its
    5-hour window; None with no reading."""
    windows = next((p.windows.claude for p in projects if p.windows.claude), ())
    by_name = {w.name: w for w in windows}
    past = next((m for p in projects if (m := _past_the_mark(p.windows, at))), None)
    if past is not None and past.capacity:  # the window that sets the order now
        text = f"Claude's {allowance.LABELS[past.name]} {past.used / past.capacity:.0%} used"
        text += f", past its {1 - past.reserve:.0%} mark"
        if past.resets_at is not None:
            text += f"; resets {dispatch._when(past.resets_at, at)}"
        return text
    for name in ("seven_day", "five_hour"):
        window = by_name.get(name)
        if window is None or not window.capacity:
            continue
        text = f"Claude's {allowance.LABELS[name]} {window.used / window.capacity:.0%} used"
        if (line := allowance.pace_line(window, at)) is not None:
            text += f", today's pace {line / window.capacity:.0%}"
        if window.resets_at is not None:
            text += f"; resets {dispatch._when(window.resets_at, at)}"
        return text
    return None


def _runway(count: int, minutes: Sequence[float]) -> str:
    """The developers' runway (F279 D4): the tickets they can take now, and about how long they
    take at the median of the last merged tickets (`ticket_minutes`)."""
    if not count:
        return "No developer ticket can go now"
    text = f"{_counted(count, 'developer ticket')} can go now"
    if minutes:
        text += f", about {count * statistics.median(minutes):.0f} min"
    return text


def store_plan(configs: Sequence[Config], at: datetime) -> dispatch.FactoryPlan:
    """The factory's plan stored in the metrics database (F279 D1), replacing the last one, and
    returned."""
    plan = factory_plan(configs, at)
    for db in dict.fromkeys(cfg.metrics_db for cfg in configs):
        conn = metrics.open_db(db)
        try:
            metrics.store_queue_plan(conn, plan)
        finally:
            conn.close()
    return plan


def _project_plan(cfg: Config, at: datetime) -> _ProjectPlan:
    """One project's lines for `factory_plan`: `dispatch.plan`'s list, each job with what it
    waits for and why it is there, `choose_ticket`'s ticket as the runner would take it (ADR 44
    item 9), and each ticket's pre-flight problems (runner/instructions/task-writing.md). A due
    review not queued yet is listed as the run would queue it, and a support job an older
    state.json parked as the row the run makes of it. A queued job waits only at Claude's real
    limit, "waits for Claude's reset, <when>" (ADR 50 items 3 and 4, F279 D10): the pace line
    and the marks never hold it."""
    from runner.milestone import due_reviews  # runner.milestone imports this module

    tasks = cfg.repo / ".softfield" / "tasks"
    ready = load_dir(tasks / "ready", cfg.default_max_diff)
    done = task_ids(tasks / "done")
    paused = blocked_ids(ready, stopped_ids(tasks))
    state = load_state(cfg.runs_dir / "state.json")
    queued, readings, refusals = _stored_queue(cfg)
    queued += _parked_support(state.parked, at)
    # A due review is queued unless a job of its own card holds it (F329 D2). Its merges leave
    # the checkpoint's list as it is queued (D1), so no checkpoint holds it.
    reviewing = {q.subject for q in queued if q.kind == REVIEW}
    due = [
        key
        for key in due_reviews(cfg.repo, state)
        if key not in reviewing and not _holds_review(queued, key)
    ]
    queued += [dispatch.Queued(REVIEW, key, review_reason(key), at.isoformat()) for key in due]
    behind = {q.subject: waits_for(q.kind) for q in queued if q.kind in (LAST_ATTEMPT, ESCALATION)}
    red = _held_by_red_main(cfg.repo, state, ready)
    main = config.project_main(cfg.repo)
    behind |= {t: f"waits for {main} to pass its checks" for t in red if t not in behind}
    claude = _claude_windows_from(cfg, readings, refusals, at)
    windows = _pick_windows(state, claude, queued, at)
    lane = lane_with_escalated(cfg.repo, ready, load_dir(tasks / "escalated", cfg.default_max_diff))
    # Where only Claude develops, its limit and the owner's reserve hold developers too (F204);
    # a ticket waiting for another says that one
    for task_id, why in held_developers(cfg, state, ready, windows, lane, at).items():
        if all(dep in done for dep in next(t for t in ready if t.id == task_id).depends_on):
            behind.setdefault(task_id, why)
    tickets = _dispatch_tickets(
        cfg.repo, ready, done, paused, state.parked, at, behind, state.regate.keys()
    )
    lane |= set(lane_reviews(cfg.repo, state))  # a lane card's review (F242 D1)
    lane |= lane_checkpoints(cfg.repo, queued)  # and its checkpoint (F329 D4)
    # the factory's pause, or the project's own (F124 D4): its tickets are "paused by you"
    stored = _stored_paused(cfg)  # its own pause (F124 D4) or its archive (F262 D3)
    new = stored == metrics.SETTING_UP  # F277 D4
    own = metrics.paused_by_you(stored)
    by_the_owner = state.owner_pause is not None or own is not None or metrics.is_archived(stored)
    hold = dispatch.ARCHIVED if metrics.is_archived(stored) and state.owner_pause is None else None
    # A parked row says its own wait in the list: only a parked ticket limits the other rows. A
    # ticket's line goes by what `choose_ticket` goes by, a parked row's limit included.
    listed = _pick_windows(state, claude, [], at)
    why = hold or dispatch.PAUSED
    planning = state.owner_pause is None  # a project's own pause lets it plan (ADR 54)
    starred = _stored_starred(cfg)  # F333 D2: the Queue page shows the line the runner takes
    held, free = (
        dispatch.plan(
            queued,
            tickets,
            w,
            at,
            paused=by_the_owner,
            first=lane,
            hold=why,
            planning=planning,
            starred=starred,
        )
        for w in (windows, dispatch.Windows())
    )
    # The run picks a queued job with no windows; Claude's limit then parks it or hands it to a
    # stand-in as it starts (`claude_hold`): its line says so (bug-21)
    ends = _limit_ends(listed, at)
    reset = dispatch.RESET + (f", {dispatch._when(max(ends), at)}" if ends else "")
    lines = []
    for ticket, picked in zip(held, free, strict=True):
        if ticket.pick.kind == dispatch.TICKET:
            lines.append(ticket)
        elif picked.waits is None and ends is not None:
            lines.append(dispatch.Line(picked.pick, reset))  # only the real limit holds a job
        else:
            lines.append(picked)

    chosen = choose_ticket(
        ready,
        done,
        paused | _held(cfg.repo, ready).keys() | behind.keys(),
        cards=_cards(cfg.repo, ready),
        regate=state.regate,
        parked=state.parked,
        windows=windows,
        lane=lane,
        protected=tuple(read_protected(cfg.repo)),
        at=at,
        reviewing=under_review(state),
    )
    next_id = None if chosen is None or by_the_owner else chosen.id

    def pre_review_next() -> str | None:  # nothing else can start (ADR 51), as the runner asks
        if by_the_owner or not cfg.metrics_db.is_file() or not cfg.roles.get(STAND_IN):
            return None
        conn = metrics.open_db(cfg.metrics_db)
        try:
            project = metrics.find_project(conn, cfg.project_name)
            passed = None if project is None else metrics.passed_pre_reviews(conn, project)
        finally:
            conn.close()
        return pre_review_pick(cfg.repo, state, windows, at, passed)

    last = None
    if not by_the_owner and has_last_resort(cfg):
        last = last_resort_pick(queued, {t.id for t in ready}, at)
    last_resort = None
    if last is not None:  # F294 D4: as `_last_resort_turn` runs it
        how = ": Copilot's direction, then" if cfg.roles.get(STAND_IN) else " on"
        last_resort = f"{last.subject}'s last attempt{how} the local model"

    by_id = {t.id: t for t in ready}
    by_ticket = {t.id: t for t in tickets}
    name = cfg.project_name

    def plan_line(line: dispatch.Line) -> dispatch.PlanLine:
        kind, subject = line.pick.kind, line.pick.subject
        if kind != dispatch.TICKET:
            task = by_id.get(subject) if kind in (LAST_ATTEMPT, ESCALATION) else None
            card = _card_of(task.milestone) if task else None
            if kind in (CHECKPOINT, REVIEW):
                card = _card_of(subject)
            where = dispatch.group(line, lane=lane, setting_up=new)
            why = dispatch.WHY_HERE.get(kind)  # the rule, not its What again (F386 D1)
            if dispatch.is_starred(kind, subject, starred):
                why = dispatch.WHY_STARRED  # F414 D2
            if new and kind == dispatch.SETUP:
                why = dispatch.WHY_NEW_PROJECT  # F277 D4: not the fast lane, though in its group
            elif why is not None and where == dispatch.LANE:
                why = f"fast lane, {why}"
            title = line.pick.reason
            return dispatch.PlanLine(
                name, kind, subject, title, None, where, line.waits, why or title, card
            )
        task, ticket = by_id[subject], by_ticket[subject]
        goal = task.sections.get("Goal", "").strip()
        return dispatch.PlanLine(
            name,
            kind,
            subject,
            goal.splitlines()[0] if goal else "",
            "lead" if ticket.lead else "developer",
            dispatch.group(line, lane=lane, chosen=subject == next_id),
            line.waits,
            line.pick.reason,
            _card_of(task.milestone),
            ticket.early_for,
            tuple(preflight(task, cfg.repo)),
        )

    return _ProjectPlan(
        name,
        tuple(plan_line(line) for line in lines),
        next_id,
        windows,
        state.owner_pause,
        state.main_red is not None,
        pre_review_next,
        last_resort,
        tuple(_stored_minutes(cfg)),
        starred,
        waits.claude_room(cfg, windows, at) is not None,
    )


def _card_of(key: str) -> str | None:
    """A milestone key's card, as the board names it; None for the bugs or a key that isn't one."""
    if key == BUGS:
        return None
    try:
        return short_key(key)
    except TaskError:
        return None


def _stored_minutes(cfg: Config) -> list[float]:
    """`ticket_minutes` for the project, none without a metrics database; a read makes none."""
    if not cfg.metrics_db.is_file():
        return []
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.find_project(conn, cfg.project_name)
        return [] if project is None else ticket_minutes(conn, project)
    finally:
        conn.close()


def _stored_paused(cfg: Config) -> str | None:
    """The project's ``paused`` for the dry run, which has no session; a read makes no
    database."""
    if not cfg.metrics_db.is_file():
        return None
    conn = metrics.open_db(cfg.metrics_db)
    try:
        found = metrics.project_state(conn, cfg.project_name)
    finally:
        conn.close()
    return None if found is None else found[1]


def _stored_starred(cfg: Config) -> frozenset[str]:
    """The project's starred threads for the plan (F333 D2); none without a metrics database,
    and a read makes none."""
    if not cfg.metrics_db.is_file():
        return frozenset()
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.find_project(conn, cfg.project_name)
        return frozenset() if project is None else metrics.starred_threads(conn, project)
    finally:
        conn.close()


def _stored_queue(
    cfg: Config,
) -> tuple[list[dispatch.Queued], dict[str, sqlite3.Row], list[sqlite3.Row]]:
    """The project's open ``work_queue`` rows, Claude's latest readings and its refusals; none
    without a metrics database, and a read makes none."""
    if not cfg.metrics_db.is_file():
        return [], {}, []
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.find_project(conn, cfg.project_name)
        rows = [] if project is None else metrics.open_jobs(conn, project)
        readings = metrics.latest_readings(conn, f"{CLAUDE}-")
        refusals = metrics.refusals(conn, f"{CLAUDE}-")
    finally:
        conn.close()
    return [dispatch.Queued.from_row(row) for row in rows], readings, refusals


def _parked_support(parked: Mapping[str, dict[str, Any]], at: datetime) -> list[dispatch.Queued]:
    """Support jobs an older state.json parked, as queue rows (`_queue_parked` makes them at
    the next start)."""
    return [
        dispatch.Queued(
            kind,
            key if kind == LAST_ATTEMPT else key.partition(":")[2] or kind,
            PARKED_REASON,
            entry.get("resets_at") or at.isoformat(),
            None if entry.get(RETRY) else entry.get("resets_at"),
        )
        for key, entry in parked.items()
        if (kind := dispatch.queue_kind(entry["kind"])) in QUEUED
    ]


def _dispatch_tickets(
    repo: Path,
    ready: list[Task],
    done: set[str],
    paused: set[str],
    parked: Mapping[str, dict[str, Any]],
    at: datetime,
    behind: Mapping[str, str] | None = None,
    regate: Collection[str] = (),
) -> list[dispatch.Ticket]:
    """The ready tickets in run order (f5 D6), each with what it waits for, as `_next_task`
    sees them: one parked for a limit until its reset, one ``behind`` its queued direction or
    escalation for it. Claude's windows aren't in it: `dispatch.plan` asks them."""
    behind = behind or {}
    held = _held(repo, ready)
    cards = _cards(repo, ready)
    pulled = pulls(ready, cards)
    protected = tuple(read_protected(repo))
    tickets = []
    for task in sorted(ready, key=lambda t: run_order(t, cards, pulled)):
        waiting = [d for d in task.depends_on if d not in done]
        entry = parked.get(task.id)
        waits, not_before = None, None
        if task.id in paused:
            waits = "paused"
        elif task.id in held:
            waits = f"waits for {held[task.id]}'s sign-off"
        elif task.id in behind:
            waits = behind[task.id]
        elif waiting:
            waits = "waiting on " + ", ".join(waiting)
        if entry is not None and _still_parked(entry, at):
            not_before = at if entry.get(RETRY) else _resets(entry)
        lead = router.lead_only(task.agent, task.files, protected)
        place, early = task_place(task, cards), early_for(task, cards, pulled)
        gates = task.id in regate
        tickets.append(dispatch.Ticket(task.id, lead, place, waits, not_before, early, gates))
    return tickets


def _still_parked(entry: dict[str, Any], at: datetime) -> bool:
    """A parked entry that says when its ticket goes: not an older run's at the week's reserve,
    nor one at the 5-hour window whose reset has passed, which began no work and so waits for
    Claude's windows as any lead ticket does (ADR 44 items 1 and 7)."""
    return entry["kind"] != RESERVE_KIND and not (
        entry["kind"] == FIVE_HOUR_KIND and _due(entry, at)
    )


def _job_name(kind: str, subject: str) -> str:
    if kind == dispatch.TICKET:
        return subject
    if kind == dispatch.REVIEW:
        return f"review {short_key(subject).upper()}"
    return f"{kind} {subject}"


def print_plan(plan: dispatch.FactoryPlan) -> None:
    """The factory's plan for the terminal (F279 D1): its sentence and facts, then each line
    in the order it would run under its group's heading, with its project, the pick marked,
    and each ticket's pre-flight problems under it; last, what goes next."""
    print(plan.sentence)
    for fact in plan.facts:
        if not fact.startswith(NEXT):  # the last line says it
            print(f"  · {fact}")
    heading = None
    for n, line in enumerate(plan.lines):
        if (group := _ordered_with(line)) != heading:
            heading = group
            print(f"{_HEADS.get(heading, 'Waits')}:")
        marker = "->" if n == plan.picked else "  "
        name = _job_name(line.kind, line.subject)
        # a job's own reason says more here than the rule its page row gives (F386 D1)
        said = line.reason if line.kind == dispatch.TICKET else line.title
        print(f"{marker} {name}: {line.waits or 'runnable'}, {said}  [{line.project}]")
        for problem in line.preflight:
            print(f"     pre-flight: {problem}")
    print(f"next: {plan.next_up}")
