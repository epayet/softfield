"""The Milestones list page (f1-12, D8), with trends across them.

One row per milestone: key (a link to ``/milestones/{key}``), title, status, dates,
tickets merged, first-attempt pass rate, escalations, review rounds, Claude dollars,
net savings. Trends below: first-attempt rate, escalations, Claude dollars per merged
ticket and savings per milestone, as small charts (D5). The list has no tab since the board
(f5-17): the board links to it.

A card's page, ``/milestones/{key}``, is ``card.py``.
"""

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import queries
from factory_dashboard.app import Db, Now, Project, render
from factory_dashboard.board import built_cards
from factory_dashboard.line import _natural
from runner import metrics
from runner.tasks import TaskError, short_key

router = APIRouter()


@dataclass(frozen=True)
class MilestoneInfo:
    title: str | None
    status: str | None
    started: str | None
    ended: str | None
    state: str | None
    id: int


@dataclass(frozen=True)
class MilestoneRow:
    key: str
    title: str | None
    status: str | None
    started: str | None
    ended: str | None
    tickets: int
    merged: int
    pass_rate: float | None
    escalations: int
    review_rounds: int
    claude_dollars: float
    net_savings: float
    built: bool = False
    code_lines: int | None = None  # net; None with nothing counted (F296 D4)


def _short(key: str) -> str:
    """A milestone's short key, the queue's name for it; a key no card has, itself."""
    try:
        return short_key(key)
    except TaskError:
        return key


def milestone_rows(
    conn: sqlite3.Connection,
    project: str,
    trends: list[queries.Trend] | None = None,
    built: set[str] | None = None,
) -> list[MilestoneRow]:
    """Every milestone's summary, grouped and sorted: in progress first (by latest job),
    then not started (in the queue's order, F222 D5), then done (by end date)."""
    if trends is None:
        trends = queries.trends(conn, project)
    if built is None:
        built = built_cards(conn, project)
    net_code = {
        key: added - removed for key, (added, removed) in queries.code_lines(conn, project).items()
    }
    # Single lookup: key → MilestoneInfo.
    milestones_db: dict[str, MilestoneInfo] = {}
    for row in conn.execute(
        "SELECT m.key, m.title, m.status, m.started, m.ended, m.state, m.id FROM milestones m"
        " JOIN projects p ON p.id = m.project_id WHERE p.name = ?",
        (project,),
    ):
        milestones_db[row["key"]] = MilestoneInfo(
            title=row["title"],
            status=row["status"],
            started=row["started"],
            ended=row["ended"],
            state=row["state"],
            id=row["id"],
        )

    # Latest job start time per milestone.
    latest_jobs: dict[int, str | None] = {}
    for row in conn.execute(
        "SELECT milestone_id, MAX(started) as latest_started FROM jobs"
        " WHERE milestone_id IS NOT NULL GROUP BY milestone_id",
    ):
        latest_jobs[row["milestone_id"]] = row["latest_started"]

    # Group milestone keys by status.
    in_progress_keys: list[str] = []
    not_started_keys: list[str] = []
    done_keys: list[str] = []
    for key, info in milestones_db.items():
        if info.status == "done":
            done_keys.append(key)
        elif latest_jobs.get(info.id):
            in_progress_keys.append(key)
        else:
            not_started_keys.append(key)

    # Milestones with data from trends.
    with_data: list[MilestoneRow] = []
    for trend in trends:
        r = trend.results
        s = trend.savings
        if r.merged == 0:
            continue
        db_info: MilestoneInfo | None = milestones_db.get(r.key)
        if db_info is not None:
            title = db_info.title
            status = db_info.status
            started = db_info.started
            ended = db_info.ended
        else:
            title, status, started, ended = None, None, None, None
        with_data.append(
            MilestoneRow(
                key=r.key,
                title=title,
                status=status,
                started=started,
                ended=ended,
                tickets=r.tickets,
                merged=r.merged,
                pass_rate=r.pass_rate,
                escalations=r.escalations,
                review_rounds=r.review_rounds,
                claude_dollars=r.claude.dollars,
                net_savings=s.net,
                built=_short(r.key) in built,
                code_lines=net_code.get(r.key),
            )
        )

    # Milestones without trend data that still need to show.
    seen = {row.key for row in with_data}
    with_tickets = {
        r["milestone_id"]
        for r in conn.execute(
            "SELECT t.milestone_id FROM tickets t JOIN projects p ON p.id = t.project_id"
            " WHERE p.name = ? AND t.state IS NOT ?",
            (project, metrics.REMOVED),
        )
    }
    no_data_rows: list[MilestoneRow] = []
    for key, info in milestones_db.items():
        if key in seen:
            continue
        if (
            info.state is None
            and info.ended is None
            and info.status != "done"
            and info.id not in with_tickets
        ):
            continue
        no_data_rows.append(
            MilestoneRow(
                key=key,
                title=info.title,
                status=info.status,
                started=info.started,
                ended=info.ended,
                tickets=0,
                merged=0,
                pass_rate=None,
                escalations=0,
                review_rounds=0,
                claude_dollars=0.0,
                net_savings=0.0,
                built=_short(key) in built,
                code_lines=net_code.get(key),
            )
        )

    # Merge and sort: in progress → not started → done
    all_rows = [*with_data, *no_data_rows]
    places = queries.board_places(conn, project)

    def _ip_key(r: MilestoneRow) -> tuple[int, float, str]:
        mid = milestones_db.get(r.key)
        mid_val = mid.id if mid is not None else None
        latest = latest_jobs.get(mid_val) if mid_val else None
        if latest and isinstance(latest, str):
            ts = datetime.fromisoformat(latest).timestamp()
        else:
            ts = 0.0
        return (0, -ts, r.key)

    def _ns_key(r: MilestoneRow) -> tuple[int, int, list[tuple[int, str]], str]:
        return (1, queries.place(places, _short(r.key)), _natural(r.key), r.key)

    def _done_key(r: MilestoneRow) -> tuple[int, float, str]:
        ended = r.ended
        ts = datetime.fromisoformat(ended).timestamp() if ended and isinstance(ended, str) else 0.0
        return (2, -ts, r.key)

    in_progress = [r for r in all_rows if r.key in in_progress_keys]
    not_started = [r for r in all_rows if r.key in not_started_keys]
    done = [r for r in all_rows if r.key in done_keys]

    return (
        sorted(in_progress, key=_ip_key)
        + sorted(not_started, key=_ns_key)
        + sorted(done, key=_done_key)
    )


