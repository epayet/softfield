"""While you were away (f3-21, f298-04): what happened in a stretch of time, counted from the
metrics database."""

import re
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from factory_dashboard.queries import (
    LOCAL_ROLES,
    _time,
    display_name,
    dollars,
    is_claude,
    is_developer_attempt,
    local,
)
from runner.metrics import STOPPED_SHORT
from runner.tasks import BUGS, short_key

# --- away (f3-21) --------------------------------------------------------------------------------


@dataclass(frozen=True)
class AwayTicket:
    """A ticket that reached ``done`` in the span: its key, who merged it, the finish time,
    and the project it belongs to."""

    ticket: str
    merged_by: str | None
    finished: datetime | None = None
    project: str = ""


@dataclass(frozen=True)
class Away:
    """What happened since ``since``: merged tickets, failed jobs, escalations,
    blocked tickets, owner items created, Claude spend, and the blocked tickets, each as
    (project, ticket) so its link opens its own project's page (F132 D2)."""

    merged: tuple[AwayTicket, ...]
    failed: int
    escalations: int
    blocked: int
    needs_you: int
    claude_usd: float
    blocked_ids: tuple[tuple[str, str], ...] = ()


def away(conn: sqlite3.Connection, project: str, since: datetime, now: datetime) -> Away:
    """Tickets that reached ``done`` in the span (latest first), failed developer jobs,
    escalations started, blocked tickets, owner items created, and Claude spend (f3-21)."""

    # times are compared as moments, not strings: the runner writes its own local offset
    def within(at: str | None) -> bool:
        return at is not None and since <= _time(at) <= now

    jobs = conn.execute(
        "SELECT j.role, j.agent, j.started, j.ended, j.outcome, j.note, j.cost_usd, j.tokens_in,"
        " j.tokens_cached, j.tokens_out, t.ticket, t.merged_by, t.state"
        " FROM jobs j"
        " JOIN runs r ON r.id = j.run_id JOIN projects p ON p.id = r.project_id"
        " LEFT JOIN tickets t ON t.id = j.ticket_id WHERE p.name = ?",
        (project,),
    ).fetchall()

    last: dict[str, tuple[datetime, sqlite3.Row]] = {}  # each done ticket's last ended job
    for j in jobs:
        tid = j["ticket"]
        if j["ended"] and j["state"] == "done" and tid:
            at = _time(j["ended"])
            if tid not in last or at > last[tid][0]:
                last[tid] = (at, j)

    merged = tuple(
        AwayTicket(
            ticket=j["ticket"],
            merged_by=j["merged_by"],
            finished=at,
            project=project,
        )
        for at, j in sorted(last.values(), key=lambda found: found[0], reverse=True)
        if since <= at <= now
    )

    owner = conn.execute(
        "SELECT o.created FROM owner_items o JOIN projects p ON p.id = o.project_id"
        " WHERE p.name = ?",
        (project,),
    ).fetchall()
    blocked_ids_rows = conn.execute(
        "SELECT t.ticket FROM tickets t JOIN projects p ON p.id = t.project_id"
        " WHERE p.name = ? AND t.state = 'blocked' ORDER BY t.ticket",
        (project,),
    ).fetchall()
    blocked_ids = tuple((project, str(r["ticket"])) for r in blocked_ids_rows)

    return Away(
        merged=merged,
        failed=sum(  # as the clog counts them: not an attempt stopped short (f3-F4)
            is_developer_attempt(j) and j["outcome"] == "failed" and within(j["ended"])
            for j in jobs
        ),
        escalations=sum(j["role"] == "escalation" and within(j["started"]) for j in jobs),
        blocked=len(blocked_ids),
        needs_you=sum(within(o["created"]) for o in owner),
        claude_usd=sum(dollars(j) for j in jobs if within(j["started"])),  # uncosted: its tokens
        blocked_ids=blocked_ids,
    )


def away_every(
    conn: sqlite3.Connection, projects: list[str], since: datetime, now: datetime
) -> Away:
    """F132 D4: ``away`` across ``projects``: the counts summed, every project's merged
    tickets in one list, latest finish first, and its blocked ones in the projects' order;
    each ticket carries its project (f132-03)."""
    each = [away(conn, name, since, now) for name in projects]
    merged = sorted(
        (t for a in each for t in a.merged),
        key=lambda t: t.finished or datetime(1, 1, 1, tzinfo=UTC),
        reverse=True,
    )
    return Away(
        merged=tuple(merged),
        failed=sum(a.failed for a in each),
        escalations=sum(a.escalations for a in each),
        blocked=sum(a.blocked for a in each),
        needs_you=sum(a.needs_you for a in each),
        claude_usd=sum(a.claude_usd for a in each),
        blocked_ids=tuple(b for a in each for b in a.blocked_ids),
    )


# --- away cards (f298-04) -------------------------------------------------------------------


@dataclass(frozen=True)
class AwayCard:
    """One line per card in the Overview's "While you were away" (F298 D6): its key and
    title ("Bugs" for the bugs), what merged, what went wrong in words (empty when every
    ticket merged first try), its first start and last finish, and its Claude cost."""

    project: str
    key: str
    title: str
    merged: int
    rough: str
    started: datetime
    finished: datetime
    claude_usd: float


