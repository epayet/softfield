"""The Reports page (f59-02, F59 D4, D5, D7): the weeks ``reports.py`` counts, and the lead's
read of each."""

from __future__ import annotations

import contextlib
import re
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import overview, queries
from factory_dashboard.bar import render
from factory_dashboard.overview import unread_reports
from factory_dashboard.plates import Idea, idea_plate, memory_plate
from factory_dashboard.queries import pct, usd
from factory_dashboard.reports import (
    REPORTS,
    WHOLE_FACTORY,
    OwnerTime,
    Week,
    _book,
    _by_project,
    _every_job,
    _mondays,
    _started,
    _week,
    _who,
    monday_of,
)
from factory_dashboard.sheet import _update_idea_states
from factory_dashboard.web import Db, Now, Project
from runner import memory, metrics
from runner.config import factorys_own

router = APIRouter()

# The factory's registered project name (the one whose repo holds runner/loop.py)
_FACTORY_NAME = "softfield"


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
