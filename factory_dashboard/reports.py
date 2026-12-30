"""Week numbers for the reports page (F59 D2, D3), with the owner's time (F86).

Plain functions over a read-only connection that return data, never text. A week runs from
Monday 00:00 to the next Monday 00:00 in the machine's local time; a job counts in the week
its ``started`` falls in, a milestone in the week of its ``ended``.
"""

from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise
from pathlib import Path
from statistics import median

from factory_dashboard import queries
from factory_dashboard.quality import Quality, by_agent, reviewed
from runner import allowance

MERGING_ROLES = ("developer", "last-attempt", "lead-ticket")  # a `passed` one merged a ticket

SITTING_GAP = timedelta(minutes=20)  # F86 D2: a gap this long or longer starts a sitting
FIRST_MINUTES = 5.0  # F86 D2: the reading before a sitting's first press
SPENT = 0.99  # F454: Claude's week has run out from here; some weeks end on 99%, not 100%
PLANTING = "Planting"
STEERING = "Steering the line"
_CARD_KEY = re.compile(r"([a-z]+\d+)(?:-|$)")  # `f158-milestones-…` → f158, `m1` → m1
_MODEL_NAME = re.compile(r"[A-Za-z]+")  # `qwen3.6-35b-a3b` → qwen


@dataclass(frozen=True)
class CardTime:
    """The owner's minutes on one card of one project, or on Planting or Steering the line
    (``key`` and ``project`` None: those are one entry over every project)."""

    key: str | None
    project: str | None
    title: str
    minutes: float


@dataclass(frozen=True)
class OwnerTime:
    """The owner's time in one week (F86 D1–D5), counted from their presses on the dashboard;
    the ``_before`` numbers are the week before's, None when that week wasn't recorded."""

    hours: float = 0.0
    sittings: int = 0
    days: int = 0
    actions: dict[str, int] = field(default_factory=dict)  # by kind
    by_card: list[CardTime] = field(default_factory=list)  # most minutes first
    waited_hours: float | None = None  # median, over the items resolved in the week
    waited_items: int = 0
    hours_before: float | None = None
    waited_hours_before: float | None = None


@dataclass(frozen=True)
class LastAttempts:
    """One group of the week's last attempts (ADR 58 item 7): one agent's, a local one's split
    by whether a Copilot direction came just before (``directed``; None for Claude's)."""

    agent: str
    directed: bool | None
    attempts: int = 0
    passed: int = 0
    dollars: float = 0.0  # theirs, with the escalations on the same ticket that followed

    @property
    def label(self) -> str:
        """``Sonnet``, ``Qwen after Copilot's direction``, ``Qwen alone``: the model's name
        without its version (``local-qwen3.6-35b-a3b`` → ``Qwen``)."""
        name = self.agent
        for prefix in (queries.LEAD_PREFIX, "local-", "ollama-"):
            name = name.removeprefix(prefix)
        name = m[0] if (m := _MODEL_NAME.match(name)) else name
        name = name[:1].upper() + name[1:]
        if self.directed is None:
            return name
        return f"{name} after Copilot's direction" if self.directed else f"{name} alone"


@dataclass(frozen=True)
class Fall:
    """Claude's weekly meter falling back before its reset (F469 D1)."""

    at: datetime  # the first lower reading's time
    before: float  # the share used
    after: float


@dataclass(frozen=True)
class ClaudeWeek:
    """The developer tickets Claude took as it had room (ADR 66), over its own week: the seven
    days up to its reset (F454 D1, D2)."""

    tickets: int
    merged: int
    dollars: float
    unused: float  # at most: the share left at the last reading
    read_at: datetime  # that reading's time
    resets_at: datetime
    full_since: datetime | None = None  # when it ran out; None for a week that didn't
    falls: tuple[Fall, ...] = ()  # in time order


@dataclass(frozen=True)
class Steering:
    """Who had the ideas of one week (F456 D1 to D5): the cards first planted in it, the owner's
    own against the factory's suggestions, and what the owner did with those."""

    own: int = 0
    suggested: dict[str, int] = field(default_factory=dict)  # new cards, by where the idea came
    clean_ups: int = 0  # of the suggested, the cards gathering reviews' `Simpler:` lines
    clean_up_lines: int = 0  # the lines those held at the week's end
    edited: int = 0  # suggestions planted in the week in the owner's words
    turned_down: int = 0  # ideas whose latest answer, a turn-down, is of the week

    @property
    def new(self) -> int:
        return self.own + sum(self.suggested.values())


