"""What the owner's requests do to the board: its order sent whole, a card first or last, the
old numbers' move to the list, and a card in or out of the fast lane."""

import json
import re
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

import yaml

from runner import card_docs, metrics, order, pick, planner, session
from runner.gitops import Git, GitError, with_trailers
from runner.state import State
from runner.tasks import (
    BUGS,
    LATER,
    TaskError,
    full_key,
    milestone_file,
    milestone_key,
    milestone_order,
    parse_task,
    short_key,
    split_frontmatter,
)
from runner.threads import _SWITCHED

_MAX_DIFF = 1000  # parse_task needs one; pre-flight doesn't read it
_BUILDING = "building"  # a card's state while its tickets run (f5 D4): a plan keeps it
_PLANNING = "planning"  # a card's state while its first plan is drafted

# --- the files a request commits -------------------------------------------------------------

_TICKET_ID_RE = re.compile(r"(?:[a-z]+\d+|bug)-\d+(?:-[a-z0-9]+)*")  # not a card's key
_MAX_ID = 120
_MOVABLE = ("ready", LATER)  # the folders whose tickets the owner reorders
_CARD_STATE_RE = re.compile(r"\*\*State:\*\*[ \t]*[^·*\n]*[^·*\n \t]")


def _commit_files(git: Git, texts: Mapping[Path, str], message: str) -> None:
    """Each path rewritten (or made) as its text, and they alone committed together, by the
    runner; as they were, or gone again, if the commit fails."""
    before = {path: path.read_text(encoding="utf-8") if path.exists() else None for path in texts}
    rels = [path.relative_to(git.repo).as_posix() for path in texts]
    for path, text in texts.items():
        path.write_text(text, encoding="utf-8")
    try:
        git.run("add", "--", *rels)
        message = with_trailers(message, agent="runner")
        git.run("commit", "-q", "--no-verify", "-m", message, "--", *rels)
    except GitError:
        git.run("reset", "-q", "--", *rels, check=False)
        for path, was in before.items():
            if was is None:
                path.unlink(missing_ok=True)
            else:
                path.write_text(was, encoding="utf-8")
        raise


def _commit_file(git: Git, path: Path, text: str, message: str) -> None:
    """``path`` rewritten as ``text`` and committed alone, by the runner; as it was if the
    commit fails."""
    _commit_files(git, {path: text}, message)


def _remove_file(git: Git, path: Path, message: str) -> str:
    """``path`` ``git rm``ed in a commit of its own, by the runner, and its name in the repo;
    back if the commit fails. git refuses to remove an edited file: the edit stays."""
    rel = path.relative_to(git.repo).as_posix()
    try:
        git.run("rm", "-q", "--", rel)
        message = with_trailers(message, agent="runner")
        git.run("commit", "-q", "--no-verify", "-m", message, "--", rel)
    except GitError:
        git.run("reset", "-q", "--", rel, check=False)
        if not path.is_file():
            git.run("checkout", "-q", "--", rel, check=False)
        raise
    return rel


# --- the numbers the list replaced (F222 D4, D8): read once by the move, then removed ----------

_OLD_CARD_NUMBER_RE = re.compile(r"\*\*Priority:\*\*[ \t]*(\d+)\b")
# A card header's number with the " · " that joins it to the field before it, or after it, or
# on a quoted line of its own: what the move removes, and nothing else
_CARD_NUMBER_FIELD_RES = (
    re.compile(r"[ \t]*·[ \t]*\*\*Priority:\*\*[ \t]*\d+\b"),
    re.compile(r"\*\*Priority:\*\*[ \t]*\d+\b[ \t]*·[ \t]*"),
    re.compile(r"^>[ \t]*\*\*Priority:\*\*[ \t]*\d+\b[ \t]*\n", re.MULTILINE),
)
_TICKET_NUMBER_LINE_RE = re.compile(r"priority:")
_OLD_CARD, _OLD_BUG = 100, 50  # the numbers a card or bug had when it said none (f5 D4, D5)


