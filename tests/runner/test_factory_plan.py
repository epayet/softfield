"""The factory's plan (`runner.factory_plan`): the lines, their order, the words and the dry run."""

import argparse
import re
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from runner import cli, dispatch, factory_plan, loop, metrics, runs, session
from runner.config import Config
from runner.state import State, load_state, save_state
from runner.tasks import load_dir
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_developer_job import IDLE_ROLES, _room_at
from tests.runner.test_loop import (
    BEFORE_TICKETS,
    BOARD_ORDER,
    CONVERSATIONS,
    LAST_10,
    LAST_TRY,
    LINE_33,
    _add_task,
    _being_set_up,
    _claude_alone,
    _claude_at,
    _config,
    _dry_run,
    _f9_review_due,
    _fast_lane,
    _lane_checkpoint,
    _lead_task,
    _milestone_doc,
    _on_card,
    _other_work,
    _pause_project,
    _queue_job,
    _rows,
    _second_project,
    _star,
    _started_from_the_page,
    _state,
    _switch_on,
    _two_milestones,
    _two_projects_with,
    _waiting_milestones,
    _week_read,
)


def test_dry_run_shows_preflight_problems(repo, capsys):
    _add_task(repo, "m1-01-thing")
    task = repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
    task.write_text(
        task.read_text().replace(
            "### Pattern to follow\n`coucou/thing.py`", "### Pattern to follow\n`render.js`"
        )
    )
    git(repo, "commit", "-qam", "bare name")
    assert loop.run_session(_config(repo), once=False, dry_run=True, escalate=False) is None
    out = capsys.readouterr().out
    assert "-> m1-01-thing: runnable" in out
    assert "pre-flight: referenced path does not exist: render.js" in out


def test_dry_run_works_on_a_dirty_branch_and_creates_nothing(repo, capsys):
    """f1-33: the replans run `--dry-run` on their own branch, mid-edit."""
    _add_task(repo, "m1-01-thing")
    git(repo, "checkout", "-q", "-b", "task/m1-00-replan")
    (repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").write_text(
        (repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md").read_text() + "\nEdited.\n"
    )
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-02-new", "[m1-01-thing]")  # untracked
    cfg = _config(repo)
    assert loop.run_session(cfg, once=False, dry_run=True, escalate=False) is None
    out = capsys.readouterr().out
    assert "-> m1-01-thing: runnable" in out
    assert "m1-02-new: waiting on m1-01-thing" in out
    assert not cfg.runs_dir.exists()
    assert not cfg.metrics_db.exists()


def test_dry_run_never_lists_a_ticket_set_aside_for_later(repo, capsys):
    """ADR 17 item 3: .softfield/tasks/later/ waits aside."""
    _add_task(repo, "m1-01-thing")
    write_task(repo / ".softfield" / "tasks" / "later", "m1-02-aside")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "aside")
    assert loop.run_session(_config(repo), once=False, dry_run=True, escalate=False) is None
    out = capsys.readouterr().out
    assert "m1-01-thing" in out
    assert "m1-02-aside" not in out


def test_dry_run_names_a_milestone_waiting_for_a_sign_off(repo, capsys):
    _waiting_milestones(repo)
    out = _dry_run(repo, capsys)
    assert "   m2-01-held: waits for m1-first's sign-off" in out
    assert "-> m3-01-free: runnable" in out


