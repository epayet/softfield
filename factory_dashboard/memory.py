"""The Memory page (F180 D5, D7; ADR 59 item 5): every memory suggestion waiting for the owner,
then each file a job is told, in three parts named for whose they are. Your preferences and
Shipped with Softfield are the factory's; This project follows the picker. Read only: a
suggestion's plate posts its Keep or Drop as everywhere else."""

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from markupsafe import Markup, escape

from factory_dashboard.app import Db, Project, render
from factory_dashboard.milestones import _factory_project, memory_plate, sheet_memories
from runner import config, memory, metrics

router = APIRouter()

DEFAULT = (
    "The author's, shipped as a default: your first Keep, or your own file put in its place,"
    " makes it yours"
)
YOURS = "yours"


@dataclass(frozen=True)
class Part:
    """One of D7's three parts: its heading, the plate's tag and note, and its files."""

    key: str
    title: str
    scope: str
    src: str
    files: list[memory.MemoryFile]
    here: bool = False  # the tag lit: yours, or the picker's project


def _repo(conn: sqlite3.Connection, name: str) -> Path | None:
    found = metrics.project_state(conn, name)
    if found is None or not found[0]:
        return None
    repo = Path(found[0])
    return repo if repo.is_dir() else None


def parts(conn: sqlite3.Connection, project: str) -> list[Part]:
    """The three parts: the factory's two from this Softfield, This project from ``project``'s
    repo (none without one)."""
    found = memory.files(config.HOME, _repo(conn, project))
    of = {part: [f for f in found if f.part == part] for part in (memory.YOURS, memory.SHIPPED)}
    return [
        Part(
            "yours",
            "Your preferences",
            "this machine · yours",
            "every project",
            of[memory.YOURS],
            here=True,
        ),
        Part(
            "shipped",
            "Shipped with Softfield",
            "every owner",
            "the same for every owner; changed through Softfield's own cards",
            of[memory.SHIPPED],
        ),
        Part(
            "project",
            "This project",
            project,
            "changes with the picker",
            [f for f in found if f.part == memory.PROJECT],
            here=True,
        ),
    ]


def waiting_plates(conn: sqlite3.Connection, project: str) -> list[str]:
    """Every suggestion still waiting (``memory.waiting``), each drawn with the review's plate;
    the reports and the backfill are read from the factory's own repo."""
    factory = _factory_project(conn, "")
    repo = _repo(conn, factory) if factory else None
    return [
        memory_plate(s, memory.state(conn, s), factory or project)
        for s in memory.waiting(conn, repo, sheet_memories)
    ]


_FROM_REVIEW = re.compile(r"from ([a-z]+\d+)'s review(?=\)\s*$)", re.I)


def _card_href(conn: sqlite3.Connection, card: str, project: str) -> str | None:
    """The card page of ``card`` ("f290"), the page's project's first; None when no card has it."""
    row = conn.execute(
        "SELECT m.key, p.name FROM milestones m JOIN projects p ON p.id = m.project_id"
        " WHERE m.key = ? OR m.key LIKE ? ORDER BY p.name = ? DESC, m.id LIMIT 1",
        (card, f"{card}-%", project),
    ).fetchone()
    return f"/milestones/{quote(row[0])}?project={quote(row[1])}" if row else None


def _remembered_line(conn: sqlite3.Connection, line: str, project: str) -> Markup:
    found = _FROM_REVIEW.search(line)
    href = _card_href(conn, found[1].lower(), project) if found else None
    if not (found and href):
        return escape(line)
    link = Markup('<a href="{}">{}</a>').format(href, found[0])
    return escape(line[: found.start()]) + link + escape(line[found.end() :])


def text_html(conn: sqlite3.Connection, text: str, project: str) -> Markup:
    """``text`` escaped, its ``## Remembered`` section (to the next ``## `` heading) in a
    ``rem`` span, each "from F290's review" there a link to that card's page (D7)."""
    lines = text.split("\n")
    at = next((n for n, row in enumerate(lines) if row.rstrip() == memory.HEADING), None)
    if at is None:
        return escape(text)
    end = next((n for n in range(at + 1, len(lines)) if lines[n].startswith("## ")), len(lines))
    section = Markup("\n").join(_remembered_line(conn, row, project) for row in lines[at:end])
    rem = Markup('<span class="rem">{}</span>').format(section)
    return Markup("\n").join([*map(escape, lines[:at]), rem, *map(escape, lines[end:])])


def changed_words(file: memory.MemoryFile) -> str:
    day = file.changed
    return f"changed {day.day} {day:%b %Y}" if day else "never changed"


def words(file: memory.MemoryFile) -> str:
    budget = f" of {file.budget:,}" if file.budget else ""
    return f"{file.words:,} words{budget}"


def whose(file: memory.MemoryFile) -> str | None:
    if file.mine is None:
        return None
    return YOURS if file.mine else DEFAULT


@router.get("/memory", response_class=HTMLResponse)
def memory_page(request: Request, conn: Db, project: Project) -> HTMLResponse:
    return render(
        request,
        conn,
        project,
        "memory.html",
        {
            "active": "/memory",
            "picker_to": "/memory",
            "waiting": waiting_plates(conn, project),
            "parts": parts(conn, project),
            "changed_words": changed_words,
            "words": words,
            "whose": whose,
            "text_html": lambda f: text_html(conn, f.text, project),
        },
    )