def _split_header(doc: str) -> tuple[str, str]:
    """A card's doc as its header (above its first ``## `` section) and the rest."""
    section = re.search(r"^## ", doc, re.MULTILINE)
    end = section.start() if section else len(doc)
    return doc[:end], doc[end:]


def _old_number(placed: _Placed) -> int:
    """The number a card's header or a bug's frontmatter said before the list (100 and 50 when
    none), for the move alone to keep today's order (F222 D4): nothing else reads it."""
    if placed.card is not None:
        said = _OLD_CARD_NUMBER_RE.search(_split_header(placed.text)[0])
        return int(said.group(1)) if said else _OLD_CARD
    try:
        value = split_frontmatter(placed.text)[0].get("priority")
    except ValueError, yaml.YAMLError:
        value = None
    return value if type(value) is int and value >= 0 else _OLD_BUG


def _card_unnumbered(path: Path, doc: str) -> str | None:
    """The card's doc without its header's ``**Priority:** N``, and nothing else changed (its
    card reads the same); None when it says none, or when it can't be taken out cleanly."""
    header, body = _split_header(doc)
    if _OLD_CARD_NUMBER_RE.search(header) is None:
        return None
    for field in _CARD_NUMBER_FIELD_RES:
        changed = field.sub("", header, count=1)
        if changed != header:
            break
    else:
        return None
    unchanged = card_docs.card(path.stem, changed + body) == card_docs.card(path.stem, doc)
    left = _OLD_CARD_NUMBER_RE.search(changed) is not None
    return changed + body if unchanged and not left else None


def _bug_unnumbered(text: str) -> str | None:
    """The bug ticket without its frontmatter's ``priority:`` line, and nothing else changed;
    None when it has none, or when it can't be taken out cleanly."""
    head, sep, body = text.removeprefix("---\n").partition("\n---\n")
    lines = head.split("\n")
    kept = [line for line in lines if not _TICKET_NUMBER_LINE_RE.match(line)]
    if len(kept) == len(lines) or not sep:
        return None
    changed = "---\n" + "\n".join(kept) + sep + body
    try:
        before, after = split_frontmatter(text), split_frontmatter(changed)
    except ValueError, yaml.YAMLError:
        return None
    meta = {key: value for key, value in before[0].items() if key != "priority"}
    return changed if after == (meta, before[1]) else None


def _unnumbered(placed: _Placed) -> str | None:
    """The card's doc or bug ticket without its number (F222 D8), or None (`_card_unnumbered`,
    `_bug_unnumbered`)."""
    if placed.card is not None:
        return _card_unnumbered(placed.path, placed.text)
    return _bug_unnumbered(placed.text)


# --- reorder: the board's whole order, sent once (F15 D3, D5, D10) ----------------------------

_REORDER_VALUE = "a reorder is a JSON list of card keys and bug ticket ids, first in line first"
_SHORT_KEY_RE = re.compile(r"[a-z]+\d+")

type _Tie = tuple[tuple[str, int], str]  # what orders one the list doesn't name: milestone, id


@dataclass(frozen=True)
class _Placed:
    """An open card or bug ticket on the board: its file, that file's text, and what orders it
    when the list doesn't name it."""

    path: Path
    text: str
    tie: _Tie
    card: card_docs.Card | None = None  # a bug ticket has none


def _board(repo: Path, state: State) -> dict[str, _Placed]:
    """What a reorder may place, by the key the board sends: each card not done by its short
    key, and each bug ticket in .softfield/tasks/ready/ or .softfield/tasks/later/ that isn't
    running by
    its id."""
    found: dict[str, _Placed] = {}
    for path in sorted((repo / ".softfield" / "cards").glob("*.md")):
        try:
            key = milestone_key(path.stem)
        except TaskError:  # a README
            continue
        if key == BUGS:
            continue
        text = path.read_text(encoding="utf-8")
        card = card_docs.card(path.stem, text)
        if card.state != "done":
            tie = (milestone_order(key), "")
            found.setdefault(short_key(key), _Placed(path, text, tie, card))
    running = (state.in_flight or {}).get("ticket")
    for folder in _MOVABLE:
        for path in sorted((repo / ".softfield" / "tasks" / folder).glob("bug-*.md")):
            try:
                task = parse_task(path, _MAX_DIFF)
            except ValueError, yaml.YAMLError, OSError:  # as ticket_problems: it won't read
                continue
            if task.milestone != BUGS or task.id == running:
                continue
            text = path.read_text(encoding="utf-8")
            tie = (milestone_order(BUGS), task.id)
            found.setdefault(task.id, _Placed(path, text, tie))
    return found


