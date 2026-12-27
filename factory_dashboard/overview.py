"""The Overview (ADR 13 item 3.1, f1 D3, D4, D7, D8), and the worked example for a page: an
``APIRouter``, its own SQL in plain functions that return data, a template extending
``base.html``, and a chart's data for ``static/charts.js`` (D5).

Top to bottom: Needs you and Now (one htmx partial at ``/live``), the Claude
allowance, and the line on the floor.
"""

import json
import sqlite3
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any, TypedDict
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import queries
from factory_dashboard.app import factory_status, factory_wide_status, render
from factory_dashboard.away import away_cards, away_every
from factory_dashboard.meters import (
    agent_allowances,
    claude_pace,
    claude_room,
    copilot_pace,
    reserve_switches,
)
from factory_dashboard.queries import ago
from factory_dashboard.web import Db, Now, Project
from runner import metrics, ticket_checks
from runner.planner_job import REPORT_ITEM
from runner.requests import CHANGE, PLANT, READ_REPORT, owners_words
from runner.tasks import milestone_order, short_key

if TYPE_CHECKING:
    from factory_dashboard.board import Board  # board.py imports from here
    from factory_dashboard.coming import DeskItem  # coming.py imports from here

router = APIRouter()

LIVE = timedelta(minutes=2)  # D3: an older heartbeat means the runner stopped
# Now is for the real runs (owner, 2026-10-04): a bench's runs (command 'bench') are left out.


def _age(now: datetime, at: str | None) -> timedelta | None:
    return now - datetime.fromisoformat(at) if at else None


def _drain(key: str) -> str:
    """The command that works through the queue: `runner run`, the standing command (ADR 17),
    whichever milestone ``key`` the work is in."""
    return "softfield run"


def every_project(conn: sqlite3.Connection, project: str) -> list[str]:
    """F132 D4: the projects a factory-wide view shows, in the owner's order: those
    ``metrics.projects_in_order`` gives (a forgotten one left out), or ``[project]`` when it
    gives none. Nothing else decides which projects count."""
    return [p.name for p in metrics.projects_in_order(conn)] or [project]


def on_the_floor(conn: sqlite3.Connection, project: str, now: datetime) -> list[str]:
    """F262 D4: the projects the live lanes and the floor draw: ``every_project``'s, less an
    archived one, which stays only while a job of it still runs (it shows until it ends).
    Needs you and the history keep ``every_project``."""
    shelved = {p.name for p in metrics.projects_in_order(conn) if metrics.is_archived(p)}
    return [
        name
        for name in every_project(conn, project)
        if name not in shelved or any(job.live for job in running_jobs(conn, name, now))
    ]


# --- Running now and the runner's heartbeat (D3) ------------------------------------------


@dataclass(frozen=True)
class Running:
    job: int
    role: str
    agent: str
    attempt: int
    ticket: str | None
    title: str | None
    difficulty: int | None
    milestone: str | None
    m_title: str | None
    run_dir: str
    elapsed: timedelta
    heartbeat: timedelta | None  # how long ago the run last beat
    tokens_in: int | None
    tokens_cached: int | None
    steps: int | None
    waiting_until: str | None = None  # ISO time while the run pauses for a limit
    reserve: bool = False  # the owner said yes to Claude's reserve for this command
    project: str = ""  # whose job it is: its plate and its links (F132 D2)

    @property
    def job_card(self) -> dict[str, str] | None:
        """The card a ticketless job works on (F62 D1), from ``job_card``."""
        if self.ticket:
            return None
        return job_card(self.role, self.milestone, self.m_title)

    @property
    def live(self) -> bool:
        return self.heartbeat is not None and self.heartbeat < LIVE

    @property
    def waiting_clock(self) -> str | None:
        return _clock(self.waiting_until)


def _clock(at: str | None) -> str | None:
    return queries.local(at).strftime("%H:%M") if at else None


