"""The Memory page (F180 D5, D7; ADR 59 item 5): every memory suggestion waiting for the owner,
then each file a job is told, in three parts named for whose they are. Your preferences and
Shipped with Softfield are the factory's; This project follows the picker. Each file reads
formatted or raw (D19); the owner edits their own and the project's rules in place (F401) or by
hand, and a suggestion's plate posts its verb or Drop as everywhere else."""

import json
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from markupsafe import Markup, escape

from factory_dashboard import queries
from factory_dashboard.app import render
from factory_dashboard.markup import inline_html
from factory_dashboard.plates import _LIST_LINE, _to_html, memory_plate, source_link
from factory_dashboard.sheet import sheet_memories
from factory_dashboard.web import Db, Project
from runner import config, memory, metrics, push
from runner.requests import owners_words, refused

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


@dataclass(frozen=True)
class Editing:
    """What Edit needs on a file the owner may change (F401 D1, D4, D5): the file's key, the
    ``save_memory`` request's ``vals``, the fingerprint of the text drawn, why a save must wait,
    the text of a save on its way, and a refused save's reason and text."""

    key: str
    vals: str
    base: str
    held: str | None
    saving: str | None = None
    why: str = ""
    refused: str | None = None


# the owner's own files' names → their keys
_OWN_KEYS = {memory.file_name(key): key for key in (memory.YOU, memory.ENGINEERING, memory.KNOWN)}


def editing(conn: sqlite3.Connection, file: memory.MemoryFile, project: str) -> Editing | None:
    """None for a file with no Edit: one shipped with Softfield, or a project's other than its
    project.md and README.md. The file's latest ``save_memory`` request says whether it is on
    its way or refused."""
    if file.part == memory.YOURS:
        key = _OWN_KEYS[file.path.name]
        to = queries._factory_project(conn, "") or project
    elif file.part == memory.PROJECT and file.name == memory.PROJECT_FILE.as_posix():
        key = to = project
    elif file.part == memory.PROJECT and file.name == memory.README:
        key, to = f"{project}/{memory.README}", project
    else:
        return None
    found = Editing(
        key=key,
        vals=json.dumps({"kind": memory.SAVE_MEMORY, "subject": key, "project": to}),
        base=memory.fingerprint(file.text),
        held=memory.held(conn, key),
    )
    row = conn.execute(
        "SELECT * FROM owner_requests WHERE kind = ? AND subject = ? ORDER BY id DESC LIMIT 1",
        (memory.SAVE_MEMORY, key),
    ).fetchone()
    words = owners_words(row) if row is not None else None
    if words is None:
        return found
    if row["done"] is None:
        return replace(found, saving=words.text)
    if refused(row):
        why = str(row["result"] or "").removeprefix("not saved: ")
        return replace(found, why=why, refused=words.text)
    return found


def readme(repo: Path | None) -> memory.MemoryFile | None:
    """The project's README.md, for people and told to no job (F424 D2), there or not; None
    without a folder, or when this machine can't read it."""
    if repo is None:
        return None
    path = repo / memory.README
    try:
        there = path.is_file()
        what = "What this project is and how to use it"
        if not there:
            what = "No README yet: press Edit to write one"
        who = "people who open the repo"
        return memory._file(path, memory.PROJECT, memory.README, what, who, None)
    except (OSError, UnicodeDecodeError):
        return None


def parts(conn: sqlite3.Connection, project: str) -> list[Part]:
    """The three parts: the factory's two from this Softfield, This project from ``project``'s
    repo (none without one), its README last."""
    repo = _repo(conn, project)
    found = memory.files(config.HOME, repo)
    people = readme(repo)
    if people is not None:
        found.append(people)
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
    factory = queries._factory_project(conn, "")
    repo = _repo(conn, factory) if factory else None
    return [
        memory_plate(s, memory.state(conn, s), factory or project, conn, link_source=True)
        for s in memory.waiting(conn, repo, sheet_memories)
    ]


# where a kept line says it came from: ", from <words>)" at its end
_FROM = re.compile(r"from ([^(),]+)(?=\)\s*$)")


def _linked(
    conn: sqlite3.Connection, line: str, project: str | None, draw: Callable[[str], Markup]
) -> Markup:
    """``line`` drawn by ``draw``, its closing "from …" through ``source_link``."""
    found = _FROM.search(line)
    if found is None:
        return draw(line)
    link = source_link(conn, found[1], project)
    return draw(line[: found.start()]) + link + draw(line[found.end() :])


