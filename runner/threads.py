"""What the owner's requests do to a card's thread: a message kept and queued for the lead, a
proposal sent back, archive, star, and whether its proposals are settled."""

import json
import os
import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from runner import dispatch, metrics, planner, setup
from runner.tasks import full_key, milestone_file

PLAN_MESSAGE = planner.PLAN_MESSAGE  # subject: the thread; value: {text, comments} (f6 D1)
# how `_close_if_settled`'s line on a thread opens: the runner's note, stored as the lead's
SETTLED_NOTE = re.compile(
    r"(?:Approved|Settled|Rejected) (?:by the owner|on its own|with your note) on \d{4}-"
)
# how it was approved, by the approval's value (`_close_if_settled`); any other: by the owner
_APPROVED_BY = {
    planner.BUILD: "on its own",
    planner.BUILD_FIRST: "on its own",
    planner.WITH_NOTE: "with your note",
}
_SWITCHED = ("on", "off")
QUEUED_FOR_THE_LEAD = "queued for the lead"
BY_YOU = "by you"  # the owner's own Archive; F31 D1's is planner.APPROVED
SIGNED_OFF = "signed off"  # the card's Sign off closed it (F481 D2)


def _kept_card(repo: Path, thread: str) -> str | None:
    """The one card ``thread``'s was merged into, when it has none on main any more: read from
    the headings the merges wrote (F109 D2). None with a card on main, with no merge, or with
    two kept cards (a key planted twice before f109-02: the runner can't tell which is meant)."""
    if thread == planner.GENERAL:
        return None
    if milestone_file(repo, "cards", full_key(repo, thread)).is_file():
        return None
    kept = set()
    for path in (repo / ".softfield" / "cards").glob("*.md"):
        if thread in planner.merged_keys(path.read_text(encoding="utf-8")):
            try:
                kept.add(planner.thread_key(path.stem))
            except planner.PlannerError:  # a README
                continue
    return kept.pop() if len(kept) == 1 else None


# --- the files sent with a plant or a message (F268 D5, ADR 49 item 3) -------------------------

FILES = ".softfield/var/files"  # not in git; a folder in it per card, and `general`


@dataclass(frozen=True)
class Copies:
    """Where a pick's files are copied to, None with no backup folder set, and the run log's
    lines, which say when a copy wasn't made."""

    folder: Path | None
    log: list[str]


