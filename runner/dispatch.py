"""Which job runs next, and why (ADR 22 item 2, f8 D2). No AI in it.

Pure: the queued jobs, the ready tickets, Claude's windows and the time are parameters; the
callers read the metrics database, ``.softfield/tasks/`` and ``state.json``.

- A ticket whose finished attempt waits only for its gates (a regate) goes right after the
  planner's jobs: its gates need no model, and main moving on would throw its work away.
- Then by kind: planner, setup (ADR 48 item 4), escalation, last attempt, checkpoint, review,
  then tickets: a parked
  ticket whose reset has passed, then lead tickets, then developer tickets, each in the run
  order the caller gives (`pick_next`'s: place, milestone, id, or the place of the ticket
  that waits for it). Queued jobs of one kind
  go by age.
- A job that can't run now is skipped with its reason, and the next one is taken: a queued
  row before its ``not_before``, a ticket that waits (a dependency, a pause, a sign-off), or
  Claude work while Claude is limited or its windows say no. Queued jobs aren't paced, and may
  use the week's reserve (ADR 15 item 4, ADR 44 items 4 and 5). A lead ticket asks
  ``allowance.lead_hold`` (ADR 44): the week's pace line, then the whole reserve in its last 10%,
  and the reserves the owner lets the factory use. One parked mid-work goes at its reset whatever
  the pace (item 7). Developer tickets never wait for Claude: that keeps "lead work first,
  developers meanwhile" (ADR 16 item 2) without a path of its own.
- ``plan`` lists every job and says why each waits, for the dry run and the pages. The next ticket
  itself is `pick.choose_ticket`'s, for the runner and the dry run alike (ADR 44 item 9).
- While the owner pauses the factory, every job waits, "paused by you" (ADR 22 item 5), the
  planner's and the setup's too, "waits for your resume" (ADR 54 items 1 and 4): the folder is
  the owner's until they resume. A project's own pause or archive still lets its planning go
  (``planning``, F124 D1, F262 D3).
- A starred thread's replies go before the other planning rows, in the caller's ``starred``
  (F333 D2); every other line keeps its place. Across projects the caller keeps the same order:
  after every project's fast lane, a starred reply goes before any project's other queued jobs,
  two projects' in the owner's project order (F414 D1, `loop.project_round`).
- The fast lane goes before everything (ADR 35 item 2): the caller's ``first`` (a lane card's
  tickets and what they wait for), each queued last attempt or escalation about one of them,
  a lane card's checkpoint or review (F242 D1, F329 D4), then those tickets in the order
  given. They may use both of Claude's reserves (item 4), never a real limit, and the owner's
  pause holds them too (item 5).
- The setup of a project being set up goes before even the lane, in every project's order (F277
  D1), and `group` puts it in the lane's group (D4); the caller runs and lists it first
  (`loop.project_round`, `factory_plan.factory_plan`). The owner's pause holds it too (ADR 54
  item 1).
- The one row the owner pressed Run this now on goes before even that setup, once (F415 D4): the
  caller takes it (`loop.project_round`), and `held_by` says what may still hold it.
"""

import sqlite3
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime

from runner import allowance

PLANNER = "planner"
# A project started from the Projects page, set up by the lead (ADR 48 item 4): it goes in the
# planner's place, its reserve and the owner's pause the planner's too
SETUP = "setup"
ESCALATION = "escalation"
# A developer ticket's last attempt, where the lead's direction was (ADR 58, F294 D1)
LAST_ATTEMPT = "last-attempt"
OLD_DIRECTION = "direction"  # the row's kind before ADR 58: read as LAST_ATTEMPT
CHECKPOINT = "checkpoint"
REVIEW = "review"
REPORT = "report"  # the weekly report (F59 D6), once a week after Claude's seven-day reset
# in the order they go
KINDS = (PLANNER, SETUP, ESCALATION, LAST_ATTEMPT, CHECKPOINT, REPORT, REVIEW)
PLANNING = (PLANNER, SETUP)  # the owner's conversations: first; their pause holds them (ADR 54)
TICKET = "ticket"
# why `plan` puts a queued job where it does, for the queue page (F386 D1)
_CONVERSATIONS = "your conversations go before every ticket; only the fast lane goes first"
_OWN_WORK = "a ticket's own work goes before the tickets"
_BEFORE_TICKETS = "queued jobs go before the tickets"
WHY_HERE = {
    PLANNER: _CONVERSATIONS,
    SETUP: _CONVERSATIONS,
    ESCALATION: _OWN_WORK,
    LAST_ATTEMPT: _OWN_WORK,
    CHECKPOINT: _BEFORE_TICKETS,
    REPORT: _BEFORE_TICKETS,
    REVIEW: _BEFORE_TICKETS,
}
# the setup of a project being set up instead (F277 D4)
WHY_NEW_PROJECT = "a new project's setup goes before everything else"
# a starred thread's planning row instead (F414 D2)
WHY_STARRED = "starred: goes before your other replies; only the fast lane goes first"

