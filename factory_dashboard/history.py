"""The History page (F298 D1, D2, D8): the chosen stretch card by card, newest first.

A chapter is one card's (or bug's) jobs that ran one after another; a new one starts when the
runner turns to another card. Inside, jobs sit under their ticket, a card's own jobs
(checkpoint, pre-review, review, planner reply) at their time between the tickets; the data
holds them oldest first and the page draws them newest first. A probe works on no card: it
stays in the chapter running then. Factory-wide (F132 D2): every project's jobs, whatever
``?project=`` says.
"""

import json
import re
import sqlite3
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import groupby
from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from factory_dashboard.app import render
from factory_dashboard.line import chosen_stretch
from factory_dashboard.meters import (
    FIVE_HOUR_MARK,
    MARK_LABEL,
    WEEK_MARK,
    WeekPace,
    window_pace,
)
from factory_dashboard.overview import every_project
from factory_dashboard.queries import display_name, dollars, is_claude, local
from factory_dashboard.web import Db, Now, Project
from runner import allowance
from runner.tasks import BUGS, short_key

router = APIRouter()

PROBE = "probe"
ROLE_WORDS = {
    "last-attempt": "last attempt",
    "lead-ticket": "lead ticket",
    "planner": "planner reply",
    "checkpoint-shadow": "shadow checkpoint",
}
OUTCOME_WORDS = {"timeout": "ran out of time", "interrupted": "stopped"}
# the roles whose passing job can be the one that merged its ticket
MERGING = ("developer", "last-attempt", "lead-ticket", "escalation")
# a start plate's meters in order: the stored window, its name, its mark and what the mark means
WINDOWS = (
    ("five_hour", "Claude 5-hour", FIVE_HOUR_MARK, MARK_LABEL),
    ("seven_day", "Claude week", WEEK_MARK, MARK_LABEL),
    ("month", "Copilot month", None, None),
)
# what each Claude window keeps back past its mark, said in words under the meters
KEPT = {"five_hour": ("5-hour", "for you"), "seven_day": ("week", "for planning and reviews")}
# by window, oldest first: when it was read, its value, when it resets
Readings = dict[str, list[tuple[datetime, float, datetime | None]]]


@dataclass(frozen=True)
class Job:
    """One job line."""

    id: int
    project: str
    card: str | None  # the card's key, or the bug's
    card_title: str
    ticket: str | None
    goal: str | None
    role: str
    role_words: str
    agent: str  # its display name
    colour: str  # its colour's class
    outcome: str
    tone: str  # ok, bad or nothing
    started: datetime
    ended: datetime | None
    cost: float
    why: str | None
    picked_why: str | None
    queued: str | None

    @property
    def probe(self) -> bool:
        return self.role == PROBE

    @property
    def took(self) -> timedelta | None:
        return self.ended - self.started if self.ended else None


@dataclass(frozen=True)
class _Meter:
    """One meter row in a start plate, as ``allowance_bar`` reads it."""

    window: str
    label: str
    value: float
    mark: float | None
    mark_label: str | None
    reset_label: str | None
    pace: WeekPace | None  # at the pick; None for a rolling window or with no reset
    ahead: None = None  # the past has no projection


@dataclass(frozen=True)
class StartPlate:
    """What the runner saw when it picked a block's first job (D3)."""

    at: datetime
    meters: list[_Meter]
    why: str | None  # None when it wasn't recorded
    sentence: str | None  # what drove the factory's order then, when stored
    passed: list[dict[str, str]]  # the lines that waited, as `dispatch.picked_why` stores them

    @property
    def paced(self) -> bool:
        """Does a meter show a pace post?"""
        return any(m.pace and m.pace.post is not None for m in self.meters)

    @property
    def claude_over(self) -> bool:
        """Was Claude's week past its pace? Copilot's month doesn't count."""
        return any(
            m.window == "seven_day" and m.pace is not None and m.pace.state == "over"
            for m in self.meters
        )

    @property
    def kept(self) -> str:
        """What the white bars of the Claude meters shown keep back, "" with none."""
        said = []
        for m in self.meters:
            if m.window in KEPT and m.mark is not None:
                name, whom = KEPT[m.window]
                said.append(f"the {name}'s last {1 - m.mark:.0%} {whom}")
        return ", ".join(said)


@dataclass
class Block:
    """Jobs that ran in a row on one ticket, or the card's own (``ticket`` None)."""

    ticket: str | None
    jobs: list[Job] = field(default_factory=list)
    plate: StartPlate | None = None  # on a ticket's oldest block of the stretch only

    @property
    def goal(self) -> str | None:
        return self.jobs[0].goal

    @property
    def reasons(self) -> list[Job]:
        """The jobs with a reason to show in the block's fold, oldest first."""
        return [job for job in self.jobs if job.queued or job.why]


