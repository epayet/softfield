"""The desk's Coming side (f6-20, F14, F31 D9): what the owner sent that is on its way, a waiting
plant's edit and cancel, and Didn't go through, with the classes the desk's items are, and the
reply line (F84) that says where a waiting thread's reply stands. Also what the desk and a
thread's own readers share: a card's reading order, the threads that wait for the lead, and when
a card was reviewed. Imports no page module (F143 D4): ``planning.py`` and ``thread.py`` import
from here."""

import json
import sqlite3
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, NamedTuple

from factory_dashboard.overview import CANCELLING, Running, open_changes
from factory_dashboard.queries import ago
from runner import dispatch, memory, metrics
from runner.dispatch import SETUP
from runner.planner import (
    APPROVE_PLAN,
    MERGE,
    OPEN,
    PLANNER,
    WORKED,
    PlannerError,
    asks,
    builds,
    file_ids,
    file_size,
    lanes,
    plant_words,
    proposal_requests,
    proposal_state,
    thread_key,
    thread_name,
)
from runner.requests import (
    CANCELLED_BY_YOU,
    CHANGE,
    DISMISS,
    FIRST,
    NEW_PROJECT,
    PLAN_MESSAGE,
    PLANT,
    SAVE_MEMORY,
    SEND_BACK,
    WORDS,
    Words,
    owners_words,
    refused,
)
from runner.setup import setup_thread
from runner.tasks import short_key

# the queued jobs that answer the owner on a thread: a planner's, or a new project's setup
# (ADR 48 item 5), whose reply the pages wait for alike (bug-65)
REPLIES = (PLANNER, SETUP)

GENERAL = "general"
_TYPICAL = 20  # finished jobs of the running one's role and agent that make its typical length
_MINUTE = timedelta(minutes=1)
_LOOKING = "a ticket blocked on"  # the reason of a planner row that looks at a blocked ticket
_MAX_REQUEST_ID = 12

# F210 D8: a card's proposals read ADR, mock-up, plan or replan, merge, seed; anything else last
_READING = {"adr": 0, "mockup": 1, "plan": 2, "replan": 2, "merge": 3, "seed": 4}


@dataclass(frozen=True)
class Place:
    """Where a waiting thread's reply stands (F84 D1): being written (``place`` 0) or its place
    in the lead's line, with the words its desk box and the thread say."""

    place: int
    words: str
    done: timedelta | None  # about when its reply is written; None without a typical length
    elapsed: timedelta | None = None  # being written: for how long
    typical: timedelta | None = None  # being written: a reply's usual length


class Part(NamedTuple):
    """One of a card's open proposals in its desk box (F210 D1): its short name (``ADR 27``,
    ``mock-up``), whether it is on its way, its page and how many key points it has."""

    name: str
    on_its_way: bool
    link: str = ""
    points: int = 0


@dataclass(frozen=True)
class DeskItem:
    group: str
    title: str
    words: str
    link: str
    # the owner acted on it and the runner hasn't yet: it shows dashed, on its way, and no
    # longer counts as having asked for them (the owner, 2026-10-08)
    on_its_way: bool = field(default=False, kw_only=True)
    place: Place | None = field(default=None, kw_only=True)  # a waiting thread's (F84)
    # a card's open proposals in its box (F51 D1, F210 D1), in reading order (F210 D8)
    parts: tuple[Part, ...] = field(default=(), kw_only=True)
    # a blocked ticket's: the thread the lead was asked on, whose row it joins (f471-01)
    fix_card: str | None = field(default=None, kw_only=True)
    # F333: whether the thread is starred (True/False) or unknown (None for seeds)
    starred: bool | None = field(default=None, kw_only=True)
    # F333: the newest open star request's value ("on"/"off"), or None
    asked_star: str | None = field(default=None, kw_only=True)
    # F406: the since-the-review line on the desk row, or None
    since: str | None = field(default=None, kw_only=True)
    # f471-01: this card's blocked tickets
    blocked: tuple["DeskItem", ...] = field(default=(), kw_only=True)


