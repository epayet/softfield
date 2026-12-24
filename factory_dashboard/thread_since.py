"""The since-the-review plate (F382): what happened on a card's thread since its review ended,
and whether the sign-off stands, for the thread's page and the desk's row."""

import re
import sqlite3
from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from itertools import pairwise

from factory_dashboard.coming import _when
from factory_dashboard.planning import reviewed_at
from factory_dashboard.thread_messages import Message, _messages
from factory_dashboard.thread_proposals import (
    REPLACED,
    Proposal,
    _has_proposals,
    _listing,
    _proposals,
    _since,
    _state,
)
from runner.planner import APPROVED, OPEN, REJECTED
from runner.requests import SETTLED_NOTE, Asked, read_asked
from runner.tasks import short_key


def _replaced(
    thread: str,
    requests: list[sqlite3.Row],
    known: set[str] | None,
    proposal: dict[str, object],
) -> str:
    """Where a proposal of an earlier set stands: settled by ``requests``, else replaced."""
    state = _state(proposal, thread, requests, known)
    return state if state in (APPROVED, REJECTED) else REPLACED


def _reply_proposals(
    conn: sqlite3.Connection,
    project_id: int,
    thread: str,
    rows: list[sqlite3.Row],
    latest: list[Proposal],
    known: set[str] | None,
    asked: Asked | None = None,
) -> list[Proposal]:
    """Every lead reply's proposals, for the since-the-review plate: the latest set is
    ``latest``; an earlier one is replaced, unless the owner settled it before the next."""
    lead = [r for r in rows if r["author"] == "lead" and _has_proposals(r["proposals"])]
    found: list[Proposal] = []
    if asked is None and len(lead) > 1:
        asked = read_asked(conn, project_id)
    for row, newer in pairwise(lead):
        until = _when(newer["at"])
        since = _since(conn, project_id, row["at"], asked)
        requests = [r for r in since if _when(r["created"]) <= until]
        found += _listing(row, thread, partial(_replaced, thread, requests, known))
    return found + latest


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

    reviewed: datetime
    lines: list[SinceLine]
    stands: str
    brief: str  # ``stands`` in a few words, for the desk's row (F406 D1)
    replied: str | None  # the lead's latest reply; the runner's approval note isn't one


def since_review(
    reviewed: str,
    messages: list[Message],
    proposals: list[Proposal],
) -> SinceReview:
    """What happened since the card's review ended (D2, D3)."""
    reviewed_time = _when(reviewed)
    # Gather owner messages and lead replies after the review
    lines: list[SinceLine] = []
    replied: str | None = None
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
            lead_proposals = _lead_proposals_since(msg.id, proposals)
            text = msg.text if msg.text else ""
            if not SETTLED_NOTE.match(text):
                replied = msg.at
            first = re.search(r"[.!?](?:\s|$)", text)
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
    # Every reply's drafts count, also those of a line the plate has no room for
    stands, brief = _since_stands(lines, [p for line in lines for p in line.drafts])
    return SinceReview(reviewed_time, lines[-4:], stands, brief, replied)


def card_since_review(
    conn: sqlite3.Connection,
    project: str,
    project_id: int,
    key: str,
    known: set[str] | None = None,
    requests: Asked | None = None,
    waiting: Collection[str] | None = None,
) -> SinceReview | None:
    """A card's since-the-review from what is stored (D2): ``reviewed_at``, the thread's
    messages, their proposals and reply proposals, then ``since_review``. ``requests`` and
    ``waiting`` as ``_proposals`` takes them."""
    reviewed = reviewed_at(conn, project, key)
    if reviewed is None:
        return None
    thread = short_key(key)
    rows = conn.execute(
        "SELECT m.id, m.author, m.at, m.text, m.points, m.proposals FROM planner_messages m "
        "JOIN planner_threads t ON t.id = m.thread_id "
        "WHERE t.project_id = ? AND t.card = ? "
        "ORDER BY m.id",
        (project_id, thread),
    ).fetchall()
    if not rows:
        return None
    messages = _messages(rows)
    proposals = _proposals(conn, project_id, thread, rows, known, requests, waiting)
    reply_proposals = _reply_proposals(conn, project_id, thread, rows, proposals, known, requests)
    return since_review(reviewed, messages, reply_proposals)


def _lead_proposals_since(
    message_id: int,
    proposals: list[Proposal],
) -> list[Proposal]:
    """The proposals the lead message ``message_id`` lists, whatever their state: an approved
    replan is what tells the owner the review no longer stands (D2, D3)."""
    return [p for p in proposals if p.message_id == message_id]


def _since_stands(lines: list[SinceLine], all_proposals: list[Proposal]) -> tuple[str, str]:
    """The sign-off line text (D3): first match wins, returning (plate sentence, brief). Only a
    ripe card has one, every ticket done: a plan approved since the review is built by now, and
    a newer one still open is what the owner has to answer."""
    # Rule 1: no lines → "Nothing since the review: it waits for your sign-off."
    if not lines:
        return ("Nothing since the review: it waits for your sign-off.", "")
    # Rule 2: your message waits for the lead
    for line in lines:
        if line.who == "owner" and line.waiting:
            return (
                "Your message waits for the lead: the sign-off can wait for the answer.",
                "your message waits for the lead",
            )
    # Rule 3: a plan or replan is open ("plan" for a plan, D3)
    for p in all_proposals:
        if p.kind in ("plan", "replan") and p.state == OPEN:
            return (
                (
                    f"Still open, but the {p.kind} adds tickets: "
                    "approve it and they are built before you sign off."
                ),
                f"its {p.kind} waits for your approval",
            )
    # Rule 4: one was approved since the review
    for p in all_proposals:
        if p.kind in ("plan", "replan") and p.state == APPROVED:
            return (
                f"The {p.kind} was approved and its tickets are built, after the review: "
                "try them before you sign off.",
                f"its {p.kind} is approved and built: try it first",
            )
    # Rule 5: other drafts open (mock-up, ADR)
    for p in all_proposals:
        if p.state == OPEN:
            return (
                "The review stands; the new drafts wait for your approval.",
                "new drafts wait; the review stands",
            )
    # Rule 6: else
    return (
        "The review stands: an answer only, nothing new to approve.",
        "an answer only; the review stands",
    )