def attempt_words(job: Running, max_attempts: int | None) -> str | None:
    """The attempt line for the bar or the Now panel, or None when the role doesn't carry
    an attempt meaning a try (planner, review, checkpoint, direction, setup…)."""
    if job.role not in ("developer", "last-attempt", "lead-ticket"):
        return None
    if job.role == "lead-ticket":
        return f"attempt {job.attempt}"
    if max_attempts is None:
        return f"attempt {job.attempt}"
    if job.role == "last-attempt":
        return f"attempt {job.attempt} of {max_attempts}, the last"
    return f"attempt {job.attempt} of {max_attempts}"


@dataclass(frozen=True)
class LiveRun:
    """A live run, for what it does between jobs (f1 D3, amended)."""

    run_dir: str
    activity: str | None
    waiting_until: str | None
    reserve: bool
    title: str | None = None
    project: str = ""

    @property
    def waiting_clock(self) -> str | None:
        return _clock(self.waiting_until)


def live_runs(conn: sqlite3.Connection, project: str, now: datetime) -> list[LiveRun]:
    """Runs that haven't ended and beat less than ``LIVE`` ago, oldest first."""
    rows = conn.execute(
        "SELECT r.run_dir, r.heartbeat, r.activity, r.waiting_until, r.reserve,"
        " p.name AS project_name FROM runs r"
        " JOIN projects p ON p.id = r.project_id"
        " WHERE p.name = ? AND r.ended IS NULL AND r.heartbeat IS NOT NULL"
        " AND coalesce(r.command, '') != 'bench' ORDER BY r.id",
        (project,),
    ).fetchall()
    found: list[LiveRun] = []
    for r in rows:
        age = _age(now, r["heartbeat"])
        if age is None or age >= LIVE:
            continue
        activity = r["activity"]
        title: str | None = None
        if activity and " · " in activity:
            # "waiting for Claude · f2-06-overview-allowances until 01:40"
            parts = activity.split(" · ")
            if len(parts) >= 2:
                ticket_word = parts[1].split()[0]
                trow = conn.execute(
                    "SELECT title FROM tickets WHERE ticket = ? AND project_id = "
                    "(SELECT id FROM projects WHERE name = ?)",
                    (ticket_word, project),
                ).fetchone()
                if trow and trow["title"]:
                    title = trow["title"]
        found.append(
            LiveRun(
                r["run_dir"], r["activity"], r["waiting_until"], bool(r["reserve"]), title, project
            )
        )
    return found


# What a ticketless job does, in one line, by its role (F62 D2); another role has no line.
ROLE_LINES = {
    "review": "The lead reads what {key} built, before it's yours to sign off",
    "planner": "The lead answers you on {key}'s thread",
    "checkpoint": "A checkpoint reads {key}'s latest merged tickets",
    "pre-review": "Copilot reads {key} before the lead's review",
}


def job_card(role: str, milestone: str | None, title: str | None) -> dict[str, str] | None:
    """F62 D1: the card a ticketless job works on, as its upper-case short key, its title
    (``milestones.title``, else empty) and the role's line; None with no card or another role.
    Every place that names a ticketless job's card calls this."""
    line = ROLE_LINES.get(role)
    if not milestone or line is None:
        return None
    key = short_key(milestone).upper()
    return {"key": key, "title": title or "", "line": line.format(key=key)}


def running_jobs(conn: sqlite3.Connection, project: str, now: datetime) -> list[Running]:
    """Every job still ``running``, oldest first, live or not."""
    rows = conn.execute(
        "SELECT j.id, j.role, j.agent, j.attempt, j.started, j.tokens_in, j.tokens_cached, j.steps,"
        " t.ticket, t.title, t.difficulty, m.key AS milestone, m.title AS m_title,"
        " r.run_dir, r.heartbeat, r.waiting_until, r.reserve"
        " FROM jobs j JOIN runs r ON r.id = j.run_id JOIN projects p ON p.id = r.project_id"
        " LEFT JOIN tickets t ON t.id = j.ticket_id"
        " LEFT JOIN milestones m ON m.id = j.milestone_id"
        " WHERE p.name = ? AND j.outcome = 'running' AND coalesce(r.command, '') != 'bench'"
        " ORDER BY j.started, j.id",
        (project,),
    ).fetchall()
    return [
        Running(
            job=row["id"],
            role=row["role"],
            agent=row["agent"],
            attempt=row["attempt"],
            ticket=row["ticket"],
            title=row["title"],
            difficulty=row["difficulty"],
            milestone=row["milestone"],
            m_title=row["m_title"],
            run_dir=row["run_dir"],
            elapsed=_age(now, row["started"]) or timedelta(0),
            heartbeat=_age(now, row["heartbeat"]),
            tokens_in=row["tokens_in"],
            tokens_cached=row["tokens_cached"],
            steps=row["steps"],
            waiting_until=row["waiting_until"],
            reserve=bool(row["reserve"]),
            project=project,
        )
        for row in rows
    ]


