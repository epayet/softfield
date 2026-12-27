"""Week numbers for the reports page (F59 D2, D3), with the owner's time (F86).

Plain functions over a read-only connection that return data, never text. A week runs from
Monday 00:00 to the next Monday 00:00 in the machine's local time; a job counts in the week
its ``started`` falls in, a milestone in the week of its ``ended``.
"""

from __future__ import annotations

import contextlib
import re
import sqlite3
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from statistics import median
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import queries
from factory_dashboard.app import render
from factory_dashboard.queries import pct, usd
from factory_dashboard.web import Db, Now, Project
from runner import allowance, memory, metrics
from runner.config import factorys_own

if TYPE_CHECKING:  # plates.py imports the runner, which imports this module
    from factory_dashboard.plates import Idea

router = APIRouter()

MERGING_ROLES = ("developer", "last-attempt", "lead-ticket")  # a `passed` one merged a ticket

SITTING_GAP = timedelta(minutes=20)  # F86 D2: a gap this long or longer starts a sitting
FIRST_MINUTES = 5.0  # F86 D2: the reading before a sitting's first press
SPENT = 0.99  # F454: Claude's week has run out from here; some weeks end on 99%, not 100%
PLANTING = "Planting"
STEERING = "Steering the line"
_CARD_KEY = re.compile(r"([a-z]+\d+)(?:-|$)")  # `f158-milestones-…` → f158, `m1` → m1
_MODEL_NAME = re.compile(r"[A-Za-z]+")  # `qwen3.6-35b-a3b` → qwen

# The factory's registered project name (the one whose repo holds runner/loop.py)
_FACTORY_NAME = "softfield"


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
    # Filled by the report's brief only, on the whole factory's numbers (F454 D2): Claude's
    # allowance is shared, so no project has it. None with no reading for that week's reset.
    claude: ClaudeWeek | None = None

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


def claude_week(conn: sqlite3.Connection, monday: date) -> ClaudeWeek | None:
    """Claude's week that resets in the week after ``monday``'s, over every project (F454 D1,
    D2), or None with no reading for that reset. The unused share is the last reading's, not the
    highest: the meter can fall within a week. A spent week goes on being read, so when it ran out
    is the first of its last readings in a row at ``SPENT``. Times are compared as datetimes."""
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
    full_since = None
    for at, _, value in sorted((r for r in before if r[1] == resets_at), reverse=True):
        if value < SPENT:
            break
        full_since = at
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
    )


def week(conn: sqlite3.Connection, projects: list[str], monday: date) -> Week:
    """The week starting on ``monday`` for ``projects``, with the week before; ``owner`` is
    None for a week before the owner's actions were first recorded."""
    found = _week(_book(conn, projects, _every_job(conn)), monday)
    before = found.previous
    if before is not None:
        before = replace(before, lead=_lead(conn, projects, before.monday))
    return replace(found, lead=_lead(conn, projects, monday), previous=before)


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


# --- a new report on the desk (f59-14, F59 D14) -------------------------------------------


def unread_reports(conn: sqlite3.Connection) -> set[tuple[str, str]]:
    """The (project, Monday) of every open ``report`` item the owner hasn't opened: one with a
    ``read_report`` waiting for the runner is opened already."""
    from runner.planner_job import REPORT_ITEM  # planner_job.py imports this module
    from runner.requests import READ_REPORT

    rows = conn.execute(
        "SELECT p.name, i.subject FROM owner_items i JOIN projects p ON p.id = i.project_id"
        " WHERE i.kind = ? AND i.resolved IS NULL AND NOT EXISTS (SELECT 1 FROM owner_requests r"
        " WHERE r.project_id = i.project_id AND r.kind = ? AND r.subject = i.subject"
        " AND r.done IS NULL)",
        (REPORT_ITEM, READ_REPORT),
    ).fetchall()
    return {(row[0], row[1]) for row in rows}


# --- the Reports page (f59-02, F59 D4, D5, D7) -------------------------------------------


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


@dataclass(frozen=True)
class Block:
    """A piece of the lead's read: ``p`` a paragraph, ``li`` a list item, ``h`` a heading,
    ``idea`` a quoted line (D7), ``memory`` a quoted memory line (F180 D1)."""

    kind: str
    text: str


