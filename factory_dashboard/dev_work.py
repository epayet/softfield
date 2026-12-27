"""What a planted card holds for the developers (F146): ``DevWork``, worked out from the card's
tickets. The board puts it on each card for its developers' view."""

import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from factory_dashboard.queries import depends_on
from runner.router import lead_only


@dataclass(frozen=True)
class DevWork:
    """What a planted card holds for the developers (F146 D4, F206 D1-D3)."""

    look: str  # ``can``, ``waits`` or ``none`` (D3)
    now: int = 0  # developer tickets that can start now
    after: int = 0  # ... that can run once developer tickets before them have
    waiting: int = 0  # ... that wait for a lead ticket
    waits_for: tuple[str, ...] = ()  # those lead tickets, in id order
    # on a ``can`` card: the first lead ticket left, else ``review``; ``review`` too on a card
    # whose every ticket is done
    then: str | None = None
    running: tuple[str, ...] = ()  # running developer tickets (F206 D1)
    with_lead: tuple[str, ...] = ()  # escalated developer tickets (F206 D3)
    blocked: tuple[str, ...] = ()  # blocked developer tickets (F206 D3)
    waits_direction: tuple[str, ...] = ()  # developer tickets with an open direction row (F233)


def _developer_ticket(row: sqlite3.Row, protected: list[str]) -> bool:
    """Whether the developers take this ticket: the runner's rule (F146 D1)."""
    files = json.loads(row["files"]) if row["files"] else []
    return not lead_only(row["kind"] or "", files, protected)


def _dev_resolver(
    rows: dict[str, sqlite3.Row],
    protected: list[str],
    open_directions: frozenset[str],
) -> Callable[[sqlite3.Row], frozenset[str]]:
    """For a ready developer ticket, the unfinished lead-side tickets it waits for, directly or
    through other developer tickets: none means developers alone can run it (F146 D2). A
    dependency that isn't a ready or running developer ticket (set aside, blocked, unknown) is
    named. A dependency with an open direction row counts as lead-side (F233). F206 D1: follows
    a running developer ticket as it follows a ready one."""
    seen: dict[str, frozenset[str]] = {}

    def leads(row: sqlite3.Row) -> frozenset[str]:
        name = row["ticket"]
        if name in seen:
            return seen[name]
        seen[name] = frozenset()  # a cycle adds nothing
        found: set[str] = set()
        for dep in depends_on(row):
            other = rows.get(dep)
            if other is not None and other["state"] == "done":
                continue
            if dep in open_directions:
                found.add(dep)
                continue
            if (
                other is not None
                and other["state"] in ("ready", "running")
                and _developer_ticket(other, protected)
            ):
                found |= leads(other)
            else:
                found.add(dep)
        seen[name] = frozenset(found)
        return seen[name]

    return leads


def _dev_work(
    own: list[sqlite3.Row],
    rows: dict[str, sqlite3.Row],
    leads: Callable[[sqlite3.Row], frozenset[str]],
    protected: list[str],
    open_directions: frozenset[str],
) -> DevWork:
    """D3 and D4's line for one card's tickets (set-aside and removed ones already left out).
    F206: counts running tickets as developers' work; tracks escalated/blocked tickets.
    F233: tracks tickets with an open direction row as lead-side."""
    now = after = waiting = 0
    waits_for: set[str] = set()
    running: list[str] = []
    with_lead: list[str] = []
    blocked: list[str] = []
    waits_direction: list[str] = []
    for t in own:
        if not _developer_ticket(t, protected):
            continue
        state = t["state"]
        if state == "running":
            running.append(t["ticket"])
        elif state == "escalated":
            with_lead.append(t["ticket"])
        elif state == "blocked":
            blocked.append(t["ticket"])
        elif state == "ready":
            if t["ticket"] in open_directions:
                waits_direction.append(t["ticket"])
                waits_for.add(t["ticket"])
                waiting += 1
            else:
                named = leads(t)
                if named:
                    waiting += 1
                    waits_for |= named
                elif all(
                    rows.get(d) is not None and rows[d]["state"] == "done" for d in depends_on(t)
                ):
                    now += 1
                else:
                    after += 1
    if now + after or running:
        look = "can"  # D1: a running developer ticket lights its card
    elif waiting:
        look = "waits"
    elif own and all(t["state"] == "done" for t in own):
        # every ticket done: what is left is Claude's review, not the lead's tickets
        return DevWork("none", then="review")
    else:
        # D3: escalated and blocked tickets are the lead's now, so the card stays faded
        return DevWork("none", with_lead=tuple(with_lead), blocked=tuple(blocked))
    then = None
    if look == "can":
        # what's left after the developers: lead tickets, and developer tickets handed on (D3)
        left = [
            t
            for t in own
            if t["state"] != "done"
            and (t["state"] in ("escalated", "blocked") or not _developer_ticket(t, protected))
        ]
        then = left[0]["ticket"] if left else "review"
    return DevWork(
        look,
        now,
        after,
        waiting,
        tuple(sorted(waits_for)),
        then,
        tuple(running),
        tuple(with_lead),
        tuple(blocked),
        tuple(sorted(waits_direction)),
    )
