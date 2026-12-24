"""A thread's page (f6-07): ``/planning/{thread}``, its messages and the lead's points, Send,
its proposals' standing, a finished card's review and Sign off, and the reserve lever. What it
shares with the desk and the other planning pages stays in ``planning``."""

import contextlib
import re
import sqlite3
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import partial
from itertools import pairwise
from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard.app import Db, Now, Project, render, shown
from factory_dashboard.board import built_cards
from factory_dashboard.card import _note, memory_plate
from factory_dashboard.coming import (
    _MAX_REQUEST_ID,
    GENERAL,
    REPLIES,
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
from factory_dashboard.merges import (
    _known_cards,
    _merge_links,
    _merged_on,
    _text_with_links,
)
from factory_dashboard.overview import open_changes, running_jobs
from factory_dashboard.planning import (
    _closing,
    _open_proposals,
    _open_star_requests,
    _repo,
    desk_trail,
    reviewed_at,
)
from factory_dashboard.sheet import Review, _factory_project, _review
from factory_dashboard.thread_messages import Message, _messages, _names, _point_links
from factory_dashboard.thread_proposals import (
    REPLACED,
    Proposal,
    _build_plate,
    _has_proposals,
    _listing,
    _proposals,
    _since,
    _state,
)
from runner import memory, metrics
from runner.planner import (
    APPROVED,
    OPEN,
    REJECTED,
    PlannerError,
    message,
)
from runner.requests import CHANGE, PLANT, SETTLED_NOTE, owners_words, refused
from runner.tasks import short_key

router = APIRouter()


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
    starred = False
    asked_star: str | None = None  # F333: "on" or "off", the newest open star request
    if project_id is not None:
        title, meta, seed = _header(conn, project_id, thread)
        review = _review(conn, project, project_id, thread, now)
        found = metrics.find_thread(conn, project_id, thread)
        archived_at = found["archived"] if found is not None else None
        asked_star = _open_star_requests(conn, project_id).get(thread.lower())
        stored = found is not None and found["starred"] is not None
        starred = asked_star == "on" if asked_star else stored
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
                reviewed_time,
                messages,
                _reply_proposals(conn, project_id, thread, rows, proposals, known),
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
            "today": shown(now, "%Y-%m-%d"),  # the plate's "reviewed today": the local day
            "starred": starred,
            "asked_star": asked_star,
        },
    )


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
) -> SinceReview | None:
    """A card's since-the-review from what is stored (D2): ``reviewed_at``, the thread's
    messages, their proposals and reply proposals, then ``since_review``."""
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
    proposals = _proposals(conn, project_id, thread, rows, known)
    reply_proposals = _reply_proposals(conn, project_id, thread, rows, proposals, known)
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
