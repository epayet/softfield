"""A thread's page (f6-07): ``/planning/{thread}``, its messages and the lead's points, Send,
its proposals' standing, a finished card's review and Sign off, and the reserve lever. What it
shares with the desk and the other planning pages stays in ``planning``."""

import contextlib
import json
import re
import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import partial
from itertools import pairwise
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard.app import Db, Now, Project, render
from factory_dashboard.board import built_cards
from factory_dashboard.coming import (
    _MAX_REQUEST_ID,
    GENERAL,
    REPLIES,
    _card_titles,
    _edit_words,
    _edited,
    _held,
    _message_thread,
    _next_reply,
    _retried,
    _when,
    _writing,
    reply_line,
)
from factory_dashboard.line import live_line
from factory_dashboard.merges import (
    Names,
    _adr_titles,
    _gone_merge,
    _known_cards,
    _merge_links,
    _merged_on,
    _text_with_links,
)
from factory_dashboard.milestones import (
    _IDEA_SECTIONS,
    _factory_project,
    _to_html,
    asks_nothing,
    idea_plate,
    memory_plate,
    review_ideas,
    sheet_memories,
)
from factory_dashboard.overview import Change, open_changes, running_jobs
from factory_dashboard.planning import (
    _closing,
    _open_proposals,
    _repo,
    _waiting_for_lead,
    desk_trail,
    reading_order,
    reviewed_at,
)
from runner import memory, metrics
from runner.planner import (
    APPROVED,
    HELD,
    ON_ITS_WAY,
    OPEN,
    PLANNING,
    REJECTED,
    RUNNER,
    SENT_BACK,
    WORKED,
    PlannerError,
    message,
    proposal_requests,
    proposal_state,
)
from runner.requests import BUILT, CHANGE, PLANT, owners_words, refused
from runner.tasks import full_key, milestone_file, short_key

router = APIRouter()

REVISING = "being revised"  # F100: an open proposal while the owner's message waits for the lead
SENT_BACK_WORDS = "I sent back your proposal “"  # how ``planner.sent_back`` starts (F308 D1)
IN_SHORT_MAX = 400  # F207 D4: a lead's text with points up to this long opens in the plate

# Each proposal kind's colour, a token from dashboard.css
_KIND_COLOR = {
    "adr": "--serious",
    "mockup": "--qwen",
    "plan": "--good",
    "replan": "--a7",
    "seed": "--ink-2",
}


@dataclass(frozen=True)
class BuildPlate:
    """What the thread's card head says of a plan planted to build (F321 D5): why it is
    held for the owner, or when it was approved on its own."""

    held: str = ""
    approved_at: str = ""
    queued: int = 0  # the card's tickets still ready


@dataclass(frozen=True)
class Message:
    author: str
    at: str
    text: str
    points: list[dict[str, object]]  # a lead message's, or the owner's comments
    latest: bool  # the lead's latest message, with points: the ones the owner comments on
    waiting: bool = False  # an open plan_message request not yet picked up
    id: int = 0  # a waiting message's request: what a change names (F14 D1)
    change: Change | None = None  # a waiting message's open change: on its way (F14, F359)
    text_html: str | None = None  # the lead's or the runner's text as linked HTML (F37 D3)

    @property
    def in_short(self) -> bool:
        """F207 D4: a message with points whose text is short enough shows it open, in the
        In short plate; a longer one folds under "Full reply" (F41 D2)."""
        return bool(self.points and self.text) and len(self.text) <= IN_SHORT_MAX


@dataclass(frozen=True)
class Proposal:
    kind: str
    title: str
    color: str
    state: str  # F31 D3: open, on its way, approved, rejected or sent back; F100: being revised
    link: str
    points: int = 0  # its key points (F210 D3)
    message_id: int | None = None  # the lead message that introduced this proposal

    @property
    def step(self) -> str:
        """Its name in the card's strip of steps (F210 D3)."""
        return _STEP.get(self.kind, self.kind.capitalize() or "Proposal")


_STEP = {
    "adr": "ADR",
    "mockup": "Mock-up",
    "plan": "Plan",
    "replan": "Replan",
    "merge": "Merge",
    "seed": "Seed",
}


