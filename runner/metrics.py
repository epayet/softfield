"""The factory's metrics database (ADR 13 item 1, f1 D2).

Plain functions over a ``sqlite3.Connection``. Every write is an upsert on its table's natural
key, so the runner and the backfill can repeat one safely, and commits at once, so a crash
loses nothing. Times are stored in UTC, as ISO-8601 with ``+00:00``; shown in local time
(F187). The caller passes them in as text; lists and dicts are stored as
JSON. An optional argument left as ``None`` keeps the column's current value.
"""

import json
import re
import sqlite3
from collections.abc import Collection, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from runner.dispatch import FactoryPlan

_V1 = """
CREATE TABLE projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    repo TEXT,
    description TEXT
);
CREATE TABLE milestones (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    key TEXT NOT NULL,
    title TEXT,
    status TEXT,
    started TEXT,
    ended TEXT,
    verdict TEXT,
    review_rounds INTEGER,
    review_score REAL,
    owner_score REAL,
    outcome TEXT,
    done_when TEXT,
    signoff TEXT,
    UNIQUE (project_id, key)
);
CREATE TABLE runs (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    run_dir TEXT NOT NULL,
    command TEXT,
    started TEXT,
    ended TEXT,
    heartbeat TEXT,
    verdict TEXT,
    UNIQUE (project_id, run_dir)
);
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    milestone_id INTEGER REFERENCES milestones(id),
    ticket TEXT NOT NULL,
    title TEXT,
    body TEXT,
    kind TEXT,
    depends_on TEXT,
    files TEXT,
    state TEXT,
    difficulty INTEGER,
    difficulty_corrected INTEGER,
    merged_by TEXT,
    "commit" TEXT,
    lines_changed INTEGER,
    UNIQUE (project_id, ticket)
);
CREATE TABLE jobs (
    id INTEGER PRIMARY KEY,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    ticket_id INTEGER REFERENCES tickets(id),
    milestone_id INTEGER REFERENCES milestones(id),
    role TEXT NOT NULL,
    agent TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    started TEXT,
    ended TEXT,
    outcome TEXT NOT NULL DEFAULT 'running',
    tokens_in INTEGER,
    tokens_cached INTEGER,
    tokens_out INTEGER,
    requests INTEGER,
    cost_usd REAL,
    steps INTEGER,
    peak_context INTEGER,
    context_limit INTEGER,
    edit_streak INTEGER,
    refused_commands INTEGER,
    routing_reason TEXT,
    gates TEXT,
    note TEXT,
    session_id TEXT,
    log_path TEXT
);
-- A milestone-wide job has no ticket; SQL's NULLs never collide, so the key uses 0.
CREATE UNIQUE INDEX jobs_key ON jobs (run_id, ifnull(ticket_id, 0), role, attempt);
CREATE TABLE findings (
    id INTEGER PRIMARY KEY,
    job_id INTEGER REFERENCES jobs(id),
    milestone_id INTEGER NOT NULL REFERENCES milestones(id),
    ticket_id INTEGER REFERENCES tickets(id),
    key TEXT NOT NULL,
    severity TEXT,
    route TEXT,
    file TEXT,
    line INTEGER,
    summary TEXT,
    detail TEXT,
    agent TEXT,
    verdict TEXT,
    resolved INTEGER,
    UNIQUE (milestone_id, key)
);
CREATE TABLE rating_changes (
    id INTEGER PRIMARY KEY,
    agent TEXT NOT NULL,
    skill TEXT NOT NULL,
    before REAL,
    after REAL,
    ticket_id INTEGER REFERENCES tickets(id),
    result TEXT,
    at TEXT NOT NULL,
    UNIQUE (agent, skill, at)
);
CREATE TABLE usage_events (
    id INTEGER PRIMARY KEY,
    agent TEXT NOT NULL,
    at TEXT NOT NULL,
    kind TEXT NOT NULL,
    value REAL,
    resets_at TEXT,
    UNIQUE (agent, at, kind)
);
CREATE TABLE owner_items (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    kind TEXT NOT NULL,
    subject TEXT NOT NULL,
    text TEXT,
    command TEXT,
    created TEXT,
    resolved TEXT,
    UNIQUE (project_id, kind, subject)
);
"""

# f1-44: Claude reads two windows at once, so a usage event is keyed by its window too
# (NULL for an event of no particular window, kept apart from the named ones by ifnull).
# SQLite can't drop a table's UNIQUE, so the table is rebuilt.
_V2 = """
ALTER TABLE usage_events RENAME TO usage_events_v1;
CREATE TABLE usage_events (
    id INTEGER PRIMARY KEY,
    agent TEXT NOT NULL,
    at TEXT NOT NULL,
    kind TEXT NOT NULL,
    "window" TEXT,
    value REAL,
    resets_at TEXT
);
INSERT INTO usage_events (id, agent, at, kind, value, resets_at)
    SELECT id, agent, at, kind, value, resets_at FROM usage_events_v1;
DROP TABLE usage_events_v1;
CREATE UNIQUE INDEX usage_events_key ON usage_events (agent, at, kind, ifnull("window", ''));
"""

# f1-51 (D3 amended): what a run does outside a job, until when it waits, and whether the
# owner said yes to Claude's reserve for it.
_V3 = """
ALTER TABLE runs ADD COLUMN activity TEXT;
ALTER TABLE runs ADD COLUMN waiting_until TEXT;
ALTER TABLE runs ADD COLUMN reserve INTEGER;
"""

# f2-04 (ADR 16 item 5): the exact model a job ran on, as its harness reported it. Earlier
# rows stay empty unless the backfill reads it from their log.
_V4 = """
ALTER TABLE jobs ADD COLUMN model TEXT;
"""

# f5 D1 (ADR 18 item 2): the owner's requests from the dashboard, its only write. The runner
# applies each with the code of its console command and finishes it once, with its result.
_V5 = """
CREATE TABLE owner_requests (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    kind TEXT NOT NULL,
    subject TEXT,
    value TEXT,
    created TEXT NOT NULL,
    done TEXT,
    result TEXT
);
"""

# f5 D4 (ADR 19 items 1 and 2b): a milestone's card, from its doc's header line, for the board.
_V6 = """
ALTER TABLE milestones ADD COLUMN state TEXT;
ALTER TABLE milestones ADD COLUMN priority INTEGER;
ALTER TABLE milestones ADD COLUMN area TEXT;
"""

# f5 D5 (ADR 19 items 2 and 2b): a ticket's own area, which a bug ticket must give.
_V7 = """
ALTER TABLE tickets ADD COLUMN area TEXT;
"""

# f8 D1 (ADR 22 item 1): every support job is queued before it runs. ``kind`` is checkpoint,
# review, direction, escalation or planner; ``subject`` a ticket id or milestone key.
_V8 = """
CREATE TABLE work_queue (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    kind TEXT NOT NULL,
    subject TEXT,
    reason TEXT,
    created TEXT NOT NULL,
    not_before TEXT,
    started_job INTEGER REFERENCES jobs(id),
    done TEXT
);
"""

# f6 D1 (ADR 20 item 3): the planning room's threads, one per card plus ``general``, each
# continuing one Claude session; and their messages, the lead's with its points and proposals.
_V9 = """
CREATE TABLE planner_threads (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects(id),
    card TEXT NOT NULL,
    session_id TEXT,
    created TEXT NOT NULL,
    UNIQUE (project_id, card)
);
CREATE TABLE planner_messages (
    id INTEGER PRIMARY KEY,
    thread_id INTEGER NOT NULL REFERENCES planner_threads(id),
    author TEXT NOT NULL,
    at TEXT NOT NULL,
    text TEXT NOT NULL,
    points TEXT,
    proposals TEXT,
    job_id INTEGER REFERENCES jobs(id)
);
"""

# The owner archives a thread (2026-10-07): when, or NULL while it is open. A message from the
# owner opens it again.
_V10 = """
ALTER TABLE planner_threads ADD COLUMN archived TEXT;
"""

# F31 D9: when the owner dismissed a refused request's words from the desk, or NULL while they
# wait there. The request keeps its words.
_V11 = """
ALTER TABLE owner_requests ADD COLUMN dismissed TEXT;
"""

