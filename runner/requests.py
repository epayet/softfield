"""The owner's requests from the dashboard (ADR 18 item 2, f5 D1 and D2).

The dashboard only writes a request row. The runner applies it, with the code of its console
command: at each pick, while a wait for the owner's 25% or their resume sleeps
(`take_switches`), and at the start of every ``runner`` command while no run is live. Each
request is finished once, with its result or its error, and never retried. Git and .softfield/tasks/
keep one writer, and the run state.json, whose reserve switches (ADR 22 item 4) and pause
(item 5) the requests set.
"""

import json
import re
import sqlite3
import tempfile
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import NamedTuple

import yaml

from runner import (
    config,
    developer_job,
    dispatch,
    loop,
    memory,
    metrics,
    milestone,
    notify,
    order,
    owner,
    planner,
    planner_job,
    session,
    setup,
    stacks,
)
from runner.agents import Agent
from runner.config import project_name
from runner.gitops import Git, GitError, with_trailers
from runner.state import State
from runner.tasks import (
    BUGS,
    LATER,
    TaskError,
    carry_footers,
    full_key,
    milestone_arg,
    milestone_file,
    milestone_key,
    milestone_order,
    parse_task,
    preflight,
    short_key,
    split_frontmatter,
)

SIGNOFF = "signoff"  # subject: the milestone key
RESERVE = "reserve"  # subject: week, five_hour or a card's short key; value: on or off (f8 D4)
QUEUE = "queue"  # subject: the ticket id, in later/ or blocked/ (F106 D3)
# subject: a blocked ticket's id, moved to later/ (F106 D3); or a card's short key with the
SET_ASIDE = "set_aside"  # value ROUND: its tickets not yet started all move there (F65 D6)
ROUND = "round"
PLAN_MESSAGE = planner.PLAN_MESSAGE  # subject: the thread; value: {text, comments} (f6 D1)
SEND_BACK = "send_back"  # subject: <thread>/<proposal id>; value: {text, comments}
ACCEPT_ADR = "accept_adr"  # subject: the card; value: the ADR's number
APPROVE_PLAN = planner.APPROVE_PLAN  # subject: the thread; its plan and its merges (f6-12)
FIRST = "first"  # an approval's value: the card also goes first, in the fast lane (F224)
# an approval's value: the runner's own, for a plan planted to build (ADR 57)
BUILD = planner.BUILD
# the same for a plan planted to build in the fast lane: approved as FIRST (ADR 62, F380 D4)
BUILD_FIRST = planner.BUILD_FIRST
BUILT = "Approved on its own: you planted it to build"  # the thread's runner line (F321 D4)
# how `_close_if_settled`'s line on a thread opens: the runner's note, stored as the lead's
SETTLED_NOTE = re.compile(r"(?:Approved|Settled|Rejected) (?:by the owner|on its own) on \d{4}-")
IN_THE_LANE = "; in the fast lane"  # what follows BUILT for a BUILD_FIRST (F380 D4)
_GOES_FIRST = " goes first on the board, in the fast lane"  # an approval FIRST's last words
# a plant's result when it asked for the lane with neither ask nor build (ADR 62 item 4)
LANE_LEFT_OUT = "the fast lane left out: it is for Ask the lead or Build"
# value: {title, thoughts}; or subject: <thread>/<seed id> (an area sent is ignored)
PLANT = "plant"
# subject: a memory suggestion's id; value: {keep, verb, scope, text, old} (F180 D3)
REMEMBER = memory.REMEMBER
# subject: a memory file's key (`memory.editable`); value: {text, base}, the file whole (F401 D2)
SAVE_MEMORY = memory.SAVE_MEMORY
DROP_SEED = "drop_seed"  # subject: the idea card's short key; no value (f6-17)
SPLIT = "split"  # subject: a merged-away card's short key; value: the card it joined (F311 D2)
ARCHIVE = "archive"  # subject: the thread; value: on or off (the owner, 2026-10-07)
STAR = "star"  # subject: the card's short key; value: on or off (F333 D3)
PAUSE = "pause"  # no subject, no value (f5-18); the runner's usage event while it holds too
RESUME = "resume"
DISMISS = "dismiss"  # subject: a refused request's id; no value (F31 D9)
READ_REPORT = "read_report"  # subject: a weekly report's Monday; no value (F59 D14)
REJECT = "reject"  # subject: <thread>/<proposal id>; no value: won't do (F31 D2)
# subject: a review's idea's id; value: {text, why}: the owner doesn't want it (F357 D1)
TURN_DOWN, TURNED_DOWN = "turn_down", "turned down"  # the kind, and its result when it worked
# subject: an open plant's or plan_message's request id; value: its new words, or {cancel: true}
CHANGE = "change"  # (F14 D1)
# no subject; value: a JSON list, the open cards' short keys and bug ticket ids in the board's
REORDER = "reorder"  # order (F15 D3)
PROJECT_ORDER = "project_order"  # value: a JSON list of project names, first first (ADR 30)
# no subject, no value, on the project's own row: its tickets wait, its planning goes (F124 D3)
PAUSE_PROJECT, RESUME_PROJECT = session.PAUSE_PROJECT, session.RESUME_PROJECT
# the same, held as a pause holds and off the picker (F262 D1)
ARCHIVE_PROJECT = "archive_project"
UNARCHIVE_PROJECT = "unarchive_project"
FORGET_PROJECT = "forget_project"  # an archived project leaves every list; nothing is deleted
# on Softfield's own row; value: {name, idea, built_with, app} (F122 D2, ADR 48 item 1)
NEW_PROJECT = "new_project"
# subject: a milestone whose review stopped; no value: it runs again from round 1 (F97, 2026-11-24)
REVIEW_AGAIN = "review_again"
# subject: the in-flight job's key, no value (F381 D1). Taken while the job runs, by the run's
# heartbeat (`session.take_skips`); one still open at a pick finds no job in hand
SKIP = session.SKIP
# subject: a queue row's key (`dispatch.line_key`), no value (F415 D1): that row goes next, once.
# The run's heartbeat stops the job in hand for it and the pick that starts its row answers it
# (`loop.project_round`), so `apply_requests` leaves it open
RUN_NOW = session.RUN_NOW
_STATE_ONLY = (RESERVE, PAUSE, RESUME)  # they change state.json alone: a wait takes them
_APPROVALS = (ACCEPT_ADR, APPROVE_PLAN)  # they commit on main: the only way drafts reach it
_COMMITS = (
    SIGNOFF,
    QUEUE,
    SET_ASIDE,
    PLANT,
    DROP_SEED,
    SPLIT,
    REORDER,
    REJECT,
    REMEMBER,
    SAVE_MEMORY,
    *_APPROVALS,
)
_PROPOSAL_ID_RE = re.compile(r"[\w.-]{1,64}")
_SWITCHED = ("on", "off")
QUEUED_FOR_THE_LEAD = "queued for the lead"
# f6-18's ``priority`` request, gone with the number (ADR 45): one still waiting is refused
_RETIRED_PRIORITY = "priority"
NO_PRIORITY = "there is no priority any more: the board orders the work, so move it on the board"
_PLAIN = ("100644", "100755", "000000")  # a draft's mode: a file, or none (deleted)
_MAX_DIFF = 1000  # parse_task needs one; pre-flight doesn't read it
# The kinds that carry the owner's words (F31 D9). Their value may name, as `again`, the refused
# request Try again sent anew (F48 D2): the desk reads it, the runner doesn't.
WORDS = (PLANT, PLAN_MESSAGE, SEND_BACK)
_MAX_REQUEST_ID = 12
BY_YOU = "by you"  # the owner's own Archive; F31 D1's is planner.APPROVED
CANCELLED_BY_YOU = "cancelled by you"  # a plant or a message a change cancelled (F14 D2)
CANCELLED, CHANGED, TOO_LATE = "cancelled", "changed", "too late: already "  # a change's results
# Each one's result when it worked (F6 D1's table): any other is a refusal. A change that is an
# edit carries the owner's words too (f14-04), its own kind beside WORDS: no retry names one.
_WORKED = {
    PLANT: "planted ",
    PLAN_MESSAGE: QUEUED_FOR_THE_LEAD,
    SEND_BACK: QUEUED_FOR_THE_LEAD,
    CHANGE: CHANGED,
    NEW_PROJECT: "set up in ",  # its idea is the owner's words too (F122 review)
    SAVE_MEMORY: memory.SAVED,  # the file's text is theirs (F401 D5)
}
# What a change may change (F14 D3): each one's word for taken, and the keys its words are under
_CHANGEABLE = {PLANT: "planted", PLAN_MESSAGE: "sent"}
_WORD_KEYS = {PLANT: ("title", "thoughts", "text"), PLAN_MESSAGE: ("text", "comments")}
_CHANGE_VALUE = 'a change is JSON with the new words, or {"cancel": true}'

type _Row = sqlite3.Row | Mapping[str, object]


def _what(row: sqlite3.Row) -> str:
    """A request in a console line: ``signoff f4-always-on``, ``reserve week``; an idea's
    ``plant`` alone, its words being the owner's to read on the card."""
    if row["kind"] == PLANT and not row["subject"]:
        return PLANT
    # its value is the whole board, every project, or the owner's idea
    if row["kind"] in (REORDER, PROJECT_ORDER, NEW_PROJECT):
        return str(row["kind"])
    if row["kind"] in (CHANGE, SAVE_MEMORY):  # its value is the owner's words too
        return " ".join(filter(None, [row["kind"], row["subject"]]))
    return " ".join(str(part) for part in (row["kind"], row["subject"] or row["value"]) if part)


def _switch(
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    switch: object,
    value: object,
) -> str:
    """A reserve switch turned on (for 24 hours) or off; the items the owner acted on are
    answered: the switch's own lapse item and, when on, the tickets parked for it."""
    if switch not in session.SWITCHES:
        return f"a reserve switch is {' or '.join(session.SWITCHES)}, not {switch!r}"
    if value not in _SWITCHED:
        return f"a reserve switch is turned on or off, not {value!r}"
    name, on = str(switch), value == "on"
    parked = session.FIVE_HOUR_KIND if name == session.FIVE_HOUR else session.RESERVE_KIND
    for row in metrics.open_owner_items(conn, project_id):
        kind, subject = row["kind"], row["subject"]
        lapsed = kind == session.RESERVE_KIND and subject == name
        waiting = on and kind == parked and subject not in session.SWITCHES
        if lapsed or waiting:
            metrics.resolve_owner_item(conn, row["id"], now.isoformat())
    return f"Claude's reserve: {session.set_switch(state, name, on, now)}"


SENT_SINCE = "a newer pause or resume was sent since"


def _pause(conn: sqlite3.Connection, state: State, now: datetime, kind: str) -> str:
    """The owner pauses the factory, or resumes it (ADR 22 item 5): the pick takes nothing
    while ``state`` holds the pause. The hold is a ``pause`` usage event from when it took to
    the resume, open meanwhile: what clogged the line counts it as stopped for the owner.
    The pause is the factory's: an open event, from any project's request, is the one there is
    (2026-11-18: the top bar sends it with the project on screen)."""
    since = metrics.open_pause(conn) or state.owner_pause
    if kind == PAUSE:
        if since is not None:
            state.owner_pause = since
            return f"already paused, since {datetime.fromisoformat(since).astimezone():%H:%M}"
        state.owner_pause = now.isoformat()
        metrics.add_usage_event(conn, session.RUNNER_AGENT, state.owner_pause, PAUSE)
        return "paused: nothing runs until you resume"
    if since is None:
        return "not paused"
    state.owner_pause = None
    metrics.add_usage_event(conn, session.RUNNER_AGENT, since, PAUSE, resets_at=now.isoformat())
    return "resumed"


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


def _plan_message(
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    row: sqlite3.Row,
    repo: Path | None = None,
) -> str:
    """The owner's message on a thread (ADR 20 items 3 and 9): kept on the thread with its
    comments by point, and queued as its own ``planner`` row (ADR 22 item 1), or ``setup`` row
    on a project being set up (ADR 48 item 5); the thread's
    reply that waited for these answers is answered. Written on the thread of a card merged
    away (F107, 2026-10-13), it is the kept card's thread's: a job there could only answer
    that it has no card."""
    thread = planner.thread_key(row["subject"])
    text, comments = planner.message(_first_words(conn, project_id, thread, row))
    at = now.isoformat()
    sent_on = ""
    if repo is not None and (kept := _kept_card(repo, thread)) is not None:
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
    value = json.dumps({"text": planner.PLAN_THE_CARD, "comments": {}})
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
    on its thread, finished at once, so the lead revises it on its next job."""
    thread, wanted = planner.proposal_of(row["subject"])
    text, comments = planner.message(row["value"])
    proposal = metrics.find_proposal(conn, project_id, thread, wanted)
    if proposal is None:
        raise planner.PlannerError(f"{planner.thread_name(thread)} has no proposal {wanted}")
    said = json.dumps({"text": planner.sent_back(proposal, text, comments), "comments": {}})
    at = now.isoformat()
    request_id = metrics.add_request(conn, project_id, PLAN_MESSAGE, thread, said, at)
    message = metrics.find_request(conn, request_id)
    if message is None:  # just written
        raise planner.PlannerError(f"the message for {planner.thread_name(thread)} is gone")
    result = _plan_message(conn, project_id, now, message)
    metrics.finish_request(conn, request_id, at, result)
    return result


# --- approvals: the card's drafts reach main only here (ADR 20 items 6 and 7, f6 D4) ---------


def _has_branch(git: Git, branch: str) -> bool:
    return bool(git.run("branch", "--list", branch).strip())


def _undo(git: Git, *made: Path | None) -> None:
    """Main as it was before an approval that failed: it was clean (``_waits``). ``made``, the
    files it wrote that main hadn't, which the reset leaves (untracked)."""
    git.run("reset", "-q", "--hard", "HEAD")
    Path(git.repo, git.run("rev-parse", "--git-path", "SQUASH_MSG").strip()).unlink(missing_ok=True)
    for path in made:
        if path is not None:
            path.unlink(missing_ok=True)


