"""The runner's reviews short of the milestone review (`runner/review_job.py`): the checkpoint
and its stand-in, the pre-review, findings, the merges a review covers, and fix tickets."""

import json
import re
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from runner import claude, dispatch, loop, metrics, milestone, review_job, runs, session, waits
from runner.agents import JobResult, Reading, Refusal
from runner.claude import ClaudeJob, TransientError, UsageLimited
from runner.config import Config
from runner.gates import GateResult
from runner.report import TaskRecord
from runner.review import Finding
from runner.review_job import fix_ticket, fix_tickets
from runner.state import State, load_state, save_state
from runner.tasks import parse_task
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_developer_job import _routed
from tests.runner.test_lead_job import _lead_sessions
from tests.runner.test_loop import (
    COPILOT,
    FIVE_RESETS,
    LOOK,
    ROLES,
    _add_bug,
    _add_task,
    _claude_at,
    _config,
    _earlier_run,
    _fake_copilot,
    _implement,
    _job_of,
    _queue,
    _readings_at,
    _rows,
    _run,
    _state,
    _ticket_in,
)
from tests.runner.test_milestone import REVIEW_DOC, _milestone_repo
from tests.runner.test_waits import _claude_developer, _with_sonnet


def _pre_review_session(repo: Path):
    roles = {**ROLES, "checkpoint-stand-in": (COPILOT.id,)}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    s = runs.open_session(replace(_config(repo), agents=agents, roles=roles))
    (repo / "coucou" / "secret.py").write_text("SECRET = 1\n")
    done = repo / ".softfield" / "tasks" / "done"
    write_task(done, "m1-01-thing")
    # a fix of a fix: its own fix would be the lead's
    write_task(done, "m1-02-fix-thing")
    text = (
        (done / "m1-02-fix-thing.md")
        .read_text()
        .replace("depends_on:", "finding: m1-C1-1\ndepends_on:")
    )
    (done / "m1-02-fix-thing.md").write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "done tickets")
    return s


def _pre_finding(summary: str, **over: object) -> dict[str, object]:
    return {
        **SHADOW_FINDING,
        "severity": "should-fix",
        "file": "coucou/thing.py",
        "summary": summary,
        "ticket": "m1-01-thing",
        **over,
    }


def test_a_pre_review_files_developer_fixes_and_records_its_findings(repo, fake_clock, monkeypatch):
    """ADR 51: Copilot reads a finished milestone; each finding that isn't a nit is a fix."""
    s = _pre_review_session(repo)
    findings = [
        _pre_finding("Thing is a stub"),
        _pre_finding("Thing has no test of 42"),
        _pre_finding("A nit", severity="nit"),
    ]
    # its ticket's merge, then another milestone's merged in between (f285 review)
    for path, ticket in (("coucou/built.py", "m1-01-thing"), ("coucou/other.py", "m2-01-other")):
        (repo / path).write_text("X = 1\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", f"{ticket}: built\n\nTask: {ticket}")
    answer = json.dumps({"findings": findings})
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text=answer, duration_s=1.0))
    before = list(s.state.unchecked)
    assert review_job.pre_review(s, "m1") is True
    [spec] = specs
    assert spec.role == "pre-review" and spec.read_only
    assert "m1-01-thing (.softfield/tasks/done/m1-01-thing.md)" in spec.prompt
    assert ".softfield/cards/m1.md" in spec.prompt
    assert "merges changed: coucou/built.py\n" in spec.prompt  # its own merge's files only
    [fix] = sorted((repo / ".softfield" / "tasks" / "ready").glob("m1-*.md"))
    drafted = parse_task(fix, 150)
    assert drafted.agent == "developer" and drafted.files == ("coucou/thing.py",)
    [job] = [j for j in _rows(repo, "jobs") if j["role"] == "pre-review"]
    found = {f["key"]: f for f in _rows(repo, "findings")}
    assert set(found) == {f"m1-P{job['id']}-{n}" for n in (1, 2, 3)}
    assert [found[f"m1-P{job['id']}-{n}"]["route"] for n in (1, 2, 3)] == [
        "local",
        "local",
        "backlog",
    ]
    # F312 D1: the short key, and the stand-in names itself only
    assert git(repo, "log", "-1", "--format=%s").strip() == f"pre-review of M1 (by {job['agent']})"
    assert "Co-Authored-By: " in git(repo, "log", "-1", "--format=%b")  # F312 D3
    assert git(repo, "status", "--porcelain") == ""
    assert s.state.unchecked == before


def test_a_pre_review_never_files_the_leads_work(repo, fake_clock, monkeypatch):
    """ADR 51 item 3: a protected file, or a fix of a fix, files nothing: recorded as a report."""
    s = _pre_review_session(repo)
    answer = json.dumps(
        {
            "findings": [
                # Copilot's own route is overruled: nothing was filed (D4)
                _pre_finding("Secret leaks", file="coucou/secret.py", route="local"),
                _pre_finding("Fix is wrong", ticket="m1-02-fix-thing"),
            ]
        }
    )
    _fake_copilot(monkeypatch, JobResult(ok=True, text=answer, duration_s=1.0))
    assert review_job.pre_review(s, "m1") is True
    assert list((repo / ".softfield" / "tasks" / "ready").glob("m1-*.md")) == []
    assert {f["route"] for f in _rows(repo, "findings")} == {"report"}
    assert len(_rows(repo, "findings")) == 2
    assert git(repo, "status", "--porcelain") == ""


def test_a_failed_pre_review_writes_nothing(repo, fake_clock, monkeypatch):
    s = _pre_review_session(repo)
    _fake_copilot(monkeypatch, JobResult(ok=False, text="boom", duration_s=1.0))
    head = git(repo, "rev-parse", "HEAD")
    assert review_job.pre_review(s, "m1") is False
    assert list((repo / ".softfield" / "tasks" / "ready").glob("m1-*.md")) == []
    assert _rows(repo, "findings") == []
    assert git(repo, "rev-parse", "HEAD") == head


def _merge_of(repo: Path, ticket: str) -> None:
    git(repo, "commit", "-q", "--allow-empty", "-m", f"{ticket}: built\n\nTask: {ticket}")


def _pick(s, passed, *, limited: bool = True, monkeypatch=None):
    monkeypatch.setattr(waits, "_held_at_the_limit", lambda w, at: "out" if limited else None)
    return review_job.pre_review_pick(s.repo, s.state, dispatch.Windows(), session.now(), passed)


def test_a_pre_review_goes_to_the_first_due_milestone_when_claude_is_at_its_limit(
    repo, fake_clock, monkeypatch
):
    """ADR 51 items 2 and 4: only at Claude's real limit, and never with no database."""
    s = _pre_review_session(repo)
    assert _pick(s, {}, monkeypatch=monkeypatch) == "m1"
    assert _pick(s, {}, limited=False, monkeypatch=monkeypatch) is None
    assert _pick(s, None, monkeypatch=monkeypatch) is None
    runs.close_session(s)


def test_a_milestone_with_three_pre_reviews_or_no_merge_since_gets_none(
    repo, fake_clock, monkeypatch
):
    s = _pre_review_session(repo)
    _merge_of(repo, "m1-01-thing")
    long_ago = datetime(2000, 1, 1, tzinfo=UTC).isoformat()
    later = datetime(2999, 1, 1, tzinfo=UTC).isoformat()
    assert _pick(s, {"m1": [long_ago]}, monkeypatch=monkeypatch) == "m1"  # a merge since
    assert _pick(s, {"m1": [later]}, monkeypatch=monkeypatch) is None  # no merge since
    assert _pick(s, {"m1": [long_ago] * 3}, monkeypatch=monkeypatch) is None  # three already
    runs.close_session(s)


def test_the_passed_pre_reviews_are_counted_from_the_jobs(repo, fake_clock):
    s = _pre_review_session(repo)
    assert s.db is not None and s.project_id is not None
    for attempt, outcome in enumerate(("passed", "failed", "passed"), start=1):
        job = session.record_start(s, None, "m1", "pre-review", "copilot-auto", attempt=attempt)
        assert job is not None
        metrics.finish_job(s.db, job, ended=session.now().isoformat(), outcome=outcome)
    other = session.record_start(s, None, "m1", "checkpoint", "copilot-auto")
    assert other is not None
    metrics.finish_job(s.db, other, ended=session.now().isoformat(), outcome="passed")
    found = metrics.passed_pre_reviews(s.db, s.project_id)
    assert len(found) == 1 and len(next(iter(found.values()))) == 2
    runs.close_session(s)


def test_the_idle_turn_runs_the_pre_review_the_pick_names(repo, fake_clock, monkeypatch):
    s = _pre_review_session(repo)
    monkeypatch.setattr(waits, "_held_at_the_limit", lambda w, at: "out")
    ran: list[str] = []

    def fake(answer: bool) -> Callable[[session.Session, str], bool]:
        def run(s: session.Session, key: str) -> bool:
            ran.append(key)
            return answer

        return run

    monkeypatch.setattr(review_job, "pre_review", fake(True))
    assert review_job._pre_review_turn(s) is True and ran == ["m1"]
    monkeypatch.setattr(review_job, "pre_review", fake(False))
    assert review_job._pre_review_turn(s) is False and ran == ["m1", "m1"]
    assert review_job._pre_review_turn(s) is False  # a failed one waits an hour before another
    assert ran == ["m1", "m1"]
    runs.close_session(s)


def test_a_checkpoints_finding_belongs_to_the_milestone_of_the_ticket_at_fault(repo):
    """f8 review: a checkpoint run under F9's key filed F8's findings there, so F8's review
    saw none. A finding on a ticket with no row stays the checkpoint's; a review's always do."""
    s = runs.open_session(_config(repo))
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        pid = s.project_id
        assert pid is not None
        other = metrics.upsert_milestone(conn, pid, "m2")
        metrics.upsert_ticket(conn, pid, "m2-01-elsewhere", milestone_id=other)
        conn.commit()
    finally:
        conn.close()
    elsewhere = Finding("1", "should-fix", "local", "Wrong", ticket="m2-01-elsewhere")
    unknown = Finding("2", "should-fix", "local", "Also wrong", ticket="m9-01-gone")
    review_job.record_findings(s, "m1", [elsewhere, unknown], "claude", "m1-C7-", by_ticket=True)
    review_job.record_findings(s, "m1", [replace(elsewhere, id="F1")], "claude", "m1-")
    keys = {m["id"]: m["key"] for m in _rows(repo, "milestones")}
    found = {f["key"]: keys[f["milestone_id"]] for f in _rows(repo, "findings")}
    assert found == {"m1-C7-1": "m2", "m1-C7-2": "m1", "m1-F1": "m1"}