def _open_bug(repo: Path, key: str) -> bool:
    """Whether ``key`` is a bug ticket not done: the running one, or one blocked or escalated,
    keeps its line on the list though no reorder may place it."""
    if not (len(key) <= _MAX_ID and key.startswith("bug-") and _TICKET_ID_RE.fullmatch(key)):
        return False
    found = (repo / ".softfield" / "tasks").glob(f"*/{key}.md")
    return any(path.parent.name != "done" for path in found)


def _current(repo: Path, board: Mapping[str, _Placed]) -> list[str]:
    """The open cards and bugs in the order the pick takes them now: the queue's list without
    a line for one done or gone, then what it doesn't name by card number, then ticket id
    (ADR 45 item 2); with no list yet, by the numbers it replaced (`_old_number`), as the pick
    took them before it, for the move to keep that order."""
    listed = order.read_order(repo)
    if listed is None:
        return sorted(board, key=lambda key: (_old_number(board[key]), board[key].tie))
    kept = [key for key in listed if key in board or _open_bug(repo, key)]
    named = set(kept)
    return kept + sorted((key for key in board if key not in named), key=lambda k: board[k].tie)


def _last(repo: Path, state: State, key: str) -> list[str]:
    """The queue's list with ``key`` strictly last (F222 D2): every open card and bug in the order
    the pick takes them (`_current`, so one the list didn't name too), then ``key``. Read from
    the working tree, so a card and tickets just merged are in it."""
    board = _board(repo, state)
    return [*(k for k in _current(repo, board) if k != key), key]


def _first(repo: Path, state: State, key: str) -> list[str]:
    """The queue's list with ``key`` strictly first (F224), every other open card and bug in the
    order the pick takes them (`_current`). Read from the working tree, as ``_last`` is."""
    board = _board(repo, state)
    return [key, *(k for k in _current(repo, board) if k != key)]


def _goes_first(repo: Path, doc: Path, thread: str) -> bool | None:
    """F224 D4: whether the approved card goes first. With a ticket in ready and a card a lane may
    hold (ready or building), its header is marked ``**Fast lane:** yes`` (once, ``_card_marked``)
    and True; with none, False and nothing written; None when the header can't take the mark."""
    ready = repo / ".softfield" / "tasks" / "ready"
    text = doc.read_text(encoding="utf-8")
    found = card_docs.card(doc.stem, text)
    if found.state not in _RESERVE_CARD_STATES or not any(ready.glob(f"{thread}-*.md")):
        return False
    marked = _card_marked(text, True)
    if card_docs.card(doc.stem, marked) != replace(found, reserve=True):
        return None
    doc.write_text(marked, encoding="utf-8")
    return True


def _bug_in_later(repo: Path, wanted: str) -> bool:
    """Whether ``wanted`` names a bug ticket in .softfield/tasks/later/ (what Queue then moves
    first, ``ticket_moves.move_to_ready``)."""
    path = repo / ".softfield" / "tasks" / LATER / f"{wanted}.md"
    return wanted.startswith("bug-") and path.is_file()


def _queue_last(
    repo: Path, conn: sqlite3.Connection, project_id: int, state: State, ticket: str
) -> None:
    """The bug Queue just moved to ready/ put last on the list, in a commit of the list alone."""
    line = _last(repo, state, ticket)
    _commit_file(Git(repo), order.order_path(repo), order.order_text(line), QUEUED_LAST)
    metrics.set_board_order(conn, project_id, line)


