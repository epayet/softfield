"""``POST /requests``: the dashboard asks the runner for something (ADR 18 items 2 and 3, f5 D3).

- Its only write: one ``owner_requests`` row, which the runner applies as its console command
  would (``runner/requests.py``), and in the same transaction the files sent with a plant or a
  message (``owner_files``, ADR 49). It changes nothing else, and never git or
  ``.softfield/tasks/``. The same press sent again within a minute writes nothing and answers
  with the row it made (F98 D2).
- The guard: htmx's ``HX-Request`` header, and an ``Origin`` (else a ``Referer``) whose host is
  the request's own, so a website open in the owner's browser can't post here. Anything else
  is 403, before the database is opened for writing.
- The answer is ``_partials/request.html``: "Asked", polling ``GET /requests/{id}`` every 5 s
  until the runner finishes the request, then its result.
- ``GET /files/{id}`` gives one of those files back so that nothing in it can run here: the four
  picture types inline, known by their first bytes, and anything else as a download.

The worked example for a button that asks the runner (``.softfield/developer.md``).
"""

import base64
import json
import re
import sqlite3
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from factory_dashboard.web import Db, Now, templates, writable
from runner import metrics
from runner.requests import (
    ACCEPT_ADR,
    APPROVE_PLAN,
    ARCHIVE,
    ARCHIVE_PROJECT,
    CHANGE,
    DISMISS,
    DROP_SEED,
    DROP_TICKET,
    FORGET_PROJECT,
    NEW_PROJECT,
    PAUSE,
    PAUSE_PROJECT,
    PLAN_MESSAGE,
    PLANT,
    PROJECT_ORDER,
    QUEUE,
    READ_REPORT,
    READ_UPDATE,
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
# merged-away card split back out (F311 D3), and a review's idea turned down (F357 D1), and a
# set-aside ticket removed (F231 D1); the runner checks each value, as for the first three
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
    DROP_TICKET,
    READ_UPDATE,
)


def from_the_dashboard(request: Request) -> bool:
    """An htmx request from a page this server served: its ``Origin``, or without one its
    ``Referer``, names the host it was sent to (``TrustedHostMiddleware`` vouches for that)."""
    if request.headers.get("hx-request") != "true":
        return False
    source = request.headers.get("origin") or request.headers.get("referer")
    host = request.headers.get("host")
    return bool(source and host) and urlsplit(source).netloc == host


# ADR 49 item 1: what a plant or a message may carry
MAX_FILES = 6
MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_NAME = 80
BINARY = "application/octet-stream"
# the pictures shown inline, by their first bytes; an SVG can hold a script, so it isn't one
_PICTURES = (
    (re.compile(rb"\x89PNG\r\n\x1a\n"), "image/png"),
    (re.compile(rb"\xff\xd8\xff"), "image/jpeg"),
    (re.compile(rb"GIF8[79]a"), "image/gif"),
    (re.compile(rb"RIFF.{4}WEBP", re.DOTALL), "image/webp"),
)
_DATA_URL = re.compile(r"data:[^,]*;base64,")


def _mime(data: bytes) -> str:
    """The type of a file from its first bytes, never from what it was sent as (F268 D2)."""
    return next((mime for start, mime in _PICTURES if start.match(data)), BINARY)


def _clean(name: str) -> str:
    """The last part of a file's name, safe in a path and a header; its end is kept when it is
    too long, so its extension stays (F268 D2)."""
    last = re.split(r"[/\\]", name)[-1]
    return re.sub(r"[^A-Za-z0-9._-]", "-", last)[-MAX_NAME:] or "file"


def _sent_file(item: object) -> metrics.OwnerFile:
    """One of the page's ``files``, decoded; a 400 when it can't be taken."""
    name, url = (item.get("name"), item.get("data")) if isinstance(item, dict) else (None, None)
    start = _DATA_URL.match(url) if isinstance(url, str) else None
    if not isinstance(name, str) or not isinstance(url, str) or start is None:
        raise HTTPException(400, "each file is a name and a base64 data: URL")
    try:
        data = base64.b64decode(url[start.end() :], validate=True)
    except ValueError:
        raise HTTPException(400, f"{_clean(name)} isn't a base64 data: URL") from None
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(400, f"{_clean(name)} is over 25 MB")
    return metrics.OwnerFile(_clean(name), _mime(data), data)


def _split_files(
    kind: str, value: str | None
) -> tuple[dict[str, Any], list[metrics.OwnerFile]] | None:
    """A value that has ``files`` (F268 D1): the rest of it, and the files. None for one
    without, which is stored as it came. A 400, before anything is written, for files that
    can't be taken or on a kind that takes none."""
    try:
        said = json.loads(value or "")
    except ValueError:
        return None
    if not isinstance(said, dict) or "files" not in said:
        return None
    if kind not in (PLANT, PLAN_MESSAGE):
        raise HTTPException(400, f"{kind} takes no files")
    sent = said.pop("files")
    if not isinstance(sent, list):
        raise HTTPException(400, "files is a list, each a name and a data: URL")
    if len(sent) > MAX_FILES:
        raise HTTPException(400, f"at most {MAX_FILES} files at once")
    return said, [_sent_file(item) for item in sent]


