"""Week numbers for the reports page (F59 D2, D3), with the owner's time (F86).

Plain functions over a read-only connection that return data, never text. A week runs from
Monday 00:00 to the next Monday 00:00 in the machine's local time; a job counts in the week
its ``started`` falls in, a milestone in the week of its ``ended``.
"""

import contextlib
import json
import re
import sqlite3
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from statistics import median
from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import queries
from factory_dashboard.app import Db, Now, Project, pct, render, usd

router = APIRouter()

MERGING_ROLES = ("developer", "last-attempt", "lead-ticket")  # a `passed` one merged a ticket

SITTING_GAP = timedelta(minutes=20)  # F86 D2: a gap this long or longer starts a sitting
FIRST_MINUTES = 5.0  # F86 D2: the reading before a sitting's first press
PLANTING = "Planting"
STEERING = "Steering the line"
_CARD_KEY = re.compile(r"([a-z]+\d+)(?:-|$)")  # `f158-milestones-…` → f158, `m1` → m1
_MODEL_NAME = re.compile(r"[A-Za-z]+")  # `qwen3.6-35b-a3b` → qwen

# The factory's registered project name (the one whose repo holds runner/loop.py)
_FACTORY_NAME = "softfield"


@dataclass(frozen=True)
class Idea:
    """One idea from a read's section (F164 D1–D3)."""

    id: str
    text: str
    area: str  # "product" or "factory"
    project: str  # where it plants
    state: str  # "plant", "on its way", "planted", "refused"
    card: str | None  # the planted card's short key, else None
    said: str | None  # a refusal's words, else None
    sent: str | None = None  # the owner's own words when they changed them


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
    previous: "Week | None" = None
    owner: "OwnerTime | None" = None  # None before the first owner_requests row's week (F86)

    @property
    def rate(self) -> float | None:
        """The developers' pass rate, or None in a week with no developer attempt."""
        attempts = sum(self.attempts.values())
        return sum(self.passed.values()) / attempts if attempts else None


def _midnight(day: date) -> datetime:
    """Local midnight of ``day``, with that date's own offset (summer time changes)."""
    return datetime(day.year, day.month, day.day).astimezone()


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


def _jobs(conn: sqlite3.Connection, projects: Sequence[str]) -> list[sqlite3.Row]:
    return _rows(
        conn,
        "SELECT j.* FROM jobs j JOIN runs r ON r.id = j.run_id"
        " JOIN projects p ON p.id = r.project_id WHERE j.started IS NOT NULL AND p.name IN",
        projects,
    )


def _last_attempts(every: list[sqlite3.Row], week: list[sqlite3.Row]) -> list[LastAttempts]:
    """The ``week``'s last attempts by who took them (ADR 58 item 7). A local agent's counts as
    directed when the job on its ticket just before it is a Copilot ``direction``; its dollars
    take the ``escalation`` jobs on the ticket after it, up to the ticket's next last attempt."""
    by_ticket: dict[int, list[sqlite3.Row]] = defaultdict(list)
    for job in sorted(every, key=lambda j: queries._time(j["started"])):
        by_ticket[job["ticket_id"]].append(job)
    groups: dict[tuple[str, bool | None], LastAttempts] = {}
    for job in week:
        if job["role"] != "last-attempt":
            continue
        ticket = by_ticket[job["ticket_id"]]
        at = next(i for i, j in enumerate(ticket) if j["id"] == job["id"])
        directed: bool | None = None
        if not queries.is_claude(job["agent"]):
            before = ticket[at - 1] if at else None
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
        groups[key] = replace(
            group,
            attempts=group.attempts + 1,
            passed=group.passed + int(job["outcome"] == "passed"),
            dollars=group.dollars + dollars,
        )
    return sorted(groups.values(), key=lambda g: g.label)


def _numbers(conn: sqlite3.Connection, projects: Sequence[str], monday: date) -> Week:
    start, end = _midnight(monday), _midnight(monday + timedelta(days=7))
    every = _jobs(conn, projects)
    jobs = [j for j in every if start <= queries._time(j["started"]) < end]
    milestones = [
        m
        for m in _rows(
            conn,
            "SELECT m.key, p.name AS project, m.ended FROM milestones m"
            " JOIN projects p ON p.id = m.project_id WHERE m.ended IS NOT NULL AND p.name IN",
            projects,
        )
        if start <= queries._time(m["ended"]) < end
    ]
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
        if job["role"] in queries.LOCAL_ROLES:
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
        savings=sum(queries.savings(conn, m["project"], m["key"]).net for m in milestones),
        jobs=len(jobs),
        last_attempts=_last_attempts(every, jobs),
    )