# F31 D1: why a thread was archived: `approved` or `rejected` (every proposal settled), `by you`
# (the owner's Archive) or `signed off` (the card's, F481 D2); NULL while open. F55 D3: the
# one-off steps done on this database, by name.
_V12 = """
ALTER TABLE planner_threads ADD COLUMN archived_why TEXT;
CREATE TABLE once_steps (
    name TEXT PRIMARY KEY,
    at TEXT NOT NULL
);
"""

# ADR 30 item 6: the owner's order of the projects (lower first; `setup.register` places a
# new one) and a project the runner leaves alone while paused (NULL while it runs; when, once
# paused).
_V13 = """
ALTER TABLE projects ADD COLUMN priority INTEGER NOT NULL DEFAULT 100;
ALTER TABLE projects ADD COLUMN paused TEXT;
"""

# F49 D4: the cards merged into a thread's card whose threads its next planner job hasn't read
# yet, as a JSON list of short keys; NULL when there are none.
_V14 = """
ALTER TABLE planner_threads ADD COLUMN merges_unread TEXT;
"""

# F222 D5: the dashboard's copy of each project's queue order (`.softfield/order.txt`), a
# card's short key or a bug ticket's id with its place, 0 first; the runner keeps it equal.
_V15 = """
CREATE TABLE board_order (
    project_id INTEGER NOT NULL REFERENCES projects(id),
    key TEXT NOT NULL,
    place INTEGER NOT NULL,
    PRIMARY KEY (project_id, key)
);
"""

# F222 D8: a card's priority number is gone; the queue's list (``board_order``) orders the cards.
# ``projects.priority`` stays: it is the Projects page's own order (F123, F193).
_V16 = """
ALTER TABLE milestones DROP COLUMN priority;
"""

# F279 D1: the runner's plan of the whole factory at its last pick, one row replaced each time:
# when it was worked out (UTC), the index of the line it picked, and the plan as JSON.
_V17 = """
CREATE TABLE queue_plan (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    at TEXT NOT NULL,
    picked INTEGER,
    body TEXT NOT NULL
);
"""

# The floor joins every milestone to its tickets on each poll of /live and /line/live: without
# this index SQLite read all the tickets once per milestone, 0.5 s a poll (2026-12-10).
_V18 = """
CREATE INDEX IF NOT EXISTS tickets_milestone ON tickets(milestone_id);
"""

# F177 D1: a resumed Claude session reports its running total; each job's cost becomes its own,
# the previous row's total taken off, session by session in start order. Runs once per database.
_V19 = """
CREATE TEMP TABLE own_cost AS
SELECT id, cost_usd - prev AS own FROM (
    SELECT id, cost_usd,
           LAG(cost_usd) OVER (PARTITION BY session_id ORDER BY started, id) AS prev
    FROM jobs WHERE session_id IS NOT NULL AND cost_usd IS NOT NULL
) WHERE prev IS NOT NULL;
UPDATE jobs SET cost_usd = max(0, (SELECT own FROM own_cost WHERE own_cost.id = jobs.id))
WHERE id IN (SELECT id FROM own_cost);
DROP TABLE own_cost;
"""

# F333 D1: when the owner starred a thread, NULL when not: its replies go first among the
# replies (`dispatch.plan`).
_V20 = """
ALTER TABLE planner_threads ADD COLUMN starred TEXT;
"""

# F298 D4: why the runner picked the job then, as JSON (`dispatch.picked_why`); NULL for a job that
# started outside a pick, and for every job before this column.
_V21 = """
ALTER TABLE jobs ADD COLUMN picked_why TEXT;
"""

# F228 D5: the per-milestone reads find a ticket's and a milestone's jobs without reading every
# job. A milestone's tickets have their index already (``_V18``).
_V22 = """
CREATE INDEX IF NOT EXISTS jobs_ticket ON jobs(ticket_id);
CREATE INDEX IF NOT EXISTS jobs_milestone ON jobs(milestone_id);
"""

# F324 D5: a thread's latest message is found without reading every message
_V23 = """
CREATE INDEX IF NOT EXISTS planner_messages_thread ON planner_messages(thread_id);
"""

# F296 D1: the code lines a merged ticket's commit added and removed (no tests, docs, .softfield or
# Markdown), NULL until counted.
_V25 = """
ALTER TABLE tickets ADD COLUMN code_added INTEGER;
ALTER TABLE tickets ADD COLUMN code_removed INTEGER;
"""

SKIPPED_BY_YOU = "skipped by you"  # a job the owner stopped to let other work go (F381)
PAUSED_BY_YOU = "paused by you"  # a job the owner's pause stopped (ADR 64)

# The notes of jobs that stopped short of their end: none is an attempt (ADR 14 item 10, ADR 64).
# Matched whole: "skipped by you; its gates ran again" is an attempt.
STOPPED_SHORT = ("parked", "interrupted", "refused", "transient", SKIPPED_BY_YOU, PAUSED_BY_YOU)

# ADR 64: the attempt that goes on after the owner's stop keeps its number, so the stopped job's
# row leaves the jobs' key. Any other job started again still restarts its row. ``_IN_JOBS_KEY``
# is the index's own condition, which an upsert must repeat: change both in a new step only.
_IN_JOBS_KEY = "ifnull(note, '') NOT IN ('skipped by you', 'paused by you')"
_V24 = f"""
DROP INDEX jobs_key;
CREATE UNIQUE INDEX jobs_key ON jobs (run_id, ifnull(ticket_id, 0), role, attempt)
    WHERE {_IN_JOBS_KEY};
"""

# F268 D2 (ADR 49 item 2): the files sent with a plant or a message, beside their request. A row
# holds the bytes until the runner's pick, then the ``path`` it wrote them to.
_V26 = """
CREATE TABLE owner_files (
    id INTEGER PRIMARY KEY,
    request_id INTEGER NOT NULL REFERENCES owner_requests(id),
    name TEXT NOT NULL,
    mime TEXT NOT NULL,
    size INTEGER NOT NULL,
    bytes BLOB,
    path TEXT,
    created TEXT NOT NULL
);
"""

# The lines of the longest code file a merged ticket's commit changed, as the commit left it; 0 for
# a commit with no code, NULL until counted. Reviews find more faults in work on long files.
_V27 = """
ALTER TABLE tickets ADD COLUMN largest_file INTEGER;
"""

# The version of the program a job ran in (ADR 71 item 8): Claude Code's, OpenCode's, pi's or
# Copilot's own, so a better or worse week can be traced to an update.
_V28 = """
ALTER TABLE jobs ADD COLUMN program_version TEXT;
"""

UTC_STEP = "f187 utc"  # F187 D5: old local times become UTC, once
ONCE_STEPS = ("f55 clear-out", UTC_STEP)  # one-off steps an older database still owes (F55 D3)

# The columns F187 D5 converts: every stored time that was written with a local offset
UTC_COLUMNS: dict[str, tuple[str, ...]] = {
    "milestones": ("started", "ended"),
    "runs": ("started", "ended", "heartbeat", "waiting_until"),
    "jobs": ("started", "ended"),
    "rating_changes": ("at",),
    "usage_events": ("at", "resets_at"),
    "owner_items": ("created", "resolved"),
    "owner_requests": ("created", "done", "dismissed"),
    "work_queue": ("created", "not_before", "done"),
    "planner_threads": ("created", "archived"),
    "planner_messages": ("at",),
    "once_steps": ("at",),
    "projects": ("paused",),
}

# One step per schema version: step N takes the database from version N-1 to N. Append only.
MIGRATIONS: list[str] = [
    *(_V1, _V2, _V3, _V4, _V5, _V6, _V7, _V8, _V9, _V10, _V11, _V12, _V13),
    _V14,
    _V15,
    _V16,
    _V17,
    _V18,
    _V19,
    _V20,
    _V21,
    _V22,
    _V23,
    _V24,
    _V25,
    _V26,
    _V27,
    _V28,
]

type Value = str | int | float | Sequence[object] | Mapping[str, object] | None