def read_blocks(text: str, heading: str) -> list[Block] | None:
    """The ``## heading`` section of a written report (D5) in blocks, or None without one.
    Lines next to each other make one paragraph; ``>`` lines are ideas, one each, but a
    memory line is ``memory``."""
    lines = text.splitlines()
    try:
        at = next(i for i, line in enumerate(lines) if line.strip() == f"## {heading}")
    except StopIteration:
        return None
    blocks: list[Block] = []
    paragraph: list[str] = []

    def close() -> None:
        if paragraph:
            blocks.append(Block("p", " ".join(paragraph)))
            paragraph.clear()

    for raw in lines[at + 1 :]:
        line = raw.strip()
        if line.startswith("## "):
            break
        if line.startswith("#"):
            close()
            blocks.append(Block("h", line.lstrip("#").strip()))
        elif line.startswith(">"):
            close()
            kind = "memory" if memory.suggestions(line, "") else "idea"
            blocks.append(Block(kind, line[1:].strip()))
        elif (bullet := re.match(r"(?:[-*]|\d+\.)\s+(.*)", line)) is not None:
            close()
            blocks.append(Block("li", bullet.group(1)))
        elif line:
            paragraph.append(line)
        else:
            close()
    close()
    return blocks


def read_memories(text: str, heading: str, monday: date) -> list[memory.Suggestion]:
    """The memory lines of the ``## heading`` section, in order, with the ids
    ``memory.waiting`` gives them: numbered across the whole file."""
    lines = text.splitlines()
    at = next((i for i, line in enumerate(lines) if line.strip() == f"## {heading}"), None)
    if at is None:
        return []
    end = next(
        (i for i in range(at + 1, len(lines)) if lines[i].strip().startswith("## ")), len(lines)
    )
    source = f"report-{monday.isoformat()}"
    before = len(memory.suggestions("\n".join(lines[:at]), source))
    count = len(memory.suggestions("\n".join(lines[at:end]), source))
    return memory.suggestions(text, source)[before : before + count]


def ideas_from_read(
    blocks: list[Block],
    scope: str | None,
    conn: sqlite3.Connection,
    monday: date,
) -> list[Idea]:
    """Ideas from the read's section for ``scope``, each with its state from
    ``owner_requests``. Ideas under "Ideas for the factory" target the factory's
    own project; under "Ideas for <project>", that project."""
    from factory_dashboard.plates import Idea
    from factory_dashboard.sheet import _update_idea_states

    heading = f"Ideas for {scope}" if scope else "Ideas for the factory"
    at = next((i for i, b in enumerate(blocks) if b.kind == "h" and b.text == heading), None)
    if at is None:
        return []
    idea_blocks: list[tuple[str, str]] = []  # (project, text)
    for block in blocks[at + 1 :]:
        if block.kind == "h":
            break
        if block.kind == "idea":
            idea_blocks.append((scope or _FACTORY_NAME, block.text))
    if not idea_blocks:
        return []
    factory: str | None = None
    ideas: list[Idea] = []
    for n, (project, text) in enumerate(idea_blocks, 1):
        if factory is None:
            factory = queries._factory_project(conn, _FACTORY_NAME)
        target = factory if project == _FACTORY_NAME else project
        ideas.append(
            Idea(
                id=f"report-{monday.isoformat()}/{n}",
                text=text,
                area="factory" if project == _FACTORY_NAME else "product",
                project=target,
                state="plant",
                card=None,
                said=None,
            )
        )
    return _update_idea_states(conn, ideas)


REPORTS = Path(".softfield") / "reports"  # the written reports, in the factory's own repo (D5)
WHOLE_FACTORY = "The whole factory"  # the read's first section, as the weekly job names it (D5)
NO_READ = "No read for this week: numbers only"
ROLE_NAMES = {
    "planner": "Planning replies",
    "lead-ticket": "Lead tickets",
    "review": "Reviews",
    "escalation": "Escalations",
    "checkpoint": "Checkpoints",
    "direction": "Directions",
    "developer": "Developer attempts",
    "last-attempt": "Last attempts",
    "report": "Weekly reports",
    "narrative": "Narratives",
    "setup": "Setups",
}


def factory_repo(conn: sqlite3.Connection) -> Path | None:
    """The factory's own project's repo (F164 D2): the registered one that holds
    ``runner/loop.py`` and ``factory_dashboard/app.py``; None without one."""
    for row in conn.execute("SELECT repo FROM projects WHERE repo IS NOT NULL").fetchall():
        with contextlib.suppress(OSError, ValueError):
            repo = Path(row["repo"])
            if factorys_own(repo):
                return repo
    return None


@dataclass(frozen=True)
class Tile:
    """One of The week in numbers: its number and what it was the week before."""

    key: str
    label: str
    value: str
    before: str


