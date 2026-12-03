"""The History page (F298 D1, D2, D8): the chosen stretch card by card, newest first.

A chapter is one card's (or bug's) jobs that ran one after another; a new one starts when the
runner turns to another card. Inside, jobs run oldest first under their ticket, a card's own
jobs (checkpoint, pre-review, review, planner reply) at their time between the tickets. A probe
works on no card: it stays in the chapter running then. Factory-wide (F132 D2): every
project's jobs, whatever ``?project=`` says.
"""

import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import groupby

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard.app import Db, Now, Project, render
from factory_dashboard.line import SEEN, overnight
from factory_dashboard.overview import every_project
from factory_dashboard.queries import LEAD_PREFIX, dollars, is_claude, local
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
    queued: str | None

    @property
    def probe(self) -> bool:
        return self.role == PROBE

    @property
    def took(self) -> timedelta | None:
        return self.ended - self.started if self.ended else None


@dataclass
class Block:
    """Jobs that ran in a row on one ticket, or the card's own (``ticket`` None)."""

    ticket: str | None
    jobs: list[Job] = field(default_factory=list)

    @property
    def goal(self) -> str | None:
        return self.jobs[0].goal

    @property
    def heading(self) -> str:
        """What a block without a ticket is: "F123's review"."""
        own = [j for j in self.jobs if not j.probe] or self.jobs
        roles = {j.role_words for j in own}
        what = roles.pop() if len(roles) == 1 else "own jobs"
        card = own[0].card
        return f"{card}'s {what}" if card else what.capitalize()


@dataclass(frozen=True)
class Chapter:
    """One card's jobs that ran one after another."""

    project: str
    card: str | None
    title: str
    jobs: list[Job]  # oldest first

    @property
    def blocks(self) -> list[Block]:
        """The jobs under their tickets, in time order; a probe stays where it ran."""
        blocks: list[Block] = []
        for job in self.jobs:
            if not blocks or (not job.probe and job.ticket != blocks[-1].ticket):
                blocks.append(Block(job.ticket))
            blocks[-1].jobs.append(job)
        return blocks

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


def agent_name(agent: str) -> str:
    """An agent as the Overview names it (``queries.away``)."""
    if agent.startswith(LEAD_PREFIX):
        return agent.removeprefix(LEAD_PREFIX).capitalize()
    if agent.startswith("copilot-"):
        return "Copilot"
    return agent.removeprefix("local-").removeprefix("ollama-")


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
                agent=agent_name(row["agent"]),
                colour=_colour(row["agent"]),
                outcome=OUTCOME_WORDS.get(outcome, outcome),
                tone=tone.get(outcome, ""),
                started=local(row["started"]),
                ended=local(row["ended"]),
                cost=dollars(row) if is_claude(row["agent"]) else 0.0,
                why=row["routing_reason"],
                queued=queued.get(row["id"]),
            )
        )
    return jobs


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
        found.append(Chapter(project, card, title, own))
    return found[::-1]


@router.get("/history", response_class=HTMLResponse)
def history(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    here = now.astimezone()
    # the replay bar's stretches (D1): the one chosen by ?since=, else since the last look
    looked = overnight(here, request.cookies.get(SEEN))
    try:
        since = datetime.fromisoformat(request.query_params["since"]).astimezone(here.tzinfo)
    except (KeyError, ValueError):
        since = looked
    if since >= here:
        since = looked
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