def _drafts(git: Git, branch: str) -> list[tuple[str, str]]:
    """Each path approving the plan branch changes, with its mode there (``planner.plan_range``)."""
    changes = []
    span = planner.plan_range(Path(git.repo), branch)
    for line in git.run("diff", "--raw", "--no-renames", *span).splitlines():
        meta, _, path = line.partition("\t")
        changes.append((meta.split()[1], path))
    return changes


_OUTSIDE = "outside docs/, .softfield/cards/, .softfield/adr/ and .softfield/tasks/later/"
_BUILDING = "building"  # a card's state while its tickets run (f5 D4): a plan keeps it
_PLANNING = "planning"  # a card's state while its first plan is drafted


def _why_not_blocked(path: str, mode: str, card: str, replan: bool, placed: set[str]) -> str:
    """Why the plan branch may not change a blocked ticket: a ``replan`` only removes its card's,
    written again in .softfield/tasks/ready/ or .softfield/tasks/later/ (ADR 29 item 3)."""
    if not planner.is_ready_ticket(path, card, planner.BLOCKED_DIR):
        return "another card's blocked ticket"
    if not replan:
        return "a blocked ticket only a replan brings back"
    if mode != "000000":
        return "a blocked ticket edited but left in .softfield/tasks/blocked/"
    return "" if Path(path).name in placed else "a blocked ticket removed and put nowhere"


def _why_not(
    path: str,
    mode: str,
    card: str,
    replan: bool,
    running: str | None,
    later: set[str],
    placed: set[str],
) -> str | None:
    """Why the plan branch may not change ``path``: a draft may change, and a ``replan`` its
    card's ready tickets too (f6-13), but not the running one, and one it removes only to set
    it aside in .softfield/tasks/later/; its card's blocked ones only to bring them back to one of
    the ``placed`` names, in ready/ or later/ (``_why_not_blocked``)."""
    if planner.is_draft(path):
        return None
    if path.startswith(planner.BLOCKED_DIR):
        return _why_not_blocked(path, mode, card, replan, placed) or None
    if not path.startswith(planner.READY_DIR):
        return _OUTSIDE
    if not planner.is_draft(path, card):
        return "another milestone's ticket"
    if not replan:
        return "a ready ticket only a replan changes"
    name = Path(path).name
    if name.removesuffix(".md") == running:
        return "the running ticket"
    if mode == "000000" and name not in later:
        return "a ready ticket removed, not set aside in .softfield/tasks/later/"
    return None


def _outside(
    branch: str, changes: list[tuple[str, str]], card: str, replan: bool, running: str | None
) -> str | None:
    """Why the branch can't be merged, if it changes more than it may (``_why_not``), or as
    other than plain files (a link would lead an edit out of them)."""
    later = {
        Path(path).name
        for mode, path in changes
        if path.startswith(f".softfield/tasks/{LATER}/") and mode != "000000"
    }
    placed = later | {
        Path(path).name
        for mode, path in changes
        if path.startswith(planner.READY_DIR) and mode != "000000"
    }
    stray: dict[str, list[str]] = {}
    for mode, path in changes:
        if (why := _why_not(path, mode, card, replan, running, later, placed)) is not None:
            stray.setdefault(why, []).append(path)
    if stray:  # the first reason found, with every path it holds for
        why, paths = next(iter(stray.items()))
        return f"{branch} changes {', '.join(paths)}, {why}: not approved"
    links = [path for mode, path in changes if mode not in _PLAIN]
    if links:
        return f"{branch} changes {', '.join(links)}, not a plain file: not approved"
    return None


_ADR_STATUS_RE = re.compile(r"^- \*\*Status:\*\*.*$", re.MULTILINE)  # as owner.decide_adr
_CARD_DOC_RE = re.compile(r"\.softfield/cards/[^/]+\.md")


def _owners_mark(path: str, before: str | None, after: str | None) -> bool:
    """Whether a draft sets what only the owner sets: an ADR's status (a new ADR may only be
    Proposed; ``accept_adr``), or a card's sign-off (``signoff``)."""
    if path.startswith(".softfield/adr/"):
        status = [_ADR_STATUS_RE.search(t or "") for t in (before, after)]
        was, now = (m[0] if m else None for m in status)
        return was != now and not (before is None and planner.is_proposed(after or ""))
    if _CARD_DOC_RE.fullmatch(path) and after is not None:
        done = [
            t is not None and milestone.card(Path(path).stem, t).state == "done"
            for t in (before, after)
        ]
        return done[1] and not done[0]
    return False


def _owners_marks(git: Git, branch: str, changes: list[tuple[str, str]]) -> str | None:
    """Why the branch can't be merged, if a draft sets what only the owner sets."""
    marked = []
    # the merged tree: a file main renamed is at its new name there, and not on the branch
    source = planner.merged_tree(Path(git.repo), branch) or branch
    for mode, path in changes:
        on_main = Path(git.repo, path)
        before = on_main.read_text(encoding="utf-8") if on_main.is_file() else None
        after = None if mode == "000000" else git.run("show", f"{source}:{path}")
        if _owners_mark(path, before, after):
            marked.append(path)
    if not marked:
        return None
    said = ", ".join(marked)
    return f"{branch} changes {said}, which only the owner sets (accept_adr, signoff): not approved"


def _proposed(repo: Path, number: int) -> bool:
    found = sorted((repo / ".softfield" / "adr").glob(f"{number:02d}-*.md"))
    return bool(found) and planner.is_proposed(found[0].read_text(encoding="utf-8"))


def _proposed_adrs(repo: Path, changes: list[tuple[str, str]]) -> list[int]:
    """The numbers of the ADRs in ``changes`` (the ones a branch drafted, new to main) that are
    still Proposed on the merged tree: a failed accept must not let their plan merge (F51 D3)."""
    found = []
    for mode, path in changes:
        name = re.fullmatch(r"\.softfield/adr/(\d+)-[^/]+\.md", path)
        file = repo / path
        if (
            name
            and mode != "000000"
            and file.is_file()
            and planner.is_proposed(file.read_text(encoding="utf-8"))
        ):
            found.append(int(name[1]))
    return sorted(found)


def ticket_problems(repo: Path, tickets: list[str]) -> list[str]:
    """Each merged ticket's pre-flight problems, and an ADR it relies on that is still
    Proposed, by ticket: one in .softfield/tasks/later/ to be queued, or a ready one a replan
    changed.
    """
    problems = []
    for rel in tickets:
        path = repo / rel
        try:
            task = parse_task(path, _MAX_DIFF)
        except (ValueError, yaml.YAMLError, OSError) as exc:  # TaskError, or one that won't read
            problems.append(f"{path.stem}: {exc}")
            continue
        found = preflight(task, repo)
        elsewhere = [
            p.parent.name
            for p in (repo / ".softfield" / "tasks").glob(f"*/{task.id}.md")
            if p.parent.name not in (LATER, path.parent.name)
        ]
        found += [f"already in .softfield/tasks/{folder}/" for folder in sorted(elsewhere)]
        adrs = planner.named_adrs(path.read_text(encoding="utf-8"))
        found += [
            f"relies on ADR {n}, still Proposed: accept it first"
            for n in sorted(adrs)
            if _proposed(repo, n)
        ]
        problems += [f"{task.id}: {problem}" for problem in found]
    return problems


def _merges(proposals: list[dict[str, object]]) -> list[tuple[str, str]]:
    """The ``merge`` proposals among the thread's open ones: each duplicate and the card it
    joins."""
    return [
        planner.merge_cards(proposal)
        for proposal in proposals
        if proposal.get("kind") == planner.MERGE and not proposal.get(planner.APPLIED)
    ]


class _Moved(NamedTuple):
    """What a merge moved: the duplicate's notes, what the kept thread's line says of it (the
    lead's summary, else its title), and its thread's export when the merge made the file."""

    notes: str
    said: str
    made: Path | None


def _summary(proposal: Mapping[str, object]) -> str | None:
    """A ``merge``'s summary of the duplicate's thread (F49 D3), when it gives one."""
    summary = proposal.get("summary")
    return summary.strip() or None if isinstance(summary, str) else None


def _merge(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    duplicate: str,
    kept: str,
    by: str = "owner",
    summary: str | None = None,
) -> _Moved:
    """The duplicate's notes appended to the kept card's Notes, saying where they came from,
    then the lead's ``summary`` of its thread (F49 D3); its doc removed (``git rm``) and its
    thread exported to .softfield/planning/ (F49 D4), for the merge's one commit. A card with
    tickets isn't merged away: they would be left without their milestone."""
    names = (planner.thread_name(duplicate), planner.thread_name(kept))
    docs = [milestone_file(repo, "cards", full_key(repo, key)) for key in (duplicate, kept)]
    for name, path in zip(names, docs, strict=True):
        if not path.is_file():
            raise planner.PlannerError(f"{name} has no card in .softfield/cards/: not merged")
    tickets = sorted(
        p.relative_to(repo).as_posix() for p in repo.glob(f".softfield/tasks/*/{duplicate}-*.md")
    )
    if tickets:
        raise planner.PlannerError(
            f"{names[0]} has tickets ({', '.join(tickets)}): it can't be merged away"
        )
    text = docs[0].read_text(encoding="utf-8")
    title = milestone.milestone_doc(text).get("title") or duplicate
    source = (
        f"From {names[0]}: {title} (merged by the {by} on {now.astimezone().date().isoformat()})"
    )
    doc = docs[1].read_text(encoding="utf-8")
    notes = planner.card_notes(text)
    docs[1].write_text(planner.merged_card(doc, notes, source, summary=summary), "utf-8")
    Git(repo).run("rm", "-q", "--", docs[0].relative_to(repo).as_posix())
    made = _export(repo, conn, project_id, duplicate, docs[0].stem, title, into=names[1])
    return _Moved(notes, summary or title, made)


def _merged(
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    merges: list[tuple[str, str, str]],
    by: str = "owner",
) -> None:
    """Each merged card's thread points to the kept card's, and it leaves the board; the kept
    card's thread says what was merged (each merge's duplicate, kept card and what ``_merge``
    said of it), and its next job reads the duplicate's thread (F49 D4). When the owner
    approved the merge, the thread is archived and its item answered: they have seen it. When
    the lead merged on its own (F49 D1), the thread stays on the desk until the owner reads the
    reply: F63, F64 and F65's answers were archived unseen (2026-10-08)."""
    at = now.isoformat()
    for duplicate, kept, said in merges:
        metrics.remove_cards(conn, project_id, gone=duplicate)
        name, there = planner.thread_name(duplicate), planner.thread_name(kept)
        text = (
            f"The {by} merged {name} into {there}: its notes are on {there}'s card now. "
            f"The conversation goes on on {there}'s thread: /planning/{kept}"
        )
        thread_id = metrics.planner_thread(conn, project_id, duplicate, at)["id"]
        metrics.add_planner_message(conn, thread_id, "lead", at, text)
        if by == "owner":  # a message from the owner opens it again
            metrics.set_thread_archived(conn, thread_id, at, planner.APPROVED)
        kept_id = metrics.planner_thread(conn, project_id, kept, at)["id"]
        metrics.add_planner_message(conn, kept_id, "lead", at, f"Merged {name} here: {said}")
        unread = metrics.unread_merges(conn, kept_id)
        if duplicate not in unread:
            metrics.set_unread_merges(conn, kept_id, [*unread, duplicate])
    if by == "owner":
        _resolve_items(conn, project_id, now, [d for d, _, _ in merges])


def _resolve_items(
    conn: sqlite3.Connection, project_id: int, now: datetime, threads: list[str]
) -> None:
    """The threads' planning items answered: they leave Needs you."""
    for item in metrics.open_owner_items(conn, project_id):
        if item["kind"] == planner.PLANNING and item["subject"] in threads:
            metrics.resolve_owner_item(conn, item["id"], now.isoformat())


def auto_merge(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    proposal: Mapping[str, object],
    thread: str | None = None,
    by: Agent | None = None,
) -> str | None:
    """F49 D1, D2: a planner reply's ``merge``, applied by the runner straight after the job,
    in one commit on main by the lead, co-authored ``by`` the agent the job ran on. None when it
    is applied (or its duplicate is gone already); otherwise why not, main unchanged, and the
    proposal waits for the owner. The lead then carries on on the kept card (f49-03), unless
    ``thread``, the reply's, is it."""
    try:
        duplicate, kept = planner.merge_cards(proposal)
    except planner.PlannerError as exc:
        return str(exc)
    if not milestone_file(repo, "cards", full_key(repo, duplicate)).is_file():
        return None
    git = Git(repo)
    name = planner.thread_name(duplicate)
    branch = planner.plan_branch(duplicate)
    if branch is not None and _has_branch(git, branch) and _drafts(git, branch):
        return f"{name} has drafts on {branch}"
    moved: _Moved | None = None
    try:
        moved = _merge(
            repo, conn, project_id, now, duplicate, kept, by="lead", summary=_summary(proposal)
        )
        message = f"{name} merged into {planner.thread_name(kept)}"
        git.commit_all(with_trailers(message, by=by, agent=session.CLAUDE_HEADLESS_AGENT))
    except planner.PlannerError as exc:
        _undo(git, None if moved is None else moved.made)
        return str(exc)
    except Exception:
        _undo(git, None if moved is None else moved.made)
        raise
    _merged(conn, project_id, now, [(duplicate, kept, moved.said)], by="lead")
    if kept != thread:
        _carry_on(conn, project_id, now, duplicate, kept, moved.notes)
    return None


def _ready_changes(
    repo: Path, changes: list[tuple[str, str]]
) -> tuple[list[str], list[str], list[str]]:
    """A replan's ready tickets, by path, read before the merge while main is checked out: those it
    adds, changes, and sets aside (removed from .softfield/tasks/ready/: ``_outside`` has checked
    each
    goes to .softfield/tasks/later/)."""
    added: list[str] = []
    changed: list[str] = []
    aside: list[str] = []
    for mode, path in sorted(changes, key=lambda change: change[1]):
        if not path.startswith(planner.READY_DIR):
            continue
        if mode == "000000":
            aside.append(path)
        elif (repo / path).is_file():
            changed.append(path)
        else:
            added.append(path)
    return added, changed, aside


