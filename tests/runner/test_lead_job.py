"""What a lead ticket and an escalation go through (`runner/lead_job.py`): a lead ticket's job,
checks and merge, the look at a blocked one, an escalation's decision and requeue, and the repair
of a ticket a Claude job wrote."""

import json
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from runner import checks, claude, lead_job, loop, metrics, prompts, runs, session
from runner.agents import JobResult, JobSpec
from runner.claude import ClaudeJob, TransientError, UsageLimited
from runner.config import Config
from runner.gitops import Git
from runner.state import State, load_state, save_state
from runner.tasks import parse_task
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_claude_job import (
    OWNER_MD,
    ROLE_SECTIONS,
    _headings,
    _lead_docs,
    _Login,
    _login_items,
)
from tests.runner.test_loop import (
    LOOK,
    ROLES,
    _add_bug,
    _add_task,
    _closed_by,
    _config,
    _earlier_run,
    _escalate_on_protected,
    _implement,
    _lead_implements,
    _lead_task,
    _limited_then,
    _messages,
    _passes,
    _rows,
    _run,
    _state,
    _stray,
    _undo_and_implement,
)


def _after(repo: Path, prompt: str) -> None:
    """m1-02-after's work, once m1-01-thing is done."""
    (repo / "coucou" / "after.py").write_text("")


def _logs_of(job: ClaudeJob) -> str:
    return job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]


def _repair(s: session.Session, repo: Path, monkeypatch) -> list[str]:
    path = write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-thing")
    monkeypatch.setattr(lead_job, "_ticket_problems", lambda s_, p: ["names a missing path"])
    return lead_job._repair_ticket(
        s, path, "s1", role="escalation", wrote="requeued", milestone="m1", subject="m1-01-thing"
    )


def test_a_repair_refused_by_a_certain_limit_gives_up_without_waiting(repo, monkeypatch):
    """F191 D6: the job that wrote the ticket has ended: nothing to park, nothing to wait for."""
    calls = _limited_then(monkeypatch, UsageLimited(session.now() + timedelta(hours=3)))
    s = runs.open_session(_config(repo))
    assert _repair(s, repo, monkeypatch) == ["names a missing path"]
    assert len(calls) == 1
    events = _rows(repo, "usage_events")
    assert [(e["agent"], e["kind"]) for e in events] == [("claude-opus", "refusal")]
    assert not s.state.interrupted and s.state.in_flight is None
    assert s.state.paused_until is None


@pytest.mark.parametrize("outcome", ["implemented", "finish"])
def test_a_skip_is_too_late_once_an_escalations_work_goes_to_main(repo, monkeypatch, outcome):
    """F381 D2: an escalation's own merge isn't cut either, nor put away as skipped after it."""
    path = write_task(repo / ".softfield" / "tasks" / "escalated", "m1-01-thing")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "escalated")
    s = runs.open_session(_config(repo))
    runs.settle_skip(s, skippable=True)
    logs = s.run_dir / "m1-01-thing"
    logs.mkdir()
    decision = logs / "decision.json"
    decision.write_text(f'{{"outcome": "{outcome}"}}')
    if outcome == "finish":
        git(repo, "checkout", "-q", "-b", "task/m1-01-thing")
    _implement(repo, "")
    monkeypatch.setattr(lead_job, "_check_all", lambda *a: True)
    answers: list[str] = []
    monkeypatch.setattr(
        lead_job, "rate_finished", lambda s_, key: answers.append(runs.ask_skip(s_, key))
    )
    task = parse_task(path, 150)
    job = JobSpec(role="escalation", prompt="", timeout=1)
    result = JobResult(ok=True, text="", duration_s=1.0)
    with lead_job._settling(s, "escalation", task, "s1"):
        lead_job._settle_escalation(s, task, logs, job, result, decision)
    assert answers == [runs.SKIP_TOO_LATE]
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert s.state.in_flight is None and s.git.is_clean()
    runs.close_session(s)


def test_a_repair_stopped_by_an_expired_login_gives_up_and_the_item_shows(repo, monkeypatch):
    login = _Login(monkeypatch)
    s = runs.open_session(_config(repo))
    assert _repair(s, repo, monkeypatch) == ["names a missing path"]
    assert len(login.jobs) == 1
    assert len(_login_items(repo)) == 1
    assert not s.state.interrupted and s.state.in_flight is None


_LONG = "".join(f"X{n} = {n}\n" for n in range(25))
_HIDDEN = "def thing() -> int:\n    import coucou\n\n    return 42 if coucou else 0\n"
_STRUCTURE = [
    pytest.param(
        "max_lines = 20",
        _LONG,
        "size",
        "coucou/thing.py: 25 lines, over the limit of 20; it needs a planned split",
        id="size",
    ),
    pytest.param(
        "imports_at_top = true",
        _HIDDEN,
        "imports",
        "coucou/thing.py:2: imports coucou inside a function (1 here, 0 allowed);"
        " it needs a planned move of the shared code",
        id="imports",
    ),
]