def text_html(conn: sqlite3.Connection, text: str, project: str | None) -> Markup:
    """``text`` escaped, its ``## Remembered`` section (to the next ``## `` heading) in a
    ``rem`` span, each "from …" there a link to where the line came from (D7). ``project``:
    the file's own, None for a file that is no project's."""
    lines = text.split("\n")
    at = next((n for n, row in enumerate(lines) if row.rstrip() == memory.HEADING), None)
    if at is None:
        return escape(text)
    end = next((n for n in range(at + 1, len(lines)) if lines[n].startswith("## ")), len(lines))
    section = Markup("\n").join(_linked(conn, row, project, escape) for row in lines[at:end])
    rem = Markup('<span class="rem">{}</span>').format(section)
    return Markup("\n").join([*map(escape, lines[:at]), rem, *map(escape, lines[end:])])


_HEADING_LINE = re.compile(r"(#{1,4}) +(.*)")
_QUOTE_LINE = re.compile(r"> ?(.*)")
# ``#`` is the file's title; the page's plates already hold h2 and h3 (the mock-up's h4, h5)
_LEVEL = {1: "h4", 2: "h5", 3: "h6", 4: "h6"}


# a bullet typed as * or +, which many READMEs use; ``_LIST_LINE`` knows - only
_STAR_BULLET = re.compile(r"([ \t]*)[*+] (?=\S)")
# an opening fence: its indent and ticks, then a language at most
_FENCE = re.compile(r"([ \t]*)(`{3,})[^`]*")
# the row under a table's header: |---|:---:|
_TABLE_RULE = re.compile(r"\|(?:[ \t]*:?-+:?[ \t]*(?:\||$))+")
_CELL_END = re.compile(r"(?<!\\)\|")
# a code span, kept as typed, or an image and its words: Markdown's, or an <img> tag's alt
_IMAGE = re.compile(
    r"(`[^`]+`)|!\[([^\]]*)\]\((?:[^()]|\([^()]*\))*\)|<img\s(?:[^>]*\s)?alt=\"([^\"]*)\"[^>]*>"
)
# stand for <em> and </em> while ``inline_html`` and ``_to_html`` escape the text around them
_EM, _END_EM = "\x01", "\x02"


def _no_images(text: str) -> str:
    """``text`` with each image as its words, marked for italics."""
    return _IMAGE.sub(lambda found: found[1] or f"{_EM}{found[2] or found[3] or ''}{_END_EM}", text)


def _italics(html: str) -> Markup:
    """Escaped ``html`` with the marks of ``_no_images`` as tags."""
    plain = str(html)  # Markup's own replace would escape the tags
    return Markup(plain.replace(_EM, "<em>").replace(_END_EM, "</em>"))  # noqa: S704 (escaped)


def _inline(text: str) -> Markup:
    return _italics(inline_html(_no_images(text)))


def _fence_end(lines: list[str], at: int) -> int | None:
    """None unless ``lines[at]`` opens a fence; else the closing fence's index, or
    ``len(lines)`` for one never closed."""
    found = _FENCE.fullmatch(lines[at].rstrip())
    if found is None:
        return None
    for n in range(at + 1, len(lines)):
        row = lines[n].strip()
        if row.startswith(found[2]) and not row.strip("`"):
            return n
    return len(lines)


def _fenced(lines: list[str]) -> set[int]:
    """The index of every line that is a fence or inside one."""
    found: set[int] = set()
    at = 0
    while at < len(lines):
        end = _fence_end(lines, at)
        if end is not None:
            found.update(range(at, end + 1))
            at = end
        at += 1
    return found


def _code(lines: list[str], indent: str) -> Markup:
    """A fence's lines as typed, less the fence's own indent."""
    text = "\n".join(line.removeprefix(indent) for line in lines)
    # a browser drops a newline right after <pre>
    return Markup("<pre>{}{}</pre>").format("\n" if text.startswith("\n") else "", text)


def _row(line: str, cell: str) -> Markup:
    """A table's row, each cell in ``cell``: "<th>{}</th>" or "<td>{}</td>"."""
    row = line.strip().removeprefix("|")
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    drawn = [_inline(text.strip().replace("\\|", "|")) for text in _CELL_END.split(row)]
    frame = Markup(cell)  # noqa: S704 (one of the two above)
    return Markup("<tr>{}</tr>").format(Markup("").join(map(frame.format, drawn)))


def _table_end(lines: list[str], at: int) -> int | None:
    """None unless ``lines[at]`` is a header row with a rule under it; else the index of the
    first line after the table."""
    if not lines[at].strip().startswith("|") or at + 1 >= len(lines):
        return None
    if _TABLE_RULE.fullmatch(lines[at + 1].strip()) is None:
        return None
    end = at + 2
    while end < len(lines) and lines[end].strip().startswith("|"):
        end += 1
    return end


