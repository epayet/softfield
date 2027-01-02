"""The queue (F279 D6): the whole factory's line, from the plan the runner stored at its last
pick (`metrics.latest_queue_plan`). The page orders nothing itself: it groups the plan's lines
(fast lane, jobs, can go, waits) and folds the waiting ones by the first ticket they wait for.
Factory-wide (F132 D2): ``?project=`` changes the top bar only, each row links with its own.
"""

import sqlite3
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import machine
from factory_dashboard.bar import render
from factory_dashboard.board import Work
from factory_dashboard.coming import _card_titles, _thread_title
from factory_dashboard.line import WAITING_ON
from factory_dashboard.overview import Change, Running, attempt_words, open_changes, running_jobs
from factory_dashboard.queries import DEVELOPER_ROLES, _config
from factory_dashboard.web import Db, Now, Project
from runner import metrics
from runner.dispatch import held_by, is_starred, line_key
from runner.planner import GENERAL, PlannerError, approves, asks, builds, thread_key
from runner.requests import (
    ACCEPT_ADR,
    APPROVE_PLAN,
    ARCHIVE,
    ARCHIVE_PROJECT,
    CHANGE,
    DISMISS,
    DROP_SEED,
    DROP_TICKET,
    FORGET_PROJECT,
    NEW_PROJECT,
    PAUSE,
    PAUSE_PROJECT,
    PLAN_MESSAGE,
    PLANT,
    PROJECT_ORDER,
    QUEUE,
    READ_REPORT,
    READ_UPDATE,
    REJECT,
    REMEMBER,
    REORDER,
    RESERVE,
    RESUME,
    RESUME_PROJECT,
    REVIEW_AGAIN,
    RUN_NOW,
    SAVE_MEMORY,
    SEND_BACK,
    SET_ASIDE,
    SIGNOFF,
    SKIP,
    SPLIT,
    STAR,
    TURN_DOWN,
    UNARCHIVE_PROJECT,
    owners_words,
)
from runner.review_job import PRE_REVIEW
from runner.tasks import short_key

router = APIRouter()

NO_PLAN = "The runner hasn't worked out a plan yet: it does at its next pick."
TICKET = "ticket"
SHOWN = 8  # the rows that can go drawn open; the rest fold into one group
NEXT_IN_LINE = 6  # the Overview's "Next in line" panel: first N non-waiting rows


@dataclass(frozen=True)
class Way:
    """What the page says of one kind of the owner's requests (F358 D2). ``{key}`` is the card's
    upper-case short key and ``{card}`` its short key, ``{title}`` the card's title, ``{words}``
    the owner's own words, ``{proposal}`` the part of a subject after its ``/``, ``{subject}``,
    ``{value}`` and ``{project}`` the request's own."""

    what: str
    becomes: str
    joins: bool = False  # it will start work
    link: str | None = None