def _day(day: date) -> str:
    """``19 Oct``."""
    return f"{day.day} {day:%b}"


def _days(monday: date) -> str:
    """``19 to 25 Oct``, ``28 Sep to 4 Oct``."""
    sunday = monday + timedelta(days=6)
    first = str(monday.day) if monday.month == sunday.month else _day(monday)
    return f"{first} to {_day(sunday)}"


def _rate(numbers: Week) -> str:
    return "no attempts" if numbers.rate is None else pct(numbers.rate * 100)


# Each tile's number in a week, by the tile's key, None in a week that has none: what the tile
# says and what its line draws (F59 D12).
TILE_NUMBERS: dict[str, Callable[[Week], float | None]] = {
    "milestones": lambda w: w.milestones_done,
    "merged": lambda w: sum(w.merged.values()),
    "dollars": lambda w: sum(w.dollars.values()),
    "passed": lambda w: w.rate,
    "timeouts": lambda w: w.timeouts,
    "escalations": lambda w: w.escalations,
    "savings": lambda w: w.savings,
    "owner-hours": lambda w: w.owner.hours if w.owner else None,
    "owner-waited": lambda w: w.owner.waited_hours if w.owner else None,
}

LINE_HEIGHT = 30  # px, as .spark in dashboard.css
LINE_EDGE = 4  # px kept free above and below a line, for the shown week's square
LINE_SIDE = 3.0  # % kept free left and right


@dataclass(frozen=True)
class Line:
    """A tile's number over the weeks, ready to draw: x in % of the width, y in px down."""

    runs: list[str]  # the points of each run of weeks with a number: a gap parts two runs
    x: float  # the shown week's square
    y: float
    zero: float  # where 0 is
    hollow: bool  # the shown week has no number: its square stands on 0, empty


def _line(values: Sequence[float | None], at: int) -> Line:
    """``values`` (oldest first) as a line, with the one ``at`` marked."""
    known = [v for v in values if v is not None]
    low, high = min([0.0, *known]), max([0.0, *known])
    span = (high - low) or 1.0
    step = (100 - 2 * LINE_SIDE) / max(len(values) - 1, 1)

    def x(n: int) -> float:
        return round(LINE_SIDE + n * step, 1)

    def y(value: float) -> float:
        room = LINE_HEIGHT - 2 * LINE_EDGE
        return round(LINE_HEIGHT - LINE_EDGE - (value - low) / span * room, 1)

    runs: list[list[tuple[float, float]]] = [[]]
    for n, value in enumerate(values):
        if value is not None:
            runs[-1].append((x(n), y(value)))
        elif runs[-1]:
            runs.append([])
    drawn = []
    for run in runs:
        if len(run) == 1:  # a week alone between two gaps: a short dash, a point draws nothing
            ((across, down),) = run
            run = [(round(across - 1, 1), down), (round(across + 1, 1), down)]
        if run:
            drawn.append(" ".join(f"{across},{down}" for across, down in run))
    marked = values[at]
    return Line(drawn, x(at), y(marked or 0.0), y(0.0), marked is None)


def tile_lines(numbers: Sequence[Week], shown: Week) -> dict[str, Line]:
    """Each tile's line over ``numbers`` (oldest first), by the tile's key, with the ``shown``
    week marked."""
    at = [w.monday for w in numbers].index(shown.monday)
    return {key: _line([of(w) for w in numbers], at) for key, of in TILE_NUMBERS.items()}


def tiles(shown: Week) -> list[Tile]:
    """The week in numbers, each with the week before's; a rate with no attempts says so."""
    before = shown.previous or Week(shown.monday - timedelta(days=7))

    def counted(label: str, key: str, said: Callable[[Any], str] = str) -> Tile:
        number = TILE_NUMBERS[key]
        return Tile(key, label, said(number(shown)), f"{said(number(before))} the week before")

    attempts = sum(shown.attempts.values())
    rate_before = f"{_rate(before)} the week before"
    passed = (
        f"{sum(shown.passed.values())} of {attempts} attempts · {rate_before}"
        if attempts
        else rate_before
    )
    return [
        counted("Milestones done", "milestones"),
        counted("Tickets merged", "merged"),
        counted("Claude's dollars", "dollars", usd),
        Tile("passed", "Developer attempts passed", _rate(shown), passed),
        counted("Timeouts", "timeouts"),
        counted("Escalations", "escalations"),
        counted("Saved by delegating", "savings", usd),
    ]


