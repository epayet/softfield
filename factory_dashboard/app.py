"""The factory dashboard's service (ADR 13 item 2, f1 D1): a FastAPI app over the metrics
database, served at 127.0.0.1 by ``softfield dashboard`` (or at ``--host``, a LAN address).

- It restarts itself when its code changes, and each page polls ``/version`` to offer a refresh.
- One read-only connection per request (``Db``). The one write is ``POST /requests``
  (``requests.py``, ADR 18 item 2): a request row for the runner, on its own connection
  (``writable``), opened in that route only.
- Every page takes ``?project=`` (``Project``) and keeps it in its links (``q`` in templates).
- A page is a module with an ``APIRouter``, included in ``create_app``; it renders a template
  extending ``templates/base.html`` with ``render``. ``overview.py`` is the worked example.
"""

import hashlib
import os
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlencode

import uvicorn
from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.trustedhost import TrustedHostMiddleware

from factory_dashboard import machine
from factory_dashboard.markup import inline_html
from factory_dashboard.queries import local, signed
from runner.usage import short

# Each agent's colour token, as in the top of dashboard.css, by its id's prefix so a model's
# next version (local-qwen3.7…, ollama-nemotron-3-ultra) keeps its family's colour.
_AGENT_TOKENS = {
    "claude-opus": "--opus",
    "claude-sonnet": "--sonnet",
    "local-qwen": "--qwen",
    "ollama-gpt-oss": "--oss",
    "ollama-nemotron": "--nemo",
    "copilot-": "--copilot",
}


def agent_token(agent: str) -> str:
    """The CSS token for an agent's colour (f80 D2)."""
    return next((t for p, t in _AGENT_TOKENS.items() if agent.startswith(p)), "--muted")


HOST, PORT = "127.0.0.1", 8765
HERE = Path(__file__).parent
templates = Jinja2Templates(directory=HERE / "templates")


def usd(dollars: float) -> str:
    return f"-${-dollars:,.2f}" if dollars < -0.005 else f"${abs(dollars):,.2f}"


def pct(value: float) -> str:
    return f"{round(value)}%"


def ago(delta: timedelta) -> str:
    """``30 s``, ``3 min``, ``2 h``, ``5.9 days``: how long, to a glance."""
    seconds = max(0, int(delta.total_seconds()))
    if seconds < 90:
        return f"{seconds} s"
    if seconds < 90 * 60:
        return f"{round(seconds / 60)} min"
    if seconds >= 48 * 3600:
        days = seconds / 3600 / 24
        return f"{days:.1f} days".replace(".0 days", " days")
    return f"{seconds / 3600:.1f} h".replace(".0 h", " h")


def shown(at: str | datetime | None, form: str | None = None) -> str:
    """A stored time as a page prints it: local, whole by default, or in ``form`` (F187 D3)."""
    moment = local(at)
    if moment is None:
        return ""
    return moment.strftime(form) if form else moment.isoformat()


def when(at: str | datetime | None) -> str:
    """A stored time as a short local stamp: ``29 Oct 09:00`` (F440 D2)."""
    moment = local(at)
    if moment is None:
        return ""
    return moment.strftime("%-d %b %H:%M")


templates.env.filters.update(
    usd=usd,
    pct=pct,
    tokens=short,
    ago=ago,
    local=shown,
    when=when,
    agent_token=agent_token,
    signed=signed,
)

# Cache by path -> (mtime, first 10 hex chars of sha256).
_static_cache: dict[str, tuple[float, str]] = {}


def static(path: str) -> str:
    """Return ``/static/<path>?v=<first 10 hex of the file's sha256>``.

    The hash is cached keyed by (path, mtime) so a merge that only changes
    CSS still gives a new version (the server reloads its Python itself).
    A path that isn't a file under ``factory_dashboard/static/`` raises at
    render time, catching typos in templates.
    """
    full = HERE / "static" / path
    mtime = full.stat().st_mtime
    if path in _static_cache:
        prev_mtime, prev_hash = _static_cache[path]
        if prev_mtime == mtime:
            return f"/static/{path}?v={prev_hash}"
    h = hashlib.sha256(full.read_bytes()).hexdigest()[:10]
    _static_cache[path] = (mtime, h)
    return f"/static/{path}?v={h}"