QUEUED_LAST = "the queued bug goes last on the board"
MOVED = "the board's order, kept in .softfield/order.txt from now on (F222)"
UNNUMBERED = "the priority numbers leave the open cards and bugs: the board orders the work (F222)"


def move_to_list(repo: Path) -> list[str]:
    """F222 D4 and D8, as the runner's pick applies the owner's requests (just before
    `apply_requests`, so a reorder reads the list), on main only, in one commit: with no queue
    list and an open card or a number to remove, the list written in the order the pick took
    the work by those numbers (`_current`); and each open card's header ``**Priority:** N`` and
    each bug's ``priority:`` in .softfield/tasks/ready/ or .softfield/tasks/later/ removed,
    nothing else in those files. Nothing once there is a list and no number is left, so a
    second run commits nothing. The caller copies the list to ``board_order``."""
    path = order.order_path(repo)
    listed = path.exists() or path.is_symlink()
    git = Git(repo)
    if git.current_branch() != git.main:
        return []  # the next apply on main moves it
    board = _board(repo, State())  # the running bug ticket keeps its place too
    files = {
        placed.path: changed
        for placed in board.values()
        if (changed := _unnumbered(placed)) is not None
    }
    keys: list[str] = []
    if not listed and (files or any(placed.card is not None for placed in board.values())):
        keys = _current(repo, board)  # read before the numbers go
        files[path] = order.order_text(keys)
    if not files:
        return []
    message = MOVED if path in files else UNNUMBERED
    try:
        _commit_files(git, files, message)
    except GitError as exc:
        return [f"{message}: not yet, {exc}"]
    lines = [f"{MOVED}: {len(keys)} cards and bugs in line"] if path in files else []
    if numbered := len(files) - (path in files):
        lines.append(f"{UNNUMBERED}: {numbered} file{'' if numbered == 1 else 's'}")
    return lines


def _reorder(
    repo: Path, conn: sqlite3.Connection, project_id: int, state: State, value: object
) -> str:
    """The board's order, sent whole (F15 D3, D5): the queue's list (.softfield/order.txt,
    F222 D1) rewritten as the order sent, open keys only, in a commit of that file alone, and
    none when the order holds already. An open card or bug the order doesn't name comes after
    the ones it names, in the order it had. A key that is no open card or bug ticket (unknown,
    done, removed, running, general) is skipped and named. A card's tickets follow it: the
    list is the only order (ADR 45). Refused, main unchanged, for a value that isn't a JSON
    list of strings or holds a key twice."""
    try:
        keys = json.loads(value) if isinstance(value, str) else None
    except json.JSONDecodeError:
        keys = None
    if not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
        return _REORDER_VALUE
    seen: set[str] = set()
    for key in keys:
        if key in seen:
            return f"a reorder names each card once: {key[:_MAX_ID]} is there twice"
        seen.add(key)
    board = _board(repo, state)
    current = _current(repo, board)
    sent = [key for key in keys if key in board]
    placed = set(sent)
    written = sent + [key for key in current if key not in placed]
    listed = order.order_path(repo)
    text = order.order_text(written)
    was = listed.read_text(encoding="utf-8") if listed.is_file() else None
    if text != was and (written or was is not None):  # F222 D1: the list, whole
        _commit_file(Git(repo), listed, text, "the board's order")
    metrics.set_board_order(conn, project_id, written)
    before = {key: n for n, key in enumerate(current)}
    moved = sum(before.get(key) != n for n, key in enumerate(written) if key in board)
    result = f"reordered: {moved} card{'' if moved == 1 else 's'} changed place"
    skipped = [
        key.upper() if _SHORT_KEY_RE.fullmatch(key) else key[:_MAX_ID]
        for key in keys
        if key not in board
    ]
    return f"{result}, skipped {', '.join(skipped)}" if skipped else result


# --- reserve on a card: it may use Claude's reserve (ADR 34, F172 D1, D2, D4) ------------------