_THREAD, _TICKET = "/planning/{card}", "/tickets/{subject}"
WAY: dict[str, Way] = {
    PLANT: Way("Plant · {words}", "a new card; the lead answers it", True, "/planning"),
    PLAN_MESSAGE: Way("Your message on {key}, {title}", "the lead answers it", True, _THREAD),
    SEND_BACK: Way("Sent back on {key}: {proposal}", "the lead revises it", True, _THREAD),
    APPROVE_PLAN: Way("Approve plan · {key}, {title}", "its tickets join the line", True, _THREAD),
    REVIEW_AGAIN: Way("Review {key} again", "its review runs again", True, _THREAD),
    QUEUE: Way("Try again · {subject}", "the ticket joins the line", True, _TICKET),
    NEW_PROJECT: Way("New project · {words}", "its setup runs first", True, "/projects"),
    RUN_NOW: Way("Run now · {subject}", "it goes next, once", True, "/queue"),  # F415 D7
    REORDER: Way("The board's new order", "the line follows it", link="/board"),
    PROJECT_ORDER: Way("The projects' new order", "the line follows it", link="/projects"),
    PAUSE: Way("Pause", "the job in hand stops, then the line holds"),
    RESUME: Way("Resume", "the line goes on"),
    RESERVE: Way("Reserve · {subject} {value}", "the line follows it"),
    SET_ASIDE: Way("Set aside · {subject}", "it leaves the line", link=_TICKET),
    ACCEPT_ADR: Way("Accept ADR {value} · {key}", "accepted; nothing runs", link=_THREAD),
    SIGNOFF: Way("Sign off · {key}, {title}", "signed off; nothing runs", link=_THREAD),
    REJECT: Way("Won't do · {proposal} on {key}", "closed; nothing runs", link=_THREAD),
    ARCHIVE: Way("Archive {key}", "nothing runs", link=_THREAD),
    STAR: Way("Star {key}", "its replies go first", link=_THREAD),  # F333 D3
    DROP_SEED: Way("Remove seed · {key}", "nothing runs", link="/board"),
    DROP_TICKET: Way("Remove ticket · {subject}", "nothing runs", link=_TICKET),  # F231 D1
    TURN_DOWN: Way("Turn down · {subject}", "the idea is turned down; nothing runs"),  # F357
    SPLIT: Way("Split {key} back", "it is its own card again", link=_THREAD),  # F311 D2
    REMEMBER: Way("Memory line · {subject}", "kept or dropped; nothing runs"),
    SAVE_MEMORY: Way("Memory file · {subject}", "saved; nothing runs", link="/memory"),
    PAUSE_PROJECT: Way("Pause {project}", "its tickets wait", link="/projects"),
    RESUME_PROJECT: Way("Resume {project}", "its tickets go on", link="/projects"),
    ARCHIVE_PROJECT: Way("Archive {project}", "it leaves the line", link="/projects"),
    UNARCHIVE_PROJECT: Way("Bring back {project}", "it comes back", link="/projects"),
    FORGET_PROJECT: Way("Forget {project}", "it leaves every list", link="/projects"),
}
BRING_BACK = Way("Bring back {key}", "nothing runs", link=_THREAD)  # an archive whose value is off
UNSTAR = Way("Unstar {key}", "its replies take their place again", link=_THREAD)  # a star, off
TO_ALL = Way("Your message on the General thread", "the lead answers it", True, _THREAD)
APPROVE_WITH_NOTE = Way(  # a send_back with "approve": true (ADR 67)
    "Approved with a note · {key}, {title}",
    "the lead works it in, then its tickets join the line",
    True,
    _THREAD,
)
KEPT = "a new card, kept as an idea"  # a plant that doesn't ask the lead
BUILT = "a new card the lead plans; approved on its own"  # a plant to build (ADR 57)
# A change marks its request's row; priority is retired; a skip acts within a minute, not at the
# pick, and shows on the running row instead (F381 D5); a report or an update seen asks for no
# work (F59 D14)
NO_ROW = (CHANGE, DISMISS, "priority", READ_REPORT, READ_UPDATE, SKIP)
CHANGED = "changed"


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
    # F333 D4: a reply of a starred thread (`dispatch.is_starred`); tickets never are
    starred: bool = False
    skipping: bool = False  # an open skip names the job on this row (F381 D5)
    takes: Row | None = None  # on a row at work: the line that goes if it is skipped
    asked: bool = False  # the newest open run_now names this row (F415 D7)
    hand: Row | None = None  # the job in hand, which Run this now stops or waits for

    @property
    def is_ticket(self) -> bool:
        return self.kind == TICKET

    @property
    def key(self) -> str:
        """The row as its id column names it, and as a request about it does."""
        return line_key(self.kind, self.subject)

    @property
    def job_key(self) -> str:
        """The job at work here as a skip names it (F381 D1, ``runner.runs.in_flight_key``): its
        ticket's id, even on its escalation or last attempt, else the row's kind and subject."""
        return self.at_work.ticket if self.at_work and self.at_work.ticket else self.key

    @property
    def skippable(self) -> bool:
        """Whether Working now offers a skip of this row, or shows the one asked: not while the
        job waits for Claude, and never Copilot's pre-review, which the runner runs outside the
        queue's turn (``runner.runs.SKIP_NOT_HERE``). A review's round can be skipped (F416)."""
        if self.at_work is None or self.kind == PRE_REVIEW:
            return False
        return self.skipping or not self.at_work.waiting_clock

    @property
    def runnable(self) -> bool:
        """Whether the row has Run this now (F415 D6): it can go by the runner's own rule
        (``dispatch.held_by``), isn't the job in hand, and isn't Copilot's pre-review, which
        runs by itself when nothing else can."""
        if self.at_work is not None or self.kind == PRE_REVIEW or held_by(self.waits):
            return False
        hand = self.hand
        return hand is None or (hand.project, hand.job_key) != (self.project, self.key)

    @property
    def css(self) -> str:
        return self.who if self.is_ticket and self.who else "job"

    @property
    def classes(self) -> str:
        """The list item's classes; a row at work takes the colour of who works on it."""
        if self.at_work is None:
            return f"{self.css} run-next" if self.asked else self.css
        held = " held" if self.at_work.waiting_clock else ""
        skip = " skipping" if self.skipping else ""
        job = "" if self.is_ticket else "job "
        return f"{job}at-work {self.at_work.who}{held}{skip}"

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
        if self.skipping:
            return "Skipping…"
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
    """One of the owner's requests on its way (F358 D2): what it is, what the next pick makes of
    it, and where it lives (with its project, the queue being factory-wide)."""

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


