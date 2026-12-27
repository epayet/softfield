"""Running one Claude job (`runner/claude_job.py`), on a real temporary git repo with Claude
faked: its prompts, retries and waits, its row, readings and notes, parking it at a limit, and the
expired login."""

import re
import tempfile
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from runner import claude, claude_job, loop, metrics, prompts, runs, session, waits
from runner.agents import JobResult, JobSpec, Reading
from runner.claude import LoginExpired, Progress, TransientError, UsageLimited
from runner.tasks import load_dir
from tests.runner.conftest import THURSDAY, git
from tests.runner.test_loop import (
    ROLES,
    _add_task,
    _config,
    _escalate_on_protected,
    _implement,
    _job,
    _lead_task,
    _lead_writes,
    _limited_then,
    _messages,
    _passes,
    _plan_message,
    _rows,
    _run,
    _state,
)

OWNER_MD = "# The owner\n\n- Low ceremony.\n"
# lead.md's `## ` headings, as the real one has them
LEAD_HEADINGS = (
    "The owner",
    "Authority",
    "Phases: plan, then one command",
    "Plan",
    "Planning room",
    "Tickets",
    "Known range",
    "Your own work",
    "Escalations (headless or interactive)",
    "Review",
    "Sign-off sheet",
    "Reporting",
    "Developers' notes",
    "ADRs",
)
ESCALATIONS = "Escalations (headless or interactive)"
ROLE_SECTIONS = {
    "planner": ["Authority", "Plan", "Planning room", "Tickets"],
    "lead-ticket": ["Your own work", "Tickets"],
    "escalation": ["Known range", ESCALATIONS, "Your own work"],
    "checkpoint": ["Review", "Sign-off sheet", "Reporting"],
    "review": ["Review", "Sign-off sheet", "Reporting"],
}


def _lead_docs(repo: Path, monkeypatch, without: str | None = None) -> None:
    """The factory's files, under a stand-in Softfield: the owner's preferences and a lead.md
    with every real heading (but ``without``)."""
    home = Path(tempfile.mkdtemp(dir=repo.parent))
    (home / prompts.OWNER_DOC).parent.mkdir(parents=True)
    (home / prompts.OWNER_DOC).write_text(OWNER_MD)
    body = "".join(f"## {h}\nWhat {h} says.\n\n" for h in LEAD_HEADINGS if h != without)
    (home / prompts.LEAD_DOC).write_text("# The lead\n\nThe model.\n\n" + body)
    monkeypatch.setattr("runner.config.HOME", home)


def _headings(prompt: str) -> list[str]:
    return re.findall(r"^## (.+)$", prompt, re.MULTILINE)


def test_a_job_cut_off_by_a_usage_limit_resumes_its_session(repo, monkeypatch):
    """f1: a lead ticket stopped mid-way by a limit carries on where it was, after the reset."""
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4, session_id="s1")
    calls = _limited_then(monkeypatch, UsageLimited(None, session_id="s1"), done)
    s = runs.open_session(_config(repo))
    assert claude_job.call_claude(s, _job(), "m1", "m1-01-lead") is done
    assert calls[0] == ("Do the ticket.", None)
    assert calls[1][1] == "s1" and "usage limit" in calls[1][0]
    assert any("usage limit" in note for note in s.report.notes)


def test_a_session_that_cant_resume_starts_afresh_told_about_its_partial_work(repo, monkeypatch):
    lost = JobResult(ok=False, text="No conversation found", duration_s=1.0, num_turns=0)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    calls = _limited_then(monkeypatch, UsageLimited(None, session_id="s1"), lost, done)
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
    assert claude_job.call_claude(s, _job(), "m1", "m1-01-lead") is done
    assert len(calls) == 6
    assert slept == [s.cfg.backoff_min] * 5


def test_a_dropped_connection_resumes_after_short_waits(repo, monkeypatch):
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4, session_id="s1")
    blip = TransientError("Connection error.", session_id="s1")
    calls = _limited_then(monkeypatch, blip, blip, done)
    slept = _sleeps(monkeypatch)
    s = runs.open_session(_config(repo))
    assert claude_job.call_claude(s, _job(), "m1", "m1-01-review") is done
    assert [resume for _, resume in calls] == [None, "s1", "s1"]
    assert slept == list(claude_job.TRANSIENT_WAITS[:2])


