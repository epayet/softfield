"""A thread's proposals (F210 D3, F31 D3): the strip of steps, where each proposal stands on
its review page, and the card head's build plate (F321 D5)."""

import json
import sqlite3
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from factory_dashboard.coming import (
    RefusedPress,
    _waiting_for_lead,
    _when,
    reading_order,
    refused_press,
)
from factory_dashboard.merges import _gone_merge
from factory_dashboard.thread_messages import Message
from runner import metrics
from runner.approvals import BUILT, NOTED
from runner.planner import (
    APPROVED,
    APPROVED_WITH_WORDS,
    HELD,
    NOTE_ITEM,
    NOTED_KINDS,
    ON_ITS_WAY,
    OPEN,
    PLANNING,
    RUNNER,
    SENT_BACK,
    SENT_BACK_WORDS,
    WORKED,
    PlannerError,
    approves,
    message,
    proposal_requests,
    proposal_state,
)
from runner.tasks import short_key
from runner.threads import Asked, read_asked

REVISING = "being revised"  # F100: an open proposal while the owner's message waits for the lead
WITH_NOTE = "approved with a note"  # ADR 67: said instead of "sent back"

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
    kind: str = "built"  # "built" for plant-to-build, "noted" for approved with a note


@dataclass(frozen=True)
class Proposal:
    kind: str
    title: str
    color: str
    state: str  # F31 D3, F100, ADR 67: where it stands
    link: str
    points: int = 0  # its key points (F210 D3)
    message_id: int | None = None  # the lead message that introduced this proposal
    working_in: bool = False  # approved with a note, which the lead hasn't answered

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


def _has_proposals(proposals: str | None) -> bool:
    """Whether a lead message's proposals column lists proposals (not ``'[]'``)."""
    return proposals is not None and proposals != "[]"


def _proposals(
    conn: sqlite3.Connection,
    project_id: int,
    thread: str,
    rows: list[sqlite3.Row],
    known: set[str] | None = None,
    requests: Asked | None = None,
    waiting: Collection[str] | None = None,
) -> list[Proposal]:
    """The proposals in the thread's latest lead message that lists some, in reading order
    (F210 D8), each with where it stands (F31 D3); a merge whose card has left main is
    approved. ``requests`` and ``waiting`` (the thread cards that wait for the lead) are
    read here when None."""
    lead = [r for r in rows if r["author"] == "lead" and _has_proposals(r["proposals"])]
    if not lead:
        return []
    later = _since(conn, project_id, lead[-1]["at"], requests)
    if waiting is None:
        waiting = _waiting_for_lead(conn, project_id)
    revising = thread in waiting  # F100

    def state_of(p: dict[str, object]) -> str:
        state = _state(p, thread, later, known)
        if state == SENT_BACK and _noted(p, thread, later):
            return WITH_NOTE
        return REVISING if revising and state == OPEN else state

    noted = [r["created"] for r in later if r["kind"] == "send_back" and approves(r["value"])]
    working = bool(noted) and not _lead_since(conn, project_id, thread, noted[-1])
    return [
        replace(p, working_in=working and p.state == WITH_NOTE)
        for p in _listing(lead[-1], thread, state_of)
    ]


def _noted(
    proposal: Mapping[str, object],
    thread: str,
    requests: Sequence[sqlite3.Row | Mapping[str, Any]],
) -> bool:
    """Whether the proposal's latest send-back that went through is "approve with a note", on a
    kind that takes one (ADR 67 item 5)."""
    own = f"{thread}/{proposal.get('id')}"
    back = [r for r in requests if r["kind"] == "send_back" and r["subject"] == own and _worked(r)]
    return bool(back) and proposal.get("kind") in NOTED_KINDS and approves(back[-1]["value"])


def _state(
    proposal: dict[str, object], thread: str, requests: list[sqlite3.Row], known: set[str] | None
) -> str:
    """``proposal_state``, except that a merge whose card has left main is approved."""
    if _gone_merge(proposal, known):
        return APPROVED
    return proposal_state(proposal, thread, requests)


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


def _since(
    conn: sqlite3.Connection, project_id: int, at: str, requests: Asked | None = None
) -> list[sqlite3.Row]:
    """The owner's requests made after ``at`` (a lead message's), oldest first, out of
    ``requests`` (read here when None)."""
    since = _when(at)
    if requests is None:
        requests = read_asked(conn, project_id)
    return [r for created, r in requests if created > since]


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
    approved: bool = False  # it was "approve with a note" (ADR 67)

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
    reason while it is open again); what its send-back sent (F308 D1); the press the runner
    refused (F448 D1), while the proposal is open and not being revised."""

    state: str
    pending: sqlite3.Row | Mapping[str, Any] | None
    said: str
    revising: bool = False  # F100: open, but the owner's message waits for the lead
    sent: Sent | None = None
    press: RefusedPress | None = None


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
        if words.startswith(SENT_BACK_WORDS) or words.startswith(APPROVED_WITH_WORDS):
            continue  # the send-back's or approve-with-note's own message, at the runner's pick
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
    if state == SENT_BACK and _noted(proposal, thread, about):
        state = WITH_NOTE
        sent = None if sent is None else replace(sent, approved=True)
    waits = state == ON_ITS_WAY or (sent is not None and not sent.taken)
    # F448 D3: while the owner's message waits for the lead, "Being revised" says it instead
    press = None if revising else refused_press(proposal, thread, requests)
    return Standing(state, pending if waits else None, said, revising, sent, press)


def _build_plate(
    conn: sqlite3.Connection, project_id: int | None, thread: str, messages: list[Message]
) -> BuildPlate | None:
    """The card head's plate (F321 D5): an open item's hold, else the approval the
    runner's last line tells of; None for neither. ``messages`` are oldest first."""
    if project_id is None:
        return None
    for item in metrics.open_owner_items(conn, project_id):
        if item["kind"] == PLANNING and item["subject"] == thread:
            text = str(item["text"] or "")
            _, found, why = text.partition(HELD)
            if found:
                return BuildPlate(held=why, kind="noted" if text.startswith(NOTE_ITEM) else "built")
    said = [msg for msg in messages if msg.author == RUNNER]
    if not said or (not said[-1].text.startswith(BUILT) and not said[-1].text.startswith(NOTED)):
        return None
    rows = conn.execute(
        "SELECT m.key FROM tickets t JOIN milestones m ON m.id = t.milestone_id"
        " WHERE t.project_id = ? AND t.state = 'ready'",
        (project_id,),
    ).fetchall()
    queued = sum(short_key(r["key"]) == thread for r in rows)
    kind = "noted" if said[-1].text.startswith(NOTED) else "built"
    return BuildPlate(approved_at=said[-1].at, queued=queued, kind=kind)