@dataclass(frozen=True)
class RefusedItem(DeskItem):
    """The owner's words a request refused (F31 D9): in full, with the runner's reason, and
    where Try again puts them back. An edit that didn't go through is one too (f14-04): a
    plant's has no Try again (neither ``note`` nor ``again``), the idea being a card by then."""

    id: int
    text: str  # an idea's thoughts, or the message with its comments by point; an edit's words
    note: str  # what Try again puts back in the Plant box (F31 D7); "" for a message
    again: str  # the thread whose reply box takes a message back; "" for an idea


@dataclass(frozen=True)
class SentFile:
    """A file sent with the owner's words (F268 D4), as a thumbnail or a chip shows it."""

    id: int
    name: str
    picture: bool
    ending: str  # a chip's mark: the name's ending in capitals, or FILE, as files.js has it
    size: str


def _sent_files(conn: sqlite3.Connection, value: object) -> tuple[SentFile, ...]:
    """The files a plant's or a message's value names, as the lead's prompt reads them, in the
    order sent; never their bytes. A planted card's first message names its plant's."""
    ids = file_ids(value)
    marks = ", ".join("?" for _ in ids)
    rows = conn.execute(
        "SELECT id, name, mime, size FROM owner_files"  # noqa: S608 - only marks
        f" WHERE id IN ({marks}) ORDER BY id",
        ids,
    )
    found = []
    for r in rows:
        _, dot, ending = r["name"].rpartition(".")
        found.append(
            SentFile(
                r["id"],
                r["name"],
                r["mime"].startswith("image/"),
                ending.upper() if dot and 0 < len(ending) <= 5 else "FILE",
                file_size(r["size"]),
            )
        )
    return tuple(found)


@dataclass(frozen=True)
class WaitingPlant(DeskItem):
    """A plant the runner hasn't taken (F14): its row opens to edit or cancel it. A change on
    its way shows, its status polling; after an edit the row still opens (F359), after a
    cancel it doesn't."""

    id: int
    text: str  # what the editor's box holds: the note, or an older plant's thoughts
    titled: bool  # written as a title and thoughts, and edited as the two; else one note
    seed: bool  # a seed's words are the lead's: Cancel it only
    cancelled: bool = False
    late: bool = False  # the runner had already taken the plant when the change was asked
    change: int | None = None  # the open change's request
    way: str = ""  # "build", "build · fast lane" or "ask · fast lane" from the plant value
    files: tuple[SentFile, ...] = ()


def _plant_way(value: str | None) -> str:
    """The way a waiting plant shows in Coming, read from its request value as the runner reads
    it (``planner.builds``, ``lanes``, ``asks``); "" for plain Ask, Just plant or a value the
    runner can't read."""
    if builds(value):
        return "build · fast lane" if lanes(value) else "build"
    return "ask · fast lane" if lanes(value) and asks(value) else ""  # read: asks can't raise


@dataclass(frozen=True)
class DeskGroup:
    key: str
    name: str
    color: str  # a token from dashboard.css
    items: list[DeskItem]

    @property
    def starred_items(self) -> list[DeskItem]:
        return [i for i in self.items if i.starred is True]

    @property
    def rest_items(self) -> list[DeskItem]:
        return [i for i in self.items if i.starred is not True]


def _when(at: str) -> datetime:
    return datetime.fromisoformat(at)


def _card_titles(conn: sqlite3.Connection, project_id: int) -> dict[str, str]:
    """Each card's title by its short key (``f7``), the key of a thread."""
    rows = conn.execute(
        "SELECT key, title FROM milestones WHERE project_id = ? ORDER BY id", (project_id,)
    ).fetchall()
    return {short_key(r["key"]): r["title"] or r["key"] for r in rows}


def _thread_title(card: str, titles: dict[str, str]) -> str:
    return "General" if card == GENERAL else titles.get(card, card)


def _message_thread(row: sqlite3.Row) -> str:
    """The thread a refused ``plan_message`` or ``send_back`` was for; the general thread when
    its subject names none."""
    subject = str(row["subject"] or "")
    if row["kind"] == SEND_BACK:
        subject = subject.partition("/")[0]
    try:
        return thread_key(subject)
    except PlannerError:
        return GENERAL


