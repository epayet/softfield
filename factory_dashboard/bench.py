"""The Bench page (ADR 14 item 8): is a benched agent better than the one that did the work?

``softfield bench`` records its attempts as jobs of role ``bench``. Each benched agent gets a
match on the tickets it replayed, against the agent that took each ticket's first try for real:
that agent's own latest replay if it has one, else its real attempts. A void replay (the bench's
fault) counts for nobody. Only the first two tries count: the third is Claude's (ADR 58).
"""

import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard.bar import render
from factory_dashboard.web import Db, Now, Project
from runner.metrics import STOPPED_SHORT

router = APIRouter()

TRIES = 2  # a developer's own tries before Claude takes the ticket (ADR 58)
VOID = "void"
UNFINISHED = ("running", *STOPPED_SHORT)
WORK_MAX = 400_000  # chars of a diff shown


@dataclass(frozen=True)
class Try:
    job: int
    outcome: str
    words: str  # "passed", or what stopped it
    minutes: float
    has_work: bool = False  # its diff was kept (`work-N.diff`)

    @property
    def passed(self) -> bool:
        return self.outcome == "passed"


@dataclass(frozen=True)
class Side:
    """One agent's tries at one ticket."""

    agent: str
    replayed: bool  # a bench replay, or its real work
    tries: tuple[Try, ...]

    @property
    def passed_at(self) -> int | None:
        """The try that passed, among those that count."""
        return next((n for n, t in enumerate(self.tries[:TRIES], 1) if t.passed), None)

    @property
    def settled(self) -> bool:
        """Whether its result is known: passed, or every try that counts was used."""
        if self.passed_at is not None:
            return True
        ended = [t for t in self.tries[:TRIES] if t.outcome not in UNFINISHED]
        blocked = any(t.words.startswith("BLOCKED") for t in ended)
        return len(ended) == TRIES or blocked

    @property
    def minutes(self) -> float:
        return sum(t.minutes for t in self.tries[:TRIES])


@dataclass(frozen=True)
class Row:
    ticket: str
    title: str
    difficulty: int | None
    benched: Side
    rival: Side | None

    @property
    def counts(self) -> bool:
        return self.benched.settled and self.rival is not None and self.rival.settled


@dataclass(frozen=True)
class Score:
    agent: str
    tickets: int
    no_claude: int  # passed within the tries that count
    first: int
    minutes: float


@dataclass(frozen=True)
class Match:
    agent: str
    rows: tuple[Row, ...]
    scores: tuple[Score, ...]  # the benched agent's, then its rivals', on the same tickets
    last: str  # when its newest replay started

    @property
    def settled(self) -> int:
        return sum(r.counts for r in self.rows)


@dataclass(frozen=True)
class Bench:
    matches: list[Match]
    void: list[tuple[str, str]]  # ticket and agent


def _minutes(started: str | None, ended: str | None) -> float:
    if not started or not ended:
        return 0.0
    return (datetime.fromisoformat(ended) - datetime.fromisoformat(started)).total_seconds() / 60


def _words(job: sqlite3.Row) -> str:
    """How a try ended, in a few words: a stop's reason, else the first check that failed."""
    outcome, note = str(job["outcome"]), str(job["note"] or "")
    if outcome in ("passed", "running", "refused"):
        return outcome
    if note.startswith("stopped: "):
        return note.removeprefix("stopped: ").split(";")[0]
    if note.startswith("BLOCKED"):
        return note.split(";")[0]
    if outcome == "timeout":
        return "out of time"
    gates = json.loads(job["gates"] or "[]")
    failed = next((g["name"] for g in gates if not g["ok"]), None)
    return f"failed {failed}" if failed else outcome


def work_file(repo: Path | None, log_path: str | None) -> Path | None:
    """The diff the bench kept beside a try's log, if it did."""
    number = re.search(r"-(\d+)\.\w+$", (log_path or "").removesuffix(".gz"))
    if repo is None or not log_path or number is None:
        return None
    path = (repo / log_path).parent / f"work-{number[1]}.diff"
    return path if path.is_file() else None


def _try(job: sqlite3.Row, repo: Path | None, at: datetime) -> Try:
    return Try(
        job=job["id"],
        outcome=job["outcome"],
        words=_words(job),
        minutes=_minutes(
            job["started"], at.isoformat() if job["outcome"] == "running" else job["ended"]
        ),
        has_work=job["role"] == "bench" and work_file(repo, job["log_path"]) is not None,
    )


def _real(jobs: list[sqlite3.Row], repo: Path | None, at: datetime) -> Side | None:
    """The real first tries at a ticket, since it last started: those of the agent that took the
    first one. A job stopped short of an end is no try."""
    done = [j for j in jobs if j["note"] not in STOPPED_SHORT and j["outcome"] not in STOPPED_SHORT]
    starts = [n for n, j in enumerate(done) if j["attempt"] == 1]
    if not starts:
        return None
    tries = done[starts[-1] :]
    agent = tries[0]["agent"]
    return Side(agent, False, tuple(_try(j, repo, at) for j in tries if j["agent"] == agent))


