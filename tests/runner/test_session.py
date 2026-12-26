"""What every runner job shares (`runner/session.py`), on a real temporary git repo with Claude
faked: the clock, the session and its recovery, the heartbeat, the job rows and ``call_claude``."""

import sqlite3
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from runner import (
    backup,
    claude,
    dispatch,
    metrics,
    notify,
    procs,
    requests,
    review_job,
    session,
    setup,
    waits,
)
from runner.agents import JobResult, JobSpec, Reading
from runner.claude import LoginExpired, Progress, TransientError, UsageLimited
from runner.config import Backup, Config
from runner.gitops import Git, GitError
from runner.local_model import TokenTotals
from runner.state import State, save_state
from tests.runner.conftest import git, write_task
from tests.runner.test_loop import (
    OWNER_MD,
    REAL_FRESH_READING,
    ROLE_SECTIONS,
    ROLES,
    _activity,
    _add_task,
    _config,
    _headings,
    _job,
    _lead_docs,
    _limited_then,
    _rows,
    _state,
    _switch_on,
)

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
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")


def _model_notes(s: session.Session) -> list[str]:
    return [n for n in s.report.notes if "now runs on" in n]


def test_a_lead_jobs_new_model_is_told_once(repo, monkeypatch, phone):
    _ran_before(repo, "claude-opus", OLD)
    _answers(monkeypatch, NEW, NEW)
    s = session.open_session(_config(repo))
    _lead_job(s)
    _lead_job(s)
    assert _model_notes(s) == [_told_words()]
    assert phone == [(repo.name, _told_words(), "/")]
    session._finish_run(s, "done")


def test_a_first_job_and_an_unknown_model_say_nothing(repo, monkeypatch, phone):
    _answers(monkeypatch, NEW, "")
    s = session.open_session(_config(repo))
    _lead_job(s)
    _lead_job(s)
    assert _model_notes(s) == [] and phone == []
    session._finish_run(s, "done")


def test_a_job_on_the_old_model_ending_after_the_new_one_was_told_says_nothing(repo, phone):
    _ran_before(repo, "claude-opus", OLD)
    s = session.open_session(_config(repo))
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
    session._finish_run(s, "done")


def test_a_claude_attempts_new_model_is_told(repo, phone):
    _ran_before(repo, "claude-opus", OLD)
    s = session.open_session(_config(repo))
    job = session.record_start(s, "m1-01-thing", "m1", "developer", "claude-opus")
    session._finish_attempt(
        s, job, JobResult(ok=True, text="", duration_s=1.0, model=NEW), "passed"
    )
    assert _model_notes(s) == [_told_words()] and len(phone) == 1
    session._finish_run(s, "done")


def test_a_reviews_new_model_is_told(repo, monkeypatch, phone):
    _ran_before(repo, "claude-sonnet", OLD)
    _answers(monkeypatch, NEW)
    s = session.open_session(_config(repo))
    agent = s.cfg.agents["claude-sonnet"]
    base = s.run_dir / "shadow"
    review_job._read_only_review(s, agent, _job(), "m1", base, "a shadow", "the shadow")
    assert _model_notes(s) == [_told_words("claude-sonnet")] and len(phone) == 1
    session._finish_run(s, "done")


def test_a_probes_new_model_is_told(repo, monkeypatch, phone):
    _ran_before(repo, "claude-haiku", OLD)
    monkeypatch.setattr(waits, "fresh_reading", REAL_FRESH_READING)
    monkeypatch.setattr(waits, "lead_work_ready", lambda s: True)
    monkeypatch.setattr(
        waits, "probe", lambda *a: JobResult(ok=True, text="ok", duration_s=1.0, model=NEW)
    )
    s = session.open_session(_config(repo))
    assert s.db is not None
    metrics.add_usage_event(
        s.db, "claude-haiku", "2026-12-01T10:00:00+00:00", "reading", window="five_hour"
    )
    waits.fresh_reading(s)
    assert _model_notes(s) == [_told_words("claude-haiku")] and len(phone) == 1
    session._finish_run(s, "done")


def test_a_failure_telling_a_new_model_never_fails_the_job(repo, monkeypatch, phone):
    def locked(*args: object) -> None:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(metrics, "claim_new_model", locked)
    _answers(monkeypatch, NEW)
    s = session.open_session(_config(repo))
    _lead_job(s)
    assert s.state.in_flight is None and s.report.claude_runs[-1].ok and phone == []
    assert any("database is locked" in n for n in s.report.notes)
    session._finish_run(s, "done")


def test_the_clock_is_utc_whatever_the_zone(paris):
    assert session.now().utcoffset() == timedelta(0)
    assert session.now().isoformat().endswith("+00:00")


def test_a_run_stores_utc_and_its_folder_is_named_in_local_time(repo, paris):
    s = session.open_session(_config(repo), "run")
    assert s.db is not None
    started = s.db.execute("SELECT started FROM runs").fetchone()["started"]
    assert started.endswith("+00:00")
    assert s.run_dir.name == f"{s.report.started.astimezone():%Y%m%d-%H%M%S}"
    assert s.run_dir.name != f"{s.report.started:%Y%m%d-%H%M%S}"
    session.wait_for_claude(s, 0, session.now(), "x")
    at, resets = s.db.execute("SELECT at, resets_at FROM usage_events").fetchone()
    assert at.endswith("+00:00") and resets.endswith("+00:00")
    session.close_session(s)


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
    s = session.open_session(cfg, None)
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
    s = session.open_session(cfg, None)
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
    s = session.open_session(cfg, None)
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
    s = session.open_session(_config(repo), None)
    seen: list[str] = []
    monkeypatch.setattr(
        session, "set_activity", lambda s, activity, until=None: seen.append(activity)
    )
    session.wait_for_claude(s, 0, datetime(2026, 10, 29, 8, 0, tzinfo=UTC), None, limit=False)
    assert "until 09:00" in seen[0]
    session.close_session(s)


def test_a_job_cut_off_by_a_usage_limit_resumes_its_session(repo, monkeypatch):
    """f1: a lead ticket stopped mid-way by a limit carries on where it was, after the reset."""
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4, session_id="s1")
    calls = _limited_then(monkeypatch, UsageLimited(None, session_id="s1"), done)
    s = session.open_session(_config(repo))
    assert session.call_claude(s, _job(), "m1", "m1-01-lead") is done
    assert calls[0] == ("Do the ticket.", None)
    assert calls[1][1] == "s1" and "usage limit" in calls[1][0]
    assert any("usage limit" in note for note in s.report.notes)


def test_a_session_that_cant_resume_starts_afresh_told_about_its_partial_work(repo, monkeypatch):
    lost = JobResult(ok=False, text="No conversation found", duration_s=1.0, num_turns=0)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    calls = _limited_then(monkeypatch, UsageLimited(None, session_id="s1"), lost, done)
    s = session.open_session(_config(repo))
    assert session.call_claude(s, _job(), "m1", "m1-01-lead") is done
    prompt, resume = calls[2]
    assert resume is None
    assert prompt.startswith("Do the ticket.") and "git diff" in prompt


@pytest.mark.parametrize("role", sorted(ROLE_SECTIONS))
def test_a_lead_job_starts_with_owner_md_and_exactly_its_roles_sections(repo, monkeypatch, role):
    """f21 D2: pasted in, first, the same text for every job of the role."""
    _lead_docs(repo, monkeypatch)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    calls = _limited_then(monkeypatch, done, done)
    s = session.open_session(_config(repo))
    session.call_claude(s, JobSpec(role, "Do the job.", timeout=1), "m1", "m1-first")
    session.call_claude(s, JobSpec(role, "Do the other job.", timeout=1), "m1", "m1-second")
    [(first, _), (second, _)] = calls
    assert first.startswith(OWNER_MD)
    assert _headings(first) == ROLE_SECTIONS[role]
    for heading in ROLE_SECTIONS[role]:
        assert f"## {heading}\nWhat {heading} says.\n" in first
    assert "The model." not in first and first.endswith("\n\nDo the job.")
    # the same start, so jobs close together share the prompt cache
    assert second.removesuffix("Do the other job.") == first.removesuffix("Do the job.")
    assert not [note for note in s.report.notes if "went without" in note]