def _short_agent(agent: str) -> str:
    """An agent in a sentence: "Sonnet", "Copilot", a local model by its family ("qwen")."""
    name = display_name(agent) or agent
    if is_claude(agent) or name == "Copilot":
        return name
    family = re.match(r"gpt-oss|[a-z]+", name)
    return family[0] if family else name


def _times(count: int) -> str:
    return {1: "once", 2: "twice"}.get(count, f"{count} times")


def _needed_more(jobs: Sequence[sqlite3.Row]) -> tuple[list[sqlite3.Row], list[sqlite3.Row]]:
    """A ticket's failed attempts (not those stopped short) and its escalations."""
    failed = [
        j
        for j in jobs
        if j["role"] in (*LOCAL_ROLES, "lead-ticket")
        and j["outcome"] in ("failed", "timeout")
        and j["note"] not in STOPPED_SHORT
    ]
    return failed, [j for j in jobs if j["role"] == "escalation"]


def _rough_text(tickets: Sequence[AwayTicket], jobs: Mapping[str, list[sqlite3.Row]]) -> str:
    """What went wrong on a card, in words: one ticket told whole, several counted. An
    escalation names the lead."""
    rough = []
    for t in tickets:
        failed, escalations = _needed_more(jobs.get(t.ticket, []))
        if failed or escalations:
            rough.append((t, failed, escalations))
    if not rough:
        return ""
    finishers = sorted({_short_agent(t.merged_by) for t, _, _ in rough if t.merged_by})
    leads = sorted({_short_agent(j["agent"]) for _, _, found in rough for j in found})
    if len(rough) > 1:
        if leads:
            return f"{len(rough)} needed more, escalated to {' and '.join(leads)}"
        if len(finishers) == 1:
            return f"{len(rough)} needed {finishers[0]} after failed attempts"
        return f"{len(rough)} needed more than one try"
    ticket, failed, escalations = rough[0]
    parts = []
    for agent in dict.fromkeys(j["agent"] for j in failed):
        own = [j for j in failed if j["agent"] == agent]
        verb = "ran out of time" if all(j["outcome"] == "timeout" for j in own) else "failed"
        parts.append(f"{_short_agent(agent)} {verb} {_times(len(own))}")
    if leads:
        parts.append(f"escalated to {' and '.join(leads)}")
    if ticket.merged_by and _short_agent(ticket.merged_by) not in leads:
        parts.append(f"{_short_agent(ticket.merged_by)} finished it")
    short = re.match(r"[a-z]+-?\d+-\d+|bug-\d+", ticket.ticket)
    return f"{short[0] if short else ticket.ticket}: {', '.join(parts)}"


def away_cards(
    conn: sqlite3.Connection, merged: Sequence[AwayTicket], since: datetime, now: datetime
) -> tuple[AwayCard, ...]:
    """``away_every``'s ``merged`` tickets by card (their ``milestone_id``), one ``AwayCard``
    each, the latest finish first (F298 D6). A card's span and cost take in all its jobs of
    the stretch, its own (checkpoint, review) too."""
    found: list[AwayCard] = []
    for project in dict.fromkeys(t.project for t in merged):
        tickets = {t.ticket: t for t in merged if t.project == project}
        rows = conn.execute(
            "SELECT j.role, j.agent, j.started, j.ended, j.outcome, j.note, j.cost_usd,"
            " j.tokens_in, j.tokens_cached, j.tokens_out, t.ticket,"
            " coalesce(t.milestone_id, j.milestone_id) AS card, m.key, m.title"
            " FROM jobs j"
            " JOIN runs r ON r.id = j.run_id JOIN projects p ON p.id = r.project_id"
            " LEFT JOIN tickets t ON t.id = j.ticket_id"
            " LEFT JOIN milestones m ON m.id = coalesce(t.milestone_id, j.milestone_id)"
            " WHERE p.name = ? ORDER BY julianday(j.started), j.id",
            (project,),
        ).fetchall()
        by_ticket: dict[str, list[sqlite3.Row]] = {}
        by_card: dict[object, list[sqlite3.Row]] = {}
        card_of: dict[str, object] = {}
        for j in rows:
            # a ticket with no card stands on its own line
            card = j["card"] if j["card"] is not None else j["ticket"]
            by_card.setdefault(card, []).append(j)
            if j["ticket"]:
                by_ticket.setdefault(j["ticket"], []).append(j)
                card_of[j["ticket"]] = card
        cards: dict[object, list[AwayTicket]] = {}
        for name, t in tickets.items():
            cards.setdefault(card_of[name], []).append(t)
        for card, own in cards.items():
            jobs = [
                j
                for j in by_card[card]
                if since <= _time(j["started"]) <= now
                or (j["ended"] and since <= _time(j["ended"]) <= now)
            ]
            key, title = jobs[0]["key"], jobs[0]["title"] or ""
            if key == BUGS:
                key, title = "Bugs", ""
            else:
                key = short_key(key).upper() if key else own[0].ticket
            found.append(
                AwayCard(
                    project=project,
                    key=key,
                    title=title,
                    merged=len(own),
                    rough=_rough_text(sorted(own, key=lambda t: t.ticket), by_ticket),
                    started=min(local(j["started"]) for j in jobs),
                    finished=max(
                        local(j["ended"]) for j in jobs if j["ended"] and _time(j["ended"]) <= now
                    ),
                    claude_usd=sum(dollars(j) for j in jobs if since <= _time(j["started"]) <= now),
                )
            )
    return tuple(sorted(found, key=lambda c: c.finished, reverse=True))
