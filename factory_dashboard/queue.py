"""The queue (F279 D6): the whole factory's line, from the plan the runner stored at its last
pick (`metrics.latest_queue_plan`). The page orders nothing itself: it groups the plan's lines
(fast lane, jobs, can go, waits) and folds the waiting ones by the first ticket they wait for.
Factory-wide (F132 D2): ``?project=`` changes the top bar only, each row links with its own.
"""

import json
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, cast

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
# The owner's requests and what the page says of each (D2): kind → (what, becomes, joins, link)
# `key` is the card's upper-case short key, `title` its title from the card's heading.
WAY: dict[str, dict[str, str | bool | None]] = {
    "plant": {
        "what": "Plant · {title}",
        "becomes": "a new card; the lead answers it",
        "joins": True,
        "link": "/planning",
    },
    "plan_message": {
        "what": "Your message on {key}, {title}",
        "becomes": "the lead answers it",
        "joins": True,
        "link": "/planning/{card}",
    },
    "send_back": {
        "what": "Sent back on {key}: {proposal}",
        "becomes": "the lead revises it",
        "joins": True,
        "link": "/planning/{card}",
    },
    "approve_plan": {
        "what": "Approve plan · {key}, {title}",
        "becomes": "its tickets join the line",
        "joins": True,
        "link": "/planning/{card}",
    },
    "review_again": {
        "what": "Review {key} again",
        "becomes": "its review runs again",
        "joins": True,
        "link": "/planning/{card}",
    },
    "queue": {
        "what": "Try again · {ticket}",
        "becomes": "the ticket joins the line",
        "joins": True,
        "link": "/tickets/{ticket}",
    },
    "new_project": {
        "what": "New project · {name}",
        "becomes": "its setup runs first",
        "joins": True,
        "link": "/projects",
    },
    "reorder": {
        "what": "The board's new order",
        "becomes": "the line follows it",
        "joins": False,
        "link": "/board",
    },
    "project_order": {
        "what": "The projects' new order",
        "becomes": "the line follows it",
        "joins": False,
        "link": "/projects",
    },
    "pause": {
        "what": "Pause",
        "becomes": "the line holds",
        "joins": False,
        "link": None,
    },
    "resume": {
        "what": "Resume",
        "becomes": "the line goes on",
        "joins": False,
        "link": None,
    },
    "reserve": {
        "what": "Reserve · {subject} {value}",
        "becomes": "the line follows it",
        "joins": False,
        "link": None,
    },
    "set_aside": {
        "what": "Set aside · {ticket}",
        "becomes": "it leaves the line",
        "joins": False,
        "link": "/tickets/{ticket}",
    },
    "accept_adr": {
        "what": "Accept ADR {value} · {key}",
        "becomes": "accepted; nothing runs",
        "joins": False,
        "link": "/planning/{card}",
    },
    "signoff": {
        "what": "Sign off · {key}, {title}",
        "becomes": "signed off; nothing runs",
        "joins": False,
        "link": "/planning/{card}",
    },
    "reject": {
        "what": "Won't do · {proposal} on {key}",
        "becomes": "closed; nothing runs",
        "joins": False,
        "link": "/planning/{card}",
    },
    "archive": {
        "what": "Archive {key}",
        "becomes": "nothing runs",
        "joins": False,
        "link": "/planning/{card}",
    },
    "drop_seed": {
        "what": "Remove seed · {key}",
        "becomes": "nothing runs",
        "joins": False,
        "link": "/board",
    },
    "pause_project": {
        "what": "Pause {name}",
        "becomes": "its tickets wait",
        "joins": False,
        "link": "/projects",
    },
    "resume_project": {
        "what": "Resume {name}",
        "becomes": "its tickets go on",
        "joins": False,
        "link": "/projects",
    },
    "archive_project": {
        "what": "Archive {name}",
        "becomes": "it leaves the line",
        "joins": False,
        "link": "/projects",
    },
    "unarchive_project": {
        "what": "Bring back {name}",
        "becomes": "it comes back",
        "joins": False,
        "link": "/projects",
    },
    "forget_project": {
        "what": "Forget {name}",
        "becomes": "it leaves every list",
        "joins": False,
        "link": "/projects",
    },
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
    kind: str
    what: str
    becomes: str
    joins: bool
    link: str | None
    change: str = ""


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
    """Every open owner request the runner hasn't applied yet, from every project, oldest first.

    A ``change`` request marks the row it changes rather than producing its own row.
    ``dismiss`` and ``priority`` are excluded: they make no row.
    Kinds missing from ``WAY`` show as their kind name with "at the next pick".
    """
    rows = conn.execute(
        "SELECT r.id, r.kind, r.subject, r.value, r.project_id, p.name AS project"
        " FROM owner_requests r"
        " JOIN projects p ON p.id = r.project_id"
        " WHERE r.done IS NULL AND r.dismissed IS NULL ORDER BY r.id"
    ).fetchall()

    # Collect change requests: mark the target request if it's a plant or message
    change_targets: dict[int, str] = {}  # request id → "changed" or "cancelling"
    for r in rows:
        if r["kind"] != "change":
            continue
        subject = str(r["subject"] or "")
        if not (subject.isascii() and subject.isdigit() and len(subject) <= 12):
            continue
        target_id = int(subject)
        target = conn.execute(
            "SELECT kind, done FROM owner_requests WHERE id = ?", (target_id,)
        ).fetchone()
        if target is None or target["done"] is not None:
            continue
        if target["kind"] not in ("plant", "plan_message"):
            continue
        try:
            data = json.loads(r["value"] or "") if isinstance(r["value"], str) else None
        except json.JSONDecodeError:
            data = None
        cancel = isinstance(data, dict) and data.get("cancel") is True
        change_targets[target_id] = "cancelling" if cancel else "changed"

    # Build Pending rows
    found: list[Pending] = []
    for r in rows:
        kind = r["kind"]
        # Skip change, dismiss, and priority: they make no row
        if kind in ("change", "dismiss"):
            continue
        # Retired priority also excluded
        if kind == "priority":
            continue

        row_id = r["id"]
        change = change_targets.get(row_id, "")
        what = kind + " at the next pick"
        becomes = "at the next pick"
        joins: bool = False
        link: str | None = None

        way = WAY.get(kind)
        if way is not None:
            what = cast(str, way["what"])
            becomes = cast(str, way["becomes"])
            joins = cast(bool, way["joins"])
            link = cast(str | None, way["link"])

            # Extract card key from subject
            subject = str(r["subject"] or "")
            # For send_back/reject the subject is "<thread>/<proposal id>"; extract the thread part
            card_key = short_key(subject.partition("/")[0]) if subject else ""
            card_title = ""
            if card_key:
                card_row = conn.execute(
                    "SELECT title FROM milestones WHERE key LIKE ? AND project_id = ?"
                    " ORDER BY id LIMIT 1",
                    (f"{card_key}%", r["project_id"]),
                ).fetchone()
                card_title = card_row["title"] if card_row and card_row["title"] else ""

            # Format `what`
            with suppress(KeyError, ValueError):
                what = what.format(
                    key=card_key.upper() if card_key else "",
                    title=card_title,
                    ticket=subject,
                    proposal=subject.partition("/")[2] if "/" in subject else subject,
                    name=r["project"],
                    subject=subject,
                    value=str(r["value"] or ""),
                    card=card_key.upper() if card_key else "",
                )

            # Format `link`
            if link is not None:
                with suppress(KeyError, ValueError):
                    link = link.format(card=card_key, ticket=subject)

            # Override `becomes` for plants with ask/build flags
            if kind == "plant":
                try:
                    data = json.loads(r["value"] or "") if isinstance(r["value"], str) else None
                    if isinstance(data, dict):
                        if data.get("ask") is False:
                            becomes = "a new card, kept as an idea"
                            joins = False
                        elif data.get("build") is True:
                            becomes = "a new card the lead plans; approved on its own"
                except (json.JSONDecodeError, TypeError):
                    pass

            # Override `what` for archive with value "off" (unarchive → "Bring back")
            if kind == "archive":
                try:
                    val = r["value"] or ""
                    if isinstance(val, str) and val.strip() == "off":
                        what = f"Bring back {card_key}"
                except (TypeError, ValueError):
                    pass

            # Override `name` for new_project: use the new project name from
            # value, not the existing project
            if kind == "new_project":
                try:
                    data = json.loads(r["value"] or "") if isinstance(r["value"], str) else None
                    if isinstance(data, dict):
                        new_name = data.get("name", "")
                        if isinstance(new_name, str) and new_name:
                            way_what = cast(str, way["what"])
                            what = way_what.format(
                                key=card_key.upper() if card_key else "",
                                title=card_title,
                                ticket=subject,
                                proposal=subject,
                                name=new_name,
                                subject=subject,
                                value=str(r["value"] or ""),
                                card=card_key.upper() if card_key else "",
                            )
                except (json.JSONDecodeError, TypeError, KeyError, ValueError):
                    pass

        found.append(
            Pending(
                project=str(r["project"]),
                kind=kind,
                what=what,
                becomes=becomes,
                joins=joins,
                link=link,
                change=change,
            )
        )

    return found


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