def _h(hours: float) -> str:
    """``11.5 h``."""
    return f"{hours:.1f} h"


def owner_tiles(shown: Week) -> list[Tile]:
    """The owner's two tiles at the end of The week in numbers (F86 D6): "Your time" and
    "Waited for you", each with the week before's; a week before the first press says so."""
    owner = shown.owner
    if owner is None:
        unrecorded = "not recorded"
        return [
            Tile("owner-hours", "Your time", unrecorded, "counted from your first press"),
            Tile("owner-waited", "Waited for you", unrecorded, "counted from your first press"),
        ]
    if owner.hours_before is None:
        hours_before = waited_before = "not recorded the week before"
    else:
        hours_before = f"{_h(owner.hours_before)} the week before"
        waited_before = (
            "nothing waited the week before"
            if owner.waited_hours_before is None
            else f"{_h(owner.waited_hours_before)} the week before"
        )
    if owner.waited_hours is None:
        waited, waited_said = "nothing waited", waited_before
    else:
        items = f"{owner.waited_items} item{'s' if owner.waited_items != 1 else ''}"
        waited, waited_said = _h(owner.waited_hours), f"median of {items} · {waited_before}"
    return [
        Tile("owner-hours", "Your time", _h(owner.hours), hours_before),
        Tile("owner-waited", "Waited for you", waited, waited_said),
    ]


def _minutes(minutes: float) -> str:
    """``38 min``, ``1 h 35``."""
    whole = round(minutes)
    return f"{whole} min" if whole < 60 else f"{whole // 60} h {whole % 60:02d}"


@dataclass(frozen=True)
class TimeRow:
    """One row of Where your time went: a card's key (None for Planting, Steering the line and
    Everything else), the project it's prefixed with, its title, minutes and bar width in %."""

    key: str | None
    project: str | None
    title: str
    minutes: str
    width: float
    rest: bool = False  # Everything else


def time_rows(owner: OwnerTime, prefix_other_than: str | None) -> list[TimeRow]:
    """The top 6 cards by minutes, then "Everything else" when there are more (F86 D6). A card
    of another project than ``prefix_other_than`` carries its project (F86 D3; None: none)."""
    top, rest = owner.by_card[:6], owner.by_card[6:]
    most = max((c.minutes for c in top), default=0) or 1
    rows = [
        TimeRow(
            c.key.upper() if c.key else None,
            c.project if prefix_other_than and c.project not in (None, prefix_other_than) else None,
            c.title,
            _minutes(c.minutes),
            round(c.minutes / most * 100, 1),
        )
        for c in top
    ]
    if rest:
        minutes = sum(c.minutes for c in rest)
        rows.append(
            TimeRow(
                None,
                None,
                f"Everything else · {len(rest)} more",
                _minutes(minutes),
                round(min(minutes / most, 1) * 100, 1),
                rest=True,
            )
        )
    return rows


def _role_rows(numbers: Week) -> list[tuple[str, float]]:
    """Claude's dollars by kind of job, most first."""
    rows = [(ROLE_NAMES.get(r, r), round(d, 2)) for r, d in numbers.dollars.items() if d >= 0.005]
    return sorted(rows, key=lambda row: (-row[1], row[0]))


# The graph of Week by week that draws each tile's number (F59 D19): where a tap on it goes.
TILE_GRAPHS = {
    "milestones": "report-finished",
    "merged": "report-finished",
    "dollars": "report-dollars",
    "passed": "report-attempts",
    "timeouts": "report-trouble",
    "escalations": "report-trouble",
    "savings": "report-savings",
    "owner-hours": "report-owner",
    "owner-waited": "report-owner",
}

DOLLAR_ROLES = ("planner", "lead-ticket", "review")  # report-dollars' own parts; the rest is one