def pause_words(conn: sqlite3.Connection, project: str, now: datetime) -> str | None:
    """The owner's pause for Now, in the top bar's own words (f28-02): held, asked, or a
    resume asked; None otherwise. The top bar holds the one Pause/Resume button."""
    status = factory_status(conn, project, now)
    return status.words if status.button == "resume" or status.words == "Resuming…" else None


def runner_live(conn: sqlite3.Connection, project: str, now: datetime) -> bool:
    """A run that hasn't ended and beat less than ``LIVE`` ago."""
    return bool(live_runs(conn, project, now))


# --- the queue (D4) -----------------------------------------------------------------------


@dataclass(frozen=True)
class Queued:
    ticket: str
    title: str | None
    kind: str | None
    difficulty: int | None
    milestone: str | None
    waits_for: str | None = None
    project: str = ""


def queue(
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
) -> list[Queued]:
    """Tickets whose dependencies are all done first, then the waiting ones, in
    the order ``pick_next`` would take them (the queue's place first, F222 D5).  Tickets with
    a running job are excluded."""
    rows = conn.execute(
        "SELECT t.ticket, t.title, t.kind, t.difficulty, t.depends_on, m.key AS milestone"
        " FROM tickets t"
        " JOIN projects p ON p.id = t.project_id"
        " LEFT JOIN milestones m ON m.id = t.milestone_id"
        " WHERE p.name = ? AND t.state = 'ready'",
        (project,),
    ).fetchall()
    # Tickets with a running job are excluded.
    running = {
        row["ticket"]
        for row in conn.execute(
            "SELECT t.ticket FROM jobs j"
            " JOIN runs r ON r.id = j.run_id"
            " JOIN projects p ON p.id = r.project_id"
            " JOIN tickets t ON t.id = j.ticket_id"
            " WHERE p.name = ? AND j.outcome = 'running'",
            (project,),
        ).fetchall()
    }
    # Live runs whose activity starts with "waiting for Claude".
    live = live_runs(conn, project, now)
    waiting_claude = any(
        act and act.startswith("waiting for Claude") for act in (r.activity for r in live)
    )
    # All ticket states keyed by ticket id for depends_on lookups.
    all_states = {
        row["ticket"]: row["state"]
        for row in conn.execute(
            "SELECT t.ticket, t.state FROM tickets t"
            " JOIN projects p ON p.id = t.project_id"
            " WHERE p.name = ?",
            (project,),
        ).fetchall()
    }
    done = {tid for tid, st in all_states.items() if st == "done"}
    places = queries.board_places(conn, project)
    found: list[Queued] = []
    for r in rows:
        if r["ticket"] in running:
            continue
        waits: str | None = None
        if r["kind"] == "lead" and waiting_claude:
            waits = "waits for Claude"
        elif r["depends_on"]:
            deps = json.loads(r["depends_on"])
            for dep in deps:
                if dep not in done:
                    dep_state = all_states.get(dep, "unknown")
                    if dep_state == "escalated":
                        waits = f"waits for {dep}'s escalation"
                    else:
                        waits = f"waits for {dep}"
                    break
        found.append(
            Queued(
                ticket=r["ticket"],
                title=r["title"],
                kind=r["kind"],
                difficulty=r["difficulty"],
                milestone=r["milestone"],
                waits_for=waits,
                project=project,
            )
        )
    ready_now = [q for q in found if q.waits_for is None]
    waiting = [q for q in found if q.waits_for is not None]

    def order(q: Queued) -> tuple[int, tuple[str, int], str]:
        own = queries.place(places, queries.place_key(q.milestone, q.ticket))
        return own, milestone_order(q.milestone or "m0"), q.ticket

    return sorted(ready_now, key=order) + sorted(waiting, key=order)


