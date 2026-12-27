"""The factory dashboard's service (ADR 13 item 2, f1 D1): a FastAPI app over the metrics
database, served at 127.0.0.1 by ``softfield dashboard`` (or at ``--host``, a LAN address).

- It restarts itself when its code changes, and each page polls ``/version`` to offer a refresh.
- What every page needs of the web (``Db``, ``Project``, ``Now``, ``templates``) is in
  ``web.py``.
- A page is a module with an ``APIRouter``, included in ``create_app``; it renders a template
  extending ``templates/base.html`` with ``render`` (``bar.py``). ``overview_page.py`` is the
  worked example.
"""

import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from factory_dashboard import (
    agents,
    bench,
    board_page,
    card,
    history,
    jobs,
    line_page,
    memory,
    milestones,
    overview_page,
    planning_page,
    projects_page,
    proposal,
    queue,
    reports_page,
    requests,
    runs,
    stacks_routes,
    thread,
    tickets,
    web,
)

HOST, PORT = "127.0.0.1", 8765


def create_app(db: Path, project: str, host: str = HOST) -> FastAPI:
    """The dashboard over the database at ``db``, showing ``project`` unless asked otherwise,
    answering to loopback names and to ``host``, the address it listens on."""
    app = FastAPI(title="softfield", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.db, app.state.project = db, project
    # Only loopback names and the address it listens on: a page elsewhere that rebinds its own
    # name to one of them is refused.
    hosts = list(dict.fromkeys([HOST, "localhost", host]))
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    app.mount("/static", StaticFiles(directory=web.HERE / "static"), name="static")
    app.include_router(overview_page.router)
    app.include_router(milestones.router)
    app.include_router(card.router)
    app.include_router(line_page.router)
    app.include_router(tickets.router)
    app.include_router(jobs.router)
    app.include_router(reports_page.router)
    app.include_router(projects_page.router)
    app.include_router(stacks_routes.router)
    app.include_router(runs.router)
    app.include_router(agents.router)
    app.include_router(bench.router)
    app.include_router(requests.router)
    app.include_router(planning_page.router)
    app.include_router(thread.router)
    app.include_router(proposal.router)
    app.include_router(board_page.router)
    app.include_router(queue.router)
    app.include_router(history.router)
    app.include_router(memory.router)

    @app.get("/version", response_class=HTMLResponse)
    def version(seen: str = "") -> str:
        """The page's poller: itself again while ``seen`` is current, else the tag to reload."""
        if seen == web.code_version():
            return web.VERSION_POLL.format(version=seen)
        return NEW_VERSION

    return app


# What replaces a page's poller (``web.VERSION_POLL``) then (f38): a tag hung on the top bar's
# hazard stripe, out of the flow so nothing on the page moves; ``href=""`` reloads the page it
# is on.
NEW_VERSION = (
    '<a class="version-tag" href="" role="status"'
    ' title="A new version of the dashboard is ready: tap to load it">'
    '<span class="arrow" aria-hidden="true">↻</span>New version</a>'
)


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
        reload_dirs=[str(web.HERE), str(web.HERE.parent / "runner")],
        host=host,
        port=port,
        log_level="warning",
    )
