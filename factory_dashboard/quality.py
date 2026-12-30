"""The faults reviews found in merged tickets, by who wrote them, by month and by the size of the
code they changed: what the pass rate and the dollars don't say. The Agents page, the milestone
report and the weekly report all read it here.

- **A ticket counts** once a review of its milestone passed after it merged; its author is who
  merged it (``merged_by``), so a stuck ticket Claude finished is Claude's.
- **A fault** is a blocking or should-fix finding on the ticket, unless the final review rejected
  it. Nits aren't faults."""

import sqlite3
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from factory_dashboard.queries import _time, local

FEW = 5  # under this many tickets, a rate says too little
MONTHS = 6  # how many the page shows
# A ticket's largest changed code file, by its lines after the merge
SIZES: tuple[tuple[str, int], ...] = (
    ("under 500 lines", 500),
    ("500 to 1,500", 1500),
    ("1,500 to 3,000", 3000),
    ("over 3,000", 10**9),
)


@dataclass(frozen=True)
class Reviewed:
    """A merged ticket a review has read."""

    agent: str
    merged: datetime
    difficulty: int | None
    largest_file: int | None
    blocking: int
    should_fix: int


@dataclass(frozen=True)
class Quality:
    tickets: int
    difficulty: float | None  # the average, of those that have one
    blocking: int
    should_fix: int

    @property
    def per_ticket(self) -> float:
        return (self.blocking + self.should_fix) / self.tickets

    @property
    def few(self) -> bool:
        return self.tickets < FEW


def reviewed(
    conn: sqlite3.Connection, projects: Sequence[str], key: str | None = None
) -> list[Reviewed]:
    """The projects' reviewed tickets, one milestone's with ``key``, oldest merge first."""
    marks = ",".join("?" * len(projects))
    rows = conn.execute(
        "WITH merged AS (SELECT t.*, max(j.ended) AS merged_at FROM tickets t"  # noqa: S608
        " JOIN jobs j ON j.ticket_id = t.id AND j.agent = t.merged_by AND j.outcome = 'passed'"
        " JOIN projects p ON p.id = t.project_id JOIN milestones m ON m.id = t.milestone_id"
        f" WHERE p.name IN ({marks}) AND (? IS NULL OR m.key = ?) AND t.\"commit\" != ''"
        " AND j.ended IS NOT NULL GROUP BY t.id)"
        " SELECT merged.*, (SELECT count(*) FROM findings f WHERE f.ticket_id = merged.id"
        "  AND f.severity = 'blocking' AND ifnull(f.verdict, '') != 'rejected') AS blocking,"
        " (SELECT count(*) FROM findings f WHERE f.ticket_id = merged.id"
        "  AND f.severity = 'should-fix' AND ifnull(f.verdict, '') != 'rejected') AS should_fix"
        " FROM merged WHERE EXISTS (SELECT 1 FROM jobs r WHERE r.milestone_id = merged.milestone_id"
        "  AND r.role = 'review' AND r.outcome = 'passed'"
        "  AND julianday(r.ended) >= julianday(merged.merged_at))",
        (*projects, key, key),
    ).fetchall()
    found = [
        Reviewed(
            agent=r["merged_by"],
            merged=_time(r["merged_at"]),
            difficulty=r["difficulty_corrected"] or r["difficulty"],
            largest_file=r["largest_file"],
            blocking=r["blocking"],
            should_fix=r["should_fix"],
        )
        for r in rows
    ]
    return sorted(found, key=lambda t: t.merged)


def quality(tickets: Sequence[Reviewed]) -> Quality:
    rated = [t.difficulty for t in tickets if t.difficulty is not None]
    return Quality(
        tickets=len(tickets),
        difficulty=sum(rated) / len(rated) if rated else None,
        blocking=sum(t.blocking for t in tickets),
        should_fix=sum(t.should_fix for t in tickets),
    )


def by(
    tickets: Iterable[Reviewed], group: Callable[[Reviewed], str | None]
) -> dict[str, dict[str, Quality]]:
    """Per agent, the one with the most tickets first, its quality in each of ``group``'s groups.
    A ticket whose group is None is left out."""
    found: dict[str, dict[str, list[Reviewed]]] = defaultdict(lambda: defaultdict(list))
    for ticket in tickets:
        name = group(ticket)
        if name is not None:
            found[ticket.agent][name].append(ticket)
    most = sorted(found, key=lambda a: (-sum(len(v) for v in found[a].values()), a))
    return {a: {name: quality(v) for name, v in found[a].items()} for a in most}


def by_agent(tickets: Iterable[Reviewed]) -> dict[str, Quality]:
    return {agent: groups[""] for agent, groups in by(tickets, lambda _: "").items()}


def month(ticket: Reviewed) -> str:
    """The month it merged in, in the machine's local time, as it sorts: ``2026-12``."""
    return f"{local(ticket.merged):%Y-%m}"


def size(ticket: Reviewed) -> str | None:
    """Its largest file's band; None when it changed no code, or before it is counted."""
    lines = ticket.largest_file
    return next((name for name, top in SIZES if lines < top), None) if lines else None


def quality_data(
    conn: sqlite3.Connection, project: str, milestone: str | None = None
) -> dict[str, object]:
    """The Agents page's bay: each agent's numbers, then by month and by file size. The bars
    share one scale, the highest rate shown."""
    tickets = reviewed(conn, [project], milestone)
    months = sorted({month(t) for t in tickets})[-MONTHS:]
    agents = by_agent(tickets)
    monthly = by(tickets, lambda t: m if (m := month(t)) in months else None)
    sizes = by(tickets, size)
    cells = [
        *agents.values(),
        *(q for t in (monthly, sizes) for row in t.values() for q in row.values()),
    ]
    return {
        "agents": agents,
        "months": [(m, f"{datetime.strptime(m, '%Y-%m'):%b}") for m in months],  # noqa: DTZ007
        "monthly": monthly,
        "sizes": [(name, name) for name, _ in SIZES if any(name in s for s in sizes.values())],
        "by_size": sizes,
        "top": max((q.per_ticket for q in cells if not q.few), default=0) or 1,
    }