def test_a_connection_that_stays_down_fails_the_job(repo, monkeypatch):
    blip = TransientError("Connection error.")
    calls = _limited_then(monkeypatch, *[blip] * (len(claude_job.TRANSIENT_WAITS) + 1))
    _sleeps(monkeypatch)
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(replace(_config(repo), roles=roles))
    for role in ("review", "checkpoint"):
        claude_job.call_claude(s, JobSpec(role, "Do it.", timeout=1), "m1", role)
    assert [j["agent"] for j in _rows(repo, "jobs")] == ["claude-sonnet", "claude-opus"]
    assert models == ["sonnet", "opus"]


def test_a_usage_limit_pause_is_a_refusal_event(repo, monkeypatch):
    resets = session.now() + timedelta(hours=1)
    done = JobResult(ok=True, text="", duration_s=1.0, num_turns=4)
    _limited_then(monkeypatch, UsageLimited(resets, session_id="s1"), done)
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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
    s = runs.open_session(_config(repo))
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


# --- parking a job at a limit (ADR 15 item 10, ADR 16 item 4) --------------------------------


def test_a_limited_lead_ticket_parks_a_local_ticket_runs_and_it_resumes_after_the_reset(
    repo, fake_model, fake_clock, monkeypatch, capsys
):
    """f1-03, 2026-09-30: a limit pause idled the GPU for 15 min (ADR 15 item 10)."""
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=1)
    events: list[str] = []
    resumed: list[tuple[str | None, str, str, str]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if not events:
            events.append("lead limited")
            _lead_writes(repo_, "lead")
            raise UsageLimited(resets, session_id="s1")
        events.append("lead resumed")
        branch = git(repo_, "rev-parse", "--abbrev-ref", "HEAD").strip()
        last = git(repo_, "log", "-1", "--format=%s").strip()
        resumed.append((resume, job.prompt, branch, last))
        assert (repo_ / "coucou" / "lead.py").is_file()  # its work, kept on its branch
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    def local(repo_: Path, prompt: str) -> None:
        events.append("local ran")
        assert session.now() < resets  # while the lead ticket waits
        _implement(repo_, prompt)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(local)
    report = _run(repo)
    assert events == ["lead limited", "local ran", "lead resumed"]
    [(resume, prompt, branch, last)] = resumed
    assert resume == "s1" and "usage limit" in prompt
    assert (branch, last) == ("task/m1-01-lead", "wip m1-01-lead (parked)")
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-02-thing", "done"),
        ("m1-01-lead", "done"),
    ]
    assert fake_clock[0] > resets  # it slept until the reset, with nothing else to run
    state = _state(repo)
    assert state.parked == {} and state.interrupted == {} and state.in_flight is None
    assert git(repo, "status", "--porcelain") == ""
    first = _rows(repo, "jobs")[0]
    assert (first["role"], first["outcome"], first["note"]) == ("lead-ticket", "failed", "parked")
    out = capsys.readouterr().out
    assert "⏸ [claude-opus] Claude usage limit, m1-01-lead parked · resumes 13:00" in out


