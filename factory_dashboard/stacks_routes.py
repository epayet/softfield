"""A project's app, from the Projects page (ADR 46 items 6 and 8, F239 D5): Run and Stop, at
once, without waiting for the runner.

- The dashboard's only writes besides a request row: ``docker compose up -d`` and ``stop``,
  each a fixed command in ``runner/stacks.py``, on a project taken from the registry. Nothing
  from the request reaches the command but the project's name, looked up.
- The guard is ``/requests``'s (ADR 18 item 3), checked before anything else: without it, 403,
  and Docker never runs.
- A name not in the registry, a project without ``[run]`` and Softfield itself answer 404.
- The answer is ``_partials/app_row.html``, re-drawn from ``state``; the Projects page draws
  the same partial from the same ``row_of`` (f239-05).
"""

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from factory_dashboard.bar import render
from factory_dashboard.requests import from_the_dashboard
from factory_dashboard.web import Db, Now, templates
from runner import metrics, stacks
from runner.config import ConfigError
from runner.gitops import Git, GitError
from runner.tasks import short_key

router = APIRouter()

FIX_LOG_LINES = 30  # of the app's logs, in the plant that asks for a fix (D7)
# What a project without a stack can plant (D7)
STACK_PLANT = (
    "Give {name} a Docker Compose stack the Projects page can run "
    "(ADR 46; what it needs: runner/instructions/run-stack.md)"
)

# The state's word on the page, beside its colour (D6)
STATE_WORDS = {
    stacks.RUNNING: "Running",
    stacks.STARTING: "Starting",
    stacks.STOPPED: "Stopped",
    stacks.CRASHED: "Crashed",
    stacks.UPDATE_FAILED: "Update failed",
    stacks.NO_DOCKER: "Docker isn't available",
    stacks.STOPPING: "Stopping",
    stacks.UPDATING: "Updating",
}
# The states whose app is up: they offer Stop; the others, a crashed app too, offer Run
# (`up -d` brings a crashed app back; a failed update left the old containers running, as an
# update under way still does)
UP = (stacks.RUNNING, stacks.STARTING, stacks.UPDATE_FAILED, stacks.UPDATING)
# The states that offer a card to fix them (D7)
BROKEN = (stacks.CRASHED, stacks.UPDATE_FAILED)

# The state's word on the plate, beside its colour (D4)
LIVE_STATES = ("idea", "planning", "ready", "building")
STATE_WORDS_ASKED = {
    "idea": "being planned",
    "planning": "being planned",
    "ready": "ready",
    "building": "building",
}


@dataclass(frozen=True)
class AskedCard:
    """A card the owner already asked for (D2)."""

    key: str = ""
    title: str | None = None
    state: str = ""
    href: str = ""
    on_its_way: bool = False


def asked_card(conn: sqlite3.Connection, project: str, text_start: str) -> AskedCard | None:
    """D2: the project's latest plant request whose value's text starts with ``text_start``.

    - not done and not dismissed → ``AskedCard(on_its_way=True)``, other fields empty;
    - done with a result naming a card whose ``milestones`` row (same project, key = the path's
      stem) is in a live state (``idea``, ``planning``, ``ready``, ``building``) → that card;
    - anything else (refused, card done, removed or merged away) → None.
    """
    row = conn.execute(
        "SELECT r.result, r.done FROM owner_requests r"
        " JOIN projects p ON p.id = r.project_id"
        " WHERE p.name = ?"
        " AND r.kind = 'plant'"
        " AND json_extract(r.value, '$.text') LIKE ?"
        " ORDER BY r.id DESC LIMIT 1",
        (project, text_start + "%"),
    ).fetchone()
    if row is None:
        return None

    # Not done: on its way
    if row["done"] is None:
        return AskedCard(on_its_way=True)

    # Done: parse the result to find the card path
    result = row["result"] or ""
    if not result.startswith("planted "):
        return None

    # Extract the path from "planted <path>" or "planted <path>, queued for the lead"
    path_str = result[8:].split(",")[0].strip()
    stem = Path(path_str).stem  # e.g. "m13-give-coaster-ranker-a-docker-compose"

    # Look up the milestone
    milestone = conn.execute(
        "SELECT m.state, m.title FROM milestones m JOIN projects p ON p.id = m.project_id"
        " WHERE p.name = ? AND m.key = ?",
        (project, stem),
    ).fetchone()
    if milestone is None or milestone["state"] not in LIVE_STATES:
        return None

    short = short_key(stem).upper()
    return AskedCard(
        key=short,
        title=milestone["title"] or "",
        state=STATE_WORDS_ASKED.get(milestone["state"], milestone["state"]),
        href=f"/planning/{short_key(stem)}?project={project}",
    )