def test_dry_run_picks_by_the_lists_place_and_prints_each(repo, capsys):
    """F222 D7: m3's card, first on the queue's list, goes before m1's ticket (not on it), and
    the dry run says each one's place, not a number."""
    _milestone_doc(repo, "m3", "> **State:** ready")
    (repo / ".softfield" / "order.txt").write_text("m3\n")
    _add_task(repo, "m1-01-thing")
    path = write_task(repo / ".softfield" / "tasks" / "ready", "m3-01-first")
    path.write_text(path.read_text().replace("milestone: 1\n", "milestone: 3\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    out = _dry_run(repo, capsys)
    assert "-> m3-01-first: runnable, place 1" in out
    assert "   m1-01-thing: runnable, place 2" in out
    assert "priority" not in out
    assert out.index("m3-01-first") < out.index("m1-01-thing")
    assert "next: m3-01-first" in out


def test_dry_run_runs_what_a_higher_ticket_waits_for_in_its_place_and_says_so(repo, capsys):
    """F173 D6, D7: f15-06 (at 4) waits for f63-01 (at 14), so f63-01 goes before F132 (at 5)."""
    _on_card(repo, "f15-06-card-actions", 4, deps="[f63-01-desk-order]")
    _on_card(repo, "f63-01-desk-order", 14)
    _on_card(repo, "f132-01-one", 5)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    out = _dry_run(repo, capsys)
    assert "-> f63-01-desk-order: runnable, early for f15-06-card-actions, developer ticket" in out
    assert "   f132-01-one: runnable, place 2, developer ticket" in out
    assert out.index("f63-01-desk-order:") < out.index("f132-01-one:")
    assert "next: f63-01-desk-order" in out


def test_dry_run_names_a_reviews_fix_next(repo, capsys):
    _on_card(repo, "f1-01-first", 1)
    _on_card(repo, "f30-05-fix", 30)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    state_path = _config(repo).runs_dir / "state.json"
    state = load_state(state_path)
    state.review_counts["f30"] = [2]
    save_state(state, state_path)
    assert "next: f30-05-fix" in _dry_run(repo, capsys)


def test_dry_run_lists_the_fast_lane_first(repo, capsys):
    _on_card(repo, "f1-01-first", 1)
    _on_card(repo, "f9-01-lane", 9)
    _fast_lane(repo, "f9", 9)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    out = _dry_run(repo, capsys)
    assert "-> f9-01-lane: runnable, fast lane, place 2, developer ticket" in out
    assert out.index("f9-01-lane:") < out.index("f1-01-first:")
    assert "next: f9-01-lane" in out


def test_a_signed_off_milestone_releases_the_tickets_waiting_for_it(repo, capsys):
    _waiting_milestones(repo)
    (repo / ".softfield" / "cards" / "m1-first.md").write_text(
        "# Milestone M1: a theme\n\n> **Status: done.** Signed off by the owner on 2026-10-03.\n"
    )
    out = _dry_run(repo, capsys)
    assert "-> m2-01-held: runnable" in out


def test_the_done_tag_releases_them_too(repo, capsys):
    _waiting_milestones(repo)
    git(repo, "tag", "m1-first-done")
    assert "-> m2-01-held: runnable" in _dry_run(repo, capsys)


def test_dry_run_lists_a_due_review_first(repo, capsys):
    _two_milestones(repo)
    git(repo, "mv", ".softfield/tasks/ready/f9-02-last.md", ".softfield/tasks/done/f9-02-last.md")
    git(repo, "commit", "-q", "-m", "f9 done")
    out = _dry_run(repo, capsys)
    assert "-> review F9: runnable, F9's tickets are all done" in out
    assert "   f10-01-next: runnable, place 1, developer ticket" in out
    assert "next: review F9" in out


def test_dry_run_prints_the_pickers_list_with_reasons_and_until_when(repo, capsys):
    """f8-02: queued jobs (f8 D1) and tickets in `dispatch.plan`'s order; a row whose
    `not_before` is ahead is skipped, and says until when."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    at = session.now()
    later = at + timedelta(hours=3)
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name)
        for kind, subject, reason, not_before in (
            ("checkpoint", "m1", "after m1-01 and m1-02 merged", None),
            ("escalation", "m1-03", "m1-03: tests still failing", later.isoformat()),
        ):
            metrics.queue_job(conn, project, kind, subject, reason, at.isoformat(), not_before)
    finally:
        conn.close()
    out = _dry_run(repo, capsys)
    until = later.astimezone(at.tzinfo)
    assert (
        f"   escalation m1-03: waits until {until:%a} {until.day} {until:%b %H:%M},"
        " m1-03: tests still failing"
    ) in out
    assert "-> checkpoint m1: runnable, after m1-01 and m1-02 merged" in out
    assert "   m1-01-thing: runnable, place 1, developer ticket" in out
    assert out.index("escalation m1-03") < out.index("checkpoint m1") < out.index("m1-01-thing")
    assert "next: checkpoint m1" in out


def test_a_job_in_waits_keeps_its_place_in_the_factorys_plan(repo):
    """F355 D1: it is shown with what waits, and keeps its order and number."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    at = session.now()
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name)
        later = (at + timedelta(hours=3)).isoformat()
        metrics.queue_job(conn, project, "escalation", "m1-03", "why", at.isoformat(), later)
    finally:
        conn.close()
    lines = factory_plan.factory_plan([cfg], at).lines
    assert [(line.subject, line.group) for line in lines] == [
        ("m1-03", dispatch.WAITS),
        ("m1-01-thing", dispatch.GO),
    ]


def test_dry_run_lists_a_parked_escalation_first_once_its_reset_has_passed(repo, capsys):
    """Today's order (ADR 22, Risk): `_resume_support` before any ticket."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    state = load_state(cfg.runs_dir / "state.json")
    past = (session.now() - timedelta(minutes=5)).isoformat()
    state.parked["escalation:m1-00-old"] = {"kind": "escalation", "resets_at": past}
    save_state(state, cfg.runs_dir / "state.json")
    out = _dry_run(repo, capsys)
    assert "-> escalation m1-00-old: runnable, parked for a Claude limit" in out
    assert "   m1-01-thing: runnable" in out


def test_dry_run_shows_every_line_paused_by_the_owner(repo, capsys):
    """f5-18: pause is a state of the pick (ADR 22 item 5)."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    save_state(State(owner_pause=session.now().isoformat()), cfg.runs_dir / "state.json")
    out = _dry_run(repo, capsys)
    assert "   m1-01-thing: paused by you, place 1, developer ticket" in out
    assert "next: nothing" in out


def test_dry_run_says_a_project_paused_by_you_holds_its_tickets(repo, capsys):
    """F124 D4: the project's own pause is the factory's wait, for it alone."""
    _add_task(repo, "m1-01-thing")
    _pause_project(repo, session.now().isoformat())
    out = _dry_run(repo, capsys)
    assert "   m1-01-thing: paused by you, place 1, developer ticket" in out
    assert "next: nothing" in out


def test_dry_run_shows_the_planner_waiting_for_the_resume(repo, capsys):
    """ADR 54 items 1 and 4: the owner's message to the lead waits for their resume too."""
    _add_task(repo, "m1-01-thing")
    cfg = _config(repo)
    save_state(State(owner_pause=session.now().isoformat()), cfg.runs_dir / "state.json")
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name)
        metrics.queue_job(
            conn, project, "planner", "f7#1", "your message on F7", session.now().isoformat()
        )
    finally:
        conn.close()
    out = _dry_run(repo, capsys)
    assert "planner f7#1: waits for your resume, your message on F7" in out
    assert "   m1-01-thing: paused by you, place 1, developer ticket" in out
    assert "next: nothing" in out