def _header(conn: sqlite3.Connection, project_id: int, thread: str) -> tuple[str, str, bool]:
    """The card's title, its status, and whether it is a seed (an idea card the
    owner may remove, f6-17), from its ``milestones`` row."""
    if thread == GENERAL:
        return "General", "", False
    rows = conn.execute(
        "SELECT key, title, status, area, state FROM milestones WHERE project_id = ? ORDER BY id",
        (project_id,),
    ).fetchall()
    for r in rows:
        if short_key(r["key"]) == thread:
            meta = r["status"]
            return r["title"] or r["key"], meta, r["state"] == "idea"
    return thread, "", False


_SHEET = (  # what the owner acts on (F50 D2); the rest stays on the milestone page
    ("changed", "What changed"),
    ("how_to_test", "How to test"),
    ("decisions", "Decisions waiting for you"),
    ("along_the_way", "Decisions made along the way"),  # F216 D13
)


@dataclass(frozen=True)
class Review:
    """A card's written review on its page (F50 D2, D3): its sheet's sections, and whether
    the owner can sign it off now or a sign-off is on its way."""

    key: str  # the card's full key: the milestone page's and the signoff request's
    sections: list[tuple[str, str]]  # (heading, HTML from the lead's Markdown)
    ripe: bool
    signing_off: bool
    refused: str | None = None  # the runner's word on the last sign-off, the card still ripe
    ideas: list[str] = field(default_factory=list)  # its ideas as plates' HTML (F164 D4)


def _review(
    conn: sqlite3.Connection, project: str, project_id: int, thread: str, now: datetime
) -> Review | None:
    """The card's review once its sign-off sheet is stored; None before."""
    if thread == GENERAL:
        return None
    row = next(
        (
            r
            for r in conn.execute(
                "SELECT key, signoff FROM milestones WHERE project_id = ? AND signoff IS NOT NULL",
                (project_id,),
            ).fetchall()
            if short_key(r["key"]) == thread
        ),
        None,
    )
    if row is None:
        return None
    sheet = json.loads(row["signoff"])
    ideas = [idea_plate(i) for i in review_ideas(conn, project, row["key"])]
    memories = iter(sheet_memories(sheet, row["key"]))
    factory = _factory_project(conn, project)
    sections = [
        (
            heading,
            _to_html(
                sheet[key],
                memories=memories if key in _IDEA_SECTIONS else None,
                conn=conn,
                factory_project=factory,
            ),
        )
        for key, heading in _SHEET
        if isinstance(sheet.get(key), str)
        and sheet[key].strip()
        and not (key == "decisions" and asks_nothing(sheet[key]))  # F216 D4
    ]
    ripe = any(m["key"] == row["key"] for m in live_line(conn, project, now)["field"]["ripe"])
    last = conn.execute(
        "SELECT done, result FROM owner_requests WHERE project_id = ? AND kind = 'signoff'"
        " AND subject IN (?, ?) ORDER BY id DESC LIMIT 1",
        (project_id, row["key"], thread),
    ).fetchone()
    signing_off = last is not None and last["done"] is None
    # a done sign-off on a card still ripe was refused (a dirty main, tickets left): its word
    # stays under the button after a reload (F50 D3)
    refused = last["result"] if last is not None and last["done"] and ripe else None
    return Review(row["key"], sections, ripe, signing_off, refused, ideas)


def _messages(rows: list[sqlite3.Row]) -> list[Message]:
    # F30 D1: the owner comments on the lead's latest message, the one drawn at the top; when
    # it has no points (a plain answer, an approval note), the older points fold under Earlier
    # with no Comment… boxes
    lead = [r for r in rows if r["author"] == "lead"]
    latest = lead[-1]["id"] if lead and lead[-1]["points"] else None
    return [
        Message(
            r["author"],
            r["at"],
            r["text"],
            json.loads(r["points"]) if r["points"] else [],
            r["id"] == latest,
            id=r["id"],
        )
        for r in rows
    ]


def _has_proposals(proposals: str | None) -> bool:
    """Whether a lead message's proposals column lists proposals (not ``'[]'``)."""
    return proposals is not None and proposals != "[]"