# --- changes to waiting requests (F14) ----------------------------------------------------


CANCELLING = "cancelling at the runner's next pick"


@dataclass(frozen=True)
class Change:
    """An open ``change`` on a waiting request (F14 D1), as its row shows it at once."""

    id: int  # the change's own request: its status polls
    cancel: bool
    title: str  # an edit's new title; "" for a cancel, or for words that give none
    text: str = ""  # an edit's latest text; "" for a cancel


def open_changes(conn: sqlite3.Connection, project_id: int) -> dict[str, Change]:
    """The open changes by the id of the request each names. The runner applies them in
    order (F14 D2): a cancel wins, then the latest edit."""
    rows = conn.execute(
        "SELECT id, subject, value FROM owner_requests"
        " WHERE project_id = ? AND kind = ? AND done IS NULL ORDER BY id",
        (project_id, CHANGE),
    ).fetchall()
    found: dict[str, Change] = {}
    for r in rows:
        subject = str(r["subject"] or "")
        if subject in found and found[subject].cancel:
            continue
        try:
            cancel = json.loads(r["value"] or "") == {"cancel": True}
        except json.JSONDecodeError:
            cancel = False
        # an edit carries a plant's words: read as leniently as the plant's own
        words = owners_words({"kind": PLANT, "subject": None, "value": r["value"]})
        found[subject] = Change(
            r["id"],
            cancel,
            words.title if words and not cancel else "",
            words.text if words else "",
        )
    return found


# --- Needs you (D8) -----------------------------------------------------------------------


REVIEW_STOP = "review-stop"  # the runner's owner item when a review stopped
REPORT = "report"  # the runner's owner item when a weekly report landed (F59 D14)


def _week_of(monday: str) -> str:
    day = date.fromisoformat(monday)
    return f"Week of {day.day} {day:%b}"


# --- a new report on the desk (f59-14, F59 D14) -------------------------------------------


def unread_reports(conn: sqlite3.Connection) -> set[tuple[str, str]]:
    """The (project, Monday) of every open ``report`` item the owner hasn't opened: one with a
    ``read_report`` waiting for the runner is opened already."""
    rows = conn.execute(
        "SELECT p.name, i.subject FROM owner_items i JOIN projects p ON p.id = i.project_id"
        " WHERE i.kind = ? AND i.resolved IS NULL AND NOT EXISTS (SELECT 1 FROM owner_requests r"
        " WHERE r.project_id = i.project_id AND r.kind = ? AND r.subject = i.subject"
        " AND r.done IS NULL)",
        (REPORT_ITEM, READ_REPORT),
    ).fetchall()
    return {(row[0], row[1]) for row in rows}


@dataclass(frozen=True)
class Need:
    id: str  # stable while the need is open, so notify.js tells a new one (f5-12)
    kind: str
    text: str
    command: str | None = None
    ticket: str | None = None
    subject: str | None = None
    project: str = ""
    on_its_way: bool = False  # the owner answered it; the runner takes it at its next pick