def _plant_note(value: object, words: Words) -> str:
    """A refused plant's words, whole, for the one Plant box: the note's text, or an older
    plant's title and thoughts."""
    try:
        return plant_words(value, words.title, words.text)
    except PlannerError:
        return "\n\n".join(filter(None, [words.title, words.text]))


def _retried(conn: sqlite3.Connection, project_id: int) -> set[int]:
    """The requests a later one with the owner's words names as ``again`` (F48 D2): Try again
    sent their words anew, and that retry, pending or done, stands for them."""
    rows = conn.execute(
        "SELECT id, value FROM owner_requests WHERE project_id = ? AND kind IN (?, ?, ?)",
        (project_id, *WORDS),
    ).fetchall()
    found = set()
    for r in rows:
        try:
            data = json.loads(r["value"] or "")
        except json.JSONDecodeError:
            continue
        named = data.get("again") if isinstance(data, dict) else None
        if type(named) is int:
            named = str(named)
        if not (isinstance(named, str) and named.isascii() and named.isdigit()):
            continue
        if len(named) <= _MAX_REQUEST_ID and int(named) < r["id"]:
            found.add(int(named))
    return found


def _edited(conn: sqlite3.Connection, project_id: int, change: sqlite3.Row) -> sqlite3.Row | None:
    """The plant or message a ``change`` names, in its own project; None for anything else."""
    subject = str(change["subject"] or "")
    if not (subject.isascii() and subject.isdigit() and len(subject) <= _MAX_REQUEST_ID):
        return None
    row = metrics.find_request(conn, int(subject))
    if row is None or row["project_id"] != project_id:
        return None
    return row if row["kind"] in (PLANT, PLAN_MESSAGE) else None


def _edit_words(words: Words) -> str:
    """An edit's new words, whole: a plant's new title with its thoughts, or the text."""
    return "\n\n".join(filter(None, [words.title, words.text]))


def _failed_edit(
    conn: sqlite3.Connection, project_id: int, titles: dict[str, str], change: sqlite3.Row
) -> tuple[str, str]:
    """A refused edit's title on the desk, saying what was edited, and the thread whose reply
    box takes a message's back ("" for a plant's: planting its words again would make a
    second card)."""
    target = _edited(conn, project_id, change)
    if target is None:
        return "Your edit", ""
    if target["kind"] == PLANT:
        was = owners_words(target)
        return f"Your edit of {(was.title if was else '') or 'your idea'}", ""
    thread = _message_thread(target)
    return f"Your edit on {_thread_title(thread, titles)}", f"/planning/{thread}"


def _refused(conn: sqlite3.Connection, project_id: int, titles: dict[str, str]) -> list[DeskItem]:
    """The owner's words the runner refused (F31 D9), until they dismiss them: a dismiss on
    its way takes one off at once, and so does a retry (``_retried``). An edit of a waiting
    plant or message that didn't go through is among them (f14-04), never a cancel, and so is
    a project started from the Projects page that wasn't made (F122 review), and a memory file
    that wasn't saved (F401 D5)."""
    rows = conn.execute(
        "SELECT * FROM owner_requests WHERE project_id = ? AND done IS NOT NULL"
        " AND dismissed IS NULL AND kind IN (?, ?, ?, ?, ?, ?) ORDER BY id",
        (project_id, *WORDS, CHANGE, NEW_PROJECT, SAVE_MEMORY),
    ).fetchall()
    dismissing = {
        str(r["subject"])
        for r in conn.execute(
            "SELECT subject FROM owner_requests WHERE project_id = ? AND kind = ? AND done IS NULL",
            (project_id, DISMISS),
        ).fetchall()
    }
    retried = _retried(conn, project_id)
    # A file's later save stands for its earlier ones, on its way or done (F401 review)
    retried |= {
        r["id"]
        for r in conn.execute(
            "SELECT id FROM owner_requests r WHERE project_id = ? AND kind = ? AND EXISTS"
            " (SELECT 1 FROM owner_requests l WHERE l.project_id = r.project_id"
            " AND l.kind = r.kind AND l.subject = r.subject AND l.id > r.id)",
            (project_id, SAVE_MEMORY),
        ).fetchall()
    }
    items: list[DeskItem] = []
    for r in rows:
        words = owners_words(r)
        if words is None or not refused(r) or str(r["id"]) in dismissing or r["id"] in retried:
            continue
        text = words.text
        if r["kind"] == CHANGE:
            title, again = _failed_edit(conn, project_id, titles, r)
            text = _edit_words(words)
        elif r["kind"] == PLANT:
            title, again = words.title or "Your idea", ""
        elif r["kind"] == NEW_PROJECT:  # started again from the Projects page's form
            title, again = f"Your new project {words.title}".strip(), ""
        elif r["kind"] == SAVE_MEMORY:  # saved again from the Memory page's box
            title, again = f"Your edit of {memory.file_name(str(r['subject'] or ''))}", ""
        else:
            thread = _message_thread(r)
            title, again = f"Your message on {_thread_title(thread, titles)}", f"/planning/{thread}"
        reason = str(r["result"] or "")
        note = _plant_note(r["value"], words) if r["kind"] == PLANT else ""
        items.append(RefusedItem("refused", title, reason, "/planning", r["id"], text, note, again))
    return items