def open_db(path: Path) -> sqlite3.Connection:
    """Open (creating it if needed) and migrate the database; a second open is a no-op."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    version: int = conn.execute("PRAGMA user_version").fetchone()[0]
    for number, step in enumerate(MIGRATIONS[version:], start=version + 1):
        conn.executescript(f"BEGIN;\n{step}\nPRAGMA user_version = {number};\nCOMMIT;")
    if version == 0:  # a new database has nothing from before to clear out: its steps are done
        for name in ONCE_STEPS:
            once(conn, name, "new")
    return conn


def _sql_value(value: Value) -> str | int | float | None:
    if value is None or isinstance(value, str | int | float):
        return value
    return json.dumps(value if isinstance(value, Mapping) else list(value))


def _given(**fields: Value) -> dict[str, Value]:
    return {name: value for name, value in fields.items() if value is not None}


def _upsert(
    conn: sqlite3.Connection,
    table: str,
    conflict: str,
    key: dict[str, Value],
    values: dict[str, Value],
    among: str = "",
) -> int:
    """Insert ``key`` + ``values``, or update ``values`` on the row ``conflict`` matches.
    ``among``: the condition of the index ``conflict`` names, when it is a partial one."""
    columns = [*key, *values]
    names = ", ".join(f'"{c}"' for c in columns)
    marks = ", ".join("?" for _ in columns)
    # With nothing to update, a no-op update still makes RETURNING give the row's id.
    sets = ", ".join(f'"{c}" = excluded."{c}"' for c in values or list(key)[:1])
    sql = (
        f"INSERT INTO {table} ({names}) VALUES ({marks}) "  # noqa: S608 - names are ours
        f"ON CONFLICT ({conflict}) {f'WHERE {among} ' if among else ''}"
        f"DO UPDATE SET {sets} RETURNING id"
    )
    row = conn.execute(sql, [_sql_value(v) for v in [*key.values(), *values.values()]]).fetchone()
    return int(row[0])


def _update(
    conn: sqlite3.Connection, table: str, row_id: int, values: dict[str, Value], where: str = ""
) -> None:
    if not values:
        return
    sets = ", ".join(f'"{c}" = ?' for c in values)
    conn.execute(
        f"UPDATE {table} SET {sets} WHERE id = ?{where}",  # noqa: S608 - names are ours
        [*(_sql_value(v) for v in values.values()), row_id],
    )


def upsert_project(
    conn: sqlite3.Connection, name: str, *, repo: str | None = None, description: str | None = None
) -> int:
    return _upsert(
        conn, "projects", "name", {"name": name}, _given(repo=repo, description=description)
    )


# A milestone's status while `runner run` is about to review it (f4-20): the line's queue
# shows it until its first round starts and the status becomes "review".
REVIEW_DUE = "review due"


@dataclass(frozen=True)
class ProjectRow:
    """A registered project, as the runner and the Projects page read it (ADR 30 item 6)."""

    name: str
    repo: str | None
    description: str | None
    priority: int
    paused: str | None


def projects_in_order(conn: sqlite3.Connection) -> list[ProjectRow]:
    """Every project but a forgotten one, the owner's first first; a tie goes by name."""
    rows = conn.execute(
        "SELECT name, repo, description, priority, paused FROM projects"
        " WHERE coalesce(paused, '') != ? ORDER BY priority, name",
        (FORGOTTEN,),
    ).fetchall()
    return [ProjectRow(*row) for row in rows]


def sent_order(rows: Sequence[ProjectRow], names: Sequence[str]) -> list[str]:
    """Every project of ``rows`` in the order ``names`` asks for; a project it leaves out goes
    after them, in its old order, but one being set up goes before them: the order was sent
    before the page had it (F275 D2). The Projects page draws a waiting order with it too."""
    known = [p.name for p in rows]
    listed = [n for n in dict.fromkeys(names) if n in known]
    new = [p.name for p in rows if p.paused == SETTING_UP and p.name not in listed]
    order = new + listed
    return order + [n for n in known if n not in order]


def set_project_order(conn: sqlite3.Connection, names: Sequence[str]) -> list[str]:
    """The projects take their places, 1, 2, 3…, from ``names`` (`sent_order`). Returns the
    names it didn't know."""
    order = sent_order(projects_in_order(conn), names)
    with conn:
        for place, name in enumerate(order, start=1):
            conn.execute("UPDATE projects SET priority = ? WHERE name = ?", (place, name))
    return [n for n in names if n not in order]


def set_board_order(conn: sqlite3.Connection, project_id: int, keys: Sequence[str]) -> None:
    """The project's ``board_order`` rewritten as the queue's list (F222 D5): each key with
    its place, 0 first, in one transaction."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("DELETE FROM board_order WHERE project_id = ?", (project_id,))
        conn.executemany(
            "INSERT INTO board_order (project_id, key, place) VALUES (?, ?, ?)",
            [(project_id, key, place) for place, key in enumerate(dict.fromkeys(keys))],
        )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def store_queue_plan(conn: sqlite3.Connection, plan: FactoryPlan) -> None:
    """The factory's plan (F279 D1), replacing the one stored before."""
    at = plan.at.astimezone(UTC).isoformat()
    body = {**asdict(plan), "at": at}
    conn.execute(
        "INSERT INTO queue_plan (id, at, picked, body) VALUES (1, ?, ?, ?)"
        " ON CONFLICT (id) DO UPDATE SET at = excluded.at, picked = excluded.picked,"
        " body = excluded.body",
        (at, plan.picked, json.dumps(body)),
    )


def latest_queue_plan(conn: sqlite3.Connection) -> dict[str, Any] | None:
    """The plan the runner stored last, with its ``at`` and ``picked``; None before the first."""
    row = conn.execute("SELECT at, picked, body FROM queue_plan WHERE id = 1").fetchone()
    if row is None:
        return None
    body: dict[str, Any] = json.loads(row["body"])
    return {**body, "at": row["at"], "picked": row["picked"]}


def board_order(conn: sqlite3.Connection, project_id: int) -> list[str]:
    """The project's copy of the queue's list, first first (F222 D5)."""
    rows = conn.execute(
        "SELECT key FROM board_order WHERE project_id = ? ORDER BY place", (project_id,)
    ).fetchall()
    return [row[0] for row in rows]


SETTING_UP = "setting up"  # a project's `paused` from `softfield init` until `doctor` passes
FORGOTTEN = "forgotten"  # `softfield forget`: gone from every list, its rows kept
ARCHIVED = "archived"  # the owner's archive (F262): held as a pause holds, off the picker


def is_archived(project: ProjectRow | str | None) -> bool:
    """Whether a project, or its ``paused``, says "archived" (F262 D1)."""
    paused = project.paused if isinstance(project, ProjectRow) else project
    return paused == ARCHIVED


def paused_by_you(paused: str | None) -> str | None:
    """When the owner paused the project (F124 D2), from its ``paused``: the ISO time it took;
    None for one that runs, is being set up or forgotten. Nothing else parses the column."""
    if not paused:
        return None
    try:
        datetime.fromisoformat(paused)
    except ValueError:
        return None
    return paused


def set_project_paused(conn: sqlite3.Connection, name: str, paused: str | None) -> None:
    """Pause a project (why, or when) or, with None, let the runner take it again."""
    with conn:
        conn.execute("UPDATE projects SET paused = ? WHERE name = ?", (paused, name))


def find_project(conn: sqlite3.Connection, name: str) -> int | None:
    """The project's id, without making one: a read leaves no row behind."""
    row = conn.execute("SELECT id FROM projects WHERE name = ?", (name,)).fetchone()
    return None if row is None else int(row[0])


def project_state(conn: sqlite3.Connection, name: str) -> tuple[str | None, str | None] | None:
    """A project's (repo, paused), a forgotten one too; None when no row has the name."""
    row = conn.execute("SELECT repo, paused FROM projects WHERE name = ?", (name,)).fetchone()
    return None if row is None else (row[0], row[1])


def free_name(conn: sqlite3.Connection, name: str, first: int) -> str:
    """``name-N`` for the first N from ``first`` that no project has."""
    number = first
    while find_project(conn, f"{name}-{number}") is not None:
        number += 1
    return f"{name}-{number}"