def _write_whole(path: Path, data: bytes) -> None:
    """Under a temporary name, then renamed: Dropbox only ever sees a finished file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f".{path.name}.part")
    try:
        part.write_bytes(data)
        os.replace(part, path)
    except OSError:
        part.unlink(missing_ok=True)
        raise


def write_files(
    repo: Path, conn: sqlite3.Connection, request_id: int, card: str
) -> list[dict[str, Any]]:
    """The files sent with a request, written as they came to ``card``'s folder: each one's id,
    name, size and path in the repo. The database still holds them until ``files_kept``, so a
    request that fails in between loses none. Their names were cleaned as they were stored
    (F268 D2)."""
    written: list[dict[str, Any]] = []
    try:
        for n, file in enumerate(metrics.request_files(conn, request_id), 1):
            if file["bytes"] is None:  # taken already; an empty file's are b""
                continue
            rel = f"{FILES}/{card}/{request_id}-{n}-{file['name']}"
            _write_whole(repo / rel, file["bytes"])
            written.append({key: file[key] for key in ("id", "name", "size")} | {"path": rel})
    except OSError:
        remove_files(repo, written)
        raise
    return written


def remove_files(repo: Path, written: Sequence[dict[str, Any]]) -> None:
    """The files ``write_files`` wrote for a request that then failed."""
    for file in written:
        (repo / file["path"]).unlink(missing_ok=True)


def files_kept(
    repo: Path,
    conn: sqlite3.Connection,
    written: Sequence[dict[str, Any]],
    card: str,
    copies: Copies,
) -> None:
    """The written files copied once to the backup folder, then out of the database. A copy that
    fails never fails the request: the log says it."""
    if not written:
        return
    whose = f"{planner.thread_name(card)}'s files"
    if copies.folder is None:
        copies.log.append(f"{whose}: no backup folder is set, so their copy there was skipped")
    else:
        try:
            for file in written:
                path = repo / file["path"]
                _write_whole(copies.folder / path.name, path.read_bytes())
        except OSError as exc:
            copies.log.append(f"{whose}: their backup copy failed ({exc})")
    for file in written:
        metrics.file_taken(conn, file["id"], file["path"])


def _plan_message(
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    row: sqlite3.Row,
    repo: Path | None = None,
    copies: Copies | None = None,
) -> str:
    """The owner's message on a thread (ADR 20 items 3 and 9): kept on the thread with its
    comments by point, and queued as its own ``planner`` row (ADR 22 item 1), or ``setup`` row
    on a project being set up (ADR 48 item 5); the thread's
    reply that waited for these answers is answered. Written on the thread of a card merged
    away (F107, 2026-10-13), it is the kept card's thread's: a job there could only answer
    that it has no card. ``repo`` and ``copies`` are given for the owner's own request, whose
    files go to its thread's folder first; a message the runner makes has none to take."""
    thread = planner.thread_key(row["subject"])
    text, comments = planner.message(_first_words(conn, project_id, thread, row))
    at = now.isoformat()
    sent_on = ""
    kept = None if repo is None else _kept_card(repo, thread)
    if repo is not None and copies is not None:
        written = write_files(repo, conn, row["id"], kept or thread)
        files_kept(repo, conn, written, kept or thread, copies)
    if kept is not None:
        name, there = planner.thread_name(thread), planner.thread_name(kept)
        old = metrics.planner_thread(conn, project_id, thread, at)
        pointer = (
            f"Your message went to {there}'s thread, where {name} was merged: /planning/{kept}"
        )
        metrics.add_planner_message(conn, old["id"], "lead", at, pointer)
        if old["archived"] is None:
            metrics.set_thread_archived(conn, old["id"], at, planner.APPROVED)
        _resolve_items(conn, project_id, now, [thread])
        sent_on = f" on {there}, where {name} was merged"
        thread = kept
    found = metrics.planner_thread(conn, project_id, thread, at)
    thread_id = found["id"]
    if found["archived"] is not None:  # the owner's message opens an archived thread again
        metrics.set_thread_archived(conn, thread_id, None)
    said = [{"n": n, "comment": comment} for n, comment in comments.items()]
    metrics.add_planner_message(conn, thread_id, "owner", at, text, points=said or None)
    subject = planner.row_subject(thread, row["id"])
    reason = f"your message on {planner.thread_name(thread)}"
    # a project being set up answers through its setup, not a planner (ADR 48 item 5), on its
    # first card's thread only: another card's message is a planner's, held until it joins (bug-66)
    first = thread == _setup_thread(conn, project_id)
    kind = dispatch.SETUP if first else planner.PLANNER
    metrics.queue_job(conn, project_id, kind, subject, reason, at)
    for item in metrics.open_owner_items(conn, project_id):
        if item["kind"] == planner.PLANNING and item["subject"] == thread:
            metrics.resolve_owner_item(conn, item["id"], at)
    return QUEUED_FOR_THE_LEAD + sent_on


def _setup_thread(conn: sqlite3.Connection, project_id: int) -> str | None:
    """The thread the project's setup answers on, while one started from the Projects page
    hasn't ended; None otherwise (``setup.setup_thread``)."""
    row = conn.execute("SELECT repo, paused FROM projects WHERE id = ?", (project_id,)).fetchone()
    return None if row is None else setup.setup_thread(row[0], row[1])