def _titled(value: object) -> bool:
    """Whether a plant was written as a title and thoughts (the older form); a one-box note
    (F31 D7), like a value that won't read, is edited as one text."""
    try:
        data = json.loads(value) if isinstance(value, str) else None
    except json.JSONDecodeError:
        return False
    return isinstance(data, dict) and "text" not in data


def _taken_plant(conn: sqlite3.Connection, project_id: int, subject: str) -> sqlite3.Row | None:
    """The plant an open change names, once the runner has finished it; None for anything
    else (a message's change is its thread's to show)."""
    if not (subject.isascii() and subject.isdigit() and len(subject) <= _MAX_REQUEST_ID):
        return None
    row = metrics.find_request(conn, int(subject))
    if row is None or row["project_id"] != project_id or row["kind"] != PLANT:
        return None
    return row if row["done"] is not None else None


def coming(conn: sqlite3.Connection, project: str, now: datetime) -> DeskGroup:
    """What is on its way: pending plants. A thread waiting for the lead's reply keeps its box
    in Your answers wanted (F74)."""
    project_id = metrics.find_project(conn, project)
    items: list[DeskItem] = []

    # Pending plant requests
    if project_id is not None:
        plant_rows = conn.execute(
            "SELECT * FROM owner_requests"
            " WHERE project_id = ? AND kind = 'plant' AND done IS NULL ORDER BY id",
            (project_id,),
        ).fetchall()
        changes = open_changes(conn, project_id)
        for r in plant_rows:
            words = owners_words(r)  # leniently: the dashboard stores any value
            plant = WaitingPlant(
                "coming",
                (words.title if words else "") or "Your idea",
                "planting at the runner's next pick",
                "",
                id=r["id"],
                text=words.text if words else "",
                titled=bool(words and words.title) and _titled(r["value"]),
                seed=bool(r["subject"]),
                way=_plant_way(r["value"]),
                files=_sent_files(conn, r["value"]),
            )
            change = changes.pop(str(r["id"]), None)
            if change is not None and change.cancel:
                plant = replace(plant, words=CANCELLING, cancelled=True)
            elif change is not None:
                plant = replace(
                    plant,
                    title=change.title or plant.title,
                    words=f"changed · {plant.words}",
                    text=change.text,
                )
            if change is not None:
                plant = replace(plant, change=change.id, on_its_way=True)
            items.append(plant)
        # A change made from a page drawn before the runner took its plant: its row stays,
        # for the runner's "too late" to show where the owner asked (F14 D2)
        for subject, change in changes.items():
            late = _taken_plant(conn, project_id, subject)
            if late is None:
                continue
            words = owners_words(late)
            items.append(
                WaitingPlant(
                    "coming",
                    (words.title if words else "") or "Your idea",
                    "your change came too late: the runner had taken it",
                    "",
                    id=late["id"],
                    text="",
                    titled=False,
                    seed=bool(late["subject"]),
                    late=True,
                    change=change.id,
                    on_its_way=True,
                    way=_plant_way(late["value"]),
                    files=_sent_files(conn, late["value"]),
                )
            )

    return DeskGroup("coming", "Coming seeds", "--hazard", items)