# --- ADR 38: no checkpoint on merges the milestone's review reads ---------------------------


def _merged(s: session.Session, task_id: str) -> None:
    """A developer merge of ``task_id`` (already in done/), as ``_merge`` lists it."""
    s.state.unchecked.append(f"{task_id} abc123 local-m")
    task = type("T", (), {"agent": "developer", "milestone": task_id.split("-")[0]})()
    review_job.note_merge(s, task, TaskRecord(id=task_id, milestone=task.milestone, result="done"))


def test_a_queued_checkpoint_whose_merges_the_review_reads_runs_no_job(repo, fake_lead, capsys):
    _, jobs = fake_lead
    for n in (1, 2):
        _ticket_in(repo, "done", f"f9-0{n}-done")
    _ticket_in(repo, "ready", "f9-03-last")
    s = runs.open_session(_config(repo))
    _merged(s, "f9-01-done")
    _merged(s, "f9-02-done")  # the count reaches 2: a checkpoint is queued
    row = session.find_row(s, session.CHECKPOINT)
    assert row is not None
    path = repo / ".softfield" / "tasks"
    (path / "ready" / "f9-03-last.md").rename(path / "done" / "f9-03-last.md")  # the last merge
    loop.run_queued(s, row, escalate=False)
    assert jobs == [] and s.state.unchecked == []
    assert session.find_row(s, session.CHECKPOINT) is None
    assert "no checkpoint: F9's review reads f9-01-done, f9-02-done" in capsys.readouterr().out
    loop._queue_due_review(s)
    review = session.find_row(s, session.REVIEW)
    assert review is not None and review.subject == "f9"
    runs.close_session(s)


def _finish(repo: Path, task_id: str) -> None:
    """The ticket waiting in ready/ reaches done/."""
    tasks = repo / ".softfield" / "tasks"
    (tasks / "ready" / f"{task_id}.md").rename(tasks / "done" / f"{task_id}.md")


def test_the_last_merge_of_a_milestone_queues_no_checkpoint(repo):
    _ticket_in(repo, "done", "f9-01-first")
    _ticket_in(repo, "ready", "f9-02-last")
    s = runs.open_session(_config(repo))
    _merged(s, "f9-01-first")  # still building: one merge, below the count
    assert s.state.unchecked == ["f9-01-first abc123 local-m"]
    _finish(repo, "f9-02-last")
    _merged(s, "f9-02-last")
    assert session.find_row(s, session.CHECKPOINT) is None
    assert s.state.unchecked == []
    runs.close_session(s)


def test_a_lead_ticket_completing_the_milestone_drops_its_unchecked_merge(repo):
    """Else the checkpoint after the next milestone's merge reads what the review has read."""
    _ticket_in(repo, "done", "f9-01-first")
    _ticket_in(repo, "ready", "f9-02-lead")
    s = runs.open_session(_config(repo))
    _merged(s, "f9-01-first")
    _finish(repo, "f9-02-lead")
    lead = type("T", (), {"agent": "lead", "milestone": "f9"})()
    review_job.note_merge(s, lead, TaskRecord(id="f9-02-lead", milestone="f9", result="done"))
    assert s.state.unchecked == []
    runs.close_session(s)


def test_a_state_file_from_before_adr_53_loads_without_its_recheck(tmp_path):
    """ADR 53 item 3: the re-check is gone; an older file's `recheck` and `recheck_filed`
    are dropped, its unchecked merges kept."""
    path = tmp_path / "state.json"
    path.write_text(
        json.dumps(
            {
                "unchecked": ["f9-01-first abc123 local-m"],
                "recheck": ["f8-01-first def456 copilot"],
                "recheck_filed": [["f8-01-first", "a.py"]],
            }
        ),
        encoding="utf-8",
    )
    state = load_state(path)
    assert state.unchecked == ["f9-01-first abc123 local-m"]
    assert not hasattr(state, "recheck") and not hasattr(state, "recheck_filed")
    save_state(state, path)
    assert "recheck" not in path.read_text(encoding="utf-8")


def test_a_checkpoint_reason_names_only_the_unchecked_merges():
    state = State(unchecked=["m1-01-a abc local-m", "m1-02-b def local-m"])
    assert session.checkpoint_reason(state) == "after m1-01-a and m1-02-b merged"
    assert session.checkpoint_reason(State()) == ""


def test_a_parked_checkpoint_left_with_nothing_leaves_no_session_to_resume(repo):
    """The next checkpoint, on other merges, must start afresh: not carry on this one's."""
    _ticket_in(repo, "done", "f9-01-first")
    s = runs.open_session(_config(repo))
    key = session.job_key(session.CHECKPOINT, session.CHECKPOINT)
    s.state.interrupted[key] = {"session_id": "old", "branch": "", "cause": "limit"}
    _merged(s, "f9-01-first")
    assert s.state.unchecked == [] and key not in s.state.interrupted
    runs.close_session(s)


def test_the_fixes_of_a_reviews_last_round_keep_their_checkpoint(repo, capsys):
    """No round follows it, so nothing else would read them, however due the milestone looks."""
    _ticket_in(repo, "done", "f9-01-fix")
    _ticket_in(repo, "ready", "f9-02-fix")
    s = runs.open_session(_config(repo))
    s.last_round = "f9"
    _merged(s, "f9-01-fix")
    _finish(repo, "f9-02-fix")
    _merged(s, "f9-02-fix")
    row = session.find_row(s, session.CHECKPOINT)
    assert row is not None and row.reason == "after f9-01-fix and f9-02-fix merged"
    assert "no checkpoint" not in capsys.readouterr().out
    runs.close_session(s)


def test_a_merge_of_another_milestone_still_building_keeps_its_checkpoint_count(repo):
    _ticket_in(repo, "done", "f10-01-first")
    _ticket_in(repo, "ready", "f10-02-next")
    s = runs.open_session(_config(repo))
    _merged(s, "f10-01-first")
    _ticket_in(repo, "done", "f9-01-only")
    _merged(s, "f9-01-only")  # f9 is complete: its review reads this one
    assert session.find_row(s, session.CHECKPOINT) is None
    assert s.state.unchecked == ["f10-01-first abc123 local-m"]
    runs.close_session(s)


def test_a_fix_merged_while_the_review_is_stopped_at_restart_queues_no_checkpoint(repo):
    _ticket_in(repo, "done", "f9-01-first")
    _ticket_in(repo, "done", "f9-03-fix")
    _ticket_in(repo, "ready", "f9-04-waits")  # the milestone is not due: only the stop covers it
    s = runs.open_session(_config(repo))
    s.state.review_stop["f9"] = "restart"
    _merged(s, "f9-01-first")
    _merged(s, "f9-03-fix")
    assert session.find_row(s, session.CHECKPOINT) is None
    assert s.state.unchecked == []
    runs.close_session(s)


def test_a_fix_merged_between_two_review_rounds_queues_no_checkpoint(repo):
    """F191 D7, ADR 38: the review's next round reads it."""
    _ticket_in(repo, "done", "f9-01-first")
    _ticket_in(repo, "done", "f9-03-fix")
    _ticket_in(repo, "ready", "f9-04-fix")  # the milestone is not due: being reviewed covers it
    s = runs.open_session(_config(repo))
    s.state.review_counts["f9"] = [3]
    _merged(s, "f9-01-first")
    _merged(s, "f9-03-fix")
    assert session.find_row(s, session.CHECKPOINT) is None
    assert s.state.unchecked == []
    runs.close_session(s)


def test_a_cards_last_merge_with_no_round_to_read_it_queues_its_checkpoint_at_once(repo):
    """bug-65: F290's review had stopped, so its last fix f290-09 would have waited for another
    card's merge before a checkpoint read it, while the desk offered its sign-off."""
    _ticket_in(repo, "done", "f9-01-first")
    _ticket_in(repo, "ready", "f9-09-fix")
    s = runs.open_session(_config(repo))
    s.state.review_counts["f9"] = [1]
    s.state.review_stop["f9"] = "review round cap (3) reached"
    _finish(repo, "f9-09-fix")
    _merged(s, "f9-09-fix")
    row = session.find_row(s, session.CHECKPOINT)
    assert row is not None and row.reason == "after f9-09-fix merged"
    runs.close_session(s)


def test_a_lead_ticket_finishing_a_stopped_card_queues_the_checkpoint_of_its_fix(repo):
    _ticket_in(repo, "done", "f9-08-fix")
    _ticket_in(repo, "ready", "f9-09-lead")
    s = runs.open_session(_config(repo))
    s.state.review_counts["f9"] = [1]
    s.state.review_stop["f9"] = "findings did not decrease (1 -> 1)"
    _merged(s, "f9-08-fix")
    assert session.find_row(s, session.CHECKPOINT) is None  # f9-09 still to come
    _finish(repo, "f9-09-lead")
    lead = type("T", (), {"agent": "lead", "milestone": "f9"})()
    review_job.note_merge(s, lead, TaskRecord(id="f9-09-lead", milestone="f9", result="done"))
    row = session.find_row(s, session.CHECKPOINT)
    assert row is not None and row.reason == "after f9-08-fix merged"
    runs.close_session(s)


def test_another_cards_lone_merge_still_waits_for_the_count(repo):
    _ticket_in(repo, "done", "f9-01-first")
    _ticket_in(repo, "ready", "f9-02-next")
    _ticket_in(repo, "done", "f10-01-fix")
    s = runs.open_session(_config(repo))
    s.state.review_counts["f10"] = [1]
    s.state.review_stop["f10"] = "review round cap (3) reached"
    _merged(s, "f9-01-first")
    assert session.find_row(s, session.CHECKPOINT) is None
    assert s.state.unchecked == ["f9-01-first abc123 local-m"]
    runs.close_session(s)


def test_two_merges_of_a_milestone_still_building_queue_a_checkpoint(repo):
    for n in (1, 2):
        _ticket_in(repo, "done", f"f9-0{n}-done")
    _ticket_in(repo, "ready", "f9-03-next")
    s = runs.open_session(_config(repo))
    _merged(s, "f9-01-done")
    _merged(s, "f9-02-done")
    row = session.find_row(s, session.CHECKPOINT)
    assert row is not None and row.reason == "after f9-01-done and f9-02-done merged"
    runs.close_session(s)


# --- F329 D3: the checkpoint row names a card it reads -------------------------------------


def _card(repo: Path, key: str, *, lane: bool) -> None:
    mark = " · **Fast lane:** yes" if lane else ""
    path = repo / ".softfield" / "cards" / f"{key}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# Milestone {key.upper()}: a card\n\n> **State:** building{mark}\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"{key}'s card")