def _blocks(lines: list[str]) -> Markup:
    """Headings, quotes, code blocks, tables and paragraphs drawn here; each list, with its
    wrapped lines, through ``_to_html``."""
    out: list[Markup] = []
    paragraph: list[str] = []
    items: list[str] = []
    quote: list[str] = []

    def flush() -> None:
        if paragraph:
            out.append(Markup("<p>{}</p>").format(_inline(" ".join(paragraph))))
            paragraph.clear()
        if items:
            out.append(_italics(_to_html(_no_images("\n".join(items)))))
            items.clear()
        if quote:
            inner = _italics(_to_html(_no_images("\n".join(quote))))
            out.append(Markup("<blockquote>{}</blockquote>").format(inner))
            quote.clear()

    at = 0
    while at < len(lines):
        line = lines[at].rstrip()
        fence_end = _fence_end(lines, at)
        if fence_end is not None:
            flush()
            indent = line[: len(line) - len(line.lstrip())]
            out.append(_code(lines[at + 1 : fence_end], indent))
            at = fence_end + 1
            continue
        table_end = _table_end(lines, at)
        if table_end is not None:
            flush()
            head = _row(line, "<th>{}</th>")
            body = Markup("").join(_row(row, "<td>{}</td>") for row in lines[at + 2 : table_end])
            out.append(Markup("<table>{}{}</table>").format(head, body))
            at = table_end
            continue
        if star := _STAR_BULLET.match(line):
            line = f"{star[1]}- {line[star.end() :]}"
        heading = _HEADING_LINE.fullmatch(line)
        quoted = _QUOTE_LINE.fullmatch(line)
        if heading:
            flush()
            tag = Markup(_LEVEL[len(heading[1])])  # noqa: S704 (one of _LEVEL's tags)
            out.append(Markup("<{0}>{1}</{0}>").format(tag, _inline(heading[2])))
        elif quoted:
            if paragraph or items:
                flush()
            quote.append(quoted[1])
        elif not line:
            flush()
        elif _LIST_LINE.match(line) or (items and line[:1].isspace()):
            if paragraph or quote:
                flush()
            items.append(line)
        else:
            if items or quote:
                flush()
            paragraph.append(line.strip())
        at += 1
    flush()
    return Markup("").join(out)


def _remembered_blocks(conn: sqlite3.Connection, lines: list[str], project: str | None) -> Markup:
    """The ``## Remembered`` section in the memory colour: its heading, then each bullet an
    item with its bold and code drawn and its "from …" a link (as in Raw)."""
    items: list[Markup] = []
    for line in lines[1:]:
        if not line.strip():
            continue
        text = line.strip().removeprefix("- ")
        drawn = _linked(conn, text, project, _inline)
        items.append(Markup("<li>{}</li>").format(drawn))
    title = memory.HEADING.removeprefix("## ")
    return Markup('<h5 class="rem">{}</h5><ul class="rem">{}</ul>').format(
        title, Markup("").join(items)
    )


def formatted_html(conn: sqlite3.Connection, text: str, project: str | None) -> Markup:
    """D19: ``text`` formatted: ``#`` to ``####`` headings, ``> `` quotes, code blocks,
    tables, paragraphs and lists, all of it escaped. The ``## Remembered`` section keeps the
    memory colour and its source links, as in Raw."""
    lines = text.replace(_EM, "").replace(_END_EM, "").split("\n")
    code = _fenced(lines)
    at = next(
        (n for n, row in enumerate(lines) if row.rstrip() == memory.HEADING and n not in code),
        None,
    )
    if at is None:
        return _blocks(lines)
    after = range(at + 1, len(lines))
    end = next((n for n in after if lines[n].startswith("## ") and n not in code), len(lines))
    return (
        _blocks(lines[:at])
        + _remembered_blocks(conn, lines[at:end], project)
        + _blocks(lines[end:])
    )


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


def _own_project(file: memory.MemoryFile, project: str) -> str | None:
    """The project a file's lines link into: the picker's for its own files, else none."""
    return project if file.part == memory.PROJECT else None


@router.get("/memory", response_class=HTMLResponse)
def memory_page(request: Request, conn: Db, project: Project) -> HTMLResponse:
    repo = _repo(conn, project)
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
            "readme_name": memory.README,
            "on_github": repo is not None and push.remote_of(repo) is not None,
            "changed_words": changed_words,
            "words": words,
            "whose": whose,
            "editing": lambda f: editing(conn, f, project),
            "text_html": lambda f: text_html(conn, f.text, _own_project(f, project)),
            "formatted_html": lambda f: formatted_html(conn, f.text, _own_project(f, project)),
        },
    )
