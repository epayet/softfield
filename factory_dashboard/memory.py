"""The Memory page (F180 D5, D7; ADR 59 item 5): every memory suggestion waiting for the owner,
then each file a job is told, in three parts named for whose they are. Your preferences and
Shipped with Softfield are the factory's; This project follows the picker. Each file reads
formatted or raw (D19); the owner edits their own and the project's rules in place (F401) or by
hand, and a suggestion's plate posts its verb or Drop as everywhere else. The README's pictures
that are files of the project are drawn, and served from /memory/picture (F335 D13)."""

import json
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, replace
from html import escape as escape_text
from html import unescape
from pathlib import Path
from urllib.parse import quote, unquote

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from markupsafe import Markup, escape

from factory_dashboard import queries
from factory_dashboard.bar import render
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
    except OSError, UnicodeDecodeError:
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
# a code span, kept as typed, or an image: Markdown's words and address, or an <img> tag
_IMAGE = re.compile(
    r"(`[^`]+`)|!\[([^\]]*)\]\(((?:[^()]|\([^()]*\))*)\)"
    r"""|<img\s(?:[^>"']|"[^"]*"|'[^']*')*>"""
)
# an <img> tag's attributes, each value quoted either way or bare
_ATTRIBUTE = re.compile(r"""\s([^\s"'=<>/]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+)))?""")
# stands for one image, as typed, while ``inline_html`` and ``_to_html`` escape the text around it
_MARK, _END_MARK = "\x01", "\x02"
_MARKED = re.compile(f"{_MARK}([0-9a-f]+){_END_MARK}")
# the pictures drawn (F335 D13): no svg, which can run a script
_KINDS = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}
# another site (a scheme or //), or a backslash
_ELSEWHERE = re.compile(r"[a-zA-Z][\w+.-]*:|//|.*\\")
# a picture's name in the project → the address it is drawn from, or None to show its words
Address = Callable[[str], str | None]


def _mark_images(text: str) -> str:
    """``text`` with each image outside a code span marked."""
    return _IMAGE.sub(
        lambda found: found[1] or f"{_MARK}{found[0].encode().hex()}{_END_MARK}", text
    )


def _image(typed: str) -> tuple[str | None, str]:
    """An image's words (None for an <img> with no alt) and its path."""
    found = _IMAGE.fullmatch(typed)
    if found is not None and found[3] is not None:  # Markdown: path or <path>, then a title
        address = found[3].strip()
        if address.startswith("<") and ">" in address:
            return found[2], address[1 : address.index(">")]
        return found[2], address.split(maxsplit=1)[0] if address else ""
    values = {
        one[1].lower(): unescape(one[2] or one[3] or one[4] or "")
        for one in _ATTRIBUTE.finditer(typed[4:])
    }
    return values.get("alt"), values.get("src", "")


def _picture_name(path: str) -> str | None:
    """``path`` as a picture's name inside the project (``./a`` and ``/a`` are ``a``); None for
    another site, another kind of file or a path with ``..``."""
    name = unquote(path)
    if _ELSEWHERE.match(name) or "\0" in name:
        return None
    steps = [step for step in name.split("/") if step not in ("", ".")]
    if not steps or ".." in steps or Path(steps[-1]).suffix.lower() not in _KINDS:
        return None
    return "/".join(steps)


def _picture_file(repo: Path, name: str) -> Path | None:
    """The file ``name`` (from ``_picture_name``) of ``repo``, reached through no link."""
    path = repo
    for step in name.split("/"):
        path = path / step
        if path.is_symlink():
            return None
    return path if path.is_file() else None


def _draw_images(html: str, address: Address | None) -> Markup:
    """Escaped ``html`` with each mark of ``_mark_images`` drawn: the picture when ``address``
    has one for it, else its words in italics."""

    def one(mark: re.Match[str]) -> str:
        typed = bytes.fromhex(mark[1]).decode()
        words, path = _image(typed)
        before = mark.string[: mark.start()]
        if before.rfind("<") > before.rfind(">"):  # inside a tag, a link's address: no tag there
            return str(escape(words or ""))
        name = _picture_name(path)
        url = address(name) if address and name else None
        if url is None:
            if words is None:  # an <img> with no alt stays as typed
                return escape_text(typed, quote=False)
            return f"<em>{escape_text(words, quote=False)}</em>"
        image = Markup('<img src="{}" alt="{}">').format(url, words or "")
        if before.count("<a ") > before.count("</a>"):  # a linked picture keeps its own link
            return str(image)
        link = Markup('<a class="pic" href="{}" target="_blank" rel="noopener">{}</a>')
        return str(link.format(url, image))

    return Markup(_MARKED.sub(one, str(html)))  # noqa: S704 (escaped)


def _inline(text: str) -> Markup:
    return inline_html(_mark_images(text))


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
            out.append(Markup(_to_html(_mark_images("\n".join(items)))))  # noqa: S704
            items.clear()
        if quote:
            inner = Markup(_to_html(_mark_images("\n".join(quote))))  # noqa: S704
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


def formatted_html(
    conn: sqlite3.Connection, text: str, project: str | None, address: Address | None = None
) -> Markup:
    """D19: ``text`` formatted: ``#`` to ``####`` headings, ``> `` quotes, code blocks,
    tables, paragraphs and lists, all of it escaped. The ``## Remembered`` section keeps the
    memory colour and its source links, as in Raw. An image is its words in italics, unless
    ``address`` has a picture for it."""
    lines = text.replace(_MARK, "").replace(_END_MARK, "").split("\n")
    code = _fenced(lines)
    at = next(
        (n for n, row in enumerate(lines) if row.rstrip() == memory.HEADING and n not in code),
        None,
    )
    if at is None:
        return _draw_images(_blocks(lines), address)
    after = range(at + 1, len(lines))
    end = next((n for n in after if lines[n].startswith("## ") and n not in code), len(lines))
    drawn = (
        _blocks(lines[:at])
        + _remembered_blocks(conn, lines[at:end], project)
        + _blocks(lines[end:])
    )
    return _draw_images(drawn, address)


def _formatted_file(
    conn: sqlite3.Connection, file: memory.MemoryFile, project: str, repo: Path | None
) -> Markup:
    """``file`` formatted; only the project's README.md has its pictures drawn (D13)."""
    address: Address | None = None
    if repo is not None and file.part == memory.PROJECT and file.name == memory.README:

        def address(name: str) -> str | None:
            if _picture_file(repo, name) is None:
                return None
            return f"/memory/picture?project={quote(project)}&file={quote(name)}"

    return formatted_html(conn, file.text, _own_project(file, project), address)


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
            "formatted_html": lambda f: _formatted_file(conn, f, project, repo),
        },
    )


@router.get("/memory/picture")
def memory_picture(conn: Db, project: Project, file: str = "") -> Response:
    """A picture the project's README.md names (F335 D13). The dashboard has no password: any
    other file is 404, by the very rule that draws the page."""
    repo = _repo(conn, project)
    people = readme(repo)
    named: list[str] = []
    if people is not None:
        formatted_html(conn, people.text, None, lambda name: named.append(name))
    path = _picture_file(repo, file) if repo is not None and file in named else None
    if path is None:
        raise HTTPException(404, "no such picture")
    headers = {"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"}
    return Response(path.read_bytes(), media_type=_KINDS[path.suffix.lower()], headers=headers)
