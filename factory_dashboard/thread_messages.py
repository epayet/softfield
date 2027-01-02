"""A thread's messages: what one is, the lead's points, and the links in the lead's words. The
page that shows them is ``thread``."""

import json
import sqlite3
from dataclasses import dataclass, replace
from pathlib import Path

from factory_dashboard.coming import SentFile, _card_titles, _sent_files
from factory_dashboard.merges import Names, _adr_titles, _known_cards, _text_with_links
from factory_dashboard.overview import Change

IN_SHORT_MAX = 400  # F207 D4: a lead's text with points up to this long opens in the plate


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
    files: tuple[SentFile, ...] = ()  # the owner's, sent with the message (F268 D4)

    @property
    def in_short(self) -> bool:
        """F207 D4: a message with points whose text is short enough shows it open, in the
        In short plate; a longer one folds under "Full reply" (F41 D2)."""
        return bool(self.points and self.text) and len(self.text) <= IN_SHORT_MAX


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


def _with_sent_files(
    conn: sqlite3.Connection, project_id: int | None, thread: str, messages: list[Message]
) -> list[Message]:
    """The stored messages, each owner's one with its files (F268 D4). A message names no
    request, but the job queued for it does, ``<thread>#<request>``, at the message's own time;
    messages of one pick share that time and are queued in their order."""
    asked: dict[str, list[object]] = {}  # each request's value, which names its files
    for row in conn.execute(
        "SELECT q.created, r.value FROM work_queue q JOIN owner_requests r"
        " ON r.project_id = q.project_id AND q.subject = ? || '#' || r.id"
        " WHERE q.project_id = ? AND r.kind = 'plan_message' ORDER BY q.id",
        (thread, project_id),
    ):
        asked.setdefault(row["created"], []).append(row["value"])
    found = []
    for msg in messages:
        if msg.author == "owner" and asked.get(msg.at):
            msg = replace(msg, files=_sent_files(conn, asked[msg.at].pop(0)))
        found.append(msg)
    return found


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


_POINT_WORDS = ("title", "answer", "action", "text")  # a reply's point, or a proposal's key point


def _point_links(point: dict[str, object], q: str, names: Names) -> dict[str, object]:
    """A lead's point with its words as HTML too (``title_html`` and so on), linked. The review
    page's key points use it too."""
    linked = {
        f"{key}_html": _text_with_links(str(point[key]), q, names)
        for key in _POINT_WORDS
        if point.get(key)
    }
    return {**point, **linked}
