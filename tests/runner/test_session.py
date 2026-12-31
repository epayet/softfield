"""What every runner job shares (`runner/session.py`), on a real temporary git repo with Claude
faked: the clock, a new model told once, the waits, and the jobs', tickets' and cards' rows."""

import sqlite3
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from runner import (
    backup,
    claude,
    claude_job,
    metrics,
    notify,
    review_job,
    runs,
    session,
    tools,
    waits,
)
from runner.agents import JobResult
from runner.claude import TransientError, UsageLimited
from runner.config import Backup, Config
from runner.gitops import Git
from runner.local_model import TokenTotals
from tests.runner.conftest import git, write_task
from tests.runner.test_loop import (
    _activity,
    _add_task,
    _config,
    _job,
    _limited_then,
    _rows,
)
from tests.runner.test_waits import REAL_FRESH_READING

REAL_PROGRAM_VERSION = session._program_version  # before `conftest` stands in for it

# --- a Claude agent's new model, told once (F407 D4) ---------------------------------------

OLD, NEW = "claude-sonnet-5-5", "claude-sonnet-5-6"


def _told_words(agent: str = "claude-opus") -> str:
    return f"{agent} now runs on {NEW} (was {OLD})"


@pytest.fixture
def phone(monkeypatch) -> list[tuple[str, str, str]]:
    sent: list[tuple[str, str, str]] = []
    monkeypatch.setattr(notify, "to_owner", lambda *a: sent.append(a))
    return sent


def _ran_before(repo: Path, agent: str, model: str) -> None:
    """A job ``agent`` finished on ``model`` earlier, in another project."""
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        project = metrics.upsert_project(conn, "elsewhere")
        run = metrics.upsert_run(conn, project, f"{agent}-{model}")
        job = metrics.start_job(
            conn, run, ticket_id=None, milestone_id=None, role="review", agent=agent,
            attempt=1, started="2026-12-01T10:00:00+00:00",
        )  # fmt: skip
        metrics.finish_job(conn, job, ended="2026-12-01T10:05:00+00:00", outcome="passed",
                           model=model)  # fmt: skip
    finally:
        conn.close()


def _answers(monkeypatch, *models: str) -> None:
    """Headless Claude answering on each of ``models`` in turn."""
    left = list(models)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        return JobResult(ok=True, text="{}", duration_s=1.0, model=left.pop(0))

    monkeypatch.setattr(claude, "run_claude", run_claude)


def _lead_job(s: session.Session) -> None:
    claude_job.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")


def _model_notes(s: session.Session) -> list[str]:
    return [n for n in s.report.notes if "now runs on" in n]


def test_a_lead_jobs_new_model_is_told_once(repo, monkeypatch, phone):
    _ran_before(repo, "claude-opus", OLD)
    _answers(monkeypatch, NEW, NEW)
    s = runs.open_session(_config(repo))
    _lead_job(s)
    _lead_job(s)
    assert _model_notes(s) == [_told_words()]
    assert phone == [(repo.name, _told_words(), "/")]
    runs._finish_run(s, "done")


def test_a_first_job_and_an_unknown_model_say_nothing(repo, monkeypatch, phone):
    _answers(monkeypatch, NEW, "")
    s = runs.open_session(_config(repo))
    _lead_job(s)
    _lead_job(s)
    assert _model_notes(s) == [] and phone == []
    runs._finish_run(s, "done")


def test_a_job_on_the_old_model_ending_after_the_new_one_was_told_says_nothing(repo, phone):
    _ran_before(repo, "claude-opus", OLD)
    s = runs.open_session(_config(repo))
    db = s.db
    assert db is not None

    def start(attempt: int) -> int:
        job = session.record_start(s, None, "m1", "review", "claude-opus", attempt=attempt)
        assert job is not None
        return job

    def finish(job: int, model: str) -> None:
        metrics.finish_job(db, job, ended="2026-12-23", outcome="passed", model=model)
        session.tell_new_model(s, job)

    slow, quick = start(1), start(2)
    finish(quick, NEW)
    finish(slow, OLD)
    finish(start(3), NEW)
    assert _model_notes(s) == [_told_words()] and len(phone) == 1
    runs._finish_run(s, "done")


def test_a_claude_attempts_new_model_is_told(repo, phone):
    _ran_before(repo, "claude-opus", OLD)
    s = runs.open_session(_config(repo))
    job = session.record_start(s, "m1-01-thing", "m1", "developer", "claude-opus")
    session._finish_attempt(
        s, job, JobResult(ok=True, text="", duration_s=1.0, model=NEW), "passed"
    )
    assert _model_notes(s) == [_told_words()] and len(phone) == 1
    runs._finish_run(s, "done")


