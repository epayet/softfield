"""The Agents page (ADR 13 item 3.1, f1 D5, D6): efficiency, who did what, ratings."""

import json
import sqlite3
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from factory_dashboard.bar import render
from factory_dashboard.bench import has_bench
from factory_dashboard.eligibility import eligibility_rows
from factory_dashboard.quality import quality_data
from factory_dashboard.queries import (
    EASY_LEAD_UP_TO,
    LOCAL_ROLES,
    dollars,
    is_developer_attempt,
    lead_split,
    pct,
    usd,
)
from factory_dashboard.web import Db, Now, Project
from runner.ratings import MERGED_FIRST, MERGED_LATER, NOT_MERGED
from runner.ratings import expected as rating_expected

router = APIRouter()

# F80 D1-D3: a ticket's kind by its files' suffixes, a coding game's score, the gap's words.
_PAGES_SUFFIXES = (".html", ".css", ".js")
_PAGES = "Pages"
_CODE_NO_PAGES = "Code, no pages"
_SCORES = {MERGED_FIRST: 1.0, MERGED_LATER: 0.5, NOT_MERGED: 0.0}
_AS_RATED_POINTS = 5
_MIN_TICKETS = 3

ROLES: tuple[str, ...] = (
    "developer",
    "last-attempt",
    "lead-ticket",
    "direction",
    "escalation",
    "checkpoint",
    "review",
    "planner",
)


# f440-06: a role's jobs as a kind of work, in plain words; a role not named here says itself.
_WORK_WORDS = {
    "developer": "developer tickets",
    "last-attempt": "last tries",
    "lead-ticket": "lead tickets",
    "direction": "directions",
    "escalation": "stuck tickets",
    "checkpoint": "checkpoints",
    "checkpoint-shadow": "shadow checkpoints",
    "checkpoint-stand-in": "stand-in checkpoints",
    "pre-review": "first reviews",
    "review": "reviews",
    "planner": "replies to you",
    "report": "weekly reports",
    "narrative": "session stories",
    "setup": "project setups",
    "bench": "replays",
}
_PROBE = "probe"  # the runner's "is Claude back" check: no kind of work beside a real one
_PROBE_ONLY = "only answers the runner's checks"
_MAX_KINDS = 3
_MAX_READOUTS = 3  # besides Spent


@dataclass(frozen=True)
class Plate:
    """An agent's machine plate: its work in words and its (value, words) readouts."""

    agent: str
    work: str
    readouts: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Efficiency:
    agent: str
    jobs: int
    merged: int
    attempt_tickets: int
    first_attempt_pass: float | None
    attempts_per_merge: float | None
    minutes_per_merge: float | None
    tokens_per_merge: float | None
    escalation_rate: float | None
    most_failed_gate: str
    dollars: float
    # Set on the rows under an agent's that split its jobs by model.
    model: str | None = None


# Jobs whose model is NULL or '': models are recorded since 2026-10-02 (f2-04, f4-17).
NOT_RECORDED = "model not recorded"
NOT_RECORDED_LABEL = f"before 2 Oct ({NOT_RECORDED})"


def _only(project: str, milestone: str | None) -> tuple[str, list[str]]:
    """The Agents page's project and milestone filter (f439-03 D3): the condition's text and
    its parameters, built once for the page's queries. The project and the milestone stay ``?``
    parameters, never written into the SQL text."""
    cond = "p.name = ?"
    params: list[str] = [project]
    if milestone:
        cond += " AND m.key = ?"
        params.append(milestone)
    return cond, params


def efficiency(
    conn: sqlite3.Connection,
    project: str,
    milestone: str | None = None,
) -> list[Efficiency]:
    base_cond, base_params = _only(project, milestone)
    where_clause = " WHERE " + base_cond
    agents = conn.execute(
        "SELECT DISTINCT j.agent FROM jobs j"  # noqa: S608
        " JOIN runs r ON r.id = j.run_id"
        " JOIN projects p ON p.id = r.project_id"
        " LEFT JOIN milestones m ON m.id = j.milestone_id" + where_clause,
        base_params,
    ).fetchall()

    found = []
    for ag in agents:
        agent = ag["agent"]
        agent_cond = base_cond + " AND j.agent = ?"
        agent_params = [*base_params, agent]
        rows = conn.execute(
            "SELECT j.*, t.merged_by FROM jobs j"  # noqa: S608
            " JOIN runs r ON r.id = j.run_id"
            " JOIN projects p ON p.id = r.project_id"
            " LEFT JOIN milestones m ON m.id = j.milestone_id"
            " LEFT JOIN tickets t ON t.id = j.ticket_id" + " WHERE " + agent_cond,
            agent_params,
        ).fetchall()
        found.append(_efficiency(conn, agent, rows))

        # One row per model, under the agent's, when its jobs ran on more than one (f2-07).
        by_model: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for r in rows:
            by_model[r["model"] or NOT_RECORDED].append(r)
        if len(by_model) > 1:
            for m, jobs in by_model.items():
                model_name = NOT_RECORDED_LABEL if m == NOT_RECORDED else m
                found.append(_efficiency(conn, agent, jobs, model_name))
    return found