def _takes(rows: list[Row], at: Row) -> Row | None:
    """The line that goes if the job on ``at`` is skipped (F381 D4): the first one after it, in
    its project, that can go and isn't that same job's."""
    return next(
        (
            r
            for r in rows
            if r.n > at.n
            and r.project == at.project
            and r.at_work is None
            and r.subject != at.job_key
            and (r.group == "go" or (r.group != "waits" and r.waits is None))
        ),
        None,
    )


def _run_now(rows: list[Row], asked: tuple[str, str] | None) -> list[Row]:
    """The rows with the open run_now on them (F415 D7): the row it names is marked, each row
    not at work knows the job in hand (the first one that can be stopped, else the first), and
    that job shows as skipping for the asked row, unless it can't be stopped (D3)."""
    working = [r for r in rows if r.at_work is not None]
    hand = next((r for r in working if r.skippable), working[0] if working else None)
    rows = [
        r if r.at_work else replace(r, hand=hand, asked=(r.project, r.key) == asked) for r in rows
    ]
    row = next((r for r in rows if r.asked), None)
    if row is None or hand is None or not hand.skippable or not row.runnable:
        return rows
    return [replace(r, skipping=True, takes=row) if r.n == hand.n else r for r in rows]


def build(
    plan: dict[str, Any],
    live: Sequence[Running] = (),
    max_attempts: Mapping[str, int] | None = None,
    starred: Mapping[str, frozenset[str]] | None = None,
    skipped: Collection[tuple[str, str]] = (),
    run_now: tuple[str, str] | None = None,
) -> Queue:
    """The page's groups from a stored plan, its rows numbered in its order; ``live`` jobs mark
    the rows they work on, ``max_attempts`` (by project) completes their attempt; ``skipped``
    holds the open skips, as (project, job key), and ``run_now`` the newest open run_now, as
    (project, row key)."""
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
            starred=is_starred(
                line["kind"], line["subject"], (starred or {}).get(line["project"], frozenset())
            ),
        )
        for i, line in enumerate(plan["lines"], start=1)
    ]
    rows = _at_work(rows, live, max_attempts or {})
    rows = [
        row
        if row.at_work is None
        else replace(row, skipping=(row.project, row.job_key) in skipped, takes=_takes(rows, row))
        for row in rows
    ]
    rows = _run_now(rows, run_now)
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
    """Every open owner request the runner hasn't applied yet, oldest first (F358 D1), from every
    project but a forgotten one, whose requests no pick applies. A change marks the row it
    changes, as the desk shows it (``open_changes``), and has none of its own; a kind missing from
    ``WAY`` shows by its name, so a new one is never hidden."""
    rows = conn.execute(
        "SELECT r.*, p.name AS project FROM owner_requests r JOIN projects p ON p.id = r.project_id"
        " WHERE r.done IS NULL AND r.dismissed IS NULL AND p.paused IS NOT ? ORDER BY r.id",
        (metrics.FORGOTTEN,),
    ).fetchall()
    titles: dict[int, dict[str, str]] = {}
    changes: dict[int, dict[str, Change]] = {}
    found: list[Pending] = []
    for r in rows:
        kind, subject, value = r["kind"], str(r["subject"] or ""), str(r["value"] or "")
        if kind in NO_ROW:
            continue
        project_id = r["project_id"]
        if project_id not in titles:
            titles[project_id] = _card_titles(conn, project_id)
            changes[project_id] = open_changes(conn, project_id)
        way = WAY.get(kind) or Way(kind, "at the next pick")
        becomes, joins = way.becomes, way.joins
        if kind == PLANT and builds(value):
            becomes = BUILT
        elif kind == PLANT and not asks(value):
            becomes, joins = KEPT, False
        elif kind == ARCHIVE and value == "off":
            way = BRING_BACK
        elif kind == STAR and value == "off":
            way, becomes = UNSTAR, UNSTAR.becomes
        elif kind == SEND_BACK and approves(value):
            way, becomes = APPROVE_WITH_NOTE, APPROVE_WITH_NOTE.becomes
        card = _card(subject)
        if kind == PLAN_MESSAGE and card == GENERAL:
            way = TO_ALL
        fields = {
            "key": card.upper(),
            "card": card,
            "title": _thread_title(card, titles[project_id]),
            "words": _words(r),
            "proposal": subject.partition("/")[2],
            "subject": subject,
            "value": value,
            "project": r["project"],
        }
        change = changes[project_id].get(str(r["id"]))
        found.append(
            Pending(
                r["project"],
                kind,
                way.what.format_map(fields),
                becomes,
                joins,
                way.link and f"{way.link.format_map(fields)}?project={quote(r['project'])}",
                "" if change is None else "cancelling" if change.cancel else CHANGED,
            )
        )
    return found


