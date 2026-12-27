"""The page at ``/board`` (f5-16): ``board.py`` reads the cards, this draws them, a column per
stage, a plot per stage with its count (F15 D2), and a plain GET form for the search and the
kind (``?q=``, ``?kind=``). Its script moves cards and sends the whole order as one ``reorder``
(F15 D1, D3), through ``POST /requests``.
"""

from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard import board, planning
from factory_dashboard.app import render
from factory_dashboard.line import live_line
from factory_dashboard.web import Db, Now, Project

router = APIRouter()


@router.get("/board", response_class=HTMLResponse)
def board_page(
    request: Request,
    conn: Db,
    project: Project,
    now: Now,
    q: str | None = None,
    kind: str | None = None,
    view: str | None = None,
) -> HTMLResponse:
    kind = kind if kind in board.KINDS else ""  # anything else shows every kind
    view = "developers" if view == "developers" else ""  # anything else is the normal board
    found = board.board(conn, project, now, q=q, kind=kind, developers=bool(view))
    # The desk reads only the floor's ripe cards, which come from the tickets, not from ``cards``:
    # a board narrowed by a search counts the same (F324 D6)
    line = live_line(conn, project, now, cards=found)
    planning_count = len(planning.waiting_for_you(planning.desk(conn, project, now, line=line)))
    # the lever is a link to the other view, keeping the project, the search and the kind (D5)
    lever = {"project": project, "q": q or "", "kind": kind, "view": "" if view else "developers"}
    _, _, minutes = found.developers
    return render(
        request,
        conn,
        project,
        "board.html",
        {
            "active": "/board",
            "found": found,
            "words": board.WORDS,
            "search": q or "",  # ``q`` is the links' ``?project=`` in every template
            "kind": kind,
            "kinds": [("", "All"), ("bug", "Bugs")],
            "view": view,
            "lever": "/board?" + urlencode({k: v for k, v in lever.items() if v}),
            "dev_time": _hours(minutes) if minutes else "",
            "planning_count": planning_count,
        },
    )


def _hours(minutes: float) -> str:
    """``5 h 05 min``, or ``45 min`` under the hour (F146's mock-up)."""
    h, m = divmod(round(minutes), 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"