def test_a_reviews_new_model_is_told(repo, monkeypatch, phone):
    _ran_before(repo, "claude-sonnet", OLD)
    _answers(monkeypatch, NEW)
    s = runs.open_session(_config(repo))
    agent = s.cfg.agents["claude-sonnet"]
    base = s.run_dir / "shadow"
    review_job._read_only_review(s, agent, _job(), "m1", base, "a shadow", "the shadow")
    assert _model_notes(s) == [_told_words("claude-sonnet")] and len(phone) == 1
    runs._finish_run(s, "done")


def test_a_probes_new_model_is_told(repo, monkeypatch, phone):
    _ran_before(repo, "claude-haiku", OLD)
    monkeypatch.setattr(waits, "fresh_reading", REAL_FRESH_READING)
    monkeypatch.setattr(waits, "lead_work_ready", lambda s: True)
    monkeypatch.setattr(
        waits, "probe", lambda *a: JobResult(ok=True, text="ok", duration_s=1.0, model=NEW)
    )
    s = runs.open_session(_config(repo))
    assert s.db is not None
    metrics.add_usage_event(
        s.db, "claude-haiku", "2026-12-01T10:00:00+00:00", "reading", window="five_hour"
    )
    waits.fresh_reading(s)
    assert _model_notes(s) == [_told_words("claude-haiku")] and len(phone) == 1
    runs._finish_run(s, "done")


def test_a_failure_telling_a_new_model_never_fails_the_job(repo, monkeypatch, phone):
    def locked(*args: object) -> None:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(metrics, "claim_new_model", locked)
    _answers(monkeypatch, NEW)
    s = runs.open_session(_config(repo))
    _lead_job(s)
    assert s.state.in_flight is None and s.report.claude_runs[-1].ok and phone == []
    assert any("database is locked" in n for n in s.report.notes)
    runs._finish_run(s, "done")


def test_the_clock_is_utc_whatever_the_zone(paris):
    assert session.now().utcoffset() == timedelta(0)
    assert session.now().isoformat().endswith("+00:00")


OLD_AT = "2026-09-30T15:00:00+01:00"
OLD_AS_UTC = "2026-09-30T14:00:00+00:00"


def _old_database(cfg: Config, *, collide: bool = False) -> None:
    """A metrics database that still owes the F187 step, with a time in +01:00."""
    conn = metrics.open_db(cfg.metrics_db)
    conn.execute("DELETE FROM once_steps WHERE name = ?", (metrics.UTC_STEP,))
    for at in (OLD_AT, *([OLD_AS_UTC] if collide else [])):
        conn.execute("INSERT INTO usage_events (agent, at, kind) VALUES ('claude', ?, 's')", (at,))
    conn.close()


def _usage_times(path: Path) -> list[str]:
    conn = sqlite3.connect(path)
    try:
        return [r[0] for r in conn.execute("SELECT at FROM usage_events ORDER BY id")]
    finally:
        conn.close()


def test_the_old_times_are_converted_after_a_copy_beside_the_database(repo, capsys):
    cfg = _config(repo)
    _old_database(cfg)
    s = runs.open_session(cfg, None)
    session.check_backup(s)
    [copy] = cfg.metrics_db.parent.glob("factory-metrics-*.sqlite")
    assert _usage_times(copy) == [OLD_AT]  # the owner's data, as it was
    assert _usage_times(cfg.metrics_db) == [OLD_AS_UTC]
    assert "converted 1 stored times to UTC (F187)" in capsys.readouterr().out
    session.check_backup(s)
    assert capsys.readouterr().out == ""
    assert len(list(cfg.metrics_db.parent.glob("factory-metrics-*.sqlite"))) == 1


def test_the_old_times_are_converted_once_the_backup_copy_is_written(repo, tmp_path, capsys):
    folder = tmp_path / "Dropbox"
    cfg = replace(_config(repo), backup=Backup(folder, 14, 24))
    _old_database(cfg)
    s = runs.open_session(cfg, None)
    s.backups = backup.Backups(cfg.metrics_db, Backup(folder, 14, 24))
    session.check_backup(s)
    [copy] = folder.glob("factory-metrics-*.sqlite")
    assert _usage_times(copy) == [OLD_AT]
    assert _usage_times(cfg.metrics_db) == [OLD_AS_UTC]
    assert not list(cfg.metrics_db.parent.glob("factory-metrics-*.sqlite"))
    capsys.readouterr()
    session.check_backup(s)  # no new copy is due, and nothing is owed
    assert capsys.readouterr().out == ""


