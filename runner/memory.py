"""The factory's memory (F180 D1 to D7, ADR 59 items 1 to 5): the suggestion lines Claude
writes, the file each scope writes, a kept line applied to a file's text, a suggestion's state
from its ``remember`` requests, the suggestions still waiting, and the files a job is told.

The runner applies a kept line (``requests``); the dashboard reads the lines and their states.
Free of the dashboard, which imports it.
"""

import hashlib
import json
import re
import sqlite3
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any

from runner import config, metrics

REMEMBER = "remember"  # the request's kind: subject the suggestion's id (D3)
SAVE_MEMORY = "save_memory"  # a file saved whole: subject its key (``editable``, F401 D2)
SAVED = "saved in "  # how a worked save's result opens
VERBS = ("remember", "forget", "change")
YOU, ENGINEERING = "you", "engineering"
KNOWN, KNOWN_RANGE = "known-range", "known-range.md"  # the owner's own too, but no scope's
# The owner's own files (ADR 59 item 1), on this machine; the package ships a default of each
OWN_FILES = {YOU: "owner.md", ENGINEERING: "engineering.md"}
AUTHOR_DIR = Path("runner") / "instructions" / "author"
PROJECT_FILE = Path(".softfield") / "project.md"
README = "README.md"  # a project's, at its root: its key is ``<project>/README.md`` (F424 D3)
HEADING = "## Remembered"
ARROW = "→"
# A suggestion's states (D4); a refused one is REFUSED and the result's words
WAITING, ON_ITS_WAY, KEPT, DROPPED, REFUSED = (
    "waiting",
    "on its way",
    "kept",
    "dropped",
    "refused: ",
)

_LINE_RE = re.compile(r"(Remember|Forget|Change) \(([\w.-]+)\):(.*)")
_REPORT_RE = re.compile(r"report-(\d{4}-\d{2}-\d{2})")
THREAD_SOURCE = re.compile(r"([a-z]+\d+|general)/m(\d+)")  # a planner reply: thread, message id


class Refused(ValueError):
    """Why a kept line can't be applied, in the words its request's result shows."""


@dataclass(frozen=True)
class Suggestion:
    """One quoted memory line (D1). ``text``: the rule a Remember adds or a Change's new line;
    ``old``: the start of the line a Forget or a Change acts on."""

    id: str
    verb: str
    scope: str
    text: str
    old: str
    source: str


def _parse(line: str) -> tuple[str, str, str, str] | None:
    """A line's (verb, scope, text, old), when it is one of the three forms."""
    stripped = line.strip()
    if not stripped.startswith(">"):
        return None
    found = _LINE_RE.fullmatch(stripped[1:].strip())
    if found is None:
        return None
    verb, scope, rest = found[1].lower(), found[2], found[3].strip()
    if verb == "change":
        old, arrow, new = rest.partition(ARROW)
        old, new = old.strip(), new.strip()
        return (verb, scope, new, old) if arrow and old and new else None
    if not rest:
        return None
    return (verb, scope, rest, "") if verb == "remember" else (verb, scope, "", rest)


def suggestions(text: str, source: str) -> list[Suggestion]:
    """Every suggestion line in ``text``, numbered ``<source>/r<n>`` in order. Any other quoted
    line (a plant idea) is none."""
    found: list[Suggestion] = []
    for line in text.splitlines():
        parsed = _parse(line)
        if parsed is not None:
            verb, scope, said, old = parsed
            found.append(Suggestion(f"{source}/r{len(found) + 1}", verb, scope, said, old, source))
    return found


def from_request(
    subject: str, verb: object, scope: object, text: object, old: object
) -> Suggestion:
    """The suggestion a ``remember`` request's subject and value name, checked as a line is."""
    source, slash, number = subject.rpartition("/r")
    if not (slash and source and number.isdigit()):
        raise Refused(f"a remember request names its suggestion, not {subject!r}")
    words = [str(part) if isinstance(part, str) else "" for part in (verb, scope, text, old)]
    verb, scope, text, old = (w.strip() for w in words)
    if verb not in VERBS or not re.fullmatch(r"[\w.-]+", scope):
        raise Refused(f"a remember request's verb is {', '.join(VERBS)} with a scope")
    if (verb != "forget" and not text) or (verb != "remember" and not old):
        raise Refused(f"a {verb} request needs its words")
    return Suggestion(subject, verb, scope, text, old, source)