def needs_you(
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
    jobs: list[Running],
    waiting: list[Queued],
) -> list[Need]:
    """Open owner items, newest first; then what the dashboard sees itself: a runner whose
    heartbeat stopped mid-job (a dead runner can't write that), and a queue left waiting."""
    items = conn.execute(
        "SELECT o.id, o.kind, o.subject, o.text, o.command FROM owner_items o"
        " JOIN projects p ON p.id = o.project_id WHERE p.name = ? AND o.resolved IS NULL"
        " ORDER BY o.created DESC, o.id DESC",
        (project,),
    ).fetchall()
    asked = {
        r["subject"]
        for r in conn.execute(
            "SELECT r.subject FROM owner_requests r JOIN projects p ON p.id = r.project_id"
            " WHERE p.name = ? AND r.kind = 'review_again' AND r.done IS NULL",
            (project,),
        )
    }
    unread = unread_reports(conn)
    found = [
        Need(
            f"{project}/owner-{i['id']}",
            i["kind"],
            _week_of(i["subject"]) if i["kind"] == REPORT else i["text"] or i["subject"],
            # a stopped review is started again with its button, never a command (F97)
            None if i["kind"] == REVIEW_STOP else i["command"],
            None,
            i["subject"],
            project,
            on_its_way=i["kind"] == REVIEW_STOP and i["subject"] in asked,
        )
        for i in items
        # opening the report shows at once: the item goes while its request waits
        if i["kind"] != REPORT or (project, i["subject"]) in unread
    ]
    stopped: dict[str, Running] = {}
    for job in jobs:
        if not job.live:
            stopped.setdefault(job.run_dir, job)
    for job in stopped.values():
        when = f" {ago(job.heartbeat)} ago" if job.heartbeat else ""
        found.append(
            Need(
                f"{project}/runner-{job.run_dir}",
                "runner",
                f"The runner's heartbeat stopped{when} mid-job: a crash or a closed terminal."
                " Rerun it; it picks up where it stopped.",
                _drain(job.milestone) if job.milestone else None,
                ticket=job.ticket,
                project=project,
            )
        )
    # one runner serves every project (ADR 30): it is idle only with no project's run live
    if waiting and not any(runner_live(conn, p, now) for p in every_project(conn, project)):
        n = len(waiting)
        text = f"{n} ticket{'s' if n != 1 else ''} waiting and the runner is idle."
        command = _drain(waiting[0].milestone or "")
        found.append(Need(f"{project}/queue", "queue", text, command, project=project))
    return found


# --- notices (D1: f114-01) ---------------------------------------------------


class Notices(TypedDict):
    title: str
    body: str
    link: str


def notices(
    open_needs: list[Need],
    card_titles: dict[str, str],
    project: str,
    proposals: Sequence["DeskItem"],
) -> dict[str, Notices]:
    """For every open need, its title, body and link, worded from the item's kind and its card.

    The card's title comes from ``card_titles``; a card with no title in the database shows its
    key.  The general thread is titled "General".
    """

    found: dict[str, Notices] = {}
    for need in open_needs:
        if need.kind == "planning":
            card = need.subject or need.id
            title = card_titles.get(card, card)
            if card == "general":
                title = "General"
            if need.text and need.text.startswith("The lead couldn't answer"):
                found[need.id] = {
                    "title": f"The lead couldn't answer: {title}",
                    "body": "Send your message again",
                    "link": f"/planning/{card}?project={quote(project)}",
                }
                continue
            # Count open proposals for this card (not on their way).
            count = sum(
                sum(1 for part in p.parts if not part.on_its_way) or 1  # one item a card (F51)
                for p in proposals
                if p.link.startswith(f"/planning/{card}/proposals/") and not p.on_its_way
            )
            if count == 0:
                body = "Your answer is wanted"
            elif count == 1:
                body = "1 proposal to review"
            else:
                body = f"{count} proposals to review"
            found[need.id] = {
                "title": f"The lead replied: {title}",
                "body": body,
                "link": f"/planning/{card}?project={quote(project)}",
            }
        elif need.kind == "signoff":
            key = short_key(need.subject or need.id)
            title = card_titles.get(key, key)
            found[need.id] = {
                "title": f"Ready for your sign-off: {title}",
                "body": "Reviewed, waits for you",
                "link": f"/planning/{key}?project={quote(project)}",
            }
        elif need.kind == REVIEW_STOP:
            key = short_key(need.subject or need.id)
            title = card_titles.get(key, key)
            found[need.id] = {
                "title": f"The review stopped: {title}",
                "body": need.text,
                "link": f"/planning/{key}?project={quote(project)}",
            }
        elif need.kind == metrics.CANT_START:  # on the desk, not the Overview (F236 D7)
            found[need.id] = {
                "title": "A project can't start",
                "body": need.text,
                "link": f"/planning?project={quote(project)}",
            }
        else:  # a kind not named here still notifies (F114 review F1)
            found[need.id] = {
                "title": _OVERVIEW_TITLES.get(need.kind, NEEDS_YOU),
                "body": need.text,
                "link": f"/?project={quote(project)}",
            }
    return found