@dataclass(frozen=True)
class _Press:
    at: datetime
    project: str
    kind: str
    subject: str | None
    minutes: float
    sitting: int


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


def _first_recorded(conn: sqlite3.Connection) -> date | None:
    """The Monday of the first ``owner_requests`` row's week; None with none."""
    rows = conn.execute("SELECT created FROM owner_requests").fetchall()
    if not rows:
        return None
    return monday_of(min(queries._time(r["created"]) for r in rows))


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


def _waited(conn: sqlite3.Connection, projects: Sequence[str], monday: date) -> list[float]:
    """Hours each item resolved in the week waited for the owner (F86 D4)."""
    start, end = _midnight(monday), _midnight(monday + timedelta(days=7))
    waited = []
    for row in _rows(
        conn,
        "SELECT i.created, i.resolved FROM owner_items i JOIN projects p ON p.id = i.project_id"
        " WHERE i.created IS NOT NULL AND i.resolved IS NOT NULL AND p.name IN",
        projects,
    ):
        resolved = queries._time(row["resolved"])
        if start <= resolved < end:
            waited.append((resolved - queries._time(row["created"])).total_seconds() / 3600)
    return waited


def _owner_week(
    conn: sqlite3.Connection, projects: Sequence[str], monday: date, presses: list[_Press]
) -> OwnerTime:
    start, end = _midnight(monday), _midnight(monday + timedelta(days=7))
    mine = [p for p in presses if p.project in projects and start <= p.at < end]
    titles = _card_titles(conn, projects)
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
    waited = _waited(conn, projects, monday)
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
    presses = _presses(conn)
    now = _owner_week(conn, projects, monday, presses)
    first = _first_recorded(conn)
    before = monday - timedelta(days=7)
    if first is None or before < first:
        return now
    then = _owner_week(conn, projects, before, presses)
    return replace(now, hours_before=then.hours, waited_hours_before=then.waited_hours)


def week(conn: sqlite3.Connection, projects: list[str], monday: date) -> Week:
    """The week starting on ``monday`` for ``projects``, with the week before; ``owner`` is
    None for a week before the owner's actions were first recorded."""
    previous = _numbers(conn, projects, monday - timedelta(days=7))
    first = _first_recorded(conn)
    owner = owner_time(conn, projects, monday) if first is not None and monday >= first else None
    return replace(_numbers(conn, projects, monday), previous=previous, owner=owner)


def weeks(conn: sqlite3.Connection, projects: list[str]) -> list[date]:
    """Every Monday from the first job's week to this one, newest first."""
    started = [queries._time(j["started"]) for j in _jobs(conn, projects)]
    if not started:
        return []
    monday, last = monday_of(min(started)), monday_of(datetime.now(UTC))
    found = []
    while monday <= last:
        found.append(monday)
        monday += timedelta(days=7)
    return found[::-1]


def series(conn: sqlite3.Connection, projects: list[str]) -> list[Week]:
    """``weeks``' weeks with their numbers, oldest first."""
    return [week(conn, projects, monday) for monday in reversed(weeks(conn, projects))]


# --- the Reports page (f59-02, F59 D4, D5, D7) -------------------------------------------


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
    """The week's jobs by agent and role, by agent then role; a running job counts, with no
    hours yet."""
    start, end = _midnight(monday), _midnight(monday + timedelta(days=7))
    rows: dict[tuple[str, str], WhoRow] = {}
    for job in _jobs(conn, projects):
        if not start <= queries._time(job["started"]) < end:
            continue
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
    return [rows[key] for key in sorted(rows)]


@dataclass(frozen=True)
class Block:
    """A piece of the lead's read: ``p`` a paragraph, ``li`` a list item, ``h`` a heading,
    ``idea`` a quoted line (D7)."""

    kind: str
    text: str


def read_blocks(text: str, heading: str) -> list[Block] | None:
    """The ``## heading`` section of a written report (D5) in blocks, or None without one.
    Lines next to each other make one paragraph; ``>`` lines are ideas, one each."""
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
            blocks.append(Block("idea", line[1:].strip()))
        elif (bullet := re.match(r"(?:[-*]|\d+\.)\s+(.*)", line)) is not None:
            close()
            blocks.append(Block("li", bullet.group(1)))
        elif line:
            paragraph.append(line)
        else:
            close()
    close()
    return blocks