def agents_at_work(conn: sqlite3.Connection, project: str, since: datetime) -> set[str]:
    """Agents with at least one job since ``since``, a bench replay not counted: trying an agent
    out on a finished ticket is no work of its own."""
    cond, params = _only(project, None)
    rows = conn.execute(
        "SELECT DISTINCT j.agent FROM jobs j"  # noqa: S608
        " JOIN runs r ON r.id = j.run_id"
        " JOIN projects p ON p.id = r.project_id"
        " WHERE " + cond + " AND julianday(j.started) >= julianday(?) AND j.role != 'bench'",
        [*params, since.isoformat()],
    ).fetchall()
    return {r["agent"] for r in rows}


def _efficiency(
    conn: sqlite3.Connection,
    agent: str,
    rows: Sequence[sqlite3.Row],
    model: str | None = None,
) -> Efficiency:
    """One row of the efficiency table, over ``rows``: an agent's jobs, or one model's."""
    total_jobs = len(rows)
    # Tickets, not jobs: three attempts at one merged ticket are one merge.
    merged = len({r["ticket_id"] for r in rows if r["ticket_id"] and r["merged_by"] == agent})

    developer_rows = [r for r in rows if r["role"] in LOCAL_ROLES]
    attempt_rows = [r for r in developer_rows if is_developer_attempt(r)]
    attempt_ticket_ids = {r["ticket_id"] for r in attempt_rows if r["ticket_id"]}
    attempt_tickets = len(attempt_ticket_ids)

    # Developer merges only: tickets in attempt_ticket_ids merged by this agent (D5).
    dev_merged = len(
        {
            r["ticket_id"]
            for r in rows
            if r["ticket_id"] in attempt_ticket_ids and r["merged_by"] == agent
        }
    )

    first_pass = None
    if attempt_tickets:
        first = sum(
            1
            for tid in attempt_ticket_ids
            if len([r for r in attempt_rows if r["ticket_id"] == tid]) == 1
            and any(r["outcome"] == "passed" for r in attempt_rows if r["ticket_id"] == tid)
        )
        first_pass = round(first / attempt_tickets * 100)

    attempts_per_m = round(len(attempt_rows) / dev_merged, 1) if dev_merged else None

    total_seconds = sum(_secs(r["started"], r["ended"]) for r in developer_rows)
    minutes_per_m = round(total_seconds / 60 / dev_merged, 1) if dev_merged else None

    # Only developer jobs' tokens (D5).
    total_tokens = sum(
        (r["tokens_in"] or 0) + (r["tokens_cached"] or 0) + (r["tokens_out"] or 0)
        for r in developer_rows
    )
    tokens_per_m = round(total_tokens / dev_merged) if dev_merged else None

    esc_rate = None
    if attempt_tickets and attempt_ticket_ids:
        placeholders = ",".join(["?"] * len(attempt_ticket_ids))
        esc_count = conn.execute(
            "SELECT count(DISTINCT ticket_id) FROM jobs"  # noqa: S608
            " WHERE ticket_id IN (" + placeholders + ")"
            " AND role = 'escalation'",
            list(attempt_ticket_ids),
        ).fetchone()[0]
        esc_rate = round(esc_count / attempt_tickets * 100)

    gate_fails: dict[str, int] = defaultdict(int)
    for r in rows:
        gates = r["gates"]
        if isinstance(gates, str):
            gates = json.loads(gates)
        if isinstance(gates, list):
            for g in gates:
                if g.get("ok") is False:
                    gate_fails[g["name"]] += 1
    most_failed = max(gate_fails, key=lambda k: gate_fails[k]) if gate_fails else ""

    return Efficiency(
        agent=agent,
        jobs=total_jobs,
        merged=merged,
        attempt_tickets=attempt_tickets,
        first_attempt_pass=first_pass,
        attempts_per_merge=attempts_per_m,
        minutes_per_merge=minutes_per_m,
        tokens_per_merge=tokens_per_m,
        escalation_rate=esc_rate,
        most_failed_gate=most_failed or "–",
        dollars=sum(dollars(r) for r in rows),
        model=model,
    )


def _secs(started: str | None, ended: str | None) -> int:
    if not started or not ended:
        return 0
    s = datetime.fromisoformat(started)
    e = datetime.fromisoformat(ended)
    return max(0, int((e - s).total_seconds()))