def rename_project(conn: sqlite3.Connection, old: str, new: str) -> None:
    """The project's row under another name; its history follows (rows point at its id)."""
    with conn:
        conn.execute("UPDATE projects SET name = ? WHERE name = ?", (new, old))


def delete_project(conn: sqlite3.Connection, project_id: int) -> None:
    """The project's row and everything under it, in one transaction (F136 D3): children before
    parents. Rating changes stay, their ticket cleared; usage events belong to no project."""
    pid = (project_id,)
    with conn:
        conn.execute(
            "UPDATE rating_changes SET ticket_id = NULL WHERE ticket_id IN"
            " (SELECT id FROM tickets WHERE project_id = ?)",
            pid,
        )
        conn.execute(
            "DELETE FROM planner_messages WHERE thread_id IN"
            " (SELECT id FROM planner_threads WHERE project_id = ?)",
            pid,
        )
        conn.execute(
            "DELETE FROM findings WHERE milestone_id IN"
            " (SELECT id FROM milestones WHERE project_id = ?)",
            pid,
        )
        conn.execute(
            "DELETE FROM owner_files WHERE request_id IN"
            " (SELECT id FROM owner_requests WHERE project_id = ?)",
            pid,
        )
        # a queued job points at the job it started, so it goes before the jobs
        conn.execute("DELETE FROM work_queue WHERE project_id = ?", pid)
        conn.execute(
            "DELETE FROM jobs WHERE run_id IN (SELECT id FROM runs WHERE project_id = ?)", pid
        )
        for table in (
            "planner_threads",
            "owner_requests",
            "owner_items",
            "board_order",
            "tickets",
            "runs",
            "milestones",
        ):
            conn.execute(f"DELETE FROM {table} WHERE project_id = ?", pid)  # noqa: S608
        conn.execute("DELETE FROM projects WHERE id = ?", pid)


def _round_extras(
    conn: sqlite3.Connection, project_id: int, key: str, said: object
) -> dict[str, object]:
    """The stored sheet's ``round_no`` and ``asked`` (F65 D3), while its ``This round`` still
    reads ``said``: the report holds neither, and it is read again at every session start and
    at sign-off."""
    row = conn.execute(
        "SELECT signoff FROM milestones WHERE project_id = ? AND key = ?", (project_id, key)
    ).fetchone()
    stored = json.loads(row[0]) if row and row[0] else {}
    if stored.get("round") != said:
        return {}
    return {name: stored[name] for name in ("round_no", "asked") if name in stored}


def upsert_milestone(
    conn: sqlite3.Connection,
    project_id: int,
    key: str,
    *,
    title: str | None = None,
    status: str | None = None,
    started: str | None = None,
    ended: str | None = None,
    verdict: str | None = None,
    review_rounds: int | None = None,
    review_score: float | None = None,
    owner_score: float | None = None,
    outcome: str | None = None,
    done_when: str | None = None,
    signoff: Mapping[str, object] | None = None,
    state: str | None = None,
    area: str | None = None,
) -> int:
    if signoff and "round" in signoff and "round_no" not in signoff:
        signoff = {**signoff, **_round_extras(conn, project_id, key, signoff["round"])}
    values = _given(
        title=title,
        status=status,
        started=started,
        ended=ended,
        verdict=verdict,
        review_rounds=review_rounds,
        review_score=review_score,
        owner_score=owner_score,
        outcome=outcome,
        done_when=done_when,
        signoff=signoff,
        state=state,
        area=area,
    )
    return _upsert(
        conn, "milestones", "project_id, key", {"project_id": project_id, "key": key}, values
    )


def upsert_run(
    conn: sqlite3.Connection,
    project_id: int,
    run_dir: str,
    *,
    command: str | None = None,
    started: str | None = None,
    ended: str | None = None,
    heartbeat: str | None = None,
    verdict: str | None = None,
) -> int:
    values = _given(
        command=command, started=started, ended=ended, heartbeat=heartbeat, verdict=verdict
    )
    key: dict[str, Value] = {"project_id": project_id, "run_dir": run_dir}
    return _upsert(conn, "runs", "project_id, run_dir", key, values)


def update_run_heartbeat(conn: sqlite3.Connection, run_id: int, at: str) -> None:
    _update(conn, "runs", run_id, {"heartbeat": at})


def update_run_activity(
    conn: sqlite3.Connection, run_id: int, activity: str | None, waiting_until: str | None = None
) -> None:
    """What the run does outside a job ("gates · f1-21", "waiting for Claude"), and until when
    it waits (f1 D3). Both are written as given: None clears them."""
    conn.execute(
        "UPDATE runs SET activity = ?, waiting_until = ? WHERE id = ?",
        (activity, waiting_until, run_id),
    )


def set_run_reserve(conn: sqlite3.Connection, run_id: int) -> None:
    """The owner said yes to Claude's reserve for this run's command (ADR 15 item 5)."""
    _update(conn, "runs", run_id, {"reserve": 1})


def end_run(conn: sqlite3.Connection, run_id: int, at: str, verdict: str) -> None:
    """End a run, however its command exits (f2-03): nothing it did still looks alive, its
    activity and wait are cleared, it is no longer on the reserve, and a job it left
    ``running`` (a Ctrl-C) is ``interrupted``."""
    conn.execute(
        "UPDATE jobs SET outcome = 'interrupted', ended = ?"
        " WHERE run_id = ? AND outcome = 'running'",
        (at, run_id),
    )
    conn.execute(
        "UPDATE runs SET ended = ?, heartbeat = ?, verdict = ?, activity = NULL,"
        " waiting_until = NULL, reserve = 0 WHERE id = ?",
        (at, at, verdict, run_id),
    )


def upsert_ticket(
    conn: sqlite3.Connection,
    project_id: int,
    ticket: str,
    *,
    milestone_id: int | None = None,
    title: str | None = None,
    body: str | None = None,
    kind: str | None = None,
    depends_on: Sequence[str] | None = None,
    files: Sequence[str] | None = None,
    state: str | None = None,
    difficulty: int | None = None,
    difficulty_corrected: int | None = None,
    merged_by: str | None = None,
    commit: str | None = None,
    lines_changed: int | None = None,
    code_added: int | None = None,
    code_removed: int | None = None,
    largest_file: int | None = None,
    area: str | None = None,
) -> int:
    values = _given(
        milestone_id=milestone_id,
        title=title,
        body=body,
        kind=kind,
        depends_on=depends_on,
        files=files,
        state=state,
        difficulty=difficulty,
        difficulty_corrected=difficulty_corrected,
        merged_by=merged_by,
        commit=commit,
        lines_changed=lines_changed,
        code_added=code_added,
        code_removed=code_removed,
        largest_file=largest_file,
        area=area,
    )
    key: dict[str, Value] = {"project_id": project_id, "ticket": ticket}
    return _upsert(conn, "tickets", "project_id, ticket", key, values)


def uncounted_commits(conn: sqlite3.Connection, project_id: int) -> list[tuple[str, str]]:
    """The project's (ticket, commit) rows whose code lines, or whose longest file's, aren't
    counted yet (F296 D1)."""
    rows = conn.execute(
        'SELECT ticket, "commit" FROM tickets WHERE project_id = ?'
        " AND (code_added IS NULL OR largest_file IS NULL)"
        " AND \"commit\" != '' ORDER BY id",
        (project_id,),
    )
    return [(row[0], row[1]) for row in rows]


REMOVED = "removed"  # a ticket or card whose file left the repo: off the queue and the board


def remove_missing_tickets(
    conn: sqlite3.Connection, project_id: int, present: Collection[str]
) -> int:
    """Mark ``removed`` the project's rows whose ticket isn't in ``present`` (deleted from
    .softfield/tasks/): they leave the queue (f1 D8), and a deleted ``blocked`` one stops counting
    as
    blocked (f6-17). A ``done`` row is history and stays. Returns how many."""
    rows = conn.execute(
        "SELECT id, ticket FROM tickets WHERE project_id = ? AND state NOT IN ('done', ?)",
        (project_id, REMOVED),
    ).fetchall()
    gone = [row["id"] for row in rows if row["ticket"] not in present]
    for ticket_id in gone:
        _update(conn, "tickets", ticket_id, {"state": REMOVED})
    return len(gone)