def ideas_from_read(
    blocks: list[Block],
    scope: str | None,
    conn: sqlite3.Connection,
    monday: date,
) -> list[Idea]:
    """Ideas from the read's section for ``scope``, each with its state from
    ``owner_requests``. Ideas under "Ideas for the factory" target the factory's
    own project; under "Ideas for <project>", that project."""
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
            factory = _get_factory_project(conn)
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


def _update_idea_states(conn: sqlite3.Connection, ideas: list[Idea]) -> list[Idea]:
    """Look up each idea's state from ``owner_requests`` of kind ``plant``."""
    plants: dict[str, list[tuple[sqlite3.Row, dict[str, Any]]]] = {}
    for name in {idea.project for idea in ideas}:
        plants[name] = []
        for req in conn.execute(
            "SELECT r.* FROM owner_requests r JOIN projects p ON p.id = r.project_id"
            " WHERE p.name = ? AND r.kind = 'plant' ORDER BY r.id DESC",
            (name,),
        ):
            with contextlib.suppress(json.JSONDecodeError):
                value = json.loads(req["value"] or "{}")
                if isinstance(value, dict):
                    plants[name].append((req, value))

    def matching(idea: Idea) -> sqlite3.Row | None:
        found = plants[idea.project]
        return next((r for r, v in found if v.get("from") == idea.id), None) or next(
            (
                r
                for r, v in found
                if not v.get("from")
                and _normalise_idea_text(v.get("text") or "").startswith(
                    _normalise_idea_text(idea.text)
                )
            ),
            None,
        )

    def _update(idea: Idea, req: sqlite3.Row | None) -> Idea:
        if req is None:
            return idea
        if req["done"] is None:
            return replace(idea, state="on its way")
        result = str(req["result"] or "")
        if result.startswith("planted "):
            return replace(
                idea,
                state="planted",
                card=_short_key(Path(result[len("planted ") :]).stem),
            )
        return replace(idea, state="refused", said=result)

    return [_update(i, matching(i)) if matching(i) else i for i in ideas]


def _short_key(key: str) -> str:
    """A key's short form, e.g. ``f166-plans`` → ``f166``."""
    m = _CARD_KEY.match(key)
    return m.group(1) if m else key


def _get_factory_project(conn: sqlite3.Connection) -> str:
    """The factory's own project name (the one whose repo holds runner/loop.py)."""
    for row in conn.execute("SELECT name, repo FROM projects WHERE repo IS NOT NULL").fetchall():
        try:
            repo = Path(row["repo"])
            if (repo / "runner" / "loop.py").is_file() and (
                repo / "factory_dashboard" / "app.py"
            ).is_file():
                return str(row["name"])
        except (OSError, ValueError):
            continue
    return _FACTORY_NAME


def _normalise_idea_text(text: str) -> str:
    """Collapse whitespace and strip a trailing full stop."""
    return re.sub(r"\s+", " ", text).strip(".")


REPORTS = Path(".softfield") / "reports"  # the written reports, in the factory's own repo (D5)
WHOLE_FACTORY = "The whole factory"  # the read's first section, as the weekly job names it (D5)
NO_READ = "No read for this week: numbers only"
NO_READ_TAG = "numbers only"  # a week in the strip with no written read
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
            if (repo / "runner" / "loop.py").is_file() and (
                repo / "factory_dashboard" / "app.py"
            ).is_file():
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