def agents_roles(
    conn: sqlite3.Connection,
    project: str,
    milestone: str | None = None,
    only: set[str] | None = None,
) -> tuple[list[str], tuple[str, ...], dict[str, dict[str, int]]]:
    """Who did what: the agents (those in ``only``, when given), the roles one of them has done,
    and each pair's jobs."""
    base_cond, base_params = _only(project, milestone)
    where_clause = " WHERE " + base_cond
    agents = conn.execute(
        "SELECT DISTINCT j.agent FROM jobs j"  # noqa: S608
        " JOIN runs r ON r.id = j.run_id"
        " JOIN projects p ON p.id = r.project_id"
        " LEFT JOIN milestones m ON m.id = j.milestone_id" + where_clause,
        base_params,
    ).fetchall()
    agent_names = [a["agent"] for a in agents if only is None or a["agent"] in only]
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in conn.execute(
        "SELECT j.agent, j.role FROM jobs j"  # noqa: S608
        " JOIN runs r ON r.id = j.run_id"
        " JOIN projects p ON p.id = r.project_id"
        " LEFT JOIN milestones m ON m.id = j.milestone_id" + where_clause,
        base_params,
    ).fetchall():
        counts[row["agent"]][row["role"]] += 1
    done = {role for name in agent_names for role in counts[name]}
    roles = (*(r for r in ROLES if r in done), *sorted(done - set(ROLES)))
    return agent_names, roles, dict(counts)


def _work(jobs: Mapping[str, int]) -> str:
    """The kinds of work in an agent's jobs by role, most first, ties in ``ROLES``' order."""
    kinds = sorted(
        (role for role in jobs if role != _PROBE),
        key=lambda r: (-jobs[r], ROLES.index(r) if r in ROLES else len(ROLES), r),
    )
    return ", ".join(_WORK_WORDS.get(r, r) for r in kinds[:_MAX_KINDS]) or _PROBE_ONLY


def _spent(amount: float) -> str:
    """Whole dollars, ``$0`` included; under a dollar keeps its cents, so it doesn't read ``$0``."""
    return usd(amount) if 0 < amount < 1 else f"${round(amount):,}"


def machine_plates(
    rows: Sequence[Efficiency], counts: Mapping[str, Mapping[str, int]]
) -> list[Plate]:
    """A plate per agent's row, the one that spent the most first. Its readouts are the first
    three it has something to say in, then what it spent."""
    plates = []
    for e in sorted(rows, key=lambda e: (-e.dollars, -e.jobs, e.agent)):
        jobs = counts.get(e.agent, {})
        numbers = (
            (f"{e.merged:,}" if e.merged else "", "Merged"),
            (pct(e.first_attempt_pass) if e.first_attempt_pass else "", "First time"),
            (f"{jobs['review']:,}" if jobs.get("review") else "", "Reviews"),
            (f"{jobs['planner']:,}" if jobs.get("planner") else "", "Replies to you"),
            (f"{jobs['checkpoint']:,}" if jobs.get("checkpoint") else "", "Checkpoints"),
            (str(e.minutes_per_merge) if e.minutes_per_merge else "", "Minutes a merge"),
        )
        has = [(value, words) for value, words in numbers if value][:_MAX_READOUTS]
        plates.append(Plate(e.agent, _work(jobs), (*has, (_spent(e.dollars), "Spent"))))
    return plates


def lead_split_data(
    conn: sqlite3.Connection,
    project: str,
    milestone: str | None = None,
) -> dict[str, object]:
    """Lead tickets by model (D4): rows from ``lead_split`` for the page's filter."""
    rows = lead_split(conn, project, key=milestone)
    non_opus = [r for r in rows if r.agent != "claude-opus"]
    total_dollars = sum(r.dollars for r in non_opus)
    total_would_have = sum(r.would_have for r in non_opus)
    total_saved = sum(r.saved for r in non_opus)
    # Both bars to one scale: the longer one fills its track
    longest = max(total_dollars, total_would_have)
    opus_pct = round(total_would_have / longest * 100) if longest else 0
    sonnet_pct = round(total_dollars / longest * 100) if longest else 0
    gap = total_dollars - total_would_have
    return {
        "rows": rows,
        "tickets": sum(r.tickets for r in non_opus),
        "step_ups": sum(r.step_ups for r in non_opus),
        "total_dollars": total_dollars,
        "total_would_have": total_would_have,
        "total_saved": total_saved,
        "opus_pct": opus_pct,
        "sonnet_pct": sonnet_pct,
        # How much less (or more) Sonnet cost than Opus would have; None with nothing to compare
        "gap_pct": round(abs(gap) / total_would_have * 100) if total_would_have else None,
        "gap_word": "more" if gap > 0 else "less",
        "easy_up_to": EASY_LEAD_UP_TO,
        "has_non_opus": bool(non_opus),
    }


