"""What the desk and a ticket's page say of a blocked ticket (F106, F170): its reason, whether
the lead has looked, and the fix on offer."""

import json
import re
import sqlite3
from dataclasses import dataclass

from factory_dashboard.coming import DeskItem, _when
from runner.planner import ON_ITS_WAY, OPEN, proposal_state
from runner.threads import Asked, read_asked

_WORK_ON_BRANCH = re.compile(r"\s*[.,;]\s*(?:its|the) work is on task/\S+", re.IGNORECASE)


@dataclass(frozen=True)
class BlockedFacts:
    """What the desk and a ticket's page say of a blocked ticket (f170-04)."""

    reason: str  # the runner's reason, without where its work is: the desk's line
    fix_card: str | None = None  # the thread the runner asked the lead on
    fix_first_point: str | None = None
    fix_replan: dict[str, object] | None = None
    lead_replied: bool = False
    said: str | None = None  # the job's last words, or None when the job said nothing

    @property
    def sentence(self) -> str:
        """The reason as a page shows it: its first letter raised, one full stop."""
        text = self.reason.rstrip(".")
        return f"{text[:1].upper()}{text[1:]}."


def get_blocked_info(
    conn: sqlite3.Connection, project_id: int, ticket: str, requests: Asked | None = None
) -> BlockedFacts | None:
    """The facts of ``ticket``'s open ``blocked`` item, or None when it has none.

    With the runner's look on the card's thread: whether the lead has replied since, the first
    point of that reply, and its replan while the owner can still approve it. A bug ticket with
    no card gets nothing extra.
    """
    row = conn.execute(
        "SELECT text FROM owner_items"
        " WHERE project_id = ? AND kind = ? AND subject = ? AND resolved IS NULL"
        " ORDER BY created, id DESC LIMIT 1",
        (project_id, "blocked", ticket),
    ).fetchone()
    if row is None:
        return None
    _text = row["text"]
    said: str | None = None
    if "\n" in _text:
        _text, said = _text.split("\n", 1)
        if not said.strip():
            said = None
    reason = _text.removeprefix(f"{ticket} blocked: ")
    # Find the latest runner message starting with "<ticket> blocked:" on this project
    runner = conn.execute(
        "SELECT m.at, m.thread_id, t.card FROM planner_messages m"
        " JOIN planner_threads t ON t.id = m.thread_id"
        " WHERE t.project_id = ? AND m.author = 'runner'"
        " AND m.text LIKE ?"
        " ORDER BY m.at DESC LIMIT 1",
        (project_id, f"{ticket} blocked:%"),
    ).fetchone()
    if runner is None:
        return BlockedFacts(reason, said=said)
    card = runner["card"]
    # Only "its work is on task/…" goes: "· N tickets wait behind it" may follow it
    reason = _WORK_ON_BRANCH.sub("", reason)
    # The lead's latest reply after the look, the one listing proposals if any does: what an
    # approval reads (metrics.latest_proposals), whatever else the lead has said since
    lead = conn.execute(
        "SELECT at, points, proposals FROM planner_messages"
        " WHERE thread_id = ? AND author = 'lead' AND at > ?"
        " ORDER BY proposals IS NOT NULL AND proposals != '[]' DESC, id DESC LIMIT 1",
        (runner["thread_id"], runner["at"]),
    ).fetchone()
    if lead is None:
        return BlockedFacts(reason, card, said=said)
    points = json.loads(lead["points"]) if lead["points"] else []
    since = _when(lead["at"])
    if requests is None:
        requests = read_asked(conn, project_id)
    asked = [r for created, r in requests if created > since]
    fix_replan: dict[str, object] | None = None
    for prop in json.loads(lead["proposals"]) if lead["proposals"] else []:
        if (
            isinstance(prop, dict)
            and prop.get("kind") == "replan"
            and proposal_state(prop, card, asked) in (OPEN, ON_ITS_WAY)  # not once settled
        ):
            key_points = prop.get("key_points", [])
            fix_replan = {
                "title": str(prop.get("title", "")),
                "key_points": len(key_points) if isinstance(key_points, list) else 0,
            }
    return BlockedFacts(
        reason,
        card,
        str(points[0].get("title", "")) if points else None,
        fix_replan,
        lead_replied=True,
        said=said,
    )


def _blocked(conn: sqlite3.Connection, project_id: int, requests: Asked) -> list[DeskItem]:
    """Open blocked tickets with their reason: one plain DeskItem per row, oldest first."""
    rows = conn.execute(
        "SELECT subject FROM owner_items"
        " WHERE project_id = ? AND kind = ? AND resolved IS NULL"
        " ORDER BY created, id",
        (project_id, "blocked"),
    ).fetchall()
    items: list[DeskItem] = []
    for r in rows:
        ticket = r["subject"]
        facts = get_blocked_info(conn, project_id, ticket, requests)
        if facts is not None:  # each row is an open item, so it always finds it
            items.append(
                DeskItem(
                    "blocked",
                    ticket,
                    facts.reason,
                    f"/tickets/{ticket}",
                    fix_card=facts.fix_card,
                    fix_first_point=facts.fix_first_point,
                    fix_replan=facts.fix_replan,
                    lead_replied=facts.lead_replied,
                    said=facts.said,
                )
            )
    return items