templates.env.globals["static"] = static


def create_app(db: Path, project: str, host: str = HOST) -> FastAPI:
    """The dashboard over the database at ``db``, showing ``project`` unless asked otherwise,
    answering to loopback names and to ``host``, the address it listens on."""
    from factory_dashboard import (
        agents,
        bench,
        board,
        card,
        history,
        jobs,
        line,
        memory,
        milestones,
        overview,
        planning,
        projects,
        proposal,
        queue,
        reports,
        requests,
        runs,
        stacks_routes,
        thread,
        tickets,
    )

    app = FastAPI(title="softfield", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.db, app.state.project = db, project
    # Only loopback names and the address it listens on: a page elsewhere that rebinds its own
    # name to one of them is refused.
    hosts = list(dict.fromkeys([HOST, "localhost", host]))
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates.env.filters.update(md=inline_html)
    app.include_router(overview.router)
    app.include_router(milestones.router)
    app.include_router(card.router)
    app.include_router(line.router)
    app.include_router(tickets.router)
    app.include_router(jobs.router)
    app.include_router(reports.router)
    app.include_router(projects.router)
    app.include_router(stacks_routes.router)
    app.include_router(runs.router)
    app.include_router(agents.router)
    app.include_router(bench.router)
    app.include_router(requests.router)
    app.include_router(planning.router)
    app.include_router(thread.router)
    app.include_router(proposal.router)
    app.include_router(board.router)
    app.include_router(queue.router)
    app.include_router(history.router)
    app.include_router(memory.router)

    @app.get("/version", response_class=HTMLResponse)
    def version(seen: str = "") -> str:
        """The page's poller: itself again while ``seen`` is current, else the tag to reload."""
        if seen == code_version():
            return VERSION_POLL.format(version=seen)
        return NEW_VERSION

    return app


# A page's poller (base.html): asks every 10 s whether the dashboard's code is still ``version``.
VERSION_POLL = (
    '<span hx-get="/version?seen={version}" hx-trigger="every 10s" hx-swap="outerHTML"></span>'
)
# What replaces it then (f38): a tag hung on the top bar's hazard stripe, out of the flow so
# nothing on the page moves; ``href=""`` reloads the page it is on.
NEW_VERSION = (
    '<a class="version-tag" href="" role="status"'
    ' title="A new version of the dashboard is ready: tap to load it">'
    '<span class="arrow" aria-hidden="true">↻</span>New version</a>'
)


def code_version() -> str:
    """A short hash of the dashboard's files and when they changed: a new one means a new
    version (the server reloads its Python itself; templates and static files are read fresh)."""
    digest = hashlib.sha256()
    for path in sorted(HERE.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            digest.update(f"{path.relative_to(HERE)}:{path.stat().st_mtime_ns}\n".encode())
    return digest.hexdigest()[:12]


def from_env() -> FastAPI:
    """``create_app`` from what ``serve`` left in the environment: uvicorn's reloader imports
    the app by name in a fresh process."""
    env = os.environ
    return create_app(
        Path(env["FACTORY_DASHBOARD_DB"]),
        env["FACTORY_DASHBOARD_PROJECT"],
        env["FACTORY_DASHBOARD_HOST"] or HOST,
    )


def serve(db: Path, project: str, port: int = PORT, host: str = HOST) -> None:
    os.environ.update(
        FACTORY_DASHBOARD_DB=str(db), FACTORY_DASHBOARD_PROJECT=project, FACTORY_DASHBOARD_HOST=host
    )
    uvicorn.run(
        f"{__name__}:from_env",
        factory=True,
        reload=True,
        reload_dirs=[str(HERE), str(HERE.parent / "runner")],
        host=host,
        port=port,
        log_level="warning",
    )


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    """The database, read-only (``mode=ro``), for one request. FastAPI may open and use it on
    different threads, one after the other, hence ``check_same_thread=False``."""
    path: Path = request.app.state.db
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def writable(request: Request) -> sqlite3.Connection:
    """The database for writing (``mode=rw``: it makes no file), in autocommit as the runner
    opens it. Only ``POST /requests`` opens it, after its guard, and closes it."""
    path: Path = request.app.state.db
    return sqlite3.connect(
        f"{path.resolve().as_uri()}?mode=rw", uri=True, isolation_level=None, timeout=10
    )


def get_project(request: Request, project: str | None = None) -> str:
    return project or str(request.app.state.project)


def get_now() -> datetime:
    """The clock; tests override it."""
    return datetime.now(UTC)


Db = Annotated[sqlite3.Connection, Depends(get_db)]
Project = Annotated[str, Depends(get_project)]
Now = Annotated[datetime, Depends(get_now)]


@dataclass(frozen=True)
class Status:
    """What the factory does, in the top bar (f6-16): its words; ``tone`` (``asked`` while the
    owner's request is on its way); the request its sign posts (``pause``, ``resume``, none);
    and its dot (f17): ``lead`` or ``developer`` while that one's job runs, ``runner`` while
    the run works between jobs (F184), ``waiting`` for Claude, ``stopped`` with no live run,
    else ``idle``. ``pausing`` is what a pause asked now would say: the ⏸ sign shows it at the
    tap, the same words the server then says. ``job_for`` and ``attempt`` carry the job's
    elapsed time and attempt line (F272), set when the words name a live job."""

    words: str
    tone: str
    button: str | None
    project: str | None = None  # whose run it is: the button's request goes there (ADR 30)
    dot: str = "idle"
    pausing: str = "Pausing…"
    job_for: str | None = None  # how long the job has run: "14 min", "1 h 5 min"
    attempt: str | None = None  # the attempt line: "attempt 2 of 3", "attempt 2", etc.

    @property
    def job_line(self) -> str | None:
        """The job's line in the hover title and the phone's tapped words (F272 D4)."""
        if not self.job_for:
            return None
        return f"Job running {self.job_for}" + (f" · {self.attempt}" if self.attempt else "")


PAUSING = Status.pausing  # a pause with no job to stop and no work of the runner's to end
PICKING = "picking the next ticket"  # runner/session.py's PICKING: between jobs
IDLE = "Idle: "  # runner writes its idle activity starting with this prefix (F101)


def _clock(at: str) -> str:
    return local(at).strftime("%H:%M")


def _asked(conn: sqlite3.Connection, project: str) -> str | None:
    """The owner's latest pause or resume the runner hasn't taken yet, if any."""
    row = conn.execute(
        "SELECT r.kind FROM owner_requests r JOIN projects p ON p.id = r.project_id"
        " WHERE p.name = ? AND r.done IS NULL AND r.kind IN ('pause', 'resume')"
        " ORDER BY r.id DESC LIMIT 1",
        (project,),
    ).fetchone()
    return None if row is None else str(row["kind"])


def factory_wide_status(conn: sqlite3.Connection, project: str, now: datetime) -> Status:
    """The top bar's status for the whole factory, whichever project the page shows (the
    owner, 2026-10-14: picking a project is for planning and the board, not for what the
    factory does). Of every project's status: a pause first (it holds every project), then a
    running job (its dot is the lead's or a developer's, F132), a wait for Claude, a project
    between jobs, Idle, and Stopped last; it names its project
    when there is more than one, and its button posts there."""
    from runner import metrics

    # F262 D4: an archived project is off the picker, so off the status too
    listed = [p.name for p in metrics.projects_in_order(conn) if not metrics.is_archived(p)]
    names = listed or [project]
    found = [(name, factory_status(conn, name, now)) for name in names]

    def rank(status: Status) -> tuple[int, int]:
        if status.button == "resume" or "asked" in status.tone:
            # the paused project the lead works on, the owner's conversation first (F276 D1)
            if status.dot != "lead":
                return 0, 2
            answering = ("the lead is answering you", "the lead's reply")
            return 0, 0 if status.words.endswith(answering) else 1
        if status.dot in ("lead", "developer"):
            return 1, 0
        if status.words.startswith("Waiting for Claude"):
            return 2, 0
        if status.words.startswith("Running: "):
            return 3, 0
        if status.words.startswith("Idle: "):
            return 4, 0
        return (5 if status.words == "Stopped" else 4), 0

    name, status = min(found, key=lambda pair: rank(pair[1]))
    # the pause holds every project, and any project's Resume lifts it (2026-11-18): no name
    if len(names) == 1 or status.words == "Stopped" or status.words.startswith("Paused by you"):
        return replace(status, project=name)
    # a setup's words name its project already, running or pausing (F276)
    if status.words.endswith((f"setting up {name}", f"the setup of {name}")):
        return replace(status, project=name)
    words = status.words
    if words.startswith("Running: "):
        words = f"Running: {name} · {words.removeprefix('Running: ')}"
    elif words != PAUSING:  # it names no job, so no project either
        words = f"{words} · {name}"
    pausing = PAUSING if status.pausing == PAUSING else f"{status.pausing} · {name}"
    return replace(status, words=words, project=name, pausing=pausing)


def factory_status(conn: sqlite3.Connection, project: str, now: datetime) -> Status:
    """Stopped with no live run; else the owner's pause (held, asked, or a resume asked), a
    wait for Claude, the job running, what the run does between jobs, or idle with no work."""
    from factory_dashboard import machine, overview, queries  # overview imports this module
    from factory_dashboard.line import DEVELOPER_ROLES, _config  # line imports this module

    runs = overview.live_runs(conn, project, now)
    if not runs:
        return Status("Stopped", "", None, dot="stopped")
    paused, asked = queries.paused_since(conn), _asked(conn, project)
    if paused and asked == "resume":
        return Status("Resuming…", "asked", None)
    job_for: str | None = None
    attempt: str | None = None
    if paused:
        words = f"Paused by you since {_clock(paused)}"
        jobs = overview.running_jobs(conn, project, now)
        planner_job = next((j for j in jobs if j.live and j.role == "planner"), None)
        if planner_job:  # a planner's attempt counts its jobs, not tries: the time alone (D2)
            job_for = machine.on_for_delta(planner_job.elapsed)
            words = f"{words} · the lead is answering you"
            return Status(words, "warn", "resume", dot="lead", job_for=job_for)
        setup_job = next((j for j in jobs if j.live and j.role == "setup"), None)
        if setup_job:
            job_for = machine.on_for_delta(setup_job.elapsed)
            words = f"{words} · the lead is setting up {project}"
            return Status(words, "warn", "resume", dot="lead", job_for=job_for)
        return Status(words, "warn", "resume")
    # the dot is about the job the words name: the first live one
    jobs = overview.running_jobs(conn, project, now)
    job = next((j for j in jobs if j.live), None)
    dot = "runner" if job is None else "developer" if job.role in DEVELOPER_ROLES else "lead"
    waiting = next((r.waiting_until for r in runs if r.waiting_until), None)
    activity = next((r.activity for r in runs if r.activity), None) or PICKING
    # which job, still (the owner, 2026-10-08: the bar lost it), or the run's own work (F184)
    if job:
        if job.ticket:
            doing = job.ticket
        elif job.job_card:
            doing = f"{job.role} {job.job_card['key']}"
        elif job.role == "setup":  # plain words, no role or job number (F276)
            doing = f"the lead is setting up {project}"
        elif job.role == "planner":
            doing = "the lead is answering you"
        else:
            doing = f"{job.role}, job {job.job}"
    else:
        doing = activity
    # ADR 64: a pause stops the job in hand, and lets the runner's own work and Copilot's
    # pre-review end first
    if job and job.role == "pre-review":
        pausing = f"Pausing after {doing}"
    elif job:
        stopping = doing
        if job.role == "planner":
            stopping = "the lead's reply"
        elif job.role == "setup" and not job.ticket and not job.job_card:
            stopping = f"the setup of {project}"
        pausing = f"Pausing: stopping {stopping}"
    elif waiting or activity == PICKING or activity.startswith(IDLE):
        pausing = PAUSING
    else:
        pausing = f"Pausing after {activity}"
    if job:  # the job's readout, running or with a pause asked (F400 D1)
        job_for = machine.on_for_delta(job.elapsed)
        config = _config(conn, project) if job.role in ("developer", "last-attempt") else None
        attempt = overview.attempt_words(job, config.max_attempts if config else None)
    if asked == "pause":
        return Status(pausing, "warn asked", "resume", dot=dot, job_for=job_for, attempt=attempt)
    if waiting:
        words = f"Waiting for Claude until {_clock(waiting)}"
        return Status(words, "serious", "pause", dot="waiting", pausing=pausing)
    if job:
        return Status(
            f"Running: {doing}",
            "good",
            "pause",
            dot=dot,
            pausing=pausing,
            job_for=job_for,
            attempt=attempt,
        )
    if activity == PICKING and not (jobs or overview.has_work(conn, [project])):
        return Status("Idle: nothing to do", "", "pause")
    if activity.startswith(IDLE):
        return Status(activity, "", "pause")
    return Status(f"Running: {activity}", "good", "pause", dot="runner", pausing=pausing)


def top_bar(
    conn: sqlite3.Connection, project: str, now: datetime, *, planning_count: int | None = None
) -> dict[str, Any]:
    """The top bar's live facts on every page (f6-16): the factory's status and the Planning
    tab's count, and how long the computer has been on (F251), or None when it can't tell.
    ``render`` adds them to each page's first paint; ``/live/bar`` refreshes them (``/live`` on
    the Overview)."""
    from factory_dashboard.planning import desk, waiting_for_you  # planning imports this module

    booted = machine.booted_at(now)
    uptime = (
        {"for": machine.on_for(booted, now), "since": local(booted).strftime("%a %d %b %H:%M")}
        if booted is not None
        else None
    )
    return {
        "bar_status": factory_wide_status(conn, project, now),
        "planning_count": planning_count
        if planning_count is not None
        else len(waiting_for_you(desk(conn, project, now))),
        "uptime": uptime,
    }


def render(
    request: Request,
    conn: sqlite3.Connection,
    project: str,
    template: str,
    context: dict[str, Any],
    *,
    is_factory_wide: bool = False,
) -> HTMLResponse:
    """A page: ``template`` with the top bar's projects and live facts, and ``q`` to keep
    ``?project=``."""
    from factory_dashboard.projects import setup_strip  # projects imports app
    from runner import metrics

    # F262 D4: an archived project leaves the picker, unless the page is its own (then last)
    names = [p.name for p in metrics.projects_in_order(conn) if not metrics.is_archived(p)]
    # the clock a test pinned, as the routes' ``Now`` reads it
    now = request.app.dependency_overrides.get(get_now, get_now)()
    # bug-67: a project being set up says so on its pages; the Projects page has it on the plate
    strip = None if template == "projects.html" else setup_strip(conn, project, now)
    projects = names if project in names else [*names, project]
    return templates.TemplateResponse(
        request,
        template,
        {
            "project": project,
            "projects": projects,
            # F132 D3: the project plate shows only when the factory has more than one
            "many_projects": len(projects) > 1,
            "is_factory_wide": is_factory_wide,
            "q": "?" + urlencode({"project": project}),
            "version_poll": VERSION_POLL.format(version=code_version()),
            **top_bar(conn, project, now, planning_count=context.get("planning_count")),
            "setup_strip": strip,
            **context,
        },
    )