def test_dry_run_lists_a_starred_threads_reply_first(repo, capsys):
    """F333 D2: the plan the Queue page shows is the runner's, a starred thread's reply first."""
    cfg = _config(repo)
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name)
        at = session.now().isoformat()
        metrics.queue_job(conn, project, "planner", "f7#1", "your message on F7", at)
        metrics.queue_job(conn, project, "planner", "f8#2", "your message on F8", at)
        metrics.set_thread_starred(conn, metrics.planner_thread(conn, project, "f8", at)["id"], at)
    finally:
        conn.close()
    out = _dry_run(repo, capsys)
    assert out.index("planner f8#2") < out.index("planner f7#1")


def test_dry_run_lists_no_review_once_its_done(repo, capsys):
    _two_milestones(repo)
    git(repo, "mv", ".softfield/tasks/ready/f9-02-last.md", ".softfield/tasks/done/f9-02-last.md")
    git(repo, "commit", "-q", "-m", "f9 done")
    cfg = _config(repo)
    save_state(
        replace(load_state(cfg.runs_dir / "state.json"), review_stop={"f9": "clean"}),
        cfg.runs_dir / "state.json",
    )
    out = _dry_run(repo, capsys)
    assert "review F9" not in out  # each line names its project, here the test's folder
    assert "-> f10-01-next: runnable" in out


def _parked_last_attempt(cfg: Config, subject: str, created: datetime) -> None:
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, cfg.project_name, repo=str(cfg.repo))
        row = metrics.queue_job(
            conn, project, "last-attempt", subject, "failed", created.isoformat()
        )
        later = (session.now() + timedelta(hours=3)).isoformat()
        conn.execute("UPDATE work_queue SET not_before = ? WHERE id = ?", (later, row))
        conn.commit()
    finally:
        conn.close()


def test_the_plan_names_the_older_last_resort_next_before_any_pre_review(
    repo, fake_clock, monkeypatch
):
    """F294 D4: with nothing that can go, "Next:" names the older parked last attempt, not the
    pre-review; with a ticket that can go, that ticket."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-thing")
    cfg = replace(_config(repo), roles=IDLE_ROLES)
    monkeypatch.setattr(factory_plan, "pre_review_pick", lambda *a: "m1")
    _parked_last_attempt(cfg, "m1-02-thing", session.now() - timedelta(hours=2))
    _parked_last_attempt(cfg, "m1-01-thing", session.now() - timedelta(hours=1))
    plan = factory_plan.factory_plan([cfg], session.now())
    assert plan.picked is None
    assert plan.next_up == "m1-02-thing's last attempt: Copilot's direction, then the local model"
    assert plan.facts[-1] == f"Next: {plan.next_up} ({cfg.project_name})"
    _add_task(repo, "m1-03-thing")
    goes = factory_plan.factory_plan([cfg], session.now())
    assert goes.next_up == "m1-03-thing"


def test_the_plan_lists_the_pre_review_as_a_job_that_goes_when_nothing_else_can(
    repo, fake_clock, monkeypatch
):
    """F279 D12: with a pre-review due, its row is in group `jobs`; it is the pick with nothing
    else to start, and is in `waits`, its place kept, when a ticket can go (F355 D1)."""
    cfg = replace(_config(repo), roles=IDLE_ROLES)
    monkeypatch.setattr(factory_plan, "pre_review_pick", lambda *a: "m1")
    metrics.open_db(cfg.metrics_db).close()
    plan = factory_plan.factory_plan([cfg], session.now())
    [line] = [line for line in plan.lines if line.kind == "pre-review"]
    assert (line.subject, line.group, line.who, line.waits) == ("m1", dispatch.JOBS, None, None)
    assert line.reason == "Copilot reads it while Claude is out"
    assert plan.lines[plan.picked or 0] is line
    _add_task(repo, "m1-01-thing")
    busy = factory_plan.factory_plan([cfg], session.now())
    [line] = [line for line in busy.lines if line.kind == "pre-review"]
    assert (line.group, line.waits) == (dispatch.WAITS, "goes when nothing else can start")
    assert [line.subject for line in busy.lines] == ["m1", "m1-01-thing"]
    assert busy.lines[busy.picked or 0].subject == "m1-01-thing"


def test_the_plan_has_no_pre_review_line_when_none_is_due(repo, fake_clock, monkeypatch):
    cfg = replace(_config(repo), roles=IDLE_ROLES)
    monkeypatch.setattr(factory_plan, "pre_review_pick", lambda *a: None)
    plan = factory_plan.factory_plan([cfg], session.now())
    assert [line for line in plan.lines if line.kind == "pre-review"] == []


def _both_choose(repo: Path, capsys) -> tuple[str | None, str | None]:
    """The next ticket, by the runner's pick and by the dry run, from the same state."""
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    capsys.readouterr()
    s = runs.open_session(_config(repo))
    ready = load_dir(s.tasks_dir("ready"), 150)
    task = loop._next_task(s, ready, set(), set())
    runs.close_session(s)
    capsys.readouterr()
    last = _dry_run(repo, capsys).strip().splitlines()[-1]
    dry = last.removeprefix("next: ")
    return (task.id if task else None), (None if dry == "nothing" else dry)