def test_a_job_that_is_not_the_leads_gets_no_sections(repo, monkeypatch):
    _lead_docs(repo, monkeypatch)
    calls = _limited_then(monkeypatch, JobResult(ok=True, text="", duration_s=1.0))
    s = session.open_session(_config(repo))
    session.call_claude(s, JobSpec("narrative", "Tell it.", timeout=1), "m1", "narrative")
    assert calls[0][0] == "Tell it."


def test_a_resumed_session_keeps_its_system_prompt_and_one_that_cant_resume_starts_again(
    repo, monkeypatch
):
    """ADR 41 item 2: a system prompt isn't in the session's history, so each run sends it, the
    same text. Lost, the session starts again as a new one would."""
    _lead_docs(repo, monkeypatch)
    lost = JobResult(ok=False, text="No conversation found", duration_s=1.0, num_turns=0)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    calls = _limited_then(monkeypatch, done, lost, done)
    s = session.open_session(_config(repo))
    job = JobSpec("planner", "The owner's message.", timeout=1, resume="s1")
    session.call_claude(s, job, "m1", "f7:1")
    session.call_claude(s, job, "m1", "f7:2")
    assert calls[0][1] == calls[1][1] == "s1"
    assert calls[0][0] == calls[1][0] and calls[0][0].endswith("The owner's message.")
    assert calls[0][0].startswith(OWNER_MD)
    prompt, resume = calls[2]
    assert resume is None and prompt.startswith(OWNER_MD)
    assert _headings(prompt) == ROLE_SECTIONS["planner"]


def test_a_heading_missing_from_lead_md_is_a_report_note_and_the_job_runs(repo, monkeypatch):
    _lead_docs(repo, monkeypatch, without="Tickets")
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    calls = _limited_then(monkeypatch, done, done)
    s = session.open_session(_config(repo))
    assert session.call_claude(s, _job(), "m1", "m1-01-lead") is done
    assert session.call_claude(s, _job(), "m1", "m1-02-lead") is done
    prompt, _ = calls[0]
    assert prompt.startswith(OWNER_MD) and _headings(prompt) == ["Your own work"]
    assert prompt.endswith("Do the ticket.")
    notes = [note for note in s.report.notes if "went without" in note]
    assert len(notes) == 1  # said once, however many jobs
    assert "lead-ticket" in notes[0] and "Tickets" in notes[0]


def test_an_unrecognised_limit_is_retried_a_few_times_then_fails(repo, monkeypatch):
    unsure = UsageLimited(None, certain=False)
    calls = _limited_then(monkeypatch, unsure, unsure, unsure, unsure)
    s = session.open_session(_config(repo))
    result = session.call_claude(s, _job(), "m1", "m1-01-lead")
    assert not result.ok
    assert len(calls) == 1 + session.UNSURE_LIMIT_RETRIES


def _sleeps(monkeypatch) -> list[float]:
    slept: list[float] = []
    monkeypatch.setattr("time.sleep", slept.append)
    return slept


def test_a_known_limit_without_a_time_retries_every_backoff_min_without_giving_up(
    repo, monkeypatch
):
    """f1: the wait was exponential (15 min, 30, 60 … 5 h), overshooting a 5 h window by hours.
    A refused call costs nothing, so retry at the minimum every time."""
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4, session_id="s1")
    limited = UsageLimited(None, session_id="s1")
    calls = _limited_then(monkeypatch, limited, limited, limited, limited, limited, done)
    slept = _sleeps(monkeypatch)
    s = session.open_session(_config(repo))
    assert session.call_claude(s, _job(), "m1", "m1-01-lead") is done
    assert len(calls) == 6
    assert slept == [s.cfg.backoff_min] * 5


def test_a_dropped_connection_resumes_after_short_waits(repo, monkeypatch):
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4, session_id="s1")
    blip = TransientError("Connection error.", session_id="s1")
    calls = _limited_then(monkeypatch, blip, blip, done)
    slept = _sleeps(monkeypatch)
    s = session.open_session(_config(repo))
    assert session.call_claude(s, _job(), "m1", "m1-01-review") is done
    assert [resume for _, resume in calls] == [None, "s1", "s1"]
    assert slept == list(session.TRANSIENT_WAITS[:2])


def test_a_connection_that_stays_down_fails_the_job(repo, monkeypatch):
    blip = TransientError("Connection error.")
    calls = _limited_then(monkeypatch, *[blip] * (len(session.TRANSIENT_WAITS) + 1))
    _sleeps(monkeypatch)
    s = session.open_session(_config(repo))
    assert not session.call_claude(s, _job(), "m1", "m1-01-review").ok
    assert len(calls) == len(session.TRANSIENT_WAITS) + 1
    assert any("Connection error." in note for note in s.report.notes)


def test_a_live_update_changes_tokens_steps_and_heartbeat_only(repo, monkeypatch):
    s = session.open_session(_config(repo))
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


def test_every_claude_job_writes_a_row_and_keeps_its_own_log(repo, monkeypatch):
    logs: list[Path] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        log_path.write_text(job.kind)
        logs.append(log_path)
        usage = {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 100}
        return JobResult(ok=True, text="", duration_s=1.0, usage=usage, cost_usd=0.75)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    s = session.open_session(_config(repo))
    kinds: list[tuple[str, str | None]] = [
        ("direction", "m1-01-thing"),
        ("escalation", "m1-01-thing"),
        ("escalation", "m1-01-thing"),
        ("checkpoint", None),
        ("lead-ticket", "m1-02-lead"),
        ("review", None),
        ("narrative", None),
    ]
    for kind, ticket in kinds:
        session.call_claude(
            s, JobSpec(kind, "Do it.", timeout=1), "m1", ticket or kind, ticket=ticket
        )
    jobs = _rows(repo, "jobs")
    assert [j["role"] for j in jobs] == [kind for kind, _ in kinds]
    assert [j["agent"] for j in jobs] == ["claude-opus"] * 3 + ["claude-sonnet"] + [
        "claude-opus"
    ] * 3
    for j in jobs:
        assert (j["outcome"], j["cost_usd"]) == ("passed", 0.75)
        assert (j["tokens_in"], j["tokens_out"], j["tokens_cached"]) == (10, 5, 100)
        assert j["started"] and j["ended"]
    escalations = [j for j in jobs if j["role"] == "escalation"]
    assert [j["attempt"] for j in escalations] == [1, 2]
    assert escalations[0]["log_path"] != escalations[1]["log_path"]
    assert len(set(logs)) == len(logs)
    assert [p.read_text() for p in logs] == [kind for kind, _ in kinds]


def test_a_job_runs_and_records_the_agent_its_role_resolves_to(repo, monkeypatch):
    """ADR 14 item 3: `[roles]` decides who does a job, and its row says who did."""
    models: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        models.append(job.model)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    roles = {**ROLES, "review": ("claude-sonnet",), "checkpoint": ("claude-opus",)}
    s = session.open_session(replace(_config(repo), roles=roles))
    for role in ("review", "checkpoint"):
        session.call_claude(s, JobSpec(role, "Do it.", timeout=1), "m1", role)
    assert [j["agent"] for j in _rows(repo, "jobs")] == ["claude-sonnet", "claude-opus"]
    assert models == ["sonnet", "opus"]