CLAUDE = "claude"
COST = 0.0  # a job's share of Claude's windows isn't learned yet (`loop.LEAD_COST`)
FULL = 0.001  # a window at its capacity holds a lead ticket, though it has no expected cost
LABELS = allowance.LABELS
SUPPORT_RESERVE = "seven_day"  # the week's reserve is the support roles' (ADR 15 item 4)
LANE_RESERVES = frozenset({"seven_day", "five_hour"})  # the fast lane's (ADR 35 item 4)
GOES_WITH = (ESCALATION, LAST_ATTEMPT)  # a ticket's own work: it joins the lane with it
# the queued rows the lane takes (F242 D1): a lane card's checkpoint too (F329 D4)
LANE_KINDS = (ESCALATION, LAST_ATTEMPT, CHECKPOINT, REVIEW)
UNKNOWN_KIND = "unknown kind of job"
PAUSED = "paused by you"  # the owner paused the factory (f5-18): every line waits (ADR 54)
RESUME_WAIT = "waits for your resume"  # a planning row's words while paused (ADR 54 item 4)
ARCHIVED = "archived"  # the owner archived the project (F262 D3): held the same way


def queue_kind(kind: str) -> str:
    """A queued row's kind as it is read now: a direction queued before ADR 58 is the ticket's
    last attempt."""
    return LAST_ATTEMPT if kind == OLD_DIRECTION else kind


@dataclass(frozen=True)
class Queued:
    """A ``work_queue`` row (f8 D1)."""

    kind: str
    subject: str
    reason: str
    created: str  # ISO
    not_before: str | None = None  # ISO: it waits until then
    id: int | None = None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Queued":
        return cls(
            queue_kind(row["kind"]),
            row["subject"] or "",
            row["reason"] or "",
            row["created"],
            row["not_before"],
            row["id"],
        )


@dataclass(frozen=True)
class Ticket:
    """A ready ticket, as the caller sees it."""

    id: str
    lead: bool  # only the lead may do it (`router.lead_only`)
    place: int  # its card's (or bug's) place in the queue, 0 first (`tasks.task_place`)
    waits: str | None = None  # a dependency, a pause, a sign-off: never picked
    not_before: datetime | None = None  # parked for a Claude limit until then, mid-work
    early_for: str | None = None  # the ticket it runs early for: that one waits for it (F173 D7)
    regate: bool = False  # its attempt finished and only its gates wait (`state.regate`)


@dataclass(frozen=True)
class Windows:
    """What may keep Claude from a job now."""

    claude: Sequence[allowance.Window] = ()  # with their reserves
    limited_until: datetime | None = None  # a job parked for a limit resets then
    reserves: Collection[str] = frozenset()  # the windows whose reserve the owner lets it use


@dataclass(frozen=True)
class Pick:
    kind: str  # one of KINDS, or TICKET
    subject: str  # a ticket id or a milestone key
    reason: str


@dataclass(frozen=True)
class Line:
    """One job in the order it would run, and why it can't now (None: it can)."""

    pick: Pick
    waits: str | None