def _acted_on(
    conn: sqlite3.Connection,
    project_id: int,
    items: list[DeskItem],
    closing: Collection[str] = (),
) -> list[DeskItem]:
    """The owner's Archive, Sign off, Remove seed or Split back still waiting for the runner, or
    Try again and Set aside on a blocked ticket (F106 D3): the item shows on its way, dashed,
    saying what is coming (the owner, 2026-10-08: an archived thread still looked like it needed
    them)."""
    pending = conn.execute(
        "SELECT kind, subject, value FROM owner_requests WHERE project_id = ? AND done IS NULL"
        " AND kind IN ('archive', 'signoff', 'drop_seed', 'split', 'queue', 'set_aside')",
        (project_id,),
    ).fetchall()
    asked: dict[str, str] = {}
    tickets: dict[str, str] = {}  # by ticket id: a blocked ticket's item links to its page
    for r in pending:
        subject = str(r["subject"] or "")
        if r["kind"] == "archive" and r["value"] == "on":
            asked[subject] = "archiving at the runner's next pick"
        elif r["kind"] == "signoff":
            asked[short_key(subject) if subject else subject] = (
                "signing off at the runner's next pick"
            )
        elif r["kind"] == "drop_seed":
            asked[subject] = "removing at the runner's next pick"
        elif r["kind"] == "split":
            asked[subject] = "splitting back at the runner's next pick"
        elif r["kind"] == "queue":
            tickets[subject] = "Trying again at the runner's next pick"
        elif r["kind"] == "set_aside":
            value = str(r["value"] or "")
            if value == "round":
                asked[short_key(subject)] = "dropping at the runner's next pick"
            else:
                tickets[subject] = "Set aside at the runner's next pick"
    found = []
    for item in items:
        thread = item.link.removeprefix("/planning/").split("/")[0]
        if item.link.startswith("/tickets/"):
            words = tickets.get(item.link.removeprefix("/tickets/"))
        else:
            words = asked.get(thread) if "/proposals/" not in item.link else None
            if words is None and thread in closing and "/proposals/" not in item.link:
                words = "archiving at the runner's next pick"  # F75: the runner will archive it
        found.append(replace(item, words=words, on_its_way=True, since=None) if words else item)
    return found


# --- what the desk and a thread's readers share -------------------------------------------


def reading_order[T](
    items: Iterable[T], proposal_of: Callable[[T], Mapping[str, object]]
) -> list[T]:
    """``items`` in a card's reading order (F210 D8), by the kind of each one's proposal dict;
    items of the same kind keep their order."""
    return sorted(
        items, key=lambda item: _READING.get(str(proposal_of(item).get("kind")), len(_READING))
    )


def _asked(conn: sqlite3.Connection, project_id: int) -> list[str]:
    """The cards an open ``plan_message`` request names, the runner not yet having stored the
    message; a message the owner cancelled (F14) waits for no reply. Also the cards from open
    ``send_back`` requests (subject: ``<card>/<proposal id>``)."""
    cancelled = {s for s, change in open_changes(conn, project_id).items() if change.cancel}
    rows = conn.execute(
        "SELECT id, kind, subject FROM owner_requests"
        " WHERE project_id = ? AND kind IN ('plan_message', 'send_back') AND done IS NULL"
        " ORDER BY id",
        (project_id,),
    ).fetchall()
    return [
        str(r["subject"]).partition("/")[0] if r["kind"] == "send_back" else str(r["subject"])
        for r in rows
        if r["subject"] and str(r["id"]) not in cancelled
    ]