def test_a_usage_limit_pause_is_a_refusal_event(repo, monkeypatch):
    resets = session.now() + timedelta(hours=1)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    _limited_then(monkeypatch, UsageLimited(resets, session_id="s1"), done)
    s = session.open_session(_config(repo))
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    [event, wait] = _rows(repo, "usage_events")  # and the runner's wait for it (f3-04)
    assert (event["agent"], event["kind"]) == ("claude-opus", "refusal")
    assert event["resets_at"] == resets.isoformat()
    assert (wait["agent"], wait["kind"]) == ("runner", "wait")


def _readings(five_hour: float, seven_day: float) -> tuple[Reading, ...]:
    resets = datetime(2026, 10, 5, 16, 0, tzinfo=UTC)
    return (Reading("five_hour", five_hour, resets), Reading("seven_day", seven_day, resets))


def test_a_jobs_readings_are_usage_events_and_the_same_readings_twice_change_nothing(
    repo, monkeypatch
):
    """f1-44: Claude's allowance, as each job's stream reports it (ADR 15 item 3)."""
    at = datetime(2026, 10, 1, 12, 0, tzinfo=UTC)
    monkeypatch.setattr(session, "now", lambda: at)
    done = JobResult(ok=True, text="", duration_s=1.0, readings=_readings(0.07, 0.79))
    _limited_then(monkeypatch, done, done)
    s = session.open_session(_config(repo))
    for _ in range(2):
        session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    events = _rows(repo, "usage_events")
    assert [(e["agent"], e["kind"], e["window"], e["value"]) for e in events] == [
        ("claude-opus", "reading", "five_hour", 0.07),
        ("claude-opus", "reading", "seven_day", 0.79),
    ]
    assert {e["at"] for e in events} == {at.isoformat()}
    assert {e["resets_at"] for e in events} == {"2026-10-05T16:00:00+00:00"}


def test_a_refusal_names_its_window_and_keeps_the_readings_before_it(repo, monkeypatch):
    resets = session.now() + timedelta(hours=1)
    limit = UsageLimited(resets, "s1", window="five_hour", readings=_readings(1.0, 0.5))
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    _limited_then(monkeypatch, limit, done)
    s = session.open_session(_config(repo))
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    events = {(e["kind"], e["window"]): e for e in _rows(repo, "usage_events")}
    assert set(events) == {
        ("refusal", "five_hour"),
        ("reading", "five_hour"),
        ("reading", "seven_day"),
        ("wait", None),  # the runner's wait for the reset (f3-04)
    }
    assert events["refusal", "five_hour"]["resets_at"] == resets.isoformat()
    assert events["reading", "five_hour"]["value"] == 1.0


def test_a_claude_job_past_10_minutes_prints_progress(repo, monkeypatch, capsys):
    ticks = iter(range(0, 10**6, 400))  # every read of the clock is 400 s later
    monkeypatch.setattr(session, "clock", lambda: next(ticks))
    monkeypatch.setattr(session, "POLL_S", 0.01)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        time.sleep(0.2)
        return JobResult(ok=True, text="Sorted it.\nDetails.", duration_s=1.0, cost_usd=1.5)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    s = session.open_session(_config(repo))
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    out = capsys.readouterr().out
    assert "▶ [claude-opus] lead-ticket\n" in out
    assert "… [claude-opus] lead-ticket still running · " in out
    assert "■ [claude-opus] lead-ticket done · " in out and "$1.50" in out
    assert "↳ [claude-opus] Sorted it.\n" in out


