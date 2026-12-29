"""The Jobs list (ADR 13 item 2, f1 D2)."""

import sqlite3
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from factory_dashboard.bar import render
from factory_dashboard.overview import job_card
from factory_dashboard.queries import _failed_gate, _parse_gates, _repo, usd
from factory_dashboard.web import Db, Project
from runner.usage import short

router = APIRouter()


@dataclass(frozen=True)
class JobRow:
    id: int
    started: str
    ticket: str | None
    role: str
    agent: str
    attempt: int
    outcome: str
    minutes: float | None
    tokens_in: int | None
    tokens_out: int | None
    failed_gate: str | None
    project: str
    card: dict[str, str] | None = None


@dataclass(frozen=True)
class FindingRow:
    key: str
    severity: str
    summary: str


@dataclass(frozen=True)
class JobDetail:
    id: int
    started: str
    ended: str | None
    role: str
    agent: str
    attempt: int
    outcome: str
    routing_reason: str | None
    minutes: float | None
    tokens_in: int | None
    tokens_cached: int | None
    tokens_out: int | None
    requests: int | None
    cost_usd: float | None
    steps: int | None
    peak_context: int | None
    context_limit: int | None
    edit_streak: int | None
    refused_commands: int | None
    note: str | None
    session_id: str | None
    log_path: str | None
    gates: list[dict[str, object]] | None
    findings: list[FindingRow]
    ticket: str | None
    milestone_key: str | None
    project: str

    @property
    def readouts(self) -> list[tuple[str, str]]:
        """The (value, words) of each readout that has one, in the page's order. No minutes
        is nothing to read, and so is 0.0."""
        found = (
            (f"{self.minutes:.1f}" if self.minutes else None, "Minutes"),
            (None if self.tokens_in is None else short(self.tokens_in), "Tokens read"),
            (None if self.tokens_cached is None else short(self.tokens_cached), "Cached"),
            (None if self.tokens_out is None else short(self.tokens_out), "Written"),
            (None if self.cost_usd is None else usd(self.cost_usd), "Cost"),
            (None if self.steps is None else str(self.steps), "Steps"),
            (None if self.requests is None else str(self.requests), "Requests"),
            (None if self.refused_commands is None else str(self.refused_commands), "Refused"),
        )
        return [(value, words) for value, words in found if value is not None]


def get_job_detail(conn: sqlite3.Connection, job_id: int) -> JobDetail | None:
    """A single job by ``job_id``, with its gates, findings, and metadata."""
    row = conn.execute(
        "SELECT j.id, j.started, j.ended, j.role, j.agent, j.attempt, "
        "j.outcome, j.routing_reason, j.tokens_in, j.tokens_cached, "
        "j.tokens_out, j.requests, j.cost_usd, j.steps, "
        "j.peak_context, j.context_limit, j.edit_streak, j.refused_commands, "
        "j.gates, j.note, j.session_id, j.log_path, "
        "t.ticket, m.key AS milestone_key, p.name AS project_name "
        "FROM jobs j "
        "JOIN runs r ON r.id = j.run_id "
        "JOIN projects p ON p.id = r.project_id "
        "LEFT JOIN tickets t ON t.id = j.ticket_id "
        "LEFT JOIN milestones m ON m.id = j.milestone_id "
        "WHERE j.id = ?",
        (job_id,),
    ).fetchone()
    if row is None:
        return None

    minutes: float | None = None
    if row["started"] and row["ended"]:
        start = datetime.fromisoformat(row["started"])
        end = datetime.fromisoformat(row["ended"])
        minutes = (end - start).total_seconds() / 60

    gates = _parse_gates(row["gates"])

    findings_rows = conn.execute(
        "SELECT key, severity, summary FROM findings WHERE job_id = ? ORDER BY id",
        (job_id,),
    ).fetchall()
    findings = [
        FindingRow(key=f["key"], severity=f["severity"], summary=f["summary"] or "")
        for f in findings_rows
    ]

    return JobDetail(
        id=row["id"],
        started=row["started"],
        ended=row["ended"],
        role=row["role"],
        agent=row["agent"],
        attempt=row["attempt"],
        outcome=row["outcome"],
        routing_reason=row["routing_reason"],
        minutes=minutes,
        tokens_in=row["tokens_in"],
        tokens_cached=row["tokens_cached"],
        tokens_out=row["tokens_out"],
        requests=row["requests"],
        cost_usd=row["cost_usd"],
        steps=row["steps"],
        peak_context=row["peak_context"],
        context_limit=row["context_limit"],
        edit_streak=row["edit_streak"],
        refused_commands=row["refused_commands"],
        note=row["note"],
        session_id=row["session_id"],
        log_path=row["log_path"],
        gates=gates,
        findings=findings,
        ticket=row["ticket"],
        milestone_key=row["milestone_key"],
        project=row["project_name"],
    )