def _brought_back(repo: Path, changes: list[tuple[str, str]], card: str) -> dict[str, str]:
    """A replan's blocked tickets brought back (ADR 29 item 3), read while main is checked out:
    each of ``card``'s tickets in .softfield/tasks/blocked/ on main, by path, to the path the branch
    wrote it at again, in .softfield/tasks/ready/ or .softfield/tasks/later/."""
    placed = {
        Path(path).name: path
        for mode, path in changes
        if path.startswith((planner.READY_DIR, f".softfield/tasks/{LATER}/")) and mode != "000000"
    }
    brought = {}
    for found in sorted((repo / planner.BLOCKED_DIR).glob(f"{card}-*.md")):
        rel = found.relative_to(repo).as_posix()
        if planner.is_ready_ticket(rel, card, planner.BLOCKED_DIR) and found.name in placed:
            brought[rel] = placed[found.name]
    return brought


def _unblock(git: Git, brought: Mapping[str, str]) -> None:
    """After the plan branch's merge: each blocked copy's runner footers carried onto the ticket
    the replan wrote again, and the copy removed (``git rm``), whether the branch removed it or not:
    a planner job can't. Its failed work is kept as for a Try again (``loop.keep_blocked_work``)."""
    for blocked, back in brought.items():
        loop.keep_blocked_work(git, Path(blocked).stem)
        source = Path(git.repo, blocked)
        if not source.is_file():  # the branch removed it: main's copy holds the footers
            git.run("checkout", "-q", "HEAD", "--", blocked)
        carry_footers(source, Path(git.repo, back))
        git.run("rm", "-q", "--", blocked)


def _put_back(
    git: Git, branch: str, changes: list[tuple[str, str]], card: str, running: str | None
) -> dict[str, str]:
    """A replan's tickets that a Try again put back in .softfield/tasks/ready/ on main after the
    branch was drafted (f170 D2): each of ``card``'s tickets the branch adds in ready/ or later/
    that its base lacks while main holds the name in ready/, by main's path, to the branch's path.
    The running ticket is not one: its clash is refused as any other."""
    base = git.run("merge-base", git.main, branch).strip()
    found = {}
    removed = {path for mode, path in changes if mode == "000000"}
    for mode, path in changes:
        name = Path(path).name
        if mode == "000000" or not name.startswith(f"{card}-") or Path(name).stem == running:
            continue
        if not path.startswith((planner.READY_DIR, f".softfield/tasks/{LATER}/")):
            continue
        mine = f"{planner.READY_DIR}{name}"
        if mine in removed:
            continue
        if Path(git.repo, mine).is_file() and not git.run(
            "ls-tree", "--name-only", base, "--", path
        ):
            found[mine] = path
    return found


def _replace_put_back(git: Git, put_back: Mapping[str, str]) -> None:
    """After the squash: main's ready copy (read from ``HEAD``) gives its runner footers to the
    branch's ticket, which wins; a ticket the replan set aside in later/ loses the ready copy."""
    for mine, path in put_back.items():
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "main.md")
            source.write_text(git.run("show", f"HEAD:{mine}"), encoding="utf-8")
            carry_footers(source, Path(git.repo, path))
        if path != mine:
            git.run("rm", "-q", "-f", "--", mine)


def clash_words(branch: str, main: str) -> str:
    """What a plan branch that clashes with ``main``, the project's, asks of the owner
    (F139-F1): its planner job rebuilds it there. The button says main for every project."""
    return f"{branch} clashes with {main}: press Refresh against main on its page"


def plan_clash(repo: Path, thread: str) -> str | None:
    """``clash_words`` when the card's plan branch exists and clashes with main, for its page."""
    try:
        branch = planner.plan_branch(planner.thread_key(thread))
    except planner.PlannerError:
        return None
    git = Git(repo)
    if branch is None or not _has_branch(git, branch):
        return None
    return None if planner.merged_tree(repo, branch) is not None else clash_words(branch, git.main)


def _clash_settles(git: Git, branch: str, put_back: Mapping[str, str]) -> bool:
    """Whether ``branch`` merges with main, or clashes only on tickets ``_settle_clash`` takes."""
    if planner.merged_tree(Path(git.repo), branch) is not None:
        return True
    # exit 1 on a clash: the tree's id, then each clashing path
    out = git.run(
        "merge-tree",
        "--write-tree",
        "--name-only",
        "--no-messages",
        git.main,
        branch,
        check=False,
    )
    clashing = set(out.splitlines()[1:]) - {""}
    return bool(clashing) and clashing <= set(put_back)


def _settle_clash(git: Git, put_back: Mapping[str, str]) -> bool:
    """A squash that stopped on conflicts: true when every one is a ticket in ``put_back``, now
    taken as the branch wrote it."""
    unmerged = git.run("diff", "--name-only", "--diff-filter=U").split()
    if not unmerged or not set(unmerged) <= set(put_back):
        return False
    for path in unmerged:
        git.run("checkout", "-q", "--theirs", "--", path)
        git.run("add", "--", path)
    return True


def _export(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    thread: str,
    key: str,
    title: str | None,
    into: str | None = None,
) -> Path | None:
    """The card's thread written whole to ``.softfield/planning/<card's full key>.md`` (f20 D2), for
    the approval's commit, or the merge's ``into`` a card (F49 D4); the file, when this made it,
    for an undo to remove (``_undo`` restores one main had). None when the card has no thread."""
    found = metrics.find_thread(conn, project_id, thread)
    if found is None:
        return None
    messages = metrics.planner_messages(conn, found["id"])
    text = planner.export(planner.thread_name(thread), title, messages, into)
    path = repo / ".softfield" / "planning" / f"{key}.md"
    made = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path if made else None


def _approve_plan(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    subject: object,
    value: object = None,
) -> str:
    """Merge a card's plan branch into main, queue its tickets and set the card ready, apply the
    thread's ``merge`` proposals, and write the card's thread to .softfield/planning/ (``_export``),
    in one commit; the branch then goes. Refused, with main as it was, when the branch changes more
    than drafts, clashes with main, a ticket fails pre-flight (the planner fixes it next), or a
    merge can't be applied. A thread with merges and no branch (the general one too) approves its
    merges alone.

    A ``replan`` (f6-13) may change its card's ready tickets too, but not the running one: a changed
    one is pre-flighted, and one moved to .softfield/tasks/later/ stays there. The owner's pause is
    left as it is: nothing is approved during one (ADR 54 item 5). A building card keeps its
    state. It may bring back its card's blocked tickets too (ADR 29 item 3): the blocked copy
    goes (``_unblock``), its item answered.

    With the value ``first`` (F224), a plan whose card has a ticket in ready after the approval
    also goes first in the queue's list and in the fast lane, in the same commit; with none, or
    with merges alone, it is approved as plain. With ``build``, the runner's own for a plan the
    owner planted to build (ADR 57), as plain, told on the thread (``_built``); with
    ``build-first``, one planted to build in the fast lane (ADR 62), as ``first``. Any other
    value is refused before a change."""
    if value in (BUILD, BUILD_FIRST):
        return _built(repo, conn, project_id, state, now, subject, first=value == BUILD_FIRST)
    if value is not None and value != FIRST:
        return f"an approval is plain or {FIRST}, not {value!r}"
    thread = planner.thread_key(subject)
    branch = planner.plan_branch(thread)
    git = Git(repo)
    # Won't do holds (F31 D2): a merge the owner rejected is not applied with the plan
    rejected = _rejected(conn, project_id, thread)
    proposals = [
        proposal
        for proposal in metrics.latest_proposals(conn, project_id, thread)
        if proposal.get("id") not in rejected
    ]
    merges = _merges(proposals)
    summaries = {
        planner.merge_cards(p)[0]: _summary(p)
        for p in proposals
        if p.get("kind") == planner.MERGE and not p.get(planner.APPLIED)
    }
    # A duplicate whose card left the repo was merged (or dropped) already: approving its merge
    # again settles it rather than refusing it forever (F24, F45, F47 on 2026-10-08)
    gone = [d for d, _ in merges if not milestone_file(repo, "cards", full_key(repo, d)).is_file()]
    merges = [(d, k) for d, k in merges if d not in gone]
    already = [f"{planner.thread_name(d)} merged already" for d in gone]
    if gone and not merges and not (branch is not None and _has_branch(git, branch)):
        _resolve_items(conn, project_id, now, gone)
        return f"approved: {'; '.join(already)}"
    replan = any(proposal.get("kind") == planner.REPLAN for proposal in proposals)
    running = (state.in_flight or {}).get("ticket") or None
    if branch is None and not merges:
        raise planner.PlannerError("the general thread has no plan to approve")
    planned = branch is not None and _has_branch(git, branch)
    if branch is not None and not planned and not merges:
        raise planner.PlannerError(f"there is no {branch} to approve")
    name = planner.thread_name(thread)
    if planned and (into := dict(merges).get(thread)) is not None:
        there = planner.thread_name(into)
        return f"{branch} has drafts for {name}, which merges into {there}: send it back"
    joined = [f"{planner.thread_name(d)} into {planner.thread_name(k)}" for d, k in merges]
    tickets: list[str] = []
    added: list[str] = []
    changed: list[str] = []
    aside: list[str] = []
    brought: dict[str, str] = {}
    put_back: dict[str, str] = {}
    drafted: list[tuple[str, str]] = []
    if planned and branch is not None:
        # a note main merged into the card while the plan was drafted is kept with it, not refused
        if planner.merged_tree(repo, branch) is None and planner_job.catch_up_plan(
            git, branch, thread
        ):
            git.checkout(git.main)
        changes = _drafts(git, branch)
        if replan:
            put_back = _put_back(git, branch, changes, thread, running)
        # a clash lists everything since the branch left main (F139-F1): its planner job
        # rebuilds it; one ``_settle_clash`` takes is approved (f170 D2)
        if not _clash_settles(git, branch, put_back):
            return clash_words(branch, git.main)
        if (refused := _outside(branch, changes, thread, replan, running)) is not None:
            return refused
        if (refused := _owners_marks(git, branch, changes)) is not None:
            return refused
        # an ADR already on main may stay Proposed: only a drafted one waits for its accept
        drafted = [(mode, path) for mode, path in changes if not (repo / path).exists()]
        added, changed, aside = _ready_changes(repo, changes)
        if replan:
            brought = _brought_back(repo, changes, thread)
        # a blocked ticket brought back to later/ stays there, set aside (ADR 29 item 3)
        aside += sorted(
            back
            for back in [*brought.values(), *put_back.values()]
            if not back.startswith(planner.READY_DIR)
        )
        set_aside = {Path(path).name for path in aside}
        tickets = sorted(
            path
            for mode, path in changes
            if path.startswith(f".softfield/tasks/{LATER}/")
            and path.endswith(".md")
            and mode != "000000"
            and Path(path).name not in set_aside
        )
        try:
            git.run("merge", "-q", "--squash", branch)
        except GitError:
            if not _settle_clash(git, put_back):
                _undo(git)
                return f"{branch} clashes with {git.main}: not approved"
    made: Path | None = None
    moved: dict[tuple[str, str], _Moved] = {}
    entering = False  # F222 D2: the card enters the line, last
    going: bool | None = False  # F224: the card goes first, marked (None: its mark won't take)
    nothing_first = False  # F224 D4: asked to go first with no ticket to run
    line: list[str] = []
    try:
        if planned:
            _replace_put_back(git, put_back)
            _unblock(git, brought)
            checked = sorted([*tickets, *added, *changed], key=lambda path: Path(path).name)
            if problems := ticket_problems(repo, checked):
                _undo(git)
                return "not approved: " + "; ".join(problems)
            if waiting := _proposed_adrs(repo, drafted):
                _undo(git)
                return "not approved: " + "; ".join(
                    f"relies on ADR {n}, still Proposed: accept it first" for n in waiting
                )
            doc = milestone_file(repo, "cards", full_key(repo, thread))
            if not doc.is_file():
                _undo(git)
                return f"{name} has no card in .softfield/cards/: not approved"
            text = doc.read_text(encoding="utf-8")
            # a plan of docs alone leaves a card with no ticket as it was (f196-02)
            state_was = milestone.card(doc.stem, text).state
            if state_was != _BUILDING and _has_tickets(git, None, thread):
                doc.write_text(planner.ready_card(text), encoding="utf-8")
                # F222 D2: a first plan's approval puts the card last in line
                entering = not replan and state_was in (planner.IDEA, _PLANNING)
            for rel in tickets:
                git.move(repo / rel, repo / ".softfield" / "tasks" / "ready" / Path(rel).name)
            if value == FIRST:
                going = _goes_first(repo, doc, thread)
                if going is None:
                    _undo(git)
                    return f"{name}'s header can't take the fast lane's mark: not approved"
                nothing_first = not going
        for d, kept in merges:
            summary = summaries.get(d)
            moved[d, kept] = _merge(repo, conn, project_id, now, d, kept, summary=summary)
        merged = [words.replace(" into ", " merged into ", 1) for words in joined]
        if planned:
            if going or entering:  # read after the squash: the tickets and the card are in it
                line = _first(repo, state, thread) if going else _last(repo, state, thread)
                (listed := order.order_path(repo)).write_text(order.order_text(line), "utf-8")
                git.run("add", "--", listed.relative_to(repo).as_posix())
            title = milestone.milestone_doc(doc.read_text(encoding="utf-8")).get("title")
            made = _export(repo, conn, project_id, thread, doc.stem, title)
            git.commit_all("; ".join([f"{name} plan approved", *merged]))
        else:
            git.commit_all("; ".join(merged))
    except Exception:
        _undo(git, made, *(m.made for m in moved.values()))  # untracked: the reset leaves them
        raise
    if going or entering:
        metrics.set_board_order(conn, project_id, line)
    if going:
        _free_parked(repo, conn, project_id, state, now)
    _merged(conn, project_id, now, [(d, k, m.said) for (d, k), m in moved.items()])
    _resolve_items(conn, project_id, now, gone)
    for blocked in brought:
        _answered_block(conn, project_id, now, Path(blocked).stem)
    for (duplicate, kept), m in moved.items():
        if kept != thread:  # there the lead is on the kept card already
            _carry_on(conn, project_id, now, duplicate, kept, m.notes)
    said = [f"merged {words}" for words in joined] + already
    if not planned:
        return f"approved: {'; '.join(said)}"
    git.run("branch", "-q", "-D", str(branch))
    queued = ", ".join(sorted(Path(t).stem for t in [*tickets, *added])) or "nothing"
    parts = [f"approved {branch}: queued {queued}"]
    parts += [
        f"{what} {', '.join(Path(t).stem for t in found)}"
        for what, found in (
            ("changed", changed),
            ("set aside", aside),
        )
        if found
    ]
    parts += [
        f"{Path(path).stem}: the lead's fix replaced the ticket Try again put back"
        for path in put_back.values()
    ]
    parts += said
    if nothing_first:
        parts.append(f"{name} has no ticket in ready: nothing goes first")
    if entering and not going:
        parts.append(f"{name} goes last on the board")
    if going:
        parts.append(f"{name}{_GOES_FIRST}")
    return "; ".join(parts)


