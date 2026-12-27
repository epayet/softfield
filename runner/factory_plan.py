"""The factory's plan (F279 D1): the one list the Queue page shows, the dry run prints and Run
this now reads, in the order the runner would take it. It reads what the runner reads and runs
nothing; the scheduler (`runner.loop`) stores it, and it never imports the scheduler."""

import sqlite3
import statistics
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from runner import allowance, config, dispatch, metrics, session, waits
from runner.config import Config, read_protected
from runner.developer_job import _held_by_red_main
from runner.pick import (
    _cards,
    _dispatch_tickets,
    _held,
    _holds_review,
    _limit_ends,
    choose_ticket,
    has_last_resort,
    held_developers,
    lane_checkpoints,
    lane_reviews,
    lane_with_escalated,
    last_resort_pick,
)
from runner.planner_job import ticket_minutes
from runner.review_job import PRE_REVIEW, pre_review_pick, review_reason, under_review
from runner.session import (
    CHECKPOINT,
    CLAUDE,
    ESCALATION,
    LAST_ATTEMPT,
    PARKED_REASON,
    QUEUED,
    RETRY,
    REVIEW,
    STAND_IN,
    waits_for,
)
from runner.state import load_state
from runner.tasks import (
    BUGS,
    TaskError,
    blocked_ids,
    load_dir,
    preflight,
    short_key,
    stopped_ids,
    task_ids,
)
from runner.waits import LEAD_COST, _claude_windows_from, _pick_windows

PAUSED_WORDS = "nothing runs until you resume; what you send waits for it"  # ADR 54 item 4


def _counted(count: int, what: str) -> str:
    return f"{count} {what}" if count == 1 else f"{count} {what}s"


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