def _rate_chart(points: list[queries.Trend]) -> dict[str, Any]:
    return {
        "labels": [p.results.key.upper() for p in points],
        "rate": [
            round(p.results.pass_rate * 100, 1) if p.results.pass_rate is not None else None
            for p in points
        ],
    }


def _esc_chart(points: list[queries.Trend]) -> dict[str, Any]:
    return {
        "labels": [p.results.key.upper() for p in points],
        "count": [p.results.escalations for p in points],
    }


def _dollars_chart(points: list[queries.Trend]) -> dict[str, Any]:
    return {
        "labels": [p.results.key.upper() for p in points],
        "dollars": [round(p.results.claude.dollars / p.results.merged, 2) for p in points],
    }


def _savings_chart(points: list[queries.Trend]) -> dict[str, Any]:
    return {
        "labels": [p.results.key.upper() for p in points],
        "savings": [round(p.savings.net, 2) for p in points],
    }


@router.get("/milestones", response_class=HTMLResponse)
def milestones_list(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    trends = queries.trends(conn, project)
    built = built_cards(conn, project)
    rows = milestone_rows(conn, project, trends, built)
    points = [t for t in trends if t.results.merged > 0]  # what the charts draw
    return render(
        request,
        conn,
        project,
        "milestones.html",
        {
            "active": "/board",  # where its link is, now it has no tab (f5-17)
            "picker_to": "/milestones",
            "milestones": rows,
            "rate": _rate_chart(points),
            "esc": _esc_chart(points),
            "dollars": _dollars_chart(points),
            "savings": _savings_chart(points),
        },
    )