def _proposals(
    conn: sqlite3.Connection,
    project_id: int,
    thread: str,
    rows: list[sqlite3.Row],
    known: set[str] | None = None,
) -> list[Proposal]:
    """The proposals in the thread's latest lead message that lists some, in reading order
    (F210 D8), each with where it stands (F31 D3); a merge whose card has left main is
    approved."""
    lead = [r for r in rows if r["author"] == "lead" and _has_proposals(r["proposals"])]
    if not lead:
        return []
    requests = _since(conn, project_id, lead[-1]["at"])
    revising = thread in _waiting_for_lead(conn, project_id)  # F100

    def state_of(p: dict[str, object]) -> str:
        state = _state(p, thread, requests, known)
        return REVISING if revising and state == OPEN else state

    return _listing(lead[-1], thread, state_of)


def _state(
    proposal: dict[str, object], thread: str, requests: list[sqlite3.Row], known: set[str] | None
) -> str:
    """``proposal_state``, except that a merge whose card has left main is approved."""
    if _gone_merge(proposal, known):
        return APPROVED
    return proposal_state(proposal, thread, requests)


def _replaced(
    thread: str,
    requests: list[sqlite3.Row],
    known: set[str] | None,
    proposal: dict[str, object],
) -> str:
    """Where a proposal of an earlier set stands: settled by ``requests``, else replaced."""
    state = _state(proposal, thread, requests, known)
    return state if state in (APPROVED, REJECTED) else REPLACED


def _listing(
    row: sqlite3.Row, thread: str, state_of: Callable[[dict[str, object]], str]
) -> list[Proposal]:
    """The proposals one lead message lists, in reading order, each where ``state_of`` says."""
    listed = [p for p in json.loads(row["proposals"]) if isinstance(p, dict) and p.get("id")]
    found = []
    for p in reading_order(listed, lambda p: p):
        points = p.get("key_points")
        found.append(
            Proposal(
                str(p.get("kind") or ""),
                str(p.get("title") or p["id"]),
                _KIND_COLOR.get(str(p.get("kind")), "--ink-2"),
                state_of(p),
                f"/planning/{thread}/proposals/{p['id']}",
                len(points) if isinstance(points, list) else 0,
                row["id"],
            )
        )
    return found


def _reply_proposals(
    conn: sqlite3.Connection,
    project_id: int,
    thread: str,
    rows: list[sqlite3.Row],
    latest: list[Proposal],
    known: set[str] | None,
) -> list[Proposal]:
    """Every lead reply's proposals, for the since-the-review plate: the latest set is
    ``latest``; an earlier one is replaced, unless the owner settled it before the next."""
    lead = [r for r in rows if r["author"] == "lead" and _has_proposals(r["proposals"])]
    found: list[Proposal] = []
    for row, newer in pairwise(lead):
        until = _when(newer["at"])
        requests = [r for r in _since(conn, project_id, row["at"]) if _when(r["created"]) <= until]
        found += _listing(row, thread, partial(_replaced, thread, requests, known))
    return found + latest


def _since(conn: sqlite3.Connection, project_id: int, at: str) -> list[sqlite3.Row]:
    """The owner's requests made after ``at`` (a lead message's), oldest first."""
    since = _when(at)
    return [
        r
        for r in conn.execute(
            "SELECT * FROM owner_requests WHERE project_id = ? ORDER BY id", (project_id,)
        ).fetchall()
        if _when(r["created"]) > since
    ]


REPLACED = "replaced by a newer reply"


@dataclass(frozen=True)
class Note:
    """A note the owner sent the lead (F308 D1): its words, when, and whether the runner has
    taken it (solid) or it waits for its pick (dashed)."""

    text: str
    at: str
    taken: bool


@dataclass(frozen=True)
class Sent:
    """What a proposal's latest send-back sent (F308 D1): the comments by point number, and
    the notes for the dock, the send-back's own words among them, oldest first."""

    at: str
    taken: bool
    comments: dict[int, str]
    notes: list[Note]
    with_note: bool  # the send-back carried words of its own

    @property
    def counts(self) -> str:
        """The heading's count, as sent: "2 comments and a note"."""
        n = len(self.comments)
        comments = f"{n} comment{'' if n == 1 else 's'}" if n else ""
        note = "a note" if self.with_note else ""
        return " and ".join(part for part in (comments, note) if part)