def open_skips(conn: sqlite3.Connection) -> set[tuple[str, str]]:
    """The skips the runner hasn't answered yet, as (project, job key)."""
    rows = conn.execute(
        "SELECT p.name AS project, r.subject FROM owner_requests r"
        " JOIN projects p ON p.id = r.project_id"
        " WHERE r.done IS NULL AND r.dismissed IS NULL AND r.kind = ?",
        (SKIP,),
    ).fetchall()
    return {(r["project"], str(r["subject"])) for r in rows}


def open_run_now(conn: sqlite3.Connection) -> tuple[str, str] | None:
    """The newest run_now the runner hasn't answered yet, as (project, row key): the one that
    wins, whichever project it is of (F415 D1)."""
    row = conn.execute(
        "SELECT p.name AS project, r.subject FROM owner_requests r"
        " JOIN projects p ON p.id = r.project_id"
        " WHERE r.done IS NULL AND r.dismissed IS NULL AND r.kind = ? AND p.paused IS NOT ?"
        " ORDER BY r.id DESC LIMIT 1",
        (RUN_NOW, metrics.FORGOTTEN),
    ).fetchone()
    return None if row is None else (row["project"], str(row["subject"]))


def _card(subject: str) -> str:
    """The card a request's subject names, as its short key (``f7`` of ``f7/adr-23``); "" when it
    names none (a ticket, ``week``)."""
    try:
        return thread_key(subject.partition("/")[0])
    except PlannerError:
        return ""


def _words(row: sqlite3.Row) -> str:
    """The owner's words a request carries, as a row names them: their title (a one-box note's
    is its first words, ``planner.heading``), else their first 80 characters; "your idea" for a
    seed's plant, whose words are its card's."""
    words = owners_words(row)
    return (words.title or words.text[:80]) if words else "your idea"


def lit_plan(conn: sqlite3.Connection, now: datetime) -> Queue | None:
    """The stored plan with its rows at work lit, or None when no plan is stored."""
    plan = metrics.latest_queue_plan(conn)
    if plan is None:
        return None
    projects = sorted({line["project"] for line in plan["lines"]})
    live = live_jobs(conn, projects, now)
    configs = {name: _config(conn, name) for name in {job.project for job in live}}
    max_attempts = {name: c.max_attempts for name, c in configs.items() if c is not None}
    # F333: starred threads per project, so a star in one project doesn't leak to another
    per_project: dict[str, frozenset[str]] = {}
    for p in projects:
        found = metrics.find_project(conn, p)
        if found is not None:
            per_project[p] = metrics.starred_threads(conn, found)
    skips, run_now = open_skips(conn), open_run_now(conn)
    return build(plan, live, max_attempts, per_project, skips, run_now)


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