def shown_log_path(repo: Path | None, log_path: str | None) -> str | None:
    """The log's path as it is now: ``….gz`` when only the compressed log exists (ADR 39 item 3)."""
    if repo is None or not log_path or (repo / log_path).is_file():
        return log_path
    return log_path + ".gz" if (repo / (log_path + ".gz")).is_file() else log_path


def list_jobs(
    conn: sqlite3.Connection,
    project: str,
    *,
    milestone: str | None = None,
    ticket: str | None = None,
    agent: str | None = None,
    role: str | None = None,
    outcome: str | None = None,
    all_jobs: bool = False,
) -> tuple[list[JobRow], int, int]:
    """All jobs across every project, newest first. Returns (rows, total_count, left_out).

    Probe jobs (the runner's checks that Claude is back) are left out unless
    ``role='probe'`` is set or ``all_jobs`` is True.
    """
    conditions: list[str] = []
    params: list[object] = []

    if milestone:
        # The long key, or the short one (F314) it starts with.
        key = milestone.strip().lower()
        conditions.append("(m.key = ? OR substr(m.key, 1, ?) = ?)")
        params.extend([key, len(key) + 1, f"{key}-"])
    if ticket:
        conditions.append("t.ticket = ?")
        params.append(ticket)
    if agent:
        conditions.append("j.agent = ?")
        params.append(agent)
    if role:
        conditions.append("j.role = ?")
        params.append(role)
    if outcome:
        conditions.append("j.outcome = ?")
        params.append(outcome)

    where = " AND ".join(conditions) if conditions else "1=1"

    # Probe jobs are excluded by default (D3).
    hide_probes = not all_jobs and not role
    probe_where = f"{where} AND j.role != 'probe'" if hide_probes else where

    count_sql = (
        f"SELECT COUNT(*) AS n FROM jobs j "  # noqa: S608
        f"JOIN runs r ON r.id = j.run_id "
        f"JOIN projects p ON p.id = r.project_id "
        f"LEFT JOIN tickets t ON t.id = j.ticket_id "
        f"LEFT JOIN milestones m ON m.id = j.milestone_id "
        f"WHERE {probe_where}"
    )
    total = conn.execute(count_sql, params).fetchone()["n"]

    # Count probe jobs left out.
    left_out = 0
    if hide_probes:
        probe_count_sql = (
            f"SELECT COUNT(*) AS n FROM jobs j "  # noqa: S608
            f"JOIN runs r ON r.id = j.run_id "
            f"JOIN projects p ON p.id = r.project_id "
            f"LEFT JOIN tickets t ON t.id = j.ticket_id "
            f"LEFT JOIN milestones m ON m.id = j.milestone_id "
            f"WHERE {where} AND j.role = 'probe'"
        )
        left_out = conn.execute(probe_count_sql, params).fetchone()["n"]

    query_sql = (
        f"SELECT j.id, j.started, j.ended, j.role, j.agent, j.attempt, "  # noqa: S608
        f"j.outcome, j.tokens_in, j.tokens_out, j.gates, "
        f"t.ticket, m.key AS milestone_key, m.title AS m_title, p.name AS project_name "
        f"FROM jobs j "
        f"JOIN runs r ON r.id = j.run_id "
        f"JOIN projects p ON p.id = r.project_id "
        f"LEFT JOIN tickets t ON t.id = j.ticket_id "
        f"LEFT JOIN milestones m ON m.id = j.milestone_id "
        f"WHERE {probe_where} "
        f"ORDER BY j.started DESC, j.id DESC "
        f"LIMIT 201"
    )
    rows = conn.execute(query_sql, params).fetchall()

    jobs: list[JobRow] = []
    for row in rows:
        minutes: float | None = None
        if row["started"] and row["ended"]:
            start = datetime.fromisoformat(row["started"])
            end = datetime.fromisoformat(row["ended"])
            minutes = (end - start).total_seconds() / 60

        card = (
            None if row["ticket"] else job_card(row["role"], row["milestone_key"], row["m_title"])
        )
        jobs.append(
            JobRow(
                id=row["id"],
                started=row["started"],
                ticket=row["ticket"],
                role=row["role"],
                agent=row["agent"],
                attempt=row["attempt"],
                outcome=row["outcome"],
                minutes=minutes,
                tokens_in=row["tokens_in"],
                tokens_out=row["tokens_out"],
                failed_gate=_failed_gate(row["gates"]),
                project=row["project_name"],
                card=card,
            )
        )

    return jobs, total, left_out