def _card_short(key: str) -> str:
    """A milestone row's key as a thread names its card: ``f6`` of ``f6-planning-room``."""
    found = re.match(r"[a-z]+\d+", key)
    return found[0] if found else key


def fold_short_milestones(conn: sqlite3.Connection, project_id: int) -> int:
    """F171 D2: each row keyed short (``f4``) with no title, state, status or sign-off of its own,
    folded into the project's one non-removed card row with that short key: its tickets, jobs
    and findings move, then the row goes. A finding the card already has under the same key
    stays, and keeps its row. Returns how many rows went."""
    rows = conn.execute(
        "SELECT id, key, title, state, status, signoff FROM milestones WHERE project_id = ?",
        (project_id,),
    ).fetchall()
    cards: dict[str, list[int]] = {}
    for row in rows:
        if row["key"] != _card_short(row["key"]) and row["state"] != REMOVED:
            cards.setdefault(_card_short(row["key"]), []).append(row["id"])
    folded = 0
    for row in rows:
        own = row["title"] or row["state"] or row["status"] or row["signoff"]
        into = cards.get(row["key"], [])
        if row["key"] != _card_short(row["key"]) or own or len(into) != 1:
            continue
        for update in (
            "UPDATE tickets SET milestone_id = ? WHERE milestone_id = ?",
            "UPDATE jobs SET milestone_id = ? WHERE milestone_id = ?",
            "UPDATE OR IGNORE findings SET milestone_id = ? WHERE milestone_id = ?",
        ):
            conn.execute(update, (into[0], row["id"]))
        if not conn.execute(
            "SELECT 1 FROM findings WHERE milestone_id = ?", (row["id"],)
        ).fetchone():
            conn.execute("DELETE FROM milestones WHERE id = ?", (row["id"],))
            folded += 1
    conn.commit()
    return folded


def remove_cards(
    conn: sqlite3.Connection,
    project_id: int,
    *,
    present: Collection[str] | None = None,
    gone: str | None = None,
) -> int:
    """Mark ``removed`` the project's cards (rows with a ``state``) whose doc left
    .softfield/cards/, by short key: each not in ``present``, or the one card ``gone``. They
    leave the board (f6-17). Returns how many."""
    rows = conn.execute(
        "SELECT id, key FROM milestones WHERE project_id = ? AND state IS NOT NULL AND state != ?",
        (project_id, REMOVED),
    ).fetchall()
    found = [
        row["id"]
        for row in rows
        if (short := _card_short(row["key"])) == gone
        or (present is not None and short not in present)
    ]
    for milestone_id in found:
        _update(conn, "milestones", milestone_id, {"state": REMOVED})
    return len(found)


def start_job(
    conn: sqlite3.Connection,
    run_id: int,
    *,
    ticket_id: int | None,
    milestone_id: int | None,
    role: str,
    agent: str,
    attempt: int,
    started: str,
    routing_reason: str | None = None,
    context_limit: int | None = None,
    session_id: str | None = None,
    log_path: str | None = None,
    model: str | None = None,
    picked_why: Mapping[str, object] | None = None,
    program_version: str | None = None,
) -> int:
    """Write a job as ``running`` (f1 D3), with why it was picked when a pick started it (F298
    D4). Starting it again restarts the same row, unless the owner stopped that one (ADR 64)."""
    key: dict[str, Value] = {
        "run_id": run_id,
        "ticket_id": ticket_id,
        "role": role,
        "attempt": attempt,
    }
    values: dict[str, Value] = {
        "milestone_id": milestone_id,
        "agent": agent,
        "started": started,
        "ended": None,
        "outcome": "running",
    }
    values |= _given(
        routing_reason=routing_reason,
        context_limit=context_limit,
        session_id=session_id,
        log_path=log_path,
        model=model,
        picked_why=picked_why,
        program_version=program_version,
    )
    conflict = "run_id, ifnull(ticket_id, 0), role, attempt"
    return _upsert(conn, "jobs", conflict, key, values, among=_IN_JOBS_KEY)


def finish_job(
    conn: sqlite3.Connection,
    job_id: int,
    *,
    ended: str,
    outcome: str,
    tokens_in: int | None = None,
    tokens_cached: int | None = None,
    tokens_out: int | None = None,
    requests: int | None = None,
    cost_usd: float | None = None,
    steps: int | None = None,
    peak_context: int | None = None,
    context_limit: int | None = None,
    edit_streak: int | None = None,
    refused_commands: int | None = None,
    gates: Sequence[Mapping[str, object]] | None = None,
    note: str | None = None,
    session_id: str | None = None,
    log_path: str | None = None,
    model: str | None = None,
) -> None:
    if cost_usd is not None and session_id is not None:
        # A resumed session reports its running total: keep this job's own part (F177 D1).
        earlier = conn.execute(
            "SELECT coalesce(sum(o.cost_usd), 0) FROM jobs o, jobs me"
            " WHERE me.id = ? AND o.session_id = ? AND o.id != me.id"
            " AND (o.started < me.started OR (o.started = me.started AND o.id < me.id))",
            (job_id, session_id),
        ).fetchone()[0]
        cost_usd = max(0.0, cost_usd - earlier)
    values = _given(
        ended=ended,
        outcome=outcome,
        tokens_in=tokens_in,
        tokens_cached=tokens_cached,
        tokens_out=tokens_out,
        requests=requests,
        cost_usd=cost_usd,
        steps=steps,
        peak_context=peak_context,
        context_limit=context_limit,
        edit_streak=edit_streak,
        refused_commands=refused_commands,
        gates=gates,
        note=note,
        session_id=session_id,
        log_path=log_path,
        model=model,
    )
    _update(conn, "jobs", job_id, values)


def claim_new_model(
    conn: sqlite3.Connection, job_id: int, agent_prefix: str, at: str
) -> tuple[str, str, str] | None:
    """(agent, was, model) when the job ran on a model its agent, named ``agent_prefix…``, never
    ran on before, and nobody has told it yet (F407 D4); ``was`` is the model of the agent's
    latest earlier job. Earlier is by start, in any project: of two that finish together, the
    first started finds none, and a job still on the old model is never news."""
    row = conn.execute(
        "SELECT me.agent, me.model, was.model FROM jobs me JOIN jobs was ON was.agent = me.agent"
        " AND was.model IS NOT NULL AND (was.started, was.id) < (me.started, me.id)"
        " WHERE me.id = ? AND me.model IS NOT NULL AND me.agent LIKE ?"
        " AND NOT EXISTS (SELECT 1 FROM jobs o WHERE o.agent = me.agent AND o.model = me.model"
        " AND (o.started, o.id) < (me.started, me.id))"
        " ORDER BY was.started DESC, was.id DESC LIMIT 1",
        (job_id, f"{agent_prefix}%"),
    ).fetchone()
    if row is None:
        return None
    agent, model, was = row
    return (agent, was, model) if once(conn, f"new-model:{agent}:{model}", at) else None


def regate_job(
    conn: sqlite3.Connection,
    job_id: int,
    *,
    outcome: str,
    gates: Sequence[Mapping[str, object]],
    note: str,
) -> None:
    """A finished attempt whose gates a stop cut off, once they ran again: their verdict in
    place of "interrupted". Its end stays where the stop left it, so the wait isn't its time."""
    _update(conn, "jobs", job_id, _given(outcome=outcome, gates=gates, note=note))


def set_job_model(conn: sqlite3.Connection, job_id: int, model: str) -> None:
    """A past job's model, read from its log by the backfill (f2-04)."""
    _update(conn, "jobs", job_id, {"model": model})