@dataclass(frozen=True)
class Week:
    """One week's numbers, by agent or role where named; ``previous`` is the week before,
    with no ``previous`` of its own."""

    monday: date
    milestones_done: int = 0
    merged: dict[str, int] = field(default_factory=dict)  # by agent
    dollars: dict[str, float] = field(default_factory=dict)  # Claude's, by role
    hours: dict[str, float] = field(default_factory=dict)  # by agent
    attempts: dict[str, int] = field(default_factory=dict)  # developer attempts, by agent
    passed: dict[str, int] = field(default_factory=dict)  # of those, passed, by agent
    timeouts: int = 0
    escalations: int = 0
    savings: float = 0.0  # net dollars
    jobs: int = 0  # every job started in the week, whatever its role or agent
    last_attempts: list[LastAttempts] = field(default_factory=list)  # by label
    previous: Week | None = None
    owner: OwnerTime | None = None  # None before the first owner_requests row's week (F86)
    # The lead tickets first started in the week, by agent and band (F179 D7). Only ``week``
    # fills it, for the report's brief: the page shows none, and ``lead_split`` reads the jobs
    # for each ticket, which the page may not (F59 D10).
    lead: list[queries.LeadRow] = field(default_factory=list)
    # The faults reviews found in the tickets merged in the week, by who wrote them; filled as
    # ``lead`` is.
    faults: dict[str, Quality] = field(default_factory=dict)
    # Filled by the report's brief only, on the whole factory's numbers (F454 D2): Claude's
    # allowance is shared, so no project has it. None with no reading for that week's reset.
    claude: ClaudeWeek | None = None
    # Filled by the report's brief only (F456 D5), for every scope: the page shows none.
    steering: Steering | None = None

    @property
    def rate(self) -> float | None:
        """The developers' pass rate, or None in a week with no developer attempt."""
        attempts = sum(self.attempts.values())
        return sum(self.passed.values()) / attempts if attempts else None


def monday_of(moment: datetime) -> date:
    """The Monday of ``moment``'s week, in the machine's local time (D2)."""
    day = moment.astimezone().date()
    return day - timedelta(days=day.weekday())


def _rows(conn: sqlite3.Connection, sql: str, projects: Sequence[str]) -> list[sqlite3.Row]:
    """``sql``'s rows for the named projects; ``sql`` ends in ``p.name IN``."""
    if not projects:
        return []
    marks = ",".join("?" * len(projects))
    return conn.execute(f"{sql} ({marks})", list(projects)).fetchall()