def test_a_collision_changes_nothing_and_is_said_once(repo, capsys):
    cfg = _config(repo)
    _old_database(cfg, collide=True)
    s = runs.open_session(cfg, None)
    session.check_backup(s)
    session.check_backup(s)
    assert _usage_times(cfg.metrics_db) == [OLD_AT, OLD_AS_UTC]
    conn = metrics.open_db(cfg.metrics_db)
    assert metrics.utc_step_owed(conn)
    conn.close()
    out = capsys.readouterr().out
    assert out.count("Converting the stored times to UTC (F187)") == 1
    assert len([n for n in s.report.notes if "F187" in n]) == 1


def test_a_wait_until_a_stored_time_says_it_in_local_time(repo, paris, monkeypatch):
    s = runs.open_session(_config(repo), None)
    seen: list[str] = []
    monkeypatch.setattr(
        session, "set_activity", lambda s, activity, until=None: seen.append(activity)
    )
    session.wait_for_claude(s, 0, datetime(2026, 10, 29, 8, 0, tzinfo=UTC), None, limit=False)
    assert "until 09:00" in seen[0]
    runs.close_session(s)


def test_a_live_update_changes_tokens_steps_and_heartbeat_only(repo, monkeypatch):
    s = runs.open_session(_config(repo))
    job = session.record_start(s, "m1-01-thing", "m1", "developer", "local-m", log_path="x.jsonl")
    [job_before], [run_before] = _rows(repo, "jobs"), _rows(repo, "runs")
    monkeypatch.setattr(session, "now", lambda: datetime(2030, 1, 1, tzinfo=UTC))
    session.live_update(s, job, TokenTotals(500, 20, 5, 3, peak=400))
    [job_after], [run_after] = _rows(repo, "jobs"), _rows(repo, "runs")
    assert {k for k in job_before if job_before[k] != job_after[k]} == {
        "tokens_in",
        "tokens_out",
        "steps",
    }
    assert (job_after["tokens_in"], job_after["tokens_out"], job_after["steps"]) == (500, 25, 3)
    assert {k for k in run_before if run_before[k] != run_after[k]} == {"heartbeat"}
    assert run_after["heartbeat"] == "2030-01-01T00:00:00+00:00"


def test_a_pause_for_a_limit_or_a_passing_error_shows_on_the_run_until_it_ends(repo, monkeypatch):
    resets = session.now() + timedelta(hours=1)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    blip = TransientError("Connection error.", session_id="s1")
    _limited_then(monkeypatch, UsageLimited(resets, session_id="s1"), blip, done)
    seen: list[tuple[object, object]] = []
    monkeypatch.setattr("time.sleep", lambda seconds: seen.append(_activity(repo)))
    s = runs.open_session(_config(repo))
    before = _activity(repo)
    claude_job.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    assert before == ("picking the next ticket", None)
    until = [datetime.fromisoformat(str(at)) for _, at in seen]
    assert until[0] > resets and until[1] > session.now()
    assert [activity for activity, _ in seen] == [
        f"waiting for Claude · m1-01-lead until {at:%H:%M}" for at in until
    ]
    assert _activity(repo) == before  # what the run did before the wait


def test_a_wait_for_a_limit_is_kept_but_not_a_pause_for_a_passing_error(repo, monkeypatch):
    """f3-04: ``waiting_until`` is cleared when the wait ends, so the minutes the line lost
    to Claude's limit are kept as a ``wait`` usage event, from its start to when it resumes."""
    resets = session.now() + timedelta(hours=1)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    blip = TransientError("Connection error.", session_id="s1")
    _limited_then(monkeypatch, UsageLimited(resets, session_id="s1"), blip, done)
    seen: list[tuple[object, object]] = []
    monkeypatch.setattr("time.sleep", lambda seconds: seen.append(_activity(repo)))
    s = runs.open_session(_config(repo))
    claude_job.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    waits = [e for e in _rows(repo, "usage_events") if e["kind"] == "wait"]
    assert [(e["agent"], e["resets_at"]) for e in waits] == [("runner", seen[0][1])]
    assert str(waits[0]["at"]) < str(seen[0][1])


def test_a_job_starting_keeps_the_runs_activity_for_after_it(repo):
    """The page shows the job while it runs; when it ends, the run still says what it does."""
    s = runs.open_session(_config(repo))
    session.set_activity(s, "m1-01-thing")
    session.record_start(s, "m1-01-thing", "m1", "developer", "local-m")
    assert _activity(repo) == ("m1-01-thing", None)