def _lead_and_developer(repo: Path) -> None:
    _on_card(repo, "f1-01-lead", 1, agent="lead")
    _on_card(repo, "f2-01-thing", 2)


def _parked_past_its_reset(repo: Path) -> None:
    """f3-01, a lead ticket Claude's limit stopped mid-work, its reset passed."""
    _on_card(repo, "f3-01-parked", 3, agent="lead")
    path = _config(repo).runs_dir / "state.json"
    state = load_state(path)
    state.parked["f3-01-parked"] = {
        "kind": "lead-ticket",
        "branch": "task/f3-01-parked",
        "session_id": "s1",
        "resets_at": (THURSDAY - timedelta(hours=1)).isoformat(),
    }
    save_state(state, path)


@pytest.mark.parametrize(
    ("used", "resets", "five_hour", "lever", "lane", "parked", "tickets", "expected"),
    [
        pytest.param(0.65, LINE_33, 0.07, False, False, False, "both", "f2-01-thing", id="over"),
        pytest.param(
            0.65, LINE_33, 0.07, False, False, False, "lead", "f1-01-lead", id="over-only-lead"
        ),
        pytest.param(0.80, LINE_33, 0.07, False, False, False, "both", "f2-01-thing", id="mark"),
        pytest.param(
            0.80, LINE_33, 0.07, False, False, False, "lead", "f1-01-lead", id="mark-only-lead"
        ),
        pytest.param(1.0, LINE_33, 0.07, False, False, False, "lead", None, id="week-full"),
        pytest.param(1.0, LINE_33, 0.07, False, False, False, "both", "f2-01-thing", id="full-dev"),
        pytest.param(
            0.10, LINE_33, 0.80, False, False, False, "lead", "f1-01-lead", id="five-only-lead"
        ),
        pytest.param(0.10, LINE_33, 1.0, False, False, False, "lead", None, id="five-full"),
        pytest.param(0.10, LINE_33, 1.0, False, False, False, "both", "f2-01-thing", id="five-dev"),
        pytest.param(0.20, LINE_33, 0.07, False, False, False, "both", "f1-01-lead", id="under"),
        pytest.param(0.65, LINE_33, 0.07, True, False, False, "both", "f1-01-lead", id="lever"),
        pytest.param(0.65, LINE_33, 0.07, False, True, False, "both", "f1-01-lead", id="lane"),
        pytest.param(0.72, LAST_10, 0.07, False, False, False, "both", "f1-01-lead", id="last-10"),
        pytest.param(0.10, LINE_33, 0.80, False, False, False, "both", "f2-01-thing", id="five"),
        pytest.param(0.65, LINE_33, 0.07, False, False, True, "both", "f3-01-parked", id="parked"),
    ],
)
def test_the_runner_and_the_dry_run_choose_the_same_next_ticket(
    repo, fake_clock, capsys, used, resets, five_hour, lever, lane, parked, tickets, expected
):
    """ADR 44 item 9: on 2026-11-04 the dry run said lead tickets waited, and the runner started
    bug-59."""
    _week_read(repo, used, resets, five_hour)
    if tickets == "both":
        _lead_and_developer(repo)
    else:
        _on_card(repo, "f1-01-lead", 1, agent="lead")
    if lever:
        _switch_on(repo, "week")
    if lane:
        _fast_lane(repo, "f1", 1)
    if parked:
        _parked_past_its_reset(repo)
    assert _both_choose(repo, capsys) == (expected, expected)
    if tickets == "lead" and expected is None:  # held at the limit: no park and no desk item
        assert _state(repo).parked == {} and _rows(repo, "owner_items") == []


def test_the_dry_run_reads_a_refusal_as_the_runner_does(repo, fake_clock, capsys):
    """F219 D3: one set of windows. A refusal rests the week, and the lead ticket waits."""
    _week_read(repo, 0.10, LINE_33)
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(conn, "claude-sonnet", THURSDAY.isoformat(), "refusal")
    conn.close()
    _lead_and_developer(repo)
    assert _both_choose(repo, capsys) == ("f2-01-thing", "f2-01-thing")