def test_a_restart_tries_a_ticket_parked_for_a_limit_again_at_once(
    repo, fake_model, fake_clock, monkeypatch
):
    """2026-10-01: the owner reset the allowance, pressed Ctrl-C and restarted, and the runner
    still waited out the reset it had stored. A restart asks Claude again; still limited, the
    ticket parks again on the reset Claude names."""
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=2)
    calls: list[tuple[str | None, datetime]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((resume, session.now()))
        if len(calls) == 1:
            _lead_writes(repo_, "lead")
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    class CtrlC(Exception):
        pass

    def ctrl_c(seconds: float) -> None:
        raise CtrlC

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr("time.sleep", ctrl_c)
    with pytest.raises(CtrlC):
        _run(repo)
    assert _state(repo).parked["m1-01-lead"]["resets_at"] == resets.isoformat()
    report = _run(repo)
    assert calls == [(None, THURSDAY), ("s1", THURSDAY)]  # resumed without waiting
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-lead", "done")]
    assert _state(repo).parked == {}


def test_a_parked_ticket_keeps_claudes_reset_until_it_runs_again(
    repo, fake_model, fake_clock, monkeypatch
):
    """f1-51: f1-22's stored reset said 23:00 while Claude's refusal said 01:40: a start that
    never reached the ticket had written its own time over it."""
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=2)
    calls: list[str | None] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append(resume)
        if len(calls) == 1:
            _lead_writes(repo_, "lead")
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    class CtrlC(Exception):
        pass

    def ctrl_c(seconds: float) -> None:
        raise CtrlC

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr("time.sleep", ctrl_c)
    with pytest.raises(CtrlC):
        _run(repo)
    fake_clock[0] += timedelta(minutes=30)
    (repo / "stray.txt").write_text("the owner's")
    with pytest.raises(session.RunnerError):  # a start that stops before any ticket
        runs.open_session(_config(repo))
    (repo / "stray.txt").unlink()
    s = runs.open_session(_config(repo))  # and one that is stopped before it gets there
    runs._finish_run(s, "interrupted")
    assert _state(repo).parked["m1-01-lead"]["resets_at"] == resets.isoformat()
    report = _run(repo)
    assert calls == [None, "s1"]  # still tried again at once
    assert [(t.id, t.result) for t in report.tasks] == [("m1-01-lead", "done")]