@dataclass(frozen=True)
class Standing:
    """Where a proposal stands on its review page (F31 D3): its state; the request on its
    way (its status polls); the runner's word on the latest request about it (a refusal's
    reason while it is open again); what its send-back sent (F308 D1)."""

    state: str
    pending: sqlite3.Row | Mapping[str, Any] | None
    said: str
    revising: bool = False  # F100: open, but the owner's message waits for the lead
    sent: Sent | None = None


@dataclass(frozen=True)
class SinceLine:
    """One line in the since-the-review plate: who wrote, when, what, and any drafts."""

    who: str  # "owner" or "lead"
    at: str
    words: str
    drafts: list[Proposal] = field(default_factory=list)
    waiting: bool = False  # an owner message still waiting for the lead


def _cut_words(text: str, limit: int = 120) -> str:
    """Cut *text* at the last word boundary before *limit*.

    If the text fits within *limit* characters it is returned whole.
    Otherwise it is cut at the last space before *limit* and "…" is
    appended only when something was left out.
    """
    if not text or len(text) <= limit:
        return text
    cut = text.rfind(" ", 0, limit)
    if cut == -1:
        cut = limit
    return text[:cut] + "\u2026"


@dataclass(frozen=True)
class SinceReview:
    """What happened since a card's review ended (D2, D3)."""

    reviewed: str
    lines: list[SinceLine]
    stands: str


def _worked(row: sqlite3.Row | Mapping[str, Any]) -> bool:
    """Whether a request is waiting or went through: not refused, not cancelled."""
    return row["done"] is None or str(row["result"] or "").startswith(WORKED)


def _lead_since(conn: sqlite3.Connection, project_id: int, thread: str, at: str) -> bool:
    """Whether the lead wrote on the card's thread after ``at``, a reply of any kind."""
    rows = conn.execute(
        "SELECT m.at FROM planner_messages m JOIN planner_threads t ON t.id = m.thread_id"
        " WHERE t.project_id = ? AND t.card = ? AND m.author = 'lead'",
        (project_id, thread),
    ).fetchall()
    return any(_when(r["at"]) > _when(at) for r in rows)


def _sent(
    conn: sqlite3.Connection,
    project_id: int,
    thread: str,
    about: list[sqlite3.Row | Mapping[str, Any]],
    requests: list[sqlite3.Row],
) -> Sent | None:
    """The proposal's latest send-back that went through, unless the lead has written since
    (F308 D1); its notes are its own words and the card's ``plan_message`` requests since the
    lead's last message, oldest first, without the one the send-back itself became."""
    back = [r for r in about if r["kind"] == "send_back" and _worked(r)]
    if not back or _lead_since(conn, project_id, thread, back[-1]["created"]):
        return None
    row = back[-1]
    try:
        text, comments = message(row["value"])
    except PlannerError:
        return None
    taken = row["done"] is not None
    notes = [Note(text, row["created"], taken)] if text else []
    later = []
    for r in requests:
        if r["kind"] != "plan_message" or r["subject"] != thread or not _worked(r):
            continue
        if _lead_since(conn, project_id, thread, r["created"]):
            continue  # answered already
        try:
            words, _ = message(r["value"])
        except PlannerError:
            continue
        if words.startswith(SENT_BACK_WORDS):
            continue  # the send-back's own message, at the runner's pick
        later.append(Note(words, r["created"], r["done"] is not None))
    notes = sorted(notes + later, key=lambda note: _when(note.at))
    return Sent(row["created"], taken, comments, notes, bool(text))