def test_with_the_week_resting_after_a_refusal_no_lead_ticket_fills_the_gap(
    repo, fake_clock, capsys
):
    """ADR 50 item 3: only Claude's real limit stops lead work, a rest included."""
    _week_read(repo, 0.65, LINE_33)
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(conn, "claude-sonnet", THURSDAY.isoformat(), "refusal")
    conn.close()
    _on_card(repo, "f1-01-lead", 1, agent="lead")
    assert _both_choose(repo, capsys) == (None, None)


def test_the_dry_runs_lead_line_says_the_limit_a_parked_job_keeps_it_behind(
    repo, fake_clock, capsys
):
    """F219's review: the pick leaves a lead ticket while a review is parked for a limit, and the
    line said "runnable" beside it."""
    _week_read(repo, 0.10, LINE_33)
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    resets = (THURSDAY + timedelta(hours=1)).isoformat()
    metrics.queue_job(conn, project, "review", "m9", "its review", THURSDAY.isoformat(), resets)
    conn.close()
    _lead_and_developer(repo)
    out = _dry_run(repo, capsys)
    assert "f1-01-lead: Claude is limited until" in out
    assert out.strip().splitlines()[-1] == "next: f2-01-thing"


def test_over_the_line_a_fast_lane_ticket_waits_while_a_window_rests(repo, fake_clock, capsys):
    """ADR 35 item 5: the lane gets past the line and the reserves, never a real limit."""
    _week_read(repo, 0.65, LINE_33)
    conn = metrics.open_db(_config(repo).metrics_db)
    metrics.add_usage_event(conn, "claude-sonnet", THURSDAY.isoformat(), "refusal")
    conn.close()
    _lead_and_developer(repo)
    _fast_lane(repo, "f1", 1)
    assert _both_choose(repo, capsys) == ("f2-01-thing", "f2-01-thing")


def test_a_protected_developer_ticket_is_held_as_the_lead_ticket_it_is(repo, fake_clock, capsys):
    """F219's Context: the pick tells a lead ticket as the dry run does, by `router.lead_only`."""
    _week_read(repo, 0.65, LINE_33)
    _on_card(repo, "f1-01-protected", 1)
    path = repo / ".softfield" / "tasks" / "ready" / "f1-01-protected.md"
    path.write_text(path.read_text().replace("  - coucou/thing.py\n", "  - runner/a.py\n", 1))
    (repo / ".softfield" / "protected-paths.txt").write_text("runner/**\n")
    _on_card(repo, "f2-01-thing", 2)
    assert _both_choose(repo, capsys) == ("f2-01-thing", "f2-01-thing")


ROOM_ORDER = "Your board's order; Claude has room, so it takes developer tickets too"


@pytest.mark.parametrize("lead_first", [True, False])
def test_with_room_the_boards_order_stands_and_the_plan_says_so(repo, fake_clock, lead_first):
    """ADR 66 items 5 and 6."""
    _room_at(repo, fake_clock)
    (_lead_task if lead_first else _add_task)(repo, "m1-01-first")
    (_add_task if lead_first else _lead_task)(repo, "m1-02-second")
    cfg = replace(_config(repo), roles=LAST_TRY)
    plan = factory_plan.factory_plan([cfg], session.now())
    assert plan.next_up == "m1-01-first"
    assert plan.sentence == ROOM_ORDER
    fake_clock[0] += timedelta(minutes=1)
    _room_at(repo, fake_clock, week=0.33)
    without = factory_plan.factory_plan([cfg], session.now())
    assert (without.next_up, without.sentence) == ("m1-01-first", BOARD_ORDER)


def test_dry_run_lists_a_lane_cards_checkpoint_first_in_the_lane(repo, capsys):
    _lane_checkpoint(repo, fast_lane=True)
    out = _dry_run(repo, capsys)
    assert "Fast lane:\n-> checkpoint f9: runnable, after f9-01-first merged" in out
    assert out.index("checkpoint f9") < out.index("planner f20")
    assert "next: checkpoint f9" in out


def test_dry_run_lists_a_lane_cards_review_first_in_the_lane(repo, capsys):
    _f9_review_due(repo, fast_lane=True)
    out = _dry_run(repo, capsys)
    assert "-> review F9: runnable, F9's tickets are all done" in out
    assert "next: review F9" in out


def test_the_dry_run_names_a_pre_review_as_next_when_nothing_else_runs(capsys):
    at = session.now()
    pre_review = "Copilot's pre-review of F285"
    factory_plan.print_plan(
        dispatch.FactoryPlan(at, None, "Your board's order", (), (), pre_review)
    )
    assert "next: Copilot's pre-review of F285" in capsys.readouterr().out
    factory_plan.print_plan(dispatch.FactoryPlan(at, None, "Your board's order", (), ()))
    assert "next: nothing" in capsys.readouterr().out


