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
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import NamedTuple

from runner import (
    approvals,
    config,
    dispatch,
    loop,
    memory,
    metrics,
    milestone,
    owner,
    planner,
    planner_job,
    runs,
    session,
    setup,
    stacks,
)
from runner.approvals import _accept_adr, _answered_block, _approve_plan, _drafts, _undo
from runner.board import (
    _BUILDING,
    _bug_in_later,
    _card_reserve,
    _card_subject,
    _commit_file,
    _queue_last,
    _reorder,
)
from runner.config import project_name
from runner.gitops import Git, GitError, with_trailers
from runner.session import _has_branch
from runner.state import State
from runner.tasks import (
    LATER,
    TaskError,
    full_key,
    milestone_arg,
    milestone_file,
    milestone_order,
    short_key,
)
from runner.threads import (
    _SWITCHED,
    QUEUED_FOR_THE_LEAD,
    _archive,
    _close_if_settled,
    _latest,
    _plan_message,
    _resolve_items,
    _send_back,
    _settled,
    _setup_thread,
    _star,
    _tell_the_lead,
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
FIRST = approvals.FIRST  # an approval's value: the card also goes first, in the fast lane (F224)
# an approval's value: the runner's own, for a plan planted to build (ADR 57)
BUILD = planner.BUILD
# the same for a plan planted to build in the fast lane: approved as FIRST (ADR 62, F380 D4)
BUILD_FIRST = planner.BUILD_FIRST
# a plant's result when it asked for the lane with neither ask nor build (ADR 62 item 4)
LANE_LEFT_OUT = "the fast lane left out: it is for Ask the lead or Build"
# value: {title, thoughts}; or subject: <thread>/<seed id> (an area sent is ignored)
PLANT = planner.PLANT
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
TURN_DOWN, TURNED_DOWN = planner.TURN_DOWN, planner.TURNED_DOWN
# subject: an open plant's or plan_message's request id; value: its new words, or {cancel: true}
CHANGE = "change"  # (F14 D1)
# no subject; value: a JSON list, the open cards' short keys and bug ticket ids in the board's
REORDER = "reorder"  # order (F15 D3)
PROJECT_ORDER = "project_order"  # value: a JSON list of project names, first first (ADR 30)
# no subject, no value, on the project's own row: its tickets wait, its planning goes (F124 D3)
PAUSE_PROJECT, RESUME_PROJECT = runs.PAUSE_PROJECT, runs.RESUME_PROJECT
# the same, held as a pause holds and off the picker (F262 D1)
ARCHIVE_PROJECT = "archive_project"
UNARCHIVE_PROJECT = "unarchive_project"
FORGET_PROJECT = "forget_project"  # an archived project leaves every list; nothing is deleted
# on Softfield's own row; value: {name, idea, built_with, app} (F122 D2, ADR 48 item 1)
NEW_PROJECT = "new_project"
# subject: a milestone whose review stopped; no value: it runs again from round 1 (F97, 2026-11-24)
REVIEW_AGAIN = "review_again"
# subject: the in-flight job's key, no value (F381 D1). Taken while the job runs, by the run's
# heartbeat (`runs.take_skips`); one still open at a pick finds no job in hand
SKIP = runs.SKIP
# subject: a queue row's key (`dispatch.line_key`), no value (F415 D1): that row goes next, once.
# The run's heartbeat stops the job in hand for it and the pick that starts its row answers it
# (`loop.project_round`), so `apply_requests` leaves it open
RUN_NOW = runs.RUN_NOW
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
REPLACED = "replaced by a later order"
_PROPOSAL_ID_RE = re.compile(r"[\w.-]{1,64}")
# f6-18's ``priority`` request, gone with the number (ADR 45): one still waiting is refused
_RETIRED_PRIORITY = "priority"
NO_PRIORITY = "there is no priority any more: the board orders the work, so move it on the board"
# The kinds that carry the owner's words (F31 D9). Their value may name, as `again`, the refused
# request Try again sent anew (F48 D2): the desk reads it, the runner doesn't.
WORDS = (PLANT, PLAN_MESSAGE, SEND_BACK)
_MAX_REQUEST_ID = 12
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
            return runs.SKIP_ENDED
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
