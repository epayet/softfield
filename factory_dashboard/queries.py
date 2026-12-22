"""The numbers a milestone review needs (f1 D7, ADR 14 item 16), shared by ``runner report``
and the dashboard's pages.

Plain functions over a read-only connection that return data, never text. Dollars are
API-equivalent: a Claude job's ``cost_usd``, or its token-equivalents at ≈$4 per 1M when the
cost wasn't kept. Local jobs cost nothing. The lead is a role, not a harness: a job is the
lead's when its role is one of ``LEAD_ROLES``, so Sonnet doing a developer's ticket is a
developer (factory-f1 finding 5).
"""

import json
import re
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import overload

from runner.tasks import (
    BUGS,
    Task,
    blocked_ids,
    early_for,
    milestone_order,
    pick_next,
    pulls,
    short_key,
)
from runner.tasks import run_order as _run_order
from runner.tasks import task_place as _task_place
from runner.usage import CACHE_READ_WEIGHT, OUTPUT_WEIGHT

DOLLARS_PER_TOKEN = 4 / 1_000_000  # per token-equivalent (D7)


@overload
def local(at: str | datetime) -> datetime: ...
@overload
def local(at: None) -> None: ...
@overload
def local(at: str | datetime | None) -> datetime | None: ...
def local(at: str | datetime | None) -> datetime | None:
    """A stored time in the machine's zone, for a page to print (F187 D3). A naive value counts
    as UTC."""
    if at is None:
        return None
    moment = datetime.fromisoformat(at) if isinstance(at, str) else at
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone()


# D7's seed: the lead's M4 tickets L0–L3 took 3.5M token-equivalents for 1,979 lines.
SEED_TOKENS_PER_LINE = 3_500_000 / 1979
SEED_DOLLARS_PER_LINE = SEED_TOKENS_PER_LINE * DOLLARS_PER_TOKEN
LEAD_PREFIX = "claude-"  # Claude's agents, whose jobs cost dollars, whatever their role
LOCAL_ROLES = ("developer", "last-attempt")  # a developer's attempts at a ticket
LEAD_ROLES = ("lead-ticket", "direction", "escalation", "checkpoint", "review", "narrative")
UNKNOWN_AGENT = "backfill-unknown"  # D6
PAUSE = "pause"  # the runner's usage event while the owner pauses it (`runner.requests`)
SEVERITIES = ("blocking", "should-fix", "nit")
EASY_LEAD_UP_TO = 4  # Sonnet takes difficulty 4 and below (ADR 32)


def connect(path: Path) -> sqlite3.Connection:
    """The metrics database, read-only; a missing file is an ``OperationalError``."""
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


@dataclass(frozen=True)
class Spend:
    """What some jobs used; ``agent`` is set on a per-agent line."""

    jobs: int = 0
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0
    dollars: float = 0.0
    agent: str | None = None

    @property
    def tokens(self) -> int:
        return self.tokens_in + self.tokens_cached + self.tokens_out

    @property
    def token_equivalents(self) -> float:
        """Input-token equivalents, weighted by price (``runner.usage``)."""
        return (
            self.tokens_in
            + CACHE_READ_WEIGHT * self.tokens_cached
            + OUTPUT_WEIGHT * self.tokens_out
        )


@dataclass(frozen=True)
class MilestoneResults:
    key: str
    title: str | None
    tickets: int
    merged: int
    developer_tickets: int  # developer tickets with at least one attempt
    first_attempt: int  # of those, merged after one attempt that passed
    attempts: int
    escalations: int
    directions: int
    checkpoints: int
    review_rounds: int
    findings: dict[str, int]  # by severity, most severe first
    local: Spend
    claude: Spend
    agents: tuple[Spend, ...]

    @property
    def pass_rate(self) -> float | None:
        return self.first_attempt / self.developer_tickets if self.developer_tickets else None


@dataclass(frozen=True)
class Savings:
    """D7's savings from delegating, in dollars with token-equivalents underneath. ``agents``
    splits them per developer agent; a per-agent line has ``agent`` set."""

    tickets: int = 0
    lines: int = 0  # merged by the developer itself
    doing_itself: float = 0.0
    supporting: float = 0.0
    doing_itself_tokens: float = 0.0
    supporting_tokens: float = 0.0
    agent: str | None = None
    agents: tuple["Savings", ...] = field(default=())

    @property
    def net(self) -> float:
        return self.doing_itself - self.supporting


@dataclass(frozen=True)
class Trend:
    results: MilestoneResults
    savings: Savings


@dataclass(frozen=True)
class LeadRow:
    """One row of the lead split: per agent and difficulty band, how the lead tickets went."""

    band: str
    agent: str
    tickets: int = 0
    merged: int = 0
    first_time: int = 0
    step_ups: int = 0
    dollars: float = 0.0
    would_have: float = 0.0
    saved: float = 0.0
    reviewed: int = 0
    should_fix: int = 0
    blocking: int = 0


# --- helpers -------------------------------------------------------------------------------


def is_claude(agent: str | None) -> bool:
    """Whether the agent's jobs cost dollars (and are counted in token-equivalents)."""
    return bool(agent) and str(agent).startswith(LEAD_PREFIX)


def _is_lead(job: sqlite3.Row) -> bool:
    return job["role"] in LEAD_ROLES


def _equivalents(job: sqlite3.Row) -> float:
    return (
        (job["tokens_in"] or 0)
        + CACHE_READ_WEIGHT * (job["tokens_cached"] or 0)
        + OUTPUT_WEIGHT * (job["tokens_out"] or 0)
    )


def dollars(job: sqlite3.Row) -> float:
    """A job's API-equivalent dollars: its cost, or its tokens priced; 0 for a free agent."""
    if not is_claude(job["agent"]):
        return 0.0
    if job["cost_usd"] is not None:
        return float(job["cost_usd"])
    return _equivalents(job) * DOLLARS_PER_TOKEN