def charts(numbers: list[Week], shown: Week) -> dict[str, dict[str, Any]]:
    """The graphs of Week by week (F59 D19), for charts.js, in the page's order. All but
    ``report-roles`` run over every week of ``numbers`` (``series``), with ``shown`` the place of
    the shown week in it (None when it is before the first one). A number a tile has comes from
    ``TILE_NUMBERS``; None is a week that has none."""
    over: dict[str, Any] = {
        "labels": [_day(w.monday) for w in numbers],
        "shown": next((n for n, w in enumerate(numbers) if w.monday == shown.monday), None),
    }

    def tile(key: str) -> list[float | None]:
        return [TILE_NUMBERS[key](w) for w in numbers]

    def role(name: str) -> list[float]:
        return [w.dollars.get(name, 0.0) for w in numbers]

    def hours(w: Week, claude: bool) -> float:
        return round(sum(h for a, h in w.hours.items() if queries.is_claude(a) == claude), 1)

    return {
        "report-finished": {**over, "merged": tile("merged"), "milestones": tile("milestones")},
        "report-dollars": {
            **over,
            "planning": role("planner"),
            "lead": role("lead-ticket"),
            "review": role("review"),
            "other": [
                sum(d for r, d in w.dollars.items() if r not in DOLLAR_ROLES) for w in numbers
            ],
            "total": tile("dollars"),
        },
        "report-roles": {"rows": _role_rows(shown)},
        "report-attempts": {
            **over,
            "passed": [sum(w.passed.values()) for w in numbers],
            "failed": [sum(w.attempts.values()) - sum(w.passed.values()) for w in numbers],
            # whole percents, rounded here as the tile's
            "rate": [None if r is None else round(r * 100) for r in tile("passed")],
        },
        "report-trouble": {
            **over,
            "timeouts": tile("timeouts"),
            "escalations": tile("escalations"),
        },
        "report-savings": {**over, "savings": tile("savings")},
        "report-hours": {
            **over,
            "local": [hours(w, False) for w in numbers],
            "claude": [hours(w, True) for w in numbers],
            # the owner's part (F86 D6); None for a week before their first press
            "owner": [None if h is None else round(h, 1) for h in tile("owner-hours")],
        },
        "report-owner": {**over, "hours": tile("owner-hours"), "waited": tile("owner-waited")},
    }


def _grouped(blocks: list[Block]) -> list[tuple[str, Any]]:
    """The read's blocks with list items gathered into one ``ul`` of their texts."""
    grouped: list[tuple[str, Any]] = []
    for block in blocks:
        if block.kind == "li" and grouped and grouped[-1][0] == "ul":
            grouped[-1][1].append(block.text)
        elif block.kind == "li":
            grouped.append(("ul", [block.text]))
        else:
            grouped.append((block.kind, block.text))
    return grouped


IN_SHORT = "In short"  # the read's section that shows open (F59 D15), as `prompts.REPORT` asks


def _folded(parts: list[tuple[str, Any]]) -> list[tuple[str, Any]]:
    """The read's grouped ``parts`` to read in a minute (F59 D15): In short's bullets are one
    ``short`` list, with no heading, and every other section but the ideas and Memory is one
    ``fold`` of (heading, count of bullets, parts). A read with no In short stays as it is."""
    if ("h", IN_SHORT) not in parts:
        return parts
    found: list[tuple[str, Any]] = []
    section: str | None = None  # the heading of the section being read
    inside: list[tuple[str, Any]] | None = None  # its fold's parts, None when it shows open
    for kind, value in parts:
        if kind == "h":
            section, inside = value, None
            if value == IN_SHORT:
                continue
            if value != "Memory" and not value.startswith("Ideas for "):
                inside = []
                found.append(("fold", (value, inside)))
                continue
        if inside is not None:
            inside.append((kind, value))
        else:
            found.append(("short" if section == IN_SHORT and kind == "ul" else kind, value))
    return [
        (kind, (value[0], sum(len(v) for k, v in value[1] if k == "ul"), value[1]))
        if kind == "fold"
        else (kind, value)
        for kind, value in found
    ]