def source_words(source: str) -> str:
    """Where a suggestion came from, as a kept line says it: "F290's review", "the backfill",
    "the report of 2026-11-23", "F180's thread", "the general thread"."""
    if source == "backfill":
        return "the backfill"
    if found := _REPORT_RE.fullmatch(source):
        return f"the report of {found[1]}"
    if found := THREAD_SOURCE.fullmatch(source):
        return "the general thread" if found[1] == "general" else f"{found[1].upper()}'s thread"
    return f"{source.upper()}'s review"


def is_own(scope: str) -> bool:
    """Whether the scope writes one of the owner's own files, not a project's."""
    return scope in OWN_FILES


def default(scope: str) -> Path:
    """The package's default for one of the owner's files: read, never written (ADR 59 item 1)."""
    return config.HOME / AUTHOR_DIR / OWN_FILES[scope]


def target(scope: str, conn: sqlite3.Connection) -> Path:
    """The file a scope writes (D2): the owner's own owner.md or engineering.md on this machine,
    or a registered project's .softfield/project.md."""
    if is_own(scope):
        return config.author_override(OWN_FILES[scope])
    return _registered(scope, conn) / PROJECT_FILE


def _registered(project: str, conn: sqlite3.Connection) -> Path:
    """A registered project's folder; ``Refused`` for an unknown or a forgotten one."""
    found = metrics.project_state(conn, project)
    if found is None or not found[0] or found[1] == metrics.FORGOTTEN:
        raise Refused(f"no project named {project} is registered")
    return Path(found[0])


def project_folder(path: Path) -> Path:
    """The project's folder, from its README's path or its project.md's."""
    return path.parent if path.name == README else path.parents[1]


def _own_file(key: str) -> str | None:
    """The owner's own file a key names: a scope's, or known-range.md, which no scope writes."""
    return KNOWN_RANGE if key == KNOWN else OWN_FILES.get(key)


def file_name(key: str) -> str:
    """The name of the file a ``save_memory`` request's key names."""
    return _own_file(key) or (README if key.endswith(f"/{README}") else PROJECT_FILE.name)


def editable(key: str, conn: sqlite3.Connection) -> tuple[Path, Path | None]:
    """The file the owner may change whole (F401 D1, F424 D1), and the package's default it
    starts from: one of their own, or a registered project's project.md or root README.md,
    which have none. Else ``Refused``."""
    own = _own_file(key)
    if own is not None:
        return config.author_override(own), config.HOME / AUTHOR_DIR / own
    if key.endswith(f"/{README}"):
        return _registered(key.removesuffix(f"/{README}"), conn) / README, None
    return target(key, conn), None


def fingerprint(text: str) -> str:
    """What tells whether a file changed since the page drew it (F401 D2): its text's sha256."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def held(conn: sqlite3.Connection, key: str) -> str | None:
    """Why a save of the key's file must wait (F401 D4): the oldest open request that writes it,
    a Remember, Forget or Change being kept, or a save; None with none. A Drop writes nothing,
    and no pick applies a forgotten project's requests."""
    rows = conn.execute(
        "SELECT r.kind, r.subject, r.value FROM owner_requests r"
        " JOIN projects p ON p.id = r.project_id"
        " WHERE r.done IS NULL AND r.kind IN (?, ?) AND p.paused IS NOT ? ORDER BY r.id",
        (REMEMBER, SAVE_MEMORY, metrics.FORGOTTEN),
    ).fetchall()
    for kind, subject, value in rows:
        if kind == SAVE_MEMORY:
            if subject == key:
                return "A save of this file is on its way"
            continue
        try:
            data = json.loads(value or "")
        except ValueError:
            continue
        if not isinstance(data, dict) or data.get("keep") is not True:
            continue
        verb, scope = (str(data.get(name) or "").strip() for name in ("verb", "scope"))
        if scope == key and verb in VERBS:
            return f"A {verb.capitalize()} for this file is on its way"
    return None