def _stored_files(
    conn: sqlite3.Connection, *, file: int | None = None, request: int | None = None
) -> list[sqlite3.Row]:
    """The one ``file``, or every file of a ``request``, each with its project's repo."""
    return conn.execute(
        "SELECT f.*, p.repo FROM owner_files f JOIN owner_requests r ON r.id = f.request_id"
        " JOIN projects p ON p.id = r.project_id WHERE f.id = ? OR f.request_id = ? ORDER BY f.id",
        (file, request),
    ).fetchall()


def _contents(file: sqlite3.Row) -> bytes | None:
    """A stored file's bytes: the row's, or once the runner emptied them the file at its
    ``path``, only under its own project's ``.softfield/var/files/`` (F268 D3), links followed.
    None when it isn't there."""
    kept: bytes | None = file["bytes"]
    if kept or file["path"] is None:
        return kept
    if not file["repo"]:
        return None
    repo = Path(file["repo"])
    try:
        path: Path = (repo / file["path"]).resolve()
        if not path.is_relative_to((repo / ".softfield" / "var" / "files").resolve()):
            return None
        return path.read_bytes()
    except OSError, ValueError:  # gone, a folder, or no path at all
        return None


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


def _taken_with_files(
    conn: sqlite3.Connection,
    project: int,
    asked: tuple[str, str | None, dict[str, Any]],
    files: Sequence[metrics.OwnerFile],
    now: datetime,
) -> sqlite3.Row | None:
    """``_taken`` for a press with files: the row holds their ids, so the words are compared
    without them, and the files by name and bytes."""
    kind, subject, said = asked
    last = metrics.last_request(conn, project)
    if last is None or _taken(conn, project, (kind, subject, last["value"]), now) is None:
        return None
    try:
        before = json.loads(last["value"] or "")
    except ValueError:
        return None
    if not isinstance(before, dict) or "files" not in before:
        return None
    del before["files"]
    if before != said:
        return None
    stored = [(f["name"], _contents(f)) for f in _stored_files(conn, request=last["id"])]
    return last if stored == [(f.name, f.data) for f in files] else None


@router.post("/requests", response_class=HTMLResponse)
async def ask(request: Request, now: Now) -> HTMLResponse:
    """Write one request row for the runner, from the dashboard's own page only."""
    if not from_the_dashboard(request):
        raise HTTPException(403, "only the dashboard's own page may ask")
    form = {k: v[0] for k, v in parse_qs((await request.body()).decode()).items()}
    kind = form.get("kind")
    if kind not in KINDS:
        raise HTTPException(400, f"not a request the runner takes: {kind!r}")
    subject, value = form.get("subject"), form.get("value")
    with_files = _split_files(kind, value)
    conn = writable(request)
    try:
        conn.row_factory = sqlite3.Row
        project = metrics.find_project(conn, form.get("project") or request.app.state.project)
        if project is None:
            raise HTTPException(404, "no such project")
        at = now.isoformat()
        # no await from here to the insert, so two presses can't both miss each other
        if with_files is None:
            row = _taken(conn, project, (kind, subject, value), now)
            if row is None:
                request_id = metrics.add_request(conn, project, kind, subject, value, at)
                row = metrics.find_request(conn, request_id)
        else:
            said, files = with_files
            row = _taken_with_files(conn, project, (kind, subject, said), files, now)
            if row is None:
                request_id = metrics.add_request_with_files(
                    conn, project, kind, subject, said, files, at
                )
                row = metrics.find_request(conn, request_id)
        assert row is not None  # noqa: S101 - taken already, or just written
    finally:
        conn.close()
    return _status(request, row)


@router.get("/files/{file_id}")
def owner_file(conn: Db, file_id: int) -> Response:
    """A file the owner sent with their words (F268 D3). Its type comes from its bytes, here
    again: only a picture is shown, so an SVG or an HTML page never runs as the dashboard's."""
    found = _stored_files(conn, file=file_id)
    data = _contents(found[0]) if found else None
    if data is None:
        raise HTTPException(404, "no such file")
    mime = _mime(data)
    headers = {"X-Content-Type-Options": "nosniff"}
    if mime == BINARY:
        headers["Content-Disposition"] = f'attachment; filename="{_clean(found[0]["name"])}"'
    return Response(data, media_type=mime, headers=headers)


@router.get("/requests/{request_id}", response_class=HTMLResponse)
def status(request: Request, conn: Db, request_id: int) -> HTMLResponse:
    """The request's status, for its partial to poll: "Asked" until done, then its result."""
    row = conn.execute("SELECT * FROM owner_requests WHERE id = ?", (request_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "no such request")
    return _status(request, row)