def _score(agent: str, sides: list[Side]) -> Score:
    return Score(
        agent=agent,
        tickets=len(sides),
        no_claude=sum(s.passed_at is not None for s in sides),
        first=sum(s.passed_at == 1 for s in sides),
        minutes=sum(s.minutes for s in sides),
    )


def _match(agent: str, rows: list[Row], last: str) -> Match:
    counted = [r for r in rows if r.counts]
    rivals: dict[str, list[Side]] = {}
    for row in counted:
        if row.rival is not None:  # `counts` says so
            rivals.setdefault(row.rival.agent, []).append(row.rival)
    scores = [_score(agent, [r.benched for r in counted])] if counted else []
    scores += [_score(rival, sides) for rival, sides in sorted(rivals.items())]
    return Match(agent, tuple(rows), tuple(scores), last)


def read_bench(conn: sqlite3.Connection, project: str, at: datetime) -> Bench:
    """Every benched agent's match, the latest benched first."""
    rows = conn.execute(
        "SELECT j.*, t.ticket, t.title, t.difficulty, p.repo"
        " FROM jobs j JOIN tickets t ON t.id = j.ticket_id JOIN projects p ON p.id = t.project_id"
        " WHERE p.name = ? AND j.role IN ('bench', 'developer') AND j.ticket_id IN"
        " (SELECT ticket_id FROM jobs WHERE role = 'bench') ORDER BY j.id",
        (project,),
    ).fetchall()
    repo = Path(rows[0]["repo"]) if rows and rows[0]["repo"] else None
    real: dict[str, list[sqlite3.Row]] = {}
    replays: dict[tuple[str, str], dict[int, list[sqlite3.Row]]] = {}  # by run, oldest first
    void: set[tuple[str, str]] = set()
    for row in rows:
        if row["role"] == "developer":
            real.setdefault(row["ticket"], []).append(row)
        elif row["outcome"] == VOID:
            void.add((row["ticket"], row["agent"]))
        else:
            runs = replays.setdefault((row["ticket"], row["agent"]), {})
            runs.setdefault(row["run_id"], []).append(row)

    replayed = {
        key: Side(key[1], True, tuple(_try(j, repo, at) for j in list(runs.values())[-1]))
        for key, runs in replays.items()
    }
    last = {key: str(list(runs.values())[-1][-1]["started"]) for key, runs in replays.items()}
    about = {row["ticket"]: (row["title"] or "", row["difficulty"]) for row in rows}
    of_agent: dict[str, list[Row]] = {}
    for (ticket, agent), side in replayed.items():
        rival = _real(real.get(ticket, []), repo, at)
        if rival is not None and rival.agent != agent:
            rival = replayed.get((ticket, rival.agent), rival)
        of_agent.setdefault(agent, []).append(Row(ticket, *about[ticket], side, rival))
    matches = [
        _match(agent, found, max(last[r.ticket, agent] for r in found))
        for agent, found in of_agent.items()
    ]
    return Bench(
        matches=sorted(matches, key=lambda m: m.last, reverse=True),
        void=sorted(void - replayed.keys()),
    )


def has_bench(conn: sqlite3.Connection, project: str) -> bool:
    """Whether the Bench page has anything to show, so the Agents page links to it."""
    found = conn.execute(
        "SELECT 1 FROM jobs j JOIN tickets t ON t.id = j.ticket_id"
        " JOIN projects p ON p.id = t.project_id WHERE p.name = ? AND j.role = 'bench' LIMIT 1",
        (project,),
    ).fetchone()
    return found is not None


@router.get("/bench", response_class=HTMLResponse)
def bench(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    return render(
        request,
        conn,
        project,
        "bench.html",
        # Agents is lit (the Bench opens from there); the project picker stays on this page
        {
            "active": "/agents",
            "picker_to": "/bench",
            "bench": read_bench(conn, project, now),
            "tries": TRIES,
        },
        is_factory_wide=True,
    )


@router.get("/bench/{job_id}/work", response_class=HTMLResponse)
def bench_work(job_id: int, request: Request, conn: Db, project: Project) -> HTMLResponse:
    """What one try wrote: the ticket's whole change so far, as a diff."""
    job = conn.execute(
        "SELECT j.*, t.ticket, t.title, p.name AS project, p.repo FROM jobs j"
        " JOIN tickets t ON t.id = j.ticket_id JOIN projects p ON p.id = t.project_id"
        " WHERE j.id = ? AND j.role = 'bench'",
        (job_id,),
    ).fetchone()
    path = work_file(Path(job["repo"]), job["log_path"]) if job and job["repo"] else None
    if path is None:
        return HTMLResponse(status_code=404, content="Not found")
    diff = path.read_text(encoding="utf-8", errors="replace")
    return render(
        request,
        conn,
        job["project"],
        "bench_work.html",
        {
            "active": "/agents",
            "job": job,
            "words": _words(job),
            "lines": diff[:WORK_MAX].splitlines(),
            "cut": len(diff) > WORK_MAX,
        },
        is_factory_wide=True,
    )