def _standing(
    conn: sqlite3.Connection,
    project_id: int,
    thread: str,
    proposal: dict[str, object],
    lead: list[sqlite3.Row],
    known: set[str] | None,
) -> Standing:
    listed = [p for p in json.loads(lead[-1]["proposals"]) if isinstance(p, dict)] if lead else []
    if proposal.get("id") not in {p.get("id") for p in listed}:
        return Standing(REPLACED, None, "")
    if _gone_merge(proposal, known):
        return Standing(APPROVED, None, "")
    requests = _since(conn, project_id, lead[-1]["at"])
    state = proposal_state(proposal, thread, requests)
    about = proposal_requests(proposal, thread, requests)
    pending = next((r for r in reversed(about) if r["done"] is None), None)
    done = [r for r in about if r["done"] is not None]
    said = str(done[-1]["result"] or "") if done else ""
    revising = state == OPEN and thread in _waiting_for_lead(conn, project_id)
    sent = None
    if state in (ON_ITS_WAY, SENT_BACK):
        sent = _sent(conn, project_id, thread, about, requests)
    return Standing(state, pending if state == ON_ITS_WAY else None, said, revising, sent)


def _again(conn: sqlite3.Connection, project_id: int | None, thread: str, again: str) -> str:
    """The words of the refused message ``again`` names, for the thread's reply box, or of a
    message's edit that didn't go through (f14-04: its thread is the message's); "" for
    anything else, and for one retried already (F48 D2)."""
    if project_id is None or not (again.isascii() and again.isdigit()):
        return ""
    if len(again) > _MAX_REQUEST_ID:
        return ""
    row = metrics.find_request(conn, int(again))
    if row is None or row["project_id"] != project_id or row["kind"] == PLANT:
        return ""
    if row["id"] in _retried(conn, project_id):
        return ""
    words = owners_words(row)
    if words is None or not refused(row):
        return ""
    sent = _edited(conn, project_id, row) if row["kind"] == CHANGE else row
    if sent is None or sent["kind"] == PLANT or _message_thread(sent) != thread:
        return ""
    return _edit_words(words) if row["kind"] == CHANGE else words.text