def _built(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    subject: object,
    *,
    first: bool = False,
) -> str:
    """A plan the owner planted to build, approved by the runner as plain (ADR 57 items 1, 2
    and 4, F321 D4), or, planted in the fast lane, as ``first`` (ADR 62 item 1, F380 D4).
    Approved: the thread's runner line says so and a notification goes, with nothing on the
    desk. Refused, main unchanged: the desk item says why, and the plan waits for Approve (a
    lane plant's says Approve first puts it there)."""
    thread = planner.thread_key(subject)
    try:
        result = _approve_plan(
            repo, conn, project_id, state, now, subject, FIRST if first else None
        )
    except planner.PlannerError as exc:
        result = str(exc)
    at = now.isoformat()
    if not result.startswith("approved"):
        name = planner.thread_name(thread)
        said = f"The lead planned {name}{planner.HELD}approving it on its own"
        text = f"{said} didn't go through: {result}"
        metrics.upsert_owner_item(
            conn,
            project_id,
            planner.PLANNING,
            thread,
            text=f"{text}.{planner.LANE_NOTE}" if first else text,
            created=at,
        )
        return result
    found = metrics.planner_thread(conn, project_id, thread, at)
    # a plan with no ticket to run is approved as plain (F224 D4): no lane to tell of
    line = BUILT + IN_THE_LANE if result.endswith(_GOES_FIRST) else BUILT
    metrics.add_planner_message(conn, found["id"], planner.RUNNER, at, line)
    if (why := notify.to_owner(project_name(repo), *notify.built_message(thread))) is not None:
        result += f"; {why}"
    return result


def _adr_number(value: object) -> int:
    text = str(value) if type(value) is int else value
    if not (isinstance(text, str) and text.isascii() and text.isdigit() and len(text) <= 4):
        raise planner.PlannerError(f"an ADR is named by its number, not {value!r}")
    return int(text)


def _adr_draft(git: Git, branch: str, number: int) -> str | None:
    """The branch's draft of ADR N: the file main doesn't have, else the one still Proposed. A
    branch that merged main also holds main's ADRs of that number (2026-11-02: the first in
    name order took an Accept meant for the draft)."""
    names = git.run("ls-tree", "--name-only", branch, ".softfield/adr/").splitlines()
    wanted = re.compile(rf"\.softfield/adr/{number:02d}-[^/]+\.md")
    found = [name for name in names if wanted.fullmatch(name)]
    new = [name for name in found if not Path(git.repo, name).is_file()]
    own = new or [n for n in found if planner.is_proposed(git.run("show", f"{branch}:{n}"))]
    if len(own) > 1:
        raise planner.PlannerError(f"{branch} has several ADR {number}s: {', '.join(own)}")
    return own[0] if own else None


def _adr_path(draft: str, number: int) -> str:
    """The draft's path under another number."""
    folder, name = draft.rsplit("/", 1)
    return f"{folder}/{number:02d}-{name.split('-', 1)[1]}"


def _free_adr_number(repo: Path) -> int:
    numbers = [int(p.name.split("-")[0]) for p in (repo / ".softfield" / "adr").glob("[0-9]*-*.md")]
    return max(numbers, default=0) + 1


def _renumber_draft(repo: Path, draft: str, target: str, old: int, new: int) -> None:
    """Move the checked out draft to its free number, its heading with it."""
    Git(repo).run("mv", draft, target)
    path = repo / target
    text = path.read_text(encoding="utf-8")
    path.write_text(re.sub(rf"^# ADR {old}\b", f"# ADR {new}", text, flags=re.M), encoding="utf-8")


def _renumber_mentions(git: Git, draft: str, target: str, old: int, new: int) -> None:
    """On the plan branch: what this branch alone drafted says the ADR's new number."""
    changed = git.run("diff", "--name-only", f"{git.main}...HEAD").splitlines()
    for name in changed:
        path = Path(git.repo, name)
        if not name.startswith((".softfield/cards/", ".softfield/tasks/")) or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        moved = re.sub(rf"\bADR {old}\b", f"ADR {new}", text).replace(
            Path(draft).name, Path(target).name
        )
        if moved != text:
            path.write_text(moved, encoding="utf-8")


def _has_tickets(git: Git, branch: str | None, thread: str) -> bool:
    """Whether the card has a ticket anywhere: on main in any folder, or drafted on its branch."""
    found = list(Path(git.repo, ".softfield", "tasks").glob(f"*/{thread}-*.md"))
    if found or branch is None or not _has_branch(git, branch):
        return bool(found)
    names = git.run("ls-tree", "-r", "--name-only", branch, ".softfield/tasks/").splitlines()
    return any(Path(name).name.startswith(f"{thread}-") for name in names)


def _ask_for_the_plan(
    conn: sqlite3.Connection, project_id: int, now: datetime, thread: str, adr: str
) -> None:
    """Accepting an ADR queues no work, so a card with an ADR and no tickets would wait for ever
    (F127, 2026-11-02): its thread's lead is asked for the plan."""
    said = json.dumps(
        {
            "text": f"(Sent by the runner.) {adr} is accepted and this card has no tickets yet."
            " Draft the plan and its tickets.",
            "comments": {},
        }
    )
    at = now.isoformat()
    request_id = metrics.add_request(conn, project_id, PLAN_MESSAGE, thread, said, at)
    message = metrics.find_request(conn, request_id)
    if message is None:  # just written
        raise planner.PlannerError(f"the message for {planner.thread_name(thread)} is gone")
    metrics.finish_request(conn, request_id, at, _plan_message(conn, project_id, now, message))


def _accept_adr(
    repo: Path,
    db: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    subject: object,
    value: object,
) -> str:
    """Merge ADR N's draft from the card's plan branch into main and accept it (``decide_adr``,
    one commit). The branch takes main's accepted copy, so approving the plan merges cleanly.
    An ADR already on main is accepted as it is. A number main already gave another ADR moves
    to the next free one, and a card left with no tickets asks its lead for the plan."""
    thread = planner.thread_key(subject)
    number = _adr_number(value)
    git = Git(repo)
    branch = planner.plan_branch(thread)
    draft = _adr_draft(git, branch, number) if branch and _has_branch(git, branch) else None
    if branch is None or draft is None:
        path = owner.decide_adr(repo, number, "Accepted", now.astimezone().date(), db=db)
        accepted = path.relative_to(repo).as_posix()
        result = f"accepted {accepted}"
    else:
        git.run("checkout", branch, "--", draft)
        new = number
        target = draft
        others = (repo / ".softfield" / "adr").glob(f"{number:02d}-*.md")
        if any(p.relative_to(repo).as_posix() != draft for p in others):
            new = _free_adr_number(repo)
            target = _adr_path(draft, new)
        try:
            if target != draft:
                _renumber_draft(repo, draft, target, number, new)
            owner.decide_adr(
                repo,
                new,
                "Accepted",
                now.astimezone().date(),
                db=db,
                path=repo / target,
                asked_as=number,
            )
        except Exception:
            _undo(git)
            raise
        git.checkout(branch)
        try:
            if target != draft:
                git.run("rm", "-q", draft)
                _renumber_mentions(git, draft, target, number, new)
            git.run("checkout", git.main, "--", target)
            message = f"runner: ADR {new} accepted on {git.main}"
            git.commit_all(with_trailers(message, agent="runner"))
        finally:
            git.checkout(git.main)
        result = f"accepted {target}"
        if target != draft:
            result += f" (number {number} was taken, so it is ADR {new})"
    if number == 0 and (first := _setup_thread(conn, project_id)):  # its setup's end (F122 D4)
        where = thread if thread != planner.GENERAL else first
        return f"{result}; {_setup_checked(repo, db, conn, project_id, now, where)}"
    if thread != planner.GENERAL and not _has_tickets(git, branch, thread):
        _ask_for_the_plan(conn, project_id, now, thread, f"ADR {number}")
    return result


SETUP_STOPPED = "setup_stopped"  # the owner item when a setup's checks failed too often
_SETUP_FAILED = "(Sent by the runner.) ADR 00 is accepted, but the factory's checks on {name}"
_SETUP_TRIES = 2  # the setup jobs a row of failed checks queues before it stops (F122 D4)


def _failures_in_a_row(conn: sqlite3.Connection, thread_id: int) -> int:
    """The runner's failed-checks messages on the thread since the owner last wrote there."""
    count = 0
    for message in reversed(metrics.planner_messages(conn, thread_id)):
        if message["author"] == "owner":
            break
        if message["author"] == planner.RUNNER and str(message["text"]).startswith(
            _SETUP_FAILED.split("{", 1)[0]
        ):
            count += 1
    return count


def _setup_checked(
    repo: Path,
    db: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    thread: str,
) -> str:
    """ADR 00 approved on a project being set up (F122 D4, ADR 48 item 6): `create`'s checks.
    Passed, it joins the factory (``setup.join``) and a stopped setup's item clears. Failed, the
    runner says what failed on the thread and the lead's setup is sent back to it, at most twice
    in a row; after that only an owner item says where it stopped."""
    row = conn.execute("SELECT name FROM projects WHERE id = ?", (project_id,)).fetchone()
    name = str(row["name"])
    at = now.isoformat()
    failed = setup.join(repo, db, name, at)
    if not failed:
        for item in metrics.open_owner_items(conn, project_id):
            if item["kind"] == SETUP_STOPPED:
                metrics.resolve_owner_item(conn, item["id"], at)
        return f"{name} is in the factory; the lead is asked to plan its first card"
    found = metrics.planner_thread(conn, project_id, thread, at)
    if found["archived"] is not None:
        metrics.set_thread_archived(conn, found["id"], None)
    lines = "\n".join(f"- {f.what}" for f in failed)
    text = (
        f"{_SETUP_FAILED.format(name=name)} didn't pass:\n{lines}\n"
        "Set them right; ADR 00 then waits for the owner's yes again."
    )
    said = metrics.add_planner_message(conn, found["id"], planner.RUNNER, at, text)
    what = "; ".join(f.what for f in failed)
    if _failures_in_a_row(conn, found["id"]) > _SETUP_TRIES:
        stopped = f"{name}'s setup stopped at: {what}"
        metrics.upsert_owner_item(conn, project_id, SETUP_STOPPED, thread, text=stopped, created=at)
        return stopped
    reason = f"{name}'s checks after ADR 00"
    metrics.queue_job(
        conn, project_id, dispatch.SETUP, planner.look_subject(thread, said), reason, at
    )
    return f"the checks failed, so the setup goes back to the lead: {what}"


# --- planting: a seed card without Claude (ADR 20 item 8, f6 D5) -----------------------------


def _seed(conn: sqlite3.Connection, project_id: int, subject: str) -> tuple[str, str]:
    """An approved seed of a thread's: its title and its key points as thoughts."""
    thread, wanted = planner.proposal_of(subject)
    name = planner.thread_name(thread)
    proposal = (
        metrics.find_proposal(conn, project_id, thread, wanted)
        if _PROPOSAL_ID_RE.fullmatch(wanted)
        else None
    )
    if proposal is None:
        raise planner.PlannerError(f"{name} has no proposal {wanted}")
    kind = str(proposal.get("kind"))
    if kind != planner.SEED:
        article = "an" if kind[:1] in "aeiou" else "a"
        raise planner.PlannerError(f"proposal {wanted} is {article} {kind}, not a seed")
    return planner.seed_words(proposal)


class _Planted(NamedTuple):
    """A planted card: its short key, its doc's path in the repo, and whether it was there."""

    key: str
    rel: str
    already: bool = False


def _plant_card(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    title: str,
    thoughts: str,
    note: str,
    origin: planner.Origin | None = None,
) -> _Planted:
    """An idea's seed card written, committed alone and put on the board: the owner's plant
    (`_plant`) and the runner's own (`plant_missed_steps`). Nothing is left if git refuses."""
    # A taken slug is no refusal (F48 D1): the same words again are planted already, and a
    # note that only starts like a card takes the slug's first free -2, -3, …
    slug = name = planner.slug(title)
    n = 1
    while (taken := planner.card_named(repo, name)) is not None:
        there = repo / ".softfield" / "cards" / f"{taken}.md"
        if planner.holds(there.read_text(encoding="utf-8"), title, thoughts):
            rel = there.relative_to(repo).as_posix()
            return _Planted(taken.partition("-")[0], rel, already=True)
        n += 1
        name = f"{slug}-{n}"
    key = planner.next_key(repo, metrics.thread_cards(conn, project_id))
    full = f"{key}-{name}"
    doc = planner.seed_card(key, title, thoughts, note, origin)
    found = milestone.card(full, doc)
    if found.state != planner.IDEA or milestone.milestone_after(doc):
        raise planner.PlannerError(f"an idea's title can't set its card: {title!r}")
    if milestone.milestone_doc(doc).get("title") != title:
        raise planner.PlannerError(f"an idea's title can't set its card: {title!r}")
    path = repo / ".softfield" / "cards" / f"{full}.md"
    rel = path.relative_to(repo).as_posix()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(doc, encoding="utf-8")
    git = Git(repo)
    try:
        git.run("add", "--", rel)
        message = with_trailers(f"{key.upper()} planted", agent="runner")
        git.run("commit", "-q", "--no-verify", "-m", message, "--", rel)
    except GitError:
        git.run("reset", "-q", "--", rel, check=False)
        path.unlink(missing_ok=True)
        raise
    metrics.upsert_milestone(conn, project_id, full, title=title, state=found.state)
    return _Planted(key, rel)


