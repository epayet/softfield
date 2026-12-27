"""The floor map at ``/floor`` (F199 D2) and the line's JSON routes: ``line.py`` reads the
factory, this draws it.

- **The map:** ``/floor`` draws ``line.live_line``'s document as one ``svg#map`` on a grid, from
  one of two tables in ``static/factory.js`` (wide or tall), sized to the screen, and replays it.
- **Replay** (f3-06): ``replay`` is the document at ``since`` and every event up to ``until``;
  ``static/factory.js`` only steps through it.
"""

import json
import sqlite3
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from factory_dashboard import queries
from factory_dashboard.bar import render
from factory_dashboard.field import _when
from factory_dashboard.line import (
    SEEN,
    Key,
    Work,
    _among,
    _field,
    _jobs,
    _machines,
    _machines_config,
    _states,
    _tickets,
    _work,
    _working,
    live_line,
    overnight,
    remember_look,
    since_url,
    stretches,
    trips,
)
from factory_dashboard.overview import every_project, on_the_floor
from factory_dashboard.queries import _failed_gate
from factory_dashboard.web import Db, Now, Project
from runner.tasks import milestone_order

router = APIRouter()

EVENTS = ("trip", "check", "machine", "limit", "card", "idle")  # at one moment, in this order
IDLE = timedelta(minutes=40)  # D10: a longer stretch with nothing working is one event
REPLAY_LIMIT = timedelta(days=7)  # the longest stretch ``/line/replay`` serves


# --- replay (f3-06) -------------------------------------------------------------------------


def _stages(field: dict[str, Any]) -> dict[Key, str]:
    """Each (project, milestone)'s stage on the field: ``rows``, ``ripe`` or ``stash``."""
    stages = {(r["project"], r["key"]): "rows" for r in field["rows"]}
    stages |= {(m["project"], m["key"]): "ripe" for m in field["ripe"]}
    return stages | {(m["project"], m["key"]): "stash" for m in field["stash"]}


def _idle(
    work: Sequence[Work], since: datetime, until: datetime
) -> list[tuple[datetime, datetime]]:
    """The stretches longer than ``IDLE`` with no job working, between ``since`` and ``until``."""
    found, cursor = [], since
    spans = sorted((w.started, w.until) for w in work if w.until is not None)
    for start, end in [*spans, (until, until)]:
        if end <= cursor:
            continue
        start = min(max(start, since), until)
        if start - cursor > IDLE:
            found.append((cursor, start))
        cursor = max(cursor, min(end, until))
        if cursor >= until:
            break
    return found


