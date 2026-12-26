"""Running one Claude job (`runner/claude_job.py`), on a real temporary git repo with Claude
faked: its prompts, retries and waits, its row, readings and notes, and the expired login."""

import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from runner import claude, claude_job, session
from runner.agents import JobResult, JobSpec, Reading
from runner.claude import Progress, TransientError, UsageLimited
from tests.runner.conftest import THURSDAY
from tests.runner.test_loop import (
    OWNER_MD,
    ROLE_SECTIONS,
    ROLES,
    _config,
    _headings,
    _job,
    _lead_docs,
    _limited_then,
    _Login,
    _login_items,
    _rows,
)


def test_a_job_cut_off_by_a_usage_limit_resumes_its_session(repo, monkeypatch):
    """f1: a lead ticket stopped mid-way by a limit carries on where it was, after the reset."""
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4, session_id="s1")
    calls = _limited_then(monkeypatch, UsageLimited(None, session_id="s1"), done)
    s = session.open_session(_config(repo))
    assert claude_job.call_claude(s, _job(), "m1", "m1-01-lead") is done
    assert calls[0] == ("Do the ticket.", None)
    assert calls[1][1] == "s1" and "usage limit" in calls[1][0]
    assert any("usage limit" in note for note in s.report.notes)


def test_a_session_that_cant_resume_starts_afresh_told_about_its_partial_work(repo, monkeypatch):
    lost = JobResult(ok=False, text="No conversation found", duration_s=1.0, num_turns=0)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    calls = _limited_then(monkeypatch, UsageLimited(None, session_id="s1"), lost, done)
    s = session.open_session(_config(repo))
    assert claude_job.call_claude(s, _job(), "m1", "m1-01-lead") is done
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
    claude_job.call_claude(s, JobSpec(role, "Do the job.", timeout=1), "m1", "m1-first")
    claude_job.call_claude(s, JobSpec(role, "Do the other job.", timeout=1), "m1", "m1-second")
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
    claude_job.call_claude(s, JobSpec("narrative", "Tell it.", timeout=1), "m1", "narrative")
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
    claude_job.call_claude(s, job, "m1", "f7:1")
    claude_job.call_claude(s, job, "m1", "f7:2")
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
    assert claude_job.call_claude(s, _job(), "m1", "m1-01-lead") is done
    assert claude_job.call_claude(s, _job(), "m1", "m1-02-lead") is done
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
    result = claude_job.call_claude(s, _job(), "m1", "m1-01-lead")
    assert not result.ok
    assert len(calls) == 1 + claude_job.UNSURE_LIMIT_RETRIES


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
    assert claude_job.call_claude(s, _job(), "m1", "m1-01-lead") is done
    assert len(calls) == 6
    assert slept == [s.cfg.backoff_min] * 5


def test_a_dropped_connection_resumes_after_short_waits(repo, monkeypatch):
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4, session_id="s1")
    blip = TransientError("Connection error.", session_id="s1")
    calls = _limited_then(monkeypatch, blip, blip, done)
    slept = _sleeps(monkeypatch)
    s = session.open_session(_config(repo))
    assert claude_job.call_claude(s, _job(), "m1", "m1-01-review") is done
    assert [resume for _, resume in calls] == [None, "s1", "s1"]
    assert slept == list(claude_job.TRANSIENT_WAITS[:2])


def test_a_connection_that_stays_down_fails_the_job(repo, monkeypatch):
    blip = TransientError("Connection error.")
    calls = _limited_then(monkeypatch, *[blip] * (len(claude_job.TRANSIENT_WAITS) + 1))
    _sleeps(monkeypatch)
    s = session.open_session(_config(repo))
    assert not claude_job.call_claude(s, _job(), "m1", "m1-01-review").ok
    assert len(calls) == len(claude_job.TRANSIENT_WAITS) + 1
    assert any("Connection error." in note for note in s.report.notes)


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
        claude_job.call_claude(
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
        claude_job.call_claude(s, JobSpec(role, "Do it.", timeout=1), "m1", role)
    assert [j["agent"] for j in _rows(repo, "jobs")] == ["claude-sonnet", "claude-opus"]
    assert models == ["sonnet", "opus"]


def test_a_usage_limit_pause_is_a_refusal_event(repo, monkeypatch):
    resets = session.now() + timedelta(hours=1)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    _limited_then(monkeypatch, UsageLimited(resets, session_id="s1"), done)
    s = session.open_session(_config(repo))
    claude_job.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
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
        claude_job.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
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
    claude_job.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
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
    claude_job.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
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
    claude_job.call_claude(
        s, _job(), "m1", "m1-01-lead", notes=(repo / "var" / "decision.json", note)
    )
    out = capsys.readouterr().out
    assert "↳ [claude-opus] Requeued with the missing unit.\n" in out


def test_a_usage_limit_pause_prints_the_resume_time(repo, monkeypatch, capsys):
    fixed = datetime(2026, 10, 1, 18, 0).astimezone()
    monkeypatch.setattr(session, "now", lambda: fixed)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    _limited_then(monkeypatch, UsageLimited(fixed + timedelta(hours=1)), done)
    s = session.open_session(_config(repo))
    claude_job.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
    out = capsys.readouterr().out
    assert "⏸ [claude-opus] Claude usage limit · resumes 19:01 (in 1 h 01)" in out
    assert "▶ [claude-opus] lead-ticket resumed" in out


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
    claude_job.call_claude(s, _job(), "m1", "m1-01-lead", ticket="m1-01-lead")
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


def test_a_job_that_cannot_park_waits_for_the_login_where_it_is(repo, fake_clock, monkeypatch):
    """A review `runner milestone` runs has no queue to go back to: it waits, as for a limit."""
    login = _Login(monkeypatch)
    s = session.open_session(_config(repo))
    tries: list[datetime] = []
    real = login._run_claude

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        tries.append(session.now())
        login.works = len(tries) > 1
        return real(job, repo_, timeout, log_path, now, resume)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    job = JobSpec(role="review", prompt="Review.", timeout=1)
    result = claude_job.call_claude(s, job, "m1", "m1-review-r1")
    assert result.ok and tries == [THURSDAY, THURSDAY + timedelta(minutes=5)]
    assert len(_login_items(repo)) == 1 and len(login.told) == 1
