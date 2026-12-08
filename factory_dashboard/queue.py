"""The queue (F279 D6): the whole factory's line, from the plan the runner stored at its last
pick (`metrics.latest_queue_plan`). The page orders nothing itself: it groups the plan's lines
(fast lane, jobs, can go, waits) and folds the waiting ones by the first ticket they wait for.
Factory-wide (F132 D2): ``?project=`` changes the top bar only, each row links with its own.
"""

import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import machine
from factory_dashboard.app import Db, Now, Project, render
from factory_dashboard.board import Work
from factory_dashboard.line import DEVELOPER_ROLES, _config
from factory_dashboard.overview import Running, attempt_words, running_jobs
from runner import metrics
from runner.tasks import short_key

router = APIRouter()

NO_PLAN = "The runner hasn't worked out a plan yet: it does at its next pick."
TICKET = "ticket"
WAITING_ON = "waiting on "  # `loop._tickets`'s words for a ticket whose dependencies aren't done
SHOWN = 8  # the rows that can go drawn open; the rest fold into one group
NEXT_IN_LINE = 6  # the Overview's "Next in line" panel: first N non-waiting rows
# The owner's requests that change the order (D6), as the page names them
ORDER_KINDS = {
    "approve_plan": "Approve plan",
    "reorder": "The board's new order",
    "project_order": "The projects' new order",
    "queue": "Queue",
    "set_aside": "Set aside",
    "pause": "Pause",
    "resume": "Resume",
    "reserve": "Reserve",
}


@dataclass(frozen=True)
class Row:
    """One line of the plan, numbered in the runner's order."""

    n: int
    project: str
    kind: str
    subject: str
    title: str
    who: str | None
    group: str
    waits: str | None
    reason: str
    card: str | None
    early_for: str | None
    preflight: tuple[str, ...]
    at_work: Work | None = None  # the live job on this row (F343 D2)
    attempt: str | None = None  # that job's attempt, as `overview.attempt_words` gives it

    @property
    def is_ticket(self) -> bool:
        return self.kind == TICKET

    @property
    def css(self) -> str:
        return self.who if self.is_ticket and self.who else "job"

    @property
    def classes(self) -> str:
        """The list item's classes; a row at work takes the colour of who works on it."""
        if self.at_work is None:
            return self.css
        held = " held" if self.at_work.waiting_clock else ""
        job = "" if self.is_ticket else "job "
        return f"{job}at-work {self.at_work.who}{held}"

    @property
    def who_css(self) -> str:
        return self.at_work.who if self.at_work and not self.is_ticket else self.css

    @property
    def who_words(self) -> str:
        who = self.at_work.who if self.at_work and not self.is_ticket else self.who
        return {"lead": "the lead", "developer": "a developer"}.get(who or "", "a job")

    @property
    def now_words(self) -> str | None:
        """The tag of a row at work (F343 D3), or None."""
        if self.at_work is None:
            return None
        if self.at_work.waiting_clock:
            return f"Waits for Claude until {self.at_work.waiting_clock}"
        words = f"Working now · {machine.on_for_delta(self.at_work.elapsed)}"
        return f"{words} · {self.attempt}" if self.attempt else words


@dataclass(frozen=True)
class Fold:
    """The waiting rows that wait for one ticket (or for one reason)."""

    key: str  # the ticket they wait for, or the reason itself
    is_ticket: bool
    n: int | None  # that ticket's row, when it is in the list
    project: str
    rows: list[Row] = field(default_factory=list)


@dataclass(frozen=True)
class Pending:
    project: str
    words: str
    subject: str | None


@dataclass(frozen=True)
class Queue:
    sentence: str
    facts: list[str]
    at: str
    lane: list[Row]
    jobs: list[Row]
    go: list[Row]
    waits: list[Fold]
    tickets: int
    job_count: int
    can_go: int
    waiting: int
    by_project: list[tuple[str, int]]
    _all: list[Row] = field(default_factory=list, repr=False)

    @property
    def go_shown(self) -> list[Row]:
        return self.go[:SHOWN]

    @property
    def go_folded(self) -> list[Row]:
        return self.go[SHOWN:]

    @property
    def belt(self) -> list[Row]:
        """The first ``NEXT_IN_LINE`` rows of the plan whose group is not
        ``waits``, in plan order."""
        return [r for r in self._all if r.group != "waits"][:NEXT_IN_LINE]

    @property
    def belt_count(self) -> int:
        """Total non-waiting rows in the plan."""
        return len([r for r in self._all if r.group != "waits"])

    @property
    def working(self) -> list[Row]:
        """The rows whose ``at_work`` is set, in plan order."""
        return [r for r in self._all if r.at_work is not None]


def _waited_for(waits: str | None) -> tuple[str, bool]:
    """The first ticket a waiting row waits for, or its reason when it waits for no ticket."""
    if waits and waits.startswith(WAITING_ON):
        return waits[len(WAITING_ON) :].split(",")[0].strip(), True
    return waits or "", False