def close_abandoned(
    conn: sqlite3.Connection, project_id: int, run_id: int, alive_after: datetime | None = None
) -> int:
    """Mark ``interrupted`` every job an earlier run of the project left ``running`` (a Ctrl-C,
    a crash), ended at that run's last heartbeat, and end those runs. A run whose heartbeat is
    after ``alive_after`` is still working (a bench beside the runner, 2026-10-04) and is left
    alone. Returns how many jobs it closed."""
    rows = conn.execute(
        "SELECT j.id, r.id AS run, coalesce(r.heartbeat, j.started) AS at, r.heartbeat"
        " FROM jobs j JOIN runs r ON r.id = j.run_id"
        " WHERE r.project_id = ? AND r.id != ? AND j.outcome = 'running'",
        (project_id, run_id),
    ).fetchall()
    stale = [
        (job, run, at)
        for job, run, at, heartbeat in rows
        if alive_after is None
        or heartbeat is None
        or datetime.fromisoformat(heartbeat) <= alive_after
    ]
    for job, run, at in stale:
        conn.execute("UPDATE jobs SET outcome = 'interrupted', ended = ? WHERE id = ?", (at, job))
        conn.execute(
            "UPDATE runs SET ended = coalesce(ended, ?), verdict = coalesce(verdict, ?)"
            " WHERE id = ?",
            (at, "interrupted", run),
        )
    conn.commit()
    return len(stale)


def end_interrupted(conn: sqlite3.Connection, job_id: int) -> None:
    """End a job the runner recovered after a Ctrl-C or a crash (ADR 15 item 11): ``failed``,
    noted "interrupted", at its run's last heartbeat; and end that run as interrupted."""
    row = conn.execute(
        "SELECT j.run_id, coalesce(r.heartbeat, j.started) FROM jobs j"
        " JOIN runs r ON r.id = j.run_id WHERE j.id = ?",
        (job_id,),
    ).fetchone()
    if row is None:
        return
    run, at = row
    conn.execute(
        "UPDATE jobs SET outcome = 'failed', note = 'interrupted', ended = coalesce(ended, ?)"
        " WHERE id = ?",
        (at, job_id),
    )
    conn.execute(
        "UPDATE runs SET ended = coalesce(ended, ?), verdict = 'interrupted' WHERE id = ?",
        (at, run),
    )
    conn.commit()


def update_running_job(
    conn: sqlite3.Connection,
    job_id: int,
    *,
    tokens_in: int | None = None,
    tokens_cached: int | None = None,
    tokens_out: int | None = None,
    requests: int | None = None,
    steps: int | None = None,
    peak_context: int | None = None,
    edit_streak: int | None = None,
) -> None:
    """The live fields of a job still running (f1 D3); a finished job is left alone."""
    values = _given(
        tokens_in=tokens_in,
        tokens_cached=tokens_cached,
        tokens_out=tokens_out,
        requests=requests,
        steps=steps,
        peak_context=peak_context,
        edit_streak=edit_streak,
    )
    _update(conn, "jobs", job_id, values, where=" AND outcome = 'running'")


def add_finding(
    conn: sqlite3.Connection,
    milestone_id: int,
    key: str,
    *,
    job_id: int | None = None,
    ticket_id: int | None = None,
    severity: str | None = None,
    route: str | None = None,
    file: str | None = None,
    line: int | None = None,
    summary: str | None = None,
    detail: str | None = None,
    agent: str | None = None,
    verdict: str | None = None,
    resolved: bool | None = None,
) -> int:
    values = _given(
        job_id=job_id,
        ticket_id=ticket_id,
        severity=severity,
        route=route,
        file=file,
        line=line,
        summary=summary,
        detail=detail,
        agent=agent,
        verdict=verdict,
        resolved=resolved,
    )
    natural: dict[str, Value] = {"milestone_id": milestone_id, "key": key}
    return _upsert(conn, "findings", "milestone_id, key", natural, values)


def add_rating_change(
    conn: sqlite3.Connection,
    agent: str,
    skill: str,
    before: float,
    after: float,
    *,
    at: str,
    ticket_id: int | None = None,
    result: str | None = None,
) -> int:
    key: dict[str, Value] = {"agent": agent, "skill": skill, "at": at}
    values: dict[str, Value] = {"before": before, "after": after}
    values |= _given(ticket_id=ticket_id, result=result)
    return _upsert(conn, "rating_changes", "agent, skill, at", key, values)


def add_usage_event(
    conn: sqlite3.Connection,
    agent: str,
    at: str,
    kind: str,
    *,
    window: str | None = None,
    value: float | None = None,
    resets_at: str | None = None,
) -> int:
    """A refusal, a reset or a reading (f1-44: a window's share used, 0–1) of ``window``, or
    the runner's ``wait`` for Claude's limit until ``resets_at`` (f3-04)."""
    key: dict[str, Value] = {"agent": agent, "at": at, "kind": kind, "window": window}
    conflict = "agent, at, kind, ifnull(\"window\", '')"
    return _upsert(conn, "usage_events", conflict, key, _given(value=value, resets_at=resets_at))


CANT_START = "cant_start"  # the item of a project the runner can't open (F236 D7)
OWNER_PAUSE = "pause"  # the runner's usage event while the owner pauses the factory


def open_pause(conn: sqlite3.Connection) -> str | None:
    """When the owner's pause of the whole factory took, while it holds: the latest ``pause``
    event with no ``resets_at``. Every project's runner holds for it, whichever project the
    dashboard sent the request from (2026-11-18)."""
    row = conn.execute(
        "SELECT at FROM usage_events WHERE kind = ? AND resets_at IS NULL ORDER BY at DESC LIMIT 1",
        (OWNER_PAUSE,),
    ).fetchone()
    return None if row is None else str(row["at"])


def pause_ended(conn: sqlite3.Connection, since: str) -> bool:
    """Whether the pause that took at ``since`` was resumed: its event has a ``resets_at``."""
    row = conn.execute(
        "SELECT 1 FROM usage_events WHERE kind = ? AND at = ? AND resets_at IS NOT NULL",
        (OWNER_PAUSE, since),
    ).fetchone()
    return row is not None


def latest_readings(conn: sqlite3.Connection, agent_prefix: str) -> dict[str, sqlite3.Row]:
    """Each window's latest reading by any agent named ``agent_prefix…``: Claude's windows are
    the account's, whichever model's job read them (f1-44)."""
    rows = conn.execute(
        "SELECT * FROM usage_events WHERE kind = 'reading' AND agent LIKE ? AND \"window\""
        " IS NOT NULL ORDER BY at, id",
        (f"{agent_prefix}%",),
    )
    return {row["window"]: row for row in rows}


def refusals(conn: sqlite3.Connection, agent_prefix: str) -> list[sqlite3.Row]:
    """Every refusal by an agent named ``agent_prefix…``, oldest first (f1-25: what the
    allowance learns from, ADR 15 item 2)."""
    return conn.execute(
        "SELECT * FROM usage_events WHERE kind = 'refusal' AND agent LIKE ? ORDER BY at, id",
        (f"{agent_prefix}%",),
    ).fetchall()


def upsert_owner_item(
    conn: sqlite3.Connection,
    project_id: int,
    kind: str,
    subject: str,
    *,
    text: str | None = None,
    command: str | None = None,
    created: str | None = None,
) -> int:
    """An item the owner must act on (f1 D8). An open one keeps its ``created``; one that was
    resolved opens again, created anew."""
    key: dict[str, Value] = {"project_id": project_id, "kind": kind, "subject": subject}
    values = _given(text=text, command=command, created=created)
    columns = [*key, *values]
    sets = [f'"{c}" = excluded."{c}"' for c in values if c != "created"]
    if "created" in values:
        sets.append("created = iif(resolved IS NULL, created, excluded.created)")
    sets.append("resolved = NULL")
    row = conn.execute(
        f"INSERT INTO owner_items ({', '.join(columns)}) "  # noqa: S608 - names are ours
        f"VALUES ({', '.join('?' for _ in columns)}) "
        f"ON CONFLICT (project_id, kind, subject) DO UPDATE SET {', '.join(sets)} RETURNING id",
        [_sql_value(v) for v in [*key.values(), *values.values()]],
    ).fetchone()
    return int(row[0])


def resolve_owner_item(conn: sqlite3.Connection, item_id: int, at: str) -> None:
    _update(conn, "owner_items", item_id, {"resolved": at})


def open_owner_items(conn: sqlite3.Connection, project_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM owner_items WHERE project_id = ? AND resolved IS NULL ORDER BY id",
        (project_id,),
    ).fetchall()


