"""A project's field (f3 D11): what is planted, ripe and in the stash, the tickets set aside
and the cards being planned with the owner. The map, the board, the sign-off sheets and the
planner job read it here."""

import re
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from runner import metrics
from runner.tasks import milestone_order, short_key

_LONG_AGO = datetime.min.replace(tzinfo=UTC)


def _when(at: str) -> datetime:
    moment = datetime.fromisoformat(at)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _natural(ticket: str) -> list[tuple[int, str]]:
    """Sorts f9-04 before f23-01, and f9-4 before f9-10."""
    return [(int(p), "") if p.isdigit() else (-1, p) for p in re.split(r"(\d+)", ticket)]


def _planting(conn: sqlite3.Connection, project: str, rows: Iterable[sqlite3.Row]) -> set[str]:
    """The cards being planned with the owner, by short key: an idea or a card in planning,
    and any card an open thread is about that has no ticket yet. The general thread is about
    no card."""
    rows = list(rows)
    ticketed = {short_key(r["key"]) for r in rows if r["ticket"]}
    cards = {short_key(r["key"]) for r in rows if r["state"] in ("idea", "planning")}
    threads = conn.execute(
        "SELECT t.card FROM planner_threads t JOIN projects p ON p.id = t.project_id"
        " WHERE p.name = ? AND t.archived IS NULL AND t.card != 'general'",
        (project,),
    )
    return cards | {r["card"] for r in threads if r["card"] not in ticketed}


def rounding(conn: sqlite3.Connection, project: str, at: datetime) -> tuple[set[str], set[str]]:
    """The cards, by short key, with an approval of more work and those with a review job, each
    waiting at ``at`` (F65 D7)."""
    rows = conn.execute(
        "SELECT 'approval' AS what, r.subject, r.created, r.done FROM owner_requests r"
        " JOIN projects p ON p.id = r.project_id WHERE p.name = ? AND r.kind = 'approve_plan'"
        " UNION ALL SELECT 'review', q.subject, q.created, q.done FROM work_queue q"
        " JOIN projects p ON p.id = q.project_id WHERE p.name = ? AND q.kind = 'review'",
        (project, project),
    ).fetchall()
    waiting = [
        (r["what"], short_key(r["subject"]))
        for r in rows
        if r["subject"] and _when(r["created"]) <= at and not (r["done"] and _when(r["done"]) <= at)
    ]
    return (
        {card for what, card in waiting if what == "approval"},
        {card for what, card in waiting if what == "review"},
    )


def _project_field(
    conn: sqlite3.Connection, project: str, ticket_states: dict[str, str], at: datetime
) -> dict[str, Any]:
    """The project's field at ``at``: a milestone is on it once started, ripe once every
    ticket is done and its review is written (its sign-off sheet stored, F50 D1), in the stash
    once signed off. A reviewed card with more work approved or a review due is not ripe (F65 D7).
    Each milestone and ticket says its project."""
    rows = conn.execute(
        "SELECT m.key, m.title, m.status, m.state, m.started, m.ended, m.signoff, t.ticket,"
        " t.title AS goal FROM milestones m"
        " JOIN projects p ON p.id = m.project_id LEFT JOIN tickets t ON t.milestone_id = m.id"
        " WHERE p.name = ?",
        (project,),
    ).fetchall()
    milestones: dict[str, dict[str, Any]] = {}
    for r in rows:
        if r["started"] and _when(r["started"]) > at:
            continue
        m = milestones.setdefault(
            r["key"],
            {
                "key": r["key"],
                "title": r["title"],
                "done": r["status"] == "done" and not (r["ended"] and _when(r["ended"]) > at),
                "ended": r["ended"],
                "reviewed": r["signoff"] is not None,
                "due": r["status"] == metrics.REVIEW_DUE,
                "states": [],
            },
        )
        if r["ticket"] and ticket_states.get(r["ticket"]):
            state = ticket_states[r["ticket"]]
            if state not in ("later", metrics.REMOVED):
                m["states"].append(state)
    planted, ripe, stash = [], [], []
    approved, reviewing = rounding(conn, project, at)
    for m in sorted(milestones.values(), key=lambda m: milestone_order(m["key"])):
        states = m["states"]
        if m["done"]:
            stash.append(m)
        elif "ready" in states or "running" in states or (states and not m["reviewed"]):
            planted.append(
                {
                    "key": m["key"],
                    "project": project,
                    "title": m["title"],
                    "ready": states.count("ready"),
                    "running": states.count("running"),
                    "done": states.count("done"),
                    "total": len(states),
                }
            )
        elif (
            states
            and all(s == "done" for s in states)
            and not m["due"]
            and short_key(m["key"]) not in approved | reviewing
        ):
            ripe.append(m)
    stash.sort(key=lambda m: _when(m["ended"]) if m["ended"] else _LONG_AGO, reverse=True)
    later = sorted((t for t, state in ticket_states.items() if state == "later"), key=_natural)
    goals = {r["ticket"]: r["goal"] for r in rows if r["ticket"]}
    return {
        "seeds": len(later),
        "later": [{"ticket": t, "project": project, "title": goals.get(t)} for t in later],
        "planting": len(_planting(conn, project, rows)),
        "rows": planted,
        "ripe": [{"key": m["key"], "project": project, "title": m["title"]} for m in ripe],
        "stash": [
            {"key": m["key"], "project": project, "title": m["title"], "ended": m["ended"]}
            for m in stash
        ],
    }