def tiles(shown: Week) -> list[Tile]:
    """The week in numbers, each with the week before's; a rate with no attempts says so."""
    before = shown.previous or Week(shown.monday - timedelta(days=7))

    def counted(label: str, key: str, now: float | str, then: float | str) -> Tile:
        return Tile(key, label, str(now), f"{then} the week before")

    attempts = sum(shown.attempts.values())
    rate_before = f"{_rate(before)} the week before"
    passed = (
        f"{sum(shown.passed.values())} of {attempts} attempts · {rate_before}"
        if attempts
        else rate_before
    )
    return [
        counted("Milestones done", "milestones", shown.milestones_done, before.milestones_done),
        counted(
            "Tickets merged", "merged", sum(shown.merged.values()), sum(before.merged.values())
        ),
        counted(
            "Claude's dollars",
            "dollars",
            usd(sum(shown.dollars.values())),
            usd(sum(before.dollars.values())),
        ),
        Tile("passed", "Developer attempts passed", _rate(shown), passed),
        counted("Timeouts", "timeouts", shown.timeouts, before.timeouts),
        counted("Escalations", "escalations", shown.escalations, before.escalations),
        counted("Saved by delegating", "savings", usd(shown.savings), usd(before.savings)),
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


def charts(numbers: list[Week], shown: Week) -> dict[str, dict[str, Any]]:
    """The four graphs' data over every week of ``numbers`` (``series``), for charts.js."""
    labels = [_day(w.monday) for w in numbers]

    def hours(w: Week, claude: bool) -> float:
        return round(sum(h for a, h in w.hours.items() if queries.is_claude(a) == claude), 1)

    return {
        "report-roles": {
            "labels": labels,
            "weeks": [_role_rows(w) for w in numbers],
            "rows": _role_rows(shown),
        },
        "report-pass": {
            "labels": labels,
            "rate": [None if w.rate is None else round(w.rate * 100) for w in numbers],
        },
        "report-hours": {
            "labels": labels,
            "local": [hours(w, False) for w in numbers],
            "claude": [hours(w, True) for w in numbers],
            # the owner's part (F86 D6); None for a week before their first press
            "owner": [None if w.owner is None else round(w.owner.hours, 1) for w in numbers],
        },
        "report-spend": {
            "labels": labels,
            "dollars": [round(sum(w.dollars.values()), 2) for w in numbers],
            "done": [w.milestones_done for w in numbers],
        },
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
    mondays = weeks(conn, every) or [monday_of(now)]
    if day is None:
        day = mondays[1] if len(mondays) > 1 else mondays[0]
    elif day not in mondays:
        raise HTTPException(status_code=404, detail="No such week")
    numbers = series(conn, projects)
    shown = next((w for w in numbers if w.monday == day), None) or week(conn, projects, day)

    def href(monday: date, scoped: str | None) -> str:
        query = {"project": project, **({"scope": scoped} if scoped else {})}
        return f"/reports/{monday.isoformat()}?{urlencode(query)}"

    repo = factory_repo(conn)
    written = {m for m in mondays if repo and (repo / REPORTS / f"{m.isoformat()}.md").is_file()}
    strip = [
        {
            "label": "This week" if i == 0 else _day(m),
            "words": f"from {_day(m)}"
            if i == 0
            else "read written"
            if m in written
            else NO_READ_TAG,
            "href": href(m, name),
            "on": m == day,
            "live": i == 0,
        }
        for i, m in enumerate(mondays)
    ]
    scopes = [("Whole factory", href(day, None), name is None)] + [
        (p, href(day, p), p == name) for p in every
    ]
    read, missing, ideas = None, NO_READ, []
    if repo and day in written:
        text = (repo / REPORTS / f"{day.isoformat()}.md").read_text()
        blocks = read_blocks(text, name or WHOLE_FACTORY)
        if blocks is None:
            missing = f"No read for {name or 'the whole factory'} this week: numbers only"
        else:
            read = [(k, t) for k, t in _grouped(blocks) if k != "idea"]
            ideas = ideas_from_read(blocks, name, conn, day)
    # Lazy import to avoid circular dependency
    from factory_dashboard.milestones import idea_plate

    recorded = [w.monday for w in numbers if w.owner is not None]
    unrecorded = (
        f"not recorded before {_day(recorded[0])}"
        if recorded and len(recorded) < len(numbers)
        else "not recorded"
        if not recorded
        else None
    )
    owner = shown.owner
    own = None if name else _get_factory_project(conn)

    return render(
        request,
        conn,
        project,
        "reports.html",
        {
            "active": "/reports",
            "title": f"Week of {_day(day)}",
            "days": _days(day),
            "scope_name": name or "Whole factory",
            "scopes": scopes,
            "strip": strip,
            "tiles": tiles(shown) + owner_tiles(shown),
            "owner": owner,
            "time_rows": time_rows(owner, own) if owner else [],
            "unrecorded": unrecorded,
            "read": read,
            "missing": missing,
            "charts": charts(numbers, shown),
            "who": who_did_what(conn, projects, day),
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