# Projects the runner offers no missed step to (F336 D3); one being set up meets them in its setup
_NOT_OFFERED = (metrics.FORGOTTEN, metrics.ARCHIVED, metrics.SETTING_UP)
_MISSED_NOTE = "Planted by the runner: set-up steps this project missed."


def plant_missed_steps(
    repo: Path, db: Path, conn: sqlite3.Connection, name: str, now: datetime
) -> str | None:
    """One card for the set-up steps the project ``name`` lacks and was never offered (F336
    D3), the lead asked to plan it, then each step recorded as offered: a removed or done card
    is never planted again. What it did, in words; None with nothing to offer. Raises, nothing
    recorded, when it can't plant: a later session tries again, and finds a card it had
    planted."""
    project_id = metrics.find_project(conn, name)
    state = metrics.project_state(conn, name)
    if project_id is None or state is None or state[1] in _NOT_OFFERED:
        return None
    steps = setup.missed_steps(repo, conn, name)
    if not steps:
        return None
    git = Git(repo)
    if git.current_branch() != git.main or not git.is_clean():
        raise session.RunnerError(f"the repo isn't on a clean {git.main}")
    title, notes = setup.missed_words(repo, steps)
    planted = _plant_card(repo, conn, project_id, title, notes, _MISSED_NOTE)
    at = now.isoformat()
    setup.plan_first_card(name, planted.key, db, at)
    for step in steps:
        metrics.once(conn, setup.offer_name(name, step), at)
    return f"planted {planted.rel}: set-up steps this project missed"


def _gather(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    line: str,
    note: str,
    origin: planner.Origin,
) -> tuple[_Planted, bool]:
    """A ``Simpler:`` line added to the project's open clean-up card, committed alone, or
    planted on a new one (F398 D1, D2): the card, and whether this line filled it. Open: still
    an idea, with room, and no planner thread. A line any clean-up card holds is there
    already."""
    threads = set(metrics.thread_cards(conn, project_id))
    found: tuple[str, Path, str] | None = None
    for path in planner.clean_up_cards(repo):
        key = path.stem.partition("-")[0]
        doc = path.read_text(encoding="utf-8")
        if planner.holds(doc, "", line):
            return _Planted(key, path.relative_to(repo).as_posix(), already=True), False
        if (
            found is None
            and key not in threads
            and milestone.card(path.stem, doc).state == planner.IDEA
            and planner.gathered(doc) < planner.GATHER
        ):
            found = (key, path, doc)
    if found is None:
        bullet = planner.clean_up_bullet(line)
        planted = _plant_card(repo, conn, project_id, planner.CLEAN_UPS, bullet, note, origin)
        return planted, False
    key, path, doc = found
    changed = planner.with_clean_up(doc, line)
    _commit_file(Git(repo), path, changed, f"{key.upper()} gathers a clean-up")
    full = planner.gathered(changed) >= planner.GATHER
    return _Planted(key, path.relative_to(repo).as_posix()), full


def _send_planted(
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    row: sqlite3.Row,
    planted: _Planted,
    words: dict[str, object],
) -> str:
    """A planted card's first planner message, ``words``, queued as any message is; in the
    fast lane when the plant asked for it (ADR 62). The plant's result."""
    key = planted.key
    lane = planner.lanes(row["value"])
    if lane:  # ADR 62: approved first when built, Approve first's when asked
        words = {**words, planner.LANE: True}
    said = json.dumps(words)
    at = now.isoformat()
    request_id = metrics.add_request(conn, project_id, PLAN_MESSAGE, key, said, at)
    asked = metrics.find_request(conn, request_id)
    if asked is None:  # just written
        raise planner.PlannerError(f"the message for {planner.thread_name(key)} is gone")
    metrics.finish_request(conn, request_id, at, _plan_message(conn, project_id, now, asked))
    if lane:  # ADR 62 item 2: starred when the owner asked, as F333's star is
        starred = metrics.planner_thread(conn, project_id, key, at)
        metrics.set_thread_starred(conn, starred["id"], str(row["created"]))
    return f"planted {planted.rel}, {QUEUED_FOR_THE_LEAD}"


def _plant(
    repo: Path, conn: sqlite3.Connection, project_id: int, now: datetime, row: sqlite3.Row
) -> str:
    """Write the idea's seed card and commit it alone (f6 D5): the next free key in the
    project's series, the slug from its title, the owner's words under Notes. No Claude, so it
    goes on at a limit. The board has the card at once. The value's ``again`` (F48 D2) is the
    desk's: nothing here reads it. A ``Simpler:`` line gathers on a clean-up card instead
    (F398), whatever its ``ask`` and ``build`` say, and the line that fills it sends the card
    to the lead to plan and build."""
    subject, value = row["subject"], row["value"]
    if subject:  # an approved seed is the lead's idea (F299 D2)
        title, thoughts = _seed(conn, project_id, str(subject))
        origin = planner.Origin(planner.LEAD)
    else:
        title, thoughts = planner.planting(value)
        origin = planner.plant_origin(value)
    note = f"Planted by the owner on {now.astimezone().date().isoformat()}."
    line = None if subject else planner.simpler_line(value)
    full = False
    if line is None:
        planted = _plant_card(repo, conn, project_id, title, thoughts, note, origin)
    else:
        planted, full = _gather(repo, conn, project_id, line, note, origin)
    rel = planted.rel
    if planted.already:
        return f"planted already: {rel}"
    if subject:  # a seed the lead wrote
        return f"planted {rel}"
    # one the owner sends later, or a clean-up card with room: nothing runs, so no lane (ADR 62)
    if not (full if line is not None else planner.asks(value)):
        return f"planted {rel}; {LANE_LEFT_OUT}" if planner.lanes(value) else f"planted {rel}"
    if line is not None:  # F398 D3: the line that fills the card is the owner's go
        go: dict[str, object] = {
            "text": planner.GATHERED_WORDS,
            "comments": {},
            planner.BUILD: True,
        }
        return _send_planted(conn, project_id, now, row, planted, go)
    # "Plant and ask the lead": the owner's words are also the card thread's first message, so
    # the lead answers them (the owner, 2026-10-07 and 2026-10-08). It waits at a limit.
    words: dict[str, object] = {"text": planner.plant_words(value, title, thoughts), "comments": {}}
    if planner.builds(value):  # "Plant and build": the reply's plan is approved on its own
        words[planner.BUILD] = True
    return _send_planted(conn, project_id, now, row, planted, words)


def _drop_seed(
    repo: Path, conn: sqlite3.Connection, project_id: int, now: datetime, subject: object
) -> str:
    """Remove an idea card the owner no longer wants (f6-17): its doc ``git rm``ed in a commit
    of its own, its thread told, its pending planner rows closed, its reply's item answered,
    and the card off the board. Refused, main unchanged, for a card that isn't an idea or that
    a ticket in .softfield/tasks/ belongs to."""
    thread = planner.thread_key(subject)
    name = planner.thread_name(thread)
    if thread == planner.GENERAL:
        return f"{name} is not a seed: not removed"
    doc = milestone_file(repo, "cards", full_key(repo, thread))
    if not doc.is_file():
        return f"{name} has no card in .softfield/cards/: not removed"
    state = milestone.card(doc.stem, doc.read_text(encoding="utf-8")).state
    if state != planner.IDEA:
        return f"{name} is {state}, not an idea: not removed"
    tickets = sorted(
        p.relative_to(repo).as_posix() for p in repo.glob(f".softfield/tasks/*/{thread}-*.md")
    )
    if tickets:
        return f"{name} has tickets ({', '.join(tickets)}): not removed"
    rel = doc.relative_to(repo).as_posix()
    git = Git(repo)
    try:
        git.run("rm", "-q", "--", rel)
        message = with_trailers(f"{name} removed", agent="runner")
        git.run("commit", "-q", "--no-verify", "-m", message, "--", rel)
    except GitError:
        git.run("reset", "-q", "--", rel, check=False)
        git.run("checkout", "-q", "--", rel, check=False)
        raise
    at = now.isoformat()
    if thread in metrics.thread_cards(conn, project_id):
        thread_id = metrics.planner_thread(conn, project_id, thread, at)["id"]
        text = f"Removed by the owner on {now.astimezone().date().isoformat()}."
        metrics.add_planner_message(conn, thread_id, "lead", at, text)
    for row in metrics.open_jobs(conn, project_id):
        if row["kind"] == planner.PLANNER and str(row["subject"]).rpartition("#")[0] == thread:
            metrics.finish_queued(conn, row["id"], at)
    for item in metrics.open_owner_items(conn, project_id):
        if item["kind"] == planner.PLANNING and item["subject"] == thread:
            metrics.resolve_owner_item(conn, item["id"], at)
    metrics.remove_cards(conn, project_id, gone=thread)
    return f"removed {rel}"


def _merge_commit(git: Git, duplicate: str, into: str | None) -> tuple[str, str, str] | None:
    """The latest commit on main that merged ``duplicate`` away: its sha, the card it joined and
    the path of the doc it removed. The one that joined ``into`` first: a key reused before
    f109-02 was merged more than once (F64, F107); with none there, as in a chain (F24 into F16
    into F51), the latest. Its subject names the merge, alone or after a plan's approval, with
    who made it before F312."""
    latest = None
    words = f"{planner.thread_name(duplicate)} merged into "
    merge = re.compile(rf"(?:^|; ){words}([A-Z]+\d+)(?: by the (?:lead|owner))?(?=;|$)")
    log = git.run("log", "--format=%H %s", "--fixed-strings", f"--grep={words}", git.main)
    for line in log.splitlines():
        sha, _, subject = line.partition(" ")
        if (found := merge.search(subject)) is None:
            continue
        removed = git.run(
            "show", "--format=", "--name-only", "--no-renames", "--diff-filter=D", sha
        )
        for path in removed.splitlines():
            if re.fullmatch(rf"{duplicate}(?:-.*)?\.md", Path(path).name):
                merge_made = (sha, found[1].lower(), path)
                if into is None or merge_made[1] == into:
                    return merge_made
                latest = latest or merge_made
    return latest


def _split(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    subject: object,
    value: object,
) -> str:
    """A card merged away comes back as its own card (F311 D2), the inverse of ``_merge`` and
    ``_merged``, with no Claude job: in one commit its doc as it was before the merge, its
    section out of the kept card's notes and its thread's export removed; then the board and
    both threads. ``value`` is the kept card whose merge is undone, None for the latest. The
    lead is asked to check the kept card's drafts, when it has some. Refused, nothing changed,
    with no merge to undo or the card on main already."""
    duplicate = planner.thread_key(subject)
    into = None if value is None else planner.thread_key(value)
    name = planner.thread_name(duplicate)
    if duplicate == planner.GENERAL:
        return f"{name} is not a card: not split"
    doc = milestone_file(repo, "cards", full_key(repo, duplicate))
    if doc.is_file():
        return f"{name} has its card already ({doc.relative_to(repo).as_posix()}): not split"
    git = Git(repo)
    if (merge := _merge_commit(git, duplicate, into)) is None:
        return f"no merge of {name} into another card was found: not split"
    sha, kept, was = merge
    there = planner.thread_name(kept)
    doc = repo / ".softfield" / "cards" / Path(was).name
    kept_doc = milestone_file(repo, "cards", full_key(repo, kept))
    branch = planner.plan_branch(kept)
    drafted = (  # read before the commit, which may clash with them
        kept_doc.is_file()
        and branch is not None
        and _has_branch(git, branch)
        and bool(_drafts(git, branch))
    )
    left = ""
    try:
        git.run("checkout", "-q", f"{sha}^", "--", was)
        if repo / was != doc:  # merged before the cards' folder moved
            git.move(repo / was, doc)
        text = doc.read_text(encoding="utf-8")
        if not kept_doc.is_file():
            left = f"; {there} has no card any more: nothing removed there"
        else:
            before = kept_doc.read_text(encoding="utf-8")
            without = planner.without_merged(before, duplicate, planner.card_notes(text))
            if without is None:
                left = f"; its section wasn't found in {there}'s notes: nothing removed there"
            else:
                kept_doc.write_text(without, encoding="utf-8")
        export = f".softfield/planning/{doc.name}"
        git.run("rm", "-q", "--ignore-unmatch", "--", export)
        message = f"{name} split back out of {there} by the owner"
        git.commit_all(with_trailers(message, agent="runner"))
    except Exception:
        _undo(git)  # the doc is staged: the reset removes it
        raise
    at = now.isoformat()
    found = milestone.card(doc.stem, text)
    title = milestone.milestone_doc(text).get("title")
    metrics.upsert_milestone(conn, project_id, doc.stem, title=title, state=found.state)
    thread_id = metrics.planner_thread(conn, project_id, duplicate, at)["id"]
    metrics.set_thread_archived(conn, thread_id, None)
    line = f"Split back out of {there}: this is its own card again"
    metrics.add_planner_message(conn, thread_id, "lead", at, line)
    kept_id = metrics.planner_thread(conn, project_id, kept, at)["id"]
    line = f"{name} split back out: its notes are on its own card again"
    metrics.add_planner_message(conn, kept_id, "lead", at, line)
    unread = [card for card in metrics.unread_merges(conn, kept_id) if card != duplicate]
    metrics.set_unread_merges(conn, kept_id, unread)
    if drafted:
        said = (
            f"{name} was split back out of this card: check this card's drafts still fit "
            "without its notes."
        )
        _tell_the_lead(conn, project_id, now, kept, said)
    rel = doc.relative_to(repo).as_posix()
    return f"{name} is its own card again, split back out of {there}: {rel}{left}"


_REMEMBER_VALUE = 'a remember request is JSON with "keep" true or false, and the suggestion'