def test_a_ticket_deleted_from_tasks_leaves_the_queue(repo):
    """f1-30-allowance-forecast, deleted by ADR 15, kept a `ready` row."""
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name)
    metrics.upsert_ticket(conn, project, "m1-09-gone", state="ready")
    conn.close()
    _add_task(repo, "m1-01-thing")
    runs.open_session(_config(repo))
    states = {row["ticket"]: row["state"] for row in _rows(repo, "tickets")}
    assert states == {"m1-09-gone": "removed", "m1-01-thing": "ready"}


def test_a_deleted_tickets_row_leaves_whatever_its_state_but_done(repo):
    """f4-21's `blocked` row, its file deleted, kept "1 blocked now" on the Overview (f6-17);
    a done ticket's row is history and stays."""
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name)
    for ticket, state in (("m1-07-stuck", "blocked"), ("m1-08-aside", "later")):
        metrics.upsert_ticket(conn, project, ticket, state=state)
    metrics.upsert_ticket(conn, project, "m1-06-shipped", state="done")
    conn.close()
    _add_task(repo, "m1-01-thing")
    runs.open_session(_config(repo))
    states = {row["ticket"]: row["state"] for row in _rows(repo, "tickets")}
    assert states == {
        "m1-07-stuck": "removed",
        "m1-08-aside": "removed",
        "m1-06-shipped": "done",
        "m1-01-thing": "ready",
    }


def test_a_ticket_naming_its_milestone_short_sits_on_its_cards_row(repo):
    """F2's ticket said `milestone: f2`: its row was a second F2 card, waiting for a review
    that was done, while the card with the review's sheet showed no tickets (2026-10-22)."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "f2-a-readme.md").write_text("# Milestone F2: a readme\n\n> **State:** ready\n")
    path = write_task(repo / ".softfield" / "tasks" / "ready", "f2-01-readme")
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: f2\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a card and its ticket")
    runs.open_session(_config(repo))
    keys = {row["id"]: row["key"] for row in _rows(repo, "milestones")}
    tickets = {row["ticket"]: keys[row["milestone_id"]] for row in _rows(repo, "tickets")}
    assert tickets == {"f2-01-readme": "f2-a-readme"}
    assert "f2" not in keys.values()


def test_a_card_whose_doc_is_gone_leaves_the_board(repo):
    """A card merged away or `git rm`ed stayed a seed on the desk (f6-17): its row is
    `removed`. A milestone row that was never a card (no state) is left as it is."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "f10-one-queue.md").write_text("# Milestone F10: one queue\n\n> **State:** idea\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a card")
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name)
    metrics.upsert_milestone(conn, project, "f12-queue-once", title="queue once", state="idea")
    metrics.upsert_milestone(conn, project, "f10", state="idea")  # the doc names it in full
    metrics.upsert_milestone(conn, project, "m1", status="done")
    conn.close()
    runs.open_session(_config(repo))
    states = {row["key"]: row["state"] for row in _rows(repo, "milestones")}
    assert states == {
        "f12-queue-once": "removed",
        "f10": "idea",
        "m1": None,
        "f10-one-queue": "idea",
    }


