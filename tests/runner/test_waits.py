"""How the runner waits on Claude's limits (`runner/waits.py`), on a real temporary git repo
with Claude faked: the hold, parking a review, waiting for room, the reserve and its switches, the
5-hour window, a fresh reading, and a developer ticket with Claude alone."""

import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from runner import allowance, claude, dispatch, factory_plan, loop, metrics, runs, session, waits
from runner.agents import JobResult, Reading
from runner.claude import ClaudeJob, UsageLimited
from runner.config import Config
from runner.report import SessionReport
from runner.state import load_state, save_state
from runner.tasks import load_dir
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_loop import (
    COPILOT,
    FIVE_RESETS,
    LAST_TRY,
    LINE_33,
    LOOK,
    MONDAY,
    RESET,
    ROLES,
    _add_task,
    _ask_from_the_dashboard,
    _claude_alone,
    _claude_at,
    _config,
    _dry_run,
    _escalate_on_protected,
    _f9_review_due,
    _fast_lane,
    _idles,
    _implement,
    _lead_implements,
    _lead_task,
    _lead_writes,
    _milestone_doc,
    _on_card,
    _passes,
    _pause_project,
    _readings_at,
    _real_turn,
    _rows,
    _run,
    _says,
    _state,
    _switch_on,
    _week_read,
)

REAL_FRESH_READING = waits.fresh_reading  # conftest's `_no_probe` stubs it for every test
LINE_47 = MONDAY - timedelta(days=3.3)  # 3.7 days in: 0.7 × (3.7/7 + 1/7) = 47%


def test_over_the_line_a_planner_job_a_review_and_a_checkpoint_may_start(repo, fake_clock):
    """ADR 44 items 4 and 5: `claude_hold` is what holds them as they start."""
    _week_read(repo, 0.65, LINE_33)
    s = runs.open_session(_config(repo))
    assert waits.claude_hold(s, THURSDAY) is None
    runs.close_session(s)


def test_at_80_percent_claude_holds_no_support_job_but_at_100_or_resting_it_does(repo, fake_clock):
    """ADR 50 items 3 and 4: a review, a direction, an escalation and a checkpoint all start
    through `claude_hold`; the 5-hour mark doesn't hold them, the real limit does."""
    _claude_at(repo, 0.80)
    s = runs.open_session(_config(repo))
    assert waits.claude_hold(s, THURSDAY) is None
    runs.close_session(s)
    _claude_at(repo, 1.0, age=timedelta(minutes=1))
    s = runs.open_session(_config(repo))
    hold = waits.claude_hold(s, THURSDAY)
    assert hold is not None and not hold.five_hour and hold.until >= FIVE_RESETS
    runs.close_session(s)


def test_at_the_5_hour_mark_no_cards_review_parks(repo, fake_clock):
    """ADR 50 item 3 (it replaces F242 D3's two reserves for the lane card only)."""
    _claude_at(repo, 0.80)
    _f9_review_due(repo, fast_lane=True)
    s = runs.open_session(_config(repo), None)
    assert waits.park_review(s, "f9") is False
    assert waits.park_review(s, "f10") is False
    runs.close_session(s)


def test_the_5_hour_switch_lets_the_review_go_at_once(repo, fake_clock, at_the_keyboard):
    _claude_at(repo, 0.80)
    _switch_on(repo, "five_hour")
    waits.wait_for_room(runs.open_session(_config(repo)), "the review")
    assert fake_clock[0] == THURSDAY


def test_at_80_percent_a_named_milestones_review_doesnt_wait(repo, fake_clock, at_the_keyboard):
    """ADR 50 item 3: `runner milestone`'s `wait_for_room` returns at once, switch off."""
    _claude_at(repo, 0.80)
    waits.wait_for_room(runs.open_session(_config(repo)), "the review")
    assert fake_clock[0] == THURSDAY


def test_a_review_parked_for_a_real_limit_keeps_lead_work_from_claude(repo, fake_clock):
    """A review parked at the window's real limit is a limit, as a parked checkpoint is."""
    _claude_at(repo, 1.0)
    s = runs.open_session(_config(repo))
    assert waits.park_review(s, "f9") is True
    assert waits._limits_ahead(s, session.now(), five_hour=False) == [FIVE_RESETS]
    assert waits._limits_ahead(s, session.now()) == [FIVE_RESETS]
    session.park_row(s, "review", "f9", FIVE_RESETS)
    assert waits._limits_ahead(s, session.now(), five_hour=False) == [FIVE_RESETS]


# --- room to spare (ADR 66, F437 D2) ---------------------------------------------------------

LAST_10 = MONDAY - timedelta(hours=16)


def _windows(
    week: float | None,
    five: float = 0.59,
    at: datetime = LINE_47,
    *,
    reserves: tuple[str, ...] = (),
    limited_until: datetime | None = None,
    resting: str = "",
) -> dispatch.Windows:
    """Claude's windows as the runner reads them, the ``week`` left out with no reading."""
    hours = timedelta(hours=1)
    windows = [
        allowance.Window("five_hour", "rolling", 5 * hours, at + 2 * hours, 1.0, five, 0.25, True)
    ]
    if week is not None:
        windows.append(
            allowance.Window("seven_day", "fixed", allowance.WEEK, MONDAY, 1.0, week, 0.3, True)
        )
    windows = [replace(w, cooldown_until=at + hours) if w.name == resting else w for w in windows]
    return dispatch.Windows(windows, limited_until, reserves)


