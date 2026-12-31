"""The factory's metrics database (f1 D2): schema, migrations and idempotent writes."""

import json
import sqlite3
from datetime import datetime, timedelta

import pytest

from runner import dispatch, metrics

TABLES = {
    "projects",
    "milestones",
    "runs",
    "tickets",
    "jobs",
    "findings",
    "rating_changes",
    "usage_events",
    "owner_items",
    "owner_requests",
    "owner_files",
    "work_queue",
    "planner_threads",
    "planner_messages",
    "board_order",
    "queue_plan",
}
T0 = "2026-09-30T15:23:11+02:00"
T1 = "2026-09-30T15:40:00+02:00"


@pytest.fixture
def db(tmp_path):
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    yield conn
    conn.close()


@pytest.fixture
def ids(db):
    project = metrics.upsert_project(db, "coucou", repo="/src/coucou")
    milestone = metrics.upsert_milestone(db, project, "f1", title="The factory measures itself")
    run = metrics.upsert_run(db, project, "20260930-152311", command="milestone f1", started=T0)
    ticket = metrics.upsert_ticket(db, project, "f1-01-metrics-db", milestone_id=milestone)
    return {"project": project, "milestone": milestone, "run": run, "ticket": ticket}


def _tables(conn):
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {row[0] for row in rows}


def _count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608


def _job(db, ids, **overrides):
    fields = {
        "ticket_id": ids["ticket"],
        "milestone_id": ids["milestone"],
        "role": "developer",
        "agent": "local-qwen3.6-35b-a3b",
        "attempt": 1,
        "started": T0,
    }
    return metrics.start_job(db, ids["run"], **(fields | overrides))


def _on(db, ids, model, *, at, agent="claude-sonnet"):
    """A job started at minute ``at`` and finished on ``model``."""
    job = _job(db, ids, agent=agent, attempt=at, started=f"2026-12-23T10:{at:02}:00+00:00")
    metrics.finish_job(db, job, ended=T1, outcome="passed", model=model)
    return job


def _claim(db, job):
    return metrics.claim_new_model(db, job, "claude-", T1)


def test_a_new_model_is_claimed_once_naming_the_latest_earlier_one(db, ids):
    """F407 D4."""
    _on(db, ids, "claude-sonnet-5-4", at=1)
    _on(db, ids, "claude-sonnet-5-5", at=2)
    _on(db, ids, None, at=3)
    first = _on(db, ids, "claude-sonnet-5-6", at=4)
    assert _claim(db, first) == ("claude-sonnet", "claude-sonnet-5-5", "claude-sonnet-5-6")
    assert _claim(db, first) is None
    assert _claim(db, _on(db, ids, "claude-sonnet-5-6", at=5)) is None
    assert _claim(db, _on(db, ids, "claude-sonnet-5-5", at=6)) is None  # one it ran on


def test_a_first_job_an_unknown_model_and_another_harness_claim_nothing(db, ids):
    assert _claim(db, _on(db, ids, "claude-sonnet-5-6", at=1)) is None
    assert _claim(db, _on(db, ids, None, at=2)) is None
    _on(db, ids, "a", at=3, agent="local-m")
    assert _claim(db, _on(db, ids, "b", at=4, agent="local-m")) is None


def test_of_two_jobs_that_finish_on_a_new_model_together_one_claims_it(db, ids):
    """Both rows are written before either looks."""
    _on(db, ids, "old", at=1)
    one, two = _on(db, ids, "new", at=2), _on(db, ids, "new", at=3)
    found = [_claim(db, two), _claim(db, one)]
    assert found == [None, ("claude-sonnet", "old", "new")]


def test_a_fresh_path_gets_every_table_and_the_latest_version(tmp_path):
    path = tmp_path / "nested" / "folder" / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    assert path.is_file()
    assert _tables(conn) >= TABLES
    assert conn.execute("PRAGMA user_version").fetchone()[0] == 28 == len(metrics.MIGRATIONS)
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    conn.close()


def test_a_milestones_tickets_are_found_by_index_not_by_reading_every_ticket(tmp_path):
    """The floor joins milestones to tickets on every poll: without the index SQLite read every
    ticket once per milestone, 0.5 s a poll on the real database."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    plan = conn.execute(
        "EXPLAIN QUERY PLAN SELECT m.key, t.ticket FROM milestones m"
        " LEFT JOIN tickets t ON t.milestone_id = m.id"
    ).fetchall()
    steps = [row[3] for row in plan]
    # SQLite builds an AUTOMATIC index on a small table by itself, never on the real one
    assert any(
        "SEARCH t USING INDEX" in s and "milestone_id" in s and "AUTOMATIC" not in s for s in steps
    ), steps
    assert not any(s.startswith("SCAN t") for s in steps), steps
    conn.close()


def test_an_older_database_gains_the_per_milestone_indexes_and_keeps_its_rows(tmp_path):
    """F228 D5: a ticket's jobs, a milestone's jobs and its tickets are each found by index."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:21])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 21;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute("INSERT INTO milestones (project_id, key) VALUES (1, 'f7')")
    old.execute("INSERT INTO tickets (project_id, milestone_id, ticket) VALUES (1, 1, 'f7-01')")
    old.execute("INSERT INTO runs (project_id, run_dir, started) VALUES (1, 'r', ?)", (T0,))
    old.execute(
        "INSERT INTO jobs (run_id, ticket_id, milestone_id, role, agent, attempt, started)"
        " VALUES (1, 1, 1, 'developer', 'claude', 1, ?)",
        (T0,),
    )
    reads = (
        "SELECT * FROM projects",
        "SELECT * FROM milestones",
        "SELECT id, project_id, milestone_id, ticket FROM tickets",  # later steps add columns
        "SELECT * FROM runs",
        "SELECT id, run_id, ticket_id, milestone_id, role, agent, attempt, started FROM jobs",
    )
    before = [old.execute(query).fetchall() for query in reads]
    old.close()

    conn = metrics.open_db(path)
    assert [[tuple(row) for row in conn.execute(query)] for query in reads] == before
    for table, column, query in (
        ("jobs", "ticket_id", "SELECT * FROM jobs WHERE ticket_id = 1"),
        ("jobs", "milestone_id", "SELECT * FROM jobs WHERE milestone_id = 1"),
        ("tickets", "milestone_id", "SELECT * FROM tickets WHERE milestone_id = 1"),
    ):
        [step] = [row[3] for row in conn.execute("EXPLAIN QUERY PLAN " + query)]
        assert step.startswith(f"SEARCH {table} USING INDEX") and f"({column}=?)" in step, step
    conn.close()