def _spend(jobs: Sequence[sqlite3.Row], agent: str | None = None) -> Spend:
    return Spend(
        jobs=len(jobs),
        tokens_in=sum(j["tokens_in"] or 0 for j in jobs),
        tokens_cached=sum(j["tokens_cached"] or 0 for j in jobs),
        tokens_out=sum(j["tokens_out"] or 0 for j in jobs),
        dollars=sum(dollars(j) for j in jobs),
        agent=agent,
    )


def _project_id(conn: sqlite3.Connection, project: str) -> int | None:
    row = conn.execute("SELECT id FROM projects WHERE name = ?", (project,)).fetchone()
    return int(row["id"]) if row else None


def _milestones(conn: sqlite3.Connection, project: str) -> list[sqlite3.Row]:
    """The project's milestones, oldest first (by when they started, then by key)."""
    rows = conn.execute(
        "SELECT m.* FROM milestones m JOIN projects p ON p.id = m.project_id WHERE p.name = ?",
        (project,),
    ).fetchall()

    def order(m: sqlite3.Row) -> tuple[int, float, tuple[str, int]]:
        started = m["started"]
        at = datetime.fromisoformat(started).timestamp() if started else 0.0
        return (0 if started else 1, at, milestone_order(m["key"]))

    return sorted(rows, key=order)


def _milestone(conn: sqlite3.Connection, project: str, key: str) -> sqlite3.Row | None:
    return next((m for m in _milestones(conn, project) if m["key"] == key), None)


def _tickets(conn: sqlite3.Connection, milestone_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM tickets WHERE milestone_id = ? ORDER BY ticket", (milestone_id,)
    ).fetchall()


def _jobs(conn: sqlite3.Connection, milestone_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM jobs WHERE milestone_id = ? ORDER BY id", (milestone_id,)
    ).fetchall()


def _by_ticket(jobs: Iterable[sqlite3.Row]) -> dict[int, list[sqlite3.Row]]:
    found: dict[int, list[sqlite3.Row]] = defaultdict(list)
    for job in jobs:
        if job["ticket_id"] is not None:
            found[job["ticket_id"]].append(job)
    return found


# --- milestone results ---------------------------------------------------------------------


def milestone_results(conn: sqlite3.Connection, project: str, key: str) -> MilestoneResults | None:
    """A milestone's tickets, attempts, Claude jobs, findings and spend; None if unknown."""
    m = _milestone(conn, project, key)
    if m is None:
        return None
    jobs = _jobs(conn, m["id"])
    tickets = [t for t in _tickets(conn, m["id"]) if t["state"] != "removed"]
    attempts = _by_ticket(j for j in jobs if j["role"] in LOCAL_ROLES)
    developer = [t for t in tickets if t["kind"] == "developer" and attempts.get(t["id"])]
    first = [
        t
        for t in developer
        if t["commit"]
        and len(attempts[t["id"]]) == 1
        and attempts[t["id"]][0]["outcome"] == "passed"
    ]
    roles = Counter(j["role"] for j in jobs)
    rounds = m["review_rounds"]
    if rounds is None:
        rounds = len({j["attempt"] for j in jobs if j["role"] == "review"})
    by_agent: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for job in jobs:
        by_agent[job["agent"]].append(job)
    return MilestoneResults(
        key=key,
        title=m["title"],
        tickets=len(tickets),
        merged=sum(1 for t in tickets if t["commit"]),
        developer_tickets=len(developer),
        first_attempt=len(first),
        attempts=sum(len(a) for a in attempts.values()),
        escalations=roles["escalation"],
        directions=roles["direction"],
        checkpoints=roles["checkpoint"],
        review_rounds=int(rounds),
        findings=_findings(conn, m["id"]),
        local=_spend([j for j in jobs if not is_claude(j["agent"])]),
        claude=_spend([j for j in jobs if is_claude(j["agent"])]),
        agents=tuple(_spend(by_agent[a], agent=a) for a in sorted(by_agent)),
    )


def _findings(conn: sqlite3.Connection, milestone_id: int) -> dict[str, int]:
    rows = conn.execute(
        "SELECT ifnull(severity, 'unknown') AS severity, count(*) AS n FROM findings"
        " WHERE milestone_id = ? GROUP BY 1",
        (milestone_id,),
    ).fetchall()
    counts = {row["severity"]: int(row["n"]) for row in rows}
    ordered = [s for s in SEVERITIES if s in counts] + sorted(set(counts) - set(SEVERITIES))
    return {s: counts[s] for s in ordered}


# --- savings (D7) --------------------------------------------------------------------------


def _lead_rates(conn: sqlite3.Connection, project_id: int) -> dict[int, tuple[float, float]]:
    """The lead's measured (dollars, token-equivalents) per line, by difficulty, from its
    merged tickets whose Claude jobs were recorded."""
    rows = conn.execute(
        'SELECT t.id AS ticket_id, t.kind, t."commit", t.difficulty, t.lines_changed,'
        " j.cost_usd, j.tokens_in, j.tokens_cached, j.tokens_out, j.role, j.agent FROM tickets t"
        " LEFT JOIN jobs j ON j.ticket_id = t.id WHERE t.project_id = ? AND t.kind = 'lead'",
        (project_id,),
    ).fetchall()
    # each row is a lead ticket with one of its jobs (none: the job's columns are NULL)
    grouped: dict[int, list[sqlite3.Row]] = defaultdict(list)
    for row in rows:
        grouped[row["ticket_id"]].append(row)
    return _rates_of((group[0], group) for group in grouped.values())