def test_a_claude_job_summary_comes_from_its_note(repo, monkeypatch, capsys):
    note = repo / "var" / "escalation.md"

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        note.write_text("\nRequeued with the missing unit.\n")
        return JobResult(ok=True, text="Done, see the note.", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    s = session.open_session(_config(repo))
    session.call_claude(s, _job(), "m1", "m1-01-lead", notes=(repo / "var" / "decision.json", note))
    out = capsys.readouterr().out
    assert "↳ [claude-opus] Requeued with the missing unit.\n" in out


def test_a_usage_limit_pause_prints_the_resume_time(repo, monkeypatch, capsys):
    fixed = datetime(2026, 10, 1, 18, 0).astimezone()
    monkeypatch.setattr(session, "now", lambda: fixed)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    _limited_then(monkeypatch, UsageLimited(fixed + timedelta(hours=1)), done)
    s = session.open_session(_config(repo))
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    out = capsys.readouterr().out
    assert "⏸ [claude-opus] Claude usage limit · resumes 19:01 (in 1 h 01)" in out
    assert "▶ [claude-opus] lead-ticket resumed" in out


# --- the heartbeat thread (f1-49) ---------------------------------------------------------


def _heartbeats(repo: Path, seconds: float, sleep: Callable[[float], None]) -> set[object]:
    """Every heartbeat the run's row shows over ``seconds``, read every 20 ms."""
    seen: set[object] = set()
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        seen |= {r["heartbeat"] for r in _rows(repo, "runs")}
        sleep(0.02)
    return seen


@pytest.fixture
def fast_beat(monkeypatch):
    monkeypatch.setattr(session, "HEARTBEAT_EVERY", 0.05)


def test_the_heartbeat_advances_while_a_claude_job_blocks(repo, monkeypatch, fast_beat):
    # f1-18-probes: the Overview called a runner busy in check-all dead, and the owner stopped it
    seen: set[object] = set()

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        seen.update(_heartbeats(repo, 0.5, time.sleep))
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    s = session.open_session(_config(repo))
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    session._finish_run(s, "done")
    assert len(seen) >= 3  # the job's start, then two beats at least


def test_the_heartbeat_advances_during_a_usage_limit_pause(repo, monkeypatch, fast_beat):
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    _limited_then(monkeypatch, UsageLimited(None), done)
    real_sleep, seen = time.sleep, set()

    def pause(seconds: float) -> None:
        seen.update(_heartbeats(repo, 0.5, real_sleep))

    monkeypatch.setattr("time.sleep", pause)
    s = session.open_session(_config(repo))
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    session._finish_run(s, "done")
    assert len(seen) >= 3  # the job's start, then two beats at least


def test_no_beat_lands_after_the_run_ends(repo, fast_beat):
    s = session.open_session(_config(repo))
    thread = s.heartbeat
    assert thread is not None and thread.is_alive()
    time.sleep(0.2)
    session._finish_run(s, "done")
    assert not thread.is_alive()
    time.sleep(0.2)
    [run] = _rows(repo, "runs")
    assert run["ended"] and run["heartbeat"] == run["ended"]


def test_a_failing_heartbeat_is_noted_once_and_the_run_goes_on(repo, monkeypatch, fast_beat):
    beat = metrics.update_run_heartbeat

    def broken(conn: sqlite3.Connection, run_id: int, at: str) -> None:
        if threading.current_thread() is not threading.main_thread():
            raise sqlite3.OperationalError("disk I/O error")
        beat(conn, run_id, at)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        time.sleep(0.3)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(metrics, "update_run_heartbeat", broken)
    monkeypatch.setattr(claude, "run_claude", run_claude)
    s = session.open_session(_config(repo))
    assert session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead").ok
    session._finish_run(s, "done")
    notes = [n for n in s.report.notes if "metrics database" in n]
    assert len(notes) == 1 and "disk I/O error" in notes[0]
    [run] = _rows(repo, "runs")
    assert run["verdict"] == "done"


def test_a_session_with_no_command_starts_no_heartbeat(repo, fast_beat):
    before = set(threading.enumerate())
    s = session.open_session(_config(repo), None)
    assert s.heartbeat is None
    assert set(threading.enumerate()) == before


def test_an_interrupted_job_on_main_is_kept_on_its_own_branch(repo, monkeypatch):
    def write_then_crash(job, repo_, timeout, log_path, now, resume=None):
        (repo_ / "coucou" / "fix.py").write_text("FIXED = True\n")
        raise RuntimeError("crash")

    monkeypatch.setattr(claude, "run_claude", write_then_crash)
    s = session.open_session(_config(repo), None)
    review = JobSpec("review", "Review it.", timeout=1)
    with pytest.raises(RuntimeError, match="crash"):
        session.call_claude(s, review, "m1", "m1-review-r1")
    assert _state(repo).in_flight is not None

    s = session.open_session(_config(repo), None)
    assert s.git.current_branch() == "main" and s.git.is_clean()
    assert not (repo / "coucou" / "fix.py").exists()
    kept = git(repo, "show", "--format=%s", "--name-only", "interrupted/review-m1")
    assert "coucou/fix.py" in kept and "(interrupted)" in kept
    assert s.state.in_flight is None
    assert s.state.interrupted == {
        "review:m1-review-r1": {
            "session_id": "",
            "branch": "interrupted/review-m1",
            "agent": "claude-opus",
        }
    }

    calls = _limited_then(monkeypatch, JobResult(ok=True, text="", duration_s=1.0))
    session.call_claude(s, review, "m1", "m1-review-r1")
    [(prompt, resume)] = calls
    assert resume is None  # no session id was known: it starts again, told where its work is
    assert prompt.startswith("Review it.") and "interrupted/review-m1" in prompt
    assert _state(repo).interrupted == {}


def test_a_pause_for_a_limit_or_a_passing_error_shows_on_the_run_until_it_ends(repo, monkeypatch):
    resets = session.now() + timedelta(hours=1)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    blip = TransientError("Connection error.", session_id="s1")
    _limited_then(monkeypatch, UsageLimited(resets, session_id="s1"), blip, done)
    seen: list[tuple[object, object]] = []
    monkeypatch.setattr("time.sleep", lambda seconds: seen.append(_activity(repo)))
    s = session.open_session(_config(repo))
    before = _activity(repo)
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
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
    s = session.open_session(_config(repo))
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    waits = [e for e in _rows(repo, "usage_events") if e["kind"] == "wait"]
    assert [(e["agent"], e["resets_at"]) for e in waits] == [("runner", seen[0][1])]
    assert str(waits[0]["at"]) < str(seen[0][1])


def test_a_job_starting_keeps_the_runs_activity_for_after_it(repo):
    """The page shows the job while it runs; when it ends, the run still says what it does."""
    s = session.open_session(_config(repo))
    session.set_activity(s, "m1-01-thing")
    session.record_start(s, "m1-01-thing", "m1", "developer", "local-m")
    assert _activity(repo) == ("m1-01-thing", None)


def test_a_claude_jobs_row_shows_its_tokens_and_steps_before_it_ends(repo, monkeypatch):
    """f1-51: Claude jobs showed elapsed time only (f1 D3, amended)."""
    monkeypatch.setattr(session, "POLL_S", 0.01)
    seen: list[dict[str, object]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        assert job.on_progress is not None
        job.on_progress(Progress(tokens_in=10, tokens_cached=100, tokens_out=5, turns=2))
        deadline = time.monotonic() + 5
        while not (row := _rows(repo, "jobs")[0])["steps"] and time.monotonic() < deadline:
            time.sleep(0.01)
        seen.append(row)
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    s = session.open_session(_config(repo))
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    [live] = seen
    assert live["outcome"] == "running"
    assert (live["tokens_in"], live["tokens_cached"], live["tokens_out"], live["steps"]) == (
        10,
        100,
        5,
        2,
    )
    [job] = _rows(repo, "jobs")
    assert (job["outcome"], job["steps"]) == ("passed", 3)


@pytest.mark.parametrize(("switch", "reserve"), [("week", True), ("five_hour", False)])
def test_a_run_started_with_the_week_switch_on_is_on_the_reserve(repo, switch, reserve):
    _switch_on(repo, switch, at=session.now())
    session.open_session(_config(repo))
    assert [bool(run["reserve"]) for run in _rows(repo, "runs")] == [reserve]


def test_a_ticket_deleted_from_tasks_leaves_the_queue(repo):
    """f1-30-allowance-forecast, deleted by ADR 15, kept a `ready` row."""
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name)
    metrics.upsert_ticket(conn, project, "m1-09-gone", state="ready")
    conn.close()
    _add_task(repo, "m1-01-thing")
    session.open_session(_config(repo))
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
    session.open_session(_config(repo))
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
    session.open_session(_config(repo))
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
    session.open_session(_config(repo))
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
    s = session.open_session(_config(repo))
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
    session.open_session(_config(repo))
    assert _code_lines(repo) == {
        "m1-01-old": (3, 2),
        "m1-02-lost": (0, 0),
        "m1-03-never": (None, None),
        "m1-04-theirs": (None, None),
    }
    assert sorted(asked) == sorted([sha, "c" * 40])
    asked.clear()
    session.open_session(_config(repo))
    assert asked == []


def test_counting_code_lines_that_fails_never_stops_the_run(repo, monkeypatch):
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name)
    metrics.upsert_ticket(conn, project, "m1-01-old", state="done", commit="c" * 40)
    conn.close()

    def broken(self, sha):
        raise OSError("no git")

    monkeypatch.setattr(Git, "commit_code_lines", broken)
    s = session.open_session(_config(repo))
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
    session.open_session(_config(repo))
    states = {row["ticket"]: row["state"] for row in _rows(repo, "tickets")}
    assert states == {"m1-02-aside": "later"}


def test_an_interrupted_job_whose_branch_is_gone_starts_again(repo, capsys):
    """The owner's first `softfield run` after the split (2026-10-14): state.json said f19-02
    was cut off on task/f19-02-one-live-poll, a branch left in Coucou's repo; the run crashed.
    Now it says so, forgets the job, and the ticket starts again from main."""
    cfg = _config(repo)
    in_flight = {
        "kind": "local", "ticket": "m1-01-thing", "branch": "task/m1-01-thing",
        "agent": "local-qwen", "attempt": 2, "job_id": 1,
        "started": "2026-10-14T07:25:51+01:00",
    }  # fmt: skip
    save_state(State(in_flight=in_flight), cfg.runs_dir / "state.json")
    s = session.open_session(cfg, None)
    assert s.git.current_branch() == "main" and s.git.is_clean()
    assert s.state.in_flight is None and _state(repo).in_flight is None
    assert s.state.timed_out == {}  # it didn't run out of time: it never ran here
    assert (
        "m1-01-thing's branch task/m1-01-thing is gone: it starts again" in capsys.readouterr().out
    )


# --- the set-up steps a project missed (F336 D3) --------------------------------------------

REAL_OFFER = session.offer_missed_steps  # conftest's `_no_missed_steps` stubs it for every test
SHOTS = '\n[shots]\nprepare = "make data"\nserve = "serve --port {port}"\n'
RUN = '\n[run]\nservice = "web"\n'
BOTH = "Set up what the factory added since: pictures for reviews, Run on the Projects page"


@pytest.fixture
def offers(monkeypatch):
    monkeypatch.setattr(session, "offer_missed_steps", REAL_OFFER)


def _set_up(repo: Path, tables: str) -> None:
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text() + tables)
    git(repo, "commit", "-qam", "set up")


def _one_session(repo: Path) -> None:
    session._finish_run(session.open_session(_config(repo)), "done")


def _cards(repo: Path) -> list[Path]:
    return sorted((repo / ".softfield" / "cards").glob("*.md"))


def _offered(repo: Path) -> set[str]:
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        rows = conn.execute("SELECT name FROM once_steps WHERE name LIKE 'setup %'")
        return {row["name"].removeprefix(f"setup {repo.name} ") for row in rows}
    finally:
        conn.close()


def _asked(repo: Path) -> list[object]:
    rows = _rows(repo, "owner_requests")
    assert all(r["kind"] == "plan_message" and "Plan this card." in str(r["value"]) for r in rows)
    return [r["subject"] for r in rows]