def bare(line: str) -> str:
    """A line's words: no indent, no bullet. A suggestion's own words may open with one too."""
    return line.strip().removeprefix("- ").strip()


def unmarked(text: str) -> str:
    """``text`` without its bold and code marks."""
    return text.replace("**", "").replace("`", "")


def _the_line(lines: list[str], old: str) -> int:
    """The index of the one line starting with ``old``, whitespace and a leading ``- `` aside.
    Only when no line does as written are bold and code marks taken out of both (F436 D2)."""
    start = bare(old)
    if not start:
        raise Refused("a forget or a change names the start of a line")
    found = [n for n, line in enumerate(lines) if bare(line).startswith(start)]
    plain = unmarked(start).strip()
    if not found and plain:
        found = [n for n, line in enumerate(lines) if unmarked(bare(line)).startswith(plain)]
    if not found:
        raise Refused(f'no line starts with "{start}"')
    if len(found) > 1:
        raise Refused(f'{len(found)} lines start with "{start}"')
    return found[0]


def _remembered(lines: list[str], line: str) -> list[str]:
    """``lines`` with ``line`` last under the heading, which is added at the end when missing."""
    if HEADING not in (row.rstrip() for row in lines):
        while lines and not lines[-1].strip():
            lines = lines[:-1]
        return [*lines, *([""] if lines else []), HEADING, "", line]
    at = next(n for n, row in enumerate(lines) if row.rstrip() == HEADING)
    end = next((n for n in range(at + 1, len(lines)) if lines[n].startswith("## ")), len(lines))
    while end > at + 1 and not lines[end - 1].strip():
        end -= 1
    added = ["", line] if end == at + 1 else [line]
    return [*lines[:end], *added, *lines[end:]]


def edit(text: str, suggestion: Suggestion, today: date) -> str:
    """``text`` with the suggestion kept (D3), or ``Refused``."""
    lines = text.splitlines()
    if suggestion.verb == "remember":
        said = f"- {suggestion.text} (owner, {today.isoformat()}, from "
        lines = _remembered(lines, said + f"{source_words(suggestion.source)})")
    else:
        n = _the_line(lines, suggestion.old)
        if suggestion.verb == "forget":
            lines = [*lines[:n], *lines[n + 1 :]]
        else:
            line = lines[n]
            indent = line[: len(line) - len(line.lstrip())]
            bullet = "- " if line.lstrip().startswith("- ") else ""
            lines[n] = indent + bullet + bare(suggestion.text)
    return "\n".join(lines) + "\n" if lines else ""


def _where(path: Path) -> str:
    try:
        return f"~/{path.relative_to(Path.home()).as_posix()}"
    except ValueError:
        return str(path)


def _text_now(path: Path, default: Path | None) -> str:
    """The file's text, or the ``default``'s (the package's copy, only read) when it isn't there."""
    if path.is_file():
        return path.read_text(encoding="utf-8")
    if default is not None and default.is_file():
        return default.read_text(encoding="utf-8")
    return ""


def current_line(conn: sqlite3.Connection, suggestion: Suggestion) -> str:
    """The whole line a Change or a Forget acts on as it is now, without its indent and bullet
    (F436 D1): the one ``edit`` would replace or remove. Else ``Refused``."""
    path = target(suggestion.scope, conn)
    fallback = default(suggestion.scope) if is_own(suggestion.scope) else None
    lines = _text_now(path, fallback).splitlines()
    return bare(lines[_the_line(lines, suggestion.old)])


def save(path: Path, text: str, base: str, default: Path | None = None) -> str:
    """``path`` written whole as ``text``, ending in one newline (F401 D3); its result's words:
    saved, or why not, with the file unchanged when its text now isn't the one ``base`` is the
    fingerprint of."""
    if fingerprint(_text_now(path, default)) != base:
        return f"not saved: {path.name} changed after you opened it"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")
    return f"{SAVED}{_where(path)}"