@router.get("/planning/{thread}", response_class=HTMLResponse)
def thread_page(
    request: Request, thread: str, conn: Db, project: Project, now: Now, again: str = ""
) -> HTMLResponse:
    """A card's thread: its messages and the lead's points, Send, and its proposals. ``again``
    names a refused message of the thread's (F31 D9): its words wait in the reply box."""
    project_id = metrics.find_project(conn, project)
    title, meta, seed = thread, "", False
    messages: list[Message] = []
    proposals: list[Proposal] = []
    pending = False
    archived_at: str | None = None
    archiving: str | None = None  # "on" or "off": an archive request the runner hasn't done
    review: Review | None = None
    if project_id is not None:
        title, meta, seed = _header(conn, project_id, thread)
        review = _review(conn, project, project_id, thread, now)
        found = metrics.find_thread(conn, project_id, thread)
        archived_at = found["archived"] if found is not None else None
        # F333: the newest open star request for this thread
        asked_star = conn.execute(
            "SELECT value FROM owner_requests WHERE project_id = ? AND kind = 'star'"
            " AND subject = ? AND done IS NULL ORDER BY id DESC LIMIT 1",
            (project_id, thread),
        ).fetchone()
        asked_star = str(asked_star["value"] or "") if asked_star else None
        asked = conn.execute(
            "SELECT value FROM owner_requests WHERE project_id = ? AND kind = 'archive'"
            " AND subject = ? AND done IS NULL ORDER BY id DESC LIMIT 1",
            (project_id, thread),
        ).fetchone()
        archiving = asked["value"] if asked is not None else None
        known = _known_cards(_repo(conn, project))
        if archiving is None and _closing(conn, project_id, thread, known):
            archiving = "on"  # F75: its last open proposal was just settled
        rows = conn.execute(
            "SELECT m.* FROM planner_messages m JOIN planner_threads t ON t.id = m.thread_id"
            " WHERE t.project_id = ? AND t.card = ? ORDER BY m.id",
            (project_id, thread),
        ).fetchall()
        messages = _messages(rows)
        proposals = _proposals(conn, project_id, thread, rows, known)
        pending = any(
            r["kind"] in REPLIES and str(r["subject"] or "").startswith(f"{thread}#")
            for r in metrics.open_jobs(conn, project_id)
        )
        changes = open_changes(conn, project_id)
        # Append open plan_message requests as waiting messages
        for req in conn.execute(
            "SELECT * FROM owner_requests"
            " WHERE project_id = ? AND kind = 'plan_message'"
            " AND subject = ? AND done IS NULL ORDER BY id",
            (project_id, thread),
        ).fetchall():
            try:  # as the runner will read it; one it will refuse shows empty
                text, comments = message(req["value"])
            except PlannerError:
                text, comments = "", {}
            # F14: a cancelled message waits for no reply; an edit shows its new words at once
            change = changes.get(str(req["id"]))
            if change is None or not change.cancel:
                pending = True
            if change is not None and not change.cancel:
                edit = metrics.find_request(conn, change.id)
                with contextlib.suppress(PlannerError):  # one the runner will refuse: as it was
                    text, comments = message(edit["value"] if edit is not None else None)
            points = [{"n": n, "comment": c} for n, c in comments.items()]
            messages.append(
                Message("owner", req["created"], text, points, False, True, req["id"], change)
            )
        # Append open send_back requests as waiting messages (D3)
        for req in conn.execute(
            "SELECT * FROM owner_requests"
            " WHERE project_id = ? AND kind = 'send_back'"
            " AND subject LIKE ? || '/%' AND done IS NULL ORDER BY id",
            (project_id, thread),
        ).fetchall():
            try:
                text, comments = message(req["value"])
            except PlannerError:
                text, comments = "", {}
            pending = True
            points = [{"n": n, "comment": c} for n, c in comments.items()]
            messages.append(
                Message("owner", req["created"], text, points, False, True, req["id"], None)
            )
    repo = _repo(conn, project)
    # F37 D3: the lead's and the runner's words link their paths, cards and tickets; the
    # owner's stay plain
    q = "?" + urlencode({"project": project})
    names = _names(conn, project_id, repo)
    for i, msg in enumerate(messages):
        if msg.author == "lead":
            points = [_point_links(p, q, names) if isinstance(p, dict) else p for p in msg.points]
            text_html = _text_with_links(msg.text, q, names)
            # a remember point's line is its memory plate, numbered as memory.waiting does
            lines = memory.reply_suggestions(msg.points, f"{thread}/m{rows[i]['id']}")
            for j, s in lines.items():
                factory = _factory_project(conn, project)
                plate = memory_plate(s, memory.state(conn, s), factory, conn)
                points[j] = {**points[j], "memory_plate": plate}
            messages[i] = replace(msg, points=points, text_html=text_html)
        elif msg.author == "runner":
            messages[i] = replace(msg, text_html=_text_with_links(msg.text, q, names))
    jobs = [j for j in running_jobs(conn, project, now) if j.live]
    merged_into, merged_here, latest_title = _merge_links(repo, thread)
    known = _known_cards(repo)
    # When the card has no milestone row, use the heading's title for the h2
    if title == thread and latest_title:
        title = latest_title
    # "An earlier F73" only when the key has a card on main again (D4): a merged card keeps
    # its milestone row, marked removed, so a row says nothing
    card_on_main = known is not None and thread in known
    words = _again(conn, project_id, thread, again)
    merged_on = _merged_on(
        conn,
        project_id,
        thread,
        merged_into,
        known,
        lambda: _open_proposals(conn, project_id or 0, now, known),
    )
    # F30 D1: the latest exchange first (the lead's latest message, under what came after it),
    # the older messages folded under Earlier; each newest first
    lead = [i for i, msg in enumerate(messages) if msg.author == "lead"]
    split = lead[-1] if lead else -1
    latest = [*reversed(messages[split + 1 :]), *messages[split : split + 1]]
    earlier = list(reversed(messages[:split])) if lead else []
    # F84: the reply being written, or this thread's place in the lead's line
    places = reply_line(conn, project, now, jobs)
    held = _held(conn, project_id, now, thread)
    place = places.get(thread) if pending and held is None else None
    next_reply = (
        place.words
        if place is not None
        else _next_reply(conn, project, jobs, pending, held, _writing(places))
    )
    # D2: the since-the-review plate is shown when the card has a review that isn't signed off
    since: SinceReview | None = None
    if review is not None and not review.signing_off and review.ripe:
        reviewed_time = reviewed_at(conn, project, review.key)
        if reviewed_time is not None and project_id is not None:
            since = since_review(
                conn,
                project,
                project_id,
                thread,
                reviewed_time,
                now,
                messages,
                _reply_proposals(conn, project_id, thread, rows, proposals, known),
                next_reply,
            )
    return render(
        request,
        conn,
        project,
        "thread.html",
        {
            "again": words,
            "again_id": str(int(again)) if words else "",  # the reply's hidden field (F48 D2)
            "active": "/planning",
            "thread": thread,
            "card_title": title,
            "card_meta": meta,
            "built": thread in built_cards(conn, project) if project_id is not None else False,
            "note": _note(repo, thread),
            "seed": seed,
            "has_thread": bool(messages),
            "archived_at": archived_at,
            "archiving": archiving,
            "review": review,
            "trail": desk_trail(conn, project, now, request.url.path),
            "messages": latest,
            "earlier": earlier,
            # F210 D5: comments typed in the tab wait for this message only (deck.js)
            "lead_latest": str(messages[split].at) if lead else "",
            "points": next((len(m.points) for m in messages if m.latest), 0),
            "proposals": proposals,
            "next_reply": next_reply,
            "writing_now": place is not None and place.place == 0,
            "merged_into": merged_into,
            "merged_here": merged_here,
            "merged_on": merged_on,
            "card_on_main": card_on_main,
            "build_plate": _build_plate(conn, project_id, thread, messages),
            "since": since,
            # F333: starred status on the thread head
            "starred": (asked_star == "on")
            if asked_star
            else (found["starred"] is not None if found else False),
            "asked_star": asked_star,
        },
    )