def _page(
    request: Request,
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
    day: date | None,
    scope: str | None,
) -> HTMLResponse:
    from factory_dashboard import overview  # it imports the runner's modules, which import this

    every = overview.every_project(conn, project)
    name = scope if scope in every else None
    projects = [name] if name else every
    jobs = _every_job(conn)  # the page's one read of the jobs (F59 D10)
    mondays = _mondays(_started(jobs, every)) or [monday_of(now)]
    if day is None:
        day = mondays[1] if len(mondays) > 1 else mondays[0]
    elif day not in mondays:
        raise HTTPException(status_code=404, detail="No such week")
    book = _book(conn, projects, jobs)
    listed = [_week(book, m) for m in reversed(mondays)]  # the select box's weeks: the lines'
    shown = next(w for w in listed if w.monday == day)
    own_weeks = _mondays(_started(jobs, projects))  # a project's graphs start at its first job
    numbers = [w for w in listed if w.monday in own_weeks]

    def href(monday: date, scoped: str | None) -> str:
        query = {"project": project, **({"scope": scoped} if scoped else {})}
        return f"/reports/{monday.isoformat()}?{urlencode(query)}"

    repo = factory_repo(conn)
    written = {m for m in mondays if repo and (repo / REPORTS / f"{m.isoformat()}.md").is_file()}
    today_monday = monday_of(now)
    weeks = [
        {
            "text": f"This week, so far · from {_day(m)}"
            if m == today_monday
            else f"Week of {_day(m)}" + (" · report" if m in written else ""),
            "href": href(m, name),
            "selected": m == day,
            "day": _day(m),
        }
        for m in mondays
    ]
    archived_names: set[str] = {
        p.name for p in metrics.projects_in_order(conn) if metrics.is_archived(p)
    }
    active_options = [{"value": "", "text": "Whole factory", "selected": name is None}] + [
        {
            "value": p,
            "text": p,
            "selected": p == name,
        }
        for p in every
        if p not in archived_names
    ]
    archived_options = [
        {
            "value": p,
            "text": f"{p} · archived",
            "selected": p == name,
        }
        for p in every
        if p in archived_names
    ]
    from factory_dashboard.plates import idea_plate, memory_plate

    read, missing, ideas = None, NO_READ, []
    if repo and day in written:
        text = (repo / REPORTS / f"{day.isoformat()}.md").read_text()
        blocks = read_blocks(text, name or WHOLE_FACTORY)
        if blocks is None:
            missing = f"No read for {name or 'the whole factory'} this week: numbers only"
        else:
            factory = queries._factory_project(conn, _FACTORY_NAME)
            plates = iter(
                memory_plate(s, memory.state(conn, s), factory, conn)
                for s in read_memories(text, name or WHOLE_FACTORY, day)
            )
            read = _folded(
                [
                    ("plate", next(plates)) if k == "memory" else (k, t)
                    for k, t in _grouped(blocks)
                    if k != "idea"
                ]
            )
            ideas = ideas_from_read(blocks, name, conn, day)
    recorded = [w.monday for w in numbers if w.owner is not None]
    unrecorded = (
        f"not recorded before {_day(recorded[0])}"
        if recorded and len(recorded) < len(numbers)
        else "not recorded"
        if not recorded
        else None
    )
    owner = shown.owner
    own = None if name else queries._factory_project(conn, _FACTORY_NAME)
    day_index = mondays.index(day) if day in mondays else None
    prev_week = (
        weeks[day_index + 1] if day_index is not None and day_index + 1 < len(weeks) else None
    )
    next_week = weeks[day_index - 1] if day_index is not None and day_index - 1 >= 0 else None

    return render(
        request,
        conn,
        project,
        "reports.html",
        {
            "active": "/reports",
            "title": f"Week of {_day(day)}",
            # F59 D14: opening the week says so to the runner, whatever the scope
            "read_reports": sorted(p for p, m in unread_reports(conn) if m == day.isoformat()),
            "monday": day.isoformat(),
            "days": _days(day),
            "scope_name": name or "Whole factory",
            "active_options": active_options,
            "archived_options": archived_options,
            "weeks": weeks,
            "prev_week": prev_week,
            "next_week": next_week,
            "tiles": tiles(shown) + owner_tiles(shown),
            "lines": tile_lines(listed, shown),
            "own_scope": name is not None,
            "each_project": _by_project(book, projects, day),  # F59 D13
            "first_week": _day(mondays[-1]),
            "owner": owner,
            "time_rows": time_rows(owner, own) if owner else [],
            "unrecorded": unrecorded,
            "read": read,
            "missing": missing,
            "charts": charts(numbers, shown),
            "tile_graphs": TILE_GRAPHS,
            "graphs_since": _day(numbers[0].monday) if numbers else None,
            "who": _who(book.jobs.get(day, [])),
            "ideas": ideas,
            "idea_plate": idea_plate,
        },
        is_factory_wide=True,
    )


@router.get("/reports", response_class=HTMLResponse)
def reports_page(
    request: Request, conn: Db, project: Project, now: Now, scope: str | None = None
) -> HTMLResponse:
    """The newest finished week (F59 D4)."""
    return _page(request, conn, project, now, None, scope)


@router.get("/reports/{monday}", response_class=HTMLResponse)
def report_page(
    request: Request, conn: Db, project: Project, now: Now, monday: str, scope: str | None = None
) -> HTMLResponse:
    """The week of ``monday`` (``2026-10-19``); any other date, or none, is not found."""
    try:
        day = date.fromisoformat(monday)
    except ValueError:
        raise HTTPException(status_code=404, detail="No such week") from None
    return _page(request, conn, project, now, day, scope)