def _first_words(
    conn: sqlite3.Connection, project_id: int, thread: str, row: sqlite3.Row
) -> object:
    """A message's value, or "Plan this card." for a card's first message sent with no words
    (the box says the lead reads the card too; 2026-10-15). Written back on the request, so the
    planner job, which reads it again, reads the same."""
    try:
        planner.message(row["value"])
        return row["value"]
    except planner.EmptyMessage:
        found = metrics.find_thread(conn, project_id, thread)
        if thread == planner.GENERAL or (
            found is not None and metrics.planner_messages(conn, found["id"])
        ):
            raise
    words: dict[str, object] = {"text": planner.PLAN_THE_CARD, "comments": {}}
    if files := planner.file_ids(row["value"]):
        words["files"] = files
    value = json.dumps(words)
    metrics.change_request(conn, row["id"], value)
    return value


def _carry_on(
    conn: sqlite3.Connection, project_id: int, now: datetime, duplicate: str, kept: str, notes: str
) -> None:
    """f49-03 (the owner, 2026-10-13): after a merge the lead carries on on the kept card. The
    duplicate's notes are the kept thread's next message from the owner, queued for the lead
    as any message is, so the answer and the plan come there and no "go" is asked for."""
    said = f"From {planner.thread_name(duplicate)}, merged here:\n{notes}"
    _tell_the_lead(conn, project_id, now, kept, said)


def _tell_the_lead(
    conn: sqlite3.Connection, project_id: int, now: datetime, thread: str, said: str
) -> None:
    """``said`` as the thread's next message, queued for the lead as any message is."""
    value = json.dumps({"text": said, "comments": {}})
    at = now.isoformat()
    request_id = metrics.add_request(conn, project_id, PLAN_MESSAGE, thread, value, at)
    asked = metrics.find_request(conn, request_id)
    if asked is None:  # just written
        raise planner.PlannerError(f"the message for {planner.thread_name(thread)} is gone")
    metrics.finish_request(conn, request_id, at, _plan_message(conn, project_id, now, asked))


def _archive(
    conn: sqlite3.Connection, project_id: int, now: datetime, subject: object, value: object
) -> str:
    """Archive a thread, or open it again (the owner, 2026-10-07): an archived thread leaves the
    desk and its Needs-you item goes; the Planning page lists it under Archived."""
    thread = planner.thread_key(subject)
    name = planner.thread_name(thread)
    if value not in _SWITCHED:
        return f"archive is on or off, not {value!r}"
    found = metrics.find_thread(conn, project_id, thread)
    if found is None:
        return f"{name} has no thread to archive"
    at = now.isoformat()
    if value == "off":
        if found["archived"] is None:
            return f"{name} is not archived"
        metrics.set_thread_archived(conn, found["id"], None)
        return f"{name} is open again"
    if found["archived"] is not None:
        return f"{name} is archived already"
    metrics.set_thread_archived(conn, found["id"], at, BY_YOU)
    _resolve_items(conn, project_id, now, [thread])
    return f"archived {name}"


def _star(repo: Path, conn: sqlite3.Connection, project_id: int, row: sqlite3.Row) -> str:
    """Star a card's thread, or unstar it (F333 D1, D3): starred holds when the owner asked,
    and its replies go first among the replies (`dispatch.plan`). A card with no thread yet
    gets one, as a plant's does; a card the project doesn't have is refused."""
    subject, value = row["subject"], row["value"]
    if value not in _SWITCHED:
        return f"star is on or off, not {value!r}"
    thread = planner.thread_key(subject)
    name = planner.thread_name(thread)
    if thread == planner.GENERAL:
        return "only a card's thread is starred, not the general one"
    if not milestone_file(repo, "cards", full_key(repo, thread)).is_file():
        return f"this project has no card {name}"
    found = metrics.find_thread(conn, project_id, thread)
    if value == "off":
        if found is None or found["starred"] is None:
            return f"{name} is not starred"
        metrics.set_thread_starred(conn, found["id"], None)
        return f"unstarred {name}"
    if found is not None and found["starred"] is not None:
        return f"{name} is starred already"
    asked = str(row["created"])
    found = metrics.planner_thread(conn, project_id, thread, asked)
    metrics.set_thread_starred(conn, found["id"], asked)
    return f"starred {name}"