def filter_options(conn: sqlite3.Connection) -> dict[str, list[str]]:
    """Distinct agent, role and outcome values for the filter selects."""
    queries = {
        "agents": "SELECT DISTINCT agent FROM jobs ORDER BY agent",
        "roles": "SELECT DISTINCT role FROM jobs ORDER BY role",
        "outcomes": "SELECT DISTINCT outcome FROM jobs ORDER BY outcome",
    }
    return {name: [r[0] for r in conn.execute(sql) if r[0]] for name, sql in queries.items()}


@router.get("/jobs", response_class=HTMLResponse)
def jobs_page(
    request: Request,
    conn: Db,
    project: Project,
    *,
    milestone: Annotated[str | None, Query()] = None,
    ticket: Annotated[str | None, Query()] = None,
    agent: Annotated[str | None, Query()] = None,
    role: Annotated[str | None, Query()] = None,
    outcome: Annotated[str | None, Query()] = None,
    every: Annotated[str, Query(alias="all")] = "",
) -> HTMLResponse:
    jobs, total, left_out = list_jobs(
        conn,
        project,
        milestone=milestone,
        ticket=ticket,
        agent=agent,
        role=role,
        outcome=outcome,
        all_jobs=every == "1",
    )
    more = max(0, total - 200)

    filters = {
        "milestone": milestone,
        "ticket": ticket,
        "agent": agent,
        "role": role,
        "outcome": outcome,
    }
    kept = {name: value for name, value in filters.items() if value}
    all_href = "/jobs?" + urlencode({"project": project, **kept, "all": "1"})

    return render(
        request,
        conn,
        project,
        "jobs.html",
        {
            "active": "/jobs",
            "jobs": jobs,
            "total": total,
            "more": more,
            "left_out": left_out,
            "milestone_filter": milestone,
            "ticket_filter": ticket,
            "agent_filter": agent,
            "role_filter": role,
            "outcome_filter": outcome,
            "filter_options": filter_options(conn),
            "all_href": all_href,
        },
        is_factory_wide=True,
    )


@router.get("/jobs/{job_id}", response_class=HTMLResponse)
def job_page(job_id: int, request: Request, conn: Db, project: Project) -> HTMLResponse:
    detail = get_job_detail(conn, job_id)
    if detail is None:
        return HTMLResponse(status_code=404, content="Not found")
    detail = replace(detail, log_path=shown_log_path(_repo(conn, detail.project), detail.log_path))
    return render(
        request,
        conn,
        detail.project,
        "job.html",
        {
            "active": "/jobs",
            "job": detail,
            "ticket": detail.ticket,
            "milestone_key": detail.milestone_key,
        },
        is_factory_wide=True,
    )