def _every_job(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Every job in the database by id, with its run's project's name as ``project``: the
    page's one read of the jobs (F59 D10), which every number of every week comes from."""
    return conn.execute(
        "SELECT j.*, p.name AS project FROM jobs j LEFT JOIN runs r ON r.id = j.run_id"
        " LEFT JOIN projects p ON p.id = r.project_id ORDER BY j.id"
    ).fetchall()


def _started(every: Sequence[sqlite3.Row], projects: Sequence[str]) -> list[sqlite3.Row]:
    """``every``'s started jobs of the named projects, by id."""
    return [j for j in every if j["started"] is not None and j["project"] in projects]


def _jobs(conn: sqlite3.Connection, projects: Sequence[str]) -> list[sqlite3.Row]:
    return _started(_every_job(conn), projects)


def _by_week(rows: Sequence[sqlite3.Row], column: str) -> dict[date, list[sqlite3.Row]]:
    """``rows`` by the Monday of their ``column``'s time, each week's in ``rows``' order."""
    found: dict[date, list[sqlite3.Row]] = defaultdict(list)
    for row in rows:
        found[monday_of(queries._time(row[column]))].append(row)
    return found


def _last_attempts(
    by_ticket: dict[int, list[sqlite3.Row]], week: list[sqlite3.Row]
) -> list[LastAttempts]:
    """The ``week``'s last attempts by who took them (ADR 58 item 7), with every job of the
    projects ``by_ticket`` in time order. A local agent's counts as directed when the job on its
    ticket just before it, stopped last attempts aside, is a Copilot ``direction``; its dollars
    take the ``escalation`` jobs on the ticket after it, up to the ticket's next last attempt. A
    stopped one adds its dollars and no attempt; a group with neither is left out."""
    groups: dict[tuple[str, bool | None], LastAttempts] = {}
    for job in week:
        if job["role"] != "last-attempt":
            continue
        ticket = by_ticket[job["ticket_id"]]
        at = next(i for i, j in enumerate(ticket) if j["id"] == job["id"])
        directed: bool | None = None
        if not queries.is_claude(job["agent"]):
            before = next(
                (
                    j
                    for j in reversed(ticket[:at])
                    if j["role"] != "last-attempt" or queries.is_developer_attempt(j)
                ),
                None,
            )
            directed = bool(
                before
                and before["role"] == "direction"
                and str(before["agent"]).startswith("copilot-")
            )
        dollars = queries.dollars(job)
        for later in ticket[at + 1 :]:
            if later["role"] == "last-attempt":
                break
            if later["role"] == "escalation":
                dollars += queries.dollars(later)
        key = (job["agent"], directed)
        group = groups.get(key, LastAttempts(job["agent"], directed))
        attempted = queries.is_developer_attempt(job)
        groups[key] = replace(
            group,
            attempts=group.attempts + int(attempted),
            passed=group.passed + int(attempted and job["outcome"] == "passed"),
            dollars=group.dollars + dollars,
        )
    return sorted((g for g in groups.values() if g.attempts or g.dollars), key=lambda g: g.label)


@dataclass(frozen=True)
class _Press:
    at: datetime
    project: str
    kind: str
    subject: str | None
    minutes: float
    sitting: int


@dataclass(frozen=True)
class _Book:
    """Everything the weeks of some projects need, read once and bucketed by ``monday_of``
    (F59 D10); nothing is kept after the call that built it (D1)."""

    jobs: dict[date, list[sqlite3.Row]]  # the projects' jobs, by the week they started in
    by_ticket: dict[int, list[sqlite3.Row]]  # the projects' jobs by ticket, in time order
    milestones: dict[date, list[sqlite3.Row]]  # by the week they ended in
    savings: dict[tuple[str, str], float]  # net, by (project, key)
    presses: dict[date, list[_Press]]  # the projects' own, by week
    first: date | None  # the Monday of the first press of any project's
    titles: dict[tuple[str, str], str]
    waited: dict[date, list[float]]  # hours, by the week the item was resolved in


def _book(conn: sqlite3.Connection, projects: Sequence[str], every: Sequence[sqlite3.Row]) -> _Book:
    """``projects``' book, with ``every`` job in the database (``_every_job``)."""
    jobs = _started(every, projects)
    by_ticket: dict[int, list[sqlite3.Row]] = defaultdict(list)
    for job in sorted(jobs, key=lambda j: queries._time(j["started"])):
        by_ticket[job["ticket_id"]].append(job)
    milestones = _rows(
        conn,
        "SELECT m.key, p.name AS project, m.ended, m.state, m.title FROM milestones m"
        " JOIN projects p ON p.id = m.project_id WHERE m.ended IS NOT NULL AND p.name IN",
        projects,
    )
    savings = queries.savings_by_milestone(
        conn, every, [(m["project"], m["key"]) for m in milestones]
    )
    pressed = _presses(conn)
    presses: dict[date, list[_Press]] = defaultdict(list)
    for press in pressed:
        if press.project in projects:
            presses[monday_of(press.at)].append(press)
    waited: dict[date, list[float]] = defaultdict(list)
    for row in _rows(
        conn,
        "SELECT i.created, i.resolved FROM owner_items i JOIN projects p ON p.id = i.project_id"
        " WHERE i.created IS NOT NULL AND i.resolved IS NOT NULL AND p.name IN",
        projects,
    ):
        resolved = queries._time(row["resolved"])
        took = (resolved - queries._time(row["created"])).total_seconds() / 3600
        waited[monday_of(resolved)].append(took)
    return _Book(
        jobs=_by_week(jobs, "started"),
        by_ticket=by_ticket,
        milestones=_by_week(milestones, "ended"),
        savings={key: found.net for key, found in savings.items()},
        presses=presses,
        first=monday_of(pressed[0].at) if pressed else None,
        titles=_card_titles(conn, projects),
        waited=waited,
    )


def _numbers(book: _Book, monday: date) -> Week:
    jobs = book.jobs.get(monday, [])
    milestones = book.milestones.get(monday, [])
    merged: dict[str, int] = defaultdict(int)
    dollars: dict[str, float] = defaultdict(float)
    hours: dict[str, float] = defaultdict(float)
    attempts: dict[str, int] = defaultdict(int)
    passed: dict[str, int] = defaultdict(int)
    for job in jobs:
        agent = job["agent"]
        if job["outcome"] == "passed" and job["role"] in MERGING_ROLES:
            merged[agent] += 1
        if queries.is_claude(agent):
            dollars[job["role"]] += queries.dollars(job)
        if job["ended"]:
            took = queries._time(job["ended"]) - queries._time(job["started"])
            hours[agent] += took.total_seconds() / 3600
        if queries.is_developer_attempt(job):
            attempts[agent] += 1
            passed[agent] += int(job["outcome"] == "passed")
    return Week(
        monday=monday,
        milestones_done=len(milestones),
        merged=dict(merged),
        dollars=dict(dollars),
        hours=dict(hours),
        attempts=dict(attempts),
        passed=dict(passed),
        timeouts=sum(j["outcome"] == "timeout" for j in jobs),
        escalations=sum(j["role"] == "escalation" for j in jobs),
        savings=sum(book.savings[(m["project"], m["key"])] for m in milestones),
        jobs=len(jobs),
        last_attempts=_last_attempts(book.by_ticket, jobs),
    )


def _presses(conn: sqlite3.Connection) -> list[_Press]:
    """Every project's actions in time order, as datetimes (offsets differ between rows), each
    with its minutes and its sitting's number (F86 D2)."""
    rows = conn.execute(
        "SELECT o.kind, o.subject, o.created, p.name AS project FROM owner_requests o"
        " JOIN projects p ON p.id = o.project_id"
    ).fetchall()
    timed = sorted(((queries._time(r["created"]), r) for r in rows), key=lambda pair: pair[0])
    found: list[_Press] = []
    last: datetime | None = None
    sitting = 0
    for at, row in timed:
        if last is not None and at - last < SITTING_GAP:
            minutes = (at - last).total_seconds() / 60
        else:
            sitting += 1
            minutes = FIRST_MINUTES
        last = at
        found.append(_Press(at, row["project"], row["kind"], row["subject"], minutes, sitting))
    return found


def _card_titles(conn: sqlite3.Connection, projects: Sequence[str]) -> dict[tuple[str, str], str]:
    """Each project's card titles by short key (``f158`` for ``f158-milestones-…``)."""
    titles: dict[tuple[str, str], str] = {}
    for row in _rows(
        conn,
        "SELECT m.key, m.title, p.name AS project FROM milestones m"
        " JOIN projects p ON p.id = m.project_id WHERE m.title IS NOT NULL AND p.name IN",
        projects,
    ):
        matched = _CARD_KEY.match(row["key"])
        if matched:
            titles.setdefault((row["project"], matched.group(1)), row["title"])
    return titles


def _owner_week(book: _Book, monday: date) -> OwnerTime:
    """The owner's time in one week, with no week before (F86 D2–D4); the hours each item
    resolved in the week waited for them are ``book.waited``'s."""
    mine = book.presses.get(monday, [])
    titles = book.titles
    actions: dict[str, int] = defaultdict(int)
    cards: dict[tuple[str | None, str | None], float] = defaultdict(float)
    for press in mine:
        actions[press.kind] += 1
        matched = _CARD_KEY.match(press.subject or "")
        if press.kind == "plant":
            cards[(None, PLANTING)] += press.minutes
        elif matched:
            cards[(press.project, matched.group(1))] += press.minutes
        else:
            cards[(None, STEERING)] += press.minutes
    by_card = [
        CardTime(key, project, titles.get((project, key), key), minutes)
        if project is not None and key is not None
        else CardTime(None, None, key or STEERING, minutes)
        for (project, key), minutes in cards.items()
    ]
    waited = book.waited.get(monday, [])
    return OwnerTime(
        hours=sum(p.minutes for p in mine) / 60,
        sittings=len({p.sitting for p in mine}),
        days=len({p.at.astimezone().date() for p in mine}),
        actions=dict(actions),
        by_card=sorted(by_card, key=lambda c: c.minutes, reverse=True),
        waited_hours=median(waited) if waited else None,
        waited_items=len(waited),
    )


def owner_time(conn: sqlite3.Connection, projects: list[str], monday: date) -> OwnerTime:
    """The owner's time in the week starting on ``monday`` for ``projects`` (F86 D5), with the
    week before's hours and wait. Sittings are found over every project's actions together;
    each action's minutes count for its own project, so a sitting can split between them."""
    return _owner_time(_book(conn, projects, _every_job(conn)), monday)


def _owner_time(book: _Book, monday: date) -> OwnerTime:
    now = _owner_week(book, monday)
    before = monday - timedelta(days=7)
    if book.first is None or before < book.first:
        return now
    then = _owner_week(book, before)
    return replace(now, hours_before=then.hours, waited_hours_before=then.waited_hours)


def _lead(conn: sqlite3.Connection, projects: Sequence[str], monday: date) -> list[queries.LeadRow]:
    """``queries.lead_split`` over the week of ``monday``, the projects' rows added up by band
    and agent; each project's would-have is at its own Opus's price (F179 D2)."""
    start, after = (
        datetime.combine(day, time()).astimezone() for day in (monday, monday + timedelta(days=7))
    )
    end = after - timedelta(microseconds=1)  # lead_split's end is part of its span
    found: dict[tuple[str, str], queries.LeadRow] = {}
    for project in projects:
        for row in queries.lead_split(conn, project, start=start.isoformat(), end=end.isoformat()):
            key = (row.band, row.agent)
            sums = found.get(key, queries.LeadRow(*key))
            found[key] = replace(
                sums,
                tickets=sums.tickets + row.tickets,
                merged=sums.merged + row.merged,
                first_time=sums.first_time + row.first_time,
                step_ups=sums.step_ups + row.step_ups,
                dollars=round(sums.dollars + row.dollars, 2),
                would_have=round(sums.would_have + row.would_have, 2),
                saved=round(sums.saved + row.saved, 2),
                reviewed=sums.reviewed + row.reviewed,
                should_fix=sums.should_fix + row.should_fix,
                blocking=sums.blocking + row.blocking,
            )
    return [found[key] for key in sorted(found)]


def _faults(conn: sqlite3.Connection, projects: Sequence[str], monday: date) -> dict[str, Quality]:
    return by_agent(t for t in reviewed(conn, projects) if monday_of(t.merged) == monday)


def _with_brief(conn: sqlite3.Connection, projects: Sequence[str], week: Week) -> Week:
    """``week`` with what only the report's brief needs."""
    return replace(
        week,
        lead=_lead(conn, projects, week.monday),
        faults=_faults(conn, projects, week.monday),
    )


def claude_week(conn: sqlite3.Connection, monday: date) -> ClaudeWeek | None:
    """Claude's week that resets in the week after ``monday``'s, over every project (F454 D1,
    D2), or None with no reading for that reset. The unused share is the last reading's, not the
    highest: the meter can fall within a week. A spent week goes on being read, so when it ran out
    is the first of its last readings in a row at ``SPENT``. A fall is a reading at least
    ``allowance.ROOM`` under the one before it (F469 D1). Times are compared as datetimes."""
    start = datetime.combine(monday + timedelta(days=7), time()).astimezone()
    end = datetime.combine(monday + timedelta(days=14), time()).astimezone()
    readings = [
        (queries._time(r["at"]), queries._time(r["resets_at"]), float(r["value"]))
        for r in conn.execute(
            "SELECT at, resets_at, value FROM usage_events WHERE kind = 'reading'"
            " AND \"window\" = 'seven_day' AND agent LIKE ? AND value IS NOT NULL"
            " AND resets_at IS NOT NULL",
            (f"{queries.LEAD_PREFIX}%",),
        )
    ]
    before = [r for r in readings if start <= r[1] < end and r[0] < r[1]]
    if not before:
        return None
    read_at, resets_at, used = max(before)
    own = sorted((at, value) for at, reset, value in before if reset == resets_at)
    full_since = None
    for at, value in reversed(own):
        if value < SPENT:
            break
        full_since = at
    falls = tuple(
        Fall(at, was, value)
        for (_, was), (at, value) in pairwise(own)
        if was - value >= allowance.ROOM - allowance.EPS
    )
    taken = [
        j
        for j in _every_job(conn)
        if allowance.AS_ROOM in (j["routing_reason"] or "")
        and j["started"] is not None
        and resets_at - allowance.WEEK <= queries._time(j["started"]) < resets_at
    ]
    return ClaudeWeek(
        tickets=len({j["ticket_id"] for j in taken}),
        merged=len(
            {
                j["ticket_id"]
                for j in taken
                if j["outcome"] == "passed" and j["role"] in MERGING_ROLES
            }
        ),
        dollars=sum(queries.dollars(j) for j in taken),
        unused=max(0.0, 1 - used),
        read_at=read_at,
        resets_at=resets_at,
        full_since=full_since,
        falls=falls,
    )


def week(conn: sqlite3.Connection, projects: list[str], monday: date) -> Week:
    """The week starting on ``monday`` for ``projects``, with the week before; ``owner`` is
    None for a week before the owner's actions were first recorded."""
    found = _week(_book(conn, projects, _every_job(conn)), monday)
    before = found.previous
    if before is not None:
        before = _with_brief(conn, projects, before)
    return replace(_with_brief(conn, projects, found), previous=before)


def _week(book: _Book, monday: date) -> Week:
    previous = _numbers(book, monday - timedelta(days=7))
    recorded = book.first is not None and monday >= book.first
    owner = _owner_time(book, monday) if recorded else None
    return replace(_numbers(book, monday), previous=previous, owner=owner)


def weeks(conn: sqlite3.Connection, projects: list[str]) -> list[date]:
    """Every Monday from the first job's week to this one, newest first."""
    return _mondays(_jobs(conn, projects))


def _mondays(jobs: Sequence[sqlite3.Row]) -> list[date]:
    """``weeks`` over the projects' started ``jobs``."""
    started = [queries._time(j["started"]) for j in jobs]
    if not started:
        return []
    monday, last = monday_of(min(started)), monday_of(datetime.now(UTC))
    found = []
    while monday <= last:
        found.append(monday)
        monday += timedelta(days=7)
    return found[::-1]


def series(conn: sqlite3.Connection, projects: list[str]) -> list[Week]:
    """``weeks``' weeks with their numbers, oldest first, from one read of each table (F59
    D10): the same ``Week``s as ``week`` gives one by one, but for ``lead``, left empty."""
    every = _every_job(conn)
    return _series(_book(conn, projects, every), _started(every, projects))


def _series(book: _Book, jobs: Sequence[sqlite3.Row]) -> list[Week]:
    """``book``'s weeks from the first of the projects' started ``jobs``."""
    return [_week(book, monday) for monday in reversed(_mondays(jobs))]


@dataclass(frozen=True)
class ProjectWeek:
    """One project's week: merged tickets, dollars, hours, signed-off milestones, and share."""

    name: str
    merged: int = 0
    dollars: float = 0.0
    hours: float = 0.0
    signed_off: list[tuple[str, str, str, str]] = field(
        default_factory=list
    )  # (short_key, title, full_key, project)
    share: int = 0


@dataclass(frozen=True)
class WhoRow:
    """Who did what in a week: one agent's jobs of one role."""

    agent: str
    role: str
    jobs: int = 0
    passed: int = 0
    hours: float = 0.0
    dollars: float = 0.0


def who_did_what(conn: sqlite3.Connection, projects: list[str], monday: date) -> list[WhoRow]:
    """The week's jobs by agent and role, most dollars first, then by agent and role; a
    running job counts, with no hours yet."""
    return _who(_by_week(_jobs(conn, projects), "started").get(monday, []))


def _who(jobs: Sequence[sqlite3.Row]) -> list[WhoRow]:
    """``who_did_what`` over the week's ``jobs``: most dollars first, then by agent and role."""
    rows: dict[tuple[str, str], WhoRow] = {}
    for job in jobs:
        key = (job["agent"], job["role"])
        row = rows.get(key, WhoRow(*key))
        hours = 0.0
        if job["ended"]:
            took = queries._time(job["ended"]) - queries._time(job["started"])
            hours = took.total_seconds() / 3600
        rows[key] = replace(
            row,
            jobs=row.jobs + 1,
            passed=row.passed + int(job["outcome"] == "passed"),
            hours=row.hours + hours,
            dollars=row.dollars + queries.dollars(job),
        )
    return sorted(rows.values(), key=lambda r: (-r.dollars, r.agent, r.role))


def _by_project(book: _Book, projects: list[str], monday: date) -> list[ProjectWeek]:
    """One project's week from ``book``: merged, dollars, hours, signed-off milestones, and share.

    A job counts in the week of its ``started``, a milestone in the week of its ``ended``.
    Most merged first, then by name. A project with no job and nothing signed off that week
    is left out. ``share`` is its ``merged`` over every listed project's, as a whole percent.
    """
    if not projects:
        return []

    jobs = book.jobs.get(monday, [])
    milestones = book.milestones.get(monday, [])

    # Total merged across all listed projects (for share calculation)
    total_merged = sum(
        1 for job in jobs if job["outcome"] == "passed" and job["role"] in MERGING_ROLES
    )

    # Group jobs by project
    jobs_by_project: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for job in jobs:
        jobs_by_project[job["project"]].append(job)

    # Group milestones by project
    milestones_by_project: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for m in milestones:
        milestones_by_project[m["project"]].append(m)

    # Build results per project
    results: list[ProjectWeek] = []
    for project in projects:
        proj_jobs = jobs_by_project.get(project, [])
        proj_milestones = milestones_by_project.get(project, [])

        # Count merged (a passed job of a role in MERGING_ROLES)
        merged = sum(
            1 for job in proj_jobs if job["outcome"] == "passed" and job["role"] in MERGING_ROLES
        )

        # Claude's dollars
        dollars = sum(queries.dollars(job) for job in proj_jobs if queries.is_claude(job["agent"]))

        # Every agent's hours
        hours = 0.0
        for job in proj_jobs:
            if job["ended"]:
                started = queries._time(job["started"])
                ended = queries._time(job["ended"])
                hours += (ended - started).total_seconds() / 3600

        # Signed-off milestones: (short_key, title, full_key, project), oldest first
        signed_off: list[tuple[str, str, str, str]] = []
        for m in sorted(
            (m for m in proj_milestones if m["state"] == "done"),
            key=lambda x: queries._time(x["ended"]),
        ):
            short_key = m["key"].upper()
            matched = _CARD_KEY.match(m["key"])
            if matched:
                short_key = matched.group(1).upper()
            title = m["title"] or m["key"]
            signed_off.append((short_key, title, m["key"], m["project"]))

        # Skip projects with no work and nothing signed off
        if not proj_jobs and not signed_off:
            continue

        # Share as whole percent
        share = round(merged / total_merged * 100) if total_merged else 0

        results.append(
            ProjectWeek(
                name=project,
                merged=merged,
                dollars=round(dollars, 2),
                hours=round(hours, 1),
                signed_off=signed_off,
                share=share,
            )
        )

    # Sort: most merged first, then by name
    results.sort(key=lambda pw: (-pw.merged, pw.name))
    return results


def by_project(conn: sqlite3.Connection, projects: list[str], monday: date) -> list[ProjectWeek]:
    """One project's week: merged, dollars, hours, signed-off milestones, and share.

    A job counts in the week of its ``started``, a milestone in the week of its ``ended``.
    Most merged first, then by name. A project with no job and nothing signed off that week
    is left out. ``share`` is its ``merged`` over every listed project's, as a whole percent.
    """
    book = _book(conn, projects, _every_job(conn))
    return _by_project(book, projects, monday)


REPORTS = Path(".softfield") / "reports"  # the written reports, in the factory's own repo (D5)
WHOLE_FACTORY = "The whole factory"  # the read's first section, as the weekly job names it (D5)