def _last_messages(conn: sqlite3.Connection, project_id: int) -> list[sqlite3.Row]:
    """Each thread's latest message, oldest first."""
    return conn.execute(
        "SELECT t.card, m.at, m.author, t.archived FROM planner_threads t"
        " JOIN planner_messages m ON m.id = ("
        "   SELECT max(id) FROM planner_messages WHERE thread_id = t.id)"
        " WHERE t.project_id = ? ORDER BY m.id",
        (project_id,),
    ).fetchall()


def _waiting_order(
    conn: sqlite3.Connection, project_id: int, last: list[sqlite3.Row]
) -> dict[str, None]:
    """The cards the lead owes a reply, in order: the owner's (or the runner's, ADR 29) message
    is the thread's latest and a planner job about it is open, or an open ``plan_message``
    request names the card. Cards with an open ``setup`` job are included too, whether or not
    the card has a thread or messages."""
    jobs = [
        (r["kind"], str(r["subject"] or "").split("#")[0])  # ``m1#1602``: an owner's message
        for r in metrics.open_jobs(conn, project_id)
        if r["kind"] in REPLIES
    ]
    planned = {card for _, card in jobs}
    return dict.fromkeys(
        [r["card"] for r in last if r["author"] in ("owner", "runner") and r["card"] in planned]
        + [card for kind, card in jobs if kind == SETUP]
        + _asked(conn, project_id)
    )


def _waiting_for_lead(conn: sqlite3.Connection, project_id: int) -> set[str]:
    """The thread cards whose owner's message waits for the lead (F74, F100)."""
    return set(_waiting_order(conn, project_id, _last_messages(conn, project_id)))


def reviewed_at(conn: sqlite3.Connection, project: str, key: str) -> str | None:
    """When the latest finished review job of the milestone ended, or None."""
    row = conn.execute(
        "SELECT max(j.ended) AS ended FROM jobs j"
        " JOIN milestones ms ON ms.id = j.milestone_id"
        " JOIN projects p ON p.id = ms.project_id"
        " WHERE p.name = ? AND ms.key = ? AND j.role = 'review'"
        " AND j.outcome != 'running' AND j.ended IS NOT NULL",
        (project, key),
    ).fetchone()
    return row["ended"] if row is not None and row["ended"] else None


# --- the tiles ----------------------------------------------------------------------------


def _typical(
    conn: sqlite3.Connection, project: str, role: str, agent: str | None = None
) -> timedelta | None:
    """How long the last finished jobs of a role and agent (any agent: None) took, on average."""
    rows = conn.execute(
        "SELECT j.started, j.ended FROM jobs j JOIN runs r ON r.id = j.run_id"
        " JOIN projects p ON p.id = r.project_id"
        " WHERE p.name = ? AND j.role = ? AND (? IS NULL OR j.agent = ?)"
        " AND j.outcome != 'running'"
        " AND j.started IS NOT NULL AND j.ended IS NOT NULL ORDER BY j.id DESC LIMIT ?",
        (project, role, agent, agent, _TYPICAL),
    ).fetchall()
    spans = [_when(r["ended"]) - _when(r["started"]) for r in rows]
    return sum(spans, timedelta()) / len(spans) if spans else None


def _what(job: Running) -> str:
    if job.ticket:
        return job.ticket
    card = job.job_card
    if card is not None:
        return f"{job.role} {card['key']}"
    return job.role


_FIVE_HOURS = timedelta(hours=5)


def _held(
    conn: sqlite3.Connection, project_id: int | None, now: datetime, thread: str | None = None
) -> str | None:
    """Why the lead's reply waits when its planner job is parked for a Claude limit (the
    owner, 2026-10-08: it said "at the factory's next pick" while the week was used up); None
    when it isn't. A wait past 5 hours can only be the weekly limit. ``thread``: that thread's
    job only."""
    if project_id is None:
        return None
    if thread is not None and (waits := _waits_for_setup(conn, project_id, thread)):
        return waits
    until = [
        _when(r["not_before"])
        for r in metrics.open_jobs(conn, project_id)
        if r["kind"] in REPLIES
        and r["not_before"]
        and _when(r["not_before"]) > now
        and (thread is None or str(r["subject"] or "").split("#")[0] == thread)
    ]
    if not until:
        return None
    first = min(until)
    which = "weekly" if first - now > _FIVE_HOURS else "5-hour"
    return f"waits for Claude's {which} limit, until {first.astimezone():%a %H:%M}"