def machine_items(conn: sqlite3.Connection, kind: str) -> list[sqlite3.Row]:
    """The open items of ``kind`` in every project: what they say (Claude's login, its updates)
    is true of the machine, so one stands for all."""
    return conn.execute(
        "SELECT * FROM owner_items WHERE kind = ? AND resolved IS NULL ORDER BY id", (kind,)
    ).fetchall()


def resolve_machine_items(conn: sqlite3.Connection, kind: str, at: str) -> None:
    for row in machine_items(conn, kind):
        resolve_owner_item(conn, row["id"], at)


def add_request(
    conn: sqlite3.Connection,
    project_id: int,
    kind: str,
    subject: str | None,
    value: str | None,
    created: str,
) -> int:
    """A request from the owner (f5 D1): ``signoff`` a milestone key, ``five_hour`` yes or no,
    ``queue`` a ticket id. Each is a new row: asking twice is two requests."""
    row = conn.execute(
        "INSERT INTO owner_requests (project_id, kind, subject, value, created)"
        " VALUES (?, ?, ?, ?, ?) RETURNING id",
        (project_id, kind, subject, value, created),
    ).fetchone()
    return int(row[0])


@dataclass(frozen=True)
class OwnerFile:
    """A file sent with the owner's words (F268 D2), its name cleaned and its type known."""

    name: str
    mime: str
    data: bytes


def add_request_with_files(
    conn: sqlite3.Connection,
    project_id: int,
    kind: str,
    subject: str | None,
    value: Mapping[str, object],
    files: Sequence[OwnerFile],
    created: str,
) -> int:
    """A request and its files in one transaction (ADR 49 item 2): its value is ``value`` as
    JSON, its ``files`` the ids of their rows, in the order sent."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        request_id = add_request(conn, project_id, kind, subject, None, created)
        ids = [
            conn.execute(
                "INSERT INTO owner_files (request_id, name, mime, size, bytes, created)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (request_id, file.name, file.mime, len(file.data), file.data, created),
            ).lastrowid
            for file in files
        ]
        change_request(conn, request_id, json.dumps({**value, "files": ids}))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return request_id


def request_files(conn: sqlite3.Connection, request_id: int) -> list[sqlite3.Row]:
    """The files sent with a request, in the order sent, with the bytes still held here."""
    return conn.execute(
        "SELECT * FROM owner_files WHERE request_id = ? ORDER BY id", (request_id,)
    ).fetchall()


def file_taken(conn: sqlite3.Connection, file_id: int, path: str) -> None:
    """The runner wrote a file to ``path``, in its project's repo: its bytes leave the database
    (ADR 49 item 3)."""
    conn.execute("UPDATE owner_files SET path = ?, bytes = NULL WHERE id = ?", (path, file_id))


def drop_files(conn: sqlite3.Connection, request_id: int) -> None:
    """The owner cancelled or dismissed a request: its files the runner never wrote go, or the
    database would hold them for good (ADR 49 item 3)."""
    conn.execute("DELETE FROM owner_files WHERE request_id = ? AND path IS NULL", (request_id,))


def taken_files(conn: sqlite3.Connection, project_id: int, ids: Sequence[int]) -> list[sqlite3.Row]:
    """Those of the files ``ids`` that are the project's and that the runner has written, by id:
    name, mime, size and path."""
    marks = ", ".join("?" for _ in ids)
    return conn.execute(
        "SELECT f.id, f.name, f.mime, f.size, f.path FROM owner_files f"  # noqa: S608 - only marks
        " JOIN owner_requests r ON r.id = f.request_id"
        f" WHERE r.project_id = ? AND f.path IS NOT NULL AND f.id IN ({marks})"
        " ORDER BY f.id",
        (project_id, *ids),
    ).fetchall()


def last_request(conn: sqlite3.Connection, project_id: int) -> sqlite3.Row | None:
    """The project's most recent request, finished or not."""
    row: sqlite3.Row | None = conn.execute(
        "SELECT * FROM owner_requests WHERE project_id = ? ORDER BY id DESC LIMIT 1",
        (project_id,),
    ).fetchone()
    return row


def open_requests(conn: sqlite3.Connection, project_id: int) -> list[sqlite3.Row]:
    """The project's requests not yet finished, oldest first."""
    return conn.execute(
        "SELECT * FROM owner_requests WHERE project_id = ? AND done IS NULL ORDER BY id",
        (project_id,),
    ).fetchall()


def open_requests_of(conn: sqlite3.Connection, kind: str) -> list[sqlite3.Row]:
    """Every project's requests of ``kind`` not yet finished, oldest first, each with its
    ``project``'s name (F415 D1)."""
    return conn.execute(
        "SELECT r.*, p.name AS project FROM owner_requests r JOIN projects p ON p.id = r.project_id"
        " WHERE r.kind = ? AND r.done IS NULL ORDER BY r.id",
        (kind,),
    ).fetchall()


def finish_request(conn: sqlite3.Connection, request_id: int, done: str, result: str) -> bool:
    """Finish a request with what came of it; False if it was finished already (once only)."""
    cursor = conn.execute(
        "UPDATE owner_requests SET done = ?, result = ? WHERE id = ? AND done IS NULL",
        (done, result, request_id),
    )
    return cursor.rowcount == 1


def change_request(conn: sqlite3.Connection, request_id: int, value: str) -> bool:
    """Replace an open request's value (F14 D2); False once it is finished: too late."""
    cursor = conn.execute(
        "UPDATE owner_requests SET value = ? WHERE id = ? AND done IS NULL", (value, request_id)
    )
    return cursor.rowcount == 1


def dismiss_request(conn: sqlite3.Connection, request_id: int, at: str) -> bool:
    """The owner dismissed a refused request's words (F31 D9); False if they had already."""
    cursor = conn.execute(
        "UPDATE owner_requests SET dismissed = ? WHERE id = ? AND dismissed IS NULL",
        (at, request_id),
    )
    return cursor.rowcount == 1


def queue_job(
    conn: sqlite3.Connection,
    project_id: int,
    kind: str,
    subject: str | None,
    reason: str,
    created: str,
    not_before: str | None = None,
) -> int:
    """Queue a support job (f8 D1); it waits until ``not_before`` when one is given. Each
    call is a new row: the trigger, not this function, decides whether one is due."""
    row = conn.execute(
        "INSERT INTO work_queue (project_id, kind, subject, reason, created, not_before)"
        " VALUES (?, ?, ?, ?, ?, ?) RETURNING id",
        (project_id, kind, subject, reason, created, not_before),
    ).fetchone()
    return int(row[0])


def passed_pre_reviews(conn: sqlite3.Connection, project_id: int) -> dict[str, list[str]]:
    """When each milestone's passed pre-reviews started (ADR 51 item 4), by the milestone's
    key, oldest first."""
    rows = conn.execute(
        "SELECT m.key, j.started FROM jobs j JOIN milestones m ON m.id = j.milestone_id"
        " WHERE m.project_id = ? AND j.role = 'pre-review' AND j.outcome = 'passed'"
        " AND j.started IS NOT NULL ORDER BY j.started, j.id",
        (project_id,),
    )
    found: dict[str, list[str]] = {}
    for key, started in rows:
        found.setdefault(key, []).append(started)
    return found


def open_jobs(conn: sqlite3.Connection, project_id: int) -> list[sqlite3.Row]:
    """The project's queued jobs not yet done, oldest first (the order queued on a tie)."""
    return conn.execute(
        "SELECT * FROM work_queue WHERE project_id = ? AND done IS NULL ORDER BY created, id",
        (project_id,),
    ).fetchall()


def finish_queued(conn: sqlite3.Connection, queue_id: int, done: str) -> bool:
    """Mark a queued job done; False if it was done already (once only)."""
    cursor = conn.execute(
        "UPDATE work_queue SET done = ? WHERE id = ? AND done IS NULL", (done, queue_id)
    )
    return cursor.rowcount == 1


def find_request(conn: sqlite3.Connection, request_id: int) -> sqlite3.Row | None:
    """A request by its id, finished or not."""
    row: sqlite3.Row | None = conn.execute(
        "SELECT * FROM owner_requests WHERE id = ?", (request_id,)
    ).fetchone()
    return row