@dataclass(frozen=True)
class Chapter:
    """One card's jobs that ran one after another."""

    project: str
    card: str | None
    title: str
    jobs: list[Job]  # oldest first
    blocks: list[Block]  # the same jobs under their tickets

    @property
    def first_start(self) -> datetime:
        return self.jobs[0].started

    @property
    def last_end(self) -> datetime | None:
        """None while a job of the chapter still runs."""
        ends = [j.ended for j in self.jobs if j.ended]
        return max(ends) if len(ends) == len(self.jobs) else None

    @property
    def tickets(self) -> int:
        return len({j.ticket for j in self.jobs if j.ticket})

    @property
    def claude_usd(self) -> float:
        return sum(j.cost for j in self.jobs)


def _colour(agent: str) -> str:
    for prefix, colour in (
        ("claude-opus", "opus"),
        ("claude-sonnet", "sonnet"),
        ("local-qwen", "qwen"),
        ("ollama-gpt-oss", "oss"),
        ("ollama-nemotron", "nemo"),
        ("copilot-", "copilot"),
    ):
        if agent.startswith(prefix):
            return colour
    return "other"


def _role_words(role: str, attempt: int) -> str:
    if role == "developer":
        return f"attempt {attempt}"
    return ROLE_WORDS.get(role, role)


def _card(
    milestone: str | None, ticket: str | None, goal: str | None, title: str | None
) -> tuple[str | None, str]:
    """The key and title of the card a job works on; each bug is its own (D1)."""
    if milestone == BUGS and ticket:
        bug = re.match(r"bug-\d+", ticket)
        return (bug[0] if bug else ticket).upper(), goal or ""
    if not milestone:
        return None, ""
    return short_key(milestone).upper(), title or ""


def _jobs(
    conn: sqlite3.Connection, projects: Sequence[str], since: datetime, now: datetime
) -> list[Job]:
    """The projects' jobs started in the stretch, oldest first."""
    marks = ", ".join("?" * len(projects))
    rows = conn.execute(
        "SELECT j.id, j.role, j.agent, j.attempt, j.started, j.ended, j.outcome, j.note,"  # noqa: S608
        " j.cost_usd, j.tokens_in, j.tokens_cached, j.tokens_out, j.routing_reason,"
        " j.picked_why,"
        " p.name AS project, t.ticket, t.title AS goal, t.state, t.merged_by,"
        " m.key AS milestone, m.title AS m_title"
        " FROM jobs j JOIN runs r ON r.id = j.run_id JOIN projects p ON p.id = r.project_id"
        " LEFT JOIN tickets t ON t.id = j.ticket_id"
        " LEFT JOIN milestones m ON m.id = coalesce(j.milestone_id, t.milestone_id)"
        # as moments, not strings: the runner writes its own local offset
        f" WHERE p.name IN ({marks}) AND julianday(j.started) >= julianday(?)"
        " AND julianday(j.started) <= julianday(?)"
        " ORDER BY julianday(j.started), j.id",
        (*projects, since.isoformat(), now.isoformat()),
    ).fetchall()
    queued = {
        row["started_job"]: row["reason"]
        for row in conn.execute(
            "SELECT started_job, reason FROM work_queue WHERE started_job IS NOT NULL"
        )
    }
    # each done ticket's merging job: its merger's last passing one, in the stretch or not
    merging = {
        row["id"]
        for row in conn.execute(
            "SELECT max(j.id) AS id FROM jobs j JOIN tickets t ON t.id = j.ticket_id"  # noqa: S608
            " WHERE t.state = 'done' AND j.agent = t.merged_by AND j.outcome = 'passed'"
            f" AND j.role IN ({', '.join('?' * len(MERGING))}) GROUP BY t.id",
            MERGING,
        )
    }
    jobs = []
    for row in rows:
        card, title = _card(row["milestone"], row["ticket"], row["goal"], row["m_title"])
        outcome = "interrupted" if row["note"] == "interrupted" else row["outcome"]
        if row["id"] in merging:
            outcome = "merged"
        tone = {"merged": "ok", "passed": "ok", "failed": "bad", "timeout": "bad"}
        jobs.append(
            Job(
                id=row["id"],
                project=row["project"],
                card=card,
                card_title=title,
                ticket=row["ticket"],
                goal=row["goal"],
                role=row["role"],
                role_words=_role_words(row["role"], row["attempt"]),
                agent=display_name(row["agent"]) or row["agent"],
                colour=_colour(row["agent"]),
                outcome=OUTCOME_WORDS.get(outcome, outcome),
                tone=tone.get(outcome, ""),
                started=local(row["started"]),
                ended=local(row["ended"]),
                cost=dollars(row) if is_claude(row["agent"]) else 0.0,
                why=row["routing_reason"],
                picked_why=row["picked_why"],
                queued=queued.get(row["id"]),
            )
        )
    return jobs