def plant_value(text: str) -> str:
    """A ``plant`` request's value, in the Plant box's shape: planted and asks the lead. Its
    ``from`` marks the card's words as this page's, not the owner's (F299 D2)."""
    return json.dumps({"text": text, "ask": True, "from": "projects"})


@dataclass(frozen=True)
class AppRow:
    """What ``_partials/app_row.html`` draws for one project's app."""

    name: str
    app: stacks.StackState
    path: str  # the app's URL path, from ``[run]``: Open is the page's host, ``url_port`` and it
    commit: str = ""  # main's commit the app is on (an update failed: the one it failed on)
    fix: str = ""  # the "Plant and ask the lead to fix it" value, for a crash or a failed update
    error: str = ""  # why a press failed
    asked: AskedCard | None = None  # a fix card the owner already asked for (F300 D2, D5)

    @property
    def word(self) -> str:
        return STATE_WORDS.get(self.app.word, self.app.word)

    @property
    def word_lower(self) -> str:
        """Lowercase word for the Needs you line (e.g. 'crashed', 'update failed')."""
        return self.word.lower()

    @property
    def up(self) -> bool:
        return self.app.word in UP

    @property
    def running(self) -> bool:
        return self.app.word == stacks.RUNNING

    @property
    def summary(self) -> str:
        """The detail's last line: a failed update's is the end of its build's output."""
        lines = self.app.detail.strip().splitlines()
        return lines[-1] if lines else ""

    @property
    def needs_you(self) -> bool:
        """Whether this app needs the owner's attention (crashed or update failed)."""
        return self.app.word in BROKEN

    @property
    def busy(self) -> bool:
        """Whether a command is currently at work on this app."""
        return self.app.busy

    @property
    def elapsed(self) -> str:
        return elapsed(self.app.since)

    @property
    def doing_text(self) -> str:
        """What is happening: 'Building the image', 'Stopping', or 'Updating to main...'."""
        if self.app.word == stacks.STARTING:
            return "Building the image"
        if self.app.word == stacks.STOPPING:
            return "Stopping"
        if self.app.word == stacks.UPDATING:
            if self.app.commit:
                return f"Updating to main {self.app.commit[:7]}"
            return "Updating"
        return ""