def test_a_checkpoint_refused_by_a_limit_parks_and_developer_tickets_go_on(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 16 item 4: it parks like a lead ticket instead of sleeping inside its job, and
    resumes first after the reset."""
    for n in (1, 2, 3):
        _add_task(repo, f"m1-0{n}-thing")
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    resets = THURSDAY + timedelta(hours=1)
    events: list[tuple[object, ...]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        events.append((job.kind, resume, session.now() > resets))
        if resume is None:
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    def change(n: int):
        def run(repo_: Path, prompt: str) -> None:
            events.append(("local", n))
            (repo_ / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.extend([change(1), change(2), change(3)])
    report = _run(repo)
    assert events == [
        ("local", 1),
        ("local", 2),
        ("checkpoint", None, False),
        ("local", 3),  # the queue went on
        ("checkpoint", "s1", True),  # then the checkpoint resumed its session, after the reset
    ]
    assert [t.result for t in report.tasks] == ["done"] * 3
    state = _state(repo)
    assert state.parked == {} and state.interrupted == {} and state.unchecked == []
    first = next(j for j in _rows(repo, "jobs") if j["role"] == "checkpoint")
    assert (first["outcome"], first["note"]) == ("failed", "parked")
    assert git(repo, "status", "--porcelain") == ""


def test_an_escalation_refused_by_a_limit_parks_and_free_tickets_go_on(
    repo, fake_model, fake_clock, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    _add_task(repo, "m1-03-free")
    resets = THURSDAY + timedelta(hours=1)
    events: list[tuple[object, ...]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        events.append((job.kind, resume, session.now() > resets))
        if job.kind == "escalation" and resume is None:
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    def free(repo_: Path, prompt: str) -> None:
        events.append(("local", "m1-03-free"))
        (repo_ / "coucou" / "free.py").write_text("FREE = 1\n")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(free)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert events == [
        ("escalation", None, False),
        ("local", "m1-03-free"),
        ("escalation", "s1", True),
    ]
    state = _state(repo)
    assert state.parked == {} and state.escalations == {"m1-01-thing": 1}
    assert git(repo, "status", "--porcelain") == ""


# --- an expired login holds Claude's jobs (bug-59) ------------------------------------------

LOGIN_RESULT = "Failed to authenticate: OAuth session expired and could not be refreshed"
LOGIN_TEXT = "Claude's login has expired: log in again on this machine."
PLANNER_REPLY = 'Here.\n```json\n{"points": []}\n```'


class _Login:
    """Headless Claude behind a login that works or not: what ran, in order, and every word
    to the owner's phone."""

    def __init__(self, monkeypatch) -> None:
        self.works = False
        self.jobs: list[str] = []
        self.told: list[str] = []
        monkeypatch.setattr(claude, "run_claude", self._run_claude)
        monkeypatch.setattr(session, "_notify", lambda s, words, path: self.told.append(words))

    def _run_claude(self, job, repo_, timeout, log_path, now, resume=None):
        self.jobs.append(job.kind)
        if not self.works:
            raise LoginExpired(LOGIN_RESULT)
        if job.kind == "lead-ticket":
            _lead_writes(repo_, "lead")
        return JobResult(
            ok=True,
            text=PLANNER_REPLY if job.kind == "planner" else "ok",
            duration_s=1.0,
            session_id="s1",
        )


def _login_items(repo: Path) -> list[dict[str, object]]:
    return [i for i in _rows(repo, "owner_items") if i["kind"] == claude_job.LOGIN_KIND]


def _picks(s: session.Session) -> None:
    """The picks until nothing can run, as `softfield run`'s turn makes them."""
    loop.work_queue(s, reviews=True, wait=False)


def test_a_lead_ticket_on_an_expired_login_waits_and_goes_once_the_login_works(
    repo, fake_model, fake_clock, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    _passes(monkeypatch)
    fake_model.append(_implement)
    login = _Login(monkeypatch)
    s = runs.open_session(_config(repo))

    _picks(s)
    # Stopped in ready/, with no attempt counted, and the developer's ticket still ran
    assert login.jobs == ["lead-ticket"]
    assert [(t.id, t.result) for t in s.report.tasks] == [("m1-02-thing", "done")]
    tasks = repo / ".softfield" / "tasks"
    assert (tasks / "ready" / "m1-01-lead.md").is_file()
    assert not list((tasks / "blocked").glob("*.md"))
    [job] = [j for j in _rows(repo, "jobs") if j["role"] == "lead-ticket"]
    assert (job["outcome"], job["note"]) == ("failed", "parked")
    # One item, in words, with no command, and one notification
    [item] = _login_items(repo)
    assert (item["text"], item["command"], item["resolved"]) == (LOGIN_TEXT, "", None)
    assert len(login.told) == 1
    # While it waits, the run says what for, and doesn't sleep as for a limit
    ready = load_dir(s.tasks_dir("ready"), 150)
    line = loop._idle_line(s, ready, set(), {})
    assert "1 ticket waits for Claude's login" in line and "1 expired Claude login" in line
    assert waits._wait_for_reset(s, ready, session.open_rows(s)) is False

    fake_clock[0] += timedelta(minutes=4, seconds=59)
    _picks(s)
    assert login.jobs == ["lead-ticket"]  # no probe within 5 minutes of the last word

    fake_clock[0] += timedelta(seconds=1)
    _picks(s)
    assert login.jobs == ["lead-ticket", "probe"]  # still out: it keeps waiting
    assert (tasks / "ready" / "m1-01-lead.md").is_file()
    [item] = _login_items(repo)
    assert item["resolved"] is None and len(login.told) == 1

    login.works = True
    _picks(s)
    assert login.jobs == ["lead-ticket", "probe"]  # the next probe's 5 minutes aren't up

    fake_clock[0] += timedelta(minutes=5)
    _picks(s)
    assert login.jobs == ["lead-ticket", "probe", "probe", "lead-ticket"]
    assert (tasks / "done" / "m1-01-lead.md").is_file()
    [item] = _login_items(repo)
    assert item["resolved"] is not None and len(login.told) == 1
    assert _state(repo).parked == {} and _state(repo).interrupted == {}
    assert git(repo, "branch", "--show-current").strip() == "main"


def test_a_planner_job_on_an_expired_login_keeps_its_row_and_says_nothing_on_its_thread(
    repo, fake_model, fake_clock, monkeypatch
):
    _plan_message(repo, "f7", "Why one queue?")
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    s = runs.open_session(_config(repo))

    _picks(s)
    # The planner's job was stopped; Claude's next job waits with it and runs nothing
    assert login.jobs == ["planner"]
    [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert row["done"] is None and row["not_before"] is not None
    assert [m["author"] for m in _messages(repo)] == ["owner"]
    assert [i["kind"] for i in _rows(repo, "owner_items")] == [claude_job.LOGIN_KIND]
    assert len(login.told) == 1

    login.works = True
    fake_clock[0] += timedelta(minutes=5)
    _picks(s)
    assert login.jobs == ["planner", "probe", "planner", "lead-ticket"]
    [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert row["done"] is not None
    assert [m["author"] for m in _messages(repo)] == ["owner", "lead"]
    assert _state(repo).queued == {}
    [item] = _login_items(repo)
    assert item["resolved"] is not None


def test_a_review_parked_while_the_login_is_out_goes_when_it_works(
    repo, fake_model, fake_clock, monkeypatch
):
    """A support job Claude can't take meanwhile is held for the login too, not for a limit."""
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    s = runs.open_session(_config(repo))
    _picks(s)
    assert waits.park_review(s, "m1") is True
    [row] = [r for r in session.open_rows(s) if r.kind == session.REVIEW]
    assert s.state.queued[session.row_key(row)][claude_job.LOGIN_HELD] is True
    hold = waits.claude_hold(s, session.now())
    assert hold is not None and hold.reason == "Claude's login has expired"
    login.works = True
    fake_clock[0] += timedelta(minutes=5)
    waits.check_login(s)
    [row] = [r for r in session.open_rows(s) if r.kind == session.REVIEW]
    assert (
        row.not_before is None and claude_job.LOGIN_HELD not in s.state.queued[session.row_key(row)]
    )
    assert waits.claude_hold(s, session.now()) is None


def test_a_restart_on_a_login_still_out_holds_the_ticket_again_and_says_nothing_new(
    repo, fake_model, fake_clock, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    first = runs.open_session(_config(repo))
    _picks(first)
    runs.close_session(first)

    second = runs.open_session(_config(repo))
    assert _state(repo).parked["m1-01-lead"][session.RETRY] is True  # a restart tries it at once
    _picks(second)
    assert login.jobs == ["lead-ticket", "probe"]  # the probe goes first, and holds it again
    entry = _state(repo).parked["m1-01-lead"]
    assert session.RETRY not in entry and entry[claude_job.LOGIN_HELD] is True
    assert len(_login_items(repo)) == 1 and len(login.told) == 1


def test_a_restart_after_logging_in_clears_the_item_and_runs_the_ticket(
    repo, fake_model, fake_clock, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    first = runs.open_session(_config(repo))
    _picks(first)
    runs.close_session(first)

    login.works = True
    _picks(runs.open_session(_config(repo)))  # at once: the owner may have just logged in
    assert login.jobs == ["lead-ticket", "probe", "lead-ticket"]
    [item] = _login_items(repo)
    assert item["resolved"] is not None


def test_the_login_is_the_machines_so_another_projects_item_stands_for_this_one(
    repo, fake_model, fake_clock, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    login = _Login(monkeypatch)
    conn = metrics.open_db(_config(repo).metrics_db)
    other = metrics.upsert_project(conn, "other", repo="/elsewhere")
    metrics.upsert_owner_item(
        conn, other, claude_job.LOGIN_KIND, "claude", text=LOGIN_TEXT, command="", created="2026"
    )
    conn.commit()
    conn.close()
    s = runs.open_session(_config(repo))
    assert s.db is not None
    waits.check_login(s)  # the first pick asks: the other project's item says it's out
    assert login.jobs == ["probe"]
    fake_clock[0] += timedelta(minutes=5)
    _picks(s)
    assert login.jobs == ["probe", "probe", "lead-ticket"]
    [item] = _login_items(repo)
    assert item["project_id"] == other and item["resolved"] is None
    assert login.told == []

    login.works = True
    fake_clock[0] += timedelta(minutes=5)
    waits.check_login(s)
    [item] = _login_items(repo)
    assert item["resolved"] is not None  # whichever project's probe passes clears it
