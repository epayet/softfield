"""The planning room's page at ``/planning`` (f6-06, F6 D6): ``planning.py`` reads the desk, this
draws it.

- Two tiles: the factory now, with when the next reply is expected (planner jobs go first, so a
  pending message is answered once the running job is done, D1), and the lead's 5-hour window.
- The desk's groups, then the archived threads and those set aside.
- "Plant an idea": a ``plant`` request through ``POST /requests``, the dashboard's only write.
"""

import json
import sqlite3
from datetime import datetime

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import planning as desk_reader  # the route below is ``planning``
from factory_dashboard.bar import render
from factory_dashboard.coming import (
    REPLIES,
    DeskItem,
    _card_titles,
    _held,
    _next_reply,
    _thread_title,
    _when,
    _writing,
    coming,
    reply_line,
)
from factory_dashboard.meters import agent_allowances, claude_pace, claude_room
from factory_dashboard.overview import running_jobs
from factory_dashboard.queries import ago, local
from factory_dashboard.web import Db, Now, Project
from runner import metrics
from runner.planner import APPLIED, ON_ITS_WAY, OPEN, proposal_state
from runner.threads import BY_YOU, read_asked

router = APIRouter()


def _put_aside(conn: sqlite3.Connection, project_id: int) -> dict[str, str]:
    """F73 D1: the threads the owner archived themselves while their latest lead message that
    lists proposals still has one open, each with what waits in it: ``1 ADR, 1 plan``."""
    rows = conn.execute(
        "SELECT t.card, m.at, m.proposals FROM planner_threads t"
        " JOIN planner_messages m ON m.id = ("
        "   SELECT max(id) FROM planner_messages WHERE thread_id = t.id AND author = 'lead'"
        "   AND proposals IS NOT NULL AND proposals != '[]')"
        " WHERE t.project_id = ? AND t.archived IS NOT NULL AND t.archived_why = ?",
        (project_id, BY_YOU),
    ).fetchall()
    requests = read_asked(conn, project_id)
    waiting: dict[str, str] = {}
    for row in rows:
        since = _when(row["at"])
        later = [r for created, r in requests if created > since]
        kinds: dict[str, int] = {}
        for proposal in json.loads(row["proposals"]):
            if not isinstance(proposal, dict) or not proposal.get("id") or proposal.get(APPLIED):
                continue
            if proposal_state(proposal, row["card"], later) in (OPEN, ON_ITS_WAY):
                kind = str(proposal.get("kind") or "proposal")
                name = {"adr": "ADR", "mockup": "mock-up"}.get(kind, kind)
                kinds[name] = kinds.get(name, 0) + 1
        if kinds:
            waiting[row["card"]] = ", ".join(
                f"{n} {name}{'s' if n > 1 else ''}" for name, n in kinds.items()
            )
    return waiting


def archived_lists(
    conn: sqlite3.Connection, project: str, now: datetime
) -> tuple[list[DeskItem], list[DeskItem]]:
    """The archived threads, then those set aside: archived by the owner with a proposal still
    open, to come back to (F73 D1). Each thread is in one list only, the most recently archived
    first (the owner, 2026-10-07). A message from the owner opens one again."""
    project_id = metrics.find_project(conn, project)
    if project_id is None:
        return ([], [])
    titles = _card_titles(conn, project_id)
    waiting = _put_aside(conn, project_id)
    rows = conn.execute(
        "SELECT card, archived, archived_why FROM planner_threads"
        " WHERE project_id = ? AND archived IS NOT NULL ORDER BY archived DESC, id DESC",
        (project_id,),
    ).fetchall()
    archived_items: list[DeskItem] = []
    aside_items: list[DeskItem] = []
    for r in rows:
        when = ago(now - _when(r["archived"]))
        title, link = _thread_title(r["card"], titles), f"/planning/{r['card']}"
        if r["card"] in waiting:
            words = f"{waiting[r['card']]} · set aside {when} ago"
            aside_items.append(DeskItem("set aside", title, words, link))
        else:
            words = " · ".join(filter(None, [r["archived_why"], f"archived {when} ago"]))
            archived_items.append(DeskItem("archived", title, words, link))
    return archived_items, aside_items


# --- the tiles ----------------------------------------------------------------------------


def factory_now(conn: sqlite3.Connection, project: str, now: datetime) -> dict[str, object]:
    """The tile: the running job, the reply being written and the replies in line after it
    (F84 D6), or when the next reply is expected."""
    jobs = [j for j in running_jobs(conn, project, now) if j.live]
    project_id = metrics.find_project(conn, project)
    pending = project_id is not None and any(
        r["kind"] in REPLIES for r in metrics.open_jobs(conn, project_id)
    )
    working = [j for j in jobs if j.role not in REPLIES]
    places = reply_line(conn, project, now, jobs)
    thread = _writing(places)
    writing: dict[str, object] | None = None
    if thread is not None and project_id is not None:
        line = [p for p in places.values() if p.place > 0]
        ends = [p.done for p in line if p.done is not None]
        writing = {
            "thread": thread,
            "title": _thread_title(thread, _card_titles(conn, project_id)),
            "elapsed": places[thread].elapsed,
            "count": len(line),
            "all": max(ends) if line and len(ends) == len(line) else None,
        }
    paused = metrics.open_pause(conn)  # the whole factory's, as the top bar says (2026-11-18)
    return {
        "paused": None if paused is None else f"{local(paused):%H:%M}",
        "running": working[0] if working else None,
        "writing": writing,
        "next_reply": _next_reply(
            conn, project, jobs, pending, _held(conn, project_id, now), thread
        ),
    }


@router.get("/planning", response_class=HTMLResponse)
def planning(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    """The owner's desk: the two tiles, what waits for the owner, and Plant an idea."""
    window = next(
        (a for a in agent_allowances(conn, now) if a.label == "Claude" and a.window == "five_hour"),
        None,
    )
    week = next(
        (a for a in agent_allowances(conn, now) if a.label == "Claude" and a.window == "seven_day"),
        None,
    )
    c = coming(conn, project, now)
    pace = claude_pace(conn, project, now)
    groups = desk_reader.desk(conn, project, now)
    planning_count = len(desk_reader.waiting_for_you(groups))
    archived_all, set_aside = archived_lists(conn, project, now)
    archived_total = len(archived_all)
    show_all = request.query_params.get("archived") == "all"
    archived_shown = archived_all if show_all else archived_all[:20]
    return render(
        request,
        conn,
        project,
        "planning.html",
        {
            "active": "/planning",
            "factory": factory_now(conn, project, now),
            "window": window,
            "week": week,
            "pace": pace,
            "room": claude_room(conn, project, now),
            "coming": c,
            "groups": groups,
            "planning_count": planning_count,
            "archived": archived_shown,
            "archived_total": archived_total,
            "archived_show_all": show_all,
            "set_aside": set_aside,
        },
    )