def work_kind(files: list[str] | None) -> str:
    """The kind of a ticket from its ``files:`` (D1).

    **Pages** when any file ends in ``.html``, ``.css`` or ``.js``;
    else **Code, no pages**.
    """
    if any(f.endswith(_PAGES_SUFFIXES) for f in files or ()):
        return _PAGES
    return _CODE_NO_PAGES


def _gap_words(tickets: int, gap: int) -> str:
    """D3: the gap in points, in words; under 3 tickets there is nothing to say."""
    if tickets < _MIN_TICKETS:
        return "too few to say"
    if gap > _AS_RATED_POINTS:
        return "better"
    if gap < -_AS_RATED_POINTS:
        return "worse"
    return "as rated"


def by_kind_data(
    conn: sqlite3.Connection,
    project: str,
    milestone: str | None = None,
) -> dict[str, list[dict[str, object]]]:
    """By kind of work (F80 D2): one row per agent and kind with its coding games' count, average
    score and average expected, in whole percent, and the gap's words. Bench games and finding
    penalties carry other results and are left out; so is a game whose ticket has no difficulty."""
    base_cond, base_params = _only(project, milestone)
    rows = conn.execute(
        (
            "SELECT rc.agent, rc.before, rc.result, t.files,"  # noqa: S608
            " COALESCE(t.difficulty_corrected, t.difficulty) AS difficulty"
            " FROM rating_changes rc"
            " JOIN tickets t ON t.id = rc.ticket_id"
            " JOIN projects p ON p.id = t.project_id"
            " LEFT JOIN milestones m ON m.id = t.milestone_id"
            " WHERE " + base_cond + " AND rc.skill = 'coding'"
            " AND rc.result IN (?, ?, ?)"
            " AND COALESCE(t.difficulty_corrected, t.difficulty) IS NOT NULL"
        ),
        [*base_params, *_SCORES],
    ).fetchall()

    groups: dict[tuple[str, str], list[sqlite3.Row]] = defaultdict(list)
    for r in rows:
        kind = work_kind(json.loads(r["files"]) if r["files"] else None)
        groups[(r["agent"], kind)].append(r)

    out: list[dict[str, object]] = []
    for (agent, kind), games in sorted(groups.items()):
        score = round(100 * sum(_SCORES[g["result"]] for g in games) / len(games))
        expected = round(
            100 * sum(rating_expected(g["before"], g["difficulty"]) for g in games) / len(games)
        )
        out.append(
            {
                "agent": agent,
                "kind": kind,
                "tickets": len(games),
                "score": score,
                "expected": expected,
                "gap": score - expected,
                "gap_words": _gap_words(len(games), score - expected),
                "few": len(games) < _MIN_TICKETS,
            }
        )
    return {"rows": out}


def rating_data(
    conn: sqlite3.Connection,
    project: str,
    milestone: str | None = None,
) -> dict[str, Sequence[str] | Sequence[float]]:
    base_cond, base_params = _only(project, milestone)
    where_clause = " WHERE " + base_cond
    changes = conn.execute(
        (
            "SELECT agent, skill, at, after FROM rating_changes"  # noqa: S608
            " JOIN tickets t ON t.id = rating_changes.ticket_id"
            " JOIN projects p ON p.id = t.project_id"
            " LEFT JOIN milestones m ON m.id = t.milestone_id" + where_clause + " ORDER BY at"
        ),
        base_params,
    ).fetchall()
    return {
        "labels": [c["at"] for c in changes],
        "agents": [c["agent"] for c in changes],
        "skills": [c["skill"] for c in changes],
        "scores": [c["after"] for c in changes],
    }


@router.get("/agents", response_class=HTMLResponse)
def agents_page(
    request: Request,
    conn: Db,
    project: Project,
    now: Now,
    milestone: str | None = None,
) -> HTMLResponse:
    at_work = agents_at_work(conn, project, now - timedelta(days=30))
    rows = efficiency(conn, project, milestone)
    agent_names, roles, counts = agents_roles(conn, project, milestone, only=at_work)
    ratings = rating_data(conn, project, milestone)
    by_kind = by_kind_data(conn, project, milestone)
    lead = lead_split_data(conn, project, milestone)
    working = [e for e in rows if e.agent in at_work and not e.model]
    return render(
        request,
        conn,
        project,
        "agents.html",
        {
            "active": "/agents",
            "plates": machine_plates(working, counts),
            "efficiency": working,
            "by_model": [e for e in rows if e.model],
            "unused": [e for e in rows if e.agent not in at_work and not e.model],
            "agent_names": agent_names,
            "roles": roles,
            "counts": counts,
            "ratings": ratings,
            "by_kind": by_kind,
            "faults": quality_data(conn, project, milestone),
            "lead": lead,
            "eligible": eligibility_rows(conn, project),
            "milestone": milestone,
            "agents_at_work": len(at_work),
            "has_bench": has_bench(conn, project),
        },
        is_factory_wide=True,
    )