NEEDS_YOU = "Something needs you"
# The items that open the Overview, by kind (D1); all the work done is notify.js's own
_OVERVIEW_TITLES = {
    "adr": "A decision for you",
    REPORT: "A weekly report is in",
    "push": "A push to GitHub waits",
    "blocked": "A ticket is blocked",
    "escalated": "A ticket is blocked",
    "reserve": "Claude's allowance: your choice",
    "five-hour": "Claude's allowance: your choice",
    ticket_checks.MAIN_RED_KIND: "A check fails on main",
    "runner": "The runner stopped",
    "queue": "The runner is idle",
}


# --- the routes ---------------------------------------------------------------------------


def _live_context(
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
    *,
    line: dict[str, Any] | None = None,
    cards: "Mapping[str, Board] | None" = None,
) -> dict[str, object]:
    """What the ``/live`` partial draws: Needs you, Now (what works) and the Queue (the runner's
    stored plan, F339 D1), for the whole factory (F132 D2): every project's, the same whichever
    project is picked. ``cards`` are the projects' boards by name and ``line`` the floor
    (every project's, F132 D9), when handed in; else each is built once here (F228)."""
    from factory_dashboard.board import board  # board.py imports from here
    from factory_dashboard.line import glance, live_line  # line.py imports from here

    names = every_project(conn, project)
    # F262 D4: an archived project's needs and its running job still show; its lanes don't
    floor = on_the_floor(conn, project, now)
    boards = dict(cards or {})
    for name in names:
        if name not in boards:
            boards[name] = board(conn, name, now)
    if line is None:
        line = live_line(conn, project, now.astimezone(), cards=boards, projects=floor)
    found = {name: _project_live(conn, name, now, line=line, cards=boards[name]) for name in names}
    # the picked project's own: the Planning tab's count, its notices, the reserve's cards
    own = found.get(project) or _project_live(conn, project, now, line=line)
    every = [found[name] for name in names]

    # Now (F132): every project's live job; with none, one line for the runner, the run the
    # top bar names
    jobs = sorted(
        (job for p in every for job in p.jobs if job.live), key=lambda j: j.elapsed, reverse=True
    )
    # F272 D2: each job's attempt pill, the bar's words; a project's config read only for a try
    job_pills: dict[int, str | None] = {}
    for job in jobs:
        tries = job.role in ("developer", "last-attempt") and job.project
        config = queries._config(conn, job.project) if tries else None
        job_pills[job.job] = attempt_words(job, config.max_attempts if config else None)
    status = factory_wide_status(conn, project, now)
    leading = status.project or project
    runs = [] if jobs else live_runs(conn, leading, now)[:1]

    # Needs you (D6, F97 D2): one desk plate a project with something on it (its count, no
    # titles), then every project's other items
    desks = [{"project": p.name, "count": len(p.items)} for p in every if p.items]
    # F97 D3: what stops the line shows in Now, not in Needs you
    stops = ("runner", "queue", ticket_checks.MAIN_RED_KIND)
    line_stops = [n for p in every for n in p.needs if n.kind in stops]
    needs = [n for p in every for n in p.needs if n.kind not in stops]

    from factory_dashboard.queue import NO_PLAN, lit_plan  # queue.py imports this module

    return {
        "needs": needs,
        "line_stops": line_stops,
        "desks": desks,
        "planning_count": len(own.items),  # the Planning tab's count, refreshed by /live
        **_phone_facts(
            conn, project, now, names, own.open_needs, running=any(p.jobs for p in every)
        ),
        "no_plan": NO_PLAN,
        "running": jobs,
        "job_pills": job_pills,
        "runs": runs,
        # the owner's pause on Now (f5-18), as the top bar words it (f28-02)
        "pause_words": pause_words(conn, leading, now),
        # Claude's allowance and its reserve switches, below Now (f8-06)
        # Copilot's month pace (f314-01)
        "allowance": agent_allowances(conn, now),
        "switches": reserve_switches(conn, project, now),
        "reserve_cards": own.reserve_cards,  # named under them (F172 D6)
        "pace": claude_pace(conn, project, now),  # the week meter's post and plate (f9-29)
        "copilot_pace": copilot_pace(conn, now),
        "room": claude_room(conn, project, now),  # the "Room to spare" plate (ADR 66)
        "plan": lit_plan(conn, now),
        "glance": glance(line),  # the floor's strip, under Now (F199 D6)
    }