# The factory's plan (F279 D2, D3): its groups, in the order they go
LANE, JOBS, GO, WAITS = "lane", "jobs", "go", "waits"
GROUPS = (LANE, JOBS, GO, WAITS)
RESET = "waits for Claude's reset"  # a queued job held at Claude's real limit (F279 D10)
GAP = "goes when nothing else can"  # a lead ticket over the pace line or a mark (ADR 50 item 2)

# a developer ticket on a machine where only Claude develops, past the week's or the 5-hour
# window's mark (F204)
KEPT = "waits for Claude, past your reserve"


@dataclass(frozen=True)
class PlanLine:
    """One line of the factory's plan: a queued job or a ready ticket of one project."""

    project: str
    kind: str  # TICKET or a queued job's kind
    subject: str
    title: str  # a ticket's goal, a job's reason
    who: str | None  # "lead" or "developer"; None for a job
    group: str  # one of GROUPS
    waits: str | None  # why it can't go now, as `plan` says; None: it can
    reason: str  # why it sits there (`Pick.reason`)
    card: str | None  # its card's short key, if it has one
    early_for: str | None = None  # the ticket it runs early for (F173 D7)
    preflight: tuple[str, ...] = ()  # a ticket's pre-flight problems


@dataclass(frozen=True)
class FactoryPlan:
    """The whole factory's line in the order the runner takes it (F279 D1, D2)."""

    at: datetime
    picked: int | None  # the index in ``lines`` of what the runner takes next
    sentence: str  # what drives the order now (D4)
    facts: tuple[str, ...]  # up to three
    lines: tuple[PlanLine, ...]
    next_up: str = "nothing"  # what goes next, in the dry run's words


def line_key(kind: str, subject: str) -> str:
    """The key the Queue page and the owner's requests name a line by: a ticket's id, or
    ``kind · subject`` for a job."""
    return subject if kind == TICKET else f"{kind} · {subject}"


NOT_IN_LINE = "it isn't in the line any more"


def held_by(waits: str | None) -> str | None:
    """What keeps a line of the plan from the owner's Run this now (F415 D5), from what it
    waits for: Claude's pace and marks don't (``GAP``, ``KEPT``), as they don't hold the fast
    lane."""
    return None if waits is None or waits.startswith((GAP, KEPT)) else waits


PASSED_MAX = 3  # how many waiting lines above its own a job keeps (F298 D4)
YOU_ASKED = "you pressed Run this now"  # the reason of a job the owner's run_now starts (F415 D8)


def picked_why(plan: FactoryPlan, project: str, job: Pick) -> dict[str, object] | None:
    """Why ``job`` of ``project`` goes now, kept on the job it starts (F298 D4): the plan's
    sentence, its own line's reason, and the nearest lines above it that waited, nearest first.
    Its line is found by the job, not by ``plan.picked``: the round may take another (one the
    owner skipped is passed over). One the owner's run_now starts says so instead of its line's
    reason (F415 D8). None when the plan doesn't list it."""
    at = next(
        (
            n
            for n, line in enumerate(plan.lines)
            if (line.project, line.kind, line.subject) == (project, job.kind, job.subject)
        ),
        None,
    )
    if at is None:
        return None
    waited = [line for line in reversed(plan.lines[:at]) if line.waits is not None]
    return {
        "sentence": plan.sentence,
        "reason": YOU_ASKED if job.reason == YOU_ASKED else plan.lines[at].reason,
        "passed": [
            {
                "project": line.project,
                "kind": line.kind,
                "subject": line.subject,
                "waits": line.waits,
            }
            for line in waited[:PASSED_MAX]
        ],
    }


def group(
    line: Line, *, lane: Collection[str], chosen: bool = False, setting_up: bool = False
) -> str:
    """``line``'s group in the factory's plan (F279 D3): a lane row or ticket (``lane``'s
    ids), or the setup of a project ``setting_up`` (F277 D4), a queued job that can go, a
    ticket that can go (the one chosen, one with no wait, or a lead one that fills a gap), or
    one that waits, a queued job for whatever reason (F355 D1)."""
    kind, subject = line.pick.kind, line.pick.subject
    if subject in lane and (kind == TICKET or kind in LANE_KINDS):
        return LANE
    if setting_up and kind == SETUP:
        return LANE
    if kind != TICKET:
        return JOBS if line.waits is None else WAITS
    if chosen or line.waits is None or line.waits.startswith(GAP):
        return GO
    return WAITS