def _build_plate(
    conn: sqlite3.Connection, project_id: int | None, thread: str, messages: list[Message]
) -> BuildPlate | None:
    """The card head's plate (F321 D5): an open item's hold, else the approval the
    runner's last line tells of; None for neither. ``messages`` are oldest first."""
    if project_id is None:
        return None
    for item in metrics.open_owner_items(conn, project_id):
        if item["kind"] == PLANNING and item["subject"] == thread:
            _, found, why = str(item["text"] or "").partition(HELD)
            if found:
                return BuildPlate(held=why)
    said = [msg for msg in messages if msg.author == RUNNER]
    if not said or not said[-1].text.startswith(BUILT):
        return None
    rows = conn.execute(
        "SELECT m.key FROM tickets t JOIN milestones m ON m.id = t.milestone_id"
        " WHERE t.project_id = ? AND t.state = 'ready'",
        (project_id,),
    ).fetchall()
    queued = sum(short_key(r["key"]) == thread for r in rows)
    return BuildPlate(approved_at=said[-1].at, queued=queued)


def _names(conn: sqlite3.Connection, project_id: int | None, repo: Path | None) -> Names:
    """What a lead's line on the project may name (F37 D2)."""
    if project_id is None:
        return Names()
    tickets = conn.execute("SELECT ticket FROM tickets WHERE project_id = ?", (project_id,))
    return Names(
        _card_titles(conn, project_id),
        _known_cards(repo) or set(),
        {r["ticket"] for r in tickets.fetchall()},
        _adr_titles(repo),
    )


_POINT_WORDS = ("title", "answer", "action")


def _point_links(point: dict[str, object], q: str, names: Names) -> dict[str, object]:
    """A lead's point with its words as HTML too (``title_html`` and so on), linked."""
    linked = {
        f"{key}_html": _text_with_links(str(point[key]), q, names)
        for key in _POINT_WORDS
        if point.get(key)
    }
    return {**point, **linked}