def _rates_of(
    tickets: Iterable[tuple[sqlite3.Row, Sequence[sqlite3.Row]]],
) -> dict[int, tuple[float, float]]:
    """``_lead_rates`` over a project's tickets, each with its jobs."""
    totals: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
    for ticket, jobs in tickets:
        if (
            ticket["kind"] != "lead"
            or ticket["commit"] is None
            or not (ticket["lines_changed"] or 0) > 0
            or ticket["difficulty"] is None
        ):
            continue
        total = totals[ticket["difficulty"]]
        # Count each merged lead ticket once for the denominator, regardless of jobs.
        total[2] += ticket["lines_changed"]
        # Only sum dollars and tokens from lead-role jobs; non-lead jobs contribute none.
        for job in jobs:
            if job["role"] in LEAD_ROLES:
                total[0] += dollars(job)
                total[1] += _equivalents(job)
    return {
        d: (dollars / lines, tokens / lines)
        for d, (dollars, tokens, lines) in totals.items()
        if lines > 0
    }


def _merged_itself(ticket: sqlite3.Row, jobs: Sequence[sqlite3.Row]) -> bool:
    """Whether a developer merged the ticket: its merger tried it, or did none of the lead's
    jobs on it (an escalation's finish is the lead's merge)."""
    merger = ticket["merged_by"]
    if not merger:
        return False
    if any(j["agent"] == merger and j["role"] in LOCAL_ROLES for j in jobs):
        return True
    return not any(j["agent"] == merger and _is_lead(j) for j in jobs)


def _developer_of(ticket: sqlite3.Row, jobs: Sequence[sqlite3.Row], merged_itself: bool) -> str:
    """Who a delegated ticket went to: who merged it, or who last tried it."""
    if merged_itself:
        return str(ticket["merged_by"])
    tried = [j["agent"] for j in jobs if j["role"] in LOCAL_ROLES]
    return str(tried[-1]) if tried else UNKNOWN_AGENT


def _add(parts: Sequence[Savings], agent: str | None = None) -> Savings:
    return Savings(
        tickets=sum(p.tickets for p in parts),
        lines=sum(p.lines for p in parts),
        doing_itself=sum(p.doing_itself for p in parts),
        supporting=sum(p.supporting for p in parts),
        doing_itself_tokens=sum(p.doing_itself_tokens for p in parts),
        supporting_tokens=sum(p.supporting_tokens for p in parts),
        agent=agent,
    )


def _combine(per_agent: Sequence[Savings]) -> Savings:
    groups: dict[str, list[Savings]] = defaultdict(list)
    for part in per_agent:
        groups[part.agent or UNKNOWN_AGENT].append(part)
    agents = tuple(_add(groups[name], agent=name) for name in sorted(groups))
    return replace(_add(per_agent), agents=agents)


def _milestone_savings(
    conn: sqlite3.Connection,
    milestone_id: int,
    rates: dict[int, tuple[float, float]] | None = None,
) -> Savings:
    """Per delegated ticket: what the lead would have spent on the lines its developer merged,
    against the lead's jobs on it, the attempts of a developer that costs dollars (Sonnet),
    and its share of the lead's milestone-wide jobs (reviews, checkpoints)."""
    return _savings_of(_jobs(conn, milestone_id), _tickets(conn, milestone_id), rates)


def _savings_of(
    jobs: Sequence[sqlite3.Row],
    tickets: Sequence[sqlite3.Row],
    rates: dict[int, tuple[float, float]] | None,
) -> Savings:
    """``_milestone_savings`` over the milestone's ``jobs`` (by id) and ``tickets`` (by key)."""
    by_ticket = _by_ticket(jobs)
    worked = [t for t in tickets if t["commit"] or by_ticket.get(t["id"])]
    if not worked:
        return Savings()
    wide = [j for j in jobs if j["ticket_id"] is None and _is_lead(j)]
    share_dollars = sum(dollars(j) for j in wide) / len(worked)
    share_tokens = sum(_equivalents(j) for j in wide) / len(worked)
    parts = []
    for ticket in worked:
        if ticket["kind"] != "developer":
            continue
        own = by_ticket.get(ticket["id"], [])
        merged_itself = _merged_itself(ticket, own)
        lines = int(ticket["lines_changed"] or 0) if merged_itself else 0
        per_line = (
            rates.get(ticket["difficulty"], (SEED_DOLLARS_PER_LINE, SEED_TOKENS_PER_LINE))
            if rates is not None
            else (SEED_DOLLARS_PER_LINE, SEED_TOKENS_PER_LINE)
        )
        paid = [
            j for j in own if _is_lead(j) or (j["role"] in LOCAL_ROLES and is_claude(j["agent"]))
        ]
        parts.append(
            Savings(
                tickets=1,
                lines=lines,
                doing_itself=lines * per_line[0],
                doing_itself_tokens=lines * per_line[1],
                supporting=sum(dollars(j) for j in paid) + share_dollars,
                supporting_tokens=sum(_equivalents(j) for j in paid) + share_tokens,
                agent=_developer_of(ticket, own, merged_itself),
            )
        )
    return _combine(parts)


def savings(
    conn: sqlite3.Connection,
    project: str,
    key: str | None = None,
    rates: dict[int, tuple[float, float]] | None = None,
) -> Savings:
    """D7's savings for one milestone, or for all of them with no ``key``."""
    project_id = _project_id(conn, project)
    if project_id is None:
        return Savings()
    if rates is None:
        rates = _lead_rates(conn, project_id)
    parts = [
        _milestone_savings(conn, m["id"], rates)
        for m in _milestones(conn, project)
        if key is None or m["key"] == key
    ]
    return _combine([agent for part in parts for agent in part.agents])