def _remember(repo: Path, conn: sqlite3.Connection, now: datetime, row: sqlite3.Row) -> str:
    """A memory suggestion kept or dropped (F180 D3, ADR 59 item 3), with no Claude job. Drop
    changes nothing. Keep writes the line into its scope's file (``memory.target``): one of the
    owner's own, started from the package's default, which is never written, and committed
    alone only when the machine folder is a git repo; or this project's project.md, committed
    alone on main. Refused, the file unchanged, with the reason."""
    try:
        data = json.loads(row["value"] or "")
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("keep"), bool):
        return _REMEMBER_VALUE
    if not data["keep"]:
        return memory.DROPPED
    words = (data.get(key) for key in ("verb", "scope", "text", "old"))
    suggestion = memory.from_request(str(row["subject"] or ""), *words)
    path = memory.target(suggestion.scope, conn)
    today = now.astimezone().date()
    own = memory.is_own(suggestion.scope)
    if not own and path.parents[1].resolve() != repo.resolve():
        return f"a line for {suggestion.scope} is kept on {suggestion.scope}'s own requests"
    default = memory.default(suggestion.scope) if own else None
    return _write_memory(
        repo,
        path,
        own,
        lambda: memory.apply(path, suggestion, today, default=default),
        memory.KEPT,
        memory.commit_message(suggestion),
    )


_SAVE_VALUE = 'a save_memory request is JSON with "text", the whole file, and "base", as opened'
_EMPTY_FILE = "an empty file isn't saved: to start over, delete it by hand"


def _save_memory(repo: Path, conn: sqlite3.Connection, row: sqlite3.Row) -> str:
    """A memory file the owner edited on the Memory page, written whole (F401 D2, D3): one of
    their own, or this project's project.md or README.md (F424 D3), committed as a kept line
    is. Nothing checks what it says (F424 D4). Refused, the file unchanged, when it changed
    after they opened it."""
    try:
        data = json.loads(row["value"] or "")
    except ValueError:
        data = None
    text, base = (data.get("text"), data.get("base")) if isinstance(data, dict) else (None, None)
    if not isinstance(text, str) or not isinstance(base, str):
        return _SAVE_VALUE
    try:
        text.encode("utf-8")  # half a character would fail with the file already emptied
    except UnicodeEncodeError:
        return _SAVE_VALUE
    if not text.strip():
        return _EMPTY_FILE
    key = str(row["subject"] or "")
    path, default = memory.editable(key, conn)
    own = default is not None
    if not own and memory.project_folder(path).resolve() != repo.resolve():
        project = key.partition("/")[0]
        return f"{project}'s file is saved on {project}'s own requests"
    return _write_memory(
        repo,
        path,
        own,
        lambda: memory.save(path, text, base, default),
        memory.SAVED,
        f"Memory: save {path.name}",
    )


def _write_memory(
    repo: Path, path: Path, own: bool, write: Callable[[], str], worked: str, message: str
) -> str:
    """A memory file written by ``write``, whose result opens with ``worked`` when it did, then
    committed alone: one of the owner's ``own`` only when the machine folder is a git repo, a
    project's on its main, as it was if the commit fails and never through a link. A file whose
    text stayed the same has nothing to commit."""
    if not own and path.is_symlink():
        return f"{path.relative_to(memory.project_folder(path)).as_posix()} is a link: not written"
    before = path.read_bytes() if path.is_file() else None  # bytes: line endings come back too
    result = write()
    if not result.startswith(worked) or path.read_bytes() == before:
        return result
    if own:
        if not (path.parent / ".git").exists():
            return result
        try:
            _commit_alone(Git(path.parent), path.name, message)
        except GitError as exc:
            return f"{result}; not committed: {exc}"
        return result
    rel = path.relative_to(memory.project_folder(path)).as_posix()
    git = Git(repo)
    try:
        _commit_alone(git, rel, message)
    except GitError:
        git.run("reset", "-q", "--", rel, check=False)
        if before is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(before)
        raise
    return result


def _commit_alone(git: Git, rel: str, message: str) -> None:
    """``rel`` committed alone, whatever else the tree holds, as the runner's."""
    git.run("add", "--", rel)
    said = with_trailers(message, agent="runner")
    git.run(*git.identity(), "commit", "-q", "--no-verify", "-m", said, "--", rel)


# --- a review's idea turned down (F357 D1) ---------------------------------------------------

_TURN_DOWN_VALUE = 'a turn_down request is JSON with "text", the idea\'s words, and "why"'
_MAX_WHY = 500


def _turn_down(conn: sqlite3.Connection, row: sqlite3.Row) -> str:
    """The row is the whole record: no file, no commit. A long ``why`` is cut on it."""
    try:
        data = json.loads(row["value"] or "")
    except ValueError:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        return _TURN_DOWN_VALUE
    why = data.get("why")
    if isinstance(why, str) and len(why) > _MAX_WHY:
        metrics.change_request(conn, row["id"], json.dumps({**data, "why": why[:_MAX_WHY]}))
    return TURNED_DOWN


# --- the owner's words a request refused: on the desk until dismissed (F31 D9) ---------------


@dataclass(frozen=True)
class Words:
    """The owner's words in a request: an idea's title and thoughts, or a message (no title)
    with its comments by point."""

    title: str
    text: str


def _plant_words(data: object) -> Words | None:
    if not isinstance(data, dict):
        return None
    if isinstance(text := data.get("text"), str):  # one box (F31 D7)
        return Words(planner.heading(text), text.strip())
    title, thoughts = data.get("title") or "", data.get("thoughts") or ""
    if not (isinstance(title, str) and isinstance(thoughts, str)):
        return None
    return Words(title.strip(), thoughts.strip())


def _new_project_words(data: object) -> Words | None:
    if not isinstance(data, dict):
        return None
    name, idea = data.get("name") or "", data.get("idea") or ""
    if not (isinstance(name, str) and isinstance(idea, str)):
        return None
    return Words(name.strip(), idea.strip())


def _saved_words(data: object) -> Words | None:
    """A ``save_memory``'s text, whole as the owner wrote it; none for a blank one. Half a
    character, which `_save_memory` refuses, shows as ``?``: no page can send it."""
    if not (isinstance(data, dict) and isinstance(text := data.get("text"), str)):
        return None
    return Words("", text.encode("utf-8", "replace").decode("utf-8") if text.strip() else "")


def _message_words(data: object) -> Words | None:
    if not isinstance(data, dict):
        return None
    text, comments = data.get("text") or "", data.get("comments") or {}
    if not (isinstance(text, str) and isinstance(comments, dict)):
        return None
    if not all(isinstance(comment, str) for comment in comments.values()):
        return None
    said = "\n".join(f"On point {n}: {c.strip()}" for n, c in comments.items() if c.strip())
    return Words("", "\n\n".join(filter(None, [text.strip(), said])))


def _edit_words(data: object) -> Words | None:
    """A ``change``'s new words (f14-04), read without the request it names: a plant's title
    and thoughts, or the text of a one-box note or a message, with its comments by point. A
    cancel carries none."""
    if data == {"cancel": True}:
        return Words("", "")
    if isinstance(data, dict) and "text" not in data and ("title" in data or "thoughts" in data):
        return _plant_words(data)
    return _message_words(data)


def owners_words(row: _Row) -> Words | None:
    """The owner's words a ``plant`` (not a seed's), ``plan_message`` or ``send_back`` carries,
    or a ``change`` that is an edit, read leniently: a value the runner couldn't read is still
    theirs, so it is kept whole. A ``new_project``'s are its name and idea (F122 review), a
    ``save_memory``'s the file's text (F401 D5). None for another kind, or with no words."""
    kind, value = row["kind"], row["value"]
    if kind not in _WORKED or not isinstance(value, str):
        return None
    if kind == PLANT and row["subject"]:
        return None
    try:
        data = json.loads(value)
    except json.JSONDecodeError:
        data = None
    if kind == CHANGE:
        words = _edit_words(data)
    elif kind == NEW_PROJECT:
        words = _new_project_words(data)
    elif kind == SAVE_MEMORY:
        words = _saved_words(data)
    else:
        words = _plant_words(data) if kind == PLANT else _message_words(data)
    if words is None:  # not as the dashboard writes it
        words = Words("", value.strip())
    return words if words.title or words.text else None


def refused(row: _Row) -> bool:
    """Whether the owner's words in a request didn't go through and wait on the desk: done
    with a result that isn't its kind's worked one, and not dismissed. One they cancelled
    themselves (F14) was not refused; an edit that came too late, or whose words the runner
    couldn't take, was (f14-04)."""
    if row["done"] is None or row["dismissed"] is not None or owners_words(row) is None:
        return False
    if row["result"] == CANCELLED_BY_YOU:
        return False
    return not str(row["result"] or "").startswith(_WORKED[str(row["kind"])])


def _dismiss(conn: sqlite3.Connection, project_id: int, now: datetime, subject: object) -> str:
    """The owner dismisses a refused request's words from the desk: when is kept on it, its
    words with it. Refused for a request that wasn't refused or carries no words."""
    wanted = subject if isinstance(subject, str) else ""
    if not (wanted.isascii() and wanted.isdigit() and len(wanted) <= _MAX_REQUEST_ID):
        return f"a dismiss names a refused request by its id, not {subject!r}"
    row = metrics.find_request(conn, int(wanted))
    if row is None or row["project_id"] != project_id:
        return f"there is no request {wanted}"
    if owners_words(row) is None:
        return f"request {wanted} carries no words of yours: nothing to dismiss"
    if row["dismissed"] is not None:
        return f"request {wanted} is dismissed already"
    if not refused(row):
        return f"request {wanted} wasn't refused: nothing to dismiss"
    metrics.dismiss_request(conn, row["id"], now.isoformat())
    return f"dismissed request {wanted}"


def _read_report(conn: sqlite3.Connection, project_id: int, now: datetime, subject: object) -> str:
    """The owner opened a weekly report (F59 D14): its item leaves the desk. Refused for a
    subject that isn't a date; a week with no open item has nothing to do."""
    try:
        monday = date.fromisoformat(subject if isinstance(subject, str) else "").isoformat()
    except ValueError:
        return f"a read_report names its week by its Monday's date, not {subject!r}"
    for item in metrics.open_owner_items(conn, project_id):
        if item["kind"] == planner_job.REPORT_ITEM and item["subject"] == monday:
            metrics.resolve_owner_item(conn, item["id"], now.isoformat())
            return f"the report of {monday} is read"
    return f"the report of {monday} isn't on the desk: nothing to do"


# --- change: a waiting plant or message edited or cancelled (F14 D1 to D4) --------------------


def _change(conn: sqlite3.Connection, project_id: int, now: datetime, row: sqlite3.Row) -> str:
    """The owner edits or cancels a plant or a message the runner hasn't taken (F14 D2): a
    cancel finishes it as cancelled by them; an edit replaces its words, what else it said
    ("ask the lead", "build") kept, for the same pick to apply. Too late once it is
    done. Refused, nothing changed, for another kind of request or words its kind can't take."""
    subject = row["subject"]
    wanted = subject if isinstance(subject, str) else ""
    if not (wanted.isascii() and wanted.isdigit() and len(wanted) <= _MAX_REQUEST_ID):
        return f"a change names a waiting request by its id, not {subject!r}"
    target = metrics.find_request(conn, int(wanted))
    if target is None or target["project_id"] != project_id:
        return f"there is no request {wanted}"
    kind = str(target["kind"])
    if kind not in _CHANGEABLE:
        return f"request {wanted} is a {kind}: only a plant or a message is changed"
    if target["done"] is not None:
        was = CANCELLED if target["result"] == CANCELLED_BY_YOU else _CHANGEABLE[kind]
        return f"{TOO_LATE}{was}"
    try:
        data = json.loads(row["value"]) if isinstance(row["value"], str) else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        return _CHANGE_VALUE
    if "cancel" in data:
        if data != {"cancel": True}:
            return _CHANGE_VALUE
        metrics.finish_request(conn, target["id"], now.isoformat(), CANCELLED_BY_YOU)
        return CANCELLED
    if kind == PLANT and target["subject"]:
        return "a seed's words are the lead's: it can only be cancelled"
    keys = _WORD_KEYS[kind]
    if not any(key in data for key in keys):
        return _CHANGE_VALUE
    try:
        before = json.loads(target["value"]) if isinstance(target["value"], str) else None
    except json.JSONDecodeError:
        before = None
    said = before if isinstance(before, dict) else {}
    kept = {k: v for k, v in said.items() if k not in keys}
    if kind == PLANT and kept.get("from") and data.get("text") != said.get("text"):
        kept["edited"] = True  # a suggestion the owner reworded on the desk (F299 D2)
    value = json.dumps({**kept, **data})
    if kind == PLANT:  # read as the pick will: words it would refuse change nothing
        planner.planting(value)
    else:
        planner.message(value)
    metrics.change_request(conn, target["id"], value)
    return CHANGED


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


def _old_number(placed: "_Placed") -> int:
    """The number a card's header or a bug's frontmatter said before the list (100 and 50 when
    none), for the move alone to keep today's order (F222 D4): nothing else reads it."""
    if placed.card is not None:
        said = _OLD_CARD_NUMBER_RE.search(_split_header(placed.text)[0])
        return int(said.group(1)) if said else _OLD_CARD
    try:
        value = split_frontmatter(placed.text)[0].get("priority")
    except (ValueError, yaml.YAMLError):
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
    unchanged = milestone.card(path.stem, changed + body) == milestone.card(path.stem, doc)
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
    except (ValueError, yaml.YAMLError):
        return None
    meta = {key: value for key, value in before[0].items() if key != "priority"}
    return changed if after == (meta, before[1]) else None


def _unnumbered(placed: "_Placed") -> str | None:
    """The card's doc or bug ticket without its number (F222 D8), or None (`_card_unnumbered`,
    `_bug_unnumbered`)."""
    if placed.card is not None:
        return _card_unnumbered(placed.path, placed.text)
    return _bug_unnumbered(placed.text)


# --- reorder: the board's whole order, sent once (F15 D3, D5, D10) ----------------------------