def test_a_project_missing_one_step_gets_its_card_and_the_lead_is_asked(repo, offers, capsys):
    _set_up(repo, RUN)
    _one_session(repo)
    [card] = _cards(repo)
    text = card.read_text()
    assert text.startswith(
        "# Milestone M1: Set up what the factory added since: pictures for reviews\n"
    )
    assert "\n> Planted by the runner: set-up steps this project missed.\n" in text
    assert "- pictures for reviews ([shots], ADR 40): not set up, bootstrap step 4\n" in text
    assert "`runner/instructions/bootstrap.md`" in text and "[run]" not in text
    rel = card.relative_to(repo).as_posix()
    assert git(repo, "show", "--format=%s", "--name-only", "main").split("\n") == [
        "M1 planted",
        "",
        rel,
        "",
    ]
    assert git(repo, "status", "--porcelain") == ""
    [row] = _rows(repo, "milestones")
    assert (row["key"], row["state"]) == (card.stem, "idea")
    assert _asked(repo) == ["m1"]
    assert _offered(repo) == {"shots"}
    assert f"planted {rel}" in capsys.readouterr().out

    cfg = _config(repo)
    requests.apply_requests(repo, cfg.metrics_db, session.now(), State())
    [message] = _rows(repo, "planner_messages")
    assert message["text"] == "Plan this card."
    [queued] = _rows(repo, "work_queue")
    assert queued["kind"] == "planner"


def test_both_missed_steps_share_one_card_offered_once_even_when_it_is_removed(repo, offers):
    _one_session(repo)
    [card] = _cards(repo)
    text = card.read_text()
    assert f": {BOTH}\n" in text
    assert "bootstrap step 4\n" in text and "ADR 48 item 7): not set up, bootstrap step 5\n" in text
    assert _offered(repo) == {"shots", "run"}
    head = git(repo, "rev-parse", "main")
    _one_session(repo)
    assert git(repo, "rev-parse", "main") == head
    git(repo, "rm", "-q", card.relative_to(repo).as_posix())
    git(repo, "commit", "-qm", "removed")
    _one_session(repo)
    assert _cards(repo) == [] and _asked(repo) == ["m1"]


def test_a_step_added_later_is_offered_on_its_own_card(repo, offers, monkeypatch):
    _one_session(repo)
    later = setup.LaterStep("bells", "ADR 99", lambda folder: None, "bells", 9)
    monkeypatch.setattr(setup, "LATER_STEPS", (*setup.LATER_STEPS, later))
    _one_session(repo)
    _, card = _cards(repo)
    text = card.read_text()
    assert "# Milestone M2: Set up what the factory added since: bells\n" in text
    assert "- bells ([bells], ADR 99): not set up, bootstrap step 9\n" in text
    assert "[shots]" not in text
    assert _offered(repo) == {"shots", "run", "bells"} and _asked(repo) == ["m1", "m2"]


def test_a_project_with_every_step_gets_no_card(repo, offers):
    _set_up(repo, SHOTS + RUN)
    _one_session(repo)
    assert _cards(repo) == [] and _offered(repo) == set() and _asked(repo) == []


@pytest.mark.parametrize("paused", [metrics.FORGOTTEN, metrics.ARCHIVED, metrics.SETTING_UP])
def test_a_project_out_of_the_factory_or_still_being_set_up_is_offered_nothing(
    repo, offers, paused
):
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.upsert_project(conn, repo.name, repo=str(repo))
    metrics.set_project_paused(conn, repo.name, paused)
    _one_session(repo)
    assert _cards(repo) == [] and _offered(repo) == set()
    metrics.set_project_paused(conn, repo.name, None)
    conn.close()
    _one_session(repo)  # back in the factory: it is offered then
    assert len(_cards(repo)) == 1


def test_an_offer_is_the_projects_own(repo, offers):
    conn = metrics.open_db(_config(repo).metrics_db)
    for step in setup.LATER_STEPS:
        metrics.once(conn, setup.offer_name("another", step), "2026-12-22")
    conn.close()
    _one_session(repo)
    assert len(_cards(repo)) == 1


def test_a_dirty_main_plants_nothing_and_a_later_session_tries_again(repo, offers, capsys):
    s = session.open_session(_config(repo), None)
    session._start_run(s, "run")
    git(repo, "reset", "-q", "--hard", "HEAD~1")  # as before the card, its offer forgotten
    assert s.db is not None
    s.db.execute("DELETE FROM once_steps")
    s.db.execute("DELETE FROM owner_requests")
    (repo / "coucou" / "thing.py").write_text("DIRTY = 1\n")
    capsys.readouterr()
    session.offer_missed_steps(s)
    assert "could not plant" in capsys.readouterr().out
    assert _cards(repo) == [] and _offered(repo) == set() and _asked(repo) == []
    git(repo, "checkout", "-q", "--", "coucou")
    session._finish_run(s, "done")
    _one_session(repo)
    assert len(_cards(repo)) == 1 and _offered(repo) == {"shots", "run"}


def test_a_git_error_leaves_the_step_unoffered_and_the_session_goes_on(
    repo, offers, monkeypatch, capsys
):
    real = Git.run

    def refuses(self: Git, *args: str, **kw: bool) -> str:
        if args[0] == "commit":
            raise GitError("no space left")
        return real(self, *args, **kw)

    with monkeypatch.context() as broken:
        broken.setattr(Git, "run", refuses)
        s = session.open_session(_config(repo))
    assert s.run_id is not None and s.heartbeat is not None
    session._finish_run(s, "done")
    assert "could not plant" in capsys.readouterr().out
    assert _cards(repo) == [] and _offered(repo) == set() and _asked(repo) == []
    assert git(repo, "status", "--porcelain") == ""
    _one_session(repo)
    assert len(_cards(repo)) == 1 and _offered(repo) == {"shots", "run"}


def test_a_card_planted_but_not_recorded_is_found_again_not_planted_twice(
    repo, offers, monkeypatch
):
    def locked(*args: object, **kw: object) -> bool:
        raise sqlite3.OperationalError("database is locked")

    with monkeypatch.context() as broken:
        broken.setattr(setup, "plan_first_card", locked)
        _one_session(repo)
    assert len(_cards(repo)) == 1 and _offered(repo) == set() and _asked(repo) == []
    _one_session(repo)
    assert len(_cards(repo)) == 1 and _offered(repo) == {"shots", "run"} and _asked(repo) == ["m1"]


# --- the owner's skip (F381 D1-D3) ---------------------------------------------------------


@pytest.fixture
def no_cut_left():
    """The skip's stop is the process's (`procs.cut`): no test leaves it for the next."""
    yield
    procs.clear_cut()


def _ask_skip(repo: Path, subject: str) -> int:
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        return metrics.add_request(conn, project, session.SKIP, subject, None, "2026-12-10")
    finally:
        conn.close()


def _skip_result(repo: Path, request_id: int) -> object:
    [row] = [r for r in _rows(repo, "owner_requests") if r["id"] == request_id]
    return row["result"]


def _in_flight(s: session.Session, ticket: str = "m1-01-thing") -> None:
    session._set_in_flight(
        s, kind="local", ticket=ticket, branch="main", agent="local-m", job_id=None, attempt=1
    )


def test_a_skip_stops_a_running_gate_within_a_beat(repo, fast_beat, no_cut_left):
    """F381 D1, D2: the heartbeat finds the skip while a gate's command runs, stops its group,
    and the command's own thread unwinds; the run goes on beating."""
    s = session.open_session(_config(repo))
    _in_flight(s)
    session.settle_skip(s, skippable=True)
    asked = _ask_skip(repo, "m1-01-thing")
    started = time.monotonic()
    with pytest.raises(procs.Skipped):
        procs.run_bounded(["sleep", "30"], repo, 60)
    assert time.monotonic() - started < procs.GRACE + 5
    assert _skip_result(repo, asked) == session.SKIPPING
    assert s.skipping is not None and s.skipping["ticket"] == "m1-01-thing"
    assert s.heartbeat is not None and s.heartbeat.is_alive()
    [run] = _rows(repo, "runs")
    assert run["ended"] is None
    session._finish_run(s, "done")