def test_run_this_now_may_use_the_reserve_but_not_pass_a_limit_with_claude_alone(repo, fake_clock):
    """F415 D5: only what holds the fast lane holds the row the owner asked for."""
    _add_task(repo, "m1-01-thing")
    _claude_at(repo, 0.80)
    [line] = factory_plan.factory_plan([_claude_alone(repo)], THURSDAY).lines
    assert line.group == dispatch.WAITS and dispatch.held_by(line.waits) is None
    _claude_at(repo, 1.0, age=timedelta(minutes=1))
    [line] = factory_plan.factory_plan([_claude_alone(repo)], THURSDAY).lines
    assert line.waits is not None and dispatch.held_by(line.waits) == line.waits


def test_dry_run_says_an_archived_projects_tickets_are_archived(repo, capsys):
    """F262 D3: the archive holds as the pause does, and says its own word."""
    _add_task(repo, "m1-01-thing")
    _pause_project(repo, metrics.ARCHIVED)
    out = _dry_run(repo, capsys)
    assert "   m1-01-thing: archived, place 1, developer ticket" in out
    assert "next: nothing" in out


def _two_projects(repo: Path, tmp_path_factory) -> tuple[Config, Config]:
    """The first project has a developer ticket that can go; the second a queued checkpoint."""
    second = _second_project(repo, tmp_path_factory)
    _add_task(repo, "m1-01-thing")
    _queue_job(second, "checkpoint", "m1", "after m1-01 merged")
    return _config(repo), second


def test_the_factorys_plan_lists_every_projects_jobs_before_any_ticket(repo, tmp_path_factory):
    """F279 D3: the second project's checkpoint goes before the first project's ticket."""
    first, second = _two_projects(repo, tmp_path_factory)
    plan = factory_plan.factory_plan([first, second], session.now())
    assert [(ln.project, ln.kind, ln.subject, ln.group, ln.who) for ln in plan.lines] == [
        (second.project_name, "checkpoint", "m1", "jobs", None),
        (first.project_name, "ticket", "m1-01-thing", "go", "developer"),
    ]
    assert plan.lines[0].waits is None  # Claude is free: the checkpoint goes (bug-21)
    assert (plan.picked, plan.next_up) == (0, "checkpoint m1")
    assert plan.sentence == "Your board's order, the lead and developers alike"
    assert plan.facts[-1] == f"Next: checkpoint m1 ({second.project_name})"
    ticket = plan.lines[1]
    assert (ticket.title, ticket.card, ticket.preflight) == ("Make the thing work.", "m1", ())


OWN_WORK = "a ticket's own work goes before the tickets"


def test_a_queued_jobs_line_says_the_rule_that_puts_it_there(repo, capsys):
    """F386 D1: the title is the row's reason, the reason the dispatch order's rule; the dry
    run keeps printing the row's reason."""
    cfg = _config(repo)
    rules = {
        "planner": CONVERSATIONS,
        "setup": CONVERSATIONS,
        "escalation": OWN_WORK,
        "last-attempt": OWN_WORK,
        "checkpoint": BEFORE_TICKETS,
        "report": BEFORE_TICKETS,
        "review": BEFORE_TICKETS,
        "mystery": "why mystery",
    }
    for kind in rules:
        _queue_job(cfg, kind, f"f1-{kind}", f"why {kind}")
    plan = factory_plan.factory_plan([cfg], session.now())
    assert {ln.kind: (ln.title, ln.reason) for ln in plan.lines} == {
        kind: (f"why {kind}", rule) for kind, rule in rules.items()
    }
    factory_plan.print_plan(plan)
    assert "why planner" in capsys.readouterr().out