def _building(repo: Path, *done: str) -> None:
    """Each card of ``done`` keeps a ticket in ready/, so none of them is due for review."""
    for ticket in done:
        _ticket_in(repo, "done", ticket)
    for key in dict.fromkeys(t.split("-")[0] for t in done):
        _ticket_in(repo, "ready", f"{key}-99-later")


def test_a_checkpoint_is_named_after_the_card_of_its_oldest_merge(repo):
    """F329: row 1102 was named after the merge that queued it (F294's), not the ones it read."""
    _building(repo, "f10-01-first", "f9-01-first")
    s = runs.open_session(_config(repo))
    _merged(s, "f10-01-first")
    _merged(s, "f9-01-first")  # F9's merge queues it
    row = session.find_row(s, session.CHECKPOINT)
    assert row is not None and row.subject == "f10"
    assert s.state.queued[session.row_key(row)]["milestone"] == "f10"
    runs.close_session(s)


def test_a_checkpoint_on_a_lane_cards_merge_is_named_after_that_card_as_its_list_grows(repo):
    _building(repo, "f10-01-first", "f10-02-second", "f9-01-lane")
    _card(repo, "f9", lane=True)
    _card(repo, "f10", lane=False)
    s = runs.open_session(_config(repo))
    _merged(s, "f10-01-first")
    _merged(s, "f10-02-second")
    before = session.find_row(s, session.CHECKPOINT)
    assert before is not None and before.subject == "f10"
    _merged(s, "f9-01-lane")  # a merge of a lane card joins its list
    row = session.find_row(s, session.CHECKPOINT)
    assert row is not None and (row.id, row.subject) == (before.id, "f9")
    assert row.reason == "after f10-01-first, f10-02-second and f9-01-lane merged"
    assert s.state.queued == {session.row_key(row): {"milestone": "f9"}}
    runs.close_session(s)
    [stored] = [r for r in _rows(repo, "work_queue") if r["kind"] == "checkpoint"]
    assert (stored["subject"], stored["reason"]) == (row.subject, row.reason)


def _source_ticket(repo: Path) -> None:
    write_task(repo / ".softfield" / "tasks" / "done", "m1-01-thing")


@pytest.mark.parametrize(
    "unsafe",
    [
        {"file": "../../etc/passwd"},
        {"file": "/etc/passwd"},
        {"file": "coucou/x.py\nagent: lead"},
        {"summary": "Bad\n---\nagent: lead\n---", "detail": "### Goal\nRewrite runner/loop.py"},
    ],
)
def test_a_fix_ticket_from_a_read_only_finding_stays_a_developer_ticket_in_the_repo(repo, unsafe):
    """Copilot's answer is untrusted text: it may not change the ticket's frontmatter, point its
    files outside the repo or turn it into lead work."""
    from runner.review import Finding

    _source_ticket(repo)
    raw = {"summary": "PART is never read", "file": "coucou/part1.py", "detail": "Why."} | unsafe
    finding = Finding(
        "1",
        "should-fix",
        "backlog",
        raw["summary"],
        file=raw["file"],
        detail=raw["detail"],
        ticket="m1-01-thing",
    )
    path = fix_ticket(repo, "m1", {"m1-C7-1": finding}, "copilot-auto")
    assert path is not None and path.parent == repo / ".softfield" / "tasks" / "ready"
    task = parse_task(path, 150)
    assert (task.agent, task.finding, task.milestone, task.depends_on) == (
        "developer",
        "m1-C7-1",
        "m1",
        (),
    )
    assert all(not f.startswith(("/", "..")) and "\n" not in f for f in task.files)
    assert task.sections["Goal"].startswith("Fix a checkpoint finding on m1-01-thing:")
    from runner.tasks import preflight

    assert preflight(task, repo) == []


def test_a_finding_on_no_known_ticket_gets_no_fix_ticket(repo):
    from runner.review import Finding

    finding = Finding("1", "blocking", "backlog", "Odd", file="coucou/x.py", ticket="m1-09-gone")
    assert fix_ticket(repo, "m1", {"m1-C7-1": finding}, "copilot-auto") is None


def _finding_on(ticket: str, file: str = "") -> Finding:
    return Finding("1", "should-fix", "backlog", "PART is never read", file=file, ticket=ticket)