def apply(path: Path, suggestion: Suggestion, today: date, default: Path | None = None) -> str:
    """Keep the suggestion in ``path``; its result's words (D3): kept, or why not, with the file
    unchanged. A file not there yet starts from ``default`` (the package's copy, only read)."""
    try:
        changed = edit(_text_now(path, default), suggestion, today)
    except Refused as exc:
        return str(exc)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(changed, encoding="utf-8")
    return f"{KEPT} in {_where(path)}"


def commit_message(suggestion: Suggestion) -> str:
    return f"Memory: {suggestion.verb} {suggestion.id}"


def _latest(conn: sqlite3.Connection, suggestion: Suggestion) -> Any:
    """The value, done and result of a suggestion's latest ``remember`` request, or None."""
    return conn.execute(
        "SELECT value, done, result FROM owner_requests WHERE kind = ? AND subject = ?"
        " ORDER BY id DESC LIMIT 1",
        (REMEMBER, suggestion.id),
    ).fetchone()


def state(conn: sqlite3.Connection, suggestion: Suggestion) -> str:
    """A suggestion's state from its latest ``remember`` request (D4): waiting with none, on its
    way while it is open, else kept, dropped, or refused with the result's words."""
    row = _latest(conn, suggestion)
    if row is None:
        return WAITING
    if row[1] is None:
        return ON_ITS_WAY
    result = str(row[2] or "")
    if result == DROPPED or result.startswith(KEPT):
        return result.split(" ", 1)[0]
    return REFUSED + result


# --- what the owner dropped (F435 D1, D2) --------------------------------------------------------


@dataclass(frozen=True)
class Drop:
    """A suggestion the owner dropped, and why: ``""`` when they gave no reason."""

    suggestion: Suggestion
    why: str


def _drop(subject: str, value: object, done: object, result: object) -> Drop | None:
    """A suggestion's latest ``remember`` request read as a drop: ``keep`` false, and open or
    ``dropped``. None when it is none, or can't be read."""
    if done is not None and result != DROPPED:
        return None
    try:
        data = json.loads(str(value or ""))
        if not isinstance(data, dict) or data.get("keep") is not False:
            return None
        words = (data.get(name) for name in ("verb", "scope", "text", "old"))
        suggestion = from_request(subject, *words)
    except ValueError:  # bad JSON, or ``Refused``
        return None
    why = data.get("why")
    return Drop(suggestion, why.strip() if isinstance(why, str) else "")


def drops(conn: sqlite3.Connection, project: str | None = None, limit: int = 15) -> list[Drop]:
    """Up to ``limit`` dropped suggestions, those with a reason chosen before those without,
    newest first within each. With ``project``, only its lines and the owner's own two scopes'."""
    rows = conn.execute(
        "SELECT subject, value, done, result FROM owner_requests WHERE id IN"
        " (SELECT MAX(id) FROM owner_requests WHERE kind = ? GROUP BY subject) ORDER BY id DESC",
        (REMEMBER,),
    ).fetchall()
    found = [drop for row in rows if (drop := _drop(str(row[0] or ""), row[1], row[2], row[3]))]
    if project is not None:
        found = [d for d in found if d.suggestion.scope in (YOU, ENGINEERING, project)]
    return sorted(found, key=lambda d: not d.why)[:limit]  # stable: newest first still


def drop_reason(conn: sqlite3.Connection, suggestion: Suggestion) -> str | None:
    """Why the suggestion was dropped, maybe ``""``; None when its latest ``remember`` request
    isn't a drop."""
    row = _latest(conn, suggestion)
    found = None if row is None else _drop(suggestion.id, row[0], row[1], row[2])
    return None if found is None else found.why


# --- what waits for the owner (D5) ---------------------------------------------------------------

REPORTS_DIR = Path(".softfield") / "reports"
BACKFILL = Path(".softfield") / "memory" / "backfill.md"
SheetLines = Callable[[dict[str, Any], str], list[Suggestion]]