def test_an_older_database_gains_the_index_on_a_threads_messages_and_keeps_its_rows(tmp_path):
    """F324 D5: a thread's latest message is found by index."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:22])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 22;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute(
        "INSERT INTO planner_threads (project_id, card, created) VALUES (1, 'f7', ?)", (T0,)
    )
    old.execute(
        "INSERT INTO planner_messages (thread_id, author, at, text) VALUES (1, 'lead', ?, 'hi')",
        (T0,),
    )
    reads = ("SELECT * FROM planner_threads", "SELECT * FROM planner_messages")
    before = [old.execute(query).fetchall() for query in reads]
    old.close()

    conn = metrics.open_db(path)
    assert [[tuple(row) for row in conn.execute(query)] for query in reads] == before
    query = "SELECT max(id) FROM planner_messages WHERE thread_id = 1"
    [step] = [row[3] for row in conn.execute("EXPLAIN QUERY PLAN " + query)]
    assert step.startswith("SEARCH planner_messages USING") and "(thread_id=?)" in step, step
    conn.close()


def test_an_older_database_lets_a_stopped_attempts_number_be_used_again(tmp_path):
    """ADR 64: the job the owner stopped keeps its row, and the one that goes on has its number.
    Every other job started again still restarts its own row."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:23])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 23;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute("INSERT INTO runs (project_id, run_dir, started) VALUES (1, 'r', ?)", (T0,))
    old.execute(
        "INSERT INTO jobs (run_id, role, agent, attempt, outcome, note)"
        " VALUES (1, 'developer', 'local', 1, 'failed', 'skipped by you')"
    )
    old.close()

    conn = metrics.open_db(path)

    def start() -> int:
        return metrics.start_job(
            conn, 1, ticket_id=None, milestone_id=None, role="developer", agent="local",
            attempt=1, started=T0,
        )  # fmt: skip

    again = start()
    assert again != 1 and start() == again
    for note in ("paused by you", "skipped by you"):
        metrics.finish_job(conn, again, ended=T0, outcome="failed", note=note)
        fresh = start()
        assert fresh != again
        again = fresh
    metrics.finish_job(conn, again, ended=T0, outcome="failed", note="refused")
    assert start() == again
    conn.close()


def test_an_older_database_gains_a_tickets_code_lines_empty_and_keeps_its_rows(tmp_path):
    """F296 D1: NULL until a merge or a run's start counts them."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:24])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 24;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute("INSERT INTO tickets (project_id, ticket, \"commit\") VALUES (1, 'f7-01', 'a')")
    old.close()

    conn = metrics.open_db(path)
    query = 'SELECT ticket, "commit", code_added, code_removed FROM tickets'
    assert [tuple(row) for row in conn.execute(query)] == [("f7-01", "a", None, None)]
    conn.close()


def test_an_older_database_keeps_its_requests_and_gains_an_empty_file_table(tmp_path):
    """F268 D2."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:25])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 25;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute(
        "INSERT INTO owner_requests (project_id, kind, value, created) VALUES (1, 'plant', 'v', ?)",
        (T0,),
    )
    old.close()

    conn = metrics.open_db(path)
    assert [r["value"] for r in metrics.open_requests(conn, 1)] == ["v"]
    assert _count(conn, "owner_files") == 0
    columns = [row[1] for row in conn.execute("PRAGMA table_info(owner_files)")]
    assert columns == ["id", "request_id", "name", "mime", "size", "bytes", "path", "created"]
    conn.close()


def test_a_request_keeps_its_files_and_deleting_its_project_takes_them(db, ids):
    """F268 D1, D2: the value holds the files' ids in the order sent."""
    files = [
        metrics.OwnerFile("a.png", "image/png", b"\x89\x00"),
        metrics.OwnerFile("b.log", "text/plain", b""),
    ]
    other = metrics.upsert_project(db, "other")
    kept = metrics.add_request_with_files(db, other, "plant", None, {"text": "x"}, files[:1], T0)
    asked = metrics.add_request_with_files(
        db, ids["project"], "plan_message", "f1", {"text": "é"}, files, T1
    )
    rows = db.execute("SELECT * FROM owner_files WHERE request_id = ?", (asked,)).fetchall()
    assert [tuple(r)[2:] for r in rows] == [
        ("a.png", "image/png", 2, b"\x89\x00", None, T1),
        ("b.log", "text/plain", 0, b"", None, T1),
    ]
    row = metrics.find_request(db, asked)
    assert row is not None and (row["kind"], row["subject"], row["created"]) == (
        "plan_message", "f1", T1,
    )  # fmt: skip
    assert json.loads(row["value"]) == {"text": "é", "files": [r["id"] for r in rows]}

    metrics.delete_project(db, ids["project"])
    assert [r["request_id"] for r in db.execute("SELECT * FROM owner_files")] == [kept]


def test_only_a_projects_own_merged_and_uncounted_tickets_wait_for_their_code_lines(db):
    """F296 D1: a count of zero is a count; no commit, no wait."""
    mine = metrics.upsert_project(db, "coucou")
    other = metrics.upsert_project(db, "softfield")
    metrics.upsert_ticket(db, mine, "m1-01", commit="a")
    metrics.upsert_ticket(
        db, mine, "m1-02", commit="b", code_added=0, code_removed=0, largest_file=0
    )
    metrics.upsert_ticket(db, mine, "m1-03")
    metrics.upsert_ticket(db, mine, "m1-04", commit="")
    metrics.upsert_ticket(db, other, "m1-05", commit="c")
    assert metrics.uncounted_commits(db, mine) == [("m1-01", "a")]
    metrics.upsert_ticket(db, mine, "m1-01", code_added=3, code_removed=2)
    assert metrics.uncounted_commits(db, mine) == [("m1-01", "a")]  # its longest file's still
    metrics.upsert_ticket(db, mine, "m1-01", largest_file=400)
    assert metrics.uncounted_commits(db, mine) == []
    metrics.upsert_ticket(db, mine, "m1-01", state="done")  # a later write keeps them
    row = db.execute(
        "SELECT code_added, code_removed, largest_file FROM tickets WHERE ticket = 'm1-01'"
    ).fetchone()
    assert tuple(row) == (3, 2, 400)


def test_a_project_can_be_renamed_with_its_history_and_names_run_on_from_a_number(db):
    project = metrics.upsert_project(db, "hello", repo="/r/hello")
    metrics.upsert_milestone(db, project, "m1", title="old")
    metrics.upsert_project(db, "hello-1")
    assert metrics.free_name(db, "hello", 1) == "hello-2"
    assert metrics.free_name(db, "hello", 3) == "hello-3"
    metrics.rename_project(db, "hello", "hello-2")
    assert metrics.find_project(db, "hello") is None
    assert metrics.find_project(db, "hello-2") == project
    assert metrics.project_state(db, "hello-2") == ("/r/hello", None)
    assert metrics.project_state(db, "hello") is None


def test_deleting_a_project_takes_all_it_holds_and_leaves_ratings_and_others(db, ids):
    """F136 D3: children before parents; a rating change stays, its ticket cleared."""
    job = _job(db, ids)
    metrics.queue_job(db, ids["project"], "planner", "f1", "why", T0)
    db.execute("UPDATE work_queue SET started_job = ?", (job,))
    thread = metrics.planner_thread(db, ids["project"], "f1", T0)
    metrics.add_planner_message(db, thread["id"], "owner", T0, "hi", job_id=job)
    db.execute(
        "INSERT INTO findings (job_id, milestone_id, ticket_id, key) VALUES (?, ?, ?, 'k')",
        (job, ids["milestone"], ids["ticket"]),
    )
    metrics.set_board_order(db, ids["project"], ["f1"])
    metrics.add_rating_change(db, "a", "s", 1, 2, at=T0, ticket_id=ids["ticket"])
    metrics.add_usage_event(db, "claude", T0, "used", value=1)
    other = metrics.upsert_project(db, "other")
    metrics.upsert_milestone(db, other, "f9", title="stays")
    db.commit()

    metrics.delete_project(db, ids["project"])

    assert metrics.find_project(db, "coucou") is None
    for table in (
        "milestones", "runs", "tickets", "jobs", "findings", "work_queue",
        "planner_threads", "planner_messages", "board_order",
    ):  # fmt: skip
        count = _count(db, table)
        assert count == (1 if table == "milestones" else 0), table
    assert db.execute("SELECT ticket_id FROM rating_changes").fetchall()[0][0] is None
    assert _count(db, "usage_events") == 1
    assert metrics.find_project(db, "other") == other