_RESERVE_CARD_STATES = ("ready", _BUILDING)  # a card whose tickets may still run
_CARD_AREA_RE = re.compile(r"\*\*Area:\*\*[ \t]*[^·*\n]*[^·*\n \t]")
# the field with the " · " before it, up to the next field or the line's end
_CARD_RESERVE_FIELD_RE = re.compile(
    r"(?:[ \t]*·[ \t]*)?\*\*(?:Fast lane|Reserve):\*\*[^·*\n]*?(?=[ \t]*(?:·|\n|$))"
)
_MARK = "**Fast lane:** yes"


def _card_subject(subject: object) -> str | None:
    """A card's short key as a request names it (``f142``), or None."""
    if isinstance(subject, str) and len(subject) <= _MAX_ID and _SHORT_KEY_RE.fullmatch(subject):
        return subject
    return None


def _card_marked(doc: str, on: bool) -> str:
    """A card's doc with its header's ``**Fast lane:** yes`` (F172 D1): written after its Area,
    else its State, else on a line of its own under the title; or removed with its `` · ``."""
    header, body = _split_header(doc)
    header = _CARD_RESERVE_FIELD_RE.sub("", header, count=1)
    if not on:
        return header + body
    for field in (_CARD_AREA_RE, _CARD_STATE_RE):
        if (found := field.search(header)) is not None:
            return f"{header[: found.end()]} · {_MARK}{header[found.end() :]}{body}"
    title, _, rest = doc.partition("\n")
    return f"{title}\n\n> {_MARK}\n{rest}"


def _free_parked(
    repo: Path, conn: sqlite3.Connection, project_id: int, state: State, now: datetime
) -> None:
    """F172 D4: the marked cards' tickets parked at either reserve, and those they wait for
    (``pick.reserve_cards``), go at the next pick; their Needs-you items are answered."""
    ready = []
    for path in sorted((repo / ".softfield" / "tasks" / "ready").glob("*.md")):
        try:
            ready.append(parse_task(path, _MAX_DIFF))
        except ValueError, yaml.YAMLError, OSError:  # as ticket_problems: it won't read
            continue
    held = (session.RESERVE_KIND, session.FIVE_HOUR_KIND)
    freed = {
        task_id
        for task_id in pick.reserve_cards(repo, ready)
        if (state.parked.get(task_id) or {}).get("kind") in held
    }
    for task_id in freed:
        state.parked[task_id][session.RETRY] = True
    for row in metrics.open_owner_items(conn, project_id):
        if row["kind"] in held and row["subject"] in freed:
            metrics.resolve_owner_item(conn, row["id"], now.isoformat())


def _card_reserve(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    subject: object,
    value: object,
) -> str:
    """The owner puts a ready or building card in the fast lane (it may use Claude's reserve),
    or takes it out (F172 D2): its header's ``**Fast lane:** yes`` written or removed in a commit of
    its own. Marked, its tickets parked at either reserve go (``_free_parked``). Already so,
    nothing is committed."""
    key = _card_subject(subject)
    if key is None:
        return f"a reserve request names week, five_hour or a card, not {subject!r}"
    if value not in _SWITCHED:
        return f"a card's reserve is turned on or off, not {value!r}"
    on = value == "on"
    name = planner.thread_name(key)
    doc = milestone_file(repo, "cards", full_key(repo, key))
    if not doc.is_file():
        return f"{name} has no card in .softfield/cards/: not marked"
    text = doc.read_text(encoding="utf-8")
    found = card_docs.card(doc.stem, text)
    if found.state not in _RESERVE_CARD_STATES:
        return f"{name} is {found.state}: only a planted card goes in the fast lane"
    said = f"{name} in the fast lane" if on else f"{name} out of the fast lane"
    if found.reserve == on:
        return f"{name} is {'' if on else 'not '}in the fast lane already"
    changed = _card_marked(text, on)
    if card_docs.card(doc.stem, changed) != replace(found, reserve=on):
        return f"{name}'s header can't take the fast lane's mark: not changed"
    _commit_file(Git(repo), doc, changed, said)
    if on:
        _free_parked(repo, conn, project_id, state, now)
    return said