REPLACED = "replaced by a later order"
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
    card: milestone.Card | None = None  # a bug ticket has none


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
        card = milestone.card(path.stem, text)
        if card.state != "done":
            tie = (milestone_order(key), "")
            found.setdefault(short_key(key), _Placed(path, text, tie, card))
    running = (state.in_flight or {}).get("ticket")
    for folder in _MOVABLE:
        for path in sorted((repo / ".softfield" / "tasks" / folder).glob("bug-*.md")):
            try:
                task = parse_task(path, _MAX_DIFF)
            except (ValueError, yaml.YAMLError, OSError):  # as ticket_problems: it won't read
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
    found = milestone.card(doc.stem, text)
    if found.state not in _RESERVE_CARD_STATES or not any(ready.glob(f"{thread}-*.md")):
        return False
    marked = _card_marked(text, True)
    if milestone.card(doc.stem, marked) != replace(found, reserve=True):
        return None
    doc.write_text(marked, encoding="utf-8")
    return True


def _bug_in_later(repo: Path, wanted: str) -> bool:
    """Whether ``wanted`` names a bug ticket in .softfield/tasks/later/ (what Queue then moves
    first, ``loop.move_to_ready``)."""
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
    (``loop.reserve_cards``), go at the next pick; their Needs-you items are answered."""
    ready = []
    for path in sorted((repo / ".softfield" / "tasks" / "ready").glob("*.md")):
        try:
            ready.append(parse_task(path, _MAX_DIFF))
        except (ValueError, yaml.YAMLError, OSError):  # as ticket_problems: it won't read
            continue
    held = (session.RESERVE_KIND, session.FIVE_HOUR_KIND)
    freed = {
        task_id
        for task_id in loop.reserve_cards(repo, ready)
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
    found = milestone.card(doc.stem, text)
    if found.state not in _RESERVE_CARD_STATES:
        return f"{name} is {found.state}: only a planted card goes in the fast lane"
    said = f"{name} in the fast lane" if on else f"{name} out of the fast lane"
    if found.reserve == on:
        return f"{name} is {'' if on else 'not '}in the fast lane already"
    changed = _card_marked(text, on)
    if milestone.card(doc.stem, changed) != replace(found, reserve=on):
        return f"{name}'s header can't take the fast lane's mark: not changed"
    _commit_file(Git(repo), doc, changed, said)
    if on:
        _free_parked(repo, conn, project_id, state, now)
    return said


def _reserve(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    subject: object,
    value: object,
) -> str:
    """A reserve request: one of the owner's two switches (``_switch``), or a card's mark
    (``_card_reserve``, F172 D2)."""
    if subject in session.SWITCHES:
        return _switch(conn, project_id, state, now, subject, value)
    return _card_reserve(repo, conn, project_id, state, now, subject, value)


def _commits(kind: str, subject: object) -> bool:
    """Whether a request commits: a reserve request on a card does, its switches don't."""
    return kind in _COMMITS or (kind == RESERVE and subject not in session.SWITCHES)


def _waits(repo: Path, kind: str, subject: object = None, value: object = None) -> str | None:
    """Why a request that commits must wait, if it must: a queue commits on the branch it is
    on, and a sign-off or an approval commits the whole tree, so none goes anywhere but a main
    that is as clean as it needs to be. A round's drop waits as an approval does, or it would
    go before the one it drops (F65 D6). It stays open for a later command or pick."""
    if not _commits(kind, subject):
        return None
    git = Git(repo)
    if git.current_branch() != git.main:
        return f"waits for the repo to be on {git.main}"
    if kind == SIGNOFF and not git.is_clean():
        return f"waits for a clean {git.main}: a sign-off commits the whole tree"
    if kind in _APPROVALS and not git.is_clean():
        return f"waits for a clean {git.main}: an approval commits on it"
    if kind == SPLIT and not git.is_clean():
        return f"waits for a clean {git.main}: a split commits on it"
    if kind == SET_ASIDE and value == ROUND and not git.is_clean():
        return f"waits for a clean {git.main}: it goes after the approval it may drop"
    return None


def _apply(
    repo: Path,
    db: Path,
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    row: sqlite3.Row,
) -> str:
    """One request, as its console command; its result, or the error that command prints."""
    kind, subject, value = row["kind"], row["subject"], row["value"]
    try:
        if kind == SIGNOFF:
            key = milestone_arg(repo, subject)
            owner.signoff(repo, key, now.astimezone().date(), db=db)
            return f"signed off {key}"
        if kind == SET_ASIDE and value == ROUND:
            return _drop_round(repo, conn, project_id, state, now, subject)
        if kind in (QUEUE, SET_ASIDE):
            if not subject:  # "" would match every ticket in the folder
                return f"a {kind} request names its ticket"
            if kind == QUEUE:
                from_later = _bug_in_later(repo, str(subject))
                said, ticket = "queued", loop.move_to_ready(repo, str(subject))
                if from_later:  # F222 D2: a queued bug goes last in line
                    _queue_last(repo, conn, project_id, state, ticket)
            else:
                said, ticket = "set aside", loop.set_aside(repo, str(subject))
            _answered_block(conn, project_id, now, ticket)
            return f"{said} {ticket}"
        if kind == RESERVE:
            return _reserve(repo, conn, project_id, state, now, subject, value)
        if kind in (PAUSE, RESUME):
            return _pause(conn, state, now, kind)
        if kind == SKIP:  # a pick runs between jobs: the one it named had ended (F381 D1)
            return session.SKIP_ENDED
        if kind == PLAN_MESSAGE:
            return _plan_message(conn, project_id, now, row, repo)
        if kind == SEND_BACK:
            return _send_back(conn, project_id, now, row)
        if kind == APPROVE_PLAN:
            return _approve_plan(repo, conn, project_id, state, now, subject, value)
        if kind == ACCEPT_ADR:
            return _accept_adr(repo, db, conn, project_id, now, subject, value)
        if kind == PLANT:
            return _plant(repo, conn, project_id, now, row)
        if kind == DROP_SEED:
            return _drop_seed(repo, conn, project_id, now, subject)
        if kind == SPLIT:
            return _split(repo, conn, project_id, now, subject, value)
        if kind == REMEMBER:
            return _remember(repo, conn, now, row)
        if kind == SAVE_MEMORY:
            return _save_memory(repo, conn, row)
        if kind == ARCHIVE:
            return _archive(conn, project_id, now, subject, value)
        if kind == STAR:
            return _star(repo, conn, project_id, row)
        if kind == _RETIRED_PRIORITY:
            return NO_PRIORITY
        if kind == REORDER:
            return _reorder(repo, conn, project_id, state, value)
        if kind == PROJECT_ORDER:
            return _project_order(conn, value)
        if kind in (PAUSE_PROJECT, RESUME_PROJECT):
            return _pause_project(conn, project_id, now, kind)
        if kind in (ARCHIVE_PROJECT, UNARCHIVE_PROJECT):
            return _archive_project(conn, project_id, kind)
        if kind == FORGET_PROJECT:
            return _forget_project(conn, project_id)
        if kind == NEW_PROJECT:
            return _new_project(db, now, value)
        if kind == REVIEW_AGAIN:
            return _review_again(repo, conn, project_id, state, now, subject)
        if kind == TURN_DOWN:
            return _turn_down(conn, row)
        if kind == DISMISS:
            return _dismiss(conn, project_id, now, subject)
        if kind == READ_REPORT:
            return _read_report(conn, project_id, now, subject)
        if kind == REJECT:
            return _reject(repo, conn, project_id, now, subject)
        if kind == CHANGE:
            return _change(conn, project_id, now, row)
    except (
        owner.OwnerError,
        session.RunnerError,
        TaskError,
        planner.PlannerError,
        setup.SetupError,
        memory.Refused,
    ) as exc:
        return str(exc)
    except Exception as exc:
        return f"{type(exc).__name__}: {exc}"
    return f"unknown request: {kind}"


_PROJECT_ORDER_VALUE = "a projects' order is a JSON list of project names, first first"


def _project_order(conn: sqlite3.Connection, value: str | None) -> str:
    """The Projects page's order, sent whole (ADR 30 item 6): the runner works in it from its
    next pick. Nothing in git changes, so it never waits for a clean main."""
    try:
        names = json.loads(value or "")
    except ValueError:
        return _PROJECT_ORDER_VALUE
    if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
        return _PROJECT_ORDER_VALUE
    unknown = metrics.set_project_order(conn, names)
    names_now = ", ".join(p.name for p in metrics.projects_in_order(conn))
    return f"the projects' order: {names_now}" + (
        f" (no project {', '.join(unknown)})" if unknown else ""
    )


BEING_SET_UP = "being set up: it joins the factory once its ADR 00 is approved"


def _pause_project(conn: sqlite3.Connection, project_id: int, now: datetime, kind: str) -> str:
    """The owner pauses this project alone, or resumes it (F124 D1-D3): ``projects.paused``
    holds the time it took, and the project's turns run no ticket, checkpoint or review, while
    its planning and its requests go. The database only, so it never waits for a clean main.
    A project being set up keeps its "setting up": its ADR 00's approval releases it."""
    row = conn.execute("SELECT name, paused FROM projects WHERE id = ?", (project_id,)).fetchone()
    name, paused = row[0], row[1]
    if paused == metrics.SETTING_UP:
        return BEING_SET_UP
    since = metrics.paused_by_you(paused)
    if kind == PAUSE_PROJECT:
        if since is not None:
            return f"already paused, since {datetime.fromisoformat(since).astimezone():%H:%M}"
        metrics.set_project_paused(conn, name, now.isoformat())
        return "paused by you: its tickets wait until you resume it"
    if since is None:
        return "not paused"
    metrics.set_project_paused(conn, name, None)
    return "resumed"


def _archive_project(conn: sqlite3.Connection, project_id: int, kind: str) -> str:
    """The owner archives this project, or brings it back (F262 D1-D3): ``projects.paused`` says
    "archived", which holds its tickets as a pause does while its planning and its requests
    go. The database only. A project being set up keeps its "setting up"."""
    row = conn.execute("SELECT name, paused FROM projects WHERE id = ?", (project_id,)).fetchone()
    name, paused = row[0], row[1]
    if paused == metrics.SETTING_UP:
        return BEING_SET_UP
    archived = metrics.is_archived(paused)
    if kind == ARCHIVE_PROJECT:
        if archived:
            return "already archived"
        metrics.set_project_paused(conn, name, metrics.ARCHIVED)
        return "archived: off the picker, its tickets wait"
    if not archived:
        return "not archived"
    metrics.set_project_paused(conn, name, None)
    # last, as it says (F262 D5): its old place stays until a new order moves it
    others = [p.name for p in metrics.projects_in_order(conn) if p.name != name]
    metrics.set_project_order(conn, [*others, name])
    return "unarchived: back in the list, last"


def _forget_project(conn: sqlite3.Connection, project_id: int) -> str:
    """The owner forgets an archived project (F273 D1-D3), as `softfield forget` does:
    ``projects.paused`` says "forgotten" and no row is deleted. Refused unless it is archived,
    and while its app runs. The database only."""
    row = conn.execute(
        "SELECT name, repo, paused FROM projects WHERE id = ?", (project_id,)
    ).fetchone()
    name, repo, paused = row[0], row[1], row[2]
    if paused == metrics.FORGOTTEN:
        return "already forgotten"
    if not metrics.is_archived(paused):
        return "archive it first"
    stack = stacks.stack_for(Path(repo)) if repo else None
    if stack is not None and stacks.state(stack).word in (
        stacks.RUNNING,
        stacks.STARTING,
        stacks.UPDATE_FAILED,
        stacks.STOPPING,
        stacks.UPDATING,
    ):
        return "its app is running: stop it first"
    metrics.set_project_paused(conn, name, metrics.FORGOTTEN)
    return "forgotten: off every page; `softfield create` in its folder brings it back"


_YES = (True, "yes", "on", "true", "1")


def home_path(path: Path) -> str:
    """``~/projects/bird-log`` for a folder in the home, else the whole path (the Projects
    page's "Goes in" too)."""
    try:
        return f"~/{path.relative_to(Path.home()).as_posix()}"
    except ValueError:
        return str(path)


def _new_project(db: Path, now: datetime, value: str | None) -> str:
    """A project started from the Projects page (F122 D2, ADR 48 items 1 to 3): its folder under
    the machine's projects root, the owner's words kept, registered "setting up", and its
    ``setup`` job queued on its first card's thread. Nothing in this repo changes, so it never
    waits for a clean main. A value not as the page writes it is the idea itself: the owner's
    words are never refused for their form, only an empty idea is."""
    try:
        data = json.loads(value or "")
    except ValueError:
        data = None
    if not isinstance(data, dict):
        data = {"idea": value or ""}
    name, idea, built_with = (data.get(k) for k in ("name", "idea", "built_with"))
    if not isinstance(idea, str) or not idea.strip():
        return setup.NO_IDEA
    folder, project = setup.start_project(
        config.projects_root(db),
        db,
        name if isinstance(name, str) else "",
        idea,
        built_with if isinstance(built_with, str) else "",
        data.get("app") in _YES,
        now.astimezone().date(),
    )
    conn = metrics.open_db(db)
    try:
        project_id = metrics.find_project(conn, project)
        thread = None if project_id is None else _setup_thread(conn, project_id)
        if project_id is None or thread is None:  # just registered
            raise setup.SetupError(f"{project} is not in the factory's list")
        reason = f"{project}'s setup, from the Projects page"
        metrics.queue_job(conn, project_id, dispatch.SETUP, thread, reason, now.isoformat())
    finally:
        conn.close()
    return (
        f"set up in {home_path(folder)}; its setup comes on {planner.thread_name(thread)}'s thread"
    )


def _lapse(
    repo: Path, conn: sqlite3.Connection, project_id: int, state: State, now: datetime
) -> list[str]:
    """The switches on for 24 hours turned off, quietly (F97 D7, 2026-11-24): a lever that is
    off only sends lead tickets after the developers' (ADR 50 item 6), so nothing asks the
    owner and nothing goes to the phone. One line each, for the console."""
    which = {session.WEEK: "the week's switch"}
    return [
        f"Claude's reserve: {which.get(switch, 'the 5-hour switch')} went off after 24 hours."
        for switch in session.lapse_switches(state, now)
    ]