def _sheets(conn: sqlite3.Connection, sheet_lines: SheetLines) -> list[Suggestion]:
    found: list[Suggestion] = []
    rows = conn.execute("SELECT key, signoff FROM milestones WHERE signoff IS NOT NULL ORDER BY id")
    for key, signoff in rows.fetchall():
        try:
            sheet = json.loads(signoff)
        except json.JSONDecodeError:
            continue
        if isinstance(sheet, dict):
            found += sheet_lines(sheet, key)
    return found


def reply_suggestions(points: list[Any], source: str) -> dict[int, Suggestion]:
    """A lead reply's ``remember`` points' lines, by the point's place in ``points``, numbered
    ``<source>/r<n>`` in order: each point's ``action`` is its line (a ``> `` added when
    missing). The thread's plates and ``waiting`` both read this, so their ids agree."""
    found: dict[int, Suggestion] = {}
    for at, point in enumerate(points):
        if not (isinstance(point, dict) and point.get("outcome") == REMEMBER):
            continue
        action = str(point.get("action") or "").strip()
        parsed = suggestions(action if action.startswith(">") else f"> {action}", source)
        if len(parsed) == 1:
            found[at] = replace(parsed[0], id=f"{source}/r{len(found) + 1}")
    return found


def _replies(conn: sqlite3.Connection) -> list[Suggestion]:
    """A lead reply's ``remember`` points (``reply_suggestions``), sourced
    ``<thread>/m<message id>``."""
    found: list[Suggestion] = []
    rows = conn.execute(
        "SELECT m.id, m.points, t.card FROM planner_messages m"
        " JOIN planner_threads t ON t.id = m.thread_id"
        " WHERE m.author = 'lead' AND m.points IS NOT NULL ORDER BY m.id"
    )
    for message, points, card in rows.fetchall():
        try:
            listed = json.loads(points)
        except json.JSONDecodeError:
            continue
        if isinstance(listed, list):
            found += reply_suggestions(listed, f"{card}/m{message}").values()
    return found


def _files_of(factory_repo: Path) -> list[Suggestion]:
    """The weekly reports' lines (``report-<monday>``), then the backfill's."""
    found: list[Suggestion] = []
    for report in sorted((factory_repo / REPORTS_DIR).glob("*.md")):
        found += suggestions(report.read_text(encoding="utf-8"), f"report-{report.stem}")
    backfill = factory_repo / BACKFILL
    if backfill.is_file():
        found += suggestions(backfill.read_text(encoding="utf-8"), "backfill")
    return found


def waiting(
    conn: sqlite3.Connection, factory_repo: Path | None, sheet_lines: SheetLines
) -> list[Suggestion]:
    """Every suggestion not yet kept or dropped (D5): on its way and refused too, a refused one
    showing why on its plate until it is kept again or dropped. From the stored sign-off
    sheets (read by ``sheet_lines(sheet, milestone key)``), the lead replies' ``remember``
    points, then the factory's weekly reports and its backfill. One id once."""
    found = _sheets(conn, sheet_lines) + _replies(conn)
    if factory_repo is not None:
        found += _files_of(factory_repo)
    unique = {s.id: s for s in reversed(found)}  # the first of an id
    return [s for s in found if unique[s.id] is s and state(conn, s) not in (KEPT, DROPPED)]


# --- the files a job is told (D7, ADR 59 item 5) ------------------------------------------------

YOURS, SHIPPED, PROJECT = "yours", "shipped", "project"
INSTRUCTIONS = Path("runner") / "instructions"
# ADR 59 item 7: past its budget a file's word count shows in amber
BUDGETS = {"owner.md": 4_000, "engineering.md": 1_000, "project.md": 2_000}
# (file, what it is, who reads it), by part; runner/prompts.py's ``brief`` and
# ``developer_instructions`` read these same paths (tests/runner/test_memory.py checks it)
_YOURS = (
    (
        OWN_FILES[YOU],
        "Working with you: how you like the factory and the lead to work with you, dated",
        "every Claude job",
    ),
    (
        OWN_FILES[ENGINEERING],
        "Your engineering taste: how you like any software built, read by the developers too",
        "every Claude job and every developer, before a project's own rules",
    ),
    (KNOWN_RANGE, "What your local model can and can't do", "the lead, on escalations"),
)
_SHIPPED = (
    (
        "lead.md",
        "How the lead works: planning, tickets, escalations, reviews",
        "Claude jobs, its sections by role",
    ),
    ("rules.md", "The factory's rules for every developer", "every developer"),
    ("task-writing.md", "How tickets are written", "the lead, when it writes tickets"),
    ("developer.md", "Notes for developers, in any project", "every developer"),
)
_PROJECT = (
    (PROJECT_FILE, "The rules that hold here only", "every job in this project"),
    (
        Path(".softfield") / "developer.md",
        "Worked examples and notes for developers here",
        "every developer in this project",
    ),
    (
        Path("AGENTS.md"),
        "The repo's own code rules, for anyone working here",
        "every developer and terminal session here",
    ),
)


