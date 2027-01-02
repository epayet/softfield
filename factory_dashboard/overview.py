"""What the Overview reads (ADR 13 item 3.1, f1 D3, D4, D8), its own SQL in plain functions that
return data: the running jobs and the live runs, the count of ready tickets, the changes to
waiting requests, what needs the owner and its notices. ``overview_page.py`` draws them; the
board, the floor, the desk and the top bar read them too, so nothing here imports a page.
"""

import json
import sqlite3
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, TypedDict
from urllib.parse import quote

from factory_dashboard import queries
from factory_dashboard.queries import ago
from runner import metrics, ticket_checks
from runner.dependencies import UPDATES
from runner.planner_job import REPORT_ITEM
from runner.requests import CHANGE, PLANT, READ_REPORT, SEEN, owners_words
from runner.tasks import short_key

if TYPE_CHECKING:
    from factory_dashboard.coming import DeskItem  # coming.py imports from here

LIVE = timedelta(minutes=2)  # D3: an older heartbeat means the runner stopped
# Now is for the real runs (owner, 2026-10-04): a bench's runs (command 'bench') are left out.


def _age(now: datetime, at: str | None) -> timedelta | None:
    return now - datetime.fromisoformat(at) if at else None


def _drain() -> str:
    """The command that works through the queue: `runner run`, the standing command (ADR 17)."""
    return "softfield run"


def every_project(conn: sqlite3.Connection, project: str) -> list[str]:
    """F132 D4: the projects a factory-wide view shows, in the owner's order: those
    ``metrics.projects_in_order`` gives (a forgotten one left out), or ``[project]`` when it
    gives none. Nothing else decides which projects count."""
    return [p.name for p in metrics.projects_in_order(conn)] or [project]


def on_the_floor(conn: sqlite3.Connection, project: str, now: datetime) -> list[str]:
    """F262 D4: the projects the live lanes and the floor draw: ``every_project``'s, less an
    archived one, which stays only while a job of it still runs (it shows until it ends)."""
    shelved = archived_projects(conn)
    return [
        name
        for name in every_project(conn, project)
        if name not in shelved or any(job.live for job in running_jobs(conn, name, now))
    ]


def archived_projects(conn: sqlite3.Connection) -> set[str]:
    """The names of the projects the owner archived."""
    return {p.name for p in metrics.projects_in_order(conn) if metrics.is_archived(p)}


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


def runner_live(conn: sqlite3.Connection, project: str, now: datetime) -> bool:
    """A run that hasn't ended and beat less than ``LIVE`` ago."""
    return bool(live_runs(conn, project, now))


# --- the count of ready tickets (D4) ----------------------------------------------------


def ready_count(conn: sqlite3.Connection, project: str) -> int:
    """Tickets in state ``ready`` that have no job with outcome ``running``."""
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM tickets"
            " WHERE project_id = (SELECT id FROM projects WHERE name = ?)"
            " AND state = 'ready'"
            " AND NOT EXISTS ("
            "   SELECT 1 FROM jobs j"
            "   WHERE j.ticket_id = tickets.id"
            "   AND j.outcome = 'running'"
            " )",
            (project,),
        ).fetchone()[0]
    )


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


def seen_items(conn: sqlite3.Connection) -> set[tuple[str, str, str]]:
    """The (project, item's kind, subject) of each report or update the owner has seen and the
    runner hasn't cleared yet: it leaves the desk at once."""
    rows = conn.execute(
        "SELECT p.name, r.kind, r.subject FROM owner_requests r"
        " JOIN projects p ON p.id = r.project_id WHERE r.done IS NULL AND r.subject IS NOT NULL"
    ).fetchall()
    return {(name, SEEN[kind], subject) for name, kind, subject in rows if kind in SEEN}


def item_text(item: sqlite3.Row) -> str:
    """An owner item's line on the Overview and in its notice."""
    if item["kind"] == REPORT:
        return _week_of(item["subject"])
    return str(item["text"] or item["subject"])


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

    @property
    def updated(self) -> str:
        """When an update of the packages was made, in local time."""
        return f"{datetime.fromisoformat(self.subject or '').astimezone():%a %-d %b %H:%M}"


def needs_you(
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
    jobs: list[Running],
    waiting: int,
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
    seen = seen_items(conn)
    found = [
        Need(
            f"{project}/owner-{i['id']}",
            i["kind"],
            item_text(i),
            # a stopped review is started again with its button, never a command (F97)
            None if i["kind"] == REVIEW_STOP else i["command"],
            None,
            i["subject"],
            project,
            on_its_way=i["kind"] == REVIEW_STOP and i["subject"] in asked,
        )
        for i in items
        # opening the report shows at once: the item goes while its request waits
        if (project, i["kind"], i["subject"]) not in seen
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
                _drain() if job.milestone else None,
                ticket=job.ticket,
                project=project,
            )
        )
    # one runner serves every project (ADR 30): it is idle only with no project's run live
    if waiting > 0 and not any(runner_live(conn, p, now) for p in every_project(conn, project)):
        text = f"{waiting} ticket{'s' if waiting != 1 else ''} waiting and the runner is idle."
        command = _drain()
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
    proposals: Sequence[DeskItem],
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
    UPDATES: "Packages were updated",
    "push": "A push to GitHub waits",
    "blocked": "A ticket is blocked",
    "escalated": "A ticket is blocked",
    "reserve": "Claude's allowance: your choice",
    "five-hour": "Claude's allowance: your choice",
    ticket_checks.MAIN_RED_KIND: "A check fails on main",
    "runner": "The runner stopped",
    "queue": "The runner is idle",
}


def has_work(conn: sqlite3.Connection, projects: Collection[str]) -> bool:
    """Whether the runner's stored plan has a line of one of ``projects`` (F339 D3)."""
    plan = metrics.latest_queue_plan(conn)
    return plan is not None and any(line["project"] in projects for line in plan["lines"])