def _being_set_up(conn: sqlite3.Connection, project_id: int) -> str | None:
    """The project's name while it is being set up from the Projects page (ADR 48), else None."""
    row = conn.execute("SELECT name, paused FROM projects WHERE id = ?", (project_id,)).fetchone()
    return str(row["name"]) if row is not None and row["paused"] == metrics.SETTING_UP else None


def _waits_for_setup(conn: sqlite3.Connection, project_id: int, thread: str) -> str | None:
    """Why a message on a card other than the first waits while its project is set up (bug-66):
    the runner gives it a planner only once ADR 00 is accepted and the project is in the
    factory."""
    row = conn.execute(
        "SELECT name, repo, paused FROM projects WHERE id = ?", (project_id,)
    ).fetchone()
    first = None if row is None else setup_thread(row["repo"], row["paused"])
    if first is None or thread == first:
        return None
    return f"waits until {row['name']} is set up: ADR 00 on {thread_name(first)} first"


def _next_reply(
    conn: sqlite3.Connection,
    project: str,
    jobs: list[Running],
    pending: bool,
    held: str | None = None,
    writing: str | None = None,
) -> str | None:
    """When the owner's pending message is answered: after the running job, planning going
    first (D1), or once Claude's limit resets (``held``); ``None`` with nothing pending.
    ``writing``: the thread whose reply the lead is writing (F84), for a thread not placed."""
    if not pending:
        return None
    if held is not None:
        return held
    if not jobs:
        return "at the factory's next pick"
    job = _ahead(jobs)
    what = _what_ahead(job, writing)
    typical = _typical(conn, project, job.role, job.agent)
    if typical is None:
        return f"after {what}"
    left = typical - job.elapsed
    if left < _MINUTE:
        return f"after {what}, any minute now"
    return f"after {what}, ~{ago(left)}"


def _ahead(jobs: list[Running]) -> Running:
    """The live job the lead's line waits for: a planner job first (D1), else the oldest."""
    return next((j for j in jobs if j.role in REPLIES), jobs[0])


def _reply_of(thread: str | None) -> str:
    return f"{thread.upper()}'s reply" if thread else "the lead's reply"


def _what_ahead(job: Running, thread: str | None) -> str:
    """What the job ahead is, for "after …": a planner reply names its thread, else the card
    the job works on (F62), else "the lead's reply"; any other job goes through ``_what``."""
    if job.role not in REPLIES:
        return _what(job)
    card = job.job_card
    return _reply_of(thread or (card["key"] if card else None))


def _ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _about(left: timedelta) -> str:
    return "any minute now" if left < _MINUTE else f"about {ago(left)}"


def _writing(places: Mapping[str, Place]) -> str | None:
    """The thread whose reply the lead is writing, if any."""
    return next((thread for thread, p in places.items() if p.place == 0), None)


@dataclass(frozen=True)
class RefusedPress:
    """A press on a proposal the runner refused (F448 D1): the button's name, the runner's
    reason, and when it was pressed."""

    name: str
    reason: str
    at: str


_PRESS_NAMES = {
    "accept_adr": "Accept ADR",
    PLANT: "Plant it",
    "reject": "Reject",
}


def _press_name(row: sqlite3.Row | Mapping[str, Any], proposal: Mapping[str, object]) -> str | None:
    """The press's name as its button says it (F448 D2); None when the request isn't one of
    the proposal's buttons: a send-back shows on the desk (F31 D9), and an approval the runner
    made itself (a held build's value) is the hold plate's, not this one's (F321 D5)."""
    kind = str(row["kind"])
    if kind == APPROVE_PLAN:
        value = str(row["value"] or "").strip()
        if value not in ("", FIRST):
            return None
        if str(proposal.get("kind")) == MERGE:
            return "Approve"
        return "Approve first" if value == FIRST else "Approve plan"
    if kind == SEND_BACK:
        return None
    return _PRESS_NAMES.get(kind)