def _answered_block(conn: sqlite3.Connection, project_id: int, now: datetime, ticket: str) -> None:
    """A ticket out of blocked/, tried again or set aside: its item leaves the desk (F106 D3)."""
    for row in metrics.open_owner_items(conn, project_id):
        if row["kind"] == developer_job.BLOCKED_KIND and row["subject"] == ticket:
            metrics.resolve_owner_item(conn, row["id"], now.isoformat())


def _drop_round(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    subject: object,
) -> str:
    """The owner drops a card's review round (F65 D6): every ticket of the card in ready/ or
    blocked/ moves to later/ in one commit, the running one left to finish. Nothing else to
    undo: a round is read from git (D1), so one with nothing merged asks for no review."""
    key = _card_subject(subject)
    if key is None:
        return f"a round is dropped by its card's key, not {subject!r}"
    name = planner.thread_name(key)
    running = str((state.in_flight or {}).get("ticket") or "")
    running = running if running.startswith(f"{key}-") else ""
    tasks = repo / ".softfield" / "tasks"
    waiting = sorted(
        (
            path
            for folder in ("ready", "blocked")
            for path in (tasks / folder).glob(f"{key}-*.md")
            if path.stem != running
        ),
        key=lambda path: path.name,
    )
    finishes = f"{running} will finish, and a review of it comes first"
    if not waiting:
        if running:
            return f"nothing set aside: {finishes}"
        return f"{name} has no ticket waiting: nothing set aside"
    git = Git(repo)
    moved: list[str] = []
    for path in waiting:
        loop.keep_blocked_work(git, path.stem)  # a lead ticket starts again from main
        later = tasks / LATER / path.name
        git.move(path, later)
        moved += [p.relative_to(repo).as_posix() for p in (path, later)]
    named = ", ".join(path.stem for path in waiting)
    git.run("commit", "-q", "--no-verify", "-m", f"set aside {named}", "--", *moved)
    for path in waiting:
        _answered_block(conn, project_id, now, path.stem)
    if running:
        return f"set aside {named}: {finishes}"
    if any(short_key(due) == key for due in milestone.due_reviews(repo, state)):
        return f"set aside {named}: a review of the merged part of {name} comes first"
    return f"set aside {named}: {name} is back for your sign-off"


REVIEW_NOT_STOPPED = "its review has not stopped: nothing to start again"


def _review_again(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    subject: object,
) -> str:
    """A stopped review started again (F97, 2026-11-24): its stop and its rounds forgotten, so
    the next pick finds it due and reads the whole milestone from round 1; its desk item goes.
    The caller saves ``state``."""
    if not subject:
        return "a review_again request names its milestone"
    key = milestone_arg(repo, subject)
    if state.review_stop.pop(key, None) is None:
        return f"{key}: {REVIEW_NOT_STOPPED}"
    state.review_counts[key] = []  # no rounds: due again (`milestone.due_reviews`)
    for row in metrics.open_owner_items(conn, project_id):
        if row["kind"] == "review-stop" and row["subject"] == key:
            metrics.resolve_owner_item(conn, row["id"], now.isoformat())
    return f"{key}'s review runs again from round 1 at the next pick"


def _settle_waits(conn: sqlite3.Connection, project_id: int, state: State, now: datetime) -> None:
    """A ticket's reserve or 5-hour item answered once the ticket no longer waits for it: it
    ran, merged or went back (f8-03's stayed a day after it merged, 2026-10-06)."""
    for row in metrics.open_owner_items(conn, project_id):
        kind, subject = row["kind"], row["subject"]
        if (
            kind not in (session.RESERVE_KIND, session.FIVE_HOUR_KIND)
            or subject in session.SWITCHES
        ):
            continue
        if (state.parked.get(subject) or {}).get("kind") != kind:
            metrics.resolve_owner_item(conn, row["id"], now.isoformat())


def _settles(row: sqlite3.Row, result: str) -> str | None:
    """The thread a worked approval is about (F31 D1): an ``approve_plan``'s or an
    ``accept_adr``'s card, or the thread a seed was planted from."""
    if not result.startswith(planner.WORKED):
        return None
    subject = str(row["subject"] or "")
    if row["kind"] in (APPROVE_PLAN, ACCEPT_ADR):
        try:
            return planner.thread_key(subject)
        except planner.PlannerError:
            return None
    if row["kind"] == PLANT and "/" in subject:  # a seed's; the owner's own words have none
        return planner.proposal_of(subject)[0]
    if row["kind"] == REJECT:
        return subject.partition("/")[0]
    return None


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
    by: str = "by the owner",
) -> None:
    """F31 D1: once every proposal of the thread's latest set is settled (approved, or a merge
    whose card has left main), one lead line says so and the thread is archived as approved,
    its item resolved. A thread with no proposals, or one still open, stays. ``by``: who
    approved, "on its own" for a plan planted to build (ADR 57 item 4)."""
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
        why, line = (
            planner.APPROVED,
            f"{said} {by} on {now.astimezone().date().isoformat()}: {result}",
        )
    metrics.add_planner_message(conn, found["id"], "lead", at, line)
    metrics.set_thread_archived(conn, found["id"], at, why)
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


def _reject(
    repo: Path, conn: sqlite3.Connection, project_id: int, now: datetime, subject: object
) -> str:
    """Won't do (F31 D2). A draft (an ADR, a mock-up, a plan or a replan): the card's plan branch
    goes, so every draft of the set is rejected with it, and a card with no ticket in
    .softfield/tasks/ that isn't building leaves main in a commit of its own (as ``_drop_seed``). A
    merge or a seed: nothing changes but that proposal. Refused, nothing changed, for a proposal not
    in the thread's latest reply, or one settled already."""
    wanted = subject if isinstance(subject, str) else ""
    card, _, pid = wanted.partition("/")
    if not card or not _PROPOSAL_ID_RE.fullmatch(pid):
        return f"a reject names <thread>/<proposal id>, not {subject!r}"
    thread = planner.thread_key(card)
    name = planner.thread_name(thread)
    found = metrics.find_thread(conn, project_id, thread)
    listed, asked = _latest(conn, project_id, found["id"]) if found is not None else ([], [])
    proposal = next((p for p in listed if p.get("id") == pid), None)
    if proposal is None:
        return f"{name}'s latest reply has no proposal {pid}: not rejected"
    mine = [r for r in asked if r["subject"] != wanted or r["kind"] != REJECT or r["done"]]
    if planner.proposal_state(proposal, thread, mine) in (planner.APPROVED, planner.REJECTED):
        return f"{pid} is settled already: not rejected"
    if proposal.get("kind") not in planner.DRAFTED:
        return f"rejected {pid}"
    git = Git(repo)
    branch = planner.plan_branch(thread)
    drafts = [str(p["id"]) for p in listed if p.get("kind") in planner.DRAFTED]
    said = f"{planner.REJECTED_DRAFTS}{branch} ({', '.join(drafts)})"
    if branch is not None and _has_branch(git, branch):
        git.run("branch", "-q", "-D", branch)
    doc = milestone_file(repo, "cards", full_key(repo, thread))
    if thread == planner.GENERAL or not doc.is_file():
        return said
    state = milestone.card(doc.stem, doc.read_text(encoding="utf-8")).state
    tickets = list(repo.glob(f".softfield/tasks/*/{thread}-*.md"))
    if tickets or state == _BUILDING:
        return said
    rel = doc.relative_to(repo).as_posix()
    try:
        git.run("rm", "-q", "--", rel)
        message = with_trailers(f"{name} rejected", agent="runner")
        git.run("commit", "-q", "--no-verify", "-m", message, "--", rel)
    except GitError:
        git.run("reset", "-q", "--", rel, check=False)
        git.run("checkout", "-q", "--", rel, check=False)
        raise
    at = now.isoformat()
    for row in metrics.open_jobs(conn, project_id):
        if row["kind"] == planner.PLANNER and str(row["subject"]).rpartition("#")[0] == thread:
            metrics.finish_queued(conn, row["id"], at)
    metrics.remove_cards(conn, project_id, gone=thread)
    return f"{said}; {name} removed"


CLEAR_OUT = metrics.ONCE_STEPS[0]  # F55 D3: once per database
_SETTLED_CARDS = ("ready", "building", "needs sign-off", "done")


def _clear_out(repo: Path, conn: sqlite3.Connection, project_id: int, now: datetime) -> list[str]:
    """F55 D3, once: archive as approved each open card thread the owner settled before F31
    D1 did it: its card ready, building, needing sign-off or done, or gone from main; the
    lead's message its last; no proposal of its latest set open."""
    known = planner.cards(repo)
    asked = conn.execute(
        "SELECT * FROM owner_requests WHERE project_id = ? ORDER BY id", (project_id,)
    ).fetchall()
    archived = []
    for found in conn.execute(
        "SELECT * FROM planner_threads WHERE project_id = ? AND archived IS NULL AND card != ?",
        (project_id, planner.GENERAL),
    ).fetchall():
        card = str(found["card"])
        said = metrics.planner_messages(conn, found["id"])
        if not said or said[-1]["author"] != "lead":
            continue
        if card in known:
            doc = milestone_file(repo, "cards", full_key(repo, card))
            if (
                milestone.card(doc.stem, doc.read_text(encoding="utf-8")).state
                not in _SETTLED_CARDS
            ):
                continue
        lead = [m for m in said if m["author"] == "lead" and m["proposals"] not in (None, "", "[]")]
        if lead and card in known:  # a gone card's proposals have nothing left to ask
            since = datetime.fromisoformat(lead[-1]["at"])
            later = [r for r in asked if datetime.fromisoformat(r["created"]) >= since]
            listed = [p for p in json.loads(lead[-1]["proposals"]) if isinstance(p, dict)]
            if not all(_settled(p, card, later, known) for p in listed):
                continue
        metrics.set_thread_archived(conn, found["id"], now.isoformat(), planner.APPROVED)
        _resolve_items(conn, project_id, now, [card])
        archived.append(card)
    names = [planner.thread_name(c) for c in sorted(archived, key=lambda c: milestone_order(c))]
    return [f"archived the settled threads of {', '.join(names)} (F55)"] if names else []


def apply_requests(repo: Path, db: Path, now: datetime, state: State) -> list[str]:
    """Apply the project's open requests, the changes then the others, each oldest first, after
    turning off the switches whose 24 hours are over: one line per request done or left to
    wait, and per switch turned off.
    The switches are set on ``state``, for the caller to save. Nothing to do without the
    database or the project in it, and neither is made."""
    if not db.is_file():
        return []
    conn = metrics.open_db(db)
    try:
        project = metrics.find_project(conn, project_name(repo))
        if project is None:
            return []
        lines = _lapse(repo, conn, project, state, now)
        if metrics.once(conn, CLEAR_OUT, now.isoformat()):
            lines += _clear_out(repo, conn, project, now)
        _settle_waits(conn, project, state, now)
        owner.heal_signed_off(repo, conn, project)
        # Changes go first (F14 D2), and the others are read after them: a cancelled plant or
        # message is never applied, and an edited one goes with its new words
        for row in metrics.open_requests(conn, project):
            if row["kind"] != CHANGE:
                continue
            result = _apply(repo, db, conn, project, state, now, row)
            if metrics.finish_request(conn, row["id"], now.isoformat(), result):
                lines.append(f"{_what(row)}: {result}")
        # A run_now is the pick's own to answer, as it starts the row (F415 D1)
        waiting = [r for r in metrics.open_requests(conn, project) if r["kind"] != RUN_NOW]
        # Only the latest order is the board's (F15 D4): an earlier one still open is replaced
        latest = max((row["id"] for row in waiting if row["kind"] == REORDER), default=None)
        for row in waiting:
            if (why := _waits(repo, row["kind"], row["subject"], row["value"])) is not None:
                lines.append(f"{_what(row)}: {why}")
                continue
            if row["kind"] == REORDER and row["id"] != latest:
                result = REPLACED
            else:
                result = _apply(repo, db, conn, project, state, now, row)
            if metrics.finish_request(conn, row["id"], now.isoformat(), result):
                lines.append(f"{_what(row)}: {result}")
                if (thread := _settles(row, result)) is not None:
                    built = row["value"] in (BUILD, BUILD_FIRST)
                    by = "on its own" if built else "by the owner"
                    _close_if_settled(repo, conn, project, now, thread, result, by)
        return lines
    finally:
        conn.close()


def take_pauses(
    conn: sqlite3.Connection, projects: Collection[int], state: State, now: datetime
) -> list[str]:
    """The newest of the open pauses and resumes of ``projects`` applied to ``state``, all of them
    finished: the pause is the factory's, whichever project's row it is on, so it is taken before
    any project's job starts (ADR 64). An older one never took: two pauses taken at one ``now``
    would share their event's time, and the first's resume would end the second."""
    asked = [
        row
        for kind in (PAUSE, RESUME)
        for row in metrics.open_requests_of(conn, kind)
        if row["project_id"] in projects
    ]
    lines = []
    newest = max((int(row["id"]) for row in asked), default=None)
    for row in sorted(asked, key=lambda r: int(r["id"])):
        result = _pause(conn, state, now, row["kind"]) if row["id"] == newest else SENT_SINCE
        if metrics.finish_request(conn, row["id"], now.isoformat(), result):
            lines.append(f"{_what(row)}: {result}")
    return lines


def take_switches(
    conn: sqlite3.Connection, project_id: int, state: State, now: datetime
) -> list[str]:
    """The open requests that change ``state`` alone (a switch, a pause, a resume) applied
    and finished, for a wait that sleeps for the owner's 25% or their resume; the others wait
    for the pick, which may commit."""
    lines = []
    for row in metrics.open_requests(conn, project_id):
        kind = row["kind"]
        if kind not in _STATE_ONLY or _commits(kind, row["subject"]):  # a card's mark commits
            continue
        if kind == RESERVE:
            result = _switch(conn, project_id, state, now, row["subject"], row["value"])
        else:
            result = _pause(conn, state, now, kind)
        if metrics.finish_request(conn, row["id"], now.isoformat(), result):
            lines.append(f"{_what(row)}: {result}")
    return lines