def _works_on(job: Running, row: Row) -> bool:
    """F343 D1: whether ``job`` is the work this row stands for: its ticket's row, or, with no
    ticket, a job row of its role on its milestone's card (the subject before any ``#``)."""
    if row.project != job.project:
        return False
    if job.ticket:
        return row.subject == job.ticket
    if not job.milestone or row.is_ticket or row.kind != job.role:
        return False
    # a row names its card by its short key (``f343#2050``) or its whole key
    card = row.subject.split("#")[0].split("-")[0]
    return card == short_key(job.milestone)


def _at_work(
    rows: list[Row], live: Sequence[Running], max_attempts: Mapping[str, int]
) -> list[Row]:
    """The rows, the first one each live job works on marked; the oldest job keeps a row."""
    marked = list(rows)
    for job in live:
        if not job.live:
            continue
        at = next((i for i, row in enumerate(marked) if _works_on(job, row)), None)
        if at is None or marked[at].at_work is not None:
            continue
        work = Work(
            job.ticket,
            job.title,
            job.agent,
            job.attempt,
            "developer" if job.role in DEVELOPER_ROLES else "lead",
            job.role,
            job.elapsed,
            job.waiting_clock,
        )
        attempt = attempt_words(job, max_attempts.get(job.project))
        marked[at] = replace(marked[at], at_work=work, attempt=attempt)
    return marked


def build(
    plan: dict[str, Any],
    live: Sequence[Running] = (),
    max_attempts: Mapping[str, int] | None = None,
) -> Queue:
    """The page's groups from a stored plan, its rows numbered in its order; ``live`` jobs mark
    the rows they work on, ``max_attempts`` (by project) completes their attempt."""
    rows = [
        Row(
            n=i,
            project=line["project"],
            kind=line["kind"],
            subject=line["subject"],
            title=line["title"],
            who=line["who"],
            group=line["group"],
            waits=line["waits"],
            reason=line["reason"],
            card=line["card"],
            early_for=line.get("early_for"),
            preflight=tuple(line.get("preflight") or ()),
        )
        for i, line in enumerate(plan["lines"], start=1)
    ]
    rows = _at_work(rows, live, max_attempts or {})
    numbers = {(r.project, r.subject): r.n for r in rows if r.is_ticket}
    folds: dict[tuple[str, str], Fold] = {}
    for row in (r for r in rows if r.group == "waits"):
        key, is_ticket = _waited_for(row.waits)
        fold = folds.get((row.project, key))
        if fold is None:
            n = numbers.get((row.project, key)) if is_ticket else None
            fold = folds[(row.project, key)] = Fold(key, is_ticket, n, row.project)
        fold.rows.append(row)
    tickets = [r for r in rows if r.is_ticket]
    per_project: dict[str, int] = {}
    for row in tickets:
        per_project[row.project] = per_project.get(row.project, 0) + 1
    go = [r for r in rows if r.group == "go"]
    lane = [r for r in rows if r.group == "lane"]
    return Queue(
        sentence=plan["sentence"],
        facts=list(plan["facts"]),
        at=plan["at"],
        lane=lane,
        jobs=[r for r in rows if r.group == "jobs"],
        go=go,
        waits=sorted(folds.values(), key=lambda f: -len(f.rows)),
        tickets=len(tickets),
        job_count=len(rows) - len(tickets),
        can_go=len([r for r in go + lane if r.is_ticket]),
        waiting=len([r for r in rows if r.group == "waits"]),
        by_project=list(per_project.items()),
        _all=rows,
    )


def live_jobs(conn: sqlite3.Connection, projects: list[str], now: datetime) -> list[Running]:
    """Every live job of the given projects, oldest first."""
    found = [job for name in projects for job in running_jobs(conn, name, now) if job.live]
    return sorted(found, key=lambda job: (-job.elapsed, job.job))


def pending(conn: sqlite3.Connection) -> list[Pending]:
    """The owner's requests that change the order and the runner hasn't applied yet."""
    rows = conn.execute(
        "SELECT r.kind, r.subject, p.name FROM owner_requests r"
        " JOIN projects p ON p.id = r.project_id"
        " WHERE r.done IS NULL AND r.dismissed IS NULL ORDER BY r.id"
    ).fetchall()
    return [
        Pending(row["name"], ORDER_KINDS[row["kind"]], row["subject"])
        for row in rows
        if row["kind"] in ORDER_KINDS
    ]


def lit_plan(conn: sqlite3.Connection, now: datetime) -> Queue | None:
    """The stored plan with its rows at work lit, or None when no plan is stored."""
    plan = metrics.latest_queue_plan(conn)
    if plan is None:
        return None
    projects = sorted({line["project"] for line in plan["lines"]})
    live = live_jobs(conn, projects, now)
    configs = {name: _config(conn, name) for name in {job.project for job in live}}
    max_attempts = {name: c.max_attempts for name, c in configs.items() if c is not None}
    return build(plan, live, max_attempts)


@router.get("/queue", response_class=HTMLResponse)
def queue(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    plan = lit_plan(conn, now)
    return render(
        request,
        conn,
        project,
        "queue.html",
        {
            "active": "/queue",
            "plan": plan,
            "no_plan": NO_PLAN,
            "pending": pending(conn),
        },
        is_factory_wide=True,
    )