def test_a_queued_job_in_the_fast_lane_says_so_first(repo):
    """F386 D1: as a lane ticket's reason does."""
    _fast_lane(repo, "f9", 1)
    ticket = write_task(repo / ".softfield" / "tasks" / "escalated", "f9-01-lane")
    ticket.write_text(ticket.read_text().replace("milestone: 1\n", "milestone: f9\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "escalated")
    cfg = _config(repo)
    _queue_job(cfg, "escalation", "f9-01-lane", "f9-01-lane failed")
    [line] = factory_plan.factory_plan([cfg], session.now()).lines
    assert line.group == dispatch.LANE
    assert (line.title, line.reason) == ("f9-01-lane failed", f"fast lane, {OWN_WORK}")


def test_a_tickets_preflight_problems_are_in_its_line(repo):
    _add_task(repo, "m1-01-thing")
    task = repo / ".softfield" / "tasks" / "ready" / "m1-01-thing.md"
    task.write_text(
        task.read_text().replace("`coucou/thing.py`\n\n### Steps", "`render.js`\n\n### Steps")
    )
    git(repo, "commit", "-qam", "bare name")
    [line] = factory_plan.factory_plan([_config(repo)], session.now()).lines
    assert line.preflight == ("referenced path does not exist: render.js",)


def test_over_pace_the_plan_says_so_with_the_weeks_reading_and_the_developers_runway(
    repo, fake_clock
):
    """F279 D4: the runner's words for what drives the order; the owner's pause comes first."""
    _week_read(repo, 0.65, LINE_33)
    _lead_and_developer(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    cfg = _config(repo)
    plan = factory_plan.factory_plan([cfg], THURSDAY)
    assert plan.sentence == "Over pace: developers first, the lead when nothing else can"
    week = r"Claude's week 65% used, today's pace \d+%; resets \w+ \d+ \w+ \d\d:\d\d"
    assert re.fullmatch(week, plan.facts[0])
    assert plan.facts[1] == "1 developer ticket can go now"
    by_id = {line.subject: line for line in plan.lines}
    assert by_id["f2-01-thing"].group == by_id["f1-01-lead"].group == "go"
    assert plan.picked is not None and plan.lines[plan.picked].subject == "f2-01-thing"
    save_state(State(owner_pause=THURSDAY.isoformat()), cfg.runs_dir / "state.json")
    paused = factory_plan.factory_plan([cfg], THURSDAY)
    assert paused.sentence.startswith("Paused by you since ")
    assert (paused.picked, paused.next_up) == (None, "nothing")


def _order(plan) -> list[str]:
    return [ln.subject for ln in plan.lines if ln.kind == "ticket" and ln.group == "go"]


def test_over_pace_the_plan_puts_another_projects_developer_ticket_before_the_lead_one(
    repo, tmp_path_factory, fake_clock
):
    """F279 D5: the first project's lead ticket fills the gap after the second's developer
    ticket, and the plan lists them in the order they run."""
    first, second = _two_projects_with(repo, tmp_path_factory, "lead", "developer", 0.65)
    plan = factory_plan.factory_plan([first, second], THURSDAY)
    assert _order(plan) == ["f2-01-b", "f1-01-a"]
    assert plan.picked == 0 and plan.lines[0].subject == "f2-01-b"


def test_over_pace_a_projects_own_lead_tickets_list_after_every_developer_ticket(
    repo, tmp_path_factory, fake_clock
):
    """F279 D5, review: the first project's lead ticket sits above its own developer ticket on
    the board, yet over the pace both projects' developer tickets are listed before it, as
    `project_round`'s two passes run them."""
    first, second = _two_projects_with(repo, tmp_path_factory, "lead", "developer", 0.65)
    _on_card(first.repo, "f3-01-c", 2)
    git(first.repo, "add", "-A")
    git(first.repo, "commit", "-q", "-m", "a developer ticket")
    plan = factory_plan.factory_plan([first, second], THURSDAY)
    assert _order(plan) == ["f3-01-c", "f2-01-b", "f1-01-a"]
    assert plan.picked == 0 and plan.lines[0].subject == "f3-01-c"


def test_over_pace_with_no_developer_ticket_anywhere_the_first_lead_ticket_goes(
    repo, tmp_path_factory, fake_clock
):
    first, second = _two_projects_with(repo, tmp_path_factory, "lead", "lead", 0.65)
    plan = factory_plan.factory_plan([first, second], THURSDAY)
    assert _order(plan)[0] == "f1-01-a"
    assert plan.picked is not None and plan.lines[plan.picked].subject == "f1-01-a"


def test_under_pace_the_first_projects_lead_ticket_goes_first(repo, tmp_path_factory, fake_clock):
    first, second = _two_projects_with(repo, tmp_path_factory, "lead", "developer", 0.20)
    plan = factory_plan.factory_plan([first, second], THURSDAY)
    assert _order(plan) == ["f1-01-a", "f2-01-b"]
    assert plan.picked == 0 and plan.lines[0].subject == "f1-01-a"


def test_the_developers_runway_is_the_median_tickets_minutes():
    assert (
        factory_plan._runway(2, [10.0, 17.5, 25.0])
        == "2 developer tickets can go now, about 35 min"
    )
    assert factory_plan._runway(1, []) == "1 developer ticket can go now"
    assert factory_plan._runway(0, [10.0]) == "No developer ticket can go now"


def test_at_claudes_limit_the_plan_says_until_when_and_a_checkpoint_would_park_or_stand_in(
    repo, fake_clock
):
    """F279 D4, bug-21: the run picks a queued job with no windows and it parks itself or goes
    to a stand-in as it starts; the plan says so, not "waits"."""
    _week_read(repo, 1.0, LINE_33)
    _lead_and_developer(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    cfg = _config(repo)
    _queue_job(cfg, "checkpoint", "f1", "after f1-01 merged")
    plan = factory_plan.factory_plan([cfg], THURSDAY)
    until = dispatch._when(LINE_33, THURSDAY)
    assert plan.sentence == f"Claude at its limit until {until}: developers only"
    [checkpoint] = [line for line in plan.lines if line.kind == "checkpoint"]
    assert checkpoint.waits == f"waits for Claude's reset, {until}"
    assert checkpoint.group == "waits"
    assert plan.picked is not None and plan.lines[plan.picked].subject == "f2-01-thing"


def test_past_the_five_hour_mark_the_jobs_still_go_and_the_plan_names_that_window(repo, fake_clock):
    """F279 D10, D11, ADR 50 items 3 and 4: only the real limit holds Claude's jobs; the
    sentence and the first fact name the window that sets the order."""
    _week_read(repo, 0.20, LINE_33, five_hour=0.79)
    _lead_and_developer(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    cfg = _config(repo)
    _queue_job(cfg, "checkpoint", "f1", "after f1-01 merged")
    _queue_job(cfg, "planner", "f1", "your message on F1")
    plan = factory_plan.factory_plan([cfg], THURSDAY)
    jobs = [line for line in plan.lines if line.kind != "ticket"]
    assert len(jobs) == 2
    assert [(line.waits, line.group) for line in jobs] == [(None, "jobs")] * 2
    assert plan.picked is not None and plan.lines[plan.picked] == jobs[0]
    assert (
        plan.sentence
        == "Past Claude's 5-hour mark: developers first, the lead when nothing else can"
    )
    reading = r"Claude's 5-hour window 79% used, past its 75% mark; resets \w+ \d+ \w+ \d\d:\d\d"
    assert re.fullmatch(reading, plan.facts[0])


def test_under_the_five_hour_mark_the_week_over_its_pace_reads_as_before(repo, fake_clock):
    _week_read(repo, 0.65, LINE_33, five_hour=0.40)
    _lead_and_developer(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    plan = factory_plan.factory_plan([_config(repo)], THURSDAY)
    assert plan.sentence == "Over pace: developers first, the lead when nothing else can"
    assert plan.facts[0].startswith("Claude's week 65% used")


STARRED = "starred: goes before your other replies; only the fast lane goes first"


def test_the_factorys_plan_lists_starred_replies_before_every_projects_other_jobs(
    repo, tmp_path_factory, fake_clock
):
    """F414 D2: the Queue page shows the order the round takes."""
    first, second = _config(repo), _second_project(repo, tmp_path_factory)
    _queue_job(first, "planner", "f7#1", "your message on F7")
    _queue_job(first, "planner", "f6#3", "your message on F6")
    _queue_job(second, "planner", "f8#2", "your message on F8")
    _queue_job(second, "checkpoint", "m1", "after m1-01 merged")
    _star(second, "f8")
    _star(first, "f6")
    plan = factory_plan.factory_plan([first, second], session.now())
    assert [(ln.project, ln.subject, ln.reason) for ln in plan.lines] == [
        (first.project_name, "f6#3", STARRED),
        (second.project_name, "f8#2", STARRED),
        (first.project_name, "f7#1", CONVERSATIONS),
        (second.project_name, "m1", BEFORE_TICKETS),
    ]
    assert (plan.picked, plan.next_up) == (0, "planner f6#3")


def test_softfield_runs_dry_run_prints_one_list_for_every_project_and_writes_nothing(
    repo, tmp_path_factory, monkeypatch, capsys
):
    first, second = _two_projects(repo, tmp_path_factory)
    monkeypatch.setattr(cli, "_project_configs", lambda: [first, second])
    assert cli._run_projects(argparse.Namespace(dry_run=True), False) == 0
    out = capsys.readouterr().out
    assert out.startswith("Your board's order, the lead and developers alike\n")
    assert f"-> checkpoint m1: runnable, after m1-01 merged  [{second.project_name}]" in out
    assert f"   m1-01-thing: runnable, place 1, developer ticket  [{first.project_name}]" in out
    assert out.count("->") == 1 and out.count("next: ") == 1
    assert out.strip().splitlines()[-1] == "next: checkpoint m1"
    assert not first.runs_dir.exists() and not second.runs_dir.exists()
    conn = metrics.open_db(first.metrics_db)
    try:
        assert metrics.latest_queue_plan(conn) is None
    finally:
        conn.close()


def test_the_plan_lists_a_new_projects_setup_first_and_says_why(
    repo, tmp_path_factory, fake_clock, capsys
):
    """F277 D4."""
    first, second = _being_set_up(repo, tmp_path_factory)
    _other_work(first, "lane ticket")
    _other_work(first, "starred reply")
    plan = factory_plan.factory_plan([first, second], session.now())
    top = plan.lines[0]
    assert (top.project, top.kind, top.subject) == (second.project_name, "setup", "m1")
    assert (top.group, top.waits) == (dispatch.LANE, None)
    assert top.reason == "a new project's setup goes before everything else"
    assert (plan.picked, plan.next_up) == (0, "setup m1")
    why = dispatch.picked_why(plan, second.project_name, dispatch.Pick("setup", "m1", ""))
    assert why is not None and why["reason"] == top.reason
    factory_plan.print_plan(plan)
    out = capsys.readouterr().out.splitlines()
    assert out[out.index("Fast lane:") + 1].startswith("-> setup m1:")
    save_state(State(owner_pause=THURSDAY.isoformat()), second.runs_dir / "state.json")
    held = factory_plan.factory_plan([first, second], session.now()).lines[0]
    assert (held.kind, held.group, held.waits) == ("setup", dispatch.LANE, dispatch.RESUME_WAIT)


def test_the_plan_of_a_setup_alone_says_no_fast_lane(repo, fake_clock):
    _started_from_the_page(repo)
    plan = factory_plan.factory_plan([_config(repo)], session.now())
    assert plan.lines[0].group == dispatch.LANE
    assert "fast lane" not in plan.sentence.lower()