def is_skipped(job: Pick, skipped: str | None) -> bool:
    """Whether ``job`` is the one the owner skipped (F381 D4), by the key the Queue page names
    it (`runs.in_flight_key`): a ticket by its id, with its own work (its last attempt, its
    escalation); any other job by its kind and subject."""
    if skipped is None:
        return False
    if job.kind in (TICKET, *GOES_WITH) and job.subject == skipped:
        return True
    return line_key(job.kind, job.subject) == skipped


def pick(
    queued: Sequence[Queued],
    tickets: Sequence[Ticket],
    windows: Windows,
    now: datetime,
    *,
    paused: bool = False,
    first: Collection[str] = frozenset(),
    hold: str = PAUSED,
    planning: bool = False,
    starred: Collection[str] = frozenset(),
    skipped: str | None = None,
) -> Pick | None:
    """The job that runs next, or None when every one waits."""
    lines = plan(
        queued,
        tickets,
        windows,
        now,
        paused=paused,
        first=first,
        hold=hold,
        planning=planning,
        starred=starred,
        skipped=skipped,
    )
    return next((line.pick for line in lines if not line.waits), None)


def plan(
    queued: Sequence[Queued],
    tickets: Sequence[Ticket],
    windows: Windows,
    now: datetime,
    *,
    paused: bool = False,
    first: Collection[str] = frozenset(),
    hold: str = PAUSED,
    planning: bool = False,
    starred: Collection[str] = frozenset(),
    skipped: str | None = None,
) -> list[Line]:
    """Every job in the order it would run, each with what it waits for, the fast lane's
    (``first``'s ticket ids) on top. While ``paused`` every one waits, ``hold``, and a planner
    or setup job "waits for your resume" (ADR 54 items 1 and 4); with ``planning`` (a project's
    own pause or archive, F124 D1) those keep their own wait instead. The planning rows of the
    ``starred`` threads (their short keys) go before the other planning rows (F333 D2). The job
    the owner ``skipped`` (`is_skipped`, F381 D4) goes last: anything else that can go goes
    first, and with nothing else it goes on."""
    rows = sorted(queued, key=lambda q: (_rank(q.kind), _at(q.created), q.id or 0))
    if starred:  # stable: each part keeps the order above
        rows.sort(key=lambda q: not is_starred(q.kind, q.subject, starred))
    lane_rows = [q for q in rows if q.kind in LANE_KINDS and q.subject in first]
    rows = [q for q in rows if not (q.kind in LANE_KINDS and q.subject in first)]
    lane = [_queued_line(q, windows, now, LANE_RESERVES) for q in lane_rows]
    lane += [_ticket_line(t, windows, now, lane=True) for t in tickets if t.id in first]
    tickets = [t for t in tickets if t.id not in first]
    ordered = sorted(tickets, key=lambda t: _ticket_rank(t, now))  # stable: the run order
    regate = [_ticket_line(t, windows, now) for t in ordered if t.regate]
    lines = lane + [_queued_line(q, windows, now) for q in rows if q.kind in PLANNING]
    lines += regate  # after the planner's jobs, before every other job (bug-04)
    lines += [
        _queued_line(q, windows, now) for q in rows if q.kind in KINDS and q.kind not in PLANNING
    ]
    lines += [_ticket_line(t, windows, now) for t in ordered if not t.regate]
    unknown = [q for q in rows if q.kind not in KINDS]
    lines += [Line(Pick(q.kind, q.subject, q.reason), UNKNOWN_KIND) for q in unknown]
    if skipped is not None:  # stable: each part keeps its order
        lines.sort(key=lambda line: is_skipped(line.pick, skipped))
    if not paused:
        return lines
    return [_held(line, hold, planning) for line in lines]


def _held(line: Line, hold: str, planning: bool) -> Line:
    """``line`` under a pause: a planning row keeps its wait with ``planning``, else waits for
    the resume; every other line waits, ``hold``."""
    if line.pick.kind not in PLANNING:
        return Line(line.pick, hold)
    return line if planning else Line(line.pick, RESUME_WAIT)


