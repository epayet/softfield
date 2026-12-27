"""What every page of the dashboard needs of the web: the database, the clock and the project of
a request, the templates with their filters, and the code's version. It sits below every page.

- One read-only connection per request (``Db``). The one write is ``POST /requests``
  (``requests.py``, ADR 18 item 2): a request row for the runner, on its own connection
  (``writable``), opened in that route only.
- Every page takes ``?project=`` (``Project``) and keeps it in its links (``q`` in templates).
"""

import hashlib
import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from fastapi.templating import Jinja2Templates

from factory_dashboard.markup import inline_html
from factory_dashboard.queries import ago, local, pct, signed, usd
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


HERE = Path(__file__).parent
templates = Jinja2Templates(directory=HERE / "templates")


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
    md=inline_html,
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


def _has_readouts(job: object) -> bool:
    """Whether a job has at least one readout value."""
    for attr in (
        "minutes",
        "tokens_in",
        "tokens_cached",
        "tokens_out",
        "cost_usd",
        "steps",
        "requests",
        "refused_commands",
    ):
        if getattr(job, attr, None) is not None:
            return True
    return False


templates.env.globals["_has_readouts"] = _has_readouts

# A page's poller (base.html): asks every 10 s whether the dashboard's code is still ``version``.
VERSION_POLL = (
    '<span hx-get="/version?seen={version}" hx-trigger="every 10s" hx-swap="outerHTML"></span>'
)


def code_version() -> str:
    """A short hash of the dashboard's files and when they changed: a new one means a new
    version (the server reloads its Python itself; templates and static files are read fresh)."""
    digest = hashlib.sha256()
    for path in sorted(HERE.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            digest.update(f"{path.relative_to(HERE)}:{path.stat().st_mtime_ns}\n".encode())
    return digest.hexdigest()[:12]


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