def test_a_lead_ticket_runs_headless_and_merges_when_check_all_passes(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    calls = _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert calls == ["m1-01-lead"]
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-lead.md").exists()
    message = git(repo, "log", "-1", "--format=%B", report.tasks[0].commit)
    assert "Agent: claude-headless" in message
    assert message.startswith("M1: lead\n\nMake the thing work.\n\n")  # F312 D2


def test_a_lead_tickets_commands_join_its_tools(repo, fake_model, fake_lead, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    ticket = repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md"
    ticket.write_text(
        ticket.read_text().replace("agent: lead\n", "agent: lead\ncommands: [gh api]\n")
    )
    git(repo, "commit", "-qam", "probe")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    assert "Bash(gh api:*)" in jobs[0].allowed_tools


def test_a_lead_tickets_job_may_run_the_projects_own_checks(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    toml = repo / ".softfield" / "project.toml"
    vitest = '[checks]\ntest = ["npx", "vitest", "run"]\n'
    toml.write_text(toml.read_text().replace("[checks]\n", vitest))
    git(repo, "commit", "-qam", "vitest")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    assert "Bash(npx vitest:*)" in jobs[0].allowed_tools
    assert "Bash(uv run pytest:*)" not in jobs[0].allowed_tools


def _queued(repo: Path, monkeypatch, when: datetime) -> None:
    """m1-01-lead, added to ready/ by a commit of ``when``."""
    with monkeypatch.context() as then:
        then.setenv("GIT_COMMITTER_DATE", when.isoformat())
        _lead_task(repo, "m1-01-lead")


def _lead_prompt(repo: Path, fake_lead, monkeypatch) -> str:
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    return str(jobs[0].prompt)


def _plain_prompt() -> str:
    return prompts.LEAD_TICKET.format(id="m1-01-lead", task=".softfield/tasks/ready/m1-01-lead.md")


def test_an_old_lead_ticket_is_told_its_day_and_how_to_see_what_changed(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """F483 D2, D3: 14 days on the dot; a later edit of the file doesn't make it younger, and
    the day shown is the local one."""
    monkeypatch.setenv("TZ", "Pacific/Auckland")
    time.tzset()  # `utc_zone` puts it back
    queued = THURSDAY - timedelta(days=14)  # 12:00 UTC: already the next day in Auckland
    _queued(repo, monkeypatch, queued)
    ticket = repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md"
    ticket.write_text(ticket.read_text() + "\nSwept.\n")
    git(repo, "commit", "-qam", "a sweep over the tickets")
    prompt = _lead_prompt(repo, fake_lead, monkeypatch)
    assert prompt.startswith(_plain_prompt())
    note = prompt.removeprefix(_plain_prompt())
    assert "queued on 2026-09-18, 14 days ago" in note
    task = parse_task(repo / ".softfield/tasks/done/m1-01-lead.md", 150)
    assert task.files
    files = " ".join(task.files)
    assert f"`git log --oneline --since=2026-09-17T12:00:00+00:00 -- {files}`" in note
    assert f".softfield/cards/{task.milestone}.md" in note


def test_a_ticket_queued_again_is_as_old_as_its_last_queueing(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """Blocked, then back in ready/ two days ago, by a move each time."""
    _queued(repo, monkeypatch, THURSDAY - timedelta(days=40))
    ready, blocked = (f".softfield/tasks/{f}/m1-01-lead.md" for f in ("ready", "blocked"))
    git(repo, "mv", ready, blocked)
    git(repo, "commit", "-qm", "blocked")
    git(repo, "mv", blocked, ready)
    with monkeypatch.context() as then:
        then.setenv("GIT_COMMITTER_DATE", (THURSDAY - timedelta(days=2)).isoformat())
        git(repo, "commit", "-qm", "queued again")
    assert _lead_prompt(repo, fake_lead, monkeypatch) == _plain_prompt()


def test_a_move_of_the_tasks_folder_makes_no_ticket_younger(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """F139 moved every project's tickets to .softfield/: here they leave it and come back."""
    _queued(repo, monkeypatch, THURSDAY - timedelta(days=40))
    (repo / ".factory").mkdir()
    for old, new in ((".softfield", ".factory"), (".factory", ".softfield")):
        git(repo, "mv", f"{old}/tasks", f"{new}/tasks")
        git(repo, "commit", "-qm", f"the tasks move to {new}")
    assert "queued on 2026-08-22, 40 days ago" in _lead_prompt(repo, fake_lead, monkeypatch)


def test_a_lead_ticket_queued_less_than_14_days_ago_gets_no_note(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    _queued(repo, monkeypatch, THURSDAY - timedelta(days=14) + timedelta(minutes=1))
    assert _lead_prompt(repo, fake_lead, monkeypatch) == _plain_prompt()


def test_a_lead_ticket_whose_day_git_cant_tell_runs_with_no_note(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    _queued(repo, monkeypatch, THURSDAY - timedelta(days=40))
    real = Git.run

    def run(self, *args: str, check: bool = True) -> str:
        return "" if "--diff-filter=A" in args else real(self, *args, check=check)

    monkeypatch.setattr(Git, "run", run)
    assert _lead_prompt(repo, fake_lead, monkeypatch) == _plain_prompt()


def test_a_lead_ticket_that_fails_check_all_is_blocked_with_its_branch_kept(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-after", "[m1-01-lead]")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch, ok=False)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["stopped"]
    assert (
        "check-all failed"
        in (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").read_text()
    )
    assert "task/m1-01-lead" in git(repo, "branch")
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    assert (repo / ".softfield" / "tasks" / "ready" / "m1-02-after.md").exists()  # paused, not run


@pytest.mark.parametrize(
    ("after", "said"),
    [
        (2, " · 2 tickets wait behind it"),
        (1, " · 1 ticket waits behind it"),
        (0, ""),
    ],
)
def test_a_blocked_lead_ticket_is_on_the_owners_desk_at_once(
    repo, fake_model, fake_lead, monkeypatch, after, said
):
    """F106 D1: ``block`` stores the item itself, not only a milestone's verdict."""
    _lead_task(repo, "m1-01-lead")
    if after:
        _add_task(repo, "m1-02-after", "[m1-01-lead]")
    if after > 1:
        _add_task(repo, "m1-03-later", "[m1-02-after]")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch, ok=False)
    _run(repo)
    [item, look] = _rows(repo, "owner_items")
    assert look["kind"] == "planning"  # the lead's look waits for the owner (f106-04)
    assert (item["kind"], item["subject"]) == ("blocked", "m1-01-lead")
    reason = "check-all failed; the work is on task/m1-01-lead"
    assert item["text"] == f"m1-01-lead blocked: {reason}{said}"
    assert not item["command"] and item["resolved"] is None


# --- the lead looks at a blocked ticket (ADR 29 items 1, 2, 4–6, f106-04) --------------------

LOOKED = 'It failed its tests.\n\n```json\n{"points": [{"n": 1, "title": "Rework it", "answer":'
LOOKED += ' "The test needs the fixture.", "action": "A replan", "outcome": "question"}]}\n```'


def _blocks_then_looks(
    monkeypatch, prompts: list[str], limited: datetime | None = None
) -> list[tuple[str, str | None]]:
    """Headless Claude: a lead ticket writes its file; a planner job (a look) answers with
    ``LOOKED``, after a limit first with ``limited``. Returns (kind, resume) for each job."""
    calls: list[tuple[str, str | None]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append((job.kind, resume))
        if job.kind == "lead-ticket":
            _implement(repo_, "")
            return JobResult(ok=True, text="", duration_s=1.0)
        prompts.append(job.prompt)
        if limited is not None and resume is None:
            raise UsageLimited(limited, session_id="s1")
        return JobResult(ok=True, text=LOOKED, duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return calls


def test_a_blocked_lead_ticket_of_a_card_gets_one_look_on_its_thread(repo, fake_model, monkeypatch):
    """The runner's message on M1's thread names the ticket, the reason, the branch and the
    logs; one planner row for it; the lead's reply then waits for the owner's answers."""
    _lead_task(repo, "m1-01-lead")
    prompts: list[str] = []
    calls = _blocks_then_looks(monkeypatch, prompts)
    _passes(monkeypatch, ok=False)
    _run(repo)
    assert calls == [("lead-ticket", None), ("planner", None)]
    [thread] = _rows(repo, "planner_threads")
    assert thread["card"] == "m1"
    look, reply = _messages(repo)
    assert (look["author"], reply["author"]) == ("runner", "lead")
    said = str(look["text"])
    assert "m1-01-lead" in said and "check-all failed" in said and "task/m1-01-lead" in said
    assert ".softfield/var/runs/" in said and "/m1-01-lead" in said  # its log folder
    [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert row["subject"] == f"m1#m{look['id']}" and row["done"] is not None
    [prompt] = prompts
    assert said in prompt and "the runner's" in prompt  # what a look is
    assert reply["text"] == "It failed its tests." and reply["points"]
    [item] = [i for i in _rows(repo, "owner_items") if i["kind"] == "planning"]
    assert (item["subject"], item["resolved"]) == ("m1", None)
    assert (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").is_file()


def test_a_look_at_a_limit_parks_and_runs_after_the_reset(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 29 item 5: a look is a planner job like any other."""
    resets = THURSDAY + timedelta(hours=1)
    _lead_task(repo, "m1-01-lead")
    prompts: list[str] = []
    calls = _blocks_then_looks(monkeypatch, prompts, limited=resets)
    _passes(monkeypatch, ok=False)
    _run(repo)
    assert calls == [("lead-ticket", None), ("planner", None), ("planner", "s1")]
    assert [m["author"] for m in _messages(repo)] == ["runner", "lead"]  # one look, one reply
    [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"]
    assert row["done"] is not None


def test_a_blocked_bug_ticket_gets_no_look(repo, fake_model, monkeypatch):
    """ADR 29 item 6: a bug has no card, so no thread."""
    _add_bug(repo, "bug-01-thing")
    path = repo / ".softfield" / "tasks" / "ready" / "bug-01-thing.md"
    path.write_text(path.read_text().replace("milestone: bugs\n", "milestone: bugs\nagent: lead\n"))
    git(repo, "commit", "-qam", "the bug is the lead's")
    prompts: list[str] = []
    calls = _blocks_then_looks(monkeypatch, prompts)
    _passes(monkeypatch, ok=False)
    _run(repo)
    assert calls == [("lead-ticket", None)]
    assert (repo / ".softfield" / "tasks" / "blocked" / "bug-01-thing.md").is_file()
    assert _messages(repo) == [] and _rows(repo, "planner_threads") == []
    assert [r for r in _rows(repo, "work_queue") if r["kind"] == "planner"] == []


def test_with_no_metrics_database_a_ticket_is_still_blocked(repo, fake_model, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    (repo / "var").mkdir()
    (repo / "var" / "a-file").write_text("")
    cfg = replace(_config(repo), metrics_db=repo / "var" / "a-file" / "metrics.sqlite")
    prompts: list[str] = []
    calls = _blocks_then_looks(monkeypatch, prompts)
    _passes(monkeypatch, ok=False)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["stopped"]
    assert calls == [("lead-ticket", None)]
    assert (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").is_file()


def test_a_look_opens_an_archived_thread_again(repo, fake_model, monkeypatch):
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    thread = metrics.planner_thread(conn, project, "m1", THURSDAY.isoformat())["id"]
    metrics.add_planner_message(conn, thread, "lead", THURSDAY.isoformat(), "Planned.")
    metrics.set_thread_archived(conn, thread, THURSDAY.isoformat(), "approved")
    conn.close()
    _lead_task(repo, "m1-01-lead")
    prompts: list[str] = []
    _blocks_then_looks(monkeypatch, prompts)
    _passes(monkeypatch, ok=False)
    _run(repo)
    [row] = _rows(repo, "planner_threads")
    assert row["archived"] is None
    assert [m["author"] for m in _messages(repo)] == ["lead", "runner", "lead"]
    [prompt] = prompts
    assert "Planned." in prompt  # the thread's history, up to the lead's last reply


def test_an_escalations_process_note_lands_on_its_job(repo, fake_model, fake_lead):
    """f1-23 (ADR 14 item 13): a short, descriptive note on how the developer worked. The
    direction wrote one too, until ADR 58."""
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def escalate(job, repo_):
        assert "/note.md" in job.prompt
        logs = repo_ / _logs_of(job)
        (logs / "note.md").write_text("Followed the ticket.\nNever ran its checks.\n")
        (logs / "decision.json").write_text('{"outcome": "requeue"}')

    script.append(escalate)
    loop.run_session(_config(repo), once=True, dry_run=False, escalate=True)
    [job] = [j for j in _rows(repo, "jobs") if j["role"] == "escalation"]
    assert job["note"] == "Followed the ticket.\nNever ran its checks."


def test_an_escalation_does_not_take_a_note_left_before_it(repo, fake_model, fake_lead):
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-after", "[m1-01-thing]")

    def stray_with_a_note(repo_: Path, prompt: str) -> None:
        _stray(repo_, prompt)
        [logs] = (repo_ / ".softfield" / "var" / "runs").glob("*/m1-01-thing")
        (logs / "note.md").write_text("Went round in circles.")

    fake_model.extend([_stray, _stray, stray_with_a_note])
    script, _ = fake_lead

    def escalate(job, repo_):
        assert "/note.md" in job.prompt
        (repo_ / _logs_of(job) / "decision.json").write_text('{"outcome": "requeue"}')

    script.append(escalate)
    loop.run_session(_config(repo), once=True, dry_run=False, escalate=True)
    notes = {j["role"]: j["note"] for j in _rows(repo, "jobs")}
    assert notes["escalation"] is None


def test_escalations_past_the_limit_block_the_task_without_calling_claude(
    repo, fake_model, fake_lead
):
    _escalate_on_protected(repo, fake_model)
    _, jobs = fake_lead
    state = load_state(repo / ".softfield" / "var" / "runs" / "state.json")
    state.escalations["m1-01-thing"] = 2
    save_state(state, repo / ".softfield" / "var" / "runs" / "state.json")
    report = loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert report is not None
    assert [j.kind for j in jobs] == []
    blocked = (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    assert "2 escalations used" in blocked
    assert any(n.startswith("Blocked m1-01-thing") for n in report.notes)


def test_an_escalation_whose_work_fails_check_all_stays_off_main(
    repo, fake_model, fake_lead, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def breaks_code(job, repo_):
        (repo_ / "coucou" / "thing.py").write_text("def thing() -> int:\n    return 'x'\n")
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (logs / "decision.json").write_text('{"outcome": "implemented"}')

    script.append(breaks_code)
    _passes(monkeypatch, ok=False)
    report = loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert report is not None
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    assert "return 'x'" in git(repo, "show", "escalation/m1-01-thing:coucou/thing.py")
    assert (
        "failed check-all"
        in (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    )
    assert git(repo, "status", "--porcelain") == ""
    [look] = [m for m in _messages(repo) if m["author"] == "runner"]
    assert "Its work is on escalation/m1-01-thing" in str(look["text"])


def test_an_escalation_with_no_decision_keeps_its_work_off_main(
    repo, fake_model, fake_lead, monkeypatch
):
    """Cut off before it decided, its edits may be half a change: never check-alled onto main."""
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead
    script.append(lambda job, repo_: _implement(repo_, ""))
    calls = _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert calls == []
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    assert "return 42" in git(repo, "show", "escalation/m1-01-thing:coucou/thing.py")
    blocked = (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    assert "no decision; its work is on escalation/m1-01-thing" in blocked
    assert git(repo, "status", "--porcelain") == ""


def _decides(outcome: str) -> Callable[[ClaudeJob, Path], None]:
    def decide(job: ClaudeJob, repo_: Path) -> None:
        _implement(repo_, "")
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (logs / "decision.json").write_text(f'{{"outcome": "{outcome}"}}')

    return decide


def test_an_escalation_stopped_during_its_check_all_is_kept_and_resumed_uncounted(
    repo, fake_model, fake_lead, monkeypatch
):
    """f17-01 (2026-10-16): stopped during the runner's check-all of its escalation, the
    finished work was left on a dirty main with nothing in flight, so the runner wouldn't start;
    and the queued escalation, the ticket's last, would have blocked it."""
    _escalate_on_protected(repo, fake_model)
    state_path = _config(repo).runs_dir / "state.json"
    state = load_state(state_path)
    state.escalations["m1-01-thing"] = 1
    save_state(state, state_path)
    script, jobs = fake_lead
    script.append(_decides("implemented"))

    def stopped(repo_, timeout, *, task_id=None, fix=False):
        raise RuntimeError("Ctrl-C")

    monkeypatch.setattr(checks, "check_all", stopped)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    flight = _state(repo).in_flight
    assert flight is not None
    assert (flight["kind"], flight["ticket"], flight["branch"]) == (
        "escalation",
        "m1-01-thing",
        "main",
    )
    _earlier_run(repo)

    script.append(_decides("implemented"))
    script.extend([lambda job, repo_: None] * 3)  # a checkpoint, if one comes
    fake_model.append(_after)
    _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    escalations = [j for j in jobs if j.kind == "escalation"]
    assert len(escalations) == 2 and "interrupted/escalation-m1-01-thing" in escalations[1].prompt
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    state = _state(repo)
    assert state.escalations["m1-01-thing"] == 2 and state.in_flight is None
    assert git(repo, "status", "--porcelain") == ""


def test_a_lead_ticket_stopped_during_its_check_all_keeps_its_branch(repo, monkeypatch):
    _lead_task(repo, "m1-01-lead")

    def implement(job, repo_, timeout, log_path, now, resume=None):
        _implement(repo_, "")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    def stopped(repo_, timeout, *, task_id=None, fix=False):
        raise RuntimeError("Ctrl-C")

    monkeypatch.setattr(claude, "run_claude", implement)
    monkeypatch.setattr(checks, "check_all", stopped)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        _run(repo)
    s = runs.open_session(_config(repo), None)
    assert s.git.current_branch() == "main" and s.git.is_clean()
    assert s.state.interrupted == {
        "lead-ticket:m1-01-lead": {
            "session_id": "s1",
            "branch": "task/m1-01-lead",
            "agent": "claude-opus",
        }
    }
    assert "return 42" in git(repo, "show", "task/m1-01-lead:coucou/thing.py")
    assert "its changes are on task/m1-01-lead;" in s.report.notes[-1]


def test_a_requeued_ticket_keeps_its_escalated_footer(repo, fake_model, fake_lead):
    """f0: the escalation rewrote the ticket, so its done/ file lost the 3 failed attempts
    and their tokens, and the metrics said "escalated: 0"."""
    _escalate_on_protected(repo, fake_model)
    fake_model.extend([_undo_and_implement, _after])  # the requeue continues the branch
    script, _ = fake_lead
    clean = (repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").read_text()

    def requeue(job, repo_):
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (repo_ / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").write_text(clean)
        (logs / "decision.json").write_text('{"outcome": "requeue"}')

    script.extend([requeue, lambda job, repo_: None])  # + checkpoint
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    done = (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").read_text()
    assert done.count("# --- runner ---") == 2
    assert done.index("result: escalated") < done.index("result: done")


@pytest.mark.parametrize("outcome", ["implemented", "requeue"])
def test_only_an_implemented_escalation_commits_with_the_task_trailer(
    repo, fake_model, fake_lead, monkeypatch, outcome
):
    """f4-24's escalation implemented it with only `Agent:`, so the bench couldn't find it."""
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def decide(job, repo_):
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (logs / "decision.json").write_text(f'{{"outcome": "{outcome}"}}')

    script.append(decide)
    _passes(monkeypatch)
    loop.run_session(_config(repo), once=True, dry_run=False, escalate=True)
    body = git(repo, "log", "-1", "--format=%B", f"--grep=^escalation m1-01-thing: {outcome}")
    assert "Agent: claude-headless" in body
    assert ("Task: m1-01-thing" in body) == (outcome == "implemented")


def test_a_decision_for_the_owner_is_recorded(repo, fake_model, fake_lead):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def needs_owner(job, repo_):
        logs = repo_ / job.prompt.split("Run logs: ", 1)[1].split("/ ", 1)[0]
        (logs / "decision.json").write_text(
            '{"outcome": "owner", "adr": ".softfield/adr/14-x.md", "question": "Keep originals?"}'
        )

    script.append(needs_owner)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    state = load_state(repo / ".softfield" / "var" / "runs" / "state.json")
    assert state.owner == {
        "m1-01-thing": {"adr": ".softfield/adr/14-x.md", "question": "Keep originals?"}
    }
    assert (repo / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").exists()


# --- a ticket blocked with nothing changed keeps the job's last words (F457 D1 to D3) --------

WHY = "I changed **nothing**: the ticket can't be done as written.\n\n```\nTraceback\n```\n\n"
WHY += "`coucou/thing.py` has no [hook](https://example.com/hook) to call.\n"
CUT = "I changed nothing: the ticket can't be done as written. coucou/thing.py has no hook to call."


def _says(monkeypatch, text: str, *, timed_out: bool = False) -> list[str]:
    """Headless Claude: a lead ticket changes nothing and ends with ``text``; returns the
    prompts of the looks."""
    looks: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if job.kind == "lead-ticket":
            return JobResult(ok=not timed_out, text=text, duration_s=1.0, timed_out=timed_out)
        looks.append(job.prompt)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return looks


def _blocked_parts(repo: Path) -> tuple[str, str, str]:
    """The blocked ticket's file, its owner item and the runner's message."""
    ticket = (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").read_text()
    [item] = [i for i in _rows(repo, "owner_items") if i["kind"] == "blocked"]
    [look] = [m for m in _messages(repo) if m["author"] == "runner"]
    return ticket, str(item["text"]), str(look["text"])


def test_a_lead_ticket_that_changes_nothing_keeps_the_jobs_last_words(
    repo, fake_model, monkeypatch, capsys
):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-after", "[m1-01-lead]")
    looks = _says(monkeypatch, WHY)
    calls = _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["stopped"] and calls == []
    ticket, item, look = _blocked_parts(repo)
    assert f"reason: the lead ticket changed nothing\nsaid: {CUT}\n```" in ticket
    reason = "m1-01-lead blocked: the lead ticket changed nothing"
    assert item == f"{reason} · 1 ticket waits behind it\n{CUT}"
    assert look.startswith(f"{reason}.\nIt said: “{CUT}”\nIt left no branch; ")
    assert "final-message.md" in look
    assert "task/m1-01-lead" not in git(repo, "branch")
    folder = repo / look.split("its run's logs are in ", 1)[1].split(",", 1)[0]
    assert (folder / "final-message.md").read_text() == WHY  # whole and uncut
    [prompt] = looks
    assert CUT in prompt
    # the commit, the console and the session report stay as they were
    assert "can't be done" not in git(repo, "log", "--format=%s%n%b")
    [line] = [x for x in capsys.readouterr().out.splitlines() if "m1-01-lead blocked:" in x]
    assert "can't be done" not in line
    assert not any("can't be done" in n for n in report.notes)


@pytest.mark.parametrize(("text", "timed_out"), [("", False), (" \n", False), ("timed out", True)])
def test_a_lead_ticket_with_no_words_is_blocked_as_before(
    repo, fake_model, monkeypatch, text, timed_out
):
    """A cut-off job's "timed out" is the runner's own word, not the job's."""
    _lead_task(repo, "m1-01-lead")
    _says(monkeypatch, text, timed_out=timed_out)
    _run(repo)
    ticket, item, look = _blocked_parts(repo)
    assert "reason: the lead ticket changed nothing\n```" in ticket
    assert item == "m1-01-lead blocked: the lead ticket changed nothing"
    assert "It said" not in look and "final-message" not in look
    assert "Its work is on task/m1-01-lead; " in look
    assert not list((repo / ".softfield" / "var" / "runs").glob("*/m1-01-lead/final-message.md"))


def test_a_block_for_another_reason_carries_no_words(repo, fake_model, monkeypatch):
    _lead_task(repo, "m1-01-lead")

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if job.kind == "lead-ticket":
            _implement(repo_, "")
        return JobResult(ok=True, text="All done.", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    _passes(monkeypatch, ok=False)
    _run(repo)
    ticket, item, look = _blocked_parts(repo)
    assert "All done" not in ticket + item + look
    assert "Its work is on task/m1-01-lead; " in look


# --- building on the work (ADR 15 items 7 and 8) -------------------------------------------


def test_an_escalation_can_finish_the_work_on_the_branch(repo, fake_model, fake_lead, monkeypatch):
    _escalate_on_protected(repo, fake_model)
    fake_model.append(_after)
    script, jobs = fake_lead

    def finish(job, repo_):
        assert "Bash(git checkout task/m1-01-thing:*)" in job.allowed_tools
        assert LOOK not in job.allowed_tools  # ADR 28 item 4
        assert job.prompt.index("finish") < job.prompt.index("requeue")
        git(repo_, "checkout", "-q", "task/m1-01-thing")
        # The branch has caught up with main: the escalated ticket is there.
        assert (repo_ / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").is_file()
        (repo_ / "coucou" / "secret.py").unlink()
        _implement(repo_, "")
        (repo_ / _logs_of(job) / "decision.json").write_text('{"outcome": "finish"}')

    script.append(finish)
    calls = _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert calls[0] == "m1-01-thing"  # check-all --task on the branch
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    assert not (repo / "coucou" / "secret.py").exists()
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert not (repo / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").exists()
    assert "task/m1-01-thing" not in git(repo, "branch")
    merge = git(repo, "log", "--format=%H", "--grep=^M1: thing$").split()[0]
    body = git(repo, "log", "-1", "--format=%B", merge)
    assert "Agent: claude-headless" in body and "Developer: local-model" in body
    assert "Changed:" not in body  # F312 D2
    assert "Task: m1-01-thing" in body
    rows = {t["ticket"]: t for t in _rows(repo, "tickets")}
    assert (rows["m1-01-thing"]["state"], rows["m1-01-thing"]["merged_by"]) == (
        "done",
        "claude-opus",
    )
    assert rows["m1-01-thing"]["commit"] == merge
    assert rows["m1-01-thing"]["lines_changed"] == Git(repo).commit_size(merge) == 2
    _closed_by(repo, "m1-01-thing", merge, "escalated")
    assert (
        repo / ".softfield" / "tasks" / "done" / "m1-02-after.md"
    ).is_file()  # its dependant ran
    assert [j.kind for j in jobs] == ["escalation"]


def test_a_finish_that_fails_check_all_is_blocked_with_the_branch_kept(
    repo, fake_model, fake_lead, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def finish(job, repo_):
        git(repo_, "checkout", "-q", "task/m1-01-thing")
        _implement(repo_, "")
        (repo_ / _logs_of(job) / "decision.json").write_text('{"outcome": "finish"}')

    script.append(finish)
    _passes(monkeypatch, ok=False)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    assert "raise NotImplementedError" in (repo / "coucou" / "thing.py").read_text()
    assert "return 42" in git(repo, "show", "task/m1-01-thing:coucou/thing.py")
    assert (
        "task/m1-01-thing"
        in (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    )


def _requeue(reset: bool) -> Callable[[ClaudeJob, Path], None]:
    def requeue(job, repo_):
        clean = (repo_ / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").read_text()
        ticket = clean.split("\n# --- runner ---", 1)[0].replace("Make the thing", "Requeued")
        (repo_ / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").write_text(ticket + "\n")
        decision = {"outcome": "requeue", **({"reset": True} if reset else {})}
        (repo_ / _logs_of(job) / "decision.json").write_text(json.dumps(decision))

    return requeue


def test_a_requeued_ticket_continues_its_branch(repo, fake_model, fake_lead):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def build_on(repo_, prompt):
        assert (repo_ / "coucou" / "secret.py").is_file()  # the earlier run's work
        assert "Requeued work." in prompt  # the requeued ticket, not the branch's old copy
        assert "already holds an earlier run's work" in prompt and "coucou/secret.py" in prompt
        (repo_ / "coucou" / "secret.py").unlink()
        _implement(repo_, prompt)

    fake_model.extend([build_on, _after])
    script.extend([_requeue(False), lambda job, repo_: None])
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert "return 42" in (repo / "coucou" / "thing.py").read_text()
    assert not (repo / "coucou" / "secret.py").exists()
    assert git(repo, "status", "--porcelain") == ""


def test_a_clean_requeue_gets_no_repair_turn(repo, fake_model, fake_lead):
    _escalate_on_protected(repo, fake_model)
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    fake_model.extend([_undo_and_implement, _after])
    script, jobs = fake_lead
    script.extend([_requeue(False), lambda job, repo_: None])
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert [j.kind for j in jobs] == ["escalation", "checkpoint"]
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()


def _lead_sessions(monkeypatch):
    """Scripted headless Claude that hands out session ids and records what each job resumed.
    As in ``fake_lead``, the lead's look at a blocked ticket isn't scripted."""
    script: list[Callable[[ClaudeJob, Path], None]] = []
    calls: list[tuple[ClaudeJob, str | None]] = []

    def run_claude(job, repo, timeout, log_path, now, resume=None):
        if job.kind == "planner" and "This message is the runner's" in job.prompt:
            return JobResult(ok=True, text="", duration_s=1.0)
        calls.append((job, resume))
        script.pop(0)(job, repo)
        return JobResult(ok=True, text="", duration_s=1.0, session_id=f"s{len(calls)}")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return script, calls


def _requeue_naming(path: str) -> Callable[[ClaudeJob, Path], None]:
    """f1-36, f1-15, f2-06: a requeue whose Context names a bare path."""

    def requeue(job, repo_):
        _requeue(False)(job, repo_)
        ready = repo_ / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
        ready.write_text(
            ready.read_text().replace(
                "### Pattern to follow", f"See `{path}`.\n\n### Pattern to follow"
            )
        )

    return requeue


def _repair_to(path: str) -> Callable[[ClaudeJob, Path], None]:
    def repair(job, repo_):
        ready = repo_ / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
        ready.write_text(ready.read_text().replace("`conftest.py`", f"`{path}`"))

    return repair


def test_a_requeue_naming_a_missing_path_gets_one_repair_turn_and_runs(
    repo, fake_model, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    _add_task(repo, "m1-09-later", "[m1-99-never]")  # keeps the milestone building (ADR 38)
    fake_model.extend([_undo_and_implement, _after])
    script, calls = _lead_sessions(monkeypatch)
    script.extend(
        [
            _requeue_naming("conftest.py"),
            _repair_to("coucou/thing.py"),
            lambda job, repo_: None,  # the checkpoint
        ]
    )
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    (escalation, _), (repair, resumed), _ = calls
    assert resumed == "s1"  # the escalation's own session
    assert "referenced path does not exist: conftest.py" in repair.prompt
    assert ".softfield/tasks/ready/m1-01-thing.md" in repair.prompt
    assert repair.allowed_tools != escalation.allowed_tools
    assert "Edit(.softfield/tasks/ready/m1-01-thing.md)" in repair.allowed_tools
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()
    assert "Requeued" in (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").read_text()
    assert git(repo, "status", "--porcelain") == ""


def test_a_requeue_still_failing_pre_flight_is_blocked_with_its_problems(
    repo, fake_model, monkeypatch
):
    _escalate_on_protected(repo, fake_model)
    script, calls = _lead_sessions(monkeypatch)
    script.extend([_requeue_naming("conftest.py"), _repair_to("x.py")])
    report = loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert report is not None and len(calls) == 2  # one repair turn, no more
    blocked = (repo / ".softfield" / "tasks" / "blocked" / "m1-01-thing.md").read_text()
    assert "Requeued" in blocked  # the lead's rewrite, with its earlier runs' footers
    assert "result: escalated" in blocked
    assert "referenced path does not exist: x.py" in blocked.split("result: blocked", 1)[1]
    assert not (repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").exists()
    assert not (repo / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").exists()
    assert not (
        repo / ".softfield" / "tasks" / "done" / "m1-02-after.md"
    ).exists()  # its dependant waits
    assert git(repo, "status", "--porcelain") == ""


def test_a_requeue_that_says_reset_starts_from_main(repo, fake_model, fake_lead):
    _escalate_on_protected(repo, fake_model)
    script, _ = fake_lead

    def fresh(repo_, prompt):
        assert not (repo_ / "coucou" / "secret.py").exists()
        assert "earlier run's work" not in prompt
        _implement(repo_, prompt)

    fake_model.extend([fresh, _after])
    script.extend([_requeue(True), lambda job, repo_: None])
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()


def test_a_lead_tickets_prompt_starts_with_the_brief_then_names_its_ticket(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_docs(repo, monkeypatch)
    _lead_task(repo, "m1-01-lead")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    system, prompt = jobs[0].system, jobs[0].prompt
    assert system.startswith(OWNER_MD) and _headings(system) == ROLE_SECTIONS["lead-ticket"]
    assert _headings(prompt) == [] and OWNER_MD not in prompt  # ADR 41 item 2: not the message
    assert ".softfield/tasks/ready/m1-01-lead.md" in prompt and '"Your own work" above' in prompt


def test_a_merged_lead_ticket_is_merged_by_claude(repo, fake_model, fake_lead, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    report = _run(repo)
    [ticket] = _rows(repo, "tickets")
    assert (ticket["state"], ticket["merged_by"]) == ("done", "claude-opus")
    assert (ticket["commit"], ticket["lines_changed"]) == (report.tasks[0].commit, 2)
    _closed_by(repo, "m1-01-lead", report.tasks[0].commit, "ready")


@pytest.mark.parametrize(
    ("difficulty", "agent", "model"), [(3, "claude-sonnet", "sonnet"), (6, "claude-opus", "opus")]
)
def test_a_lead_ticket_runs_on_the_agent_its_difficulty_routes_to(
    repo, fake_model, fake_lead, monkeypatch, capsys, difficulty, agent, model
):
    """ADR 32 items 1 and 4 (F153 D1, D4): the job, the ticket's record and the merged line
    name the routed agent; the commit trailer stays claude-headless."""
    _lead_task(repo, "m1-01-lead")
    path = repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md"
    path.write_text(
        path.read_text().replace("agent: lead\n", f"agent: lead\ndifficulty: {difficulty}\n")
    )
    git(repo, "commit", "-qam", "difficulty")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    roles = {**ROLES, "lead-ticket": ("claude-sonnet", "claude-opus")}
    cfg = replace(_config(repo), roles=roles, lead_first_up_to=4)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["done"]
    assert jobs[0].model == model
    [ticket] = _rows(repo, "tickets")
    assert ticket["merged_by"] == agent
    [job] = [j for j in _rows(repo, "jobs") if j["role"] == "lead-ticket"]
    assert job["agent"] == agent and f"difficulty {difficulty}" in str(job["routing_reason"])
    assert f"✔ [{agent}] m1-01-lead merged" in capsys.readouterr().out
    merge = git(repo, "log", "-1", "--format=%an%n%B", report.tasks[0].commit)
    assert "Agent: claude-headless" in merge
    # F312 D3: authored by the owner, co-authored by the agent that ran it
    name = model.capitalize()
    assert merge.startswith("Test\n")
    assert merge.rstrip().endswith(f"Co-Authored-By: Claude {name} <noreply@anthropic.com>")


def test_an_interrupted_lead_ticket_resumes_on_the_agent_whose_session_it_was(
    repo, fake_model, fake_lead, monkeypatch
):
    """Its difficulty 3 routes to Sonnet now, but Opus's session resumes, on Opus."""
    _lead_task(repo, "m1-01-lead")
    path = repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md"
    path.write_text(path.read_text().replace("agent: lead\n", "agent: lead\ndifficulty: 3\n"))
    git(repo, "commit", "-qam", "difficulty")
    roles = {**ROLES, "lead-ticket": ("claude-sonnet", "claude-opus")}
    cfg = replace(_config(repo), roles=roles, lead_first_up_to=4)
    entry = {"session_id": "s1", "branch": "", "agent": "claude-opus"}
    save_state(State(interrupted={"lead-ticket:m1-01-lead": entry}), cfg.runs_dir / "state.json")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert jobs[0].model == "opus"
    [ticket] = _rows(repo, "tickets")
    assert ticket["merged_by"] == "claude-opus"


def _two_lead_agents(repo: Path, difficulty: int) -> Config:
    """Sonnet then Opus for lead tickets, Sonnet up to 4; the ticket's difficulty set."""
    path = repo / ".softfield" / "tasks" / "ready" / "m1-01-lead.md"
    path.write_text(
        path.read_text().replace("agent: lead\n", f"agent: lead\ndifficulty: {difficulty}\n")
    )
    git(repo, "commit", "-qam", "difficulty")
    roles = {**ROLES, "lead-ticket": ("claude-sonnet", "claude-opus")}
    return replace(_config(repo), roles=roles, lead_first_up_to=4)


def _check_all_says(monkeypatch, *oks: bool) -> list[str | None]:
    """Fake check-all passing or failing in turn; main passes the failed checks again."""
    said, calls = list(oks), list[str | None]()

    def check_all(repo, timeout, *, task_id=None, fix=False, only=None):
        if only is not None:
            return [checks.Check(name, True) for name in only]
        calls.append(task_id)
        ok = said.pop(0)
        return [checks.Check("tests", ok, "" if ok else "1 failed")]

    monkeypatch.setattr(checks, "check_all", check_all)
    return calls


@pytest.mark.parametrize(("second", "result"), [(True, "done"), (False, "stopped")])
def test_a_sonnet_lead_ticket_that_fails_check_all_steps_up_to_opus_on_its_branch(
    repo, fake_model, fake_lead, monkeypatch, second, result
):
    """ADR 32 items 2 and 3 (F153 D2, D3): one fresh Opus job on Sonnet's branch, told of the
    earlier work and its check-all; merged by Opus, else blocked with the branch kept. Neither
    merge is checkpointed."""
    _lead_task(repo, "m1-01-lead")
    cfg = _two_lead_agents(repo, 3)
    script, jobs = fake_lead

    def opus_builds_on_it(job, repo_):
        assert "return 42" in (repo_ / "coucou" / "thing.py").read_text()  # not reset
        (repo_ / "coucou" / "more.py").write_text("X = 1\n")

    script.extend([_lead_implements, opus_builds_on_it])
    calls = _check_all_says(monkeypatch, False, second)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == [result]
    assert calls == ["m1-01-lead", "m1-01-lead"]
    assert [j.model for j in jobs] == ["sonnet", "opus"]
    assert jobs[1].kind == "lead-ticket" and "task/m1-01-lead" in jobs[1].prompt
    assert "m1-01-lead/check-all.txt" in jobs[1].prompt
    lead_jobs = [j for j in _rows(repo, "jobs") if j["role"] == "lead-ticket"]
    assert [j["agent"] for j in lead_jobs] == ["claude-sonnet", "claude-opus"]
    assert "steps up" in str(lead_jobs[1]["routing_reason"])
    [ticket] = _rows(repo, "tickets")
    if second:
        assert (ticket["state"], ticket["merged_by"]) == ("done", "claude-opus")
        assert (repo / "coucou" / "more.py").exists()
    else:
        assert ticket["state"] == "blocked"
        blocked = repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md"
        assert "check-all failed" in blocked.read_text()
        assert "task/m1-01-lead" in git(repo, "branch")
        assert "more.py" in git(repo, "show", "--stat", "task/m1-01-lead")
    assert load_state(cfg.runs_dir / "state.json").unchecked == []


def test_a_lead_ticket_the_last_agent_did_is_blocked_at_once(
    repo, fake_model, fake_lead, monkeypatch
):
    _lead_task(repo, "m1-01-lead")
    cfg = _two_lead_agents(repo, 6)
    script, jobs = fake_lead
    script.append(_lead_implements)
    _check_all_says(monkeypatch, False)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert report is not None and [t.result for t in report.tasks] == ["stopped"]
    assert [j.model for j in jobs] == ["opus"]
    assert (repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md").exists()


@pytest.mark.parametrize(("setting", "written", "gate", "reason"), _STRUCTURE)
def test_a_structure_failure_blocks_a_lead_ticket_at_once(
    repo, fake_model, fake_lead, monkeypatch, setting, written, gate, reason
):
    """ADR 55 item 6: no step-up, whatever else failed; the branch keeps the work."""
    _lead_task(repo, "m1-01-lead")
    cfg = _two_lead_agents(repo, 3)  # Sonnet's: Opus is there to step up to
    script, jobs = fake_lead
    script.append(_lead_implements)
    said = reason.rsplit("; it needs ", 1)[0]

    def check_all(repo, timeout, *, task_id=None, fix=False, only=None):
        if only is not None:  # main passes them
            return [checks.Check(name, True) for name in only]
        return [
            checks.Check(gate, False, f"{said}\nmore"),
            checks.Check("tests", False, "1 failed"),
        ]

    monkeypatch.setattr(checks, "check_all", check_all)
    report = loop.run_session(cfg, once=False, dry_run=False, escalate=True)
    assert report is not None and [t.result for t in report.tasks] == ["stopped"]
    assert [j.model for j in jobs] == ["sonnet"]
    blocked = repo / ".softfield" / "tasks" / "blocked" / "m1-01-lead.md"
    assert f"reason: {reason}" in blocked.read_text()
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert "return 42" in git(repo, "show", "task/m1-01-lead:coucou/thing.py")


def test_a_sonnet_lead_merge_is_not_checkpointed(repo, fake_model, fake_lead, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    cfg = _two_lead_agents(repo, 3)
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert load_state(cfg.runs_dir / "state.json").unchecked == []


def test_escalated_and_blocked_tickets_get_their_state(repo, fake_model, fake_lead, monkeypatch):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m2-01-thing")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch, ok=False)
    fake_model.extend([_stray, _stray, _stray])
    _run(repo)
    states = {t["ticket"]: t["state"] for t in _rows(repo, "tickets")}
    assert states == {"m1-01-lead": "blocked", "m2-01-thing": "escalated"}


def test_a_blocked_lead_ticket_warns_with_whats_waiting_before_anything_else_runs(
    repo, fake_model, fake_lead, monkeypatch, capsys
):
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-after", "[m1-01-lead]")
    _add_task(repo, "m2-01-other")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch, ok=False)
    fake_model.append(_implement)
    _run(repo)
    out = capsys.readouterr().out
    warning = "⚠ [runner] m1-01-lead blocked: check-all failed; the work is on task/m1-01-lead"
    assert warning in out
    assert "1 ticket waits behind it" in out.split(warning, 1)[1].splitlines()[0]
    assert out.index(warning) < out.index("── m2-01-other")


# --- recovery after an interruption (ADR 15 item 11) ---------------------------------------


def test_an_interrupted_lead_ticket_is_committed_to_its_branch_and_resumed(
    repo, fake_model, monkeypatch, capsys
):
    """2026-10-01: a Ctrl-C left a dirty main and a `running` row, and the next run refused."""
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    outcomes = [TransientError("Connection error.", session_id="s1"), RuntimeError("Ctrl-C")]

    def write_then_blip(job, repo_, timeout, log_path, now, resume=None):
        _implement(repo_, "")
        raise outcomes.pop(0)

    monkeypatch.setattr(claude, "run_claude", write_then_blip)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        _run(repo)
    flight = _state(repo).in_flight
    assert flight is not None
    assert (flight["kind"], flight["ticket"], flight["branch"]) == (
        "lead-ticket",
        "m1-01-lead",
        "task/m1-01-lead",
    )
    assert (flight["agent"], flight["session_id"]) == ("claude-opus", "s1")
    assert isinstance(flight["job_id"], int) and flight["started"]
    assert git(repo, "status", "--porcelain")  # the dirty tree the Ctrl-C left
    _earlier_run(repo)

    resumed: list[tuple[str | None, str, str, str]] = []

    def carry_on(job, repo_, timeout, log_path, now, resume=None):
        branch = git(repo_, "rev-parse", "--abbrev-ref", "HEAD").strip()
        last = git(repo_, "log", "-1", "--format=%s").strip()
        resumed.append((resume, job.prompt, branch, last))
        assert "return 42" in (repo_ / "coucou" / "thing.py").read_text()
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", carry_on)
    capsys.readouterr()
    report = _run(repo)
    [(resume, prompt, branch, last)] = resumed
    assert resume == "s1" and "interrupted" in prompt
    assert (branch, last) == ("task/m1-01-lead", "wip m1-01-lead (interrupted)")
    assert [t.result for t in report.tasks] == ["done"]
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    state = _state(repo)
    assert state.in_flight is None and state.interrupted == {}
    out = capsys.readouterr().out
    assert "[claude-opus] recovered the interrupted lead-ticket m1-01-lead" in out
    first = _rows(repo, "jobs")[0]
    assert (first["outcome"], first["note"]) == ("failed", "interrupted") and first["ended"]
    old = _rows(repo, "runs")[0]
    assert old["verdict"] == "interrupted" and old["ended"]


def test_an_escalation_parked_after_its_decision_keeps_it_for_the_resume(
    repo, fake_model, fake_clock, monkeypatch
):
    """The same escalation resumes: the decision it wrote before the limit still counts."""
    _escalate_on_protected(repo, fake_model)
    resumes: list[str | None] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if job.kind == "escalation":
            resumes.append(resume)
            if resume is None:
                _decides("implemented")(job, repo_)
                raise UsageLimited(THURSDAY + timedelta(hours=1), session_id="s1")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(_after)
    _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert resumes == [None, "s1"]
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()


def test_an_escalation_resumed_in_a_new_run_writes_its_decision_where_its_first_prompt_said(
    repo, fake_model, fake_clock, monkeypatch
):
    """f199-02 (2026-11-26): told on its resume to move its files to the new run's folder, it
    wrote decision.json there, and the runner found none in the ticket's logs."""
    _escalate_on_protected(repo, fake_model)
    calls: list[tuple[ClaudeJob, str | None, Path]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if job.kind == "escalation":
            calls.append((job, resume, log_path.parent))
            if resume is None:
                raise UsageLimited(THURSDAY + timedelta(hours=1), session_id="s1")
            _decides("implemented")(calls[0][0], repo_)  # its first prompt's folder
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=2, session_id="s1")

    class Stopped(Exception):
        pass

    def stop(seconds: float) -> None:
        raise Stopped

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(_after)
    _passes(monkeypatch)
    with monkeypatch.context() as first:
        first.setattr("time.sleep", stop)  # the first run ends at its wait for the reset
        with pytest.raises(Stopped):
            loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    _earlier_run(repo)
    fake_clock[0] += timedelta(hours=2)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    [(_, _, first_run), (resumed, session_id, second_run)] = calls
    assert session_id == "s1" and first_run != second_run
    assert "another run" not in resumed.prompt and second_run.name not in resumed.prompt
    assert (repo / ".softfield" / "tasks" / "done" / "m1-01-thing.md").is_file()


# --- a project whose main branch isn't called main (F121 D1) --------------------------------


def _back_on_master(repo: Path) -> None:
    assert git(repo, "branch", "--show-current").strip() == "master"
    assert git(repo, "status", "--porcelain") == ""
    assert git(repo, "branch", "--list", "main") == ""  # nothing made one


def test_a_lead_ticket_and_an_escalation_land_on_master(
    on_master, fake_model, fake_lead, monkeypatch
):
    repo = on_master
    _escalate_on_protected(repo, fake_model)
    fake_model.append(_after)
    script, jobs = fake_lead

    def finish(job, repo_):
        assert "you are on master" in job.prompt and "on main" not in job.prompt
        diff = (repo_ / _logs_of(job) / "last.diff").read_text()
        assert "coucou/secret.py" in diff and "project.toml" not in diff
        git(repo_, "checkout", "-q", "task/m1-01-thing")
        assert (repo_ / ".softfield" / "tasks" / "escalated" / "m1-01-thing.md").is_file()
        _undo_and_implement(repo_, "")
        (repo_ / _logs_of(job) / "decision.json").write_text('{"outcome": "finish"}')

    def lead(job, repo_):
        (repo_ / "coucou" / "lead.py").write_text("LEAD = 1\n")

    script.extend([finish, lead])
    _passes(monkeypatch)
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    _lead_task(repo, "m1-03-lead")
    loop.run_session(_config(repo), once=False, dry_run=False, escalate=True)
    assert [j.kind for j in jobs][:2] == ["escalation", "lead-ticket"]
    done = sorted(p.stem for p in (repo / ".softfield" / "tasks" / "done").glob("*.md"))
    assert done == ["m1-01-thing", "m1-02-after", "m1-03-lead"]
    assert git(repo, "show", "master:coucou/lead.py") == "LEAD = 1\n"
    _back_on_master(repo)


def test_a_job_interrupted_on_master_is_put_away_off_it(on_master, fake_model, monkeypatch):
    repo = on_master
    _lead_task(repo, "m1-01-lead")

    def cut(job, repo_, timeout, log_path, now, resume=None):
        _implement(repo_, "")
        raise RuntimeError("Ctrl-C")

    monkeypatch.setattr(claude, "run_claude", cut)
    with pytest.raises(RuntimeError, match="Ctrl-C"):
        _run(repo)
    assert git(repo, "branch", "--show-current").strip() == "task/m1-01-lead"
    runs.close_session(runs.open_session(_config(repo), None))
    assert "return 42" in git(repo, "show", "task/m1-01-lead:coucou/thing.py")
    assert "return 42" not in (repo / "coucou" / "thing.py").read_text()
    _back_on_master(repo)


# --- a guide per language (F121 D7) ------------------------------------------------------

GUIDE = Path(prompts.__file__).parent / "instructions" / "stacks" / "python.md"


def test_a_lead_job_reads_the_projects_language_guide_before_its_rules(
    repo, fake_model, fake_lead, monkeypatch
):
    monkeypatch.setattr("runner.config.HOME", Path(prompts.__file__).parents[1])
    (repo / ".softfield" / "project.md").write_text("# Only here\n")
    _lead_task(repo, "m1-01-lead")
    script, jobs = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    system = jobs[0].system
    assert system.index(GUIDE.read_text(encoding="utf-8").strip()) < system.index("# Only here")