@dataclass(frozen=True)
class MemoryFile:
    """One file a job is told. ``path``: the file read (the author's default while the owner
    has none of their own); ``name``: where it is, as shown; ``mine``: for the owner's own
    files, whether theirs is there, else None."""

    path: Path
    part: str
    name: str
    what: str
    who: str
    mine: bool | None
    changed: date | None
    words: int
    text: str

    @property
    def budget(self) -> int | None:
        return BUDGETS.get(self.path.name) if self.part != SHIPPED else None

    @property
    def over(self) -> bool:
        return self.budget is not None and self.words > self.budget


def _changed(path: Path) -> date | None:
    """The file's last commit (``git log -1 --format=%cs``), else its own date."""
    try:
        done = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", path.name],
            cwd=path.parent,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if done.returncode == 0 and done.stdout.strip():
            return date.fromisoformat(done.stdout.strip())
        return datetime.fromtimestamp(path.stat().st_mtime).astimezone().date()
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _file(path: Path, part: str, name: str, what: str, who: str, mine: bool | None) -> MemoryFile:
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    changed = _changed(path) if path.is_file() else None
    return MemoryFile(path, part, name, what, who, mine, changed, len(text.split()), text)


def files(home: Path, repo: Path | None) -> list[MemoryFile]:
    """Every file a job is told (D7): the owner's own (theirs, else the author's default from
    ``home``), the ones shipped with Softfield in ``home``, and ``repo``'s own, those there."""
    found: list[MemoryFile] = []
    for name, what, who in _YOURS:
        mine = config.author_override(name)
        there = mine.is_file()
        path = mine if there else home / AUTHOR_DIR / name
        found.append(_file(path, YOURS, _where(mine), what, who, there))
    for name, what, who in _SHIPPED:
        shown = INSTRUCTIONS / name
        found.append(_file(home / shown, SHIPPED, shown.as_posix(), what, who, None))
    if repo is not None:
        for guide in config.stack_guides(home, repo):
            own = guide.parent == repo / config.PROJECT_STACKS
            part, folder = (
                (PROJECT, config.PROJECT_STACKS) if own else (SHIPPED, INSTRUCTIONS / "stacks")
            )
            where = " here" if own else ", in every project that names it"
            what = f"How to write and test {guide.stem} code{where}"
            who = "every developer and lead job in this project"
            found.append(_file(guide, part, (folder / guide.name).as_posix(), what, who, None))
        for shown, what, who in _PROJECT:
            if (repo / shown).is_file():
                found.append(_file(repo / shown, PROJECT, shown.as_posix(), what, who, None))
    return found


def scoped_files(conn: sqlite3.Connection, home: Path) -> list[tuple[str, MemoryFile]]:
    """Each file a suggestion can write, with its scope: your own two, then every registered
    project's project.md, a forgotten project's left out."""
    scopes = {name: scope for scope, name in OWN_FILES.items()}
    found = [(scopes[f.path.name], f) for f in files(home, None) if f.path.name in scopes]
    for project in metrics.projects_in_order(conn):
        if not project.repo:
            continue
        found += [
            (project.name, f)
            for f in files(home, Path(project.repo))
            if f.part == PROJECT and f.name == PROJECT_FILE.as_posix()
        ]
    return found
