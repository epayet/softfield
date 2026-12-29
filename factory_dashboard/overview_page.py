"""The Overview's page at ``/`` (ADR 13 item 3.1, f1 D3, D4, D7, D8), and the worked example for
a page: an ``APIRouter``, what it shows read by plain functions that return data
(``overview.py``), a template extending ``base.html``, and a chart's data for
``static/charts.js`` (D5).

Top to bottom: Needs you and Now (one htmx partial at ``/live``), the Claude
allowance, and the line on the floor.
"""

import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import board, planning, queries
from factory_dashboard.away import away_cards, away_every
from factory_dashboard.bar import factory_status, factory_wide_status, render
from factory_dashboard.coming import DeskItem, _card_titles
from factory_dashboard.line import chosen_stretch, glance, live_line, remember_look, stretches
from factory_dashboard.meters import (
    agent_allowances,
    claude_pace,
    claude_room,
    copilot_pace,
    reserve_switches,
)
from factory_dashboard.overview import (
    REPORT,
    Need,
    Running,
    _desks_filter,
    _week_of,
    attempt_words,
    every_project,
    has_work,
    live_runs,
    needs_you,
    notices,
    on_the_floor,
    ready_count,
    running_jobs,
    unread_reports,
)
from factory_dashboard.queue import NO_PLAN, lit_plan
from factory_dashboard.web import Db, Now, Project
from runner import metrics, ticket_checks

router = APIRouter()


def pause_words(conn: sqlite3.Connection, project: str, now: datetime) -> str | None:
    """The owner's pause for Now, in the top bar's own words (f28-02): held, asked, or a
    resume asked; None otherwise. The top bar holds the one Pause/Resume button."""
    status = factory_status(conn, project, now)
    return status.words if status.button == "resume" or status.words == "Resuming…" else None


# --- the routes ---------------------------------------------------------------------------


def _live_context(
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
    *,
    line: dict[str, Any] | None = None,
    cards: Mapping[str, board.Board] | None = None,
) -> dict[str, object]:
    """What the ``/live`` partial draws: Needs you, Now (what works) and the Queue (the runner's
    stored plan, F339 D1), for the whole factory (F132 D2): every project's, the same whichever
    project is picked. ``cards`` are the projects' boards by name and ``line`` the floor
    (every project's, F132 D9), when handed in; else each is built once here (F228)."""
    names = every_project(conn, project)
    # D1: an archived project has no desk plate or other line in Needs you, whichever project
    # is picked. The floor and line_stops use on_the_floor (keeps it while its job runs).
    floor = on_the_floor(conn, project, now)
    desks_projects = _desks_filter(conn, project)
    boards = dict(cards or {})
    for name in names:
        if name not in boards:
            boards[name] = board.board(conn, name, now)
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
    # titles), then every project's other items; archived projects left out
    desks = [
        {"project": p.name, "count": len(p.items)}
        for p in every
        if p.items and p.name in desks_projects
    ]
    # F97 D3: what stops the line shows in Now, not in Needs you
    stops = ("runner", "queue", ticket_checks.MAIN_RED_KIND)
    line_stops = [n for p in every for n in p.needs if n.kind in stops]
    needs = [n for p in every for n in p.needs if n.kind not in stops and p.name in desks_projects]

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
    # D1: word each notice from the item's kind and its card
    project_id = metrics.find_project(conn, project)
    card_titles: dict[str, str] = {}
    proposals: Sequence[DeskItem] = []
    if project_id is not None:
        card_titles = _card_titles(conn, project_id)
        proposals = planning._open_proposals(conn, project_id, now)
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
            planning._open_proposals(conn, other_id, now),
        )
        for oid, notice in other_notices.items():
            key = f"{name}/{oid}"
            notice["title"] = f"{name}: {notice['title']}"
            notice_data[key] = notice
    return {"notices": notice_data, "all_done": not (running or has_work(conn, names))}


def _bar_count(conn: sqlite3.Connection, project: str, now: datetime) -> int:
    """The Planning tab's count as ``/live`` has it, with no board built (F324 D7)."""
    local = now.astimezone()
    # The desk reads only the floor's ripe cards. Asked ``at`` a time, ``live_line`` builds no
    # board (only today's floor counts them). F262 D4: an archived project has no floor.
    line: dict[str, Any] = {"field": {"ripe": []}}
    if project in on_the_floor(conn, project, now):
        line = live_line(conn, project, local, at=local)
    return len(planning.waiting_for_you(planning.desk(conn, project, now, line=line)))


@dataclass(frozen=True)
class _ProjectLive:
    """One project's share of the live part (F132): its jobs, its open needs and its desk."""

    name: str
    jobs: list[Running]
    open_needs: list[Need]
    needs: list[Need]  # what Needs you lists: the desk's line stands for the rest
    items: list[DeskItem]  # the desk's items waiting for the owner
    reserve_cards: list[Any]


def _project_live(
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
    *,
    line: dict[str, Any] | None = None,
    cards: board.Board | None = None,
) -> _ProjectLive:
    """``project``'s share of the live part, its board and floor built once (F228) unless
    handed in. A floor handed in may be every project's (F132 D9): only ``project``'s crates
    are its."""
    jobs = running_jobs(conn, project, now)
    if cards is None:
        cards = board.board(conn, project, now)
    if line is None:
        line = live_line(conn, project, now.astimezone(), cards=cards)
    reserve_cards = board.reserve_marked(conn, project, now, found=cards)
    open_needs = needs_you(conn, project, now, jobs, ready_count(conn, project))
    # the desk's entry stands for its answers wanted (blocked tickets among them), its sign-offs
    # and why it can't start, so no lead reply (f6-09), stored sign-off row (f95-01), blocked or
    # can't-start row shows on its own
    on_desk = ("planning", "signoff", "blocked", metrics.CANT_START)
    needs = [n for n in open_needs if n.kind not in on_desk]
    # acted on waits on no one
    items = planning.waiting_for_you(planning.desk(conn, project, now, line=line))
    return _ProjectLive(project, jobs, open_needs, needs, items, reserve_cards)


@router.get("/", response_class=HTMLResponse)
def overview(request: Request, conn: Db, project: Project, now: Now) -> HTMLResponse:
    local = now.astimezone()
    # each project's board once, and the floor once: the whole factory's (F132 D9, F228)
    names = every_project(conn, project)
    cards = {name: board.board(conn, name, now) for name in names}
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
    open_needs = needs_you(conn, project, now, jobs, ready_count(conn, project))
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