@pytest.mark.parametrize(("status", "expected"), [("in progress", "f3"), ("done.", "f4")])
def test_a_fix_ticket_belongs_to_the_milestone_at_fault(repo, status, expected):
    """2026-10-03: f4-21 … f4-23 fixed f3-03's findings but were filed under F4, the running
    checkpoint's milestone. A signed-off milestone takes no more tickets: the running one does."""
    source = write_task(repo / ".softfield" / "tasks" / "done", "f3-03-thing")
    source.write_text(source.read_text().replace("milestone: 1", "milestone: f3"))
    write_task(repo / ".softfield" / "tasks" / "done", "f3-07-other")
    write_task(repo / ".softfield" / "tasks" / "ready", "f4-12-mine")
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f3.md").write_text(f"# F3\n\n> **Status: {status}**\n")
    path = fix_ticket(repo, "f4", {"f4-C7-1": _finding_on("f3-03-thing")}, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    number = "08" if expected == "f3" else "13"
    assert (task.id, task.milestone) == (f"{expected}-{number}-fix-thing", expected)


@pytest.mark.parametrize(
    ("at_fault", "kind", "expected"),
    [
        ("f3-02-agent-notes", "code", "f3-08-fix-agent-notes"),
        ("f3-02-fix-restamp-been-and-undo", "test", "f3-08-fix-restamp-been-and-undo-tests"),
        ("f3-02-show-every-crate-on-the-belt", "code", "f3-08-fix-show-every-crate-on"),
    ],
)
def test_a_fix_ticket_is_named_by_the_ticket_at_fault(repo, at_fault, kind, expected):
    """F171 D4: f1-14-fix-the-been-test-does was named by the finding's first four words,
    cut mid-phrase. It is named by the ticket at fault: four words at most, `-tests` on a test
    fix."""
    source = write_task(repo / ".softfield" / "tasks" / "done", at_fault)
    source.write_text(source.read_text().replace("milestone: 1", "milestone: f3"))
    write_task(repo / ".softfield" / "tasks" / "done", "f3-07-other")
    finding = replace(_finding_on(at_fault), kind=kind)
    path = fix_ticket(repo, "f3", {"f3-C7-1": finding}, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    assert (task.id, path.stem) == (expected, expected)
    assert task.sections["Goal"].strip().endswith(": PART is never read")  # the finding, as before


def test_a_fix_ticket_on_a_bug_is_a_bug_with_no_area_and_no_priority(repo):
    """A bug's fix is a bug too (`bug-<nn>-…`, `milestone: bugs`), whatever milestone's
    checkpoint found it: bugs are never signed off. An old number or area on the bug isn't
    copied: the queue's list places the fix (ADR 45), and no ticket has an area (F133)."""
    source = write_task(repo / ".softfield" / "tasks" / "done", "bug-03-thing")
    source.write_text(
        source.read_text().replace(
            "milestone: 1\n", "milestone: bugs\narea: product\npriority: 7\n"
        )
    )
    write_task(repo / ".softfield" / "tasks" / "ready", "f4-12-mine")
    (repo / ".softfield" / "order.txt").write_text("f4\n")
    path = fix_ticket(repo, "f4", {"f4-C7-1": _finding_on("bug-03-thing")}, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    assert (task.id, task.milestone) == ("bug-04-fix-thing", "bugs")
    assert "priority:" not in path.read_text() and "area:" not in path.read_text()
    from runner.tasks import preflight

    assert preflight(task, repo) == []


def test_a_fix_ticket_on_a_feature_ticket_drops_its_old_priority(repo):
    """F173: a done feature ticket may still carry a `priority:` from before; its fix runs in
    the card's place, so it gets none and passes pre-flight."""
    source = write_task(repo / ".softfield" / "tasks" / "done", "f4-03-thing")
    source.write_text(source.read_text().replace("milestone: 1\n", "milestone: f4\npriority: 3\n"))
    write_task(repo / ".softfield" / "tasks" / "ready", "f4-12-mine")
    path = fix_ticket(repo, "f4", {"f4-C7-1": _finding_on("f4-03-thing")}, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    assert task.milestone == "f4"
    assert "priority:" not in path.read_text()
    from runner.tasks import preflight

    assert preflight(task, repo) == []


def test_a_fix_ticket_on_a_fix_ticket_is_the_leads(repo):
    """f68-08: a ticket at fault with `finding:` was a fix; one without stays a developer's."""
    done = repo / ".softfield" / "tasks" / "done"
    fixed = write_task(done, "f4-03-fixed")
    fixed.write_text(
        fixed.read_text().replace("milestone: 1\n", "milestone: f4\nfinding: f4-C1-1\n")
    )
    plain = write_task(done, "f4-04-plain")
    plain.write_text(plain.read_text().replace("milestone: 1\n", "milestone: f4\n"))
    write_task(repo / ".softfield" / "tasks" / "ready", "f4-12-mine")
    path = fix_ticket(repo, "f4", {"f4-C7-1": _finding_on("f4-03-fixed")}, "copilot-auto")
    assert path is not None and parse_task(path, 150).agent == "lead"
    path = fix_ticket(repo, "f4", {"f4-C7-2": _finding_on("f4-04-plain")}, "copilot-auto")
    assert path is not None and parse_task(path, 150).agent == "developer"


def test_a_fix_ticket_drops_the_repo_name_from_the_findings_path(repo):
    """2026-10-03: f4-25 … f4-29 named `coucou/factory_dashboard/…`, the repo's own name first."""
    (repo / "factory_dashboard").mkdir()
    (repo / "factory_dashboard" / "x.py").write_text("")
    _source_ticket(repo)
    finding = _finding_on("m1-01-thing", f"{repo.name}/factory_dashboard/x.py")
    path = fix_ticket(repo, "m1", {"m1-C7-1": finding}, "copilot-auto")
    assert path is not None
    assert parse_task(path, 150).files == ("factory_dashboard/x.py",)


def test_a_fix_ticket_on_a_missing_path_takes_the_tickets_files_and_names_the_path(repo):
    _source_ticket(repo)
    finding = _finding_on("m1-01-thing", "factory_dashboard/gone.py")
    path = fix_ticket(repo, "m1", {"m1-C7-1": finding}, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    assert task.files == ("coucou/thing.py",)
    assert '"factory_dashboard/gone.py"' in task.sections["Context"]
    from runner.tasks import preflight

    assert preflight(task, repo) == []


def _kind_finding(n: int, kind: str, file: str, summary: str) -> Finding:
    detail = f"Detail {n}: {summary.lower()}."
    return Finding(
        str(n),
        "should-fix",
        "backlog",
        summary,
        file=file,
        detail=detail,
        ticket="m1-01-thing",
        kind=kind,
    )


def test_three_weak_tests_and_one_bug_on_one_ticket_give_two_tickets(repo):
    """f8-09: Copilot's two checkpoints filed seven tickets, five about one weak assertion
    each. One ticket per merged ticket and kind of fix, every finding quoted in it."""
    from runner.tasks import preflight

    _source_ticket(repo)
    test = "tests/unit/test_thing.py"
    findings = {
        "m1-C7-1": _kind_finding(1, "test", test, "Checks presence"),
        "m1-C7-2": _kind_finding(2, "code", "coucou/thing.py", "Raises"),
        "m1-C7-3": _kind_finding(3, "test", test, "Never checks the count"),
        "m1-C7-4": _kind_finding(4, "test", "", "Mocks the page"),
        "m1-C7-5": replace(_kind_finding(5, "test", test, "A nit"), severity="nit"),
    }
    paths = fix_tickets(repo, "m1", findings, "copilot-auto")
    assert set(paths) == {"m1-C7-1", "m1-C7-2", "m1-C7-3", "m1-C7-4"}  # never the nit
    tests_path, code_path = paths["m1-C7-1"], paths["m1-C7-2"]
    assert paths["m1-C7-3"] == paths["m1-C7-4"] == tests_path != code_path
    assert sorted(p.name for p in (repo / ".softfield" / "tasks" / "ready").glob("*.md")) == sorted(
        [tests_path.name, code_path.name]
    )
    tests = parse_task(tests_path, 150)
    assert (tests.tests_only, tests.agent, tests.files) == (True, "developer", (test,))
    assert tests.tests == (test,)
    assert tests.finding == "m1-C7-1, m1-C7-3, m1-C7-4"
    for n in (1, 3, 4):
        assert f"> Detail {n}:" in tests.sections["Finding"]
    assert "Detail 2" not in tests.sections["Finding"] and "A nit" not in tests_path.read_text()
    assert "fail without the change" not in tests.sections["Done when"]
    assert preflight(tests, repo) == []
    code = parse_task(code_path, 150)
    assert (code.tests_only, code.files, code.finding) == (False, ("coucou/thing.py",), "m1-C7-2")
    assert "> Detail 2:" in code.sections["Finding"]
    assert "fail without the change" in code.sections["Done when"]
    assert preflight(code, repo) == []


def test_a_test_finding_on_a_code_file_takes_the_tickets_tests(repo):
    """A test-only ticket's `files:` are tests, whatever path the finding named."""
    _source_ticket(repo)
    finding = _kind_finding(1, "test", "coucou/thing.py", "Weak")
    path = fix_ticket(repo, "m1", {"m1-C7-1": finding}, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    assert (task.tests_only, task.files) == (True, ("tests/unit/test_thing.py",))


def test_a_code_finding_on_a_tests_only_ticket_gives_a_tests_only_fix(repo):
    """f317-03: a `code` finding on f317-02, a tests-only refactor, filed a fix that listed only
    tests without `tests_only`, and pre-flight refused it before any attempt."""
    from runner.tasks import preflight

    source = write_task(repo / ".softfield" / "tasks" / "done", "m1-01-thing")
    source.write_text(
        source.read_text().replace(
            "files:\n  - coucou/thing.py\n",
            "tests_only: true\nfiles:\n  - tests/unit/test_thing.py\n",
        )
    )
    test = "tests/unit/test_thing.py"
    path = fix_ticket(repo, "m1", {"m1-C7-1": _kind_finding(1, "code", test, "Copies remain")}, "x")
    assert path is not None
    task = parse_task(path, 150)
    assert (task.tests_only, task.files) == (True, (test,))
    assert "It changes only tests" in task.sections["Context"]
    assert "found the code right" not in task.sections["Context"]
    assert preflight(task, repo) == []


@pytest.mark.parametrize("file", ["tests/unit/test_thing.py", "tests/conftest.py"])
def test_a_code_finding_on_a_test_file_gives_a_tests_only_fix(repo, file):
    """F330 D1-D3: the files decide, not the kind (f317-03)."""
    from runner.tasks import preflight

    _source_ticket(repo)
    (repo / "tests" / "conftest.py").write_text("")
    finding = _kind_finding(1, "code", file, "Copies remain")
    path = fix_ticket(repo, "m1", {"m1-C7-1": finding}, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    assert (task.tests_only, task.agent, task.files) == (True, "developer", (file,))
    assert task.id.endswith("-tests")
    assert task.sections["Goal"].startswith("Fix a checkpoint finding on m1-01-thing's tests:")
    context, done = task.sections["Context"], task.sections["Done when"]
    assert "It changes only tests: they pass on main's code, before and after." in context
    assert "found the code right" not in context
    assert "what each finding describes no longer holds" in done
    assert "fail without the change" not in done
    assert preflight(task, repo) == []


def test_a_missing_path_on_a_ticket_of_only_tests_gives_a_tests_only_fix(repo):
    """F330 D1: the fallback to the ticket at fault's files counts too."""
    from runner.tasks import preflight

    source = write_task(repo / ".softfield" / "tasks" / "done", "m1-01-thing")
    source.write_text(
        source.read_text().replace("  - coucou/thing.py\n", "  - tests/unit/test_thing.py\n")
    )
    finding = _kind_finding(1, "code", "tests/unit/test_gone.py", "Copies remain")
    path = fix_ticket(repo, "m1", {"m1-C7-1": finding}, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    assert (task.tests_only, task.files) == (True, ("tests/unit/test_thing.py",))
    assert task.id.endswith("-tests")
    assert preflight(task, repo) == []


@pytest.mark.parametrize(
    "files", [("coucou/thing.py",), ("tests/unit/test_thing.py", "coucou/thing.py")]
)
def test_a_code_fix_with_a_file_outside_tests_stays_a_code_fix(repo, files):
    """One code file is enough: a developer on a `tests_only` ticket couldn't change it."""
    _source_ticket(repo)
    (repo / "coucou" / "thing.py").write_text("")
    findings = {
        f"m1-C7-{n}": _kind_finding(n, "code", file, "Raises") for n, file in enumerate(files, 1)
    }
    path = fix_ticket(repo, "m1", findings, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    assert (task.tests_only, task.files) == (False, files)
    assert not task.id.endswith("-tests")
    assert "changes only tests" not in task.sections["Context"]
    assert "fail without the change" in task.sections["Done when"]


@pytest.mark.parametrize("kind", ["test", "code"])
def test_a_tests_only_fix_lists_the_projects_own_test_file(repo, kind):
    """F121 D4: a test file outside `tests/` is a test-only ticket's to change, whatever the
    finding's kind (F330 D1)."""
    from runner.tasks import preflight

    (repo / ".softfield" / "project.toml").write_text('[checks]\ntest_files = ["src/*.test.js"]\n')
    (repo / "src").mkdir()
    for name in ("a.test.js", "b.test.js"):
        (repo / "src" / name).write_text("x\n")
    source = write_task(repo / ".softfield" / "tasks" / "done", "m1-01-thing")
    source.write_text(source.read_text().replace("tests/unit/test_thing.py", "src/a.test.js"))
    finding = _kind_finding(1, kind, "src/b.test.js", "Weak")
    path = fix_ticket(repo, "m1", {"m1-C7-1": finding}, "copilot-auto")
    assert path is not None
    task = parse_task(path, 150)
    assert (task.tests_only, task.files) == (True, ("src/b.test.js",))
    assert task.tests == ("src/b.test.js", "src/a.test.js")
    assert preflight(task, repo) == []


def test_the_stand_in_prompt_asks_for_the_kind_of_fix_with_a_real_example_path():
    """f4-25 … 29 copied the example `coucou/x.py` as a prefix: it is a real path now."""
    from runner import prompts

    prompt = prompts.CHECKPOINT_STAND_IN
    assert '"kind": "code" | "test"' in prompt
    assert "coucou/x.py" not in prompt
    [example] = re.findall(r'"file": "([^"]+)"', prompt)
    assert (Path(__file__).parents[2] / example).is_file()
    assert "one entry per merged ticket and kind" in prompt


# --- the owner's answers to review ideas, read by the next reviews (F357 D4) ---


def _ask(
    conn,
    kind: str,
    value: object,
    *,
    subject=None,
    result=None,
    project="coucou",
    at="2026-12-10T10:00:00+00:00",
) -> None:
    """A request as the dashboard writes it; open unless it has a ``result``."""
    pid = metrics.upsert_project(conn, project)
    row = metrics.add_request(conn, pid, kind, subject, json.dumps(value), at)
    if result is not None:
        metrics.finish_request(conn, row, at, result)


def _plant(conn, idea: str, text: str, result="planted .softfield/cards/f9-x.md", **over) -> None:
    _ask(conn, "plant", {"text": text, "from": idea, "area": "product"}, result=result, **over)


def _turn_down(conn, idea: str, text: str, why="", result="turned down", **over) -> None:
    value = {"text": text, "why": why}
    _ask(conn, "turn_down", value, subject=idea, result=result, **over)


@pytest.fixture
def answers_db(tmp_path):
    conn = metrics.open_db(tmp_path / "db.sqlite")
    yield conn
    conn.close()


def test_the_owners_answers_are_one_line_each_newest_first(answers_db):
    _plant(answers_db, "f302/1", "Edit a plant first. From F302's review.")
    _turn_down(answers_db, "f343/1", "Open the job from the tag.")
    _turn_down(answers_db, "f343/2", "A gate for untouched tests.", "not another\ngate")
    assert review_job.idea_answers(answers_db, "coucou").splitlines() == [
        '- f343/2, turned down: "not another gate" — A gate for untouched tests.',
        "- f343/1, turned down: no reason given — Open the job from the tag.",
        "- f302/1, planted: Edit a plant first.",
    ]


def test_an_idea_the_owner_reworded_is_planted_in_their_words(answers_db):
    """F357's review: `edited` is what the page sends with changed words (F299 D2)."""
    value = {"text": "A sharper idea.", "from": "f28/1", "edited": True}
    _ask(answers_db, "plant", value, result="planted .softfield/cards/f9-x.md")
    assert review_job.idea_answers(answers_db, "coucou") == (
        "- f28/1, planted in the owner's words: A sharper idea."
    )


def test_a_weekly_reports_closing_line_is_not_the_owners_words(answers_db):
    text = "Show the week.\nBy day. From the report of the week of 19 Oct."
    _plant(answers_db, "report-2026-10-19/1", text)
    assert review_job.idea_answers(answers_db, "coucou") == (
        "- report-2026-10-19/1, planted: Show the week. By day."
    )


def test_words_written_after_the_pages_line_are_kept_and_the_line_is_not(answers_db):
    _plant(answers_db, "f28/1", "A sharper idea.\n\nFrom F28's review...\n\nOr part of doctor?")
    assert review_job.idea_answers(answers_db, "coucou") == (
        "- f28/1, planted: A sharper idea. Or part of doctor?"
    )


def test_no_answer_says_none_yet(answers_db):
    _ask(answers_db, "plant", {"text": "My own idea"}, result="planted x.md")  # no `from`
    _ask(answers_db, "pause", None, result="paused")
    assert review_job.idea_answers(answers_db, "coucou") == "none yet"


def test_an_open_request_answers_and_a_refused_one_does_not(answers_db):
    _plant(answers_db, "f1/1", "Open plant", result=None)
    _turn_down(answers_db, "f1/2", "Open turn-down", result=None)
    _plant(answers_db, "f1/3", "Refused plant", result="no such area")
    _turn_down(answers_db, "f1/4", "Refused turn-down", result="a turn_down request is JSON")
    said = review_job.idea_answers(answers_db, "coucou")
    assert "Open plant" in said and "Open turn-down" in said
    assert "Refused" not in said


def test_the_latest_answer_to_an_idea_decides(answers_db):
    _turn_down(answers_db, "f1/1", "Planted after all", "later")
    _plant(answers_db, "f1/1", "Planted after all")
    _turn_down(answers_db, "f1/2", "Still down", "no")
    _plant(answers_db, "f1/2", "Still down", result="no such area")
    assert review_job.idea_answers(answers_db, "coucou").splitlines() == [
        '- f1/2, turned down: "no" — Still down',
        "- f1/1, planted: Planted after all",
    ]


def test_only_the_last_twenty_ideas_answered_on_the_project(answers_db):
    for n in range(1, 23):
        _turn_down(answers_db, f"f1/{n}", f"Idea {n}")
    _turn_down(answers_db, "f1/22", "Idea 22 again")  # one idea, one line
    _turn_down(answers_db, "f1/99", "Another project's", project="other")
    lines = review_job.idea_answers(answers_db, "coucou").splitlines()
    assert [line.split(",")[0] for line in lines] == [f"- f1/{n}" for n in range(22, 2, -1)]
    assert lines[0].endswith("Idea 22 again")


def test_a_weeks_turn_downs_are_every_projects_each_named(answers_db):
    """f357-04: an idea's id is unique in one project only."""
    _turn_down(answers_db, "f1/2", "Ours.", "too\nbig")
    _turn_down(answers_db, "f1/2", "Theirs.", project="other")
    _plant(answers_db, "f1/3", "A planted one")
    assert review_job.turned_down_in(answers_db, date(2026, 12, 7)) == [
        '- coucou, f1/2, turned down: "too big" — Ours.',
        "- other, f1/2, turned down: no reason given — Theirs.",
    ]


def test_an_idea_of_another_week_or_planted_since_is_not_the_weeks(answers_db):
    _turn_down(answers_db, "f1/1", "The week before", at="2026-12-02T10:00:00+00:00")
    _turn_down(answers_db, "f1/2", "The week after", at="2026-12-16T10:00:00+00:00")
    _turn_down(answers_db, "f1/3", "Planted after all")
    _plant(answers_db, "f1/3", "Planted after all", at="2026-12-20T10:00:00+00:00")
    _turn_down(answers_db, "f1/4", "Refused", result="a turn_down request is JSON")
    _turn_down(answers_db, "f1/5", "Still down")
    _plant(answers_db, "f1/5", "Still down", result="no such area")
    assert review_job.turned_down_in(answers_db, date(2026, 12, 7)) == [
        "- coucou, f1/5, turned down: no reason given — Still down"
    ]


def test_every_turn_down_of_the_week_is_listed_past_the_reviews_twenty(answers_db):
    for n in range(1, 26):
        _turn_down(answers_db, f"f1/{n}", f"Idea {n}")
    assert len(review_job.turned_down_in(answers_db, date(2026, 12, 7))) == 25


@pytest.mark.parametrize("zone", ["Pacific/Auckland", "America/Los_Angeles"])
def test_the_turn_downs_week_is_the_local_one(answers_db, monkeypatch, zone):
    # Sunday 6 Dec 20:00 UTC is Monday in Auckland and still Sunday in Los Angeles
    _turn_down(answers_db, "f1/1", "On the edge", at="2026-12-06T20:00:00+00:00")
    monkeypatch.setenv("TZ", zone)
    time.tzset()
    try:
        listed = review_job.turned_down_in(answers_db, date(2026, 12, 7))
    finally:
        monkeypatch.undo()
        time.tzset()
    assert len(listed) == (1 if zone == "Pacific/Auckland" else 0)


# --- who is steering: the week's new cards by who had the idea (F456) ---

WEEK = date(2026, 12, 7)
NEXT_WEEK = date(2026, 12, 14)


def _planted(conn, card: str, idea="", text="An idea.", *, edited=False, **over) -> None:
    """A plant that worked, on the card ``card``."""
    value: dict[str, object] = {"text": text}
    if idea:
        value["from"] = idea
    if edited:
        value["edited"] = True
    over.setdefault("result", f"planted .softfield/cards/{card}.md")
    _ask(conn, "plant", value, **over)


def test_the_weeks_new_cards_are_counted_by_who_had_the_idea(answers_db):
    _planted(answers_db, "f1-a")
    _planted(answers_db, "f2-b", result="planted .softfield/cards/f2-b.md, queued for the lead")
    _planted(answers_db, "f3-c", "f302/1")
    _planted(answers_db, "f4-d", "report-2026-11-30/1")
    _planted(answers_db, "f5-e", "projects")
    _ask(answers_db, "plant", None, subject="general/1", result="planted .softfield/cards/f6-f.md")
    found = review_job.steering(answers_db, ["coucou"], WEEK)
    assert (found.new, found.own) == (6, 2)
    assert found.suggested == {"review": 1, "report": 1, "projects": 1, "lead": 1}
    assert (found.clean_ups, found.clean_up_lines, found.edited, found.turned_down) == (0, 0, 0, 0)


def test_gathered_clean_up_lines_are_one_suggested_card_named_apart(answers_db):
    for n in (1, 2, 3):
        _planted(answers_db, "f7-clean-ups", f"f302/{n}", f"Simpler: drop {n}.")
    _planted(answers_db, "f7-clean-ups", "f303/1", "Simpler: x.", at="2026-12-15T10:00:00+00:00")
    found = review_job.steering(answers_db, ["coucou"], WEEK)
    assert (found.new, found.suggested) == (1, {"review": 1})
    assert (found.clean_ups, found.clean_up_lines) == (1, 3)
    later = review_job.steering(answers_db, ["coucou"], NEXT_WEEK)
    assert (later.new, later.clean_ups, later.clean_up_lines) == (0, 0, 0)


def test_a_plant_that_made_no_card_counts_for_nothing(answers_db):
    _planted(answers_db, "x", "f302/1", result="planted already: .softfield/cards/f1-a.md")
    _planted(answers_db, "x", "f302/2", edited=True, result="an idea's title can't set its card")
    _planted(answers_db, "x", result="cancelled by you")
    _ask(answers_db, "plant", {"text": "Waiting"})  # still open
    found = review_job.steering(answers_db, ["coucou"], WEEK)
    assert found == review_job.steering(answers_db, [], WEEK)
    assert (found.new, found.edited) == (0, 0)


def test_a_suggestion_the_owner_edited_counts_and_their_own_words_never_do(answers_db):
    _planted(answers_db, "f1-a", "f302/1", edited=True)
    _planted(answers_db, "f2-b", "projects", edited=True)
    _planted(answers_db, "f3-c", "f302/2")
    _planted(answers_db, "f4-d", edited=True)  # the owner's own
    assert review_job.steering(answers_db, ["coucou"], WEEK).edited == 2


def test_an_idea_turned_down_counts_in_its_week_unless_planted_since(answers_db):
    _turn_down(answers_db, "f1/1", "Down", at="2026-12-02T10:00:00+00:00")
    _turn_down(answers_db, "f1/2", "Down")
    _turn_down(answers_db, "f1/2", "Down", project="other")
    _turn_down(answers_db, "f1/3", "Planted after all")
    _planted(answers_db, "f9-x", "f1/3", "Planted after all")
    both = review_job.steering(answers_db, ["coucou", "other"], WEEK)
    assert (both.turned_down, both.new) == (2, 1)
    assert review_job.steering(answers_db, ["other"], WEEK).turned_down == 1
    assert review_job.steering(answers_db, ["coucou"], date(2026, 11, 30)).turned_down == 1


def test_each_projects_cards_are_its_own(answers_db):
    """Isolation: the same card path in two projects is two cards, and one project's count
    reads none of the other's."""
    _planted(answers_db, "f1-a")
    _planted(answers_db, "f1-a", "f302/1", project="other")
    assert review_job.steering(answers_db, ["coucou", "other"], WEEK).new == 2
    mine = review_job.steering(answers_db, ["coucou"], WEEK)
    assert (mine.new, mine.own, mine.suggested) == (1, 1, {})


@pytest.mark.parametrize(
    ("zone", "sunday", "monday"),
    [
        ("Pacific/Auckland", "2026-12-06T10:30:00+00:00", "2026-12-06T11:30:00+00:00"),
        ("America/Los_Angeles", "2026-12-07T07:30:00+00:00", "2026-12-07T00:30:00-08:00"),
    ],
)
def test_a_cards_week_is_the_local_one(answers_db, monkeypatch, zone, sunday, monday):
    _planted(answers_db, "f1-a", at=sunday)  # Sunday 23:30 local
    _planted(answers_db, "f2-b", "f302/1", at=monday)  # Monday 00:30 local
    monkeypatch.setenv("TZ", zone)
    time.tzset()
    try:
        before = review_job.steering(answers_db, ["coucou"], date(2026, 11, 30))
        after = review_job.steering(answers_db, ["coucou"], WEEK)
    finally:
        monkeypatch.undo()
        time.tzset()
    assert (before.new, before.own) == (1, 1)
    assert (after.new, after.own) == (1, 0)


def test_the_review_job_reads_the_answers_of_its_own_project_only(repo, monkeypatch):
    _milestone_repo(repo)
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        mine = _config(repo).project_name
        _turn_down(conn, "f1/1", "Ours", "keep {braces}", project=mine)
        _turn_down(conn, "f1/2", "Theirs", project="other")
    finally:
        conn.close()
    seen: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        seen.append(job.prompt)
        out = re.search(r"Write (\S+) as:", job.prompt)
        assert out
        (repo_ / out[1]).write_text(json.dumps({"findings": [], "stop": None}))
        (repo_ / ".softfield" / "reviews").mkdir(parents=True, exist_ok=True)
        (repo_ / ".softfield" / "reviews" / "m1.md").write_text(REVIEW_DOC)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    [said] = seen
    assert '- f1/1, turned down: "keep {braces}" — Ours' in said
    assert "Theirs" not in said


# --- the checkpoint and its stand-in, as the queue runs them --------------------------------


def test_a_checkpoint_runs_after_every_two_developer_merges(repo, fake_model, fake_lead):
    for n in (1, 2, 3):
        _add_task(repo, f"m1-0{n}-thing")
    script, jobs = fake_lead

    def change(n: int):
        def run(repo, prompt):
            (repo / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    def review(job, repo_):
        out = job.prompt.split("Write ", 1)[1].split(":", 1)[0]
        (repo_ / out).parent.mkdir(parents=True, exist_ok=True)
        (repo_ / out).write_text("Sound. Tightened m1-03.")

    fake_model.extend([change(1), change(2), change(3)])
    script.append(review)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"] * 3
    assert [j.kind for j in jobs] == ["checkpoint"]
    assert "m1-01-thing" in jobs[0].prompt and "m1-02-thing" in jobs[0].prompt
    assert "m1-03-thing" not in jobs[0].prompt
    assert jobs[0].model == "sonnet"
    # f1-36, f1-37: a checkpoint queued bare file names; its commit skips the hook, so it
    # must be able to run the pre-flight test itself.
    assert "Bash(uv run pytest:*)" in jobs[0].allowed_tools
    assert "Edit(.softfield/developer.md)" in jobs[0].allowed_tools  # ADR 14 item 1
    assert LOOK not in jobs[0].allowed_tools  # ADR 28 item 4: planner and review jobs only
    assert "Bash(softfield check-tickets:*)" in jobs[0].allowed_tools  # any project, not ours
    assert "softfield check-tickets <its files>" in jobs[0].prompt
    assert "Checkpoint: Sound. Tightened m1-03." in report.notes


def _checkpoint_files_a_fix(job, repo_):
    """Travel companion's f3-07: a checkpoint copied a fix ticket and put its finding's key in
    `milestone:`, and the runner stopped at its next pick on that ticket."""
    fix = write_task(repo_ / ".softfield" / "tasks" / "ready", "m1-03-fix")
    fix.write_text(fix.read_text().replace("milestone: 1\n", "milestone: m1-C12-2\n"))


@pytest.mark.parametrize("repaired", [True, False])
def test_a_ticket_the_checkpoint_wrote_failing_to_parse_gets_one_repair_turn(
    repo, fake_model, monkeypatch, repaired
):
    for n in (1, 2):
        _add_task(repo, f"m1-0{n}-thing")
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    script, calls = _lead_sessions(monkeypatch)

    def repair(job, repo_):
        if repaired:
            fix = repo_ / ".softfield" / "tasks" / "ready" / "m1-03-fix.md"
            fix.write_text(fix.read_text().replace("milestone: m1-C12-2", "milestone: 1"))

    def change(n: int):
        def run(repo_, prompt):
            (repo_ / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    fake_model.extend([change(1), change(2), *([change(3)] if repaired else [])])
    script.extend([_checkpoint_files_a_fix, repair])
    report = _run(repo)
    (_, _), (fix_turn, resumed) = calls
    assert (fix_turn.kind, resumed) == ("checkpoint", "s1")  # the checkpoint's own session
    assert "m1-C12-2" in fix_turn.prompt and "finding's key" in fix_turn.prompt
    assert "Edit(.softfield/tasks/ready/m1-03-fix.md)" in fix_turn.allowed_tools
    tasks = repo / ".softfield" / "tasks"
    if repaired:
        assert [t.result for t in report.tasks] == ["done", "done", "done"]
    else:
        assert [t.result for t in report.tasks] == ["done", "done"]
        assert "m1-C12-2" in (tasks / "blocked" / "m1-03-fix.md").read_text()
        assert not (tasks / "ready" / "m1-03-fix.md").exists()
    assert git(repo, "status", "--porcelain") == ""


def test_bug_tickets_run_under_runner_run_and_a_checkpoint_counts_them(repo, fake_model, fake_lead):
    """ADR 19 item 2: a bug is done when it merges. Its merges count towards a checkpoint like
    any developer merge, and no review of `bugs` ever stops the queue."""
    _add_bug(repo, "bug-01-thing")
    _add_bug(repo, "bug-02-other", area="product")
    script, jobs = fake_lead

    def change(n: int):
        def run(repo, prompt):
            (repo / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    def review(job, repo_):
        out = job.prompt.split("Write ", 1)[1].split(":", 1)[0]
        (repo_ / out).parent.mkdir(parents=True, exist_ok=True)
        (repo_ / out).write_text("Sound.")

    fake_model.extend([change(1), change(2)])
    script.append(review)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("bug-01-thing", "done"),
        ("bug-02-other", "done"),
    ]
    assert report.review is None
    assert [j.kind for j in jobs] == ["checkpoint"]
    assert "bug-01-thing" in jobs[0].prompt and "bug-02-other" in jobs[0].prompt
    tickets = {row["ticket"]: row for row in _rows(repo, "tickets")}
    assert (tickets["bug-01-thing"]["area"], tickets["bug-02-other"]["area"]) == (None, None)
    [bugs] = [
        m for m in _rows(repo, "milestones") if m["id"] == tickets["bug-01-thing"]["milestone_id"]
    ]
    assert bugs["key"] == "bugs"


def test_a_bug_without_an_area_passes_preflight_and_runs(repo, fake_model):
    path = write_task(repo / ".softfield" / "tasks" / "ready", "bug-01-thing")
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: bugs\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a bug")
    fake_model.append(_implement)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]


def _checkpoint_writes(text: str) -> Callable[[ClaudeJob, Path], None]:
    """A checkpoint that writes its note and ``text`` as its findings file."""

    def review(job, repo_):
        out = job.prompt.split("Write ", 1)[1].split(":", 1)[0]
        (repo_ / out).write_text("Found one leak.")
        found = re.search(r"(.softfield/var/runs/\S+/checkpoint-\d+\.json)", job.prompt)
        assert found
        (repo_ / found[1]).write_text(text)

    return review


def _two_merges(repo: Path, fake_model) -> None:
    for n in (1, 2):
        _add_task(repo, f"m1-0{n}-thing")
    # a third that never runs keeps the milestone building: a finished one's review reads these
    # merges, and has no checkpoint (ADR 38)
    _add_task(repo, "m1-03-later", "[m1-99-never]")

    def change(n: int):
        def run(repo, prompt):
            (repo / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    fake_model.extend([change(1), change(2)])


def test_a_checkpoints_findings_become_rows_on_its_job(repo, fake_model, fake_lead):
    """f1-23 (ADR 14 item 13): judging the checkpoints needs their findings recorded."""
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    finding = {
        "severity": "should-fix",
        "file": "coucou/part1.py",
        "line": 1,
        "summary": "A leak",
        "detail": "PART is global.",
        "route": "local",
        "ticket": "m1-01-thing",
    }
    script.append(_checkpoint_writes(json.dumps({"findings": [finding]})))
    _run(repo)
    [job] = [j for j in _rows(repo, "jobs") if j["role"] == "checkpoint"]
    [row] = _rows(repo, "findings")
    tickets = {t["ticket"]: t["id"] for t in _rows(repo, "tickets")}
    assert row["key"] == f"m1-C{job['id']}-1" and row["job_id"] == job["id"]
    assert (row["severity"], row["route"], row["file"], row["line"]) == (
        "should-fix",
        "local",
        "coucou/part1.py",
        1,
    )
    assert (row["summary"], row["detail"]) == ("A leak", "PART is global.")
    assert (row["ticket_id"], row["agent"]) == (tickets["m1-01-thing"], "claude-sonnet")


def test_a_malformed_checkpoint_file_is_noted_not_fatal(repo, fake_model, fake_lead):
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    script.append(_checkpoint_writes("{not json"))
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    assert _rows(repo, "findings") == []
    assert any(n.startswith("Checkpoint findings unusable:") for n in report.notes)


# --- the checkpoint's shadow (f1-26, ADR 14 item 12) --------------------------------------

COPILOT_RESETS = datetime(2026, 11, 1, tzinfo=UTC)


def _shadowed(repo: Path) -> Config:
    roles = {**ROLES, "checkpoint-shadow": ("copilot-auto",)}
    return replace(_config(repo), agents={**_config(repo).agents, COPILOT.id: COPILOT}, roles=roles)


def _checkpoint_changes(text: str) -> Callable[[ClaudeJob, Path], None]:
    """A checkpoint that writes its findings and a line in developer.md."""
    write = _checkpoint_writes(text)

    def review(job, repo_):
        write(job, repo_)
        notes = repo_ / "docs" / "agents" / "developer.md"
        notes.parent.mkdir(parents=True, exist_ok=True)
        notes.write_text("- Check content, not presence.\n")

    return review


SHADOW_FINDING = {
    "severity": "blocking",
    "file": "coucou/part2.py",
    "line": 1,
    "summary": "PART is reassigned",
    "detail": "Two modules share a name.",
    "route": "backlog",
    "ticket": "m1-02-thing",
}


def test_a_shadow_reviews_the_same_merges_and_only_the_checkpoint_acts(
    repo, fake_model, fake_lead, monkeypatch, capsys
):
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    finding = {**SHADOW_FINDING, "severity": "nit", "summary": "A nit", "ticket": "m1-01-thing"}
    script.append(_checkpoint_changes(json.dumps({"findings": [finding]})))
    answer = "One problem.\n```json\n" + json.dumps({"findings": [SHADOW_FINDING]}) + "\n```\n"
    reading = Reading("month", 0.0015, COPILOT_RESETS)
    result = JobResult(ok=True, text=answer, duration_s=1.0, num_turns=1, readings=(reading,))

    def stray(repo_):  # a write the deny rules would stop; the runner drops it anyway
        (repo_ / "coucou" / "shadow.py").write_text("X = 1\n")

    specs = _fake_copilot(monkeypatch, result, stray)
    report = loop.run_session(_shadowed(repo), once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["done", "done"]
    # One short read-only prompt over the same merges, naming what each changed
    [spec] = specs
    assert spec.role == "checkpoint-shadow" and spec.read_only
    for name in ("m1-01-thing", "m1-02-thing", "coucou/part1.py", "coucou/part2.py"):
        assert name in spec.prompt
    assert '"findings"' in spec.prompt
    # Two jobs, two sets of findings, each on its own job and agent
    jobs = {j["role"]: j for j in _rows(repo, "jobs") if j["ticket_id"] is None}
    checkpoint, shadow = jobs["checkpoint"], jobs["checkpoint-shadow"]
    assert (shadow["agent"], shadow["outcome"]) == ("copilot-auto", "passed")
    assert str(shadow["routing_reason"]).startswith("copilot-auto, a shadow: copilot-auto: ")
    [start] = [x for x in capsys.readouterr().out.splitlines() if "▶ [copilot-auto]" in x]
    assert "▶ [copilot-auto] checkpoint-shadow · a shadow: " in start  # F345 D1
    assert start.endswith("; reviews merges by local-m") and start.count("copilot-auto") == 1
    found = {f["key"]: f for f in _rows(repo, "findings")}
    assert set(found) == {f"m1-C{checkpoint['id']}-1", f"m1-S{shadow['id']}-1"}
    mine = found[f"m1-S{shadow['id']}-1"]
    assert (mine["job_id"], mine["agent"], mine["severity"]) == (
        shadow["id"],
        "copilot-auto",
        "blocking",
    )
    assert found[f"m1-C{checkpoint['id']}-1"]["agent"] == "claude-sonnet"
    # Its reading of the month's credits is kept for the allowance
    [event] = [e for e in _rows(repo, "usage_events") if e["agent"] == "copilot-auto"]
    assert (event["kind"], event["window"], event["value"]) == ("reading", "month", 0.0015)
    # Only the checkpoint's changes reach the repo; nothing is acted on for the shadow
    assert (repo / "docs" / "agents" / "developer.md").is_file()
    assert not (repo / "coucou" / "shadow.py").exists()
    assert git(repo, "status", "--porcelain") == ""
    tracked = git(repo, "log", "--all", "--name-only", "--format=")
    assert "coucou/shadow.py" not in tracked


@pytest.mark.parametrize(
    ("result", "outcome"),
    [
        (
            JobResult(
                ok=False,
                text="You've hit your monthly limit.",
                duration_s=1.0,
                refusal=Refusal(None, None),
            ),
            "refused",
        ),
        (JobResult(ok=False, text="something broke", duration_s=1.0), "failed"),
    ],
)
def test_a_shadow_that_refuses_or_fails_is_recorded_and_the_run_goes_on(
    repo, fake_model, fake_lead, monkeypatch, result, outcome
):
    _two_merges(repo, fake_model)
    _add_task(repo, "m1-03-thing")
    fake_model.append(lambda repo_, prompt: (repo_ / "coucou" / "part3.py").write_text("P = 3\n"))
    script, _ = fake_lead
    script.append(_checkpoint_writes("{}"))
    _fake_copilot(monkeypatch, result)
    report = loop.run_session(_shadowed(repo), once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["done"] * 3
    [shadow] = [j for j in _rows(repo, "jobs") if j["role"] == "checkpoint-shadow"]
    assert (shadow["agent"], shadow["outcome"]) == ("copilot-auto", outcome)
    assert result.text in str(shadow["note"])
    assert _rows(repo, "findings") == []
    refusals = [e for e in _rows(repo, "usage_events") if e["kind"] == "refusal"]
    assert [e["agent"] for e in refusals] == (["copilot-auto"] if outcome == "refused" else [])
    assert any("copilot-auto" in n and "shadow" in n for n in report.notes)


def test_a_shadow_over_its_pace_is_skipped(repo, fake_model, fake_lead, monkeypatch):
    """runner/allowance.py paces a shadow like any agent: one resting after a refusal waits."""
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    script.append(_checkpoint_writes("{}"))
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text="{}", duration_s=1.0))
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(conn, "copilot-auto", session.now().isoformat(), "refusal")
    conn.close()
    report = loop.run_session(_shadowed(repo), once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["done", "done"]
    assert specs == []
    assert [j["role"] for j in _rows(repo, "jobs") if j["ticket_id"] is None] == ["checkpoint"]
    assert any("copilot-auto" in n and "shadow" in n for n in report.notes)


def test_the_checkpoint_after_sonnets_merges_goes_to_opus(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 15 item 9: a reviewer is always another model than the author."""
    _readings_at(repo, 0.20)
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-thing")
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    kinds: list[str] = []
    monkeypatch.setattr(claude, "run_claude", _claude_developer(kinds))
    report = _routed(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    assert kinds == ["developer sonnet", "developer sonnet", "checkpoint opus"]
    checkpoint = _rows(repo, "jobs")[-1]
    assert (checkpoint["role"], checkpoint["agent"], checkpoint["routing_reason"]) == (
        "checkpoint",
        "claude-opus",
        "claude-opus, another model than the authors (claude-sonnet)",
    )
    assert all(job["routing_reason"] for job in _rows(repo, "jobs"))


def test_the_checkpoint_after_local_merges_stays_on_sonnet(repo, fake_model, fake_lead, capsys):
    _two_merges(repo, fake_model)
    script, jobs = fake_lead
    script.append(_checkpoint_writes("{}"))
    roles = {**ROLES, "checkpoint": ("claude-sonnet", "claude-opus")}
    loop.run_session(replace(_config(repo), roles=roles), once=False, dry_run=False, escalate=False)
    assert [job.model for job in jobs] == ["sonnet"]
    checkpoint = _rows(repo, "jobs")[-1]
    assert checkpoint["routing_reason"] == "claude-sonnet, another model than the authors (local-m)"
    start = "▶ [claude-sonnet] checkpoint · another model than the authors (local-m)\n"
    assert start in capsys.readouterr().out  # F345 D1


def test_an_interrupted_checkpoints_findings_are_read_where_its_first_prompt_said(
    repo, fake_model, fake_clock, monkeypatch
):
    """F331's review: only a parked checkpoint kept its file's path, so one stopped by a Ctrl-C
    wrote its findings in its first run's folder and the runner looked in the new run's."""
    _two_merges(repo, fake_model)
    outcomes = [TransientError("Connection error.", session_id="s1"), RuntimeError("Ctrl-C")]
    calls: list[tuple[ClaudeJob, str | None, Path]] = []
    findings = json.dumps({"findings": [{"severity": "should-fix", "summary": "A leak"}]})

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((job, resume, log_path.parent))
        if outcomes:
            raise outcomes.pop(0)
        _checkpoint_writes(findings)(calls[0][0], repo_)  # its first prompt's folder
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        _run(repo)
    _earlier_run(repo)
    fake_clock[0] += timedelta(hours=1)
    report = _run(repo)
    assert calls[-1][1] == "s1" and calls[-1][2] != calls[0][2]
    assert [row["summary"] for row in _rows(repo, "findings")] == ["A leak"]
    assert not any("unusable" in note for note in report.notes)
    assert _state(repo).unchecked == [] and _state(repo).queued == {}


def test_a_checkpoint_is_queued_with_its_merges_and_finished_with_its_job(
    repo, fake_model, fake_lead
):
    _two_merges(repo, fake_model)
    script, _ = fake_lead
    script.append(lambda job, repo_: None)
    _run(repo)
    [row] = _queue(repo)
    assert (row["kind"], row["subject"]) == ("checkpoint", "m1")
    assert row["reason"] == "after m1-01-thing and m1-02-thing merged"
    assert row["done"] is not None and row["not_before"] is None
    job = _job_of(repo, row)
    assert (job["role"], job["outcome"]) == ("checkpoint", "passed")
    assert _state(repo).queued == {}  # nothing kept for a job that is done


def test_a_parked_checkpoint_survives_a_restart_as_a_row_and_runs_after_its_reset(
    repo, fake_model, fake_clock, monkeypatch
):
    """f8 D3: parking sets the row's `not_before`; a new command finds it there."""
    _two_merges(repo, fake_model)
    resets = THURSDAY + timedelta(hours=1)
    events: list[tuple[object, ...]] = []

    def limited(job, repo_, timeout, log_path, now, resume=None):
        events.append((job.kind, resume, session.now() >= resets))
        if session.now() < resets:
            raise UsageLimited(resets, session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", limited)
    s = runs.open_session(_config(repo))
    loop.work_queue(s, once=True)  # m1-01
    loop.work_queue(s, once=True)  # m1-02, then its checkpoint parks
    runs.close_session(s)
    [row] = _queue(repo)
    assert (row["kind"], row["not_before"], row["done"]) == ("checkpoint", resets.isoformat(), None)
    assert _state(repo).parked == {}  # the row holds it, not state.json
    _run(repo)  # a new command: tried at once, parked again, then run after the reset
    assert events == [
        ("checkpoint", None, False),
        ("checkpoint", "s1", False),
        ("checkpoint", "s1", True),
    ]
    [row] = _queue(repo)
    assert row["done"] is not None
    assert _job_of(repo, row)["outcome"] == "passed"
    assert _state(repo).unchecked == [] and _state(repo).queued == {}


def test_with_claude_at_its_limit_copilot_does_the_checkpoint_and_its_findings_are_acted_on(
    repo, fake_model, fake_lead, fake_clock, monkeypatch, capsys
):
    """ADR 16 item 9: Copilot does the checkpoint for real; its findings become fix tickets.
    ADR 53: its checkpoint is final, so Claude never re-checks its merges."""
    _claude_at(repo, 1.0)
    _two_merges(repo, fake_model)
    fix = {
        **SHADOW_FINDING,
        "severity": "should-fix",
        "file": "coucou/part1.py",
        "summary": "PART is never read",
        "ticket": "m1-01-thing",
    }
    nit = {**SHADOW_FINDING, "severity": "nit", "summary": "A nit"}
    answer = "```json\n" + json.dumps({"findings": [fix, nit]}) + "\n```"
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(  # far past its month's pace line: emergency use goes on
        conn,
        COPILOT.id,
        (THURSDAY - timedelta(hours=1)).isoformat(),
        "reading",
        window="month",
        value=0.9,
        resets_at=COPILOT_RESETS.isoformat(),
    )
    conn.close()
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text=answer, duration_s=1.0))
    _, jobs = fake_lead

    def fixes(repo_: Path, prompt: str) -> None:
        assert "PART is never read" in prompt and "Two modules share a name." in prompt
        assert jobs == []  # Claude's 25% untouched
        # the stand-in's checkpoint is finished, not parked for Claude's re-check
        assert [r for r in _queue(repo) if r["done"] is None] == []
        assert _state(repo).unchecked == []
        (repo_ / "coucou" / "part1.py").write_text("PART = 10\n")

    fake_model.append(fixes)
    report = _with_sonnet(repo, **{"checkpoint-stand-in": (COPILOT.id,)})
    assert jobs == []  # no Claude checkpoint, not even after its reset
    [spec] = specs
    assert spec.role == "checkpoint" and spec.read_only
    assert "m1-01-thing" in spec.prompt and "coucou/part2.py" in spec.prompt
    [checkpoint] = [j for j in _rows(repo, "jobs") if j["role"] == "checkpoint"]
    assert (checkpoint["agent"], checkpoint["outcome"]) == ("copilot-auto", "passed")
    assert str(checkpoint["routing_reason"]).startswith(
        "copilot-auto stands in for Claude (claude: 5-hour window 100% used, over its cap of 100%"
    )
    [start] = [x for x in capsys.readouterr().out.splitlines() if "▶ [copilot-auto]" in x]
    assert "▶ [copilot-auto] checkpoint · stands in for Claude (claude: 5-hour" in start  # F345 D1
    assert start.endswith("; reviews merges by local-m") and start.count("copilot-auto") == 1
    found = {f["key"]: f for f in _rows(repo, "findings")}
    key = f"m1-C{checkpoint['id']}-1"
    assert set(found) == {key, f"m1-C{checkpoint['id']}-2"}
    assert (found[key]["route"], found[key]["agent"]) == ("local", "copilot-auto")
    assert found[f"m1-C{checkpoint['id']}-2"]["route"] == "backlog"
    # The fix ticket was written, queued and done by a developer
    fixed = repo / ".softfield" / "tasks" / "done" / "m1-04-fix-thing.md"
    ticket = parse_task(fixed, 150)
    assert (ticket.finding, ticket.agent, ticket.files) == (key, "developer", ("coucou/part1.py",))
    assert ticket.tests == ("tests/unit/test_thing.py",)  # those of the ticket at fault
    assert [t.result for t in report.tasks] == ["done"] * 3
    # the fix waits for the next checkpoint, like any merge; nothing waits on the stand-in's
    assert [m.split()[0] for m in _state(repo).unchecked] == ["m1-04-fix-thing"]
    assert all(r["done"] is not None for r in _queue(repo))
    assert git(repo, "status", "--porcelain") == ""
    # F312 D1: the stand-in's subject names it; nothing says "standing in for" or "(by Claude)"
    subjects = git(repo, "log", "--format=%s").splitlines()
    assert "checkpoint after m1-01-thing, m1-02-thing (by copilot-auto)" in subjects
    assert not [s for s in subjects if "standing in for" in s or "(by Claude)" in s]
    assert not [n for n in report.notes if "standing in for" in n]
    # F312 D3: the stand-in's checkpoint is co-authored by the agent that ran it
    log = git(repo, "log", "--format=%an%n%s%n%b%x00").split("\0")
    stand_in = next(c for c in log if "(by copilot-auto)" in c)
    assert stand_in.lstrip().startswith("Test\n")
    assert stand_in.rstrip().endswith(
        "Co-Authored-By: Copilot <198982749+Copilot@users.noreply.github.com>"
    )


def test_two_stand_in_checkpoints_each_close_their_merges_and_claude_rechecks_none(
    repo, fake_lead, fake_clock, monkeypatch
):
    """ADR 53 (F282, the owner, 2026-11-24): while Claude is out, a stand-in reviews each batch
    of merges and its checkpoint is final: each row is finished, and once Claude is free
    nothing is left for it to check."""
    _claude_at(repo, 1.0)
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text='{"findings": []}', duration_s=1))
    roles = {**ROLES, "checkpoint-stand-in": (COPILOT.id,)}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    s = runs.open_session(replace(_config(repo), agents=agents, roles=roles))
    head = git(repo, "rev-parse", "HEAD").strip()

    def merged(*tickets: str) -> None:
        s.state.unchecked = [f"{ticket} {head} local-m" for ticket in tickets]

    for batch in (("m1-01-a", "m1-02-b"), ("m1-03-c", "m1-04-d")):
        merged(*batch)
        assert session.find_row(s, "checkpoint") is None  # the last one left no row
        queued = session.enqueue(
            s, "checkpoint", "m1", session.checkpoint_reason(s.state), milestone="m1"
        )
        loop.run_queued(s, queued, escalate=False)
        assert s.state.unchecked == []
    first, second = specs
    assert "m1-02-b" in first.prompt and "m1-03-c" not in first.prompt
    assert "m1-03-c" in second.prompt and "m1-02-b" not in second.prompt
    rows = _queue(repo)
    assert len(rows) == 2 and all(r["done"] is not None for r in rows)
    assert [r["reason"] for r in rows] == [
        "after m1-01-a and m1-02-b merged",
        "after m1-03-c and m1-04-d merged",
    ]
    _, jobs = fake_lead
    fake_clock[0] = FIVE_RESETS + timedelta(minutes=1)
    assert session.find_row(s, "checkpoint") is None and jobs == []
    runs.close_session(s)


def test_a_recheck_queued_before_adr_53_is_finished_at_the_next_pick_without_a_job(
    repo, fake_lead, fake_clock, monkeypatch
):
    """ADR 53 item 3: a checkpoint row parked for Claude's re-check, its state file still
    holding `recheck`, is done at the next run's first pick, with no job and no stand-in."""
    _claude_at(repo, 1.0)
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text='{"findings": []}', duration_s=1))
    state_path = _config(repo).runs_dir / "state.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps(
            {
                "recheck": ["m1-01-a abc123 local-m", "m1-02-b abc123 local-m"],
                "recheck_filed": [["m1-01-a", "coucou/part1.py"]],
                "queued": {"checkpoint:m1": {"milestone": "m1"}},
            }
        )
    )
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    reason = "Claude re-checks m1-01-a and m1-02-b, after a stand-in"
    created, parked = THURSDAY.isoformat(), FIVE_RESETS.isoformat()
    metrics.queue_job(conn, project, "checkpoint", "m1", reason, created, parked)
    conn.commit()
    conn.close()
    roles = {**ROLES, "checkpoint-stand-in": (COPILOT.id,)}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    s = runs.open_session(replace(_config(repo), agents=agents, roles=roles))
    loop.work_queue(s, escalate=False, once=True)
    _, jobs = fake_lead
    assert jobs == [] and specs == []
    assert all(r["done"] is not None for r in _queue(repo))
    assert _state(repo).queued == {}
    runs.close_session(s)


def _four_merges(repo: Path, fake_model) -> None:
    for n in range(1, 5):
        _add_task(repo, f"m1-0{n}-thing")
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)

    def change(n: int):
        def run(repo, prompt):
            (repo / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")

        return run

    fake_model.extend(change(n) for n in range(1, 5))


def test_each_batch_of_merges_gets_its_own_stand_in_checkpoint_and_nothing_waits_for_claude(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """F151 (2026-10-17): each batch's merges get a stand-in at the next pick. ADR 53: each
    stand-in's checkpoint is final, so its row is finished, not parked for Claude."""
    _claude_at(repo, 1.0)
    _four_merges(repo, fake_model)
    specs = _fake_copilot(monkeypatch, JobResult(ok=True, text='{"findings": []}', duration_s=1))
    roles = {**ROLES, "checkpoint-stand-in": (COPILOT.id,)}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    s = runs.open_session(replace(_config(repo), agents=agents, roles=roles))
    for _ in range(3):  # m1-01, m1-02 and its stand-in, then m1-03
        loop.work_queue(s, escalate=False, once=True)
    assert len(specs) == 1  # one merge since: no checkpoint yet
    [row] = _queue(repo)
    assert row["done"] is not None and row["reason"] == "after m1-01-thing and m1-02-thing merged"
    loop.work_queue(s, escalate=False, once=True)  # m1-04, then the stand-in on the new batch
    first, second = specs
    assert "m1-02-thing" in first.prompt and "m1-03-thing" not in first.prompt
    assert "m1-03-thing" in second.prompt and "m1-04-thing" in second.prompt
    assert "m1-02-thing" not in second.prompt
    assert all(r["done"] is not None for r in _queue(repo))
    _, jobs = fake_lead
    assert jobs == [] and s.state.unchecked == []


def test_a_stand_in_that_fails_on_the_next_batch_parks_the_checkpoint_for_claude(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """F151: the first batch's stand-in passed and closed its merges (ADR 53); the next
    batch's stand-in fails, so its row parks until Claude's reset, its merges unchecked."""
    _claude_at(repo, 1.0)
    _four_merges(repo, fake_model)
    _fake_copilot(monkeypatch, JobResult(ok=True, text='{"findings": []}', duration_s=1))
    roles = {**ROLES, "checkpoint-stand-in": (COPILOT.id,)}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    s = runs.open_session(replace(_config(repo), agents=agents, roles=roles))
    for _ in range(3):  # m1-01, m1-02 and its stand-in, then m1-03
        loop.work_queue(s, escalate=False, once=True)
    failed = _fake_copilot(monkeypatch, JobResult(ok=False, text="", duration_s=1))
    loop.work_queue(s, escalate=False, once=True)  # m1-04, then the stand-in that fails
    assert len(failed) == 1 and "m1-04-thing" in failed[0].prompt
    assert len(s.report.tasks) == 4 and all(t.result == "done" for t in s.report.tasks)
    [row] = [r for r in _queue(repo) if r["done"] is None]
    assert row["not_before"] == FIVE_RESETS.isoformat()
    assert row["reason"] == "after m1-03-thing and m1-04-thing merged"
    assert [m.split()[0] for m in s.state.unchecked] == ["m1-03-thing", "m1-04-thing"]
    _, jobs = fake_lead
    assert jobs == []


def test_without_a_stand_in_the_next_batch_leaves_the_checkpoint_parked_for_claude(
    repo, fake_model, fake_lead, fake_clock
):
    """F151: with no stand-in to run, the row parks again and the developer tickets go on."""
    _claude_at(repo, 1.0)
    _four_merges(repo, fake_model)
    s = runs.open_session(_config(repo))
    for _ in range(4):
        loop.work_queue(s, escalate=False, once=True)
    assert len(s.report.tasks) == 4 and all(t.result == "done" for t in s.report.tasks)
    [row] = _queue(repo)
    assert (row["done"], row["not_before"]) == (None, FIVE_RESETS.isoformat())
    _, jobs = fake_lead
    assert jobs == [] and len(s.state.unchecked) == 4