def test_a_skip_of_another_job_or_of_a_result_going_to_main_stops_nothing(repo, no_cut_left):
    """F381 D1, D2: a skip of a job not in flight finds it had ended; once its result goes to
    main it is too late; a job outside the queue's turn (a review) is not stopped."""
    s = session.open_session(_config(repo), None)
    _in_flight(s)
    assert session.ask_skip(s, "m1-01-thing") == session.SKIP_NOT_HERE
    session.settle_skip(s, skippable=True)
    assert session.ask_skip(s, "m1-02-other") == session.SKIP_ENDED
    assert session.ask_skip(s, None) == session.SKIP_ENDED
    session.to_main(s, "m1-01-thing")
    assert session.ask_skip(s, "m1-01-thing") == session.SKIP_TOO_LATE
    assert s.skipping is None
    procs.check_cut()  # nothing was stopped: commands run on
    session._clear_in_flight(s)
    assert session.ask_skip(s, "m1-01-thing") == session.SKIP_TOO_LATE  # its merge finished


def test_a_skip_taken_before_the_merge_starts_stops_it_there(repo, no_cut_left):
    """A skip that came while the job's last command ended is taken at the merge's door, its
    in-flight entry kept: no merge is ever cut half-way."""
    s = session.open_session(_config(repo), None)
    _in_flight(s)
    session.settle_skip(s, skippable=True)
    assert session.ask_skip(s, "m1-01-thing") == session.SKIPPING
    with pytest.raises(procs.Skipped):
        session._clear_in_flight(s)
    assert s.state.in_flight is not None
    with pytest.raises(procs.Skipped):
        session.to_main(s, "m1-01-thing")
    assert s.finished is None


def test_a_job_that_unwinds_while_its_skip_is_answered_leaves_the_next_one_alone(repo, no_cut_left):
    """The answer is written before the stop: a job already put away by then has nothing left to
    stop, and the next job's commands run."""
    s = session.open_session(_config(repo), None)
    _in_flight(s)
    session.settle_skip(s, skippable=True)
    answers: list[str] = []

    def put_away_meanwhile(answer: str) -> None:
        answers.append(answer)
        session.put_away_skipped(s)

    session.ask_skip(s, "m1-01-thing", put_away_meanwhile)
    assert answers == [session.SKIPPING]
    procs.check_cut()


def test_a_checkpoint_in_flight_is_named_by_its_queued_row(repo, monkeypatch):
    """The Queue page names a checkpoint by its row (``checkpoint · m1``), as its skip does; its
    job's own subject is only "checkpoint"."""
    keys: list[str | None] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        keys.append(session.in_flight_key(s.state.in_flight))
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    s = session.open_session(_config(repo))
    s.running_row = session.enqueue(s, session.CHECKPOINT, "m1", "after two merges")
    session.call_claude(s, _job(), "m1", session.CHECKPOINT)
    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    assert keys == ["checkpoint · m1", "m1-01-lead"]
    session._finish_run(s, "done")