def is_starred(kind: str, subject: str, starred: Collection[str]) -> bool:
    """A planning row of one of the ``starred`` threads (F333 D2): its thread is the subject's
    short key, ``f10`` for ``f10#1602`` or ``f10-a-card#1602``. Tickets and the other jobs are
    never starred: a star moves replies, not work. The Queue page marks the same rows."""
    return kind in PLANNING and subject.partition("#")[0].split("-")[0].lower() in starred


def _rank(kind: str) -> int:
    return KINDS.index(kind) if kind in KINDS else len(KINDS)


def _ticket_rank(t: Ticket, now: datetime) -> int:
    if t.regate:
        return -1  # its gates run before anything else but the planner's jobs (`_next_task`)
    if t.not_before is not None and t.not_before <= now and t.waits is None:
        return 0  # parked, and its reset has passed: it goes first (`_next_task`)
    return 1 if t.lead else 2


def _queued_line(
    q: Queued, windows: Windows, now: datetime, reserves: Collection[str] = frozenset()
) -> Line:
    job = Pick(q.kind, q.subject, q.reason)
    if q.not_before is not None and (until := _at(q.not_before)) > now:
        return Line(job, f"waits until {_when(until, now)}")
    return Line(job, _claude_says(windows, now, {SUPPORT_RESERVE, *windows.reserves, *reserves}))


def _ticket_line(t: Ticket, windows: Windows, now: datetime, *, lane: bool = False) -> Line:
    who = "lead" if t.lead else "developer"
    place = f"early for {t.early_for}" if t.early_for else f"place {t.place + 1}"
    reason = "its gates wait" if t.regate else place
    if lane:
        reason = f"fast lane, {reason}"
    reason += f", {who} ticket"
    if t.not_before is not None and t.not_before <= now:
        reason += ", its reset has passed"
    job = Pick(TICKET, t.id, reason)
    if t.waits is not None:
        return Line(job, t.waits)
    if t.regate:
        return Line(job, None)  # its gates need no Claude: no limit or reserve holds them
    if t.not_before is not None and t.not_before > now:
        return Line(job, f"waits until {_when(t.not_before, now)}")
    if not t.lead or t.not_before is not None:  # past its reset: its work goes on (ADR 44 item 7)
        return Line(job, None)
    limited = _limited(windows, now)
    if lane:
        held = allowance.lead_hold(CLAUDE, windows.claude, COST, now, reserves=LANE_RESERVES)
        return Line(job, limited or held)
    at_the_limit = allowance.lead_hold(CLAUDE, windows.claude, FULL, now, reserves=LANE_RESERVES)
    if limited or at_the_limit:
        return Line(job, limited or at_the_limit)  # only Claude's real limit stops it (ADR 50)
    pace = [
        LABELS.get(w.name, w.name)
        for w in windows.claude
        if allowance.lead_hold(CLAUDE, [w], COST, now, reserves=windows.reserves)
    ]
    if pace:  # over its pace line or a mark: developers first, and it fills a gap
        return Line(job, f"{GAP} (Claude's {' and '.join(pace)} over its pace)")
    return Line(job, None)


def _limited(windows: Windows, now: datetime) -> str | None:
    if windows.limited_until is not None and windows.limited_until > now:
        return f"Claude is limited until {_when(windows.limited_until, now)}"
    return None


def _claude_says(windows: Windows, now: datetime, reserves: Collection[str]) -> str | None:
    """Why Claude can't take a queued job now, or None when it can."""
    fit = allowance.answer(CLAUDE, windows.claude, COST, now, use_reserve=reserves)
    return _limited(windows, now) or (None if fit.ok else fit.reason)


def _at(text: str) -> datetime:
    return datetime.fromisoformat(text)


def _when(at: datetime, now: datetime) -> str:
    """``Mon 5 Oct 17:00``, in local time."""
    at = at.astimezone()
    return f"{at:%a} {at.day} {at:%b %H:%M}"