def refused_press(
    proposal: Mapping[str, object],
    card: str,
    requests: Sequence[sqlite3.Row | Mapping[str, Any]],
) -> RefusedPress | None:
    """The proposal's latest press the runner refused (F448 D1): ``None`` unless the proposal
    is open again and its latest request is done, refused, carries no words of the owner's (the
    desk's "Didn't go through" says those, F31 D9), isn't a send-back, isn't a seed the owner
    cancelled, and is an approval the owner pressed: an ``approve_plan`` valued "first" at most,
    never the runner's own held build."""
    if proposal_state(proposal, card, requests) != OPEN:
        return None
    about = proposal_requests(proposal, card, requests)
    if not about:
        return None
    row = about[-1]
    result = str(row["result"] or "")
    if row["done"] is None or result.startswith(WORKED) or result == CANCELLED_BY_YOU:
        return None
    if owners_words(row) is not None:
        return None
    name = _press_name(row, proposal)
    if name is None:
        return None
    return RefusedPress(name, result, str(row["created"]))


def reply_line(
    conn: sqlite3.Connection, project: str, now: datetime, jobs: list[Running]
) -> dict[str, Place]:
    """F84 D1: each thread with an open planner row, by its short key: being written (its row's
    ``started_job`` is a live job, ``jobs``), or its place among the rows not started, in
    ``dispatch.plan``'s order, starred threads first (F333 D2). A row that waits (parked for a
    Claude limit) has no place, and nothing has one while no job runs: they read as before."""
    project_id = metrics.find_project(conn, project)
    if project_id is None or not jobs:
        return {}
    rows = [r for r in metrics.open_jobs(conn, project_id) if r["kind"] in REPLIES]
    if _being_set_up(conn, project_id) is not None:  # only its setup runs (bug-66)
        rows = [r for r in rows if r["kind"] == SETUP]
    live = {j.job: j for j in jobs}
    ahead = _ahead(jobs)
    what = _what_ahead(ahead, None)
    typical = _typical(conn, project, ahead.role, ahead.agent)
    left = None if typical is None else max(typical - ahead.elapsed, timedelta(0))
    found: dict[str, Place] = {}
    for r in rows:
        job = live.get(r["started_job"])
        if job is None:
            continue
        thread = str(r["subject"] or "").split("#")[0]
        looking = str(r["reason"] or "").startswith(_LOOKING)
        doing = "looking at the blocked ticket" if looking else "writing this reply"
        words = f"the lead is {doing} · {ago(job.elapsed)} in"
        mine = left if job is ahead else None
        if mine is not None:
            words += ", any minute now" if mine < _MINUTE else f", about {ago(mine)} left"
        found[thread] = Place(0, words, mine, job.elapsed, typical if job is ahead else None)
        if job is ahead:
            what = _reply_of(thread)
    # a reply after the one ahead takes a planner reply's usual length, on the lead's agent
    reply = _typical(conn, project, PLANNER, ahead.agent if ahead.role == PLANNER else None)
    queued = [dispatch.Queued.from_row(r) for r in rows if r["started_job"] not in live]
    writing = int(_writing(found) is not None)  # the reply being written is first in line
    n = 0
    starred = metrics.starred_threads(conn, project_id)  # F333 D2: the runner's order
    for line in dispatch.plan(queued, [], dispatch.Windows(), now, starred=starred):
        thread = line.pick.subject.split("#")[0]
        if line.waits is not None or thread in found:
            continue
        n += 1
        starts = left if n == 1 else None
        if left is not None and reply is not None:
            starts = left + (n - 1) * reply
        when = "" if starts is None else f" · {_about(starts)}"
        rank = n + writing
        words = f"next, after {what}{when}" if n == 1 else f"{_ordinal(rank)} in line{when}"
        done = None if starts is None or reply is None else starts + reply
        found[thread] = Place(rank, words, done)
    return found