def _phone_facts(
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
    names: list[str],
    open_needs: list[Need],
    *,
    running: bool,
) -> dict[str, object]:
    """What ``#live-facts`` carries for notify.js, for ``/live`` and ``/live/bar`` alike (F324
    D7): the notices of ``project``'s ``open_needs`` and of every other project's open items,
    and whether all the work is done (no job ``running`` in ``names``, none planned)."""
    from factory_dashboard.coming import _card_titles  # coming.py imports from overview
    from factory_dashboard.planning import _open_proposals  # planning.py imports from overview

    # D1: word each notice from the item's kind and its card
    project_id = metrics.find_project(conn, project)
    card_titles: dict[str, str] = {}
    proposals: Sequence[DeskItem] = []
    if project_id is not None:
        card_titles = _card_titles(conn, project_id)
        proposals = _open_proposals(conn, project_id, now)
    notice_data = notices(open_needs, card_titles, project, proposals)
    # Cross-project notices: every other project's open items, prefixed with project name
    for name in names:
        if name == project:
            continue
        other_id = metrics.find_project(conn, name)
        if other_id is None:
            continue
        other_items = [
            i
            for i in metrics.open_owner_items(conn, other_id)
            if i["kind"] != REPORT or (name, i["subject"]) in unread_reports(conn)
        ]
        if not other_items:
            continue
        other_needs: list[Need] = []
        for i in other_items:
            other_needs.append(
                Need(
                    f"owner-{i['id']}",
                    i["kind"],
                    _week_of(i["subject"]) if i["kind"] == REPORT else i["text"] or i["subject"],
                    i["command"],
                    None,
                    i["subject"],
                )
            )
        other_notices = notices(
            other_needs,
            _card_titles(conn, other_id),
            name,
            _open_proposals(conn, other_id, now),
        )
        for oid, notice in other_notices.items():
            key = f"{name}/{oid}"
            notice["title"] = f"{name}: {notice['title']}"
            notice_data[key] = notice
    return {"notices": notice_data, "all_done": not (running or has_work(conn, names))}


def _bar_count(conn: sqlite3.Connection, project: str, now: datetime) -> int:
    """The Planning tab's count as ``/live`` has it, with no board built (F324 D7)."""
    from factory_dashboard.line import live_line  # line.py imports LIVE from here
    from factory_dashboard.planning import desk, waiting_for_you  # planning imports overview

    local = now.astimezone()
    # The desk reads only the floor's ripe cards. Asked ``at`` a time, ``live_line`` builds no
    # board (only today's floor counts them). F262 D4: an archived project has no floor.
    line: dict[str, Any] = {"field": {"ripe": []}}
    if project in on_the_floor(conn, project, now):
        line = live_line(conn, project, local, at=local)
    return len(waiting_for_you(desk(conn, project, now, line=line)))


@dataclass(frozen=True)
class _ProjectLive:
    """One project's share of the live part (F132): its jobs, its open needs and its desk."""

    name: str
    jobs: list[Running]
    open_needs: list[Need]
    needs: list[Need]  # what Needs you lists: the desk's line stands for the rest
    items: list["DeskItem"]  # the desk's items waiting for the owner
    reserve_cards: list[Any]