def _code_commit(repo: Path) -> str:
    """One commit that adds three code lines and takes two, with a test beside it."""
    (repo / "coucou" / "thing.py").write_text("a = 1\nb = 2\nc = 3\n")
    (repo / "tests" / "unit" / "test_more.py").write_text("x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "code")
    return git(repo, "rev-parse", "HEAD").strip()


def _code_lines(repo: Path) -> dict[object, tuple[object, object]]:
    return {t["ticket"]: (t["code_added"], t["code_removed"]) for t in _rows(repo, "tickets")}


def _count_git(monkeypatch) -> list[str]:
    asked: list[str] = []
    real = Git.commit_code_lines

    def counted(self, sha):
        asked.append(sha)
        return real(self, sha)

    monkeypatch.setattr(Git, "commit_code_lines", counted)
    return asked


def test_a_merge_keeps_the_commits_code_lines_on_the_tickets_row(repo):
    sha = _code_commit(repo)
    s = runs.open_session(_config(repo))
    path = write_task(repo / ".softfield" / "tasks" / "done", "m1-01-thing")
    session.record_ticket(s, path)
    assert _code_lines(repo) == {"m1-01-thing": (None, None)}
    session.record_ticket(s, path, merged_by="claude-opus", commit=sha)
    assert _code_lines(repo) == {"m1-01-thing": (3, 2)}
    session.record_ticket(s, path)  # a later sync has no commit: the counts stay
    assert _code_lines(repo) == {"m1-01-thing": (3, 2)}


def test_a_runs_start_counts_an_older_merges_code_lines_once(repo, monkeypatch):
    """F296 D1: the row is enough, its file may be gone; another project's commits are not this
    repo's to count."""
    sha = _code_commit(repo)
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name)
    metrics.upsert_ticket(conn, project, "m1-01-old", state="done", commit=sha)
    metrics.upsert_ticket(conn, project, "m1-02-lost", state="done", commit="c" * 40)
    metrics.upsert_ticket(conn, project, "m1-03-never", state="done")
    other = metrics.upsert_project(conn, "elsewhere")
    metrics.upsert_ticket(conn, other, "m1-04-theirs", state="done", commit=sha)
    conn.close()
    asked = _count_git(monkeypatch)
    runs.open_session(_config(repo))
    assert _code_lines(repo) == {
        "m1-01-old": (3, 2),
        "m1-02-lost": (0, 0),
        "m1-03-never": (None, None),
        "m1-04-theirs": (None, None),
    }
    assert sorted(asked) == sorted([sha, "c" * 40])
    asked.clear()
    runs.open_session(_config(repo))
    assert asked == []


def test_a_merges_longest_code_file_is_counted_at_the_merge_and_for_older_ones(repo):
    """Its lines as the commit left it: a longer test, doc or file it didn't touch isn't it."""
    (repo / "coucou" / "untouched.py").write_text("x = 1\n" * 50)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "before")
    (repo / "coucou" / "thing.py").write_text("a = 1\n" * 7)
    (repo / "coucou" / "short.py").write_text("b = 1\n")
    (repo / "tests" / "unit" / "test_more.py").write_text("x = 1\n" * 30)
    (repo / "NOTES.md").write_text("n\n" * 40)
    (repo / "coucou" / "picture.png").write_bytes(b"\xde\x00\n" * 60)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "code")
    sha = git(repo, "rev-parse", "HEAD").strip()
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name)
    metrics.upsert_ticket(conn, project, "m1-01-old", state="done", commit=sha)
    metrics.upsert_ticket(conn, project, "m1-02-lost", state="done", commit="c" * 40)
    conn.close()
    s = runs.open_session(_config(repo))
    path = write_task(repo / ".softfield" / "tasks" / "done", "m1-03-now")
    session.record_ticket(s, path, merged_by="claude-opus", commit=sha)
    assert {t["ticket"]: t["largest_file"] for t in _rows(repo, "tickets")} == {
        "m1-01-old": 7,
        "m1-02-lost": 0,
        "m1-03-now": 7,
    }


def test_counting_code_lines_that_fails_never_stops_the_run(repo, monkeypatch):
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name)
    metrics.upsert_ticket(conn, project, "m1-01-old", state="done", commit="c" * 40)
    conn.close()

    def broken(self, sha):
        raise OSError("no git")

    monkeypatch.setattr(Git, "commit_code_lines", broken)
    s = runs.open_session(_config(repo))
    assert _code_lines(repo) == {"m1-01-old": (None, None)}
    assert any("code lines" in note for note in s.report.notes)


def test_a_ticket_set_aside_is_recorded_as_later(repo):
    """ADR 17 item 3; a later ticket that was ready before leaves the queue too."""
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name)
    metrics.upsert_ticket(conn, project, "m1-02-aside", state="ready")
    conn.close()
    write_task(repo / ".softfield" / "tasks" / "later", "m1-02-aside")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "aside")
    runs.open_session(_config(repo))
    states = {row["ticket"]: row["state"] for row in _rows(repo, "tickets")}
    assert states == {"m1-02-aside": "later"}


# --- the version of the program a job ran in (ADR 71 item 8) ---------------------------------


def test_a_job_keeps_its_programs_version(repo, monkeypatch):
    monkeypatch.setattr(session, "_program_version", REAL_PROGRAM_VERSION)
    monkeypatch.setattr(tools, "version", {"opencode": "1.19.6", "claude": "2.1.355"}.get)
    s = runs.open_session(_config(repo))
    local = next(a.id for a in s.cfg.agents.values() if a.harness == "opencode")
    session.record_start(s, None, "m1", "review", "claude-opus")
    session.record_start(s, None, "m1", "developer", local)
    assert [j["program_version"] for j in _rows(repo, "jobs")] == ["2.1.355", "1.19.6"]