def test_the_board_order_is_rewritten_whole_per_project(db):
    """F222 D5: the dashboard's copy of each project's queue list."""
    first = metrics.upsert_project(db, "coucou")
    second = metrics.upsert_project(db, "softfield")
    metrics.set_board_order(db, first, ["f9", "bug-07-a", "f7"])
    metrics.set_board_order(db, second, ["f1"])
    metrics.set_board_order(db, first, ["f7", "f9"])
    assert metrics.board_order(db, first) == ["f7", "f9"]
    assert metrics.board_order(db, second) == ["f1"]
    metrics.set_board_order(db, first, [])
    assert metrics.board_order(db, first) == []


def _plan(at: datetime, subject: str) -> dispatch.FactoryPlan:
    line = dispatch.PlanLine(
        "coucou", "ticket", subject, "Its goal", "developer", "go", None, "place 1", "m1",
        preflight=("referenced path does not exist: render.js",),
    )  # fmt: skip
    return dispatch.FactoryPlan(at, 0, "The fast lane goes first", ("Next: x",), (line,), "x")


def test_the_queue_plan_is_one_row_replaced_each_time(db):
    """F279 D1: the runner's plan at its last pick, `at` in UTC, read back as stored."""
    assert metrics.latest_queue_plan(db) is None
    at = datetime.fromisoformat(T0)
    metrics.store_queue_plan(db, _plan(at, "m1-01-thing"))
    metrics.store_queue_plan(db, _plan(at + timedelta(minutes=2), "m1-02-next"))
    assert _count(db, "queue_plan") == 1
    stored = metrics.latest_queue_plan(db)
    assert stored is not None
    assert stored["at"] == "2026-09-30T13:25:11+00:00"
    assert stored["picked"] == 0
    assert stored["sentence"] == "The fast lane goes first"
    assert stored["facts"] == ["Next: x"]
    assert stored["next_up"] == "x"
    [line] = stored["lines"]
    assert (line["project"], line["subject"], line["group"]) == ("coucou", "m1-02-next", "go")
    assert line["preflight"] == ["referenced path does not exist: render.js"]
    assert line["waits"] is None


def test_opening_again_changes_nothing(tmp_path):
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    metrics.upsert_project(conn, "coucou")
    schema = conn.execute("SELECT sql FROM sqlite_master ORDER BY name").fetchall()
    conn.close()

    again = metrics.open_db(path)
    assert again.execute("SELECT sql FROM sqlite_master ORDER BY name").fetchall() == schema
    assert again.execute("PRAGMA user_version").fetchone()[0] == len(metrics.MIGRATIONS)
    assert _count(again, "projects") == 1
    again.close()


