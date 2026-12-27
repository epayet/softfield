"""A project being set up (F122 D6, bug-67): its stations and the strip the top of its pages
shows. The Projects pages are in ``projects_page.py``."""

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from factory_dashboard import planning
from runner import dispatch, metrics, planner
from runner.setup import setup_thread

# A setting-up project's line (F122 D6, .softfield/cards/f122-mockup/projects-new.html)
STATIONS = ("Asked", "Set up by the lead", "ADR 00 for you", "In the factory")


def _setup_job(conn: sqlite3.Connection, name: str) -> bool:
    """Whether the project has a `setup` job waiting or running (`metrics.open_jobs`)."""
    project_id = metrics.find_project(conn, name)
    if project_id is None:
        return False
    return any(job["kind"] == dispatch.SETUP for job in metrics.open_jobs(conn, project_id))


@dataclass(frozen=True)
class SetupStrip:
    """bug-67: the setup's line at the top of a setting-up project's pages, as on its plate."""

    here: int  # the lit station, by its index in STATIONS
    next: str  # what happens next, in a line
    card: str  # the first card's thread, where the setup answers
    stations: tuple[str, ...] = STATIONS


_SETUP_NEXT = (
    "The lead's setup is next in line. Its answer comes on {card}.",
    "The lead is setting it up. Its answer comes on {card}: wait for it there.",
    "Next: read ADR 00 on {card} and approve it. Then the lead plans {card} for your yes,"
    " and the project is in the factory.",
)


def setup_strip(conn: sqlite3.Connection, project: str, now: datetime) -> SetupStrip | None:
    """The strip while ``project`` is being set up from the Projects page (ADR 48); None after.
    The station lit is the plate's (F122 D6): the lead's job while it waits or runs, then ADR 00
    on the desk."""
    state = metrics.project_state(conn, project)
    card = None if state is None else setup_thread(*state)
    if card is None:
        return None
    lead = _setup_job(conn, project)
    here = 1 if lead else (2 if planning.waiting_for_you(planning.desk(conn, project, now)) else 0)
    return SetupStrip(here, _SETUP_NEXT[here].format(card=planner.thread_name(card)), card)