def _note(repo: Path | None, thread: str) -> str:
    """The owner's whole note: the card's doc between ``## Notes`` and the next ``## `` line.
    "" for no checkout, no doc, no section, "(none)" or the general thread (F90 D2)."""
    if repo is None or thread == GENERAL:
        return ""
    try:
        text = milestone_file(repo, "cards", full_key(repo, thread)).read_text(encoding="utf-8")
    except OSError:
        return ""
    found = re.search(r"^## Notes[ \t]*\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    note = found[1].strip() if found else ""
    if note == "(none)":
        return ""
    # the factory's marks, not the owner's words: a merged note's "### From F18: …" heading,
    # and the backslash seed_card and merged_card put before a line's ">" or "#"
    return re.sub(r"^(?:#{1,6} |\\(?=[>#]))", "", note, flags=re.MULTILINE)


def since_review(
    conn: sqlite3.Connection,
    project: str,
    project_id: int,
    thread: str,
    reviewed: str,
    now: datetime,
    messages: list[Message],
    proposals: list[Proposal],
    next_reply: str | None,
) -> SinceReview | None:
    """What happened since the card's review ended (D2, D3); None when nothing happened."""
    reviewed_time = _when(reviewed)
    # Gather owner messages and lead replies after the review
    lines: list[SinceLine] = []
    for msg in messages:
        msg_time = _when(msg.at)
        if msg_time <= reviewed_time:
            continue
        if msg.author == "owner":
            # An owner message: show as "You wrote"
            lines.append(
                SinceLine(
                    who="owner",
                    at=msg.at,
                    words=_cut_words(msg.text) if msg.text else "",
                    drafts=[],
                    waiting=msg.waiting,
                )
            )
        elif msg.author == "lead":
            # A lead reply: get its proposals after the review
            lead_proposals = _lead_proposals_since(conn, project_id, thread, msg.id, proposals)
            text = msg.text if msg.text else ""
            first = re.search(r"([.!?](?:\s|$))", text)
            if first:
                text = text[: first.start() + 1]
            lines.append(
                SinceLine(
                    who="lead",
                    at=msg.at,
                    words=_cut_words(text) if text else "",
                    drafts=lead_proposals,
                )
            )
    if not lines:
        # No messages since the review: still show the plate with the stands text
        reviewed_display = f"reviewed today {_when(reviewed).astimezone(now.tzinfo):%H:%M}"
        return SinceReview(
            reviewed=reviewed_display,
            lines=[],
            stands="Nothing since the review: it waits for your sign-off.",
        )
    # Trim to the last four lines
    lines = lines[-4:]
    # Collect new proposals from all lead lines for the stands text
    new_proposals: list[Proposal] = []
    for line in lines:
        if line.who == "lead":
            for p in line.drafts:
                if p not in new_proposals:
                    new_proposals.append(p)
    # Build the stands text (D3)
    stands = _since_stands(lines, new_proposals)
    # Format the reviewed time
    reviewed_display = f"reviewed today {_when(reviewed).astimezone(now.tzinfo):%H:%M}"
    return SinceReview(reviewed=reviewed_display, lines=lines, stands=stands)


def _lead_proposals_since(
    conn: sqlite3.Connection,
    project_id: int,
    thread: str,
    message_id: int,
    proposals: list[Proposal],
) -> list[Proposal]:
    """The proposals the lead message ``message_id`` lists, whatever their state: an approved
    replan is what tells the owner the review no longer stands (D2, D3)."""
    return [p for p in proposals if p.message_id == message_id]


def _since_stands(lines: list[SinceLine], all_proposals: list[Proposal]) -> str:
    """The sign-off line text (D3): first match wins."""
    # Rule 1: no lines → "Nothing since the review: it waits for your sign-off."
    if not lines:
        return "Nothing since the review: it waits for your sign-off."
    # Rule 2: your message waits for the lead
    for line in lines:
        if line.who == "owner" and line.waiting:
            return "Your message waits for the lead: the sign-off can wait for the answer."
    # Rule 3: a plan or replan since the review is approved ("plan" for a plan, D3)
    for p in all_proposals:
        if p.kind in ("plan", "replan") and p.state == APPROVED:
            return f"The {p.kind} was approved: its tickets are built before you can sign off."
    # Rule 4: one is open (plan or replan)
    for p in all_proposals:
        if p.kind in ("plan", "replan") and p.state == OPEN:
            return (
                f"Still open, but the {p.kind} adds tickets: "
                "approve it and they are built before you sign off."
            )
    # Rule 5: other drafts open (mock-up, ADR)
    for p in all_proposals:
        if p.state == OPEN:
            return "The review stands; the new drafts wait for your approval."
    # Rule 6: else
    return "The review stands: an answer only, nothing new to approve."