def test_a_version_1_database_keeps_its_usage_events_and_gains_a_window(tmp_path):
    """f1-44: the database already holds f1's refusals when the window column arrives."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    old.executescript(f"BEGIN;\n{metrics.MIGRATIONS[0]}\nPRAGMA user_version = 1;\nCOMMIT;")
    old.execute(
        "INSERT INTO usage_events (agent, at, kind, resets_at) VALUES (?, ?, ?, ?)",
        ("claude-opus", T0, "refusal", T1),
    )
    old.close()

    conn = metrics.open_db(path)
    row = conn.execute("SELECT agent, at, kind, resets_at, window FROM usage_events").fetchone()
    assert tuple(row) == ("claude-opus", T0, "refusal", T1, None)
    metrics.add_usage_event(conn, "claude-opus", T0, "refusal", resets_at=T1)
    assert _count(conn, "usage_events") == 1
    conn.close()


def test_a_version_2_database_keeps_its_runs_and_gains_their_activity(tmp_path):
    """f1-51: the runs already written stay; the new columns start empty."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:2])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 2;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute(
        "INSERT INTO runs (project_id, run_dir, started, heartbeat) VALUES (1, 'r1', ?, ?)",
        (T0, T1),
    )
    old.close()

    conn = metrics.open_db(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(metrics.MIGRATIONS)
    row = conn.execute(
        "SELECT run_dir, started, heartbeat, activity, waiting_until, reserve FROM runs"
    ).fetchone()
    assert tuple(row) == ("r1", T0, T1, None, None, None)
    conn.close()


def test_a_version_3_database_keeps_its_jobs_and_gains_an_empty_model(tmp_path):
    """f2-04: the jobs already written stay; their model is empty until backfill reads it."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:3])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 3;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute("INSERT INTO runs (project_id, run_dir) VALUES (1, 'r1')")
    old.execute(
        "INSERT INTO jobs (run_id, role, agent, attempt, log_path)"
        " VALUES (1, 'review', 'claude-opus', 1, '.softfield/var/runs/r1/claude-review-f1.log')"
    )
    old.close()

    conn = metrics.open_db(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(metrics.MIGRATIONS)
    row = conn.execute("SELECT agent, log_path, model FROM jobs").fetchone()
    assert tuple(row) == ("claude-opus", ".softfield/var/runs/r1/claude-review-f1.log", None)
    conn.close()


def test_a_version_4_database_keeps_its_items_and_gains_an_empty_request_table(tmp_path):
    """f5 D1: the owner's requests from the dashboard get a table of their own."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:4])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 4;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute("INSERT INTO owner_items (project_id, kind, subject) VALUES (1, 'signoff', 'f4')")
    old.close()

    conn = metrics.open_db(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(metrics.MIGRATIONS)
    assert _count(conn, "owner_items") == 1 and _count(conn, "owner_requests") == 0
    conn.close()


def test_a_version_5_database_keeps_its_milestones_and_gains_empty_cards(tmp_path):
    """f5 D4: a milestone's card (state, area) starts empty until the runner syncs."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:5])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 5;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute("INSERT INTO milestones (project_id, key, title) VALUES (1, 'f4', 'Always on')")
    old.close()

    conn = metrics.open_db(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(metrics.MIGRATIONS)
    row = conn.execute("SELECT key, title, state, area FROM milestones").fetchone()
    assert tuple(row) == ("f4", "Always on", None, None)
    conn.close()


def test_a_version_15_database_keeps_its_cards_and_their_numbers_go(tmp_path):
    """F222 D8: ``milestones.priority`` is dropped, the rest of each card kept;
    ``projects.priority``, the Projects page's own order, stays."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:15])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 15;\nCOMMIT;")
    old.execute("INSERT INTO projects (name, priority) VALUES ('coucou', 3)")
    old.execute(
        "INSERT INTO milestones (project_id, key, title, state, priority, area)"
        " VALUES (1, 'f4', 'Always on', 'ready', 7, 'factory')"
    )
    old.close()

    conn = metrics.open_db(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(metrics.MIGRATIONS)
    columns = {row[1] for row in conn.execute("PRAGMA table_info(milestones)")}
    assert "priority" not in columns
    row = conn.execute("SELECT key, title, state, area FROM milestones").fetchone()
    assert tuple(row) == ("f4", "Always on", "ready", "factory")
    assert conn.execute("SELECT priority FROM projects").fetchone()[0] == 3
    conn.close()


def test_a_version_6_database_keeps_its_tickets_and_gains_an_empty_area(tmp_path):
    """f5 D5: a bug ticket's area (factory or product); earlier tickets have none."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:6])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 6;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute("INSERT INTO tickets (project_id, ticket) VALUES (1, 'f4-01-a')")
    old.close()

    conn = metrics.open_db(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(metrics.MIGRATIONS)
    row = conn.execute("SELECT ticket, area FROM tickets").fetchone()
    assert tuple(row) == ("f4-01-a", None)
    project = conn.execute("SELECT id FROM projects").fetchone()[0]
    metrics.upsert_ticket(conn, project, "bug-01-x", area="product")
    metrics.upsert_ticket(conn, project, "bug-01-x", state="done")
    area = conn.execute("SELECT area FROM tickets WHERE ticket = 'bug-01-x'").fetchone()[0]
    assert area == "product"
    conn.close()


@pytest.mark.parametrize("version", [5, 7])
def test_an_older_database_keeps_its_requests_and_gains_an_empty_work_queue(tmp_path, version):
    """f8 D1: the queue arrives empty beside what the database already holds."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:version])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = {version};\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute(
        "INSERT INTO owner_requests (project_id, kind, subject, created)"
        " VALUES (1, 'signoff', 'f7', ?)",
        (T0,),
    )
    old.close()

    conn = metrics.open_db(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(metrics.MIGRATIONS)
    assert _count(conn, "owner_requests") == 1 and _count(conn, "work_queue") == 0
    columns = [row[1] for row in conn.execute("PRAGMA table_info(work_queue)")]
    assert columns == [
        "id",
        "project_id",
        "kind",
        "subject",
        "reason",
        "created",
        "not_before",
        "started_job",
        "done",
    ]
    conn.close()


def test_a_version_10_database_keeps_its_requests_none_dismissed(tmp_path):
    """F31 D9: a refused request's words wait on the desk until the owner dismisses them."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:10])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 10;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute(
        "INSERT INTO owner_requests (project_id, kind, created, done, result)"
        " VALUES (1, 'plant', ?, ?, 'refused')",
        (T0, T1),
    )
    old.close()

    conn = metrics.open_db(path)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(metrics.MIGRATIONS)
    assert conn.execute("SELECT result, dismissed FROM owner_requests").fetchone()[:] == (
        "refused",
        None,
    )
    assert metrics.dismiss_request(conn, 1, T1) and not metrics.dismiss_request(conn, 1, T1)
    assert conn.execute("SELECT dismissed FROM owner_requests").fetchone()[0] == T1
    conn.close()


def test_a_queued_job_is_open_oldest_first_until_finished_once(db, ids):
    """f8 D1: triggers queue rows; the project's open ones come back in the order queued."""
    project = ids["project"]
    other = metrics.upsert_project(db, "elsewhere")
    later = "2026-09-30T18:00:00+02:00"
    review = metrics.queue_job(db, project, "review", "f1", "4 merges since the last", T1)
    checkpoint = metrics.queue_job(
        db, project, "checkpoint", "f1-02-a", "2 developer merges", T0, not_before=later
    )
    metrics.queue_job(db, other, "review", "x1", "elsewhere's review", T0)
    assert review != checkpoint

    rows = metrics.open_jobs(db, project)
    assert [
        (r["id"], r["kind"], r["subject"], r["reason"], r["created"], r["not_before"]) for r in rows
    ] == [
        (checkpoint, "checkpoint", "f1-02-a", "2 developer merges", T0, later),
        (review, "review", "f1", "4 merges since the last", T1, None),
    ]
    assert all(r["done"] is None and r["started_job"] is None for r in rows)

    assert metrics.finish_queued(db, checkpoint, T1)
    assert [r["id"] for r in metrics.open_jobs(db, project)] == [review]
    # Finished once: a second finish changes nothing and says so.
    assert not metrics.finish_queued(db, checkpoint, later)
    done = db.execute("SELECT done FROM work_queue WHERE id = ?", (checkpoint,)).fetchone()[0]
    assert done == T1


def test_jobs_queued_at_the_same_time_stay_in_the_order_queued(db, ids):
    project = ids["project"]
    first = metrics.queue_job(db, project, "escalation", "f1-03-b", "blocked twice", T0)
    second = metrics.queue_job(db, project, "direction", "f1-04-c", "gates failed", T0)
    assert [r["id"] for r in metrics.open_jobs(db, project)] == [first, second]


def test_a_milestone_keeps_its_card(db, ids):
    """f5 D4: state and area are upserted like the rest; None keeps them. A card has no number
    (F222 D8): the queue's list orders it."""
    project = ids["project"]
    metrics.upsert_milestone(db, project, "f1", state="building", area="factory")
    metrics.upsert_milestone(db, project, "f1", status="review")
    row = db.execute("SELECT state, area FROM milestones WHERE key = 'f1'").fetchone()
    assert tuple(row) == ("building", "factory")


def test_a_request_is_open_until_finished_once_with_its_result(db, ids):
    """f5 D1: the dashboard adds a row; the runner finishes it with what came of it."""
    project = ids["project"]
    other = metrics.upsert_project(db, "elsewhere")
    first = metrics.add_request(db, project, "signoff", "f4-always-on", None, T0)
    second = metrics.add_request(db, project, "five_hour", None, "yes", T1)
    metrics.add_request(db, other, "queue", "x1-01-thing", None, T0)
    assert first != second
    rows = metrics.open_requests(db, project)
    assert [(r["id"], r["kind"], r["subject"], r["value"]) for r in rows] == [
        (first, "signoff", "f4-always-on", None),
        (second, "five_hour", None, "yes"),
    ]
    assert [r["created"] for r in rows] == [T0, T1]
    assert all(r["done"] is None and r["result"] is None for r in rows)

    assert metrics.finish_request(db, first, T1, "signed off f4-always-on")
    assert [r["id"] for r in metrics.open_requests(db, project)] == [second]
    # Finished once: a second finish changes nothing and says so.
    assert not metrics.finish_request(db, first, "2026-10-01T00:00:00+02:00", "again")
    row = db.execute("SELECT done, result FROM owner_requests WHERE id = ?", (first,)).fetchone()
    assert tuple(row) == (T1, "signed off f4-always-on")


def test_a_project_is_found_by_name_without_being_made(db, ids):
    assert metrics.find_project(db, "coucou") == ids["project"]
    assert metrics.find_project(db, "nowhere") is None
    assert _count(db, "projects") == 1


def test_a_job_records_the_model_it_ran_on(db, ids):
    """f2-04: started on the agent's model, finished on the one its harness reported."""
    job = _job(db, ids, agent="claude-sonnet", model="sonnet")
    assert db.execute("SELECT model FROM jobs").fetchone()[0] == "sonnet"
    metrics.finish_job(db, job, ended=T1, outcome="passed", model="claude-sonnet-5-5")
    assert db.execute("SELECT model FROM jobs").fetchone()[0] == "claude-sonnet-5-5"
    metrics.finish_job(db, job, ended=T1, outcome="passed")  # None keeps it
    assert db.execute("SELECT model FROM jobs").fetchone()[0] == "claude-sonnet-5-5"
    metrics.set_job_model(db, job, "claude-sonnet-5-6")
    assert db.execute("SELECT model FROM jobs").fetchone()[0] == "claude-sonnet-5-6"


def test_a_run_says_what_it_does_and_until_when_it_waits(db, ids):
    metrics.update_run_activity(db, ids["run"], "waiting for Claude", waiting_until=T1)
    row = db.execute("SELECT activity, waiting_until FROM runs").fetchone()
    assert tuple(row) == ("waiting for Claude", T1)

    metrics.update_run_activity(db, ids["run"], "gates · f1-21")
    row = db.execute("SELECT activity, waiting_until FROM runs").fetchone()
    assert tuple(row) == ("gates · f1-21", None)  # the wait ended with it

    metrics.update_run_activity(db, ids["run"], None)
    row = db.execute("SELECT activity, waiting_until FROM runs").fetchone()
    assert tuple(row) == (None, None)


def test_a_run_on_the_reserve_says_so(db, ids):
    assert db.execute("SELECT reserve FROM runs").fetchone()[0] is None
    metrics.set_run_reserve(db, ids["run"])
    assert db.execute("SELECT reserve FROM runs").fetchone()[0] == 1


def test_an_ended_run_leaves_nothing_looking_alive(db, ids):
    """f2-03: after a Ctrl-C, run 20261002-055804 kept ended NULL and reserve 1."""
    metrics.update_run_activity(db, ids["run"], "waiting for Claude · f1-21 until 15:40", T1)
    metrics.set_run_reserve(db, ids["run"])
    job = _job(db, ids)
    metrics.end_run(db, ids["run"], T1, "interrupted")
    row = db.execute(
        "SELECT ended, heartbeat, verdict, activity, waiting_until, reserve FROM runs"
    ).fetchone()
    assert tuple(row) == (T1, T1, "interrupted", None, None, 0)
    outcome, ended = db.execute("SELECT outcome, ended FROM jobs WHERE id = ?", (job,)).fetchone()
    assert (outcome, ended) == ("interrupted", T1)


def test_ready_tickets_no_longer_in_tasks_are_removed(db, ids):
    project = ids["project"]
    metrics.upsert_ticket(db, project, "f1-01-metrics-db", state="ready")
    metrics.upsert_ticket(db, project, "f1-30-allowance-forecast", state="ready")
    metrics.upsert_ticket(db, project, "m4-06-me-wiring", state="done")
    other = metrics.upsert_project(db, "elsewhere")
    metrics.upsert_ticket(db, other, "x1-01-other", state="ready")

    assert metrics.remove_missing_tickets(db, project, {"f1-01-metrics-db"}) == 1
    states = dict(db.execute("SELECT ticket, state FROM tickets").fetchall())
    assert states == {
        "f1-01-metrics-db": "ready",
        "f1-30-allowance-forecast": "removed",
        "m4-06-me-wiring": "done",  # only the queue's rows: history stays
        "x1-01-other": "ready",  # another project's queue isn't ours
    }


def test_foreign_keys_are_enforced(db):
    with pytest.raises(sqlite3.IntegrityError):
        metrics.upsert_run(db, 999, "20260930-152311", command="run", started=T0)


def test_the_same_project_and_milestone_twice_is_one_row(db):
    first = metrics.upsert_project(db, "coucou", repo="/old")
    assert metrics.upsert_project(db, "coucou", repo="/new") == first
    assert [tuple(r) for r in db.execute("SELECT repo FROM projects")] == [("/new",)]

    m = metrics.upsert_milestone(db, first, "m4", title="Old", status="in progress")
    signoff = {"changed": "a", "lessons": ["b"]}
    again = metrics.upsert_milestone(db, first, "m4", status="done", signoff=signoff)
    assert again == m
    row = db.execute("SELECT title, status, signoff FROM milestones").fetchone()
    assert (row["title"], row["status"]) == ("Old", "done")  # an omitted field is kept
    assert json.loads(row["signoff"]) == signoff


def test_the_same_run_twice_is_one_row_with_the_later_values(db, ids):
    again = metrics.upsert_run(
        db, ids["project"], "20260930-152311", command="milestone f1", ended=T1, verdict="ok"
    )
    assert again == ids["run"]
    row = db.execute("SELECT started, ended, verdict FROM runs").fetchone()
    assert tuple(row) == (T0, T1, "ok")

    metrics.update_run_heartbeat(db, ids["run"], T1)
    assert db.execute("SELECT heartbeat FROM runs").fetchone()[0] == T1


def test_the_same_ticket_twice_is_one_row_with_the_later_values(db, ids):
    again = metrics.upsert_ticket(
        db,
        ids["project"],
        "f1-01-metrics-db",
        title="The metrics database",
        state="done",
        files=["runner/metrics.py"],
        depends_on=[],
    )
    assert again == ids["ticket"]
    assert _count(db, "tickets") == 1
    row = db.execute("SELECT milestone_id, title, state, files, depends_on FROM tickets").fetchone()
    assert (row["milestone_id"], row["title"], row["state"]) == (
        ids["milestone"],
        "The metrics database",
        "done",
    )
    assert json.loads(row["files"]) == ["runner/metrics.py"]
    assert json.loads(row["depends_on"]) == []


def test_a_ticket_keeps_difficulty_and_its_correction_apart(db, ids):
    metrics.upsert_ticket(db, ids["project"], "f1-01-metrics-db", difficulty=6)
    metrics.upsert_ticket(db, ids["project"], "f1-01-metrics-db", difficulty_corrected=8)
    row = db.execute("SELECT difficulty, difficulty_corrected FROM tickets").fetchone()
    assert tuple(row) == (6, 8)


def test_starting_the_same_job_twice_is_one_row_with_the_later_values(db, ids):
    job = _job(db, ids, agent="first")
    assert _job(db, ids, agent="second", started=T1) == job
    row = db.execute("SELECT agent, started, outcome FROM jobs").fetchone()
    assert tuple(row) == ("second", T1, "running")

    other_attempt = _job(db, ids, attempt=2)
    other_role = _job(db, ids, role="direction")
    assert len({job, other_attempt, other_role}) == 3


def test_a_milestone_wide_job_twice_is_one_row(db, ids):
    """No ticket: SQL's NULLs are all distinct, so the key must still match."""
    job = _job(db, ids, ticket_id=None, role="checkpoint", agent="claude-sonnet")
    assert _job(db, ids, ticket_id=None, role="checkpoint", agent="claude-sonnet") == job
    assert _count(db, "jobs") == 1


def test_finish_job_sets_the_end_the_outcome_and_the_rest(db, ids):
    job = _job(db, ids)
    gates = [
        {"name": "tests", "ok": True, "seconds": 12.5, "log": ".softfield/var/runs/x/tests.log"}
    ]
    metrics.finish_job(
        db,
        job,
        ended=T1,
        outcome="passed",
        tokens_in=1000,
        tokens_cached=800,
        tokens_out=200,
        requests=3,
        cost_usd=0.25,
        steps=42,
        peak_context=50_000,
        context_limit=180_000,
        edit_streak=4,
        refused_commands=1,
        gates=gates,
        note="ran the tests early",
        session_id="abc",
        log_path=".softfield/var/runs/x/opencode-1.log",
    )
    row = db.execute("SELECT * FROM jobs WHERE id = ?", (job,)).fetchone()
    assert (row["ended"], row["outcome"], row["started"]) == (T1, "passed", T0)
    assert (row["tokens_in"], row["tokens_cached"], row["tokens_out"]) == (1000, 800, 200)
    assert (row["requests"], row["cost_usd"], row["steps"]) == (3, 0.25, 42)
    assert (row["peak_context"], row["context_limit"], row["edit_streak"]) == (50_000, 180_000, 4)
    assert (row["refused_commands"], row["note"], row["session_id"]) == (
        1,
        "ran the tests early",
        "abc",
    )
    assert row["log_path"] == ".softfield/var/runs/x/opencode-1.log"
    assert json.loads(row["gates"]) == gates


def test_a_resumed_session_job_stores_its_own_cost(db, ids):
    """F177 D1: ``--resume`` reports the session's running total; the row keeps the job's part."""
    first = _job(db, ids, attempt=1)
    metrics.finish_job(db, first, ended=T1, outcome="passed", cost_usd=1.00, session_id="s1")
    second = _job(db, ids, attempt=2)
    metrics.finish_job(db, second, ended=T1, outcome="passed", cost_usd=1.26, session_id="s1")
    other = _job(db, ids, attempt=3)
    metrics.finish_job(db, other, ended=T1, outcome="passed", cost_usd=0.5, session_id="s2")
    nosession = _job(db, ids, attempt=4)
    metrics.finish_job(db, nosession, ended=T1, outcome="passed", cost_usd=0.7)

    def cost(job):
        return db.execute("SELECT cost_usd FROM jobs WHERE id = ?", (job,)).fetchone()[0]

    assert cost(first) == 1.00
    assert cost(second) == pytest.approx(0.26)
    assert cost(other) == 0.5
    assert cost(nosession) == 0.7
    # finishing the same job again does not subtract itself
    metrics.finish_job(db, second, ended=T1, outcome="passed", cost_usd=1.26, session_id="s1")
    assert cost(second) == pytest.approx(0.26)


def test_a_thread_is_starred_and_unstarred_and_the_projects_starred_threads_are_read(tmp_path):
    """F333 D1: ``planner_threads.starred`` holds when the owner starred it, NULL when not; an
    older database gains the column, its threads unstarred."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:19])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 19;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute(
        "INSERT INTO planner_threads (project_id, card, created) VALUES (1, 'f7', ?)", (T0,)
    )
    old.close()
    conn = metrics.open_db(path)
    other = metrics.upsert_project(conn, "other")
    f7 = metrics.planner_thread(conn, 1, "f7", T0)
    assert f7["starred"] is None and metrics.starred_threads(conn, 1) == frozenset()
    f9 = metrics.planner_thread(conn, 1, "f9", T0)
    elsewhere = metrics.planner_thread(conn, other, "f7", T0)
    metrics.set_thread_starred(conn, f7["id"], T1)
    metrics.set_thread_starred(conn, f9["id"], T1)
    metrics.set_thread_starred(conn, elsewhere["id"], T1)
    assert metrics.planner_thread(conn, 1, "f7", T0)["starred"] == T1
    assert metrics.starred_threads(conn, 1) == frozenset({"f7", "f9"})
    metrics.set_thread_starred(conn, f9["id"], None)
    assert metrics.starred_threads(conn, 1) == frozenset({"f7"})
    conn.close()


def test_a_job_keeps_why_it_was_picked_and_an_older_databases_jobs_have_none(tmp_path):
    """F298 D4: ``jobs.picked_why`` is JSON, NULL without a pick and for every job before it."""
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:20])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 20;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute("INSERT INTO runs (project_id, run_dir, started) VALUES (1, 'r', ?)", (T0,))
    old.execute(
        "INSERT INTO jobs (run_id, role, agent, attempt, started)"
        " VALUES (1, 'planner', 'claude', 1, ?)",
        (T0,),
    )
    old.close()

    conn = metrics.open_db(path)
    why = {"sentence": "The fast lane goes first", "reason": "place 1", "passed": []}
    for attempt, picked in ((2, why), (3, None)):
        metrics.start_job(
            conn, 1, ticket_id=None, milestone_id=None, role="planner", agent="claude",
            attempt=attempt, started=T1, picked_why=picked,
        )  # fmt: skip
    before, first, later = [r[0] for r in conn.execute("SELECT picked_why FROM jobs ORDER BY id")]
    assert before is None and later is None
    assert json.loads(first) == why
    conn.close()


def test_the_migration_turns_running_totals_into_each_jobs_own_cost(tmp_path):
    path = tmp_path / "factory-metrics.sqlite"
    old = sqlite3.connect(path, isolation_level=None)
    steps = "\n".join(metrics.MIGRATIONS[:18])
    old.executescript(f"BEGIN;\n{steps}\nPRAGMA user_version = 18;\nCOMMIT;")
    old.execute("INSERT INTO projects (name) VALUES ('coucou')")
    old.execute("INSERT INTO runs (project_id, run_dir, started) VALUES (1, 'r', ?)", (T0,))
    rows = [
        ("planner", 1, "2026-10-19T10:00:00+00:00", 0.92, "s"),
        ("planner", 2, "2026-10-19T11:00:00+00:00", 1.10, "s"),
        ("planner", 3, "2026-10-19T12:00:00+00:00", 1.18, "s"),
        ("planner", 4, "2026-10-19T13:00:00+00:00", 0.40, None),
        ("planner", 5, "2026-10-19T14:00:00+00:00", None, "s"),
    ]
    for role, attempt, started, cost, session in rows:
        old.execute(
            "INSERT INTO jobs (run_id, role, agent, attempt, started, outcome, cost_usd,"
            " session_id) VALUES (1, ?, 'claude', ?, ?, 'passed', ?, ?)",
            (role, attempt, started, cost, session),
        )
    old.close()

    conn = metrics.open_db(path)
    costs = [r[0] for r in conn.execute("SELECT cost_usd FROM jobs ORDER BY attempt")]
    assert costs[:3] == pytest.approx([0.92, 0.18, 0.08])
    assert costs[3:] == [0.40, None]
    conn.close()
    again = metrics.open_db(path)  # a second open does not subtract twice
    assert [r[0] for r in again.execute("SELECT cost_usd FROM jobs ORDER BY attempt")][
        :3
    ] == pytest.approx([0.92, 0.18, 0.08])
    again.close()


def test_update_running_job_changes_only_the_live_fields(db, ids):
    job = _job(db, ids, routing_reason="first attempt")
    before = dict(db.execute("SELECT * FROM jobs WHERE id = ?", (job,)).fetchone())
    metrics.update_running_job(db, job, tokens_in=500, tokens_out=50, steps=7)
    after = dict(db.execute("SELECT * FROM jobs WHERE id = ?", (job,)).fetchone())
    changed = {key for key in after if after[key] != before[key]}
    assert changed == {"tokens_in", "tokens_out", "steps"}
    assert after["outcome"] == "running"


def test_update_running_job_leaves_a_finished_job_alone(db, ids):
    job = _job(db, ids)
    metrics.finish_job(db, job, ended=T1, outcome="failed", tokens_in=900)
    metrics.update_running_job(db, job, tokens_in=500)
    assert tuple(db.execute("SELECT tokens_in, outcome FROM jobs").fetchone()) == (900, "failed")


def test_the_same_finding_twice_is_one_row_with_the_later_values(db, ids):
    job = _job(db, ids, ticket_id=None, role="review", agent="claude-opus")
    first = metrics.add_finding(
        db,
        ids["milestone"],
        "f1-F1",
        job_id=job,
        ticket_id=ids["ticket"],
        severity="should-fix",
        file="runner/metrics.py",
        line=12,
        summary="Old",
    )
    again = metrics.add_finding(db, ids["milestone"], "f1-F1", summary="New", verdict="confirmed")
    assert again == first
    row = db.execute("SELECT severity, line, summary, verdict FROM findings").fetchone()
    assert tuple(row) == ("should-fix", 12, "New", "confirmed")


def test_ratings_usage_and_owner_items_are_idempotent(db, ids):
    for _ in range(2):
        metrics.add_rating_change(
            db, "local-qwen3.6-35b-a3b", "coding", 1500, 1516, at=T1, ticket_id=ids["ticket"]
        )
        metrics.add_usage_event(db, "claude-opus", T0, "refusal", resets_at=T1)
        item = metrics.upsert_owner_item(
            db, ids["project"], "adr", ".softfield/adr/15-x.md", text="Accept?", created=T0
        )
    assert [_count(db, t) for t in ("rating_changes", "usage_events", "owner_items")] == [1, 1, 1]

    metrics.resolve_owner_item(db, item, T1)
    assert db.execute("SELECT resolved FROM owner_items").fetchone()[0] == T1


def test_two_windows_read_at_once_are_two_rows_and_reading_again_changes_nothing(db):
    """f1-44: one stream reads Claude's 5-hour and weekly windows at the same moment."""
    for _ in range(2):
        for window, value in (("five_hour", 0.07), ("seven_day", 0.79)):
            metrics.add_usage_event(
                db, "claude-opus", T0, "reading", window=window, value=value, resets_at=T1
            )
    rows = db.execute("SELECT window, value FROM usage_events ORDER BY id").fetchall()
    assert [tuple(r) for r in rows] == [("five_hour", 0.07), ("seven_day", 0.79)]


def test_an_open_owner_item_keeps_its_created_and_a_resolved_one_reopens(db, ids):
    item = metrics.upsert_owner_item(db, ids["project"], "blocked", "f1-02-x", created=T0)
    metrics.upsert_owner_item(db, ids["project"], "blocked", "f1-02-x", text="Why", created=T1)
    assert [dict(r) for r in metrics.open_owner_items(db, ids["project"])] == [
        {
            "id": item,
            "project_id": ids["project"],
            "kind": "blocked",
            "subject": "f1-02-x",
            "text": "Why",
            "command": None,
            "created": T0,
            "resolved": None,
        }
    ]
    metrics.resolve_owner_item(db, item, T1)
    assert metrics.open_owner_items(db, ids["project"]) == []
    metrics.upsert_owner_item(db, ids["project"], "blocked", "f1-02-x", created=T1)
    [row] = metrics.open_owner_items(db, ids["project"])
    assert (row["id"], row["created"], row["resolved"]) == (item, T1, None)


# --- F187 D5: the old local times become UTC, once -----------------------------------------


def _usage(db, at, resets_at=None, agent="claude"):
    db.execute(
        "INSERT INTO usage_events (agent, at, kind, resets_at) VALUES (?, ?, 'session', ?)",
        (agent, at, resets_at),
    )


def _owe_the_utc_step(db):
    db.execute("DELETE FROM once_steps WHERE name = ?", (metrics.UTC_STEP,))


def test_every_column_the_utc_step_converts_exists(db):
    for table, columns in metrics.UTC_COLUMNS.items():
        found = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        assert set(columns) <= found, table


def test_a_new_database_has_the_utc_step_done(db):
    assert not metrics.utc_step_owed(db)


def test_old_offsets_become_the_same_instant_in_utc_and_the_rest_stays(db, ids):
    _owe_the_utc_step(db)
    db.execute("INSERT INTO once_steps (name, at) VALUES ('older', '2026-01-02T03:04:05+01:00')")
    _usage(db, "2026-09-30T15:00:00+01:00", "2026-10-01T00:00:00+01:00")
    _usage(db, "2026-09-30T14:00:00+00:00", None, agent="local")
    db.execute("UPDATE projects SET paused = 'setting up'")
    db.execute("UPDATE runs SET ended = '2026-09-30'")  # a plain date
    assert metrics.utc_step_owed(db)
    changed = metrics.convert_old_times_to_utc(db, "2026-11-04T10:00:00+00:00")
    assert changed == 4  # runs.started, usage_events.at and resets_at (claude), the older step
    rows = db.execute("SELECT agent, at, resets_at FROM usage_events ORDER BY agent").fetchall()
    assert [tuple(r) for r in rows] == [
        ("claude", "2026-09-30T14:00:00+00:00", "2026-09-30T23:00:00+00:00"),
        ("local", "2026-09-30T14:00:00+00:00", None),
    ]
    assert db.execute("SELECT started FROM runs").fetchone()[0] == "2026-09-30T13:23:11+00:00"
    assert db.execute("SELECT ended FROM runs").fetchone()[0] == "2026-09-30"
    assert db.execute("SELECT paused FROM projects").fetchone()[0] == "setting up"
    older = db.execute("SELECT at FROM once_steps WHERE name = 'older'").fetchone()[0]
    assert older == "2026-01-02T02:04:05+00:00"
    assert not metrics.utc_step_owed(db)
    assert metrics.convert_old_times_to_utc(db, "2026-11-04T11:00:00+00:00") == 0


def test_a_collision_changes_nothing_and_leaves_the_step_owed(db, ids):
    _owe_the_utc_step(db)
    _usage(db, "2026-09-30T15:00:00+01:00")
    _usage(db, "2026-09-30T14:00:00+00:00")  # the same instant, so the same key once converted
    db.execute("UPDATE runs SET heartbeat = '2026-09-30T15:00:00+02:00'")
    with pytest.raises(sqlite3.IntegrityError):
        metrics.convert_old_times_to_utc(db, "2026-11-04T10:00:00+00:00")
    assert metrics.utc_step_owed(db)
    ats = [r[0] for r in db.execute("SELECT at FROM usage_events ORDER BY id")]
    assert ats == ["2026-09-30T15:00:00+01:00", "2026-09-30T14:00:00+00:00"]
    assert db.execute("SELECT heartbeat FROM runs").fetchone()[0] == "2026-09-30T15:00:00+02:00"
    assert db.execute("SELECT started FROM runs").fetchone()[0] == T0


def test_writes_are_committed_at_once(tmp_path):
    """A crash loses nothing (ADR 13 item 1): another connection sees each write."""
    path = tmp_path / "factory-metrics.sqlite"
    writer = metrics.open_db(path)
    metrics.upsert_project(writer, "coucou")
    reader = sqlite3.connect(path)
    assert reader.execute("SELECT name FROM projects").fetchall() == [("coucou",)]
    reader.close()
    writer.close()


def test_a_new_run_closes_what_a_stopped_run_left_running(db, ids):
    stale = _job(db, ids)
    metrics.update_run_heartbeat(db, ids["run"], T1)
    run = metrics.upsert_run(db, ids["project"], "20260930-170000", started=T1, heartbeat=T1)
    current = metrics.start_job(
        db,
        run,
        ticket_id=ids["ticket"],
        milestone_id=None,
        role="lead",
        agent="claude",
        attempt=1,
        started=T1,
    )
    assert metrics.close_abandoned(db, ids["project"], run) == 1
    jobs = db.execute("SELECT id, outcome, ended FROM jobs ORDER BY id").fetchall()
    assert [tuple(j) for j in jobs] == [(stale, "interrupted", T1), (current, "running", None)]
    old = db.execute("SELECT ended, verdict FROM runs WHERE id = ?", (ids["run"],)).fetchone()
    assert tuple(old) == (T1, "interrupted")
    assert metrics.close_abandoned(db, ids["project"], run) == 0


def test_a_new_run_leaves_a_live_run_alone(db, ids):
    """2026-10-04: a bench running beside `runner run` had its jobs marked interrupted when
    the runner started. A run whose heartbeat is fresh is still working."""
    bench = _job(db, ids)
    metrics.update_run_heartbeat(db, ids["run"], T1)
    run = metrics.upsert_run(db, ids["project"], "20260930-170000", started=T1, heartbeat=T1)
    fresh_after = datetime.fromisoformat(T1) - timedelta(minutes=2)
    assert metrics.close_abandoned(db, ids["project"], run, alive_after=fresh_after) == 0
    assert db.execute("SELECT outcome FROM jobs WHERE id = ?", (bench,)).fetchone()[0] == "running"
    stale_after = datetime.fromisoformat(T1) + timedelta(minutes=1)
    assert metrics.close_abandoned(db, ids["project"], run, alive_after=stale_after) == 1


def test_projects_come_in_the_owners_order_and_a_new_one_goes_last(tmp_path):
    """ADR 30 item 6: the runner and the Projects page read the projects in the owner's order."""
    conn = metrics.open_db(tmp_path / "m.sqlite")
    for name in ("coucou", "softfield", "ducks"):
        metrics.upsert_project(conn, name, repo=f"/r/{name}")
    assert [p.name for p in metrics.projects_in_order(conn)] == ["coucou", "ducks", "softfield"]
    assert metrics.set_project_order(conn, ["softfield", "coucou", "nope"]) == ["nope"]
    assert [(p.name, p.priority) for p in metrics.projects_in_order(conn)] == [
        ("softfield", 1),
        ("coucou", 2),
        ("ducks", 3),
    ]
    metrics.upsert_project(conn, "later", repo="/r/later")
    assert metrics.projects_in_order(conn)[-1].name == "later"


def test_an_order_that_leaves_out_a_project_being_set_up_keeps_it_first(tmp_path):
    """F275 D2: the Projects page's order was sent before the new project had a name."""
    conn = metrics.open_db(tmp_path / "m.sqlite")
    for name in ("coucou", "softfield", "ducks", "newer", "newest", "gone"):
        metrics.upsert_project(conn, name, repo=f"/r/{name}")
    metrics.set_project_order(conn, ["newest", "newer", "coucou", "softfield", "gone", "ducks"])
    for name in ("newest", "newer"):
        metrics.set_project_paused(conn, name, metrics.SETTING_UP)
    metrics.set_project_paused(conn, "gone", "2026-11-19T10:00:00+00:00")
    assert metrics.set_project_order(conn, ["ducks", "softfield"]) == []
    assert [(p.name, p.priority) for p in metrics.projects_in_order(conn)] == [
        ("newest", 1),
        ("newer", 2),
        ("ducks", 3),
        ("softfield", 4),
        ("coucou", 5),
        ("gone", 6),
    ]
    # one the order names goes where it says
    metrics.set_project_order(conn, ["coucou", "newer"])
    assert [p.name for p in metrics.projects_in_order(conn)][:3] == ["newest", "coucou", "newer"]


def _milestone_of(db, table: str, row_id: int) -> str:
    return str(
        db.execute(
            f"SELECT m.key FROM {table} x JOIN milestones m ON m.id = x.milestone_id"  # noqa: S608
            " WHERE x.id = ?",
            (row_id,),
        ).fetchone()[0]
    )


def test_an_empty_short_row_is_folded_into_its_card(db):
    """F171 D2: travel-companion's `f4` row held F4's tickets and findings beside its card's row,
    and the board drew F4 twice."""
    project = metrics.upsert_project(db, "travel-companion")
    card = metrics.upsert_milestone(
        db, project, "f4-after-my-message", title="After", state="ready"
    )
    stray = metrics.upsert_milestone(db, project, "f4")
    ticket = metrics.upsert_ticket(db, project, "f4-01-chips", milestone_id=stray)
    run = metrics.upsert_run(db, project, "20261022-1900", command="run", started=T0)
    job = metrics.start_job(
        db,
        run,
        ticket_id=ticket,
        milestone_id=stray,
        role="developer",
        agent="a",
        attempt=1,
        started=T0,
    )
    moved = metrics.add_finding(db, stray, "C1-1")
    metrics.add_finding(db, card, "C2-1")
    assert metrics.fold_short_milestones(db, project) == 1
    assert _milestone_of(db, "tickets", ticket) == "f4-after-my-message"
    assert _milestone_of(db, "jobs", job) == "f4-after-my-message"
    assert _milestone_of(db, "findings", moved) == "f4-after-my-message"
    keys = [r[0] for r in db.execute("SELECT key FROM milestones WHERE project_id = ?", (project,))]
    assert keys == ["f4-after-my-message"]


@pytest.mark.parametrize(
    ("own", "cards"),
    [
        ({"title": "F4 of its own"}, ["f4-after-my-message"]),
        ({"status": "done"}, ["f4-after-my-message"]),
        ({}, []),  # no card to fold into: F107's, merged away
        ({}, ["f4-after-my-message", "f4-again"]),  # two: which one is unknown
    ],
)
def test_a_short_row_of_its_own_or_with_no_one_card_stays(db, own, cards):
    project = metrics.upsert_project(db, "travel-companion")
    for key in cards:
        metrics.upsert_milestone(db, project, key, state="ready")
    stray = metrics.upsert_milestone(db, project, "f4", **own)
    ticket = metrics.upsert_ticket(db, project, "f4-01-chips", milestone_id=stray)
    assert metrics.fold_short_milestones(db, project) == 0
    assert _milestone_of(db, "tickets", ticket) == "f4"


def test_a_short_row_whose_finding_the_card_has_already_stays(db):
    project = metrics.upsert_project(db, "travel-companion")
    card = metrics.upsert_milestone(db, project, "f4-after-my-message", state="ready")
    stray = metrics.upsert_milestone(db, project, "f4")
    metrics.add_finding(db, stray, "C1-1")
    metrics.add_finding(db, card, "C1-1")
    assert metrics.fold_short_milestones(db, project) == 0
    assert db.execute("SELECT 1 FROM milestones WHERE id = ?", (stray,)).fetchone()