# who writes in a planning thread (f6 D1); the runner, when it blocks a ticket (ADR 29 item 1)
AUTHORS = ("owner", "lead", "runner")


def planner_thread(
    conn: sqlite3.Connection, project_id: int, card: str, created: str
) -> sqlite3.Row:
    """The project's thread about ``card`` (or ``general``), made at ``created`` the first time."""
    conn.execute(
        "INSERT INTO planner_threads (project_id, card, created) VALUES (?, ?, ?)"
        " ON CONFLICT (project_id, card) DO NOTHING",
        (project_id, card, created),
    )
    row: sqlite3.Row = conn.execute(
        "SELECT * FROM planner_threads WHERE project_id = ? AND card = ?", (project_id, card)
    ).fetchone()
    return row


def find_thread(conn: sqlite3.Connection, project_id: int, card: str) -> sqlite3.Row | None:
    """The project's thread about ``card``, without making one."""
    row: sqlite3.Row | None = conn.execute(
        "SELECT * FROM planner_threads WHERE project_id = ? AND card = ?", (project_id, card)
    ).fetchone()
    return row


def set_thread_archived(
    conn: sqlite3.Connection, thread_id: int, at: str | None, why: str | None = None
) -> None:
    """Archive a thread at ``at`` with why (F31 D1), or open it again with None (the owner,
    2026-10-07), which clears why."""
    conn.execute(
        "UPDATE planner_threads SET archived = ?, archived_why = ? WHERE id = ?",
        (at, why if at is not None else None, thread_id),
    )


def set_thread_starred(conn: sqlite3.Connection, thread_id: int, at: str | None) -> None:
    """Star a thread at ``at`` (F333 D1), or unstar it with None."""
    conn.execute("UPDATE planner_threads SET starred = ? WHERE id = ?", (at, thread_id))


def starred_threads(conn: sqlite3.Connection, project_id: int) -> frozenset[str]:
    """The project's starred threads, by their short keys (F333 D2)."""
    rows = conn.execute(
        "SELECT card FROM planner_threads WHERE project_id = ? AND starred IS NOT NULL",
        (project_id,),
    )
    return frozenset(str(row[0]) for row in rows)


def once(conn: sqlite3.Connection, name: str, at: str) -> bool:
    """Mark the one-off step ``name`` done (F55 D3): True the first time only."""
    found = conn.execute("INSERT OR IGNORE INTO once_steps (name, at) VALUES (?, ?)", (name, at))
    return found.rowcount == 1


def _as_utc(value: object) -> str | None:
    """``value`` as the same instant in UTC, or None when it isn't a time with an offset."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    return moment.astimezone(UTC).isoformat()


def convert_old_times_to_utc(conn: sqlite3.Connection, at: str) -> int:
    """F187 D5: every stored time with a local offset becomes the same instant in UTC, in one
    transaction that also marks the step done. Returns how many values changed. A value that
    collides with a unique key raises ``sqlite3.IntegrityError`` after a rollback: nothing
    changed, nothing deleted, the step still owed."""
    changed = 0
    conn.execute("BEGIN IMMEDIATE")
    try:
        for table, columns in UTC_COLUMNS.items():
            for column in columns:
                rows = conn.execute(
                    f'SELECT rowid, "{column}" FROM {table} WHERE "{column}" IS NOT NULL'  # noqa: S608
                ).fetchall()
                for rowid, value in rows:
                    converted = _as_utc(value)
                    if converted is not None and converted != value:
                        conn.execute(
                            f'UPDATE {table} SET "{column}" = ? WHERE rowid = ?',  # noqa: S608
                            (converted, rowid),
                        )
                        changed += 1
        once(conn, UTC_STEP, at)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return changed


def utc_step_owed(conn: sqlite3.Connection) -> bool:
    return conn.execute("SELECT 1 FROM once_steps WHERE name = ?", (UTC_STEP,)).fetchone() is None


def set_thread_session(conn: sqlite3.Connection, thread_id: int, session_id: str) -> None:
    """The Claude session the thread's next planner job resumes (f6 D3)."""
    _update(conn, "planner_threads", thread_id, {"session_id": session_id})


def unread_merges(conn: sqlite3.Connection, thread_id: int) -> list[str]:
    """The cards merged into the thread's card whose threads its next job reads (F49 D4)."""
    row = conn.execute(
        "SELECT merges_unread FROM planner_threads WHERE id = ?", (thread_id,)
    ).fetchone()
    return list(json.loads(row[0])) if row is not None and row[0] else []


def set_unread_merges(conn: sqlite3.Connection, thread_id: int, cards: Sequence[str]) -> None:
    """The cards merged into the thread's card still to be read by its next job (F49 D4)."""
    value = json.dumps(list(cards)) if cards else None
    conn.execute("UPDATE planner_threads SET merges_unread = ? WHERE id = ?", (value, thread_id))


def add_planner_message(
    conn: sqlite3.Connection,
    thread_id: int,
    author: str,
    at: str,
    text: str,
    *,
    points: Sequence[object] | None = None,
    proposals: Sequence[object] | None = None,
    job_id: int | None = None,
) -> int:
    """A message on a thread, its ``points`` and ``proposals`` kept as JSON (f6 D1, D2)."""
    if author not in AUTHORS:
        raise ValueError(f"a message's author is {' or '.join(AUTHORS)}, not {author!r}")
    row = conn.execute(
        "INSERT INTO planner_messages (thread_id, author, at, text, points, proposals, job_id)"
        " VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
        (
            thread_id,
            author,
            at,
            text,
            None if points is None else _sql_value(points),
            None if proposals is None else _sql_value(proposals),
            job_id,
        ),
    ).fetchone()
    return int(row[0])


def find_planner_message(conn: sqlite3.Connection, message_id: int) -> sqlite3.Row | None:
    found: sqlite3.Row | None = conn.execute(
        "SELECT * FROM planner_messages WHERE id = ?", (message_id,)
    ).fetchone()
    return found


def planner_messages(conn: sqlite3.Connection, thread_id: int) -> list[sqlite3.Row]:
    """A thread's messages, oldest first."""
    return conn.execute(
        "SELECT * FROM planner_messages WHERE thread_id = ? ORDER BY id", (thread_id,)
    ).fetchall()


def thread_cards(conn: sqlite3.Connection, project_id: int) -> list[str]:
    """Every thread's card (or ``general``), oldest first."""
    rows = conn.execute(
        "SELECT card FROM planner_threads WHERE project_id = ? ORDER BY id", (project_id,)
    ).fetchall()
    return [row["card"] for row in rows]


def latest_proposals(
    conn: sqlite3.Connection, project_id: int, card: str
) -> list[dict[str, object]]:
    """The proposals of the latest lead message that lists some on the thread about ``card``
    (f6 D6's open ones, before the owner's requests about them)."""
    row = conn.execute(
        "SELECT m.proposals FROM planner_messages m"
        " JOIN planner_threads t ON t.id = m.thread_id"
        " WHERE t.project_id = ? AND t.card = ? AND m.author = 'lead'"
        " AND m.proposals IS NOT NULL AND m.proposals != '[]' ORDER BY m.id DESC LIMIT 1",
        (project_id, card),
    ).fetchone()
    found = json.loads(row["proposals"]) if row else []
    return [proposal for proposal in found if isinstance(proposal, dict)]


def find_proposal(
    conn: sqlite3.Connection, project_id: int, card: str, proposal_id: str
) -> dict[str, object] | None:
    """A proposal on the thread about ``card`` as the lead last listed it (f6 D2), if any."""
    rows = conn.execute(
        "SELECT m.proposals FROM planner_messages m"
        " JOIN planner_threads t ON t.id = m.thread_id"
        " WHERE t.project_id = ? AND t.card = ? AND m.author = 'lead'"
        " AND m.proposals IS NOT NULL ORDER BY m.id DESC",
        (project_id, card),
    ).fetchall()
    for row in rows:
        for proposal in json.loads(row["proposals"]):
            if isinstance(proposal, dict) and proposal.get("id") == proposal_id:
                return proposal
    return None