def _send_back(conn: sqlite3.Connection, project_id: int, now: datetime, row: sqlite3.Row) -> str:
    """The owner's comments on a proposal's key points (f6 D1): they become a ``plan_message``
    on its thread, finished at once, so the lead revises it on its next job. With ``approve``, on
    a plan, a mock-up or a replan, the message keeps it: the runner approves the plan after the
    reply (ADR 67). On any other proposal it is a plain send-back (item 5)."""
    thread, wanted = planner.proposal_of(row["subject"])
    text, comments = planner.message(row["value"])
    proposal = metrics.find_proposal(conn, project_id, thread, wanted)
    if proposal is None:
        raise planner.PlannerError(f"{planner.thread_name(thread)} has no proposal {wanted}")
    approved = planner.approves(row["value"]) and proposal.get("kind") in planner.NOTED_KINDS
    words: dict[str, object] = {
        "text": planner.sent_back(proposal, text, comments, approved=approved),
        "comments": {},
    }
    if approved:
        words[planner.APPROVE] = True
    said = json.dumps(words)
    at = now.isoformat()
    request_id = metrics.add_request(conn, project_id, PLAN_MESSAGE, thread, said, at)
    message = metrics.find_request(conn, request_id)
    if message is None:  # just written
        raise planner.PlannerError(f"the message for {planner.thread_name(thread)} is gone")
    result = _plan_message(conn, project_id, now, message)
    metrics.finish_request(conn, request_id, at, result)
    return result


def _resolve_items(
    conn: sqlite3.Connection, project_id: int, now: datetime, threads: list[str]
) -> None:
    """The threads' planning items answered: they leave Needs you."""
    for item in metrics.open_owner_items(conn, project_id):
        if item["kind"] == planner.PLANNING and item["subject"] in threads:
            metrics.resolve_owner_item(conn, item["id"], now.isoformat())


def _replies_queued(conn: sqlite3.Connection, project_id: int, thread: str) -> list[sqlite3.Row]:
    """The ``planner`` jobs about the thread still in the queue (``planner.row_subject``)."""
    return [
        row
        for row in metrics.open_jobs(conn, project_id)
        if row["kind"] == planner.PLANNER and str(row["subject"]).rpartition("#")[0] == thread
    ]


def _settled(
    proposal: dict[str, object], card: str, asked: list[sqlite3.Row], known: set[str]
) -> bool:
    """Approved or rejected by the owner (or applied), or a merge one of whose cards has left
    main."""
    if planner.proposal_state(proposal, card, asked) in (planner.APPROVED, planner.REJECTED):
        return True
    if proposal.get("kind") != planner.MERGE:
        return False
    try:
        return not set(planner.merge_cards(proposal)) <= known
    except planner.PlannerError:
        return False


def _close_if_settled(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    thread: str,
    result: str,
    value: object = None,
) -> None:
    """F31 D1: once every proposal of the thread's latest set is settled (approved, or a merge
    whose card has left main), one lead line says so and the thread is archived as approved,
    its item resolved. A thread with no proposals, or one still open, stays. ``value``, the
    request's, tells how it was approved: "on its own" for a plan planted to build (ADR 57
    item 4), "with your note" for one approved with a note (ADR 67 item 6)."""
    found = metrics.find_thread(conn, project_id, thread)
    if found is None or found["archived"] is not None:
        return
    listed, asked = _latest(conn, project_id, found["id"])
    known = planner.cards(repo)
    if not listed or not all(_settled(p, thread, asked, known) for p in listed):
        return
    at = now.isoformat()
    states = [planner.proposal_state(p, thread, asked) for p in listed]
    if all(state == planner.REJECTED for state in states):  # nothing taken: won't do
        why, line = (
            planner.REJECTED,
            f"Rejected by the owner on {now.astimezone().date().isoformat()}: won't do",
        )
    else:  # a reject that closes a thread with approvals isn't called one
        said = "Settled" if result.startswith(planner.REJECTED) else "Approved"
        by = _APPROVED_BY.get(str(value), "by the owner")
        why, line = (
            planner.APPROVED,
            f"{said} {by} on {now.astimezone().date().isoformat()}: {result}",
        )
    metrics.add_planner_message(conn, found["id"], "lead", at, line)
    metrics.set_thread_archived(conn, found["id"], at, why)
    _resolve_items(conn, project_id, now, [thread])