def savings_by_milestone(
    conn: sqlite3.Connection, jobs: Sequence[sqlite3.Row], wanted: Iterable[tuple[str, str]]
) -> dict[tuple[str, str], Savings]:
    """``savings(conn, project, key)`` for each ``(project, key)`` of ``wanted`` (a key it
    doesn't know: none), from ``jobs``, every job in the database by id, which the caller read
    once (F59 D10): a week's report needs hundreds of milestones, and reading the jobs again
    for each made its page take seconds."""
    wanted = set(wanted)
    rows = conn.execute(
        "SELECT m.id, m.key, p.name AS project, p.id AS project_id FROM milestones m"
        " JOIN projects p ON p.id = m.project_id"
    ).fetchall()
    milestones = [m for m in rows if (m["project"], m["key"]) in wanted]
    projects = {m["project_id"] for m in milestones}
    tickets: dict[int, list[sqlite3.Row]] = defaultdict(list)  # by project
    for ticket in conn.execute("SELECT * FROM tickets ORDER BY ticket").fetchall():
        if ticket["project_id"] in projects:
            tickets[ticket["project_id"]].append(ticket)
    by_ticket = _by_ticket(jobs)
    by_milestone: dict[int, list[sqlite3.Row]] = defaultdict(list)
    for job in jobs:
        by_milestone[job["milestone_id"]].append(job)
    rates = {p: _rates_of((t, by_ticket.get(t["id"], [])) for t in tickets[p]) for p in projects}
    found = {}
    for m in milestones:
        own = [t for t in tickets[m["project_id"]] if t["milestone_id"] == m["id"]]
        part = _savings_of(by_milestone[m["id"]], own, rates[m["project_id"]])
        found[(m["project"], m["key"])] = _combine(list(part.agents))
    return found


# --- lead split (F179 D1, D2, D3) -------------------------------------------------------


def _opus_mean_by_diff(
    conn: sqlite3.Connection, project_id: int
) -> tuple[dict[int, float], float | None]:
    """Opus's mean dollars per merged lead ticket, by difficulty and overall.

    Only counts tickets where Opus is the owner (first real attempt) and
    the ticket is merged (has a passed job).
    """
    rows = conn.execute(
        "SELECT t.id, t.difficulty FROM tickets t "
        "WHERE t.project_id = ? AND t.kind = 'lead' "
        'AND t."commit" IS NOT NULL AND t.difficulty IS NOT NULL',
        (project_id,),
    ).fetchall()
    totals: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0])
    overall_total: float = 0.0
    overall_count: float = 0.0
    for ticket in rows:
        owner = _ticket_owner(conn, ticket["id"])
        if owner != "claude-opus":
            continue
        if not conn.execute(
            "SELECT 1 FROM jobs WHERE ticket_id = ? AND outcome = 'passed' LIMIT 1",
            (ticket["id"],),
        ).fetchone():
            continue
        roles = ("lead-ticket", "direction", "escalation", "checkpoint", "review", "narrative")
        marks = ", ".join("?" for _ in roles)
        jobs = conn.execute(
            "SELECT * FROM jobs WHERE ticket_id = ? "  # noqa: S608, UP031
            "AND agent = 'claude-opus' "
            "AND role IN (%s)" % marks,
            (ticket["id"], *roles),
        ).fetchall()
        if not jobs:
            continue
        total_cost = sum(dollars(j) for j in jobs)
        totals[ticket["difficulty"]][0] += total_cost
        totals[ticket["difficulty"]][1] += 1.0
        overall_total += total_cost
        overall_count += 1.0
    by_diff = {d: total / count for d, (total, count) in totals.items() if count > 0}
    overall = overall_total / overall_count if overall_count > 0 else None
    return by_diff, overall


def _ticket_owner(conn: sqlite3.Connection, ticket_id: int) -> str | None:
    """The owner of a lead ticket: agent of its first lead-ticket job that is an attempt.
    Jobs with note 'parked' or 'interrupted' are not attempts."""
    roles = ("lead-ticket", "direction", "escalation", "checkpoint", "review", "narrative")
    marks = ", ".join("?" for _ in roles)
    all_jobs = conn.execute(
        "SELECT agent, note FROM jobs WHERE ticket_id = ? "  # noqa: S608, UP031
        "AND role IN (%s) "
        "ORDER BY id ASC" % marks,
        (ticket_id, *roles),
    ).fetchall()
    for j in all_jobs:
        if j["note"] not in ("parked", "interrupted"):
            return str(j["agent"])
    return None


def _ticket_first_started(conn: sqlite3.Connection, ticket_id: int) -> str | None:
    """The first job's started time for a ticket."""
    row = conn.execute(
        "SELECT started FROM jobs WHERE ticket_id = ? AND started IS NOT NULL "
        "ORDER BY started ASC LIMIT 1",
        (ticket_id,),
    ).fetchone()
    return str(row["started"]) if row else None


def _ticket_is_reviewed(conn: sqlite3.Connection, milestone_id: int, ticket_id: int) -> bool:
    """Whether a ticket's milestone has a passed review job."""
    row = conn.execute(
        "SELECT 1 FROM jobs WHERE milestone_id = ? AND role = 'review' "
        "AND outcome = 'passed' LIMIT 1",
        (milestone_id,),
    ).fetchone()
    return row is not None


def _ticket_findings(
    conn: sqlite3.Connection, milestone_id: int, ticket_id: int
) -> tuple[int, int]:
    """Count should-fix and blocking findings for a ticket."""
    row = conn.execute(
        "SELECT sum(severity = 'should-fix') AS sf, sum(severity = 'blocking') AS bl "
        "FROM findings WHERE milestone_id = ? AND ticket_id = ?",
        (milestone_id, ticket_id),
    ).fetchone()
    return int(row["sf"] or 0), int(row["bl"] or 0)


def _band(diff: int | None) -> str | None:
    """The difficulty band for a ticket's difficulty, or None if no difficulty."""
    if diff is None:
        return None
    if diff <= EASY_LEAD_UP_TO:
        return f"difficulty {EASY_LEAD_UP_TO} or below"
    return f"difficulty {EASY_LEAD_UP_TO + 1} and up"