def _project_live(
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
    *,
    line: dict[str, Any] | None = None,
    cards: "Board | None" = None,
) -> _ProjectLive:
    """``project``'s share of the live part, its board and floor built once (F228) unless
    handed in. A floor handed in may be every project's (F132 D9): only ``project``'s crates
    are its."""
    from factory_dashboard.board import board, reserve_marked  # board.py imports from here
    from factory_dashboard.line import live_line  # line.py imports LIVE from here
    from factory_dashboard.planning import desk, waiting_for_you  # planning imports overview

    jobs = running_jobs(conn, project, now)
    all_queued = queue(conn, project, now)
    if cards is None:
        cards = board(conn, project, now)
    if line is None:
        line = live_line(conn, project, now.astimezone(), cards=cards)
    reserve_cards = reserve_marked(conn, project, now, found=cards)
    open_needs = needs_you(conn, project, now, jobs, all_queued)
    # the desk's entry stands for its answers wanted, its sign-offs, its blocked tickets and why
    # it can't start, so no lead reply (f6-09), stored sign-off row (f95-01), blocked or
    # can't-start row shows on its own
    on_desk = ("planning", "signoff", "blocked", metrics.CANT_START)
    needs = [n for n in open_needs if n.kind not in on_desk]
    items = waiting_for_you(desk(conn, project, now, line=line))  # acted on waits on no one
    return _ProjectLive(project, jobs, open_needs, needs, items, reserve_cards)


def has_work(conn: sqlite3.Connection, projects: Collection[str]) -> bool:
    """Whether the runner's stored plan has a line of one of ``projects`` (F339 D3)."""
    plan = metrics.latest_queue_plan(conn)
    return plan is not None and any(line["project"] in projects for line in plan["lines"])


@router.get("/", response_class=HTMLResponse)
def overview(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    from factory_dashboard.board import board  # board.py imports from here
    from factory_dashboard.line import live_line, remember_look, stretches

    local = now.astimezone()
    # each project's board once, and the floor once: the whole factory's (F132 D9, F228)
    names = every_project(conn, project)
    cards = {name: board(conn, name, now) for name in names}
    line = live_line(conn, project, local, cards=cards, projects=on_the_floor(conn, project, now))
    # f3-21: the span While you were away shows, from ?since= (an option chosen), else since
    # the owner last looked (the cookie, read before it is set again below)
    since, choices = stretches(request, project, local, "/")
    away = away_every(conn, names, since, local)
    response = render(
        request,
        conn,
        project,
        "overview.html",
        {
            "active": "/",
            "away": away,
            "cards": away_cards(conn, away.merged, since, local),
            "since": since,
            "choices": choices,
            "now": local,
            **_live_context(conn, project, now, line=line, cards=cards),
        },
        is_factory_wide=True,
    )
    remember_look(request, response, local)
    return response


@router.get("/live", response_class=HTMLResponse)
def live(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    """Needs you and Running now together, for htmx to swap in every 5 s."""
    return render(
        request,
        conn,
        project,
        "_partials/live.html",
        _live_context(conn, project, now),
        is_factory_wide=True,
    )


@router.get("/live/bar", response_class=HTMLResponse)
def live_bar(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    """Every page's 5 s poll but the Overview's (F324 D7): the phone notices, all done and,
    through ``render``'s ``top_bar``, the Planning count and the factory's status. No board and
    no Now are built. The notices do need the running jobs and the queue: ``needs_you`` words
    a stopped runner and an idle one from them."""
    names = every_project(conn, project)
    jobs = running_jobs(conn, project, now)
    open_needs = needs_you(conn, project, now, jobs, queue(conn, project, now))
    running = bool(jobs) or any(running_jobs(conn, p, now) for p in names if p != project)
    return render(
        request,
        conn,
        project,
        "_partials/live_bar.html",
        {
            "planning_count": _bar_count(conn, project, now),
            **_phone_facts(conn, project, now, names, open_needs, running=running),
        },
        is_factory_wide=True,
    )


@router.get("/away", response_class=HTMLResponse)
def away_partial(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    """The 'While you were away' section for a chosen ``since``, for in-place swap (f9-14). It
    has no select: opening the page moved the cookie, so only the page still knows when the
    owner last looked, and ``factory.js`` moves its select over."""
    from factory_dashboard.line import chosen_stretch

    local = now.astimezone()
    _, since = chosen_stretch(request, local)
    away = away_every(conn, every_project(conn, project), since, local)
    return render(
        request,
        conn,
        project,
        "_partials/away.html",
        {
            "since": since,
            "away": away,
            "cards": away_cards(conn, away.merged, since, local),
            "now": local,
        },
        is_factory_wide=True,
    )