def _blocks(jobs: Sequence[Job]) -> list[Block]:
    """The jobs under their tickets, in time order; a probe stays where it ran."""
    blocks: list[Block] = []
    for job in jobs:
        if not blocks or (not job.probe and job.ticket != blocks[-1].ticket):
            blocks.append(Block(job.ticket))
        blocks[-1].jobs.append(job)
    return blocks


def _readings(conn: sqlite3.Connection, since: datetime) -> Readings:
    """Each window's readings that could still count in the stretch, oldest first."""
    readings: Readings = {window: [] for window, *_ in WINDOWS}
    for row in conn.execute(
        'SELECT "window", at, value, resets_at FROM usage_events'
        " WHERE kind = 'reading' AND value IS NOT NULL"
        " AND (resets_at IS NULL OR julianday(resets_at) > julianday(?)) ORDER BY at, id",
        (since.isoformat(),),
    ):
        if row["window"] in readings:
            moment = (local(row["at"]), row["value"], local(row["resets_at"]))
            readings[row["window"]].append(moment)
    return readings


def _pace(
    name: str, used: float, mark: float | None, resets: datetime | None, at: datetime
) -> WeekPace | None:
    """A reading's pace at ``at``: what is past its mark is kept back, nothing with no mark."""
    kind, length = allowance.NAMED[name]
    reserve = 1 - mark if mark is not None else 0.0
    window = allowance.Window(name, kind, length, resets, 1.0, used, reserve, measured=True)
    return window_pace(window, at)


def _plate(job: Job, readings: Readings) -> StartPlate:
    """The meters as last read when ``job`` started, less those that had reset, and why then."""
    meters = []
    for window, label, mark, mark_label in WINDOWS:
        read = bisect_right(readings[window], job.started, key=lambda reading: reading[0])
        if not read:
            continue
        _, value, resets = readings[window][read - 1]
        if resets and resets <= job.started:
            continue
        reset = f"resets {resets:%H:%M}" if resets and window == "five_hour" else None
        pace = _pace(window, value, mark, resets, job.started)
        meters.append(_Meter(window, label, value, mark, mark_label, reset, pace))
    picked = json.loads(job.picked_why) if job.picked_why else {}
    return StartPlate(
        job.started,
        meters,
        picked.get("reason"),
        picked.get("sentence"),
        picked.get("passed", []),
    )


def _add_plates(blocks: Sequence[Block], readings: Readings) -> None:
    """One plate a ticket, on its oldest block, and one on each of a card's own blocks. A probe
    isn't picked, so the plate is of the first job that isn't one."""
    seen: set[tuple[str, str]] = set()
    for block in blocks:  # oldest first
        first = next((job for job in block.jobs if not job.probe), None)
        if first is None:
            continue
        if first.ticket:
            if (first.project, first.ticket) in seen:
                continue
            seen.add((first.project, first.ticket))
        block.plate = _plate(first, readings)


def chapters(
    conn: sqlite3.Connection, projects: Sequence[str], since: datetime, now: datetime
) -> list[Chapter]:
    """The stretch's chapters, newest first."""
    jobs = _jobs(conn, projects, since, now)
    # a probe takes the card of the job before it (at the stretch's start, of the one after)
    cards = [(j.project, j.card) for j in jobs if not j.probe]
    current = cards[0] if cards else None
    keyed: list[tuple[tuple[str, str | None], Job]] = []
    for job in jobs:
        if not job.probe:
            current = (job.project, job.card)
        keyed.append((current or (job.project, None), job))
    found = []
    for (project, card), run in groupby(keyed, key=lambda pair: pair[0]):
        own = [job for _, job in run]
        title = next((j.card_title for j in own if not j.probe), "")
        found.append(Chapter(project, card, title, own, _blocks(own)))
    _add_plates([block for chapter in found for block in chapter.blocks], _readings(conn, since))
    return found[::-1]


@router.get("/timeline")
def timeline(project: str | None = None) -> RedirectResponse:
    """The History took the Timeline's place (D7): old links land here, ``?project=`` kept."""
    return RedirectResponse("/history" + (f"?{urlencode({'project': project})}" if project else ""))


@router.get("/history", response_class=HTMLResponse)
def history(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    here = now.astimezone()
    # the replay bar's stretches (D1): the one chosen by ?since=, else since the last look
    looked, since = chosen_stretch(request, here)
    spans = [
        (f"since you last looked ({looked:%H:%M})", looked),
        ("today", here.replace(hour=0, minute=0, second=0, microsecond=0)),
        ("the last 24 h", here - timedelta(days=1)),
    ]
    if since not in [start for _, start in spans]:
        spans.append((f"since {since:%d %b %H:%M}", since))
    return render(
        request,
        conn,
        project,
        "history.html",
        {
            "active": "/history",
            "chapters": chapters(conn, every_project(conn, project), since, here),
            "since": since,
            "spans": [(label, start.isoformat(), start == since) for label, start in spans],
        },
        is_factory_wide=True,
    )