def _sonnet_last(repo) -> Config:
    return replace(_config(repo), roles=LAST_TRY)


@pytest.mark.parametrize(
    ("week", "at", "words"),
    [
        (0.11, LINE_47, "36 points under today's pace"),
        (0.32, LINE_47, "15 points under today's pace"),
        (0.33, LINE_47, None),  # 14 points
        (0.60, LINE_47, None),  # over the line
        (0.68, LAST_10, "32 points left before the reset"),
        (0.85, LAST_10, "15 points left before the reset"),
        (0.86, LAST_10, None),
    ],
)
def test_claude_has_room_from_15_points_under_its_pace_or_left_in_the_last_10(
    repo, week, at, words
):
    found = waits.claude_room(_sonnet_last(repo), _windows(week, at=at), at)
    assert (found.words if found else None) == words


@pytest.mark.parametrize(
    ("windows", "room"),
    [
        ({"five": 0.75}, True),  # at its mark, not past it, as for a lead ticket
        ({"five": 0.80}, False),
        ({"five": 0.80, "reserves": ("five_hour",)}, True),
        ({"five": 0.80, "reserves": ("seven_day",)}, False),
        ({"five": 1.0, "reserves": ("five_hour", "seven_day")}, False),
        ({"week": 1.0, "at": LAST_10, "reserves": ("five_hour", "seven_day")}, False),
        ({"resting": "five_hour", "reserves": ("five_hour", "seven_day")}, False),
        ({"resting": "seven_day", "reserves": ("five_hour", "seven_day")}, False),
        ({"limited_until": LINE_47 + timedelta(hours=1), "reserves": ("five_hour",)}, False),
        ({"limited_until": LINE_47 - timedelta(hours=1)}, True),  # that limit is over
        ({"week": None}, False),  # no reading of the week
    ],
)
def test_the_5_hour_mark_and_any_real_limit_take_the_room_away(repo, windows, room):
    given = {"week": 0.11, **windows}
    at = given.get("at", LINE_47)
    assert (waits.claude_room(_sonnet_last(repo), _windows(**given), at) is not None) is room


def test_no_room_where_claude_isnt_listed_for_the_last_attempt_or_develops_alone(repo):
    windows = _windows(0.11)
    assert waits.claude_room(_config(repo), windows, LINE_47) is None  # local only
    assert waits.claude_room(_claude_alone(repo), windows, LINE_47) is None
    roles = {k: v for k, v in LAST_TRY.items() if k != "last-attempt"}
    assert waits.claude_room(replace(_config(repo), roles=roles), windows, LINE_47) is None


# --- parking and the reserve (ADR 15 items 4, 5 and 10) ------------------------------------


def test_fake_clock_stands_during_subprocess(fake_clock):
    """subprocess calls time.sleep too (first delay 1 ms); it must not move the fake clock."""
    subprocess.run(["sleep", "0.05"], timeout=5)
    assert fake_clock[0] == THURSDAY


def test_subprocess_keeps_the_real_sleep(monkeypatch):
    """A plain counter for ``time.sleep`` must not be touched by ``subprocess.run`` (F399)."""
    calls = 0

    def count_sleep(seconds: float) -> None:
        nonlocal calls
        calls += 1

    monkeypatch.setattr("time.sleep", count_sleep)
    subprocess.run(["sleep", "0.05"], timeout=5)
    assert calls == 0


def test_with_the_week_switch_on_a_lead_ticket_at_the_reserve_runs(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch, capsys
):
    _readings_at(repo, 0.79)
    _switch_on(repo, "week")
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    script, _ = fake_lead
    script.extend([_lead_implements, lambda job, repo_: _lead_writes(repo_, "second")])
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    assert "[y/N]" not in capsys.readouterr().out and fake_clock[0] == THURSDAY
    assert _rows(repo, "owner_items") == []


def test_with_the_week_switch_off_a_lead_ticket_at_the_reserve_goes_after_the_developers(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch, capsys
):
    """ADR 50 item 2: no park and no desk item; the developer's ticket goes first, and the lead
    ticket fills the gap after it."""
    _readings_at(repo, 0.79)
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    script, _ = fake_lead
    script.append(lambda job, repo_: _lead_writes(repo_, "lead"))
    _passes(monkeypatch)
    fake_model.append(_implement)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-02-thing", "done"),
        ("m1-01-lead", "done"),
    ]
    assert _state(repo).parked == {}
    assert _rows(repo, "owner_items") == []
    assert "[y/N]" not in capsys.readouterr().out
    assert fake_clock[0] == THURSDAY  # it didn't sleep till Monday for the owner


