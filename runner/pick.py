"""Which ticket goes next, and what holds the others: the choice itself, the developers' holds,
the fast lane's readings, the last resort's pick and the ready tickets as the line sees them. The
scheduler, the factory's plan (`runner.factory_plan`) and the planner's "where the work stands"
read it; it imports none of them."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from runner import allowance, dispatch, order, router, waits
from runner.config import Config, read_protected
from runner.local_model import is_local
from runner.review_job import in_lane
from runner.session import (
    CHECKPOINT,
    CLAUDE,
    ESCALATION,
    FIVE_HOUR_KIND,
    LAST_ATTEMPT,
    RESERVE_KIND,
    RETRY,
    _due,
    _resets,
)
from runner.state import State
from runner.tasks import (
    BUGS,
    Task,
    early_for,
    held_ids,
    milestone_file,
    pick_next,
    pulls,
    run_order,
    short_key,
    task_place,
)
from runner.waits import AT_THE_LIMIT, FULL, LEAD_COST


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
