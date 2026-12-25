"""``POST /requests``: the dashboard asks the runner for something (ADR 18 items 2 and 3, f5 D3).

- Its only write: one ``owner_requests`` row, which the runner applies as its console command
  would (``runner/requests.py``). It changes nothing else, and never git or ``.softfield/tasks/``.
  The same press sent again within a minute writes nothing and answers with the row it made
  (F98 D2).
- The guard: htmx's ``HX-Request`` header, and an ``Origin`` (else a ``Referer``) whose host is
  the request's own, so a website open in the owner's browser can't post here. Anything else
  is 403, before the database is opened for writing.
- The answer is ``_partials/request.html``: "Asked", polling ``GET /requests/{id}`` every 5 s
  until the runner finishes the request, then its result.

The worked example for a button that asks the runner (``.softfield/developer.md``).
"""

import sqlite3
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from factory_dashboard.app import Db, Now, templates, writable
from runner import metrics
from runner.requests import (
    ACCEPT_ADR,
    APPROVE_PLAN,
    ARCHIVE,
    ARCHIVE_PROJECT,
    CHANGE,
    DISMISS,
    DROP_SEED,
    FORGET_PROJECT,
    NEW_PROJECT,
    PAUSE,
    PAUSE_PROJECT,
    PLAN_MESSAGE,
    PLANT,
    PROJECT_ORDER,
    QUEUE,
    READ_REPORT,
    REJECT,
    REMEMBER,
    REORDER,
    RESERVE,
    RESUME,
    RESUME_PROJECT,
    REVIEW_AGAIN,
    RUN_NOW,
    SAVE_MEMORY,
    SEND_BACK,
    SET_ASIDE,
    SIGNOFF,
    SKIP,
    SPLIT,
    STAR,
    TURN_DOWN,
    UNARCHIVE_PROJECT,
)

router = APIRouter()

SAME_PRESS = timedelta(seconds=60)  # how long an identical press is the same one (F98 D2)

# The planning room's six (f6 D1) too, Now's pause and resume (f5-18), archiving a thread
# (2026-10-07; f6-18's priority went with the number, ADR 45), dismissing
# words that didn't go through (F31 D9), rejecting a proposal (F31 D2), and editing or
# cancelling a waiting plant or message (F14 D1), the board's order sent whole (F15 D3), and
# the Projects page's order (ADR 30 item 6), a project started there (F122 D2) and one paused or
# resumed alone (F124 D3), a blocked ticket set aside (F106 D3) or a card's round dropped (F65
# D6, the value "round"), and a stopped review started
# again (F97), a review's memory plate kept or dropped (F180 D3), and a thread starred or
# unstarred (F333 D3), and the job in hand skipped (F381 D1), a row of the queue run next
# (F415 D1), and a weekly report opened (F59 D14), and a memory file saved whole (F401 D2), and a
# merged-away card split back out (F311 D3), and a review's idea turned down (F357 D1); the
# runner checks each value, as for the first three
KINDS = (
    SIGNOFF,
    RESERVE,
    QUEUE,
    SET_ASIDE,
    PLAN_MESSAGE,
    PLANT,
    SEND_BACK,
    ACCEPT_ADR,
    APPROVE_PLAN,
    DROP_SEED,
    PAUSE,
    RESUME,
    ARCHIVE,
    DISMISS,
    REJECT,
    CHANGE,
    REORDER,
    PROJECT_ORDER,
    PAUSE_PROJECT,
    RESUME_PROJECT,
    ARCHIVE_PROJECT,
    UNARCHIVE_PROJECT,
    FORGET_PROJECT,
    NEW_PROJECT,
    REVIEW_AGAIN,
    REMEMBER,
    SAVE_MEMORY,
    STAR,
    SKIP,
    RUN_NOW,
    READ_REPORT,
    SPLIT,
    TURN_DOWN,
)


def from_the_dashboard(request: Request) -> bool:
    """An htmx request from a page this server served: its ``Origin``, or without one its
    ``Referer``, names the host it was sent to (``TrustedHostMiddleware`` vouches for that)."""
    if request.headers.get("hx-request") != "true":
        return False
    source = request.headers.get("origin") or request.headers.get("referer")
    host = request.headers.get("host")
    return bool(source and host) and urlsplit(source).netloc == host


def _status(request: Request, row: sqlite3.Row) -> HTMLResponse:
    return templates.TemplateResponse(request, "_partials/request.html", {"asked": row})


def _taken(
    conn: sqlite3.Connection,
    project: int,
    asked: tuple[str, str | None, str | None],
    now: datetime,
) -> sqlite3.Row | None:
    """The row this press was stored as already (F98 D2): the answer was lost and the owner
    pressed again. Only the project's most recent request counts, so Pause, Resume, Pause
    stays three."""
    last = metrics.last_request(conn, project)
    if last is None or (last["kind"], last["subject"], last["value"]) != asked:
        return None
    return last if now - datetime.fromisoformat(last["created"]) < SAME_PRESS else None


@router.post("/requests", response_class=HTMLResponse)
async def ask(request: Request, now: Now) -> HTMLResponse:
    """Write one request row for the runner, from the dashboard's own page only."""
    if not from_the_dashboard(request):
        raise HTTPException(403, "only the dashboard's own page may ask")
    form = {k: v[0] for k, v in parse_qs((await request.body()).decode()).items()}
    kind = form.get("kind")
    if kind not in KINDS:
        raise HTTPException(400, f"not a request the runner takes: {kind!r}")
    conn = writable(request)
    try:
        conn.row_factory = sqlite3.Row
        project = metrics.find_project(conn, form.get("project") or request.app.state.project)
        if project is None:
            raise HTTPException(404, "no such project")
        subject, value = form.get("subject"), form.get("value")
        # no await from here to the insert, so two presses can't both miss each other
        row = _taken(conn, project, (kind, subject, value), now)
        if row is None:
            request_id = metrics.add_request(conn, project, kind, subject, value, now.isoformat())
            row = conn.execute(
                "SELECT * FROM owner_requests WHERE id = ?", (request_id,)
            ).fetchone()
    finally:
        conn.close()
    return _status(request, row)


@router.get("/requests/{request_id}", response_class=HTMLResponse)
def status(request: Request, conn: Db, request_id: int) -> HTMLResponse:
    """The request's status, for its partial to poll: "Asked" until done, then its result."""
    row = conn.execute("SELECT * FROM owner_requests WHERE id = ?", (request_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "no such request")
    return _status(request, row)