def lead_split(
    conn: sqlite3.Connection,
    project: str,
    key: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> list[LeadRow]:
    """Per agent and difficulty band, how the lead tickets went (D1, D2, D3).
    ``key`` keeps one milestone's tickets; ``start``/``end`` keep tickets whose
    first job started in them. A project with no lead ticket returns ``[]``."""
    project_id = _project_id(conn, project)
    if project_id is None:
        return []

    # Determine which milestones and tickets to consider
    if key is not None:
        m = _milestone(conn, project, key)
        if m is None:
            return []
        milestones = [m]
    else:
        milestones = _milestones(conn, project)

    # Gather lead tickets from the relevant milestones
    ticket_rows: list[sqlite3.Row] = []
    for m in milestones:
        rows = conn.execute(
            "SELECT id, difficulty, milestone_id FROM tickets "
            "WHERE milestone_id = ? AND kind = 'lead'",
            (m["id"],),
        ).fetchall()
        ticket_rows.extend(rows)

    if not ticket_rows:
        return []

    # Filter by start/end on first job's started time
    if start is not None:
        start_dt = datetime.fromisoformat(start) if isinstance(start, str) else start
    else:
        start_dt = None
    if end is not None:
        end_dt = datetime.fromisoformat(end) if isinstance(end, str) else end
    else:
        end_dt = None

    filtered: list[sqlite3.Row] = []
    for t in ticket_rows:
        fs = _ticket_first_started(conn, t["id"])
        if fs is None:
            continue
        fs_time = _time(fs)
        if start_dt is not None and fs_time < start_dt:
            continue
        if end_dt is not None and fs_time > end_dt:
            continue
        filtered.append(t)

    if not filtered:
        return []

    # Group by (band, agent)
    band_agent: dict[tuple[str, str], list[sqlite3.Row]] = defaultdict(list)
    for t in filtered:
        b = _band(t["difficulty"])
        if b is None:
            continue
        owner = _ticket_owner(conn, t["id"])
        if owner is None:
            continue
        band_agent[(b, owner)].append(t)

    # Opus mean dollars by difficulty and overall
    opus_mean, overall_mean = _opus_mean_by_diff(conn, project_id)

    # Aggregate per (band, agent)
    rows_out: list[LeadRow] = []
    for (band, agent), tickets in sorted(band_agent.items()):
        merged = 0
        first_time = 0
        step_ups = 0
        dollars_total = 0.0
        reviewed = 0
        should_fix = 0
        blocking = 0

        for t in tickets:
            # Check if ticket is merged (has a passed job)
            if conn.execute(
                "SELECT 1 FROM jobs WHERE ticket_id = ? AND outcome = 'passed' LIMIT 1",
                (t["id"],),
            ).fetchone():
                merged += 1

            # Get all jobs for first attempt analysis
            all_jobs = conn.execute(
                "SELECT outcome, note, agent FROM jobs WHERE ticket_id = ? ORDER BY id ASC",
                (t["id"],),
            ).fetchall()

            # Find first real attempt (not parked/interrupted)
            first_real_outcome = None
            for j in all_jobs:
                if j["note"] not in ("parked", "interrupted"):
                    first_real_outcome = j["outcome"]
                    break

            if first_real_outcome == "passed":
                first_time += 1
            elif first_real_outcome == "failed":
                # Check if a later Opus job passed (step-up)
                has_opus_pass = any(
                    j["outcome"] == "passed" and j["agent"] == "claude-opus" for j in all_jobs[1:]
                )
                if has_opus_pass:
                    step_ups += 1

            # Sum dollars from all jobs on this ticket
            job_rows = conn.execute(
                "SELECT cost_usd, tokens_in, tokens_cached, tokens_out, agent "
                "FROM jobs WHERE ticket_id = ?",
                (t["id"],),
            ).fetchall()
            for j in job_rows:
                dollars_total += dollars(j)

            # Review and findings
            if _ticket_is_reviewed(conn, t["milestone_id"], t["id"]):
                reviewed += 1
            sf, bl = _ticket_findings(conn, t["milestone_id"], t["id"])
            should_fix += sf
            blocking += bl

        # Would-have and saved (not for Opus rows)
        diff = tickets[0]["difficulty"]
        would_have = 0.0
        saved = 0.0
        if agent != "claude-opus":
            rate = opus_mean.get(diff, overall_mean)
            if rate is not None:
                would_have = rate
                saved = would_have - dollars_total

        rows_out.append(
            LeadRow(
                band=band,
                agent=agent,
                tickets=len(tickets),
                merged=merged,
                first_time=first_time,
                step_ups=step_ups,
                dollars=round(dollars_total, 2),
                would_have=round(would_have, 2),
                saved=round(saved, 2),
                reviewed=reviewed,
                should_fix=should_fix,
                blocking=blocking,
            )
        )

    return rows_out


# --- eligibility (ADR 14 item 12, ADR 15 item 9, ADR 16 item 10) ---------------------------

# The starting bars per role: the rating, and the milestones whose checkpoints it replayed.
BARS = {"checkpoint": (8.0, 2)}
REVIEW_BENCH = "bench"  # a review replay is a `bench` job with no ticket (`runner bench --review`)
_REVIEW_NOTE_RE = re.compile(
    r"(\d+) found, (\d+) missed \((\d+) blocking\), (\d+) new to judge", re.ASCII
)


def review_note(found: int, missed: int, blocking: int, new: int) -> str:
    """A review replay's score, as its job's note: the known findings it found and missed
    (``blocking`` of them blocking), and the ``new`` ones nobody knew, left for the lead."""
    return f"{found} found, {missed} missed ({blocking} blocking), {new} new to judge"


def parse_review_note(note: str | None) -> tuple[int, int, int, int] | None:
    """``review_note``'s numbers back, or None for any other note."""
    found = _REVIEW_NOTE_RE.fullmatch(note or "")
    if found is None:
        return None
    return int(found[1]), int(found[2]), int(found[3]), int(found[4])


@dataclass(frozen=True)
class Replay:
    """One scored review replay: a checkpoint of ``milestone_id`` replayed by ``agent``."""

    agent: str
    milestone_id: int
    found: int
    missed: int
    blocking: int  # missed blocking findings
    new: int


def review_replays(conn: sqlite3.Connection, project: str) -> list[Replay]:
    """The project's scored review replays, oldest first; a refused or failed one has no
    score and isn't one."""
    rows = conn.execute(
        "SELECT j.agent, j.milestone_id, j.note FROM jobs j JOIN runs r ON r.id = j.run_id"
        " JOIN projects p ON p.id = r.project_id WHERE p.name = ? AND j.role = ?"
        " AND j.ticket_id IS NULL AND j.outcome = 'passed' AND j.milestone_id IS NOT NULL"
        " ORDER BY j.id",
        (project, REVIEW_BENCH),
    ).fetchall()
    return [
        Replay(row["agent"], row["milestone_id"], *score)
        for row in rows
        if (score := parse_review_note(row["note"])) is not None
    ]


@dataclass(frozen=True)
class Eligibility:
    """Whether an agent that replayed ``role``'s jobs meets its starting bars; ``reason``
    says what it lacks, or what it met."""

    agent: str
    role: str
    eligible: bool
    reason: str


def _rating(conn: sqlite3.Connection, agent: str) -> float | None:
    """The agent's one rating: its latest change, whatever its skill (ADR 15 item 9)."""
    row = conn.execute(
        "SELECT after FROM rating_changes WHERE agent = ? ORDER BY at DESC, id DESC LIMIT 1",
        (agent,),
    ).fetchone()
    return None if row is None else float(row["after"])


def _eligible(conn: sqlite3.Connection, agent: str, replays: Sequence[Replay]) -> Eligibility:
    """The checkpoint's bars, from its review replays (ADR 16 item 10): a rating ≥ 8, replays
    of 2+ milestones' checkpoints, no blocking finding missed in any, and a rating ≥ the
    difficulty of the tickets it reviewed: every developer ticket merged in those milestones."""
    role = "checkpoint"
    need, milestones = BARS[role]
    replayed = sorted({r.milestone_id for r in replays})
    missed = sum(r.blocking for r in replays)
    marks = ", ".join("?" for _ in replayed)
    hardest = conn.execute(
        f"SELECT max(coalesce(difficulty_corrected, difficulty)) FROM tickets WHERE milestone_id"  # noqa: S608
        f" IN ({marks}) AND kind = 'developer' AND \"commit\" IS NOT NULL",
        replayed,
    ).fetchone()[0]
    rating = _rating(conn, agent)
    lacks = []
    if rating is None:
        lacks.append("no rating yet")
    elif rating < need:
        lacks.append(f"rated {rating:g}, needs {need:g}")
    if len(replayed) < milestones:
        lacks.append(
            f"replayed checkpoints of {len(replayed)} milestone"
            f"{'' if len(replayed) == 1 else 's'}, needs {milestones}"
        )
    if missed:
        lacks.append(f"{missed} missed blocking finding{'' if missed == 1 else 's'}")
    if rating is not None and hardest is not None and rating < hardest:
        lacks.append(f"rated {rating:g}, below difficulty {hardest} of a ticket it reviewed")
    if lacks:
        return Eligibility(agent, role, False, "; ".join(lacks))
    met = (
        f"rated {rating:g} over replays of {len(replayed)} milestones, no missed blocking"
        f" finding, tickets up to difficulty {hardest if hardest is not None else '?'}"
    )
    return Eligibility(agent, role, True, met)


def eligibility(conn: sqlite3.Connection, project: str) -> list[Eligibility]:
    """Per agent that replayed checkpoints in the project (`runner bench --review`), whether
    it meets the checkpoint's starting bars (ADR 14 item 12, read through ADR 16 item 10); the
    owner changes `[roles]` at a milestone review."""
    by_agent: dict[str, list[Replay]] = defaultdict(list)
    for replay in review_replays(conn, project):
        by_agent[replay.agent].append(replay)
    return [_eligible(conn, agent, by_agent[agent]) for agent in sorted(by_agent)]


# --- the run order (f1 D10) ----------------------------------------------------------------

STOPPED_STATES = ("escalated", "blocked")  # their dependants pause (`runner.tasks.stopped_ids`)


@dataclass(frozen=True)
class Upcoming:
    """A ``ready`` ticket in the order the runner will take it."""

    ticket: str
    title: str | None
    kind: str | None
    milestone: str | None
    waits: tuple[str, ...]  # its dependencies not merged yet
    place: int = 0  # its card's (or bug's) place in the queue, 0 first, as the runner reads it
    early_for: str | None = None  # the ticket it runs early for: that one waits for it (F173 D7)

    @property
    def ready_now(self) -> bool:
        return not self.waits


def depends_on(ticket: sqlite3.Row) -> tuple[str, ...]:
    """A ticket row's ``depends_on`` (JSON), as a tuple."""
    return tuple(json.loads(ticket["depends_on"])) if ticket["depends_on"] else ()


def place_key(milestone: str | None, ticket: str) -> str:
    """The key a ticket row is placed by in the queue (`runner.order.place_key`): a bug's own
    id, else its card's short key."""
    return ticket if milestone == BUGS else short_key(milestone or "m0")


def board_places(conn: sqlite3.Connection, project: str) -> dict[str, int]:
    """The queue's order (F222 D5): each card's short key (``f222``) and bug ticket's id
    mapped to its place, 0 first, from ``board_order``, the copy of ``.softfield/order.txt``
    the runner keeps. `place` puts what the list doesn't name after all it names, so a project
    with no list yet is ordered by card number, then ticket id, as the runner's pick then is
    (ADR 45: no card or bug carries a number)."""
    rows = conn.execute(
        "SELECT b.key FROM board_order b JOIN projects p ON p.id = b.project_id"
        " WHERE p.name = ? ORDER BY b.place",
        (project,),
    ).fetchall()
    return {row["key"]: n for n, row in enumerate(rows)}


def place(places: Mapping[str, int], key: str) -> int:
    """``key``'s place in ``places`` (`board_places`); after all it names when unnamed."""
    return places.get(key, len(places))


def as_task(ticket: str, milestone: str | None, after: Sequence[str]) -> Task:
    """Enough of a ``Task`` for ``pick_next``: its id, milestone and dependencies."""
    return Task(
        id=ticket,
        milestone=milestone or "m0",
        depends_on=tuple(after),
        files=(),
        tests=(),
        max_diff=0,
        finding=None,
        sections={},
        path=Path(ticket),
    )


def in_run_order(
    ready: Sequence[Task],
    done: set[str],
    stopped: set[str],
    cards: Mapping[str, int] | None = None,
) -> tuple[list[Task], list[Task]]:
    """``pick_next`` applied again and again, each pick counted as merged: the tickets of
    ``ready`` in the order the runner takes them, then those it never would (waiting on a
    ticket that isn't ready, or paused behind a ``stopped`` one). ``cards`` maps a card's
    short key to its place on the board, as the runner's pick has it; a ticket waited for
    goes in its first waiter's place, read from the whole of ``ready`` (F173 D6)."""
    cards = cards or {}
    paused = blocked_ids(ready, stopped)
    pulled = pulls(ready, cards)
    left, merged, picked = list(ready), set(done), []
    while (task := pick_next(left, merged, paused, cards, pulled)) is not None:
        picked.append(task)
        left.remove(task)
        merged.add(task.id)
    return picked, sorted(left, key=lambda t: _run_order(t, cards, pulled))


def run_order(
    conn: sqlite3.Connection, project: str, states: Mapping[str, str] | None = None
) -> list[Upcoming]:
    """The project's ``ready`` tickets in the order the runner will take them, each with the
    dependencies it still waits for (none: ready now); those it can't take yet come last.
    ``states`` overrides tickets' states (the line at a past moment, f3-06). Each has its
    card's (or bug's) place in the queue (`board_places`), which orders them as it does the
    runner's pick (F222 D5)."""
    rows = conn.execute(
        "SELECT t.ticket, t.title, t.kind, t.state, t.depends_on, m.key AS milestone"
        " FROM tickets t JOIN projects p ON p.id = t.project_id"
        " LEFT JOIN milestones m ON m.id = t.milestone_id WHERE p.name = ?",
        (project,),
    ).fetchall()
    state = {r["ticket"]: (states or {}).get(r["ticket"], r["state"]) for r in rows}
    done = {r["ticket"] for r in rows if state[r["ticket"]] == "done"}
    stopped = {r["ticket"] for r in rows if state[r["ticket"]] in STOPPED_STATES}
    ready = {r["ticket"]: r for r in rows if state[r["ticket"]] == "ready"}
    tasks = [as_task(r["ticket"], r["milestone"], depends_on(r)) for r in ready.values()]
    places = board_places(conn, project)
    # as `runner.order.places` gives the pick: every ready ticket's key has a place
    cards = {key: place(places, key) for key in (place_key(t.milestone, t.id) for t in tasks)}
    picked, left = in_run_order(tasks, done, stopped, cards)
    pulled = pulls(tasks, cards)
    return [
        Upcoming(
            ticket=t.id,
            title=ready[t.id]["title"],
            kind=ready[t.id]["kind"],
            milestone=ready[t.id]["milestone"],
            waits=tuple(d for d in t.depends_on if d not in done),
            place=_task_place(t, cards),
            early_for=early_for(t, cards, pulled),
        )
        for t in [*picked, *left]
    ]


# --- what clogged the line (f3 D11, f3-04) --------------------------------------------------

LIVE = timedelta(minutes=2)  # an unfinished run or job lives until its last heartbeat, plus this
NOT_ATTEMPTS = ("parked", "interrupted", "refused", "transient")  # notes of jobs that stopped short

type Span = tuple[datetime, datetime]


@dataclass(frozen=True)
class Idle:
    """A developer machine's minutes without a job of its own while another job ran, and their
    share of the runner's live time."""

    agent: str
    minutes: int
    share: float


@dataclass(frozen=True)
class Clog:
    """Where the line's time went between ``since`` and ``now``, in minutes (D11)."""

    limit: int  # waiting for Claude's limit, while a runner lived
    failed: int  # failed developer attempts
    failures: int  # how many
    idle: tuple[Idle, ...]  # per developer machine
    owner: int  # an owner item open while no job ran
    live: int  # the runner's live time


def _time(at: str) -> datetime:
    moment = datetime.fromisoformat(at)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _until(ended: str | None, heartbeat: str | None) -> datetime | None:
    if ended:
        return _time(ended)
    return _time(heartbeat) + LIVE if heartbeat else None


def _union(spans: Iterable[Span]) -> list[Span]:
    merged: list[Span] = []
    for start, end in sorted(s for s in spans if s[0] < s[1]):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _overlap(a: Sequence[Span], b: Sequence[Span]) -> list[Span]:
    return _union((max(s, t), min(e, f)) for s, e in a for t, f in b)


def _without(a: Sequence[Span], b: Sequence[Span]) -> list[Span]:
    """``a`` less ``b``; ``b`` is a union."""
    found = []
    for start, end in a:
        cursor = start
        for s, e in b:
            if e <= cursor or s >= end:
                continue
            if s > cursor:
                found.append((cursor, s))
            cursor = max(cursor, e)
        if cursor < end:
            found.append((cursor, end))
    return found


def _minutes(spans: Iterable[Span]) -> float:
    return sum((end - start).total_seconds() for start, end in spans) / 60


def clog(
    conn: sqlite3.Connection,
    project: str | Sequence[str],
    since: datetime,
    now: datetime,
    machines: Sequence[str] | None = None,
) -> Clog:
    """What clogged the line between ``since`` and ``now`` (D11 says what each number counts):
    Claude's limit while a runner lived, failed developer attempts, each developer machine
    (``machines``; default: the agents that ran a developer job) idle while another job ran,
    and the owner's open items and pauses while no job ran. Only what had happened by ``now``
    counts. ``project`` is one project's name, or several (the whole floor's, F132 D9)."""
    names = [project] if isinstance(project, str) else list(project)
    among = f"p.name IN ({', '.join('?' * len(names))})"
    window = [(since, now)]
    runs = conn.execute(
        "SELECT r.started, r.ended, r.heartbeat FROM runs r JOIN projects p ON p.id = r.project_id"  # noqa: S608
        f" WHERE {among} AND r.started IS NOT NULL",
        names,
    ).fetchall()
    live = _overlap(
        _union(
            (_time(r["started"]), until)
            for r in runs
            if (until := _until(r["ended"], r["heartbeat"])) is not None
        ),
        window,
    )

    jobs = conn.execute(
        "SELECT j.agent, j.role, j.started, j.ended, j.outcome, j.note, r.heartbeat FROM jobs j"  # noqa: S608
        " JOIN runs r ON r.id = j.run_id JOIN projects p ON p.id = r.project_id"
        f" WHERE {among} AND j.started IS NOT NULL",
        names,
    ).fetchall()
    spans: dict[str, list[Span]] = defaultdict(list)
    failed: list[Span] = []
    for j in jobs:
        until = _until(j["ended"], j["heartbeat"])
        if until is None:
            continue
        span = (_time(j["started"]), until)
        spans[j["agent"]].append(span)
        if (
            j["role"] in LOCAL_ROLES
            and j["outcome"] == "failed"
            and j["note"] not in NOT_ATTEMPTS
            and until <= now  # it had failed by then
        ):
            failed.append(span)
    lost = [clipped for span in failed if (clipped := _overlap([span], window))]
    busy = _union(s for own in spans.values() for s in own)

    limits = conn.execute(
        "SELECT at, resets_at FROM usage_events WHERE resets_at IS NOT NULL"
        " AND ((kind = 'refusal' AND agent LIKE ?) OR kind = 'wait')",
        (LEAD_PREFIX + "%",),
    ).fetchall()
    limit = _overlap(_union((_time(r["at"]), _time(r["resets_at"])) for r in limits), live)

    items = conn.execute(
        "SELECT i.created, i.resolved FROM owner_items i JOIN projects p ON p.id = i.project_id"  # noqa: S608
        f" WHERE {among} AND i.created IS NOT NULL",
        names,
    ).fetchall()
    # The owner's pause (f5-18), from when it took to their resume, or on while it holds
    pauses = conn.execute(
        "SELECT at AS created, resets_at AS resolved FROM usage_events WHERE kind = ?", (PAUSE,)
    ).fetchall()
    opened = _union(
        (_time(r["created"]), _time(r["resolved"]) if r["resolved"] else now)
        for r in [*items, *pauses]
    )
    owner = _without(_overlap(opened, window), busy)

    if machines is None:
        machines = sorted({j["agent"] for j in jobs if j["role"] in LOCAL_ROLES})
    alive, working = _minutes(live), _overlap(busy, live)
    idle = []
    for agent in machines:
        minutes = _minutes(_without(working, _union(spans.get(agent, []))))
        idle.append(Idle(agent, round(minutes), round(minutes / alive, 2) if alive else 0.0))
    return Clog(
        limit=round(_minutes(limit)),
        failed=round(sum(_minutes(part) for part in lost)),
        failures=len(lost),
        idle=tuple(idle),
        owner=round(_minutes(owner)),
        live=round(alive),
    )


def paused_since(conn: sqlite3.Connection) -> str | None:
    """When the owner's pause took (f5-18), while the runner still holds for it: its usage
    event's ``at``, with no ``resets_at`` until they resume."""
    row = conn.execute(
        "SELECT at FROM usage_events WHERE kind = ? AND resets_at IS NULL ORDER BY at DESC LIMIT 1",
        (PAUSE,),
    ).fetchone()
    return None if row is None else str(row["at"])


def trends(conn: sqlite3.Connection, project: str) -> list[Trend]:
    """Each milestone's results and savings, oldest first."""
    project_id = _project_id(conn, project)
    if project_id is None:
        return []
    rates = _lead_rates(conn, project_id)
    found = []
    for m in _milestones(conn, project):
        results = milestone_results(conn, project, m["key"])
        if results is not None:
            found.append(Trend(results, _milestone_savings(conn, m["id"], rates)))
    return found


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


def display_name(agent: str | None) -> str | None:
    if not agent:
        return None
    if agent.startswith(LEAD_PREFIX):
        return agent.removeprefix(LEAD_PREFIX).capitalize()
    if agent.startswith("copilot-"):
        return "Copilot"
    return agent.removeprefix("local-").removeprefix("ollama-")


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
            j["role"] in LOCAL_ROLES
            and j["outcome"] == "failed"
            and j["note"] not in NOT_ATTEMPTS
            and within(j["ended"])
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
        and j["note"] not in NOT_ATTEMPTS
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
    conn: sqlite3.Connection, projects: list[str], since: datetime, now: datetime
) -> tuple[AwayCard, ...]:
    """``away_every``'s merged tickets by card (their ``milestone_id``), one ``AwayCard``
    each, the latest finish first (F298 D6). A card's span and cost take in all its jobs of
    the stretch, its own (checkpoint, review) too."""
    merged = away_every(conn, projects, since, now).merged
    found: list[AwayCard] = []
    for project in projects:
        tickets = {t.ticket: t for t in merged if t.project == project}
        if not tickets:
            continue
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