def replay(
    conn: sqlite3.Connection,
    project: str,
    since: datetime,
    until: datetime,
    *,
    projects: Sequence[str] | None = None,
) -> dict[str, Any]:
    """The line's document at ``since`` (``line``), then every event after it up to ``until``
    in time order, each ``{at, kind, ...}``:
    - ``trip``: a crate moves, ``{crate, project, belts, to}``;
    - ``check``: a crate's work passes or fails the checks, ``{crate, project, passed, gate}``;
    - ``machine``: a machine changes state or crate, ``{machine, state, ticket, project,
      reset}``;
    - ``limit``: an agent's limit starts or ends, ``{agent, state, resets}``;
    - ``card``: a milestone changes stage on the field, ``{card, project, stage}`` (None: off
      it);
    - ``idle``: nothing works for over 40 min, one event ``{until, minutes}`` (D10).
    Times are in ``since``'s zone. ``projects`` as for ``live_line``."""
    zone = since.tzinfo
    names = list(projects) if projects is not None else [project]

    def iso(moment: datetime) -> str:
        return moment.astimezone(zone).isoformat()

    def inside(moment: datetime) -> bool:
        return since < moment <= until

    every, work, jobs = trips(conn, names), _work(conn, names), _jobs(conn, names)
    tickets, config = _tickets(conn, names), _machines_config(conn, names)
    gates = {
        r["id"]: _failed_gate(r["gates"])
        for r in conn.execute(
            "SELECT j.id, j.gates FROM jobs j JOIN runs r ON r.id = j.run_id"  # noqa: S608
            f" JOIN projects p ON p.id = r.project_id WHERE {_among(names)}"
            " AND j.gates IS NOT NULL",
            names,
        )
    }
    events: list[dict[str, Any]] = []
    for trip in every:
        if not inside(trip.at):
            continue
        at = iso(trip.at)
        events.append(
            {
                "at": at,
                "kind": "trip",
                "crate": trip.crate,
                "project": trip.project,
                "belts": list(trip.belts),
                "to": trip.to,
            }
        )
        if any(belt.endswith("→checks") for belt in trip.belts):
            passed = trip.to == "merged"
            gate = None if passed or trip.job is None else gates.get(trip.job)
            events.append(
                {"at": at, "kind": "check", "crate": trip.crate, "project": trip.project,
                 "passed": passed, "gate": gate}
            )  # fmt: skip

    type Floor = dict[str, tuple[str, str | None, str | None, str | None]]

    def floor(moment: datetime) -> Floor:
        machines = _machines(conn, config, jobs, _working(work, moment, tickets), moment)
        return {
            m["id"]: (
                m["state"],
                (m["crate"] or {}).get("ticket"),
                m["reset"],
                (m["crate"] or {}).get("project"),
            )
            for m in machines
        }

    before = floor(since)
    on_floor = set(before)
    claude = any(agent.startswith(queries.LEAD_PREFIX) for agent in on_floor)
    limits = []
    for r in conn.execute(
        "SELECT agent, at, resets_at FROM usage_events WHERE kind = 'refusal'"
        " AND resets_at IS NOT NULL ORDER BY at"
    ):
        if r["agent"] in on_floor or (claude and r["agent"].startswith(queries.LEAD_PREFIX)):
            limits.append((r["agent"], _when(r["at"]), _when(r["resets_at"])))
    for agent, start, end in limits:
        for moment, state in ((start, "start"), (end, "end")):
            if inside(moment):
                events.append(
                    {"at": iso(moment), "kind": "limit", "agent": agent, "state": state,
                     "resets": iso(end)}
                )  # fmt: skip

    moments = {w.started for w in work} | {w.until for w in work if w.until is not None}
    moments |= {moment for _, start, end in limits for moment in (start, end)}
    for moment in sorted(m for m in moments if inside(m)):
        after = floor(moment.astimezone(zone))
        for machine, (state, ticket, reset, owner) in after.items():
            if before.get(machine) != (state, ticket, reset, owner):
                events.append(
                    {"at": iso(moment), "kind": "machine", "machine": machine, "state": state,
                     "ticket": ticket, "project": owner, "reset": reset}
                )  # fmt: skip
        before = after

    def stages(moment: datetime) -> dict[Key, str]:
        return _stages(_field(conn, names, _states(conn, names, every, moment), moment))

    changes = {t.at for t in every if t.to == "merged"}
    for r in conn.execute(
        "SELECT m.started, m.ended FROM milestones m JOIN projects p ON p.id = m.project_id"  # noqa: S608
        f" WHERE {_among(names)}",
        names,
    ):
        changes |= {_when(r[key]) for key in ("started", "ended") if r[key]}
    was = stages(since)
    for moment in sorted(m for m in changes if inside(m)):
        then = stages(moment)
        for owner, card in sorted(
            was.keys() | then.keys(), key=lambda c: (milestone_order(c[1]), names.index(c[0]))
        ):
            if was.get((owner, card)) != then.get((owner, card)):
                events.append(
                    {"at": iso(moment), "kind": "card", "card": card, "project": owner,
                     "stage": then.get((owner, card))}
                )  # fmt: skip
        was = then

    for start, end in _idle(work, since, until):
        minutes = int((end - start).total_seconds() // 60)
        events.append({"at": iso(start), "kind": "idle", "until": iso(end), "minutes": minutes})

    events.sort(key=lambda e: (_when(e["at"]), EVENTS.index(e["kind"])))
    return {
        "since": since.isoformat(),
        "until": until.isoformat(),
        "line": live_line(conn, project, until, at=since, projects=names),
        "events": events,
    }


# --- the routes -----------------------------------------------------------------------------


def _context(conn: sqlite3.Connection, project: str, now: datetime) -> dict[str, Any]:
    # the server's local time: the counts start at its midnight; the whole factory's (D9)
    # F262 D4: an archived project leaves the floor once its last job ends
    line = live_line(conn, project, now.astimezone(), projects=on_the_floor(conn, project, now))
    return {"active": "/line", "line": line}


@router.get("/line")
def line_redirect(request: Request) -> RedirectResponse:
    """The factory line is now the overview; /line redirects to / keeping query params."""

    query = request.url.query
    target = "/" + ("?" + query if query else "")
    return RedirectResponse(target, status_code=307)


@router.get("/floor", response_class=HTMLResponse)
def floor_map(request: Request, conn: Db, project: Project, now: Now) -> Response:
    """The map (F199 D2): the whole factory from above on one screen, refreshed from
    ``/line/live``, and Replay (D7), which plays the stretch chosen."""
    local = now.astimezone()
    since, choices = stretches(request, project, local, "/floor")
    context = {
        **_context(conn, project, now),
        "active": "/floor",
        "replay": since_url("/line/replay", project, since),
        "choices": choices,
    }
    response = render(request, conn, project, "floor.html", context, is_factory_wide=True)
    remember_look(request, response, local)
    return response


def _moment(value: str, name: str) -> datetime:
    try:
        return _when(value)
    except ValueError:
        raise HTTPException(400, f"{name} is not an ISO time") from None


@router.get("/line/replay")
def line_replay(
    request: Request,
    conn: Db,
    project: Project,
    now: Now,
    since: str | None = None,
    until: str | None = None,
) -> dict[str, Any]:
    """``replay`` as JSON, read-only: from ``since`` (default overnight) to ``until`` (default
    now), at most ``REPLAY_LIMIT`` long."""
    end = _moment(until, "until") if until else now.astimezone()
    start = _moment(since, "since") if since else overnight(end, request.cookies.get(SEEN))
    if start >= end:
        raise HTTPException(400, "since must come before until")
    start = max(start, end - REPLAY_LIMIT)
    return replay(conn, project, start, end, projects=every_project(conn, project))


@router.get("/line/live", response_class=HTMLResponse)
def line_live(request: Request, conn: Db, project: Project, now: Now) -> Response:
    """The map and its document; only the document, as JSON, when asked with ``Accept:
    application/json``: the page fetches it every 5 s and draws it in place (f3-17)."""
    context = _context(conn, project, now)
    if "application/json" in request.headers.get("accept", ""):
        # keys sorted, as the page's own block (``tojson``): an unchanged document reads the same
        return Response(json.dumps(context["line"], sort_keys=True), media_type="application/json")
    return render(request, conn, project, "_partials/line.html", context, is_factory_wide=True)