def elapsed(since: str) -> str:
    """How long since ``since``, an ISO time: under a minute in seconds, then "N min SS s"."""
    try:
        total = int((datetime.now(UTC) - datetime.fromisoformat(since)).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return "0 s"
    if total < 60:
        return f"{max(total, 0)} s"
    return f"{total // 60} min {total % 60:02d} s"


def _checkout_commit(stack: stacks.Stack) -> str:
    try:
        return Git(stack.checkout).head() if stack.checkout.is_dir() else ""
    except (GitError, OSError):
        return ""


def fix_text(name: str, stack: stacks.Stack, app: stacks.StackState, commit: str) -> str:
    """D7: what happened, ``state``'s detail and the last log lines, for a planner that can't
    run Docker."""
    what = "crashed" if app.word == stacks.CRASHED else "didn't update"
    head = f"{name}'s app {what}"
    if app.since:
        head += f" at {app.since}"
    if commit:
        head += f" on main {commit}"
    lines = stacks.logs(stack, lines=FIX_LOG_LINES).rstrip("\n")
    return f"{head}: find out why and fix it\n\n{app.detail}\n\n```\n{lines}\n```"


def row_of(
    conn: sqlite3.Connection,
    name: str,
    stack: stacks.Stack,
    error: str = "",
) -> AppRow:
    """The project's app row, from its state now."""
    app = stacks.state(stack)
    commit = app.commit or (_checkout_commit(stack) if app.word in BROKEN else "")
    fix = plant_value(fix_text(name, stack, app, commit)) if app.word in BROKEN else ""
    asked: AskedCard | None = None
    if app.word in BROKEN:
        text_start = f"{name}'s app "
        asked = asked_card(conn, name, text_start)
    return AppRow(name, app, stack.path, commit, fix, error, asked)


def stack_of(conn: sqlite3.Connection, name: str) -> stacks.Stack | None:
    """The app of a registered project with ``[run]``; None for any other name, for a project
    whose ``project.toml`` can't be read, and for Softfield itself (ADR 46 item 8)."""
    row = next((p for p in metrics.projects_in_order(conn) if p.name == name), None)
    if row is None or not row.repo:
        return None
    try:
        return stacks.stack_for(Path(row.repo))
    except (ConfigError, OSError):
        return None


def app_row(
    request: Request, conn: Db, name: str, stack: stacks.Stack, error: str = ""
) -> HTMLResponse:
    """The project's app row, from its state now; ``error`` says why a press failed."""
    return templates.TemplateResponse(
        request, "_partials/app_row.html", {"row": row_of(conn, name, stack, error)}
    )


def _guarded_stack(request: Request, conn: sqlite3.Connection, name: str) -> stacks.Stack:
    if not from_the_dashboard(request):
        raise HTTPException(403, "only the dashboard's own page may run or stop an app")
    stack = stack_of(conn, name)
    if stack is None:
        raise HTTPException(404, "no project with an app the dashboard can run")
    return stack


def _press(request: Request, conn: Db, name: str, doing: str) -> HTMLResponse:
    """Begin ``doing`` on the project's app and answer its row at once, already busy (F284 D1);
    a press on a busy app launches nothing (D5)."""
    stack = _guarded_stack(request, conn, name)
    if not stacks.state(stack).busy:
        try:
            stacks.begin(stack, doing)
        except stacks.StackError as exc:
            return app_row(request, conn, name, stack, str(exc))
    return app_row(request, conn, name, stack)


@router.post("/projects/{name}/run", response_class=HTMLResponse)
def run_app(name: str, request: Request, conn: Db) -> HTMLResponse:
    """Begin ``docker compose up -d`` on the project's checkout of main; its row re-drawn."""
    return _press(request, conn, name, "start")


@router.post("/projects/{name}/stop", response_class=HTMLResponse)
def stop_app(name: str, request: Request, conn: Db) -> HTMLResponse:
    """Begin ``docker compose stop``; the project's row re-drawn."""
    return _press(request, conn, name, "stop")


@router.get("/projects/{name}/app", response_class=HTMLResponse)
def app_row_page(name: str, request: Request, conn: Db) -> HTMLResponse:
    """The project's app row, from its state now; no guard (D6, a GET)."""
    stack = stack_of(conn, name)
    if stack is None:
        raise HTTPException(404, "no project with an app the dashboard can run")
    return app_row(request, conn, name, stack)


@router.get("/projects/{name}/logs")
def logs_page(
    name: str, request: Request, conn: Db, now: Now, service: str | None = None
) -> HTMLResponse:
    """The app's logs page: state on top, last 200 lines, service chooser; the page polls
    itself every 5 s and swaps in its ``#logs-live`` part."""
    stack = stack_of(conn, name)
    if stack is None:
        raise HTTPException(404, "no project with an app the dashboard can run")
    services = stacks.services(stack)
    if service and service not in services:
        raise HTTPException(404, "service not in stack")
    app_state = stacks.state(stack)
    return render(
        request,
        conn,
        name,
        "app_logs.html",
        {
            "name": name,
            "app": app_state,
            "word": STATE_WORDS.get(app_state.word, app_state.word),
            "since": elapsed(app_state.since) if app_state.busy else "",
            **_lines(stack, app_state, stacks.logs(stack, service=service or None)),
            "service": service or "",
            "services": services,
            "updated": now,
        },
    )


TAIL_LINES = 40  # in the box under the row (D7)


def _lines(stack: stacks.Stack, app: stacks.StackState, logs: str) -> dict[str, str]:
    """``_partials/log_lines.html``'s context: the app's lines, and the build's while the app
    is busy or its last build failed (D7, D8)."""
    build = app.busy or stacks.build_failed(stack)
    return {"logs": logs, "build_lines": stacks.build_lines(stack, TAIL_LINES) if build else ""}


@router.get("/projects/{name}/logs/tail", response_class=HTMLResponse)
def logs_tail(name: str, request: Request, conn: Db) -> HTMLResponse:
    """The lines of the box under the app's row (D7), without the page around them."""
    stack = stack_of(conn, name)
    if stack is None:
        raise HTTPException(404, "no project with an app the dashboard can run")
    lines = _lines(stack, stacks.state(stack), stacks.logs(stack, lines=TAIL_LINES))
    return templates.TemplateResponse(request, "_partials/log_lines.html", lines)