def test_past_the_mark_lead_tickets_with_nothing_else_to_run_all_go_with_no_switch(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 50 item 2: with no developer ticket free, past the week's mark, the lead tickets fill
    the gap in the board's order, the switch off, and no desk item asks."""
    _readings_at(repo, 0.79)
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    script, _ = fake_lead
    script.extend([_lead_implements, lambda job, repo_: _lead_writes(repo_, "second")])
    _passes(monkeypatch)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-01-lead", "done"),
        ("m1-02-lead", "done"),
    ]
    assert _state(repo).parked == {}
    assert _rows(repo, "owner_items") == []
    assert [run["reserve"] for run in _rows(repo, "runs")] == [0]


def test_a_switch_turned_on_24_hours_ago_reads_off_and_asks_nothing(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """The owner, 2026-10-04: on lasts 24 hours; then it is off, quietly (F97 D7). The
    lead ticket goes as a gap filler all the same (ADR 50)."""
    _readings_at(repo, 0.79)
    _switch_on(repo, "week", at=THURSDAY - timedelta(hours=24))
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    _run(repo)
    assert _state(repo).switches == {}
    assert [i for i in _rows(repo, "owner_items") if i["kind"] == "reserve"] == []


@pytest.mark.parametrize("week_used", [0.1, 0.38])
def test_a_lead_ticket_under_the_weeks_pace_line_runs_with_the_switch_off(
    repo, fake_model, fake_lead, fake_clock, monkeypatch, week_used
):
    """ADR 44 item 1: Thursday's line is 38%."""
    _readings_at(repo, week_used)
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert _rows(repo, "owner_items") == []


def test_a_lead_ticket_over_the_line_and_short_of_the_reserve_goes_when_nothing_else_can(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    """ADR 50 item 2: 0.5 on a Thursday is past the week's pace line; the line orders only."""
    _readings_at(repo, 0.5)
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert _state(repo).parked == {} and _rows(repo, "owner_items") == []


def test_a_five_hour_park_is_dropped_at_the_start_of_a_run(repo, fake_clock):
    """ADR 50 item 3: an older run's park at the 5-hour mark goes, with its desk item."""
    _week_read(repo, 0.65, LINE_33)
    path = _config(repo).runs_dir / "state.json"
    state = load_state(path)
    state.parked["f1-01-lead"] = {
        "kind": "five-hour",
        "branch": "",
        "session_id": "",
        "resets_at": (THURSDAY - timedelta(hours=1)).isoformat(),
        "five_hour": True,
    }
    save_state(state, path)
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    metrics.upsert_owner_item(
        conn,
        project,
        "five-hour",
        "f1-01-lead",
        text="…",
        command="…",
        created=THURSDAY.isoformat(),
    )
    conn.close()
    _run(repo, once=True)
    assert _state(repo).parked == {}
    assert all(i["resolved"] for i in _rows(repo, "owner_items"))


def test_an_old_reserve_park_and_its_desk_item_are_cleared_at_the_start_of_a_run(repo, fake_clock):
    """ADR 44's last line. A lapsed switch's old item is answered too (F97 D7)."""
    _readings_at(repo, 0.5)
    _lead_task(repo, "m1-01-lead")
    path = _config(repo).runs_dir / "state.json"
    state = load_state(path)
    state.parked["m1-01-lead"] = {
        "kind": "reserve",
        "branch": "",
        "session_id": "",
        "resets_at": MONDAY.isoformat(),
        "text": "m1-01-lead waits for Claude's reserve",
    }
    save_state(state, path)
    conn = metrics.open_db(_config(repo).metrics_db)
    project = metrics.upsert_project(conn, repo.name, repo=str(repo))
    for subject in ("m1-01-lead", "week"):
        metrics.upsert_owner_item(
            conn, project, "reserve", subject, text="…", command="…", created=THURSDAY.isoformat()
        )
    conn.close()
    s = runs.open_session(_config(repo))
    assert s.state.parked == {} and _state(repo).parked == {}
    items = {i["subject"]: i["resolved"] for i in _rows(repo, "owner_items")}
    assert items["m1-01-lead"] is not None and items["week"] is not None
    runs.close_session(s)


def test_support_roles_use_the_reserve_with_the_switch_off(repo, fake_model, fake_lead, fake_clock):
    _readings_at(repo, 0.95)
    _escalate_on_protected(repo, fake_model)
    script, jobs = fake_lead
    script.append(lambda job, repo_: None)  # Sonnet's last attempt, in the direction's place
    fake_model.pop()  # Qwen's third attempt isn't taken
    report = loop.run_session(
        replace(_config(repo), roles=LAST_TRY), once=False, dry_run=False, escalate=False
    )
    assert report is not None
    assert [(j.kind, j.model) for j in jobs] == [("last-attempt", "sonnet")]
    assert report.tasks[0].result == "escalated"


def _claude_developer(kinds: list[str]):
    """Headless Claude that implements a developer job and writes a checkpoint's note."""

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        kinds.append(f"{job.kind} {job.model}")
        assert LOOK not in job.allowed_tools  # ADR 28 item 4: no developer, no checkpoint
        if job.kind == "developer":
            secret = repo_ / "coucou" / "secret.py"
            if secret.is_file():
                secret.unlink()
            n = len([k for k in kinds if k.startswith("developer")])
            (repo_ / "coucou" / f"part{n}.py").write_text(f"PART = {n}\n")
        elif job.kind == "checkpoint":
            out = job.prompt.split("Write ", 1)[1].split(":", 1)[0]
            (repo_ / out).write_text("Sound.")
        usage = {"input_tokens": 100, "output_tokens": 10}
        return JobResult(ok=True, text="", duration_s=1.0, usage=usage, cost_usd=0.4)

    return run_claude


# --- Claude's 5-hour window (ADR 16 items 1–4 and 9) -----------------------------------------


def _with_sonnet(repo: Path, **roles: tuple[str, ...]) -> SessionReport:
    """A session with Sonnet as a developer after local, as in F1."""
    every = {**ROLES, "developer": ("local-m", "claude-sonnet"), **roles}
    agents = {**_config(repo).agents, COPILOT.id: COPILOT}
    report = loop.run_session(
        replace(_config(repo), agents=agents, roles=every),
        once=False,
        dry_run=False,
        escalate=False,
    )
    assert report is not None
    return report


def test_at_80_percent_developer_work_goes_first_and_the_lead_ticket_follows_at_once(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch, capsys
):
    """ADR 50 items 3 and 4: with the switch off, past the 5-hour mark the developer ticket
    goes first and the lead ticket fills the gap, with no park and no desk item."""
    _claude_at(repo, 0.80)
    _lead_task(repo, "m1-01-lead")
    _add_task(repo, "m1-02-thing")
    script, jobs = fake_lead
    ran_at: list[datetime] = []

    def lead(job, repo_):
        ran_at.append(session.now())
        _lead_writes(repo_, "lead")

    script.append(lead)
    _passes(monkeypatch)
    fake_model.append(_implement)
    report = _with_sonnet(repo)
    [developer, _] = _rows(repo, "jobs")
    assert (developer["agent"], developer["routing_reason"]) == (
        "local-m",
        "local-m, the floor: claude-sonnet: lead work is ready, it goes first",
    )
    assert "[y/N]" not in capsys.readouterr().out
    assert [j.kind for j in jobs] == ["lead-ticket"] and ran_at[0] == THURSDAY
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-02-thing", "done"),
        ("m1-01-lead", "done"),
    ]
    assert _rows(repo, "owner_items") == []
    assert _state(repo).parked == {}


def test_at_70_percent_a_lead_ticket_runs_with_the_switch_off(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    _claude_at(repo, 0.70)
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    script.append(_lead_implements)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert _rows(repo, "owner_items") == [] and fake_clock[0] == THURSDAY


def test_with_the_5_hour_switch_on_lead_tickets_go_past_75_percent(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    _claude_at(repo, 0.80)
    _switch_on(repo, "five_hour")
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    script, _ = fake_lead
    script.extend([_lead_implements, lambda job, repo_: _lead_writes(repo_, "second")])
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    assert fake_clock[0] == THURSDAY and _rows(repo, "owner_items") == []
    assert not session.switch_on(_state(repo), "week", THURSDAY)  # one switch per window


@pytest.mark.parametrize(("value", "goes"), [("on", True), ("off", False)])
def test_a_reserve_request_lets_a_lead_ticket_past_75_percent_or_parks_it(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch, value, goes
):
    """f8-04, ADR 50 item 3: on or off, the lead ticket runs at once at the 5-hour mark."""
    _claude_at(repo, 0.80)
    _switch_on(repo, "five_hour")
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    ran_at: list[datetime] = []

    def lead(job, repo_):
        ran_at.append(session.now())
        _lead_writes(repo_, "lead")

    script.append(lead)
    _passes(monkeypatch)
    _ask_from_the_dashboard(repo, "reserve", "five_hour", value)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"]
    assert ran_at[0] == THURSDAY
    [request] = _rows(repo, "owner_requests")
    assert request["done"] is not None


def test_the_week_switch_leaves_the_5_hour_mark_no_park_either(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 50 item 3: at the 5-hour mark a lead ticket goes at once, switch or not."""
    _claude_at(repo, 0.80, week=0.79)
    _switch_on(repo, "week")
    _lead_task(repo, "m1-01-lead")
    script, _ = fake_lead
    ran_at: list[datetime] = []

    def lead(job, repo_):
        ran_at.append(session.now())
        _lead_writes(repo_, "lead")

    script.append(lead)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done"] and ran_at[0] == THURSDAY
    assert _rows(repo, "owner_items") == [] and _state(repo).parked == {}


# --- A card may use Claude's reserve (ADR 34, F172) -------------------------------------------


def _card_ticket(repo: Path, task_id: str, deps: str = "[]", agent: str = "lead") -> None:
    """A ready ticket of the milestone its id names (``m2-01-…`` is m2's)."""
    path = write_task(repo / ".softfield" / "tasks" / "ready", task_id, deps)
    milestone = task_id.split("-")[0][1:]
    path.write_text(
        path.read_text().replace("milestone: 1\n", f"milestone: {milestone}\nagent: {agent}\n")
    )
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", f"add {task_id}")


def _marked(repo: Path, key: str) -> None:
    """The owner marked ``key``'s card "may use Claude's reserve" (F172 D1)."""
    _milestone_doc(repo, key, "> **State:** building · **Area:** factory · **Reserve:** yes")
    _kept_open(repo, key)


def _kept_open(repo: Path, key: str) -> None:
    """A ticket of ``key`` stopped for the owner: its review won't end the run once the rest
    is done."""
    path = write_task(repo / ".softfield" / "tasks" / "blocked", f"{key}-99-stopped")
    path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {key[1:]}\n"))


def _leads_in_order(
    script: list[Callable[..., None]], ran: list[tuple[str, datetime]], count: int
) -> None:
    def lead(job, repo_):
        task_id = git(repo_, "rev-parse", "--abbrev-ref", "HEAD").strip().removeprefix("task/")
        ran.append((task_id, session.now()))
        _lead_writes(repo_, task_id.replace("-", "_"))

    script.extend([lead] * count)


def test_past_the_week_mark_a_marked_cards_lead_ticket_runs_before_the_developers(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 34 item 3, ADR 35 item 2: the fast lane's lead ticket first, then developer tickets;
    the unmarked one, though it comes first by milestone, fills the gap last (ADR 50 item 2)."""
    _readings_at(repo, 0.79)
    _marked(repo, "m2")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m1-02-thing", agent="developer")
    _card_ticket(repo, "m2-01-lead")
    script, _ = fake_lead
    ran: list[tuple[str, datetime]] = []
    _leads_in_order(script, ran, 2)
    fake_model.append(_implement)
    _passes(monkeypatch)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m2-01-lead", "done"),
        ("m1-02-thing", "done"),
        ("m1-01-lead", "done"),
    ]
    assert _state(repo).parked == {}
    assert _rows(repo, "owner_items") == []
    assert fake_clock[0] < THURSDAY + timedelta(minutes=1)  # no wait for a reset


def test_the_tickets_a_marked_card_waits_for_pass_the_reserve_too(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 34 item 3: marking m3 must not leave it behind m1's lead tickets, directly or
    through another; m4's, which nothing marked waits for, fills the gap after them (ADR 50)."""
    _readings_at(repo, 0.79)
    _marked(repo, "m3")
    _kept_open(repo, "m1")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m1-02-lead", deps="[m1-01-lead]")
    _card_ticket(repo, "m3-01-lead", deps="[m1-02-lead]")
    _card_ticket(repo, "m4-01-lead")
    script, _ = fake_lead
    ran: list[tuple[str, datetime]] = []
    _leads_in_order(script, ran, 4)
    _passes(monkeypatch)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-01-lead", "done"),
        ("m1-02-lead", "done"),
        ("m3-01-lead", "done"),
        ("m4-01-lead", "done"),
    ]
    assert _state(repo).parked == {}


def test_past_the_owners_25_percent_a_marked_cards_lead_ticket_runs(
    repo, fake_model, fake_lead, fake_clock, at_the_keyboard, monkeypatch
):
    """ADR 34 item 5, ADR 50 item 3: the marked one first; the unmarked one follows at once,
    with no park at the 5-hour mark."""
    _claude_at(repo, 0.80)
    _marked(repo, "m2")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m2-01-lead")
    script, _ = fake_lead
    ran: list[tuple[str, datetime]] = []
    _leads_in_order(script, ran, 2)
    _passes(monkeypatch)
    report = _run(repo)
    assert [t.result for t in report.tasks] == ["done", "done"]
    [(first, first_at), (second, second_at)] = ran
    assert (first, first_at) == ("m2-01-lead", THURSDAY)
    assert second == "m1-01-lead" and second_at == THURSDAY
    assert _rows(repo, "owner_items") == []


def test_a_marked_cards_lead_ticket_waits_while_claude_is_limited(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 34 and F172 D3: the mark lifts the owner's switches, not a real limit."""
    _readings_at(repo, 0.79)
    _marked(repo, "m1")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m1-02-lead")
    _passes(monkeypatch)
    resets = THURSDAY + timedelta(hours=1)
    ran: list[tuple[str, datetime]] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        task_id = git(repo_, "rev-parse", "--abbrev-ref", "HEAD").strip().removeprefix("task/")
        ran.append((task_id, session.now()))
        if len(ran) == 1:
            _lead_writes(repo_, "first")
            raise UsageLimited(resets, session_id="s1")
        if task_id == "m1-02-lead":
            _lead_writes(repo_, "second")
        return JobResult(ok=True, text="", duration_s=1.0, num_turns=3, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-01-lead", "done"),
        ("m1-02-lead", "done"),
    ]
    assert ran[0] == ("m1-01-lead", THURSDAY)
    assert all(at > resets for _, at in ran[1:])  # m1-02-lead waited for the reset
    assert _rows(repo, "owner_items") == []


@pytest.mark.parametrize(("lead", "agent"), [(False, "claude-sonnet"), (True, "local-m")])
def test_at_40_percent_claude_develops_only_with_no_lead_work_ready(
    repo, fake_model, fake_lead, fake_clock, monkeypatch, lead, agent
):
    """ADR 16 item 2: with a lead ticket ready, a developer ticket never goes to Claude."""
    _claude_at(repo, 0.40)
    _add_task(repo, "m1-01-thing")
    kinds: list[str] = []
    developing = _claude_developer(kinds)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if job.kind == "lead-ticket":
            _lead_writes(repo_, "lead")
            return JobResult(ok=True, text="", duration_s=1.0)
        return developing(job, repo_, timeout, log_path, now, resume)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    if lead:
        _lead_task(repo, "m1-02-lead")
        _passes(monkeypatch)
        fake_model.append(_implement)
    _with_sonnet(repo)
    first = _rows(repo, "jobs")[0]
    assert (first["role"], first["agent"]) == ("developer", agent)


# --- a fresh reading of Claude's windows at the start of a session (f4-07) ---------------


def _fresh_claude(
    monkeypatch, probe: Callable[[], JobResult]
) -> tuple[list[ClaudeJob], list[datetime]]:
    """Headless Claude faked: the probe answers with ``probe()``; a lead ticket implements and
    takes 20 minutes. Returns the jobs, and when the probes ran."""
    monkeypatch.setattr(waits, "fresh_reading", REAL_FRESH_READING)
    jobs: list[ClaudeJob] = []
    probed: list[datetime] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        jobs.append(job)
        if job.kind == "probe":
            probed.append(session.now())
            return probe()
        _lead_writes(repo_, f"lead{len(jobs)}")
        time.sleep(20 * 60)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    return jobs, probed


def _probe_reads(five_hour: float) -> JobResult:
    readings = (Reading("five_hour", five_hour, FIVE_RESETS), Reading("seven_day", 0.10, MONDAY))
    return JobResult(
        ok=True,
        text="ok",
        duration_s=1.2,
        usage={"input_tokens": 10, "output_tokens": 48, "cache_read_input_tokens": 12413},
        num_turns=1,
        cost_usd=0.018,
        readings=readings,
        model="claude-haiku-4-5-20251001",
    )


def test_a_fresh_reading_under_the_owners_share_runs_the_lead_ticket_without_waiting(
    repo, fake_clock, monkeypatch
):
    """The owner, 2026-10-02: a run began at the owner's share of the 5-hour window, from the
    last session's reading, when the window had room."""
    _claude_at(repo, 0.80)
    _lead_task(repo, "m1-01-lead")
    _lead_task(repo, "m1-02-lead")
    _passes(monkeypatch)
    jobs, probed = _fresh_claude(monkeypatch, lambda: _probe_reads(0.20))
    report = _run(repo)
    assert [(t.id, t.result) for t in report.tasks] == [
        ("m1-01-lead", "done"),
        ("m1-02-lead", "done"),
    ]
    assert _rows(repo, "owner_items") == [] and _state(repo).parked == {}
    # The second lead ticket, 20 minutes on, gets a reading of its own (F89 D2), and so does
    # the review the last merge made due.
    assert [j.kind for j in jobs] == ["probe", "lead-ticket", "probe", "lead-ticket", "probe"]
    assert probed == [THURSDAY + timedelta(minutes=20 * n) for n in range(3)]
    assert (jobs[0].model, jobs[0].allowed_tools) == ("haiku", ())
    probe = next(j for j in _rows(repo, "jobs") if j["role"] == "probe")
    assert (probe["agent"], probe["outcome"], probe["ticket_id"]) == (
        "claude-haiku",
        "passed",
        None,
    )
    assert (probe["cost_usd"], probe["model"]) == (0.018, "claude-haiku-4-5-20251001")
    fresh = [e for e in _rows(repo, "usage_events") if e["agent"] == "claude-haiku"]
    assert {(e["window"], e["value"]) for e in fresh} == {("five_hour", 0.2), ("seven_day", 0.1)}


def _probe_session(
    repo: Path,
    monkeypatch,
    probe: Callable[[], JobResult],
    *,
    kind: str = dispatch.PLANNER,
    age: timedelta = timedelta(minutes=11),
) -> tuple[session.Session, list[datetime]]:
    """A session with one queued ``kind`` row and nothing else, a reading ``age`` old, and the
    probe answering with ``probe()``. Returns the session, and when the probes ran."""
    _claude_at(repo, 0.80, age=age)
    probed: list[datetime] = []

    def answer(*args: object) -> JobResult:
        probed.append(session.now())
        return probe()

    monkeypatch.setattr(waits, "probe", answer)
    s = runs.open_session(_config(repo))
    session.enqueue(s, kind, "general#1", "a message")
    return s, probed


@pytest.mark.parametrize("kind", [dispatch.PLANNER, dispatch.SETUP, dispatch.REPORT, "review"])
def test_a_queued_claude_job_alone_gets_a_fresh_reading(repo, fake_clock, monkeypatch, kind):
    s, probed = _probe_session(repo, monkeypatch, lambda: _probe_reads(0.20), kind=kind)
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY]
    runs.close_session(s)


def test_a_planner_reply_goes_by_a_reading_five_minutes_old(repo, fake_clock, monkeypatch):
    s, probed = _probe_session(
        repo, monkeypatch, lambda: _probe_reads(0.20), age=timedelta(minutes=5)
    )
    REAL_FRESH_READING(s)
    assert probed == []
    runs.close_session(s)


def test_each_old_reading_in_one_session_gets_a_probe(repo, fake_clock, monkeypatch):
    s, probed = _probe_session(repo, monkeypatch, lambda: _probe_reads(0.20))
    REAL_FRESH_READING(s)
    fake_clock[0] += timedelta(hours=1)
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY, THURSDAY + timedelta(hours=1)]
    # Each keeps its own row, so its dollars, and its own log
    rows = [j for j in _rows(repo, "jobs") if j["role"] == "probe"]
    assert [(j["attempt"], j["cost_usd"]) for j in rows] == [(1, 0.018), (2, 0.018)]
    assert [Path(str(j["log_path"])).name for j in rows] == [
        "claude-probe.log",
        "claude-probe-2.log",
    ]
    runs.close_session(s)


@pytest.mark.parametrize("paused", [THURSDAY.isoformat(), metrics.ARCHIVED])
def test_a_held_project_gets_a_probe_for_its_planning_alone(repo, fake_clock, monkeypatch, paused):
    """Its lead tickets and reviews can't start, so they ask for no reading every 10 minutes."""
    _lead_task(repo, "m1-01-lead")
    s, probed = _probe_session(repo, monkeypatch, lambda: _probe_reads(0.20), kind="review")
    _pause_project(repo, paused)
    REAL_FRESH_READING(s)
    assert probed == []
    session.enqueue(s, dispatch.PLANNER, "general#1", "a message")
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY]
    runs.close_session(s)


def test_a_review_queued_by_the_pick_that_starts_it_gets_a_fresh_reading(
    repo, fake_clock, monkeypatch
):
    _f9_review_due(repo, fast_lane=False)
    waiting: list[list[str]] = []
    monkeypatch.setattr(
        waits, "fresh_reading", lambda s: waiting.append([r.kind for r in session.open_rows(s)])
    )
    s = runs.open_session(_config(repo))
    assert loop.work_queue(s, reviews=True) is False
    assert s.report.review == "f9"
    assert waiting == [["review"]]
    runs.close_session(s)


def test_a_failed_probe_is_not_repeated_for_ten_minutes(repo, fake_clock, monkeypatch):
    failed = JobResult(ok=False, text="Connection error.", duration_s=0.0, transient=True)
    s, probed = _probe_session(repo, monkeypatch, lambda: failed)
    REAL_FRESH_READING(s)
    fake_clock[0] += timedelta(minutes=9)
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY]
    fake_clock[0] += timedelta(minutes=1)
    REAL_FRESH_READING(s)
    assert probed == [THURSDAY, THURSDAY + timedelta(minutes=10)]
    runs.close_session(s)


def test_no_probe_without_claude_work(repo, fake_model, fake_clock, monkeypatch):
    _claude_at(repo, 0.80)
    _add_task(repo, "m1-01-thing")
    fake_model.append(_implement)
    jobs, _ = _fresh_claude(monkeypatch, lambda: _probe_reads(0.20))
    s = runs.open_session(_config(repo))
    loop.work_queue(s)  # without the review, itself Claude work, that the merge makes due
    assert [t.result for t in s.report.tasks] == ["done"]
    assert jobs == []
    runs.close_session(s)


def test_no_probe_when_the_reading_is_under_ten_minutes_old(repo, fake_clock, monkeypatch):
    _claude_at(repo, 0.80, age=timedelta(minutes=9))
    _switch_on(repo, "five_hour")  # the 80% stands, and the lead ticket goes at once
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    jobs, _ = _fresh_claude(monkeypatch, lambda: _probe_reads(0.20))
    report = _run(repo)
    # None before the lead ticket; the one after it, 20 minutes on, is its review's
    assert [j.kind for j in jobs] == ["lead-ticket", "probe"]
    assert [t.result for t in report.tasks] == ["done"]


@pytest.mark.parametrize(
    ("probe", "why"),
    [
        (lambda: JobResult(ok=True, text="ok", duration_s=1.0), "no rate_limit_event"),
        (
            lambda: JobResult(ok=False, text="Connection error.", duration_s=0.0, transient=True),
            "Connection error.",
        ),
    ],
)
def test_a_failed_probe_falls_back_to_the_stored_reading(
    repo, fake_clock, monkeypatch, capsys, probe, why
):
    _claude_at(repo, 0.80)
    _lead_task(repo, "m1-01-lead")
    _passes(monkeypatch)
    jobs, _ = _fresh_claude(monkeypatch, probe)
    report = _run(repo)
    assert [j.kind for j in jobs] == ["probe", "lead-ticket", "probe"]  # the last, its review's
    out = capsys.readouterr().out
    assert f"no fresh reading of Claude's windows ({why})" in out
    assert "the stored one from 11:30" in out
    assert [t.result for t in report.tasks] == ["done"]
    assert _rows(repo, "owner_items") == []
    outcomes = [j["outcome"] for j in _rows(repo, "jobs") if j["role"] == "probe"]
    assert outcomes == ["failed", "failed"]


# --- Claude alone: a developer ticket waits for it (F204 D4, D5) ------------------------------


def _alone(repo: Path) -> SessionReport:
    report = loop.run_session(_claude_alone(repo), once=False, dry_run=False, escalate=False)
    assert report is not None
    return report


@pytest.mark.parametrize(
    ("five_hour", "week", "why"),
    [
        (0.10, 0.72, f"waits for Claude, past your reserve (its week over 70%) until {RESET}"),
        (
            0.80,
            0.10,
            "waits for Claude, past your reserve (its 5-hour window over 75%) until Thu 14:00",
        ),
        (0.10, 1.0, f"waits for Claude until {RESET}"),
    ],
)
def test_with_claude_alone_past_the_reserve_no_developer_ticket_starts_and_the_idle_line_says_so(
    repo, fake_model, fake_clock, monkeypatch, capsys, five_hour, week, why
):
    _claude_at(repo, five_hour, week)
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(claude, "run_claude", lambda *a, **k: pytest.fail("it started"))
    seen: list[object] = []
    _idles(monkeypatch, lambda: seen.append(_says(repo)))
    assert _alone(repo).tasks == []
    assert seen == [f"Idle: 1 developer ticket {why}"]
    capsys.readouterr()
    factory_plan.dry_run_plan(_claude_alone(repo))  # the page's list says the same
    out = capsys.readouterr().out
    assert f"   m1-01-thing: {why}" in out and "next: nothing" in out


def test_with_claude_alone_the_held_ticket_goes_at_the_reset(
    repo, fake_model, fake_clock, monkeypatch
):
    _claude_at(repo, 0.80)
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(claude, "run_claude", _claude_developer([]))

    def the_window_resets() -> None:
        fake_clock[0] = FIVE_RESETS + timedelta(minutes=1)

    _idles(monkeypatch, the_window_resets)
    assert [t.result for t in _alone(repo).tasks] == ["done"]


def test_with_claude_alone_under_the_reserve_the_pace_line_holds_nothing(
    repo, fake_model, fake_clock, monkeypatch
):
    """ADR 50: the pace orders the work, it never stops the line; 50% is past Thursday's line."""
    _claude_at(repo, 0.60, week=0.50)
    _add_task(repo, "m1-01-thing")
    monkeypatch.setattr(claude, "run_claude", _claude_developer([]))
    assert [t.result for t in _alone(repo).tasks] == ["done"]


@pytest.mark.parametrize("lifted_by", ["switch", "fast lane"])
def test_the_owners_switch_and_the_fast_lane_use_the_reserve_with_claude_alone(
    repo, fake_model, fake_clock, monkeypatch, lifted_by
):
    _claude_at(repo, 0.10, week=0.72)
    _on_card(repo, "f9-01-thing", 9)
    if lifted_by == "switch":
        _switch_on(repo, "week")
    else:
        _fast_lane(repo, "f9", 9)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "cards")
    monkeypatch.setattr(claude, "run_claude", _claude_developer([]))
    assert [t.result for t in _alone(repo).tasks] == ["done"]


def test_past_the_reserve_a_lead_ticket_goes_while_the_developers_waits_with_claude_alone(
    repo, fake_model, fake_lead, fake_clock, monkeypatch
):
    _claude_at(repo, 0.10, week=0.72)
    _add_task(repo, "m1-01-thing")
    _lead_task(repo, "m1-02-lead")
    script, jobs = fake_lead
    script.append(lambda job, repo_: _lead_writes(repo_, "lead"))
    _passes(monkeypatch)
    report = _alone(repo)
    assert [(t.id, t.result) for t in report.tasks] == [("m1-02-lead", "done")]
    assert [job.kind for job in jobs] == ["lead-ticket"]


def test_while_a_refused_ticket_waits_another_project_with_a_local_developer_works(
    repo, fake_model, fake_clock, monkeypatch, tmp_path_factory
):
    """In `softfield run`'s round: the refused ticket's project says what it waits for, its
    other ticket isn't tried, and the next project's runs."""
    other = tmp_path_factory.mktemp("other") / "repo"
    shutil.copytree(repo, other)
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-thing")
    _add_task(other, "m1-01-thing")
    resets = THURSDAY + timedelta(hours=3)
    refused: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        refused.append(job.kind)
        raise UsageLimited(resets, session_id="s1")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    fake_model.append(_implement)
    alone, local = runs.open_session(_claude_alone(repo)), runs.open_session(_config(other))
    assert loop.project_round([alone, local], _real_turn) == (False, True)  # refused
    assert loop.project_round([alone, local], _real_turn) == (False, True)
    assert refused == ["developer"]
    assert [(t.id, t.result) for t in local.report.tasks] == [("m1-01-thing", "done")]
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 150)
    assert loop._idle_line(alone, ready, set(), {}) == (
        "Idle: 1 ticket waits for Claude until Thu 15:00"
        " · 1 developer ticket waits for Claude until Thu 15:00"
    )
    runs.close_session(alone)
    runs.close_session(local)


def test_a_local_developer_never_waits_for_claude(repo, fake_model, fake_clock, capsys):
    """F204: a machine with a local developer is as it was, whatever Claude's windows say."""
    _claude_at(repo, 1.0, week=1.0)
    _add_task(repo, "m1-01-thing")
    assert "-> m1-01-thing: runnable" in _dry_run(repo, capsys)
    fake_model.append(_implement)
    assert [t.result for t in _with_sonnet(repo).tasks] == ["done"]
