"""The owner's reserve switches (ADR 22 item 4) and pauses (item 5) taken from their requests, at
a pick or during a wait, and which requests commit. The request kinds these rules name are defined
here; `runner/requests.py` names them all."""

import sqlite3
from collections.abc import Collection
from datetime import datetime

from runner import metrics, session
from runner.memory import REMEMBER, SAVE_MEMORY
from runner.planner import APPROVE_PLAN, PLANT
from runner.state import State
from runner.threads import _SWITCHED

SIGNOFF = "signoff"  # subject: the milestone key
RESERVE = "reserve"  # subject: week, five_hour or a card's short key; value: on or off (f8 D4)
QUEUE = "queue"  # subject: the ticket id, in later/ or blocked/ (F106 D3)
# subject: a blocked ticket's id, moved to later/ (F106 D3); or a card's short key with the
SET_ASIDE = "set_aside"  # value ROUND: its tickets not yet started all move there (F65 D6)
ACCEPT_ADR = "accept_adr"  # subject: the card; value: the ADR's number
DROP_SEED = "drop_seed"  # subject: the idea card's short key; no value (f6-17)
SPLIT = "split"  # subject: a merged-away card's short key; value: the card it joined (F311 D2)
DROP_TICKET = "drop_ticket"  # subject: a set-aside ticket's id; no value (F231 D1)
PAUSE = "pause"  # no subject, no value (f5-18); the runner's usage event while it holds too
RESUME = "resume"
REJECT = "reject"  # subject: <thread>/<proposal id>; no value: won't do (F31 D2)
# subject: an open plant's or plan_message's request id; value: its new words, or {cancel: true}
CHANGE = "change"  # (F14 D1)
# no subject; value: a JSON list, the open cards' short keys and bug ticket ids in the board's
REORDER = "reorder"  # order (F15 D3)
PROJECT_ORDER = "project_order"  # value: a JSON list of project names, first first (ADR 30)
# on Softfield's own row; value: {name, idea, built_with, app} (F122 D2, ADR 48 item 1)
NEW_PROJECT = "new_project"
_STATE_ONLY = (RESERVE, PAUSE, RESUME)  # they change state.json alone: a wait takes them
_APPROVALS = (ACCEPT_ADR, APPROVE_PLAN)  # they commit on main: the only way drafts reach it
_COMMITS = (
    SIGNOFF,
    QUEUE,
    SET_ASIDE,
    PLANT,
    DROP_SEED,
    DROP_TICKET,
    SPLIT,
    REORDER,
    REJECT,
    REMEMBER,
    SAVE_MEMORY,
    *_APPROVALS,
)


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


def _commits(kind: str, subject: object) -> bool:
    """Whether a request commits: a reserve request on a card does, its switches don't."""
    return kind in _COMMITS or (kind == RESERVE and subject not in session.SWITCHES)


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