def _close_at_signoff(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    thread: str,
    pressed: datetime,
) -> None:
    """F481 D1, D2: once the owner's Sign off, pressed at ``pressed``, is applied, the card's
    thread is archived as signed off and its item resolved, with no line added, unless
    something in it waits for them: the last message isn't the lead's, was written after the
    press, or is a job's reply that couldn't be read; it asks a question; a ``planner`` job
    about the thread is queued; or a proposal of the latest set isn't settled."""
    found = metrics.find_thread(conn, project_id, thread)
    if found is None or found["archived"] is not None:
        return
    said = metrics.planner_messages(conn, found["id"])
    if not said or said[-1]["author"] != "lead":
        return
    last = said[-1]
    unread = last["job_id"] is not None and last["points"] is None
    if unread or datetime.fromisoformat(last["at"]) > pressed:
        return
    points = json.loads(last["points"] or "[]")
    if any(isinstance(p, dict) and p.get("outcome") == "question" for p in points):
        return
    if _replies_queued(conn, project_id, thread):
        return
    listed, asked = _latest(conn, project_id, found["id"])
    known = planner.cards(repo)
    if not all(_settled(p, thread, asked, known) for p in listed):
        return
    metrics.set_thread_archived(conn, found["id"], now.isoformat(), SIGNED_OFF)
    _resolve_items(conn, project_id, now, [thread])


type Asked = Sequence[tuple[datetime, sqlite3.Row]]


def read_asked(conn: sqlite3.Connection, project_id: int) -> list[tuple[datetime, sqlite3.Row]]:
    """The project's requests, oldest first, each with when it was made, parsed once: a page
    reads them once and hands them to whatever asks about them (F324 D4)."""
    rows = conn.execute(
        "SELECT * FROM owner_requests WHERE project_id = ? ORDER BY id", (project_id,)
    ).fetchall()
    return [(datetime.fromisoformat(r["created"]), r) for r in rows]


def _latest(
    conn: sqlite3.Connection, project_id: int, thread_id: int, requests: Asked | None = None
) -> tuple[list[dict[str, object]], list[sqlite3.Row]]:
    """The proposals of the thread's latest lead message that lists some, and the owner's
    requests made since it, out of ``requests`` (``read_asked``; read here when None)."""
    lead = [
        m
        for m in metrics.planner_messages(conn, thread_id)
        if m["author"] == "lead" and m["proposals"] not in (None, "", "[]")
    ]
    if not lead:
        return [], []
    since = datetime.fromisoformat(lead[-1]["at"])
    listed = [p for p in json.loads(lead[-1]["proposals"]) if isinstance(p, dict) and p.get("id")]
    if requests is None:
        requests = read_asked(conn, project_id)
    return listed, [r for created, r in requests if created >= since]


def _rejected(conn: sqlite3.Connection, project_id: int, thread: str) -> set[object]:
    """The ids of the thread's latest proposals the owner rejected (F31 D2)."""
    found = metrics.find_thread(conn, project_id, thread)
    if found is None:
        return set()
    listed, asked = _latest(conn, project_id, found["id"])
    return {p["id"] for p in listed if planner.proposal_state(p, thread, asked) == planner.REJECTED}