def test_a_skipped_claude_job_is_put_away_and_resumes_told_it_was_paused(
    repo, monkeypatch, fast_beat, no_cut_left
):
    """F381 D2, D3, D6: an agent's process stopped, the job unwinds inside the run, keeps its
    session and is passed over at the next pick; its note and the report say skipped by you."""
    prompts: list[tuple[str, str | None]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append((job.prompt, resume))
        if len(prompts) == 1:
            procs.run_bounded(["sleep", "30"], repo_, 60)  # the agent, working
        return JobResult(ok=True, text="", duration_s=1.0, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    s = session.open_session(_config(repo))
    session.settle_skip(s, skippable=True)
    asked = _ask_skip(repo, "m1-01-lead")
    with pytest.raises(procs.Skipped):
        session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    assert s.state.in_flight is not None  # kept for the putting away
    session.put_away_skipped(s)
    assert _skip_result(repo, asked) == session.SKIPPING
    state = _state(repo)
    assert state.in_flight is None and state.skipped == "m1-01-lead"
    assert state.interrupted["lead-ticket:m1-01-lead"]["cause"] == session.SKIPPED_CAUSE
    assert state.timed_out == {}
    [job] = _rows(repo, "jobs")
    assert (job["outcome"], job["note"]) == ("failed", session.SKIPPED_BY_YOU)
    assert any(session.SKIPPED_BY_YOU in note for note in s.report.notes)
    [run] = _rows(repo, "runs")
    assert run["ended"] is None and s.heartbeat is not None and s.heartbeat.is_alive()
    procs.check_cut()  # the next job's commands run

    session.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    prompt, resume = prompts[-1]
    assert resume is None  # no session id was known before the stop: it starts again, told
    assert "paused part-way by the owner, to let other work go first" in prompt
    assert "interrupted" not in prompt
    session._finish_run(s, "done")


# --- the owner's Run this now (F415 D1-D3) ---------------------------------------------------

ELSEWHERE = "elsewhere"  # the other project the runner works through


def _line(project: str, kind: str, subject: str, waits: str | None = None) -> dispatch.PlanLine:
    return dispatch.PlanLine(project, kind, subject, "", None, "go", waits, "why", None)


@pytest.fixture
def in_hand(repo, no_cut_left):
    """A session with m1-01 in hand, serving a second project too, and the last pick's plan."""
    s = session.open_session(_config(repo))
    session._stop_heartbeat(s)  # each test beats by hand
    assert s.db is not None and s.project_id is not None
    other = metrics.upsert_project(s.db, ELSEWHERE)
    s.run_now_from = frozenset({s.project_id, other})
    lines = (
        _line(repo.name, "ticket", "m1-01-thing"),
        _line(repo.name, "ticket", "m1-02-next", "waiting on m1-01-thing"),
        _line(repo.name, "ticket", "m1-03-lead", f"{dispatch.GAP} (Claude's week over its pace)"),
        _line(ELSEWHERE, "planner", "f8#2"),
    )
    plan = dispatch.FactoryPlan(session.now(), 0, "Your board's order", (), lines)
    metrics.store_queue_plan(s.db, plan)
    session.settle_skip(s, skippable=True)
    _in_flight(s)
    yield s
    session._finish_run(s, "done")


def _asks(s: session.Session, project: str, subject: str | None, kind: str = "run_now") -> int:
    assert s.db is not None
    project_id = metrics.upsert_project(s.db, project)
    return metrics.add_request(s.db, project_id, kind, subject, None, session.now().isoformat())


def _beats(s: session.Session, request_id: int) -> object:
    """One beat's look at the run_nows: the request's result, None while it is open."""
    assert s.db is not None
    session.take_run_now(s, s.db)
    row = metrics.find_request(s.db, request_id)
    assert row is not None and (row["done"] is None) == (row["result"] is None)
    return row["result"]


@pytest.mark.parametrize("subject", ["planner · f8#2", "m1-03-lead"])
def test_a_run_now_of_any_project_stops_the_job_and_stays_open(repo, in_hand, subject):
    """F415 D2, D4: a lead ticket over Claude's pace can go too. The job put away isn't also
    passed over at the next pick, as a skipped one is."""
    project = ELSEWHERE if subject.startswith("planner") else repo.name
    assert _beats(in_hand, _asks(in_hand, project, subject)) is None
    assert in_hand.skipping is not None
    with pytest.raises(procs.Skipped):
        procs.check_cut()
    session.put_away_skipped(in_hand)
    assert in_hand.state.skipped is None and in_hand.state.in_flight is None
    assert in_hand.state.skipped_attempts == {"m1-01-thing": 1}
    procs.check_cut()  # the next job's commands run
    _in_flight(in_hand)
    session.settle_skip(in_hand, skippable=True)
    session.ask_skip(in_hand, "m1-01-thing")  # a skip after it is a skip again
    session.put_away_skipped(in_hand)
    assert in_hand.state.skipped == "m1-01-thing"


@pytest.mark.parametrize(
    ("project", "subject", "result"),
    [
        (None, "m1-02-next", "it can't go now: waiting on m1-01-thing"),
        (None, "m1-09-gone", "it can't go now: it isn't in the line any more"),
        (ELSEWHERE, "m1-03-lead", "it can't go now: it isn't in the line any more"),
        (None, "m1-01-thing", "it runs already"),
    ],
)
def test_a_run_now_that_cant_go_or_runs_already_is_answered_and_stops_nothing(
    repo, in_hand, project, subject, result
):
    assert _beats(in_hand, _asks(in_hand, project or repo.name, subject)) == result
    assert in_hand.skipping is None
    procs.check_cut()


def test_a_run_now_names_a_job_in_hand_by_its_queued_row_too(repo, in_hand):
    """The ticket's last attempt is in hand: its row's key is ``last-attempt · m1-01-thing``."""
    in_hand.running_row = dispatch.Queued("last-attempt", "m1-01-thing", "", "2026-12-23")
    asked = _asks(in_hand, repo.name, "last-attempt · m1-01-thing")
    assert _beats(in_hand, asked) == session.RUNS_ALREADY
    assert in_hand.skipping is None


def test_a_run_now_cuts_neither_a_pre_review_nor_a_result_going_to_main(in_hand):
    """F415 D3: it stays open, for the next pick."""
    asked = _asks(in_hand, ELSEWHERE, "planner · f8#2")
    session.settle_skip(in_hand)  # a job outside the queue's turn, as Copilot's pre-review
    assert _beats(in_hand, asked) is None and in_hand.skipping is None
    session.settle_skip(in_hand, skippable=True)
    session.to_main(in_hand, "m1-01-thing")
    assert _beats(in_hand, asked) is None and in_hand.skipping is None
    procs.check_cut()
    in_hand.finished = None  # the same job, before its result went to main: it stops
    assert _beats(in_hand, asked) is None and in_hand.skipping is not None


def test_a_reviews_own_session_answers_only_a_run_now_of_that_review(repo, in_hand):
    """`softfield milestone`'s review runs in a session that serves no pick."""
    in_hand.run_now_from = frozenset()
    session.settle_skip(in_hand)
    session._set_in_flight(
        in_hand, kind="review", ticket=None, subject="round 1", milestone="m1", branch="main"
    )
    other = _asks(in_hand, ELSEWHERE, "planner · f8#2")
    assert _beats(in_hand, other) is None
    assert _beats(in_hand, _asks(in_hand, repo.name, "m1-03-lead")) is None
    assert _beats(in_hand, _asks(in_hand, repo.name, "review · m1")) == session.RUNS_ALREADY
    assert in_hand.skipping is None


def test_a_run_now_of_a_served_row_stops_a_review_which_isnt_passed_over(in_hand):
    """F416: a review's round, in hand with its projects, gives way as any other job does."""
    session._set_in_flight(
        in_hand, kind="review", ticket=None, subject="round 1", milestone="m1", branch="main"
    )
    assert _beats(in_hand, _asks(in_hand, ELSEWHERE, "planner · f8#2")) is None
    assert in_hand.skipping is not None and in_hand.gives_way


def test_the_newest_run_now_wins_across_projects(repo, in_hand):
    older = _asks(in_hand, ELSEWHERE, "planner · f8#2")
    newer = _asks(in_hand, repo.name, "m1-03-lead")
    assert _beats(in_hand, newer) is None
    assert _beats(in_hand, older) == "another row was asked for since"
    assert in_hand.skipping is not None


def test_a_run_now_stops_nothing_while_a_pause_is_asked_or_holds(in_hand):
    """The pick would hold for the owner with the job stopped and nothing started."""
    asked = _asks(in_hand, ELSEWHERE, "planner · f8#2")
    pause = _asks(in_hand, ELSEWHERE, None, "pause")
    assert _beats(in_hand, asked) is None and in_hand.skipping is None
    metrics.finish_request(in_hand.db, pause, "2026-12-23", "paused")
    metrics.add_usage_event(in_hand.db, session.RUNNER_AGENT, "2026-12-23", "pause")
    assert _beats(in_hand, asked) is None and in_hand.skipping is None
    _asks(in_hand, ELSEWHERE, None, "resume")
    assert _beats(in_hand, asked) is None
    assert in_hand.skipping is not None


# --- the owner's pause stops the job in hand (ADR 64) -------------------------------------------


def _looks(s: session.Session) -> bool:
    """One look at the owner's pauses: whether the job in hand was stopped for one."""
    assert s.db is not None
    session.take_pause(s, s.db)
    return s.skipping is not None


@pytest.mark.parametrize("own", [True, False], ids=["its own project", "another project"])
def test_a_pause_of_any_served_project_stops_the_job_and_stays_open(repo, in_hand, own):
    """ADR 64 items 1 and 3: put away as a skipped job is, it costs no attempt and isn't passed
    over; its row and the run's report say who stopped it. The pick answers the request."""
    job_id = session.record_start(in_hand, "m1-01-thing", "m1", "developer", "local-m")
    session._set_in_flight(
        in_hand, kind="local", ticket="m1-01-thing", branch="main", agent="local-m",
        job_id=job_id, attempt=1,
    )  # fmt: skip
    asked = _asks(in_hand, repo.name if own else ELSEWHERE, None, "pause")
    assert _looks(in_hand)
    with pytest.raises(procs.Skipped):
        procs.check_cut()
    session.put_away_skipped(in_hand)
    state = in_hand.state
    assert state.skipped is None and state.in_flight is None
    assert state.skipped_attempts == {"m1-01-thing": 1} and state.timed_out == {}
    [job] = _rows(repo, "jobs")
    assert (job["outcome"], job["note"]) == ("failed", metrics.PAUSED_BY_YOU)
    [line] = [n for n in in_hand.report.notes if "m1-01-thing" in n]
    assert metrics.PAUSED_BY_YOU in line and session.SKIPPED_BY_YOU not in line
    assert _skip_result(repo, asked) is None
    procs.check_cut()  # the next job's commands run
    _in_flight(in_hand)
    session.settle_skip(in_hand, skippable=True)
    session.ask_skip(in_hand, "m1-01-thing")  # a skip after it is a skip again
    session.put_away_skipped(in_hand)
    assert state.skipped == "m1-01-thing"


def test_a_pause_resumed_before_the_look_or_of_a_project_not_served_stops_nothing(repo, in_hand):
    _asks(in_hand, "far-away", None, "pause")
    assert not _looks(in_hand)
    _asks(in_hand, repo.name, None, "pause")
    _asks(in_hand, ELSEWHERE, None, "resume")
    assert not _looks(in_hand)
    procs.check_cut()
    _asks(in_hand, ELSEWHERE, None, "pause")  # paused again: the newest counts
    assert _looks(in_hand)


@pytest.mark.parametrize("kind", ["pause", "pause_project"])
def test_a_pause_cuts_neither_a_pre_review_nor_a_result_going_to_main(repo, in_hand, kind):
    """ADR 64 item 2."""
    _asks(in_hand, repo.name, None, kind)
    session.settle_skip(in_hand)  # a job outside the queue's turn, as Copilot's pre-review
    assert not _looks(in_hand)
    session.settle_skip(in_hand, skippable=True)
    session.to_main(in_hand, "m1-01-thing")
    assert not _looks(in_hand)
    procs.check_cut()
    in_hand.finished = None  # the same job, before its result went to main: it stops
    assert _looks(in_hand)


@pytest.mark.parametrize(
    ("own", "kind", "stops"),
    [
        (True, "local", True),
        (True, "lead-ticket", True),
        (True, "review", True),
        (True, "planner", False),
        (True, "setup", False),
        (False, "local", False),
    ],
)
def test_a_projects_own_pause_stops_that_projects_work_but_no_planning(
    repo, in_hand, own, kind, stops
):
    """ADR 64 item 4."""
    session._set_in_flight(
        in_hand, kind=kind, ticket=None, subject="x", milestone="m1", branch="main", agent="local-m"
    )
    project = repo.name if own else ELSEWHERE
    _asks(in_hand, project, None, "pause_project")
    _asks(in_hand, project, None, "resume_project")
    assert not _looks(in_hand)
    _asks(in_hand, project, None, "pause_project")
    assert _looks(in_hand) is stops


def _open_run_nows(s: session.Session) -> list[tuple[str, str]]:
    assert s.db is not None
    return [(r["project"], r["subject"]) for r in metrics.open_requests_of(s.db, "run_now")]


@pytest.mark.parametrize(
    ("kind", "other", "left"),
    [
        ("pause", False, "m1-01-thing"),
        ("pause", True, "planner · f8#2"),
        ("pause_project", False, None),  # that pause holds the row: the pick would refuse it
    ],
)
def test_a_job_run_now_had_started_is_asked_for_again_unless_another_row_was(
    repo, in_hand, kind, other, left
):
    """ADR 64 item 3: it goes first after the resume; with a newer row asked for, that one does."""
    session.set_asked_now(repo, "m1-01-thing")
    _asks(in_hand, repo.name, None, kind)
    if other:
        _asks(in_hand, ELSEWHERE, "planner · f8#2")
    assert _looks(in_hand)
    session.put_away_skipped(in_hand)
    assert [subject for _, subject in _open_run_nows(in_hand)] == ([left] if left else [])


def test_a_job_the_order_started_is_not_asked_for(repo, in_hand):
    _asks(in_hand, repo.name, None, "pause")
    assert _looks(in_hand)
    session.put_away_skipped(in_hand)
    assert _open_run_nows(in_hand) == []


@pytest.mark.parametrize("kind", ["pause", "skip", "run_now"])
def test_the_owners_requests_are_looked_for_between_two_heartbeats(
    repo, monkeypatch, no_cut_left, kind
):
    """ADR 64 item 5: every 5 seconds, the heartbeat still written every 30."""
    assert (session.LOOK_EVERY, session.HEARTBEAT_EVERY) == (5.0, 30.0)
    monkeypatch.setattr(session, "LOOK_EVERY", 0.05)
    s = session.open_session(_config(repo))
    assert s.db is not None and s.project_id is not None
    s.run_now_from = frozenset({s.project_id})
    lines = (_line(repo.name, "ticket", "m1-02-next"),)
    metrics.store_queue_plan(
        s.db, dispatch.FactoryPlan(session.now(), 0, "Your board's order", (), lines)
    )
    session.settle_skip(s, skippable=True)
    _in_flight(s)
    [before] = [r["heartbeat"] for r in _rows(repo, "runs")]
    subject = {"pause": None, "skip": "m1-01-thing", "run_now": "m1-02-next"}[kind]
    _asks(s, repo.name, subject, kind)
    started = time.monotonic()
    with pytest.raises(procs.Skipped):
        procs.run_bounded(["sleep", "30"], repo, 60)
    assert time.monotonic() - started < procs.GRACE + 5
    assert [r["heartbeat"] for r in _rows(repo, "runs")] == [before]
    session._finish_run(s, "done")


@pytest.mark.parametrize("kind", ["pause", "skip"])
@pytest.mark.parametrize(
    "stopped_by",
    [
        TransientError("Connection error.", session_id="s1"),
        LoginExpired("log in again", session_id="s1"),
        UsageLimited(datetime(2099, 1, 1, tzinfo=UTC), session_id="s1"),
    ],
    ids=["a passing error", "an expired login", "a limit"],
)
def test_a_job_that_waits_stops_at_the_next_look(repo, in_hand, monkeypatch, kind, stopped_by):
    """ADR 64: a job waiting out a passing error (up to 15 minutes), its login or a limit runs no
    command, so the stop ends the wait itself, its session kept."""
    calls = _limited_then(monkeypatch, stopped_by)
    slept: list[float] = []

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        if len(slept) == 2:
            _asks(in_hand, repo.name, None if kind == "pause" else "m1-01-lead", kind)
            session.take_skips(in_hand, in_hand.db)
            _looks(in_hand)

    monkeypatch.setattr("time.sleep", sleep)
    with pytest.raises(procs.Skipped):
        _lead_job(in_hand)
    assert slept == [5.0, 5.0] and len(calls) == 1
    session.put_away_skipped(in_hand)
    assert in_hand.state.interrupted["lead-ticket:m1-01-lead"]["session_id"] == "s1"
    assert in_hand.state.paused_until is None


def test_a_skipped_local_attempt_keeps_its_number_and_counts_no_timeout(repo):
    """F381 D3: its work committed on its branch as skipped; the next attempt keeps its number."""
    cfg = _config(repo)
    git(repo, "checkout", "-q", "-b", "task/m1-01-thing")
    (repo / "coucou" / "helper.py").write_text("HELP = 1\n")
    state = State(
        in_flight={
            "kind": "local", "ticket": "m1-01-thing", "branch": "task/m1-01-thing",
            "agent": "local-m", "attempt": 2, "job_id": None,
        }
    )  # fmt: skip
    line = session._recover(Git(repo), state, cfg.runs_dir / "state.json", cfg.agents, skipped=True)
    assert git(repo, "log", "-1", "--format=%s", "task/m1-01-thing").strip() == (
        "wip m1-01-thing attempt 2 (skipped)"
    )
    assert state.skipped_attempts == {"m1-01-thing": 2} and state.timed_out == {}
    assert state.in_flight is None and Git(repo).current_branch() == "main"
    assert session.SKIPPED_BY_YOU in line and "attempt 2" in line
    assert state.skipped_sessions == {}  # no conversation was known


CONVERSATION = {"session_id": "ses_1", "agent": "local-m", "ticket_hash": "h1"}


def _local_in_flight(s: session.Session) -> None:
    job_id = session.record_start(s, "m1-01-thing", "m1", "developer", "local-m")
    session._set_in_flight(
        s, kind="local", ticket="m1-01-thing", branch="main", agent="local-m", job_id=job_id,
        attempt=1, session_id="ses_1", ticket_hash="h1",
    )  # fmt: skip


@pytest.mark.parametrize("kind", ["pause", "skip"])
def test_a_stopped_attempts_conversation_is_in_its_row_and_survives_a_restart(repo, in_hand, kind):
    """F420 D7: a pause, a skip and a Run this now all put it away here."""
    _local_in_flight(in_hand)
    if kind == "pause":
        _asks(in_hand, repo.name, None, "pause")
        assert _looks(in_hand)
    else:
        session.ask_skip(in_hand, "m1-01-thing")
    session.put_away_skipped(in_hand)
    [job] = _rows(repo, "jobs")
    assert job["session_id"] == "ses_1"
    assert _state(repo).skipped_sessions == {"m1-01-thing": CONVERSATION}  # from the file
    # stopped again before its session was known: the old conversation isn't this attempt's
    _in_flight(in_hand)
    session.settle_skip(in_hand, skippable=True)
    session.ask_skip(in_hand, "m1-01-thing")
    session.put_away_skipped(in_hand)
    assert _state(repo).skipped_sessions == {}


def test_a_crash_keeps_no_conversation(repo, in_hand):
    """As today: the attempt counts as timed out, and the next starts anew."""
    _local_in_flight(in_hand)
    s = in_hand
    session._recover(s.git, s.state, s.state_path, s.cfg.agents)
    assert s.state.skipped_sessions == {} and s.state.timed_out == {"m1-01-thing": 1}
