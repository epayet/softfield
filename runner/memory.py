"""The factory's memory (F180 D1 to D4, ADR 59 items 1 to 3): the suggestion lines Claude
writes, the file each scope writes, a kept line applied to a file's text, and a suggestion's
state from its ``remember`` requests.

The runner applies a kept line (``requests``); the dashboard reads the lines and their states.
Free of the dashboard, which imports it.
"""

import re
import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from runner import config, metrics

REMEMBER = "remember"  # the request's kind: subject the suggestion's id (D3)
VERBS = ("remember", "forget", "change")
YOU, ENGINEERING = "you", "engineering"
# The owner's own files (ADR 59 item 1), on this machine; the package ships a default of each
OWN_FILES = {YOU: "owner.md", ENGINEERING: "engineering.md"}
AUTHOR_DIR = Path("runner") / "instructions" / "author"
PROJECT_FILE = Path(".softfield") / "project.md"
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
_THREAD_RE = re.compile(r"([a-z]+\d+)/m\d+")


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
    "the report of 2026-11-23", "F180's thread"."""
    if source == "backfill":
        return "the backfill"
    if found := _REPORT_RE.fullmatch(source):
        return f"the report of {found[1]}"
    if found := _THREAD_RE.fullmatch(source):
        return f"{found[1].upper()}'s thread"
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
    found = metrics.project_state(conn, scope)
    if found is None or not found[0] or found[1] == metrics.FORGOTTEN:
        raise Refused(f"no project named {scope} is registered")
    return Path(found[0]) / PROJECT_FILE


def _key(line: str) -> str:
    return line.strip().removeprefix("- ").strip()


def _the_line(lines: list[str], old: str) -> int:
    """The index of the one line starting with ``old``, whitespace and a leading ``- `` aside."""
    start = _key(old)
    if not start:
        raise Refused("a forget or a change names the start of a line")
    found = [n for n, line in enumerate(lines) if _key(line).startswith(start)]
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
            lines[n] = indent + bullet + _key(suggestion.text)
    return "\n".join(lines) + "\n" if lines else ""


def _where(path: Path) -> str:
    try:
        return f"~/{path.relative_to(Path.home()).as_posix()}"
    except ValueError:
        return str(path)


def apply(path: Path, suggestion: Suggestion, today: date, default: Path | None = None) -> str:
    """Keep the suggestion in ``path``; its result's words (D3): kept, or why not, with the file
    unchanged. A file not there yet starts from ``default`` (the package's copy, only read)."""
    if path.is_file():
        text = path.read_text(encoding="utf-8")
    elif default is not None and default.is_file():
        text = default.read_text(encoding="utf-8")
    else:
        text = ""
    try:
        changed = edit(text, suggestion, today)
    except Refused as exc:
        return str(exc)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(changed, encoding="utf-8")
    return f"{KEPT} in {_where(path)}"


def commit_message(suggestion: Suggestion) -> str:
    return f"Memory: {suggestion.verb} {suggestion.id}"


def state(conn: sqlite3.Connection, suggestion: Suggestion) -> str:
    """A suggestion's state from its latest ``remember`` request (D4): waiting with none, on its
    way while it is open, else kept, dropped, or refused with the result's words."""
    row = conn.execute(
        "SELECT done, result FROM owner_requests WHERE kind = ? AND subject = ?"
        " ORDER BY id DESC LIMIT 1",
        (REMEMBER, suggestion.id),
    ).fetchone()
    if row is None:
        return WAITING
    if row[0] is None:
        return ON_ITS_WAY
    result = str(row[1] or "")
    if result == DROPPED or result.startswith(KEPT):
        return result.split(" ", 1)[0]
    return REFUSED + result
